"""Strict streaming XML well-formedness check: XML on stdin, one JSON object on stdout.

Same logic as lint_backup in server/tools/repair/sms_backup.py, without the SMS-specific names:
  ok:    {"ok": true, "root": tag, "root_attributes": {...}, "children": {tag: count}}
  error: {"ok": false, "error": {"message", "line", "column"}, "children_before_error": {tag: count}}
Strict means lxml without recovery; huge values are allowed because one attribute can be many megabytes.
Exit code 0 whenever the check ran (a broken file is a result, not a failure).
"""
import json
import sys

from lxml import etree


def lint(source):
    counts = {}
    root = None
    depth = 0
    try:
        for event, element in etree.iterparse(source, events=("start", "end"), recover=False, huge_tree=True,
                                              resolve_entities=False, no_network=True):
            if event == "start":
                if root is None:
                    root = element
                depth += 1
                continue
            depth -= 1
            if depth == 1:
                counts[element.tag] = counts.get(element.tag, 0) + 1
                element.clear()
                while element.getprevious() is not None:
                    del root[0]
    except etree.XMLSyntaxError as exc:
        line, column = exc.position
        return {"ok": False, "error": {"message": exc.msg, "line": line, "column": column},
                "children_before_error": counts}
    if root is None:
        return {"ok": False, "error": {"message": "The file has no XML root element", "line": 0, "column": 0},
                "children_before_error": counts}
    return {"ok": True, "root": root.tag, "root_attributes": dict(root.attrib), "children": counts}


if __name__ == "__main__":
    json.dump(lint(sys.stdin.buffer), sys.stdout)
