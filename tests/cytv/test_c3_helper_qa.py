from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock

QA = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'scripts/c3-helper-qa.py'))


class HelperSamples(unittest.TestCase):
    def test_status_is_distinct_from_installer_and_marker_evidence(self):
        for service, before, after, false_stop in [(None, 'running', 'running', False),
                                                    (False, 'running', 'running', True),
                                                    (False, 'running', 'stopped', False)]:
            installer = Mock()
            installer.helper_state.side_effect = [before, after]
            installer.remote.luna.return_value = dict(returnValue=True, running=service, blocked=False,
                                                        unrelated='not exported')
            installer.remote.run.return_value = 'no yes no'
            result = QA['sample'](installer)
            self.assertTrue(result['marker_disagreement'])
            self.assertEqual(result['false_stop'], false_stop)
            self.assertEqual(result['service_running'], service)
            self.assertNotIn('not exported', str(result))

    def test_missing_status_is_not_unknown(self):
        installer = Mock()
        installer.helper_state.return_value = 'running'
        installer.remote.luna.return_value = dict(returnValue=True, blocked=False)
        installer.remote.run.return_value = 'yes no no'
        with self.assertRaises(ValueError):
            QA['sample'](installer)

    def test_hidden_markers_are_not_a_confirmed_match_or_mismatch(self):
        installer = Mock()
        installer.helper_state.return_value = 'stopped'
        installer.remote.run.return_value = 'no yes no'
        service = dict(returnValue=True, running=None, blocked=None)
        installer.remote.luna.return_value = service
        result = QA['sample'](installer)
        self.assertTrue(result['stop'])
        self.assertIsNone(result['marker_disagreement'])
        self.assertIsNone(result['service_blocked'])
        for bad in [0, 'false', {}]:
            service['blocked'] = bad
            with self.assertRaises(ValueError):
                QA['sample'](installer)
        del service['blocked']
        with self.assertRaises(ValueError):
            QA['sample'](installer)
