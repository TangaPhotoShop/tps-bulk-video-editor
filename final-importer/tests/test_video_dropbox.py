import hashlib
import threading
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from dropbox.exceptions import ApiError
from dropbox.files import (FileMetadata, FolderMetadata, UploadSessionStartResult,
                           UploadSessionAppendError, UploadSessionOffsetError)
import test_card_retention as retention
from tps_backup.backup_engine import SourcePhoto
from tps_backup.dropbox_client import (DropboxBackupClient, DropboxBackupError,
                                      DropboxUploadPaused, dropbox_content_hash)


class FakeDropbox:
    def __init__(self, stop=None):
        self.data = {}; self.sessions = {}; self.sizes = []; self.starts = 0
        self.stop = stop; self.lose_append = False; self.lost = False

    def files_get_metadata(self, path):
        if path not in self.data:
            return FolderMetadata(name=path.rsplit('/', 1)[-1], id='folder')
        return self.metadata(path, self.data[path])

    def metadata(self, path, data):
        block = hashlib.sha256(data).digest()
        return FileMetadata(name=path.rsplit('/', 1)[-1], id='file',
                            client_modified=datetime(2026, 12, 30), server_modified=datetime(2026, 12, 30),
                            rev='000000001', size=len(data), content_hash=hashlib.sha256(block).hexdigest())

    def files_upload(self, data, path, **kwargs):
        self.sizes.append(len(data)); self.data[path] = data
        return self.metadata(path, data)

    def files_upload_session_start(self, data, **kwargs):
        self.starts += 1; key = str(self.starts)
        self.sessions[key] = bytearray(data); self.sizes.append(len(data))
        if self.stop: self.stop.set()
        return UploadSessionStartResult(session_id=key)

    def _append(self, data, cursor):
        if cursor.session_id not in self.sessions:
            raise ApiError('missing', UploadSessionAppendError.not_found, None, None)
        target = self.sessions[cursor.session_id]
        if len(target) != cursor.offset:
            raise ApiError('offset', UploadSessionAppendError.incorrect_offset(
                UploadSessionOffsetError(correct_offset=len(target))), None, None)
        target.extend(data); self.sizes.append(len(data))

    def files_upload_session_append_v2(self, data, cursor):
        self._append(data, cursor)
        if self.lose_append and not self.lost:
            self.lost = True
            raise ConnectionError('Reply lost after accepted chunk')

    def files_upload_session_finish(self, data, cursor, commit):
        self._append(data, cursor)
        self.data[commit.path] = bytes(self.sessions.pop(cursor.session_id))
        return self.metadata(commit.path, self.data[commit.path])


