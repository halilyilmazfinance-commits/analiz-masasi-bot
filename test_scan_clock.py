import unittest
from scan_clock import due

class ScanClockTests(unittest.TestCase):
    def test_backup_and_delayed_runs(self):
        self.assertTrue(due(1440, None, 'schedule'))
        self.assertFalse(due(1440, 1020, 'schedule'))
        self.assertTrue(due(2340, 1020, 'schedule'))
        self.assertFalse(due(1920, 1740, 'schedule'))
        self.assertTrue(due(1920, 1740, 'push'))
        self.assertTrue(due(1920, 1740, 'workflow_dispatch'))
