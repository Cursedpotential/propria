"""Share the extraction language pipeline across requests."""

from threading import Lock

_pipeline = None
_lock = Lock()


def chat_nlp(text: str):
    global _pipeline
    with _lock:
        if _pipeline is None:
            import spacy

            _pipeline = spacy.load("en_core_web_sm")
        return _pipeline(text)
