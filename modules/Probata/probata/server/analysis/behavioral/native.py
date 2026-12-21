"""Read-only CPU inference for the pinned behavioral model bundle."""
import json
import os
from pathlib import Path
from threading import Lock

_LOCK = Lock()
_HEADS = ("multilabel", "sentiment", "darvo", "boundary", "nli")


def _head(directory, head, rows, hypothesis, *, documented_labels=None):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    config = json.loads((directory / "config.json").read_bytes())
    tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    session = ort.InferenceSession(str(directory / "cpu.onnx"), sess_options=options,
                                   providers=["CPUExecutionProvider"])
    labels = config.get("id2label", {})
    if documented_labels is not None:
        labels = documented_labels["labels"]
        label_source = documented_labels["source"]
        if not label_source or not all(isinstance(label, str) and label.strip() for label in labels.values()):
            raise ValueError("Invalid documented output labels")
    for row in rows:
        pair = hypothesis if head == "nli" else None
        if head == "nli" and not pair:
            yield {"abstain": "missing hypothesis"}
            continue
        author = row.get("direction")
        premise = row["body"]
        if pair:
            premise = 'Author says to recipient: "' + premise + '"'
        encoded = tokenizer.encode(premise, pair)
        if len(encoded.ids) > config.get("max_position_embeddings", 512):
            yield {"abstain": "target exceeds model window", "direction": author}
            continue
        features = {"input_ids": encoded.ids, "attention_mask": encoded.attention_mask,
                    "token_type_ids": encoded.type_ids}
        values = session.run(None, {i.name: np.array([features[i.name]], dtype=np.int64)
                                    for i in session.get_inputs()})[0][0]
        if not np.isfinite(values).all():
            yield {"abstain": "invalid logits"}
            continue
        if head == "darvo":
            yield {"regression": float(values.item()), "abstain": "episode sequence unverified"}
            continue
        if head == "multilabel":
            scores = 1 / (1 + np.exp(-values))
        else:
            exps = np.exp(values - values.max())
            scores = exps / exps.sum()
        if documented_labels is not None and (
            set(labels) != {str(i) for i in range(len(scores))} or len(set(labels.values())) != len(scores)
        ):
            raise ValueError("Documented output labels do not match the model")
        result = {"scores": {labels.get(str(i), str(i)): float(v) for i, v in enumerate(scores)}}
        if documented_labels is not None:
            result["label_source"] = label_source
        if head in ("multilabel", "boundary") and documented_labels is None:
            result["abstain"] = "label mapping unverified"
        elif head == "boundary":
            result["abstain"] = "boundary applicability and thresholds unverified"
        elif head == "multilabel":
            result["abstain"] = "decision thresholds unverified"
        yield result


def score_page(rows, hypothesis):
    """Only one model in memory at a time. Never average unrelated labels."""
    root = Path(os.environ["BEHAVIORAL_MODEL_DIR"])
    manifest = json.loads((root / "manifest.json").read_bytes())
    results = [{} for _ in rows]
    with _LOCK:
        for head in _HEADS:
            spec = manifest[head]
            try:
                scores = list(_head(root / spec["directory"], head, rows, hypothesis,
                                    documented_labels=spec.get("documented_labels")))
            except Exception as error:
                scores = [{"abstain": "inference unavailable", "error": type(error).__name__}] * len(rows)
            for item, output in zip(results, scores, strict=True):
                item[head] = {"model": spec["model"], "revision": spec["revision"],
                              "calibrated": False, "precision": spec.get("precision"),
                              "onnx_sha256": spec.get("onnx_sha256"),
                              "weights_sha256": spec.get("weights_sha256"), **output}
    return results
