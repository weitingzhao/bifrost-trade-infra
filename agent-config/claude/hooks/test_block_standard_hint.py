"""block-standard-hint.py: the misses of the blocks an edit touches, from the scanner of the checkout the file sits in
(2026-12-08, BRIEF-SPEC 5k: the alignment of every line's blocks is long work and is shown where the work is)."""
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('hint', os.path.join(HERE, 'block-standard-hint.py'))
hint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hint)

SCANNER = '''
STANDARD = ('tab', 'ask-said')
def block_standard(registry, path):
    out = []
    for b in registry['blocks']:
        if len(b.get('name', '')) > 14:
            out.append((path, 1, b['line'] + '/' + b['id'] + ': tab'))
        if b.get('ask_source') != 'said':
            out.append((path, 1, b['line'] + '/' + b['id'] + ': ask-said'))
    return out, len(registry['blocks']) * 2
'''


class BlockStandardHint(unittest.TestCase):
    def setUp(self):
        self.top = tempfile.mkdtemp()
        subprocess.run(['git', 'init', '-q', self.top], check=True)
        os.makedirs(os.path.join(self.top, 'scripts/ui-blocks'))
        os.makedirs(os.path.join(self.top, 'console/src/pages/brief'))
        open(os.path.join(self.top, 'scripts/ui-blocks/scan.py'), 'w').write(SCANNER)
        json.dump({'blocks': [
            {'id': 'x-long', 'line': 'x-line', 'name': 'A name far longer than a tab', 'ask_source': 'said'},
            {'id': 'x-ok', 'line': 'x-line', 'name': 'Short', 'ask_source': 'said'},
            {'id': 'y-guess', 'line': 'y-line', 'name': 'Short', 'ask_source': 'guessed'},
        ]}, open(os.path.join(self.top, 'console/ui-blocks.json'), 'w'))
        self.ts = os.path.join(self.top, 'console/src/pages/brief/xBlocks.ts')
        open(self.ts, 'w').write("export const X = defineBlocks('x-long', 'x-ok')\n")

    def run_hint(self, path, text='x', session='s1'):
        return hint.hint({'tool_name': 'Edit', 'session_id': session + self.top[-6:], 'tool_input': {'file_path': path, 'new_string': text}})

    def test_names_the_misses_of_the_file_blocks_and_the_line_address(self):
        out = self.run_hint(self.ts)
        self.assertIn('x-long（x-line）：tab 短名', out)
        self.assertNotIn('x-ok', out)
        self.assertNotIn('y-guess', out)
        self.assertIn('#brief?b=sdk-alignment&line=x-line', out)

    def test_once_per_session_until_the_misses_change(self):
        self.assertIsNotNone(self.run_hint(self.ts, session='s2'))
        self.assertIsNone(self.run_hint(self.ts, session='s2'))

    def test_names_a_block_in_no_summary(self):
        # Origin: 2026-12-09, sdk-widget-shell/I40: blocks in no summary rose 17 to 26 in a day, all new, and nothing
        # said so while they were written.
        self.assertNotIn('Summary', self.run_hint(self.ts, session='s4') or '')
        with open(os.path.join(self.top, 'scripts/ui-blocks/scan.py'), 'a') as f:
            f.write("def blocks_no_summary(registry, path):\n    return [(path, 1, b['line'] + ': ' + b['id']) for b in registry['blocks'] if b['id'] == 'x-ok']\n")
        self.assertIn('x-ok（x-line）：出现在某个 Summary 上', self.run_hint(self.ts, session='s5'))

    def test_registry_edit_names_the_blocks_in_the_written_text(self):
        out = self.run_hint(os.path.join(self.top, 'console/ui-blocks.json'), '"id": "y-guess"', session='s3')
        self.assertIn('y-guess（y-line）', out)
        self.assertNotIn('x-long', out)

    def test_other_files_and_old_scanners_say_nothing(self):
        self.assertIsNone(self.run_hint(os.path.join(self.top, 'README.md'), session='s4'))
        open(os.path.join(self.top, 'scripts/ui-blocks/scan.py'), 'w').write('STANDARD = ()\n')
        self.assertIsNone(self.run_hint(self.ts, session='s5'))


if __name__ == '__main__':
    unittest.main()
