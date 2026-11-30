"""The release window's self-description (scripts/release/admission.yaml) is reconciled with what it describes.

Origin: 2026-11-30, capabilities gap #4 (LAW-10): the window had no self-description, so a session learned
its refusals by being refused. Same reconciliation as scripts/landing/test_admission.py: a refusal the
release-window task says without an entry here, or a quoted sentence no longer in its file, turns CI red.
"""
import pathlib
import re
import unittest

import yaml

HERE = pathlib.Path(__file__).resolve().parent
INFRA = HERE.parents[1]
DOC = yaml.safe_load((HERE / "admission.yaml").read_text())
TASK = (INFRA / DOC["checked_by"]).read_text()


def said(text):
    return sorted(set(re.findall(r"""f?["'](REFUSED: [^"']+)["']""", text)))


class WindowAdmissionIsTheTask(unittest.TestCase):
    def test_every_refusal_the_task_says_has_an_entry(self):
        """Positive control: the task says refusals at all, and each one is described."""
        sentences = said(TASK)
        self.assertGreaterEqual(len(sentences), 5)
        matches = [r["match"] for r in DOC["refusals"]]
        self.assertEqual([s for s in sentences if not any(s.startswith(m) for m in matches)], [])

    def test_an_undescribed_refusal_is_found(self):
        """Negative control for the test above: a new sentence in the task is caught."""
        sentences = said(TASK + '\n                return "REFUSED: the window is on fire"\n')
        matches = [r["match"] for r in DOC["refusals"]]
        self.assertEqual([s for s in sentences if not any(s.startswith(m) for m in matches)],
                         ["REFUSED: the window is on fire"])

    def test_every_entry_is_something_the_task_says(self):
        for r in DOC["refusals"]:
            self.assertIn(r["match"], TASK, r["match"])
            self.assertIn(r["kind"], ("you", "system", "wall"), r["match"])

    def test_every_quoted_sentence_of_bring_is_in_its_checking_file(self):
        for b in DOC["bring"]:
            w = b["refused_with"]
            if w.get("file") == "none" or w.get("repo"):
                continue  # the platform's own check: reconciled by the platform's tests, not here
            self.assertIn(w["says"], (INFRA / (w.get("file") or DOC["checked_by"])).read_text(), b["id"])

    def test_it_says_what_it_is(self):
        for key in ("format", "tool", "about", "owner", "task", "how", "bring", "refusals", "must_answer"):
            self.assertTrue(DOC.get(key), key)
        self.assertEqual(DOC["format"], "station.requires/v1")


if __name__ == "__main__":
    unittest.main()
