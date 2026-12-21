"""Provision pinned public benchmark inputs inside the existing model mount."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

HF_TOKEN_ENV = "BEHAVIORAL_DATASET_HF_TOKEN"


@dataclass(frozen=True)
class Corpus:
    revision: str
    base_url: str
    files: tuple[str, ...]
    labels: str
    authorization: str | None = None


CORPORA = {
    "CGA": Corpus(
        "wiki-v1",
        "https://zissou.infosci.cornell.edu/convokit/datasets/conversations-gone-awry-corpus",
        ("v1.zip",),
        "Paired Wikipedia conversations annotated for personal attacks",
    ),
    "lad-multiturn-adversarial": Corpus(
        "2f0dc33a043d4add8362c8ec99a3baa84dcf9eed",
        "https://huggingface.co/datasets/pskulkarni/lad-multiturn-adversarial/resolve/"
        "2f0dc33a043d4add8362c8ec99a3baa84dcf9eed/data",
        ("test-00000-of-00001.json", "train-00000-of-00001.json"),
        "Synthetic LLM dialogue phases for defensive benchmarking",
        "huggingface",
    ),
    "diplomacy_detection": Corpus(
        "c28c0870a639f6f388c87d4f8eaf685e64bfb1a6",
        "https://raw.githubusercontent.com/DenisPeskoff/2020_acl_diplomacy/"
        "c28c0870a639f6f388c87d4f8eaf685e64bfb1a6/data",
        ("train.jsonl", "validation.jsonl", "test.jsonl"),
        "Sender-annotated intent and receiver-annotated perception",
    ),
    "real_life_trial_deception": Corpus(
        "2016",
        "https://web.eecs.umich.edu/~mihalcea/downloads",
        ("RealLifeDeceptionDetection.2016.zip",),
        "Research annotations for trial clips with transcripts and gestures",
    ),
    "MELD": Corpus(
        "e8cedf27b5d2877e198332c957127e16eb214afe",
        "https://raw.githubusercontent.com/declare-lab/MELD/"
        "e8cedf27b5d2877e198332c957127e16eb214afe/data/MELD",
        ("train_sent_emo.csv", "dev_sent_emo.csv", "test_sent_emo.csv"),
        "Per-utterance sentiment and emotion in multi-party dialogue",
    ),
}


class _ProviderRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        current, destination = urlsplit(req.full_url), urlsplit(newurl)
        if redirected and (current.scheme, current.netloc) != (destination.scheme, destination.netloc):
            redirected.remove_header("Authorization")
        return redirected


def _download(url: str, target: Path, token: str | None) -> None:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    with build_opener(_ProviderRedirect()).open(Request(url, headers=headers), timeout=60) as response:
        expected_size = response.headers.get("Content-Length")
        partial = None
        try:
            with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".corpus-", delete=False) as stream:
                partial = Path(stream.name)
                shutil.copyfileobj(response, stream)
                stream.flush()
                if expected_size is not None and stream.tell() != int(expected_size):
                    raise OSError("Incomplete dataset download")
                if not stream.tell() or response.headers.get_content_type() == "text/html":
                    raise OSError("Provider did not return a dataset artifact")
            os.chmod(partial, 0o644)
            os.replace(partial, target)
        finally:
            if partial is not None:
                partial.unlink(missing_ok=True)


def inventory(root: Path) -> list[dict]:
    """Report registered corpora and their installed files without contacting providers."""
    rows = []
    for name, corpus in CORPORA.items():
        path = root / "benchmarks" / name / corpus.revision
        present = [filename for filename in corpus.files if (path / filename).is_file()]
        status = "installed" if len(present) == len(corpus.files) else "not_installed"
        if corpus.authorization and status != "installed":
            status = "authorization_required"
        rows.append({
            "id": name, "revision": corpus.revision, "status": status, "labels": corpus.labels,
            "authorization_setting": HF_TOKEN_ENV if corpus.authorization else None,
            "files": [{"name": filename, "source": f"{corpus.base_url}/{filename}",
                       "bytes": (path / filename).stat().st_size if filename in present else None}
                      for filename in corpus.files],
        })
    return rows


def install(root: Path) -> list[dict]:
    """Install explicitly selected benchmark data. Never run inference."""
    token = os.environ.get(HF_TOKEN_ENV, "").strip()
    for name, corpus in CORPORA.items():
        if corpus.authorization and not token:
            continue
        path = root / "benchmarks" / name / corpus.revision
        path.mkdir(parents=True, exist_ok=True)
        for filename in corpus.files:
            target = path / filename
            if target.is_file():
                continue
            try:
                _download(f"{corpus.base_url}/{filename}", target, token if corpus.authorization else None)
            except HTTPError as error:
                if not corpus.authorization or error.code not in (401, 403):
                    raise
                break
    return inventory(root)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, default=os.environ.get("BEHAVIORAL_MODEL_DIR"))
    parser.add_argument("--install", action="store_true", help="Download available sources without running a model")
    parser.add_argument("--verify", action="store_true", help="Print hashes of installed source files")
    args = parser.parse_args()
    if args.model_dir is None:
        parser.error("Set BEHAVIORAL_MODEL_DIR or pass --model-dir")
    rows = install(args.model_dir) if args.install else inventory(args.model_dir)
    if args.verify:
        for row in rows:
            for file in row["files"]:
                if file["bytes"] is not None:
                    source = args.model_dir / "benchmarks" / row["id"] / row["revision"] / file["name"]
                    with source.open("rb") as stream:
                        file["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
