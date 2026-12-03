"""Streaming XML repair: XML on stdin, recovered XML on stdout, problems as JSON lines on stderr.

Same logic as write_recovered_backup in server/tools/repair/sms_backup.py, without the SMS root check and the
source-identity processing instruction. The input is read and the output written one top-level record at a time.
Each problem the recovering parser got past is one line on stderr: {"line", "column", "message"}.
Exit 0 when a document was written (problems or not); exit 1 with a {"fatal": ...} line when none could be.
"""
import json
import sys

from lxml import etree


def repair(source, output):
    parser = etree.iterparse(source, events=("start", "end", "comment", "pi"),
                             recover=True, huge_tree=True, resolve_entities=False, no_network=True)
    from contextlib import ExitStack
    with etree.xmlfile(output, encoding="utf-8") as writer, ExitStack() as document:
        writer.write_declaration()
        root = None
        depth = 0
        root_text_written = False
        for event, element in parser:
            if event == "start":
                if root is None:
                    root = element
                    document.enter_context(writer.element(element.tag, element.attrib, nsmap=element.nsmap))
                depth += 1
                continue
            if event == "end":
                depth -= 1
                if depth == 0:
                    if not root_text_written and element.text:
                        writer.write(element.text)
                    document.close()
                    continue
            if event in {"comment", "pi"} and depth == 0:
                writer.write(element)
            elif depth == 1 and element.getparent() is root:
                if not root_text_written:
                    if root.text:
                        writer.write(root.text)
                    root_text_written = True
                writer.write(element)
                element.clear()
                while element.getprevious() is not None:
                    del root[0]
        if root is None:
            raise ValueError("The input has no recoverable XML document")
    return [{"line": e.line, "column": e.column, "message": e.message} for e in parser.error_log]


if __name__ == "__main__":
    try:
        problems = repair(sys.stdin.buffer, sys.stdout.buffer)
    except (etree.LxmlError, ValueError) as exc:
        sys.stderr.write(json.dumps({"fatal": str(exc)}) + "\n")
        sys.exit(1)
    for problem in problems:
        sys.stderr.write(json.dumps(problem) + "\n")
