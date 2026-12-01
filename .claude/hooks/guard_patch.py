#!/usr/bin/env python3
"""PreToolUse hook for Codex `apply_patch`: block edits of protected paths.

Protected paths are the `Edit(/<path>)` rules of `permissions.ask` in .claude/settings.json,
the list that guard_bash.py reads. The file headers of the patch (`Add File`, `Update File`,
`Delete File`, `Move to`) name the edited paths relative to the cwd of the call.
Codex skips an `ask` decision, so an edit of a protected path is blocked.
"""

import json
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _shell import block  # noqa: E402
from guard_bash import glob, load_protected, project_root  # noqa: E402

HEADER = re.compile(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+?)\s*$", re.MULTILINE)


def read_patch_input():
    """Return (patch, cwd) for an apply_patch PreToolUse call, or None to allow."""
    try:
        data = json.loads(sys.stdin.read())
        if data.get("tool_name") != "apply_patch":
            return None
        patch = data["tool_input"]["command"]
        if not isinstance(patch, str):
            return None
        return patch, data.get("cwd")
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def protected_edits(patch, cwd, root):
    """Project-relative protected paths that the patch adds, changes, deletes or moves to."""
    patterns = [glob(p) for p in load_protected(root)]
    root = os.path.realpath(root)
    hits = []
    for target in HEADER.findall(patch):
        path = os.path.realpath(os.path.join(cwd, os.path.expanduser(target)))
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        if rel == ".." or rel.startswith("../"):
            continue
        if any(p.match(rel) for p in patterns) and rel not in hits:
            hits.append(rel)
    return hits


def main():
    parsed = read_patch_input()
    if parsed is None:
        return
    patch, cwd = parsed
    hits = protected_edits(patch, cwd or os.getcwd(), project_root())
    if hits:
        block(f"The patch edits protected files of the standard: {', '.join(hits)}. "
              "A change of these files needs the owner's approval: ask in the chat and let the owner make it.")


if __name__ == "__main__":
    main()
