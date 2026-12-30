import copy
import unittest
from pathlib import Path
from unittest.mock import patch
import test_card_retention as retention
from tps_backup.completion import lightroom_source_folder
from tps_backup.folder_reveal import reveal_folder_in_parent


class LightroomFolderTests(unittest.TestCase):
    setUp = retention.CardRetention.setUp
    tearDown = retention.CardRetention.tearDown

    def test_completed_folder_ready_before_dropbox_and_uses_recorded_path(self):
        m = self.engine.run_normal(self.spec)
        folder = lightroom_source_folder(m)
        self.assertEqual(folder, m['backups']['backup1']['path'])
        self.assertTrue(Path(folder).is_dir())
        self.assertNotEqual(m['backups']['dropbox']['status'], 'verified')
        self.store.set_setting('backup1_path', str(self.root / 'different'))
        self.assertEqual(lightroom_source_folder(m), folder)
        # Original/reference location remains valid when temporary cache is released.
        m['backups']['local_cache']['status'] = 'released'
        self.assertEqual(lightroom_source_folder(m), folder)

    def test_partial_failed_empty_or_inconsistent_jobs_cannot_enable_button(self):
        done = self.engine.run_normal(self.spec)
        self.assertIsNone(lightroom_source_folder(None))
        bad = copy.deepcopy(done); bad.pop('final_verified_at')
        self.assertIsNone(lightroom_source_folder(bad))
        for status in ['copying', 'failed', 'emergency_verified', 'interrupted']:
            bad = copy.deepcopy(done); bad['status'] = status
            self.assertIsNone(lightroom_source_folder(bad))
        for status in ['pending', 'copying', 'failed', 'expired']:
            bad = copy.deepcopy(done); bad['backups']['backup1']['status'] = status
            self.assertIsNone(lightroom_source_folder(bad))
        for files in [[], done['selected_files'] + done['selected_files']]:
            bad = copy.deepcopy(done); bad['selected_files'] = files
            self.assertIsNone(lightroom_source_folder(bad))

    def test_missing_folder_is_never_created_by_show_button(self):
        missing = self.root / 'not-created'
        with self.assertRaises(OSError):reveal_folder_in_parent(missing)
        self.assertFalse(missing.exists())
