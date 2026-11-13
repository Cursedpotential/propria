"""Cutover step: make 3.3.4 exports importable on 4.0.1, splitting files over 3.5 GB (runs on ovh-files as root).

Byline: Claude Code · Opus 5.5 · 2026-11-13. Patches found by the 2026-11-12 rehearsal:
- DEFINE ACCESS ... KEY '[REDACTED]': 3.3.4 redacts the JWT key; each access gets one new random key, used for
  KEY and ISSUER KEY (4.0.1 requires them equal for HS512). Existing sessions sign in again.
- fn::remember: 4.0 refuses `<|5,40|> $payload.embedding`; the vector is bound to $qvec first.
- fn::todo_close: `$before` is protected in 4.0; renamed $prev_row.
- POST /import is capped at 4 GiB, so big files are split on line boundaries; each part starts with OPTION IMPORT;.
Input: final-20261113/<ns>__<db>.surql. Output: final-20261113/import/<ns>__<db>.partNN.surql and patches.log.
"""
import glob, os, re, secrets

SRC = "/data/probata/exchange/surreal-docs/final-20261113"
DST = SRC + "/import"
LIMIT = 3_500_000_000
os.makedirs(DST, exist_ok=True)
log = open(DST + "/patches.log", "w")


def patch(line, name):
    if line.startswith("DEFINE ACCESS") and "'[REDACTED]'" in line:
        key = secrets.token_hex(64)
        log.write(f"{name}: new key for {line.split()[2]}\n")
        return line.replace("'[REDACTED]'", "'" + key + "'")
    if line.startswith("DEFINE FUNCTION fn::remember(") and "$payload.embedding" in line:
        new = line.replace("LET $words = fn::claim_words($claim);",
                           "LET $words = fn::claim_words($claim); LET $qvec = $payload.embedding;", 1)
        new = re.sub(r"<\|5,\s*40\|>\s*\$payload\.embedding", "<|5,40|> $qvec", new)
        log.write(f"{name}: fn::remember patched ({'ok' if new != line and '$qvec' in new else 'NO CHANGE'})\n")
        return new
    if line.startswith("DEFINE FUNCTION fn::todo_close(") and "$before" in line:
        log.write(f"{name}: fn::todo_close patched\n")
        return line.replace("$before", "$prev_row")
    return line


for src in sorted(glob.glob(SRC + "/*__*.surql")):
    name = os.path.basename(src)[:-len(".surql")]
    part, size, out = 0, 0, None
    def open_part():
        global out, size
        if out: out.close()
        out = open(f"{DST}/{name}.part{part:02d}.surql", "w", encoding="utf-8")
        size = 0
        if part:
            out.write("OPTION IMPORT;\n")
    open_part()
    with open(src, encoding="utf-8") as f:
        for line in f:
            if size + len(line) > LIMIT and size > 0:
                part += 1; open_part()
            line = patch(line, name)
            out.write(line); size += len(line.encode("utf-8"))
    out.close()
    log.write(f"{name}: {part + 1} part(s)\n"); log.flush()
log.close()
print(open(DST + "/patches.log").read())
