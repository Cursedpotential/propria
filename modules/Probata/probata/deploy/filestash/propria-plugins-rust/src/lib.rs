//! Propria-native core modules replacing 5 closed-source Filestash Enterprise plugins.
//! Zero hardcoded hosts, IPs, credentials, indexes, or bucket names.

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

pub fn sha256_hex(data: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(data);
    hex::encode(hasher.finalize())
}

// ---------------------------------------------------------------------------
// 1. audit_compliance — append-only SHA-256 hash-chained audit ledger
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct AuditEntry {
    pub seq: u64,
    pub ts_unix: u64,
    pub actor: String,
    pub action: String,
    pub path: String,
    pub content_sha256: String,
    pub prev_hash: String,
    pub entry_hash: String,
}

impl AuditEntry {
    pub const GENESIS: &'static str =
        "0000000000000000000000000000000000000000000000000000000000000000";

    pub fn new(
        seq: u64,
        ts_unix: u64,
        actor: impl Into<String>,
        action: impl Into<String>,
        path: impl Into<String>,
        content_sha256: impl Into<String>,
        prev_hash: impl Into<String>,
    ) -> Self {
        let mut entry = Self {
            seq,
            ts_unix,
            actor: actor.into(),
            action: action.into(),
            path: path.into(),
            content_sha256: content_sha256.into(),
            prev_hash: prev_hash.into(),
            entry_hash: String::new(),
        };
        entry.entry_hash = entry.compute_hash();
        entry
    }

    pub fn compute_hash(&self) -> String {
        let payload = format!(
            "{}|{}|{}|{}|{}|{}|{}",
            self.seq,
            self.ts_unix,
            self.actor,
            self.action,
            self.path,
            self.content_sha256,
            self.prev_hash
        );
        sha256_hex(payload.as_bytes())
    }
}

pub fn verify_audit_chain(entries: &[AuditEntry]) -> Result<(), usize> {
    let mut expected_prev = AuditEntry::GENESIS;
    for (idx, e) in entries.iter().enumerate() {
        if e.prev_hash != expected_prev || e.entry_hash != e.compute_hash() {
            return Err(idx);
        }
        expected_prev = &e.entry_hash;
    }
    Ok(())
}

// ---------------------------------------------------------------------------
// 2. compliance_bagit — RFC 8493 BagIt metadata & manifest generator
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BagItFiles {
    pub bagit_txt: String,
    pub manifest_sha256_txt: String,
    pub tagmanifest_sha256_txt: String,
}

pub fn build_bagit_manifests(payload_files: &[(&str, &[u8])]) -> BagItFiles {
    let bagit_txt = "BagIt-Version: 1.0\nTag-File-Character-Encoding: UTF-8\n".to_string();
    let mut manifest = String::new();
    for (rel_path, bytes) in payload_files {
        let clean = rel_path.trim_start_matches('/');
        manifest.push_str(&format!("{}  data/{}\n", sha256_hex(bytes), clean));
    }
    let tagmanifest = format!(
        "{}  bagit.txt\n{}  manifest-sha256.txt\n",
        sha256_hex(bagit_txt.as_bytes()),
        sha256_hex(manifest.as_bytes())
    );
    BagItFiles {
        bagit_txt,
        manifest_sha256_txt: manifest,
        tagmanifest_sha256_txt: tagmanifest,
    }
}

// ---------------------------------------------------------------------------
// 3. compliance_encryption — RFC 3161 timestamp request spec (env-driven)
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct TimestampRequestSpec {
    pub tsa_url: String,
    pub algorithm: String,
    pub digest_hex: String,
    pub nonce: u64,
}

impl TimestampRequestSpec {
    pub fn from_env_and_bytes(data: &[u8], nonce: u64) -> Result<Self, &'static str> {
        let tsa_url = std::env::var("PROPRIA_TSA_URL")
            .ok()
            .filter(|s| !s.trim().is_empty())
            .ok_or("PROPRIA_TSA_URL must be set")?;
        Ok(Self {
            tsa_url,
            algorithm: "sha256".to_string(),
            digest_hex: sha256_hex(data),
            nonce,
        })
    }
}

