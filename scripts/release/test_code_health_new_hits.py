"""scan.sh lists the hits of an over metric that sit on lines added since the base.

Source: 8-4-cadence proposal 6 (m_01M97WV3C6NBCBMWSWNQ4D6J6M): with 229 raw-colour
hits printed, the committer had to diff against the base by hand to find their own.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[2] / "agent-config" / "scripts" / "code-health"


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"})


class NewHitsTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        tools = self.root / "tools"
        tools.mkdir()
        for name in ("scan.sh", "ops-raw-colours.awk", "ops-hardcoded-facts.awk"):
            shutil.copy(HERE / name, tools / name)
        (tools / "baselines.env").write_text(
            "OPS_RAW_COLOURS_PLATFORM_BASELINE=1\nOPS_HARDCODED_FACTS_PLATFORM_BASELINE=0\n")
        self.scan = tools / "scan.sh"
        (self.root / "bifrost-trade-infra").mkdir()
        self.repo = self.root / "bifrost-platform"
        src = self.repo / "console" / "src"
        src.mkdir(parents=True)
        git(self.repo, "init", "-q")
        (src / "a.tsx").write_text('const a = "text-red-500";\n')
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "base")
        self.base = subprocess.run(["git", "-C", str(self.repo), "rev-parse", "HEAD"],
                                   capture_output=True, text=True, check=True).stdout.strip()

    def run_scan(self, *extra):
        return subprocess.run(["bash", str(self.scan), "--root", str(self.root), "--repo", "bifrost-platform", *extra],
                              capture_output=True, text=True)

    def test_lists_only_the_hit_added_since_base(self):
        src = self.repo / "console" / "src"
        (src / "a.tsx").write_text('const a = "text-red-500";\nconst b = "bg-blue-200";\n')
        (src / "b.tsx").write_text('const c = "text-green-300";\n')
        git(self.repo, "add", ".")
        out = self.run_scan("--base", self.base)
        self.assertEqual(out.returncode, 1, out.stderr)
        listed = out.stderr.split("new since ", 1)[1].splitlines()[1:]
        listed = [line.strip() for line in listed if line.startswith("  ")]
        self.assertEqual(listed, ["console/src/a.tsx:2: bg-blue-200", "console/src/b.tsx:1: text-green-300"])

    def test_says_so_when_the_base_is_not_in_the_clone(self):
        (self.repo / "console" / "src" / "b.tsx").write_text('const c = "text-green-300";\n')
        git(self.repo, "add", ".")
        out = self.run_scan("--base", "0" * 40)
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("is not in this clone", out.stderr)

    def test_no_base_and_no_origin_lists_nothing(self):
        (self.repo / "console" / "src" / "b.tsx").write_text('const c = "text-green-300";\n')
        git(self.repo, "add", ".")
        out = self.run_scan()
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertNotIn("new since", out.stderr)


if __name__ == "__main__":
    unittest.main()
