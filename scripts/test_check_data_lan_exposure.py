"""check_data_lan_exposure.py: env_pod() and problems() decide what counts as a stg/prod data pod reachable from the LAN; test both against hand-built object dicts.

Origin: 2026-12-04, scripts/check_data_lan_exposure.py had no tests (local 4090 trial, 11-station/I43).
"""
import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location('check_data_lan_exposure', pathlib.Path(__file__).with_name('check_data_lan_exposure.py'))
check = importlib.util.module_from_spec(spec); spec.loader.exec_module(check)


def service(name, type_, target, namespace=None):
    meta = {'name': name}
    if namespace is not None:
        meta['namespace'] = namespace
    return {
        'kind': 'Service',
        'metadata': meta,
        'spec': {'type': type_, 'selector': {'app.kubernetes.io/name': target}},
    }


def networkpolicy(name, target, peers):
    return {
        'kind': 'NetworkPolicy',
        'metadata': {'name': name},
        'spec': {
            'podSelector': {'matchLabels': {'app.kubernetes.io/name': target}},
            'ingress': [{'from': peers}],
        },
    }


class EnvPodTest(unittest.TestCase):
    def test_stg_and_prod_names_are_env_pods(self):
        for name in ('redis-live-stg', 'redis-live-prod', 'bifrost-cache-stg', 'streamprod'):
            self.assertTrue(check.env_pod(name), name)

    def test_other_names_are_not_env_pods(self):
        for name in ('bifrost-postgres', 'redis-massive', 'stgrelay', ''):
            self.assertFalse(check.env_pod(name), name)


class ProblemsTest(unittest.TestCase):
    def test_nodeport_service_selecting_stg_pod_is_reported(self):
        found = check.problems([service('redis-live-lan', 'NodePort', 'redis-live-stg')])
        self.assertEqual(len(found), 1)
        self.assertIn('Service redis-live-lan: NodePort selects redis-live-stg', found[0])

    def test_clusterip_service_is_not_reported(self):
        self.assertEqual(check.problems([service('redis-live-int', 'ClusterIP', 'redis-live-prod')]), [])

    def test_service_selecting_non_env_pod_is_not_reported(self):
        self.assertEqual(check.problems([service('pg-lan', 'NodePort', 'bifrost-postgres')]), [])

    def test_allowlisted_service_is_not_reported(self):
        self.assertEqual(check.problems([service('bifrost-postgres-lan', 'NodePort', 'cnpg-prod')]), [])

    def test_service_outside_data_namespace_is_not_reported(self):
        found = check.problems([service('redis-live-lan', 'NodePort', 'redis-live-stg', namespace='default')])
        self.assertEqual(found, [])

    def test_networkpolicy_with_ipblock_for_prod_pod_is_reported(self):
        peers = [{'ipBlock': {'cidr': '192.168.10.0/24'}}]
        found = check.problems([networkpolicy('redis-live-lan-ingress', 'redis-live-prod', peers)])
        self.assertEqual(len(found), 1)
        self.assertIn('NetworkPolicy redis-live-lan-ingress: redis-live-prod admits ipBlock 192.168.10.0/24', found[0])

    def test_networkpolicy_without_ipblock_is_not_reported(self):
        peers = [{'podSelector': {'matchLabels': {'app.kubernetes.io/name': 'bifrost-daemon-prod'}}}]
        self.assertEqual(check.problems([networkpolicy('redis-live-int', 'redis-live-prod', peers)]), [])

    def test_networkpolicy_for_non_env_pod_with_ipblock_is_not_reported(self):
        peers = [{'ipBlock': {'cidr': '192.168.10.0/24'}}]
        self.assertEqual(check.problems([networkpolicy('postgres-lan-extra', 'bifrost-postgres', peers)]), [])

    def test_one_exposure_and_one_clean_object(self):
        objs = [
            service('redis-live-lan', 'NodePort', 'redis-live-stg'),
            networkpolicy('redis-live-int', 'redis-live-stg', [{'podSelector': {}}]),
        ]
        found = check.problems(objs)
        self.assertEqual(len(found), 1)
        self.assertIn('redis-live-lan', found[0])


if __name__ == '__main__':
    unittest.main()