// ---------------------------------------------------------------------------
// 4. middleware_bin — soft-delete recycle bin path + metadata sidecar
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct TrashMove {
    pub original_path: String,
    pub trash_path: String,
    pub sidecar_path: String,
    pub deleted_at_unix: u64,
    pub actor: String,
}

pub fn plan_soft_delete(
    original_path: &str,
    deleted_at_unix: u64,
    actor: &str,
    trash_prefix: &str,
) -> TrashMove {
    let name = original_path
        .rsplit('/')
        .next()
        .unwrap_or(original_path)
        .trim();
    let prefix = trash_prefix.trim_end_matches('/');
    let trash_path = format!("{}/{}_{}", prefix, deleted_at_unix, name);
    let sidecar_path = format!("{}.meta.json", trash_path);
    TrashMove {
        original_path: original_path.to_string(),
        trash_path,
        sidecar_path,
        deleted_at_unix,
        actor: actor.to_string(),
    }
}

// ---------------------------------------------------------------------------
// 5. search_es — Holdings Elasticsearch query spec (env-driven)
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct HoldingsSearchQuery {
    pub url: String,
    pub body: serde_json::Value,
}

pub fn build_holdings_es_query(term: &str, size: u32) -> Result<HoldingsSearchQuery, &'static str> {
    let base = std::env::var("HOLDINGS_ES_URL")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .ok_or("HOLDINGS_ES_URL must be set")?;
    let index = std::env::var("HOLDINGS_ES_INDEX")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .ok_or("HOLDINGS_ES_INDEX must be set")?;
    let url = format!(
        "{}/{}/_search",
        base.trim_end_matches('/'),
        index.trim_matches('/')
    );
    let body = serde_json::json!({
        "size": size,
        "query": {
            "multi_match": {
                "query": term,
                "fields": ["path^2", "filename^3", "content", "summary"]
            }
        }
    });
    Ok(HoldingsSearchQuery { url, body })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn audit_chain_verifies_and_detects_tampering() {
        let e1 = AuditEntry::new(1, 100, "owner", "save", "/doc.pdf", "abc", AuditEntry::GENESIS);
        let e2 = AuditEntry::new(2, 101, "agent", "read", "/doc.pdf", "abc", &e1.entry_hash);
        assert_eq!(verify_audit_chain(&[e1.clone(), e2.clone()]), Ok(()));

        let mut tampered = e2;
        tampered.action = "rm".to_string();
        assert_eq!(verify_audit_chain(&[e1, tampered]), Err(1));
    }

    #[test]
    fn bagit_generates_valid_manifests() {
        let bag = build_bagit_manifests(&[("/note.txt", b"hello world")]);
        assert!(bag.bagit_txt.starts_with("BagIt-Version: 1.0"));
        assert!(bag.manifest_sha256_txt.contains("  data/note.txt\n"));
        assert!(bag.tagmanifest_sha256_txt.contains("  bagit.txt\n"));
        assert!(bag.tagmanifest_sha256_txt.contains("  manifest-sha256.txt\n"));
    }

    #[test]
    fn timestamp_spec_requires_env_var() {
        std::env::remove_var("PROPRIA_TSA_URL");
        assert!(TimestampRequestSpec::from_env_and_bytes(b"data", 7).is_err());
        std::env::set_var("PROPRIA_TSA_URL", "https://tsa.example.invalid/tsr");
        let spec = TimestampRequestSpec::from_env_and_bytes(b"data", 7).unwrap();
        assert_eq!(spec.algorithm, "sha256");
        assert_eq!(spec.nonce, 7);
    }

    #[test]
    fn soft_delete_builds_trash_and_sidecar_paths() {
        let mv = plan_soft_delete("/cases/a.pdf", 1700000000, "owner", "/.trash");
        assert_eq!(mv.trash_path, "/.trash/1700000000_a.pdf");
        assert_eq!(mv.sidecar_path, "/.trash/1700000000_a.pdf.meta.json");
    }

    #[test]
    fn holdings_es_query_uses_runtime_env() {
        std::env::set_var("HOLDINGS_ES_URL", "https://es.example.invalid");
        std::env::set_var("HOLDINGS_ES_INDEX", "holdings-v1");
        let q = build_holdings_es_query("custody", 25).unwrap();
        assert_eq!(q.url, "https://es.example.invalid/holdings-v1/_search");
        assert_eq!(q.body["size"], 25);
    }
}
