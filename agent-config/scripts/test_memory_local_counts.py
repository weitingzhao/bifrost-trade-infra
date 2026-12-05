"""memory-local-counts.py counts memory files for LAW-18 s1.

Origin: LAW-18 s1 (2026-12-01): the report endpoint went live with no script
on the machines to fill it.
"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("mlc", HERE / "memory-local-counts.py")
mlc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mlc)


class MemoryLocalCounts(unittest.TestCase):
    def test_counts_files_once_skips_index_and_matches_by_source(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            mem = home / ".claude/projects/p/memory"
            mem.mkdir(parents=True)
            for name in ("MEMORY.md", "a.md", "b.md"):
                (mem / name).write_text("x")
            files = mlc.harness_files(home)
            self.assertEqual(files, {"claude": ["a.md", "b.md"], "codex": []})
            got = mlc.counts("h", files, mlc.sources({"memories": [{"source": "claude:a.md"}]}))
            self.assertEqual(got, [{"host": "h", "harness": "claude", "files": 2, "without_entry": 1},
                                   {"host": "h", "harness": "codex", "files": 0, "without_entry": 0}])


if __name__ == "__main__":
    unittest.main()
