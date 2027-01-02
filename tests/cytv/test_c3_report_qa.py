from pathlib import Path
import runpy
import unittest
from urllib.parse import quote

QA = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'scripts/c3-report-qa.py'))


class ReportQR(unittest.TestCase):
    def test_exact_fields_and_private_mismatch(self):
        value = QA['TARGET'] + quote('Expected / actual:\n\nSteps to reproduce:\n\n- Helper: unknown')
        self.assertEqual(QA['compare'](value, {'Helper': 'unknown'}), [])
        self.assertEqual(QA['compare'](value, {'Helper': '0.1.0'}), ['Helper'])
        self.assertEqual(QA['compare'](value + '%0Aprivate', {'Helper': 'unknown'}), ['structure'])
        for bad in (value + '&secret=x', value + '#x', value.replace('github.com', 'other.invalid')):
            self.assertEqual(QA['compare'](bad, {}), ['destination'])
