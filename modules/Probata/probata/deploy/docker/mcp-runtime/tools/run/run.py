"""Run one command with arguments: stdin and stdout pass straight through, the exit code is the command's.

Parameters arrive as environment variables: TOOL_PARAM_COMMAND (required), TOOL_PARAM_ARGS (JSON array of strings).
No shell is involved, so nothing in the arguments is interpreted.
"""
import json
import os
import subprocess
import sys


def main():
    command = os.environ.get("TOOL_PARAM_COMMAND", "")
    if not command:
        sys.stderr.write("run: parameter command is required\n")
        return 2
    raw = os.environ.get("TOOL_PARAM_ARGS", "[]")
    try:
        args = json.loads(raw)
    except json.JSONDecodeError as exc:
        sys.stderr.write(f"run: args is not a JSON array: {exc}\n")
        return 2
    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
        sys.stderr.write("run: args must be a JSON array of strings\n")
        return 2
    try:
        return subprocess.run([command, *args]).returncode
    except OSError as exc:
        sys.stderr.write(f"run: cannot start {command}: {exc}\n")
        return 127


if __name__ == "__main__":
    sys.exit(main())
