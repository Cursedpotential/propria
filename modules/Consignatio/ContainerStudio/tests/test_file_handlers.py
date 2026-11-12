# Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
"""Container-level file tree and preview with the file handlers (owner request 2026-11-04 20:04 EST).

> _Byline: Claude Code · Opus 5.5 · 2026-11-04_
"""
from __future__ import annotations

import gzip
import io
import sqlite3
import tarfile
import zipfile
from email.message import EmailMessage
from pathlib import Path

from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.preview import kind_of
from test_workspace import config, store


def _xlsx() -> bytes:
    buf = io.BytesIO()
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{main}"><sheets><sheet name="Calls" sheetId="1"/></sheets></workbook>')
        z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{main}"><si><t>Number</t></si><si><t>Minutes</t></si></sst>')
        z.writestr("xl/worksheets/sheet1.xml",
                   f'<worksheet xmlns="{main}"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
                   f'<row r="2"><c r="A2"><v>8105551212</v></c><c r="B2"><v>14</v></c></row></sheetData></worksheet>')
    return buf.getvalue()


def _docx() -> bytes:
    buf = io.BytesIO()
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body><w:p><w:r><w:t>Parenting time</w:t></w:r></w:p>'
                                        f'<w:p><w:r><w:t>Friday at 6</w:t></w:r></w:p></w:body></w:document>')
    return buf.getvalue()


def mixed_folder(root: Path) -> Path:
    d = root / "Mixed export"
    d.mkdir()
    (d / "calls.csv").write_text("number,minutes\n8105551212,14\n", encoding="utf-8")
    (d / "calls.xlsx").write_bytes(_xlsx())
    (d / "order.docx").write_bytes(_docx())
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = "Matt Salem <matt.salem85@gmail.com>", "court@example.org", "Exchange"
    msg.set_content("See attached.")
    msg.add_attachment(b"%PDF-1.4", maintype="application", subtype="pdf", filename="order.pdf")
    (d / "mail.eml").write_bytes(msg.as_bytes())
    con = sqlite3.connect(d / "sms.db")
    con.execute("CREATE TABLE message (id INTEGER, text TEXT)")
    con.execute("INSERT INTO message VALUES (1, 'hello')")
    con.commit()
    con.close()
    with tarfile.open(d / "backup.tar.gz", "w:gz") as tar:
        data = b"notes inside a tar"
        info = tarfile.TarInfo("inner/notes.txt")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    (d / "log.txt.gz").write_bytes(gzip.compress(b"gzipped log line"))
    return d


def test_kinds_cover_the_vault_types():
    assert [kind_of(n) for n in ("a.csv", "a.xlsx", "a.eml", "a.db", "a.docx", "a.tar.gz", "a.tgz", "a.gz", "a.zip",
                                 "a.mbox", "a.heic", "a.mov")] == [
        "table", "table", "email", "sqlite", "document", "archive", "archive", "archive", "archive", "text", "image", "video"]


def test_container_tree_and_every_handler(tmp_path):
    folder = mixed_folder(tmp_path)
    ws, _ = store(tmp_path)
    app = create_app(config=config(tmp_path), workspace=ws, scan_roots={"vault": folder})
    with TestClient(app) as client:
        scan = client.post("/api/scans", json={"root_id": "vault", "provider": "generic"})
        scan.raise_for_status()
        cid = scan.json()["candidate_container_ids"][0]
        tree = client.get(f"/api/containers/{cid}/tree").json()
        paths = {e["path"]: e for e in tree["entries"]}
        assert "backup.tar.gz/inner/notes.txt" in paths and "log.txt.gz/log.txt" in paths
        assert not tree["unreadable"]

        def preview(path, entry=""):
            response = client.get(f"/api/containers/{cid}/preview", params={"path": path, "entry": entry})
            assert response.status_code == 200, response.text
            return response.json()

        assert preview("calls.csv")["table"]["rows"] == [["8105551212", "14"]]
        sheet = preview("calls.xlsx")["table"]
        assert sheet["columns"] == ["Number", "Minutes"] and sheet["rows"] == [["8105551212", "14"]] and sheet["sheet"] == "Calls"
        mail = preview("mail.eml")["email"]
        assert mail["headers"]["Subject"] == "Exchange" and mail["text"].strip() == "See attached."
        assert mail["attachments"] == [{"name": "order.pdf", "type": "application/pdf", "size": 8}]
        db = preview("sms.db")["sqlite"]["tables"][0]
        assert db["name"] == "message" and db["count"] == 1 and db["rows"] == [["1", "hello"]]
        assert preview("order.docx")["text"] == "Parenting time\nFriday at 6"
        assert preview("backup.tar.gz", "inner/notes.txt")["text"] == "notes inside a tar"
        assert preview("log.txt.gz", "log.txt")["text"] == "gzipped log line"
        raw = client.get(f"/api/containers/{cid}/raw", params={"path": "backup.tar.gz", "entry": "inner/notes.txt"})
        assert raw.status_code == 200 and raw.content == b"notes inside a tar"
        # Refusals: not a member, unsafe entry, unknown container.
        assert client.get(f"/api/containers/{cid}/preview", params={"path": "../etc/passwd"}).status_code == 403
        assert client.get(f"/api/containers/{cid}/preview",
                          params={"path": "backup.tar.gz", "entry": "../x"}).status_code == 403
        assert client.get("/api/containers/ctr_missing/tree").status_code == 404
