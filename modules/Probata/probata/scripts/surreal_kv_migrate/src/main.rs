//! Offline native copy; only an acknowledged cold clone may be opened.
use anyhow::{Context, Result, bail, ensure};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fs::{self, OpenOptions},
    io::{Read, Write},
    path::Path,
    time::Duration,
};
use surrealdb_kvs::{Transactable, TransactionType, config::SyncMode};
use surrealdb_kvs_rocksdb::{Datastore as Rocks, RocksDbConfig};
use surrealdb_kvs_surrealkv::{Datastore as Skv, SurrealKvConfig};

const REV: &str = "5c3383fe1841e10f7fc67fdf41b6d0671cbc1b13";
const IMAGE: &str = "surrealdb/surrealdb:v3.3.5@sha256:3db515b88e79737aa828c05fbf1515748004ba57495ff89a013851cc3f1ad4b9";
#[derive(Serialize, Deserialize)]
struct Manifest {
    source: String,
    source_release: String,
    cold_clone_acknowledged: bool,
    files: BTreeMap<String, String>,
}
fn allowed(p: &Path) -> Result<()> {
    let s = p.to_string_lossy();
    ensure!(
        !s.contains("/data/probata/volumes/surreal-consolidated")
            && !s.contains("/data/probata/volumes/surreal-case"),
        "Original production paths forbidden"
    );
    Ok(())
}
fn files(base: &Path) -> Result<BTreeMap<String, String>> {
    fn walk(base: &Path, p: &Path, out: &mut BTreeMap<String, String>) -> Result<()> {
        for e in fs::read_dir(p)? {
            let p = e?.path();
            let m = fs::symlink_metadata(&p)?;
            ensure!(!m.file_type().is_symlink(), "Source symlink forbidden");
            if m.is_dir() {
                walk(base, &p, out)?;
            } else {
                ensure!(m.is_file(), "Nonregular source file");
                let mut h = Sha256::new();
                let mut f = fs::File::open(&p)?;
                let mut buf = [0; 65536];
                loop {
                    let n = f.read(&mut buf)?;
                    if n == 0 {
                        break;
                    }
                    h.update(&buf[..n]);
                }
                out.insert(
                    p.strip_prefix(base)?.to_string_lossy().into_owned(),
                    format!("{:x}", h.finalize()),
                );
            }
        }
        Ok(())
    }
    let mut out = BTreeMap::new();
    walk(base, base, &mut out)?;
    Ok(out)
}
fn save(p: &Path, v: &impl Serialize) -> Result<()> {
    let mut f = OpenOptions::new().write(true).create_new(true).open(p)?;
    f.write_all(&serde_json::to_vec_pretty(v)?)?;
    f.sync_all()?;
    Ok(())
}
async fn fingerprint(tx: &dyn Transactable, version: bool) -> Result<(u64, String)> {
    let mut cur = vec![0];
    let mut n = 0;
    let mut h = Sha256::new();
    loop {
        let rows = tx
            .scan((cur.clone()..vec![255]).into(), 512, 0, None)
            .await?
            .values;
        if rows.is_empty() {
            break;
        }
        for (k, v) in &rows {
            if k == b"!bv" || (!version && k == b"!v") {
                continue;
            }
            h.update((k.len() as u64).to_le_bytes());
            h.update(k);
            h.update((v.len() as u64).to_le_bytes());
            h.update(v);
            n += 1;
        }
        cur = rows.last().unwrap().0.clone();
        cur.push(0);
    }
    Ok((n, format!("{:x}", h.finalize())))
}
fn skv_config() -> SurrealKvConfig {
    SurrealKvConfig {
        versioned: true,
        retention: Duration::ZERO,
        sync_mode: SyncMode::Every,
        ..Default::default()
    }
}
async fn convert(source: &Path, target: &Path, proof: &Path) -> Result<()> {
    let source = source.canonicalize()?;
    allowed(&source)?;
    ensure!(
        source.join("CURRENT").is_file(),
        "Existing RocksDB cold clone required"
    );
    ensure!(!target.exists(), "New nonexisting target required");
    let parent = target
        .parent()
        .context("Target parent required")?
        .canonicalize()?;
    allowed(&parent)?;
    let target = parent.join(target.file_name().context("Target name required")?);
    ensure!(
        !target.starts_with(&source) && !source.starts_with(&target),
        "Overlapping source/target"
    );
    let receipt = target.with_extension("migration-receipt.json");
    ensure!(!receipt.exists(), "Receipt already exists");
    let proof_bytes = fs::read(proof)?;
    let proof_sha256 = format!("{:x}", Sha256::digest(&proof_bytes));
    let m: Manifest = serde_json::from_slice(&proof_bytes)?;
    ensure!(
        m.source == source.to_string_lossy()
            && m.source_release == "3.3.4"
            && m.cold_clone_acknowledged,
        "Acknowledged 3.3.4 cold-clone manifest required"
    );
    ensure!(
        !m.files.is_empty() && m.files == files(&source)?,
        "Source file hashes differ"
    );
    let src = Rocks::new(
        source.to_str().context("UTF8 source")?,
        RocksDbConfig {
            thread_count: 2,
            jobs_count: 2,
            ..Default::default()
        },
    )
    .await?;
    let read = src.transaction(TransactionType::Read).await?;
    match read.get(b"!v".as_slice().into(), Some(1)).await {
        Err(surrealdb_kvs::Error::UnsupportedVersionedQueries) => {}
        _ => bail!("Source version history unsupported; refusing possible loss"),
    }
    let marker = read
        .get(b"!v".as_slice().into(), None)
        .await?
        .context("Missing source storage version")?;
    let expected = fingerprint(read.as_ref(), false).await?;
    fs::create_dir(&target)?;
    let dst = Skv::new(target.to_str().context("UTF8 target")?, skv_config()).await?;
    let mut cur = vec![0];
    loop {
        let rows = read
            .scan((cur.clone()..vec![255]).into(), 512, 0, None)
            .await?
            .values;
        if rows.is_empty() {
            break;
        }
        let tx = dst.transaction(TransactionType::Write).await?;
        for (k, v) in &rows {
            if k != b"!v" && k != b"!bv" {
                tx.set(k.as_slice().into(), v.clone()).await?;
            }
        }
        tx.commit().await?;
        cur = rows.last().unwrap().0.clone();
        cur.push(0);
    }
    let verify = dst.transaction(TransactionType::Read).await?;
    ensure!(
        fingerprint(verify.as_ref(), false).await? == expected,
        "Pre-marker target mismatch"
    );
    verify.cancel().await?;
    drop(verify);
    let tx = dst.transaction(TransactionType::Write).await?;
    tx.set(b"!v".as_slice().into(), marker).await?;
    tx.commit().await?;
    drop(tx);
    let expected = fingerprint(read.as_ref(), true).await?;
    read.cancel().await?;
    drop(read);
    dst.shutdown().await?;
    drop(dst);
    src.shutdown().await?;
    drop(src);
    let reopened = Skv::new(target.to_str().unwrap(), skv_config()).await?;
    let tx = reopened.transaction(TransactionType::Read).await?;
    ensure!(
        fingerprint(tx.as_ref(), true).await? == expected,
        "Reopened target mismatch"
    );
    tx.cancel().await?;
    drop(tx);
    reopened.shutdown().await?;
    save(
        &receipt,
        &serde_json::json!({"status":"verified-native-key-copy","source":source,"target":target,"source_manifest":proof,"source_manifest_sha256":proof_sha256,"release":"3.3.5","source_revision":REV,"target_image":IMAGE,"keys":expected.0,"sha256":expected.1,"versioned":true,"sync":"every","source_clone_metadata_writes_acknowledged":true,"bootstrap_sentinel_skipped":true,"runtime_acceptance":"unverified"}),
    )?;
    println!(
        "Verified {} keys; receipt {}",
        expected.0,
        receipt.display()
    );
    Ok(())
}
#[tokio::main(flavor = "multi_thread", worker_threads = 2)]
async fn main() -> Result<()> {
    let a: Vec<String> = std::env::args().collect();
    match a.get(1).map(String::as_str) {
        Some("manifest") if a.len() == 5 && a[4] == "--acknowledge-cold-clone" => {
            let p = Path::new(&a[2]).canonicalize()?;
            allowed(&p)?;
            ensure!(p.join("CURRENT").is_file(), "RocksDB clone required");
            save(
                Path::new(&a[3]),
                &Manifest {
                    source: p.to_string_lossy().into_owned(),
                    source_release: "3.3.4".into(),
                    cold_clone_acknowledged: true,
                    files: files(&p)?,
                },
            )?;
        }
        Some("convert") if a.len() == 6 && a[5] == "--allow-source-clone-metadata-writes" => {
            convert(Path::new(&a[2]), Path::new(&a[3]), Path::new(&a[4])).await?
        }
        Some("self-check") if a.len() == 3 => {
            let root = Path::new(&a[2]);
            ensure!(!root.exists(), "Self-check directory must be new");
            fs::create_dir(root)?;
            let p = root.join("synthetic-rocks");
            let db = Rocks::new(
                p.to_str().unwrap(),
                RocksDbConfig {
                    thread_count: 2,
                    jobs_count: 2,
                    ..Default::default()
                },
            )
            .await?;
            let tx = db.transaction(TransactionType::Write).await?;
            for (k, v) in [
                (b"!v".as_slice(), b"synthetic-version".as_slice()),
                (b"/root-auth", b"synthetic-signing-key"),
                (b"/namespace/schema", b"schema"),
                (b"/namespace/index", b"index"),
                (b"/namespace/data", b"record"),
                (b"!bv", b"skip"),
            ] {
                tx.set(k.into(), v.to_vec()).await?;
            }
            tx.commit().await?;
            drop(tx);
            db.shutdown().await?;
            drop(db);
            let p = p.canonicalize()?;
            let proof = root.join("manifest.json");
            save(
                &proof,
                &Manifest {
                    source: p.to_string_lossy().into_owned(),
                    source_release: "3.3.4".into(),
                    cold_clone_acknowledged: true,
                    files: files(&p)?,
                },
            )?;
            convert(&p, &root.join("synthetic-skv"), &proof).await?;
        }
        _ => bail!(
            "Read-only default; no engines opened. Commands: manifest SOURCE MANIFEST --acknowledge-cold-clone; convert SOURCE NEW_TARGET MANIFEST --allow-source-clone-metadata-writes; self-check NEW_DIRECTORY"
        ),
    }
    Ok(())
}
