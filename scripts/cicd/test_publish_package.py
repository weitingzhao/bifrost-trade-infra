"""pipeline-publish-package.yaml's publish step, run as it stands against a stand-in for Gitea's packages."""
import http.server
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PIPELINE = next(d for d in yaml.safe_load_all((ROOT / "k8s/cicd/tekton/pipeline-publish-package.yaml").read_text())
                if d["kind"] == "Pipeline")
TASK = next(t for t in PIPELINE["spec"]["tasks"] if t["name"] == "publish")
SCRIPT = TASK["taskSpec"]["steps"][0]["script"]


def packed(**about):
    raw, out = json.dumps(about).encode(), io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        info = tarfile.TarInfo("package/package.json")
        info.size = len(raw)
        tar.addfile(info, io.BytesIO(raw))
    return out.getvalue()


class Publish(unittest.TestCase):
    def setUp(self):
        self.files = files = {}
        self.puts = puts = []

        class Gitea(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def answer(self, code, body=b""):
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self.answer(200, files[self.path]) if self.path in files else self.answer(404)

            def do_PUT(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                puts.append(self.headers.get("Authorization"))
                if self.path in files:
                    return self.answer(409)
                files[self.path] = body
                self.answer(201)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Gitea)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "username").write_text("bifrost-packages")
        (self.dir / "password").write_text("the-token")

    def publish(self, data, credentials=None, link=False):
        package = self.dir / "package.tgz"
        package.unlink(missing_ok=True)
        package.symlink_to(data) if link else package.write_bytes(data)
        done = subprocess.run([sys.executable, "-c", SCRIPT], capture_output=True, text=True, env={
            "PATH": os.environ["PATH"], "REPO": "bifrost-x", "PACKAGE": str(package),
            "GITEA": f"http://127.0.0.1:{self.server.server_port}", "CREDENTIALS": str(credentials or self.dir)})
        self.assertNotIn("the-token", done.stdout + done.stderr)
        return done

    PATH = "/api/packages/bifrost-packages/generic/bifrost-x/0.0.1/bifrost-x.tgz"

    def test_a_new_version_is_published(self):
        data = packed(name="bifrost-x", version="0.0.1")
        done = self.publish(data)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.files, {self.PATH: data})
        self.assertTrue(self.puts[0].startswith("Basic "))

    def test_a_published_version_is_not_replaced(self):
        first = packed(name="bifrost-x", version="0.0.1")
        self.publish(first)
        done = self.publish(packed(name="bifrost-x", version="0.0.1", description="changed"))
        self.assertEqual(done.returncode, 0)
        self.assertIn("raise package.json's version", done.stdout)
        self.assertEqual((self.files, len(self.puts)), ({self.PATH: first}, 1))

    def test_a_private_package_is_not_published(self):
        done = self.publish(packed(name="bifrost-x", version="0.0.1", private=True), credentials=self.dir / "none")
        self.assertEqual((done.returncode, self.puts), (0, []))

    def test_without_the_secret_it_says_so(self):
        done = self.publish(packed(name="bifrost-x", version="0.0.1"), credentials=self.dir / "none")
        self.assertEqual(done.returncode, 1)
        self.assertIn("gitea-packages", done.stderr)

    def test_a_file_that_is_no_package_is_refused(self):
        for data in (b"x", packed(name="bifrost-x", version="../1"), packed(name="bifrost-x")):
            self.assertEqual(self.publish(data).returncode, 1)
        self.assertNotEqual(self.publish(self.dir / "password", link=True).returncode, 0)
        self.assertEqual(self.puts, [])

    def test_the_repository_code_never_holds_the_token(self):
        holders = [t["name"] for t in PIPELINE["spec"]["tasks"] if "gitea-packages" in json.dumps(t)]
        self.assertEqual(holders, ["publish"])
        self.assertNotIn("npm", SCRIPT)


if __name__ == "__main__":
    unittest.main()
