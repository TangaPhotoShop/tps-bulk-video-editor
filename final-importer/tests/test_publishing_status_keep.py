import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import test_card_retention as retention
from tps_backup import __version__, BUILD_NUMBER
from tps_backup.event_keep import set_event_keep
from tps_backup.publishing import current_release, publish_release
from tps_backup.manual_updates import APP_EXE, FEED_NAME, UpdateError, atomic_json, read_feed
from tps_backup.status_summary import daily_status
from tps_backup.retention import expired_plan


class Publishing(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name)
        self.app = self.root / APP_EXE; self.app.write_bytes(b'current app fixture')
        source = self.root / 'Update_Publishing'; source.mkdir()
        package = source / f'TPS.Photo.Import.Update.{__version__}.zip'
        with zipfile.ZipFile(package, 'w') as z: z.writestr(APP_EXE, self.app.read_bytes())
        self.notice = dict(schema='TPS-PHOTO-IMPORT-UPDATE-1', channel='stable', version=__version__, build=BUILD_NUMBER,
            file=package.name, bytes=package.stat().st_size, sha256=hashlib.sha256(package.read_bytes()).hexdigest(), notes='Fixture')
        atomic_json(source / FEED_NAME, self.notice)
        self.ready = current_release(self.app, self.root / 'state')
        self.share = self.root / 'share'
    def tearDown(self): self.temp.cleanup()
    def test_publishes_zip_then_matching_notice_and_repeat_is_safe(self):
        publish_release(self.ready, self.share)
        feed = read_feed(self.share)
        self.assertEqual(feed['version'], __version__)
        self.assertEqual(hashlib.sha256(Path(feed['package']).read_bytes()).hexdigest(), feed['sha256'])
        publish_release(self.ready, self.share)
        self.assertFalse((self.share / '.TPS-UPDATE-PUBLISH.lock').exists())
    def test_package_tampering_does_not_publish_a_notice(self):
        Path(self.ready['package']).write_bytes(b'changed')
        with self.assertRaises(UpdateError): publish_release(self.ready, self.share)
        self.assertFalse((self.share / FEED_NAME).exists())
    def test_newer_feed_and_other_publisher_lock_are_preserved(self):
        self.share.mkdir(); newer = dict(self.notice, build=BUILD_NUMBER+1, version='1.4.11')
        atomic_json(self.share / FEED_NAME, newer); before = (self.share / FEED_NAME).read_bytes()
        with self.assertRaises(UpdateError): publish_release(self.ready, self.share)
        self.assertEqual((self.share / FEED_NAME).read_bytes(), before)
        lock = self.share / '.TPS-UPDATE-PUBLISH.lock'; lock.write_text('other publisher')
        with self.assertRaises(FileExistsError): publish_release(self.ready, self.share)
        self.assertEqual(lock.read_text(), 'other publisher')
    def test_failed_notice_publication_keeps_previous_notice(self):
        self.share.mkdir(); old = dict(self.notice, build=10407, version='1.4.7')
        atomic_json(self.share / FEED_NAME, old); before = (self.share / FEED_NAME).read_bytes()
        with patch('tps_backup.publishing.atomic_json', side_effect=OSError('share lost')):
            with self.assertRaises(OSError): publish_release(self.ready, self.share)
        self.assertEqual((self.share / FEED_NAME).read_bytes(), before)
    def test_admin_update_can_publish_from_verified_retained_zip(self):
        state = self.root / 'state'; stage = state / 'updates' / 'stage-fixture'; stage.mkdir(parents=True)
        (stage / 'download.zip').write_bytes(Path(self.ready['package']).read_bytes())
        atomic_json(stage / 'staged.json', dict(version=__version__, build=BUILD_NUMBER))
        Path(self.ready['package']).unlink()
        self.assertEqual(Path(current_release(self.app, state)['package']), stage / 'download.zip')
    def test_media_roots_are_not_publication_destinations(self):
        with self.assertRaises(UpdateError): publish_release(self.ready, self.root / 'photos' / 'updates', [self.root / 'photos'])


class StatusAndKeep(unittest.TestCase):
    setUp = retention.CardRetention.setUp
    tearDown = retention.CardRetention.tearDown
    def test_status_separates_today_saved_from_all_pending_jobs(self):
        rows = [dict(created_at='2026-12-30T10:00', primary_status='verified', backup2_status='verified', backup3_status='verified', eventlog_status='sent'),
                dict(created_at='2026-12-29T10:00', primary_status='verified', backup2_status='verified', backup3_status='pending', eventlog_status='queued')]
        self.assertEqual(daily_status(rows, '2026-12-30'), dict(saved_today=1, dropbox_waiting=1, eventlog_waiting=1))
    def test_keep_switch_persists_and_its_owned_markers_can_be_released(self):
        m = self.engine.run_normal(self.spec)
        set_event_keep(self.store, m, True)
        self.assertIn(m['job_id'], self.store.get_setting('kept_jobs'))
        for key in ('backup1', 'backup2'): self.assertTrue((Path(m['backups'][key]['path']) / 'TPS-KEEP').exists())
        self.assertEqual(expired_plan(self.store, m), [])
        set_event_keep(self.store, m, False)
        self.assertNotIn(m['job_id'], self.store.get_setting('kept_jobs'))
        for key in ('backup1', 'backup2'): self.assertFalse((Path(m['backups'][key]['path']) / 'TPS-KEEP').exists())
        self.assertTrue(self.source.exists())
    def test_manual_keep_marker_cannot_be_removed_by_the_switch(self):
        m = self.engine.run_normal(self.spec)
        marker = Path(m['backups']['backup1']['path']) / 'TPS-KEEP'; marker.write_text('manual protection')
        with self.assertRaises(ValueError): set_event_keep(self.store, m, False)
        self.assertEqual(marker.read_text(), 'manual protection')
        self.assertIn(m['job_id'], self.store.get_setting('kept_jobs'))


if __name__ == '__main__': unittest.main()
