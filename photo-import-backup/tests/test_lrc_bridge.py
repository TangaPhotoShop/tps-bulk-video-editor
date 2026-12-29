import copy
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tps_backup.storage import Storage
from tps_backup.backup_engine import BackupEngine, BackupJobSpec, discover_photos, BackupError
from tps_backup.lightroom_bridge import publish_verified_event, write_connection, READY_NAME
import tps_backup.storage as storage_module


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.manifests = self.root/'manifests';self.manifests.mkdir()
        self.patcher=patch.object(storage_module,'MANIFEST_DIR',self.manifests);self.patcher.start()
        self.store=Storage(self.root/'state.db')
        for key,name in [('safety_cache_path','cache'),('backup1_path','b1'),('backup2_path','b2'),('emergency_path','emergency'),('lightroom_finished_root','finished')]:
            folder=self.root/name;folder.mkdir();self.store.set_setting(key,str(folder))
        self.source=self.root/'sd';(self.source/'DCIM'/'one').mkdir(parents=True);(self.source/'DCIM'/'two').mkdir()
        for sub,name,payload in [('one','DSC_0123.JPG',b'a'*700),('one','DSC_0876.JPG',b'b'*700),('two','IMG_0123.JPG',b'c'*700)]:
            (self.source/'DCIM'/sub/name).write_bytes(payload)
        self.engine=BackupEngine(self.store)
        self.spec=BackupJobSpec('2026-12-29','Steve','SW','ATV Quad Bikes','ATV','09:00',3,'No issues','',str(self.source),discover_photos(self.source))
    def tearDown(self):
        self.patcher.stop();self.temp.cleanup()
    def run_job(self):
        return self.engine.run_normal(self.spec)
    def test_end_to_end_exact_names_and_originals(self):
        before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.source.rglob('*.JPG')}
        m=self.run_job();self.assertEqual(m['lightroom']['status'],'ready')
        names=[x['renamed'] for x in m['selected_files']]
        self.assertEqual(names,['29-DEC-2026-ATV-9-SW-0123.JPG','29-DEC-2026-ATV-9-SW-0876.JPG','29-DEC-2026-ATV-9-SW-0123-02.JPG'])
        marker=Path(m['lightroom']['marker']);self.assertEqual(publish_verified_event(m),marker)
        for name in names:self.assertIn('FILE\t'+name+'\t700\t',marker.read_text())
        self.assertEqual(before,{p:hashlib.sha256(p.read_bytes()).hexdigest() for p in before})
        self.assertFalse(list(marker.parent.glob('.tps-lrc-*.partial')))
    def test_corruption_at_each_handoff_copy_blocks_publication(self):
        m=self.run_job();Path(m['lightroom']['marker']).unlink()
        for key in ['local_cache','backup1','backup2']:
            with self.subTest(copy=key):
                file=Path(m['backups'][key]['path'])/m['selected_files'][0]['renamed'];original=file.read_bytes();file.write_bytes(b'z'*len(original))
                with self.assertRaisesRegex(ValueError,'SHA-256'):publish_verified_event(m)
                self.assertFalse((Path(m['backups']['backup1']['path'])/READY_NAME).exists())
                file.write_bytes(original)
    def test_incomplete_or_emergency_state_never_handed_off(self):
        m=self.run_job();Path(m['lightroom']['marker']).unlink()
        bad=copy.deepcopy(m);bad['status']='emergency_verified'
        with self.assertRaises(ValueError):publish_verified_event(bad)
        bad=copy.deepcopy(m);bad['backups']['backup2']['status']='pending'
        with self.assertRaises(ValueError):publish_verified_event(bad)
    def test_no_handoff_on_interrupted_second_backup(self):
        real=self.engine._copy_verified_file
        def fail(src,dest,size,digest):
            if self.root/'b2' in dest.parents:raise BackupError('Injected network loss')
            return real(src,dest,size,digest)
        with patch.object(self.engine,'_copy_verified_file',side_effect=fail):
            with self.assertRaises(BackupError):self.run_job()
        self.assertFalse(list((self.root/'b1').rglob(READY_NAME)))
        self.assertEqual(len(list(self.source.rglob('*.JPG'))),3)
    def test_sd_delete_gate_still_blocks_same_size_corruption(self):
        m=self.run_job();file=Path(m['backups']['backup2']['path'])/m['selected_files'][0]['renamed'];file.write_bytes(b'q'*700)
        with self.assertRaises(BackupError):self.engine.delete_verified_sources(m)
        self.assertEqual(len(list(self.source.rglob('*.JPG'))),3)
    def test_ready_marker_cannot_be_reowned(self):
        m=self.run_job();bad=copy.deepcopy(m);bad['job_id']='TPSIMP-OTHER-JOB'
        with self.assertRaisesRegex(ValueError,'already owns'):publish_verified_event(bad)
    def test_path_escape_and_duplicate_rejected(self):
        m=self.run_job()
        for name in ['../escape.JPG',r'..\escape.JPG','29-DEC-2026-ATV-9-SW-0123.JPG\tbad']:
            bad=copy.deepcopy(m);bad['selected_files'][0]['renamed']=name
            with self.assertRaises(ValueError):publish_verified_event(bad)
        bad=copy.deepcopy(m);bad['selected_files'][1]=bad['selected_files'][0]
        with self.assertRaises(ValueError):publish_verified_event(bad)
    def test_finished_paths_must_not_overlap_backups(self):
        for key in ['backup1_path','backup2_path','safety_cache_path','emergency_path']:
            self.store.set_setting('lightroom_finished_root',self.store.get_setting(key))
            with self.assertRaises(ValueError):write_connection(self.store)
    def test_connection_is_atomic_and_readable(self):
        file=write_connection(self.store);text=file.read_text()
        self.assertTrue(text.startswith('TPS-LRC-CONNECTION-1\n'))
        self.assertIn('FINISHED\t'+str((self.root/'finished').resolve()),text)
        self.assertTrue(text.endswith('END\n'))
    def test_disabled_handoff_keeps_backup_working(self):
        self.store.set_setting('lightroom_enabled',False);m=self.run_job()
        self.assertNotIn('lightroom',m);self.assertFalse(list((self.root/'b1').rglob(READY_NAME)))
    def test_handoff_failure_does_not_undo_verified_backups_and_retries(self):
        with patch('tps_backup.backup_engine.publish_verified_event',side_effect=OSError('Marker share temporarily read-only')):
            m=self.run_job()
        self.assertEqual(m['lightroom']['status'],'waiting')
        self.assertEqual(m['backups']['backup2']['status'],'verified')
        self.assertEqual(self.engine.retry_lightroom(m['job_id'])['lightroom']['status'],'ready')
    def test_live_eventlog_never_called(self):
        self.store.set_setting('eventlog_enabled',True)
        with patch('urllib.request.urlopen',side_effect=AssertionError('No live API in test build')):
            self.run_job()


if __name__=='__main__':unittest.main()
