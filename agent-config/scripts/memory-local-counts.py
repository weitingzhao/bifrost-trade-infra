#!/usr/bin/env python3
"""Count this machine's own memory files for LAW-18 s1.

A file counts once; index files (MEMORY.md) do not. without_entry is how many
of those files name no entry of the platform memory store, matched by source
"<harness>:<file name>". Prints the body report_local_memory_counts takes:

    {"counts": [{"host": "Visions-MBP", "harness": "claude", "files": N, "without_entry": M}, ...]}

    python3 memory-local-counts.py --index memories.json [--host NAME]

--index is the answer of get_memories with no arguments (the store's index).
"""
import argparse
import json
import platform
import re
import sys
from pathlib import Path

HOME = Path.home()
INDEX_FILES = {"MEMORY.md"}


def harness_files(home):
    """{harness: [file names]} of this machine's own memory files."""
    claude = [p.name for p in sorted(home.glob(".claude/projects/*/memory/*.md")) if p.name not in INDEX_FILES]
    codex_dir = home / ".codex/memories"
    codex = [p.name for p in sorted(codex_dir.iterdir()) if p.is_file() and p.name not in INDEX_FILES] if codex_dir.is_dir() else []
    return {"claude": claude, "codex": codex}


def sources(index):
    entries = index.get("memories") or index.get("entries") or []
    return {e.get("source") for e in entries if e.get("source")}


def counts(host, files_by_harness, known):
    out = []
    for harness, files in files_by_harness.items():
        missing = sum(1 for f in files if f"{harness}:{f}" not in known)
        out.append({"host": host, "harness": harness, "files": len(files), "without_entry": missing})
    return out


def default_host():
    name = platform.node().split(".")[0]
    return re.sub(r"[^A-Za-z0-9._-]", "-", name)[:63] or "unknown"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--index", type=Path, required=True)
    ap.add_argument("--host", default=default_host())
    ap.add_argument("--home", type=Path, default=HOME)
    args = ap.parse_args(argv)
    known = sources(json.loads(args.index.read_text()))
    print(json.dumps({"counts": counts(args.host, harness_files(args.home), known)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
