"""ISSUE-121, 2026-12-03: dispatch's unconditional -m/-c duplicated explicit caller choices.

Run the script's argument construction in bash without starting Codex or reading credentials.
"""
import os
import pathlib
import subprocess
import unittest


SCRIPT = pathlib.Path(__file__).with_name('dispatch.sh').read_text()
OPTIONS = SCRIPT.split('# Explicit model/config options win.', 1)[1].split('# codex exec reads stdin', 1)[0]
OPTIONS = OPTIONS[OPTIONS.index('model_args=()'):]


def options(args=(), overrides=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith('BIFROST_CODEX_')}
    env.update(overrides or {})
    command = 'set -euo pipefail\n' + OPTIONS + '\nprintf "%s\\0" ${model_args[@]+"${model_args[@]}"} ${effort_args[@]+"${effort_args[@]}"} "$@"'
    result = subprocess.run(['bash', '-c', command, 'dispatch-model', *args], env=env,
                            check=True, capture_output=True)
    return [v.decode() for v in result.stdout.split(b'\0') if v]


class DispatchModel(unittest.TestCase):
    def test_defaults_and_grade_environment(self):
        self.assertEqual(options(), ['-m', 'gpt-6-astra', '-c', 'model_reasoning_effort=high'])
        self.assertEqual(options(overrides={'BIFROST_CODEX_MODEL': 'selected-model', 'BIFROST_CODEX_EFFORT': 'medium'}),
                         ['-m', 'selected-model', '-c', 'model_reasoning_effort=medium'])

    def test_explicit_options_win_without_duplicate_defaults(self):
        for model in (['-m', 'explicit'], ['--model', 'explicit'], ['--model=explicit'], ['-mexplicit']):
            for effort in (['-c', 'model_reasoning_effort=low'], ['--config=model_reasoning_effort=low'],
                           ['-cmodel_reasoning_effort=low']):
                args = model + effort
                self.assertEqual(options(args), args)

    def test_unrelated_config_keeps_defaults(self):
        args = ['-c', 'other=true']
        self.assertEqual(options(args)[-2:], args)
        self.assertIn('model_reasoning_effort=high', options(args))


if __name__ == '__main__':
    unittest.main()
