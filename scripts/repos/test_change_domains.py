"""change_domains.py: owner_of() must pick the exact path entry, else the longest
whole-segment prefix among packages and building paths, else the default.

Origin: 2026-12-04, scripts/repos/change_domains.py had no tests (local 4090 trial, 11-station/I43).
"""
import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location('change_domains', pathlib.Path(__file__).with_name('change_domains.py'))
change_domains = importlib.util.module_from_spec(spec); spec.loader.exec_module(change_domains)

OWNERSHIP = {
    'default': {'domains': ['foundation']},
    'paths': {
        'api/internal/gate/baseline.json': {'domains': ['gate', 'quality']},
        'console/src/app/w/roadmap/page.tsx': {'domains': ['crew']},
    },
    'packages': {
        'api': {'domains': ['platform-api']},
        'api/internal': {'domains': ['platform-api', 'quality']},
        'api/internal/gate': {'domains': ['gate']},
        'api/x': {'domains': ['x-team']},
        'console': {'domains': ['console']},
        'console/src/lib': {'domains': ['console']},
    },
    'domains': [
        {'id': 'station', 'buildings': [{'paths': ['api/internal']}, {'paths': ['console/src']}]}
    ],
}

owner_of = change_domains.owner_of


class OwnerOfTest(unittest.TestCase):
    def test_exact_path_entry_wins(self):
        self.assertEqual(owner_of(OWNERSHIP, 'api/internal/gate/baseline.json'), ['gate', 'quality'])
        self.assertEqual(owner_of(OWNERSHIP, 'console/src/app/w/roadmap/page.tsx'), ['crew'])

    def test_longest_matching_package_prefix_wins(self):
        self.assertEqual(owner_of(OWNERSHIP, 'api/internal/gate/hooks.py'), ['gate'])
        self.assertEqual(owner_of(OWNERSHIP, 'api/internal/codeguard/baseline.json'), ['platform-api', 'quality'])
        self.assertEqual(owner_of(OWNERSHIP, 'api/main.go'), ['platform-api'])
        self.assertEqual(owner_of(OWNERSHIP, 'console/src/lib/plan.ts'), ['console'])

    def test_longest_matching_building_prefix_wins(self):
        self.assertEqual(owner_of(OWNERSHIP, 'console/main.tsx'), ['console'])
        self.assertEqual(owner_of(OWNERSHIP, 'console/src/app/w/roadmap.ts'), ['station'])
        self.assertEqual(owner_of(OWNERSHIP, 'console/src/main.tsx'), ['station'])
        self.assertEqual(owner_of(OWNERSHIP, 'api/internal/gate'), ['gate'])
        self.assertEqual(owner_of(OWNERSHIP, 'api/internal'), ['platform-api', 'quality'])

    def test_no_match_gets_default_domains(self):
        self.assertEqual(owner_of(OWNERSHIP, 'docs/MIGRATION_TRACKING.md'), ['foundation'])
        self.assertEqual(owner_of(OWNERSHIP, 'config/domain-ownership.json'), ['foundation'])

    def test_prefix_must_match_whole_path_segment(self):
        self.assertEqual(owner_of(OWNERSHIP, 'api/x/y/z.ts'), ['x-team'])
        self.assertEqual(owner_of(OWNERSHIP, 'api/xy/z.ts'), ['platform-api'])
        self.assertEqual(owner_of(OWNERSHIP, 'apix/y.ts'), ['foundation'])


if __name__ == '__main__':
    unittest.main()
