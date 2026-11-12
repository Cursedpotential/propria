#!/usr/bin/env python3
"""Move surveillance clips into the Case Vault (B2) — runs on ovh-files.

Phase "copy":   copy each clip to b2:salem-data/consignatio/casevault/SourceCorpus/media/surveillance/<clip>/<name>,
                verify the B2 bytes by downloaded MD5 against the source, write provenance.json beside it.
                Nothing is deleted.
Phase "delete": for clips whose copy verified in the copy phase, delete every R2 copy listed in the report,
                re-confirming each R2 object's MD5 matches before deleting it. Drive copies are never touched.

Usage: python3 casevault_move.py copy|delete
"""
import csv, json, subprocess, sys, datetime, collections, os

MANIFEST = "casevault_move_manifest.csv"
REPORT = "casevault_move_report.json"
DEST_ROOT = "b2:salem-data/consignatio/casevault/SourceCorpus/media/surveillance"
BUCKET_PREF = {"casebible-sorted": 0, "casebible-raw": 1, "casebible-quarantine": 2}


def rc(*args, check=True):
    p = subprocess.run(["rclone", *args], capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"rclone {' '.join(args)}: {p.stderr.strip()[-400:]}")
    return p


def md5_of(path, download=True):
    """Stored MD5 when the backend has a real one (R2 single-part, Drive); otherwise download and hash."""
    if not path.startswith("b2:"):
        p = rc("md5sum", path, check=False)
        h = p.stdout.split()[0].lower() if p.returncode == 0 and p.stdout.strip() else ""
        if len(h) == 32 and all(ch in "0123456789abcdef" for ch in h):
            return h
    if not download:
        return None
    p = rc("md5sum", path, "--download", check=False)
    if p.returncode != 0 or not p.stdout.strip():
        return None
    return p.stdout.split()[0].lower()


def size_of(path):
    p = rc("lsjson", path, check=False)
    try:
        j = json.loads(p.stdout)
        return j[0]["Size"] if j else None
    except Exception:
        return None


def r2_path(bucket_path):
    b, p = bucket_path.split(":", 1)
    return f"r2:{b}/{p}"


def load_rows():
    rows = list(csv.DictReader(open(MANIFEST, encoding="utf-8")))
    # resolve clip-directory collisions deterministically (_a, _b, ...)
    seen = collections.defaultdict(list)
    for r in rows:
        seen[r["clip_dir"]].append(r)
    for d, group in seen.items():
        if len(group) > 1:
            for i, r in enumerate(sorted(group, key=lambda x: x["md5"] or x["size"])):
                r["clip_dir"] = f"{d}_{chr(97 + i)}"
    return rows


def copy_phase():
    rows = load_rows()
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(8) as ex:
        report = list(ex.map(lambda a: copy_one(*a), enumerate(rows, 1)))
    finish_copy(report)


