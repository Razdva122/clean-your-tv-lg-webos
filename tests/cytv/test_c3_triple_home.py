from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock, patch

QA = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'scripts/c3-triple-home.py'))


def state(running):
    return dict(installer=['running' if running else 'stopped'] * 2, stop=not running,
                pid_file=running, watchdog=False, marker_disagreement=None, false_stop=False)


class TripleHome(unittest.TestCase):
    def setUp(self):
        self.installer = Mock()
        self.remote = self.installer.remote
        self.layers = [dict(appId=QA['PLAYER'], windowType='_WEBOS_WINDOW_TYPE_CARD')]
        self.model = dict(modelName='OLED55C3RLA')
        self.remote.luna.side_effect = [self.model, dict(foregroundAppInfo=self.layers),
                                        dict(appId=QA['PLAYER']), dict(appId=QA['STOCK'])]
        self.remote.run.return_value = '660'

    def exercise(self, before=True, after=False):
        with patch.dict(QA['QA'], sample=Mock(side_effect=[state(before), state(after)])), patch('time.sleep'):
            return QA['exercise'](self.installer)

    def test_one_sequence_and_stop(self):
        self.assertEqual(self.exercise(), 660)
        self.remote.run.assert_called_once_with(QA['TAPS'], timeout=6)

    def test_wrong_model(self):
        self.model.clear()
        with self.assertRaises(ValueError):
            self.exercise()
        self.remote.run.assert_not_called()

    def test_extra_window(self):
        self.layers.append(dict(appId='dialog'))
        with self.assertRaises(ValueError):
            self.exercise()
        self.remote.run.assert_not_called()

    def test_stopped_before_action(self):
        with self.assertRaises(ValueError):
            self.exercise(before=False)
        self.remote.run.assert_not_called()

    def test_still_running_no_retry(self):
        with self.assertRaises(ValueError):
            self.exercise(after=True)
        self.assertEqual(self.remote.run.call_count, 1)
