import copy
import os
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import test_card_retention as retention
from tps_backup.completion import card_removal_ready, saved_folders
from tps_backup.retention import expired_plan, cleanup_saved_copies


class CompletionRetention(unittest.TestCase):
    setUp = retention.CardRetention.setUp
    tearDown = retention.CardRetention.tearDown

    def completed(self):
        return self.engine.run_normal(self.spec)

    def expired(self):
        m = self.completed()
        old = datetime.now() - timedelta(days=20)
        m['created_at'] = old.isoformat()
        m['backups']['dropbox']['status'] = 'verified'
        for key in ['backup1', 'backup2']:
            for item in m['selected_files']:
                os.utime(Path(m['backups'][key]['path']) / item['renamed'], (old.timestamp(), old.timestamp()))
        path = self.store.save_manifest(m['job_id'], m)
        self.store.upsert_job(self.engine._job_row(m, path))
        self.assertEqual(self.engine.cleanup_expired_safety_cache(), 1)
        return self.store.load_manifest(m['job_id'])

    def test_remove_card_ready_before_cloud_upload_and_only_after_final_checks(self):
        m = self.completed(); self.assertTrue(card_removal_ready(m))
        self.assertEqual(m['backups']['dropbox']['status'], 'not_connected')
        self.assertFalse(card_removal_ready(m, emergency=True))
        for key in ['local_cache', 'backup1', 'backup2']:
            bad = copy.deepcopy(m); bad['backups'][key]['status'] = 'pending'
            self.assertFalse(card_removal_ready(bad))
        bad = copy.deepcopy(m); bad.pop('final_verified_at')
        self.assertFalse(card_removal_ready(bad))
        bad = copy.deepcopy(m); bad['selected_files'] = []
        self.assertFalse(card_removal_ready(bad))

    def test_folder_links_use_recorded_paths_not_new_admin_settings(self):
        m = self.completed(); original = m['backups']['backup1']['path']
        self.store.set_setting('backup1_path', str(self.root / 'changed'))
        self.assertEqual(saved_folders(m)['backup1'], original)
        self.assertEqual(saved_folders(m)['backup2'], m['backups']['backup2']['path'])

    def test_original_and_working_expiry_are_off_by_default(self):
        m = self.expired()
        self.assertEqual(expired_plan(self.store, m), [])
        cloud = Mock(); self.assertEqual(cleanup_saved_copies(self.engine, cloud), 0)
        cloud.verify_cloud_originals.assert_not_called()

    def test_explicit_working_expiry_removes_only_working_media(self):
        m = self.expired(); self.store.set_setting('working_retention_days', 7)
        cloud = Mock(); cloud.verify_cloud_originals.return_value = {x['renamed']: 'a' * 64 for x in m['selected_files']}
        self.assertEqual(cleanup_saved_copies(self.engine, cloud), 1)
        name = m['selected_files'][0]['renamed']
        self.assertFalse((Path(m['backups']['backup2']['path']) / name).exists())
        self.assertTrue((Path(m['backups']['backup1']['path']) / name).exists())
        self.assertTrue(self.source.exists()); cloud.verify_cloud_originals.assert_called_once()

    def test_explicit_original_expiry_keeps_working_copy_and_card(self):
        m = self.expired(); self.store.set_setting('originals_retention_days', 7)
        cloud = Mock(); cloud.verify_cloud_originals.return_value = {x['renamed']: 'a' * 64 for x in m['selected_files']}
        self.assertEqual(cleanup_saved_copies(self.engine, cloud), 1)
        name = m['selected_files'][0]['renamed']
        self.assertFalse((Path(m['backups']['backup1']['path']) / name).exists())
        self.assertTrue((Path(m['backups']['backup2']['path']) / name).exists())
        self.assertTrue(self.source.exists())

    def test_disabling_retention_during_cloud_check_preserves_media(self):
        m = self.expired(); self.store.set_setting('working_retention_days', 7)
        cloud = Mock()
        def verified_then_disabled(manifest):
            self.store.set_setting('working_retention_days', 0)
            return {x['renamed']: 'a' * 64 for x in m['selected_files']}
        cloud.verify_cloud_originals.side_effect = verified_then_disabled
        self.assertEqual(cleanup_saved_copies(self.engine, cloud), 0)
        self.assertTrue((Path(m['backups']['backup2']['path']) / m['selected_files'][0]['renamed']).exists())

    def test_removable_backup_drive_cannot_be_expired(self):
        m = self.expired(); self.store.set_setting('working_retention_days', 7)
        with patch('tps_backup.retention._drive_type', return_value=2):
            self.assertEqual(expired_plan(self.store, m), [])

    def test_admin_batch_setting_failure_rolls_back_every_setting(self):
        old = self.store.get_setting('working_retention_days')
        with self.assertRaises(TypeError):
            self.store.set_settings({'working_retention_days': 7, 'bad_fixture': object()})
        self.assertEqual(self.store.get_setting('working_retention_days'), old)

    def test_cloud_failure_keeps_all_local_files(self):
        m = self.expired(); self.store.set_setting('originals_retention_days', 7)
        cloud = Mock(); cloud.verify_cloud_originals.side_effect = OSError('cloud disconnected')
        self.assertEqual(cleanup_saved_copies(self.engine, cloud), 0)
        for key in ['backup1', 'backup2']:
            self.assertTrue((Path(m['backups'][key]['path']) / m['selected_files'][0]['renamed']).exists())
        self.assertTrue(self.source.exists())

    def test_keep_marker_untracked_file_changed_root_and_card_paths_are_excluded(self):
        m = self.expired(); self.store.set_setting('working_retention_days', 7)
        folder = Path(m['backups']['backup2']['path'])
        for name in ['TPS-KEEP', 'untracked.jpg']:
            keep = folder / name; keep.write_bytes(b'keep')
            self.assertEqual(expired_plan(self.store, m), []); keep.unlink()
        self.store.set_setting('backup2_path', str(self.card))
        self.assertEqual(expired_plan(self.store, m), [])
        self.assertTrue(self.source.exists())

    def test_recent_lightroom_export_is_kept_for_its_full_retention_period(self):
        m = self.expired(); self.store.set_setting('working_retention_days', 7)
        path = Path(m['backups']['backup2']['path']) / m['selected_files'][0]['renamed']
        path.write_bytes(b'newly edited JPEG')
        self.assertEqual(expired_plan(self.store, m), [])


if __name__ == '__main__': unittest.main()
