"""check_apply_paths.py: on_purpose must say which refusals are expected, kind by kind.

Origin: 2026-12-04, scripts/check_apply_paths.py had no tests (local 4090 trial, 11-station/I43).
"""
import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location('check_apply_paths', pathlib.Path(__file__).with_name('check_apply_paths.py'))
check_apply_paths = importlib.util.module_from_spec(spec); spec.loader.exec_module(check_apply_paths)

RBAC_MSG = 'RBAC goes through owner_run_command'
RUNS_MSG = 'runs start through start_pipeline_run, not apply'
TEKTON_MSG = 'the applier writes only Tekton definitions in the delivery namespace'


class OnPurposeTest(unittest.TestCase):
    def test_each_rbac_kind_is_expected(self):
        for kind in ('Role', 'RoleBinding', 'ClusterRole', 'ClusterRoleBinding'):
            self.assertEqual(check_apply_paths.on_purpose(kind, 'bifrost-prod', 'tekton-pipelines', {'Task'}), RBAC_MSG)

    def test_pipeline_and_task_runs_are_expected(self):
        for kind in ('PipelineRun', 'TaskRun'):
            self.assertEqual(check_apply_paths.on_purpose(kind, 'bifrost-prod', 'tekton-pipelines', {'Task'}), RUNS_MSG)

    def test_kind_not_cicd_in_delivery_namespace_is_expected(self):
        self.assertEqual(
            check_apply_paths.on_purpose('Deployment', 'tekton-pipelines', 'tekton-pipelines', {'Task', 'Pipeline'}),
            TEKTON_MSG,
        )

    def test_cicd_kind_in_delivery_namespace_is_not_expected(self):
        self.assertIsNone(check_apply_paths.on_purpose('Task', 'tekton-pipelines', 'tekton-pipelines', {'Task', 'Pipeline'}))

    def test_kind_outside_delivery_namespace_is_not_expected(self):
        # branch 3 only fires in the delivery namespace; elsewhere it must be None
        self.assertIsNone(check_apply_paths.on_purpose('Deployment', 'bifrost-prod', 'tekton-pipelines', {'Task'}))

    def test_cluster_scoped_namespace_is_not_expected(self):
        self.assertIsNone(check_apply_paths.on_purpose('PodDisruptionBudget', '', 'tekton-pipelines', {'Task'}))

    def test_rbac_branch_wins_over_delivery_namespace_branch(self):
        self.assertEqual(check_apply_paths.on_purpose('ClusterRole', 'tekton-pipelines', 'tekton-pipelines', set()), RBAC_MSG)

    def test_rbac_branch_wins_even_when_kind_is_cicd(self):
        self.assertEqual(check_apply_paths.on_purpose('Role', 'tekton-pipelines', 'tekton-pipelines', {'Role'}), RBAC_MSG)

    def test_runs_branch_wins_over_delivery_namespace_branch(self):
        self.assertEqual(check_apply_paths.on_purpose('TaskRun', 'tekton-pipelines', 'tekton-pipelines', set()), RUNS_MSG)

    def test_empty_cicd_kinds_makes_every_delivery_namespace_kind_expected(self):
        self.assertEqual(check_apply_paths.on_purpose('Task', 'tekton-pipelines', 'tekton-pipelines', set()), TEKTON_MSG)

    def test_paths_on_purpose_table_is_path_keyed(self):
        for (repo, prefix), why in check_apply_paths.PATH_ON_PURPOSE.items():
            self.assertTrue(repo and prefix.endswith('/'))
            self.assertTrue(why)


if __name__ == '__main__':
    unittest.main()
