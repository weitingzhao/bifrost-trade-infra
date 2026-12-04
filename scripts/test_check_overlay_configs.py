"""check_overlay_configs.py: load_strict() must report duplicate mapping keys, problems() must flag a bad overlay.

Origin: 2026-12-04, scripts/check_overlay_configs.py had no tests (local 4090 trial, 11-station/I43).
"""
import importlib.util
import pathlib
import sys
import tempfile
import unittest

try:  # the real core when this repo sits beside bifrost-trade-core; a stub otherwise
    import bifrost_core.config.yaml_config  # noqa: F401
except ImportError:
    core_root = pathlib.Path(__file__).resolve().parents[1].parent / 'bifrost-trade-core' / 'src'
    if core_root.is_dir():
        sys.path.insert(0, str(core_root))
    try:
        import bifrost_core.config.yaml_config  # noqa: F401
    except ImportError:
        import types

        def normalize_server_config(server):
            ports = (server or {}).get('architecture') or {}
            if not any(isinstance(v, int) for v in ports.values()):
                raise ValueError('no listen port configured')

        core = types.ModuleType('bifrost_core')
        core_config = types.ModuleType('bifrost_core.config')
        yaml_config = types.ModuleType('bifrost_core.config.yaml_config')
        yaml_config.normalize_server_config = normalize_server_config
        core.config = core_config
        core_config.yaml_config = yaml_config
        sys.modules.setdefault('bifrost_core', core)
        sys.modules.setdefault('bifrost_core.config', core_config)
        sys.modules.setdefault('bifrost_core.config.yaml_config', yaml_config)

spec = importlib.util.spec_from_file_location('check_overlay_configs', pathlib.Path(__file__).with_name('check_overlay_configs.py'))
coc = importlib.util.module_from_spec(spec); spec.loader.exec_module(coc)

# The server block carries every listen port the real core requires (account, research, market): with only
# monitor_port the clean case passed under the stub above and failed beside bifrost-trade-core (2026-12-04,
# Station's review of the local 4090 order that wrote this file).
CLEAN = """\
server:
  architecture:
    monitor_port: 8765
  account:
    account_port: 8769
  research:
    research_port: 8773
    market_port: 8772
ops:
  daemon_scale_guard: freeze
  platform_audit:
    enabled: true
reference_indices:
  - SPX
"""

BAD = """\
server:
  architecture:
    monitor_port: 8765
  account:
    account_port: 8769
  research:
    research_port: 8773
    market_port: 8772
ops:
  audit:
    enabled: true
reference_indices: []
ib_operator:
  stream: "one"
ib_operator:
  stream: "two"
"""


class LoadStrictTest(unittest.TestCase):
    def test_duplicate_mapping_key_is_reported(self):
        _, duplicates = coc.load_strict('a:\n  x: 1\n  x: 2\n')
        self.assertEqual(len(duplicates), 1)
        self.assertIn("'x' at line 3 (first at line 2)", duplicates[0])

    def test_clean_document_gives_no_duplicates(self):
        cfg, duplicates = coc.load_strict('a:\n  x: 1\n  y: 2\n')
        self.assertEqual(duplicates, [])
        self.assertEqual(cfg, {'a': {'x': 1, 'y': 2}})


class ProblemsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)

    def write(self, name, text):
        path = self.dir / name
        path.write_text(text, encoding='utf-8')
        return path

    def test_clean_overlay_gives_no_problems(self):
        self.assertEqual(coc.problems('dev', self.write('clean.yaml', CLEAN)), [])

    def test_bad_overlay_reports_each_problem_it_checks(self):
        found = coc.problems('stg', self.write('bad.yaml', BAD))
        self.assertEqual(len(found), 5)
        self.assertIn("duplicate key 'ib_operator' at line 15 (first at line 13): YAML keeps only the last one", found)
        self.assertIn("ops.daemon_scale_guard must be 'freeze' while D10 is BLOCKED", found)
        self.assertIn("ops.platform_audit.enabled must be true (Ops actuations need an audit trail)", found)
        self.assertIn('ops.audit is a dead key (nothing reads it); use ops.platform_audit', found)
        self.assertIn('reference_indices is empty: the market strip and Refresh Index would answer with nothing', found)


if __name__ == '__main__':
    unittest.main()