class VideoDropbox(unittest.TestCase):
    setUp = retention.CardRetention.setUp
    tearDown = retention.CardRetention.tearDown

    def prepare(self):
        video = self.card / 'VID_0124.MP4'; video.write_bytes(bytes(range(39)))
        self.spec.photos = [SourcePhoto(str(video), video.name, '0124', True, video.stat().st_size)]
        self.m = self.engine.run_normal(self.spec)
        self.client = DropboxBackupClient(self.store)
        self.fake = FakeDropbox()
        self.client._client = lambda: (self.fake, None)
        self.client._ensure_event_folder = lambda *args: None

    def run_upload(self, stop=None):
        with patch('tps_backup.dropbox_client.UPLOAD_CHUNK', 8), patch('tps_backup.dropbox_client.SIMPLE_UPLOAD_LIMIT', 8):
            return self.client.upload_job(self.m['job_id'], stop_event=stop)

    def test_video_upload_is_chunked_and_cloud_is_hash_verified(self):
        self.prepare(); done = self.run_upload()
        self.assertEqual(done['backups']['dropbox']['status'], 'verified')
        self.assertEqual(self.fake.starts, 1); self.assertLessEqual(max(self.fake.sizes), 8)
        self.assertEqual(next(iter(self.fake.data.values())), bytes(range(39)))
        self.assertEqual(done['backups']['dropbox']['sessions'], {})

    def test_upload_finishes_with_card_removed_using_saved_cache(self):
        self.prepare(); self.card.rename(self.root / 'removed-card')
        done = self.run_upload()
        self.assertEqual(done['backups']['dropbox']['status'], 'verified')
        self.assertEqual(done['backups']['dropbox']['source'], 'local_safety_cache')
        self.assertEqual(next(iter(self.fake.data.values())), bytes(range(39)))

    def test_removed_card_and_unreachable_cache_use_original_backup(self):
        self.prepare(); self.card.rename(self.root / 'removed-card')
        cache = Path(self.m['backups']['local_cache']['path'])
        cache.rename(cache.with_name(cache.name + '-unreachable'))
        done = self.run_upload()
        self.assertEqual(done['backups']['dropbox']['source'], 'backup1_fallback')
        self.assertEqual(done['backups']['dropbox']['status'], 'verified')
        self.assertEqual(next(iter(self.fake.data.values())), bytes(range(39)))

    def test_retention_rechecks_actual_remote_original_and_rejects_deleted_cloud_file(self):
        self.prepare(); done = self.run_upload()
        proof = self.client.verify_cloud_originals(done)
        self.assertEqual(set(proof), {x['renamed'] for x in done['selected_files']})
        self.fake.data.clear()
        with self.assertRaisesRegex(DropboxBackupError, 'unavailable or changed'):
            self.client.verify_cloud_originals(done)

    def test_pause_then_resume_uses_saved_cursor_instead_of_reuploading(self):
        self.prepare(); stop = threading.Event(); self.fake.stop = stop
        with self.assertRaises(DropboxUploadPaused): self.run_upload(stop)
        paused = self.store.load_manifest(self.m['job_id'])
        self.assertEqual(paused['backups']['dropbox']['status'], 'pending')
        self.assertEqual(next(iter(paused['backups']['dropbox']['sessions'].values()))['offset'], 8)
        self.fake.stop = None; stop.clear()
        done = self.run_upload(stop)
        self.assertEqual(done['backups']['dropbox']['status'], 'verified')
        self.assertEqual(self.fake.starts, 1)

    def test_lost_append_reply_recovers_server_offset(self):
        self.prepare(); self.fake.lose_append = True
        with self.assertRaises(ConnectionError): self.run_upload()
        done = self.run_upload()
        self.assertEqual(done['backups']['dropbox']['status'], 'verified')
        self.assertEqual(self.fake.starts, 1)
        self.assertEqual(next(iter(self.fake.data.values())), bytes(range(39)))

    def test_expired_session_restarts_safely(self):
        self.prepare(); stop = threading.Event(); self.fake.stop = stop
        with self.assertRaises(DropboxUploadPaused): self.run_upload(stop)
        self.fake.sessions.clear(); self.fake.stop = None
        done = self.run_upload()
        self.assertEqual(self.fake.starts, 2)
        self.assertEqual(done['backups']['dropbox']['status'], 'verified')

    def test_changed_local_original_cannot_be_uploaded(self):
        self.prepare()
        source = Path(self.m['backups']['local_cache']['path']) / self.m['selected_files'][0]['renamed']
        source.write_bytes(b'x' * source.stat().st_size)
        with self.assertRaisesRegex(DropboxBackupError, 'changed since verification'):
            self.run_upload()
        self.assertEqual(self.fake.starts, 0)
        self.assertNotEqual(self.store.load_manifest(self.m['job_id'])['backups']['dropbox']['status'], 'verified')

    def test_wrong_cloud_hash_is_not_reported_as_verified(self):
        self.prepare(); actual = self.fake.metadata
        def wrong(path, data):
            meta = actual(path, data); meta.content_hash = '0' * 64
            return meta
        self.fake.metadata = wrong
        with self.assertRaisesRegex(DropboxBackupError, 'verification failed'):
            self.run_upload()
        self.assertNotEqual(self.store.load_manifest(self.m['job_id'])['backups']['dropbox']['status'], 'verified')


if __name__ == '__main__':
    unittest.main()
