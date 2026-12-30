import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_card_retention as retention
from tps_backup.backup_engine import BackupError, SourcePhoto, discover_photos


class VideoImport(unittest.TestCase):
    setUp = retention.CardRetention.setUp
    tearDown = retention.CardRetention.tearDown

    def add_video(self, extension='.MOV', selected=True, number='0123'):
        path = self.card / ('DSC_' + number + extension)
        path.write_bytes(b'camera-video-data' * 8192)
        video = SourcePhoto(str(path), path.name, number, selected, path.stat().st_size)
        self.spec.photos.append(video)
        return path

    def video_root(self):
        root = self.root / 'memories-videos'
        root.mkdir(exist_ok=True)
        self.store.set_setting('memories_videos_path', str(root))
        return root

    def test_scan_includes_dcim_photos_and_video_outside_dcim_not_proxies(self):
        dcim = self.card / 'DCIM'; dcim.mkdir()
        self.source.rename(dcim / self.source.name)
        private = self.card / 'PRIVATE' / 'AVCHD'; private.mkdir(parents=True)
        (private / '00001.MTS').write_bytes(b'camera')
        (private / '00001.LRV').write_bytes(b'proxy')
        (private / '00001.THM').write_bytes(b'thumbnail')
        found = discover_photos(self.card)
        self.assertEqual({x.original_name for x in found}, {'IMG_0123.JPG', '00001.MTS'})

    def test_yes_routes_only_second_video_copy_to_memories_and_preserves_extensions(self):
        public = self.video_root(); original = self.add_video()
        self.spec.publish_videos = True
        m = self.engine.run_normal(self.spec)
        name = next(x['renamed'] for x in m['selected_files'] if x['renamed'].endswith('.MOV'))
        self.assertEqual(name, m['folder_name'] + '-0123.MOV')
        for root in [self.root / 'originals' / m['folder_name'], public / m['folder_name']]:
            self.assertEqual((root / name).read_bytes(), original.read_bytes())
        self.assertFalse((self.root / 'finished' / m['folder_name'] / name).exists())
        self.assertTrue(self.source.exists()); self.assertTrue(original.exists())
        self.assertEqual(m['backups']['backup2']['status'], 'verified')
        self.assertEqual(self.sent[0]['number_of_photos'], 1)
        self.assertEqual(self.sent[0]['number_of_bikes'], 4)
        self.assertIn('1 videos', self.sent[0]['notes'])

    def test_no_does_not_write_anything_to_public_folder(self):
        public = self.video_root(); original = self.add_video('.MP4')
        m = self.engine.run_normal(self.spec)
        name = next(x['renamed'] for x in m['selected_files'] if x['renamed'].endswith('.MP4'))
        self.assertFalse(any(public.rglob("*")))
        self.assertEqual((self.root / 'finished' / m['folder_name'] / name).read_bytes(), original.read_bytes())
        self.assertIn('hidden from TPS Memories', self.sent[0]['notes'])
        self.assertFalse(m['publish_videos'])

    def test_choice_is_per_import_not_saved_as_next_import_default(self):
        self.video_root(); self.add_video(); self.spec.publish_videos = True
        first = self.engine.run_normal(self.spec)
        second = copy.deepcopy(self.spec); second.event_time = '10:00'; second.publish_videos = False
        m = self.engine.run_normal(second)
        self.assertTrue(first['publish_videos']); self.assertFalse(m['publish_videos'])
        self.assertFalse(Path(m['video_destination']).is_absolute())

    def test_video_only_card_reports_zero_photos_and_keeps_guests(self):
        self.video_root(); self.spec.photos = []; self.add_video('.M4V')
        self.spec.event_code = 'SAND'; self.spec.event_name = 'Desert Safari'
        self.spec.publish_videos = True
        m = self.engine.run_normal(self.spec)
        self.assertEqual(m['video_count'], 1); self.assertEqual(m['photo_count'], 0)
        self.assertEqual(self.sent[0]['number_of_photos'], 0)
        self.assertEqual(self.sent[0]['number_of_guests'], 4)

    def test_unsupported_memories_format_is_backed_up_privately(self):
        public = self.video_root(); self.add_video('.AVI'); self.spec.publish_videos = True
        m = self.engine.run_normal(self.spec)
        name = next(x['renamed'] for x in m['selected_files'] if x['renamed'].endswith('.AVI'))
        self.assertTrue((self.root / 'finished' / m['folder_name'] / name).exists())
        self.assertFalse(any(public.rglob("*")))

    def test_excluded_videos_do_not_inflate_excluded_photo_stats(self):
        self.add_video(selected=False)
        m = self.engine.run_normal(self.spec)
        self.assertEqual(m['excluded_video_count'], 1)
        self.assertEqual(self.sent[0]['excluded_photos'], 0)

    def test_opposite_choice_on_reimport_stops_before_making_fourth_copy(self):
        public = self.video_root(); self.add_video('.MP4')
        self.engine.run_normal(self.spec)
        self.spec.publish_videos = True
        with self.assertRaisesRegex(BackupError, 'different Memories choice'):
            self.engine.run_normal(self.spec)
        self.assertFalse(any(public.rglob("*")))

    def test_changing_public_root_cannot_leave_a_fourth_permanent_copy(self):
        public = self.video_root(); self.add_video('.MP4'); self.spec.publish_videos = True
        m = self.engine.run_normal(self.spec)
        new_public = self.root / 'new-public'; new_public.mkdir()
        self.store.set_setting('memories_videos_path', str(new_public))
        with self.assertRaisesRegex(BackupError, 'different Memories choice or folder'):
            self.engine.run_normal(self.spec)
        self.assertFalse(any(new_public.rglob('*')))
        self.assertTrue(any(public.rglob('*.MP4')))

    def test_public_folder_cannot_overlap_originals_or_card(self):
        self.add_video(); self.spec.publish_videos = True
        for root in [self.root / 'originals', self.card / 'published', self.root / 'finished']:
            root.mkdir(exist_ok=True)
            self.store.set_setting('memories_videos_path', str(root))
            with self.assertRaisesRegex(BackupError, 'separate'):
                self.engine.run_normal(self.spec)
        self.assertEqual(len(list((self.root / 'originals').rglob('*.MOV'))), 0)

    def test_corrupt_video_cannot_be_marked_verified(self):
        self.video_root(); self.add_video(); self.spec.publish_videos = True
        original = self.engine._copy_verified_file
        def corrupt(src, dest, size, digest):
            original(src, dest, size, digest)
            if dest.suffix == '.MOV' and 'memories-videos' in dest.parts:
                dest.write_bytes(b'x' * size)
        with patch.object(self.engine, '_copy_verified_file', side_effect=corrupt):
            with self.assertRaisesRegex(BackupError, 'SHA-256'):
                self.engine.run_normal(self.spec)
        self.assertTrue(self.source.exists())

    def test_emergency_resume_preserves_choice_and_recorded_video_destination(self):
        public = self.video_root(); self.add_video(); self.spec.publish_videos = True
        emergency = self.root / 'emergency'; emergency.mkdir()
        self.store.set_setting('emergency_path', str(emergency))
        m = self.engine.run_emergency(self.spec)
        self.assertFalse(any(public.rglob("*")))
        self.store.set_setting('memories_videos_path', str(self.root / 'new-public-root'))
        completed = self.engine.complete_emergency_to_network(m['job_id'])
        name = next(x['renamed'] for x in completed['selected_files'] if x['renamed'].endswith('.MOV'))
        self.assertEqual((public / m['folder_name'] / name).read_bytes(), (self.card / 'DSC_0123.MOV').read_bytes())
        self.assertFalse((self.root / 'new-public-root').exists())


if __name__ == '__main__':
    unittest.main()