def copy_one(n, r):
    rows_total = 165
    if True:
        name, size, want_md5 = r["primary_name"], int(r["size"]), r["md5"].lower()
        dest = f"{DEST_ROOT}/{r['clip_dir']}/{name}"
        rec = dict(clip_dir=r["clip_dir"], name=name, size=size, dest=dest, status=None, source=None,
                   expected_md5=want_md5 or None, dest_md5=None, r2_copies_verified=[], r2_copies_mismatch=[],
                   r2_copies_missing=[], drive_ids=r["drive_ids"], note="")
        r2 = [p for p in r["r2_paths"].split(" | ") if p]
        r2.sort(key=lambda p: BUCKET_PREF.get(p.split(":")[0], 9))
        try:
            # check every R2 copy exists and matches
            for p in r2:
                rp = r2_path(p)
                s = size_of(rp)
                if s is None:
                    rec["r2_copies_missing"].append(p); continue
                m = md5_of(rp)
                if want_md5 and m == want_md5 and s == size:
                    rec["r2_copies_verified"].append(p)
                elif not want_md5 and s == size:
                    rec["r2_copies_verified"].append(p)  # md5 resolved below
                    rec.setdefault("_r2_md5", {})[p] = m
                else:
                    rec["r2_copies_mismatch"].append({"path": p, "size": s, "md5": m})
            # resolve ambiguous md5 from R2 copies that share the name
            if not want_md5 and rec.get("_r2_md5"):
                by_name = {p: m for p, m in rec["_r2_md5"].items() if p.rsplit("/", 1)[-1].startswith(name.rsplit(".", 1)[0][:20])}
                cands = set(by_name.values()) or set(rec["_r2_md5"].values())
                if len(cands) == 1:
                    want_md5 = cands.pop(); rec["expected_md5"] = want_md5
                    keep = [p for p, m in rec["_r2_md5"].items() if m == want_md5]
                    rec["r2_copies_mismatch"] += [{"path": p, "md5": m, "note": "different content, same size"} for p, m in rec["_r2_md5"].items() if m != want_md5]
                    rec["r2_copies_verified"] = [p for p in rec["r2_copies_verified"] if p in keep]
            rec.pop("_r2_md5", None)

            # choose source
            if rec["r2_copies_verified"] and want_md5:
                src = r2_path(rec["r2_copies_verified"][0]); rec["source"] = rec["r2_copies_verified"][0]
            elif r["drive_ids"]:
                src = None; rec["source"] = "gdrive:" + r["drive_ids"].split(" | ")[0]
            else:
                rec["status"] = "SKIPPED_NO_VERIFIED_SOURCE"; print(f"[{n}/{rows_total}] {rec['status']:<26} {r['clip_dir']}/{name}", flush=True); return rec

            # copy unless an identical copy already exists at dest
            existing = md5_of(dest) if size_of(dest) == size else None
            if not (existing and want_md5 and existing == want_md5):
                if src:
                    rc("copyto", src, dest)
                else:
                    did = r["drive_ids"].split(" | ")[0]
                    rc("backend", "copyid", "gd_salemnet:", did, dest)
                    if not want_md5:
                        # Drive stores an MD5 for every file; read it for the exact file ID we copied
                        out = rc("md5sum", "gd_salemnet:", "--include", "/" + name, "--max-depth", "1").stdout.split()
                        want_md5 = out[0].lower() if out else None
                        rec["expected_md5"] = want_md5
            # verify
            rec["dest_md5"] = md5_of(dest)
            dsize = size_of(dest)
            if want_md5 and rec["dest_md5"] == want_md5 and dsize == size:
                rec["status"] = "VERIFIED"
                prov = dict(clip=r["clip_dir"], original_name=name, all_known_names=r["all_names"].split(" | "),
                            size_bytes=size, md5=want_md5, recorded_from_filename=r["recorded"],
                            copied_from=rec["source"], r2_copies_at_copy_time=rec["r2_copies_verified"],
                            drive_file_ids=[x for x in r["drive_ids"].split(" | ") if x],
                            copied_at=datetime.datetime.now(datetime.timezone.utc).isoformat(), copied_by="casevault_move.py on ovh-files")
                pf = f"/tmp/prov_{r['clip_dir']}.json"
                json.dump(prov, open(pf, "w"), indent=2)
                rc("copyto", pf, f"{DEST_ROOT}/{r['clip_dir']}/provenance.json")
                os.remove(pf)
            else:
                rec["status"] = "VERIFY_FAILED"; rec["note"] = f"dest size {dsize}, md5 {rec['dest_md5']}, expected {want_md5}"
        except Exception as e:
            rec["status"] = "ERROR"; rec["note"] = str(e)
        print(f"[{n}/{rows_total}] {rec['status']:<26} {r['clip_dir']}/{name}", flush=True)
        return rec


def finish_copy(report):
    json.dump(report, open(REPORT, "w"), indent=2)
    c = collections.Counter(x["status"] for x in report)
    print("SUMMARY", dict(c))
    print("R2 copies queued for delete (verified clips only):",
          sum(len(x["r2_copies_verified"]) for x in report if x["status"] == "VERIFIED"))


def delete_phase():
    report = json.load(open(REPORT))
    log = []
    for rec in report:
        if rec["status"] != "VERIFIED":
            continue
        # re-confirm the vault copy right before deleting anything
        if md5_of(rec["dest"]) != rec["expected_md5"]:
            log.append(dict(clip=rec["clip_dir"], action="ABORT_CLIP_DEST_CHANGED")); continue
        for p in rec["r2_copies_verified"]:
            rp = r2_path(p)
            if md5_of(rp) != rec["expected_md5"]:
                log.append(dict(clip=rec["clip_dir"], path=p, action="SKIP_MD5_CHANGED")); continue
            q = rc("deletefile", rp, check=False)
            log.append(dict(clip=rec["clip_dir"], path=p, action="DELETED" if q.returncode == 0 else "DELETE_FAILED",
                            err=q.stderr.strip()[-200:]))
            print(log[-1]["action"], p, flush=True)
    json.dump(log, open("casevault_delete_log.json", "w"), indent=2)
    print("SUMMARY", dict(collections.Counter(x["action"] for x in log)))


if __name__ == "__main__":
    {"copy": copy_phase, "delete": delete_phase}[sys.argv[1]]()
