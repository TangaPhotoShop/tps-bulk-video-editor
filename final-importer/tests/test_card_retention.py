import ast,hashlib,json,tempfile,unittest
from pathlib import Path
from datetime import datetime,timedelta
from unittest.mock import patch
import tps_backup.storage as sm
from tps_backup.storage import Storage
from tps_backup.backup_engine import BackupEngine,BackupError,BackupJobSpec,SourcePhoto

ROOT=Path(__file__).resolve().parents[1]
class CardRetention(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        (self.root/'manifests').mkdir();self.patch=patch.object(sm,'MANIFEST_DIR',self.root/'manifests');self.patch.start()
        self.store=Storage(self.root/'settings.db')
        for key,name in [('safety_cache_path','cache'),('backup1_path','originals'),('backup2_path','finished')]:
            p=self.root/name;p.mkdir();self.store.set_setting(key,str(p))
        self.card=self.root/'card';self.card.mkdir();self.source=self.card/'IMG_0123.JPG';self.source.write_bytes(b'original-photo-bytes'*4096)
        self.engine=BackupEngine(self.store);self.sent=[]
        self.engine.eventlog.queue=lambda job,payload:self.sent.append(payload)
        self.engine.eventlog.try_send_job=lambda *_:(True,'offline fixture')
        self.spec=BackupJobSpec('2026-12-30','Steve','SW','ATV Quad Bikes','ATV','09:00',4,'No issues','',str(self.card),[SourcePhoto(str(self.source),self.source.name,'0123',True,self.source.stat().st_size)],True)
    def tearDown(self):self.patch.stop();self.temp.cleanup()
    def old_verified_job(self,cloud=True):
        self.m=self.engine.run_normal(self.spec)
        self.m['created_at']=(datetime.now()-timedelta(days=10)).isoformat()
        self.m['backups']['dropbox']['status']='verified' if cloud else 'pending'
        self.m['backups']['local_cache']['retain_days']=7
        manifest_path=self.store.save_manifest(self.m['job_id'],self.m)
        self.store.upsert_job(self.engine._job_row(self.m,manifest_path))
        return Path(self.m['backups']['local_cache']['path'])
    def test_legacy_true_preference_is_removed_and_cannot_be_reenabled(self):
        with self.store.connect()as db:db.execute("UPDATE settings SET value='true' WHERE key='delete_after_verified_default'")
        restored=Storage(self.store.db_path)
        self.assertIs(restored.get_setting('delete_after_verified_default'),False)
        restored.set_setting('delete_after_verified_default',True)
        self.assertIs(restored.get_setting('delete_after_verified_default'),False)
    def test_verified_import_keeps_card_even_with_legacy_job_request(self):
        self.m=self.engine.run_normal(self.spec)
        before=self.source.read_bytes()
        with self.assertRaisesRegex(BackupError,'disabled'):self.engine.delete_verified_sources(self.m)
        self.assertEqual(self.source.read_bytes(),before);self.assertFalse(self.m['sd_deleted'])
        self.assertEqual(self.sent[0]['number_of_bikes'],4)
        self.assertEqual(self.sent[0]['number_of_photos'],1)
        self.assertEqual(self.sent[0]['photographer_initials'],'SW')
    def test_cache_expires_after_verified_cloud_without_software_card_deletion(self):
        cache=self.old_verified_job()
        self.assertFalse(self.m['sd_deleted']);self.assertEqual(self.engine.cleanup_expired_safety_cache(),1)
        self.assertFalse(cache.exists());self.assertTrue(self.source.is_file())
        self.assertTrue((Path(self.m['backups']['backup1']['path'])/self.m['selected_files'][0]['renamed']).exists())
    def test_unverified_cloud_keeps_temporary_cache(self):
        cache=self.old_verified_job(False)
        self.assertEqual(self.engine.cleanup_expired_safety_cache(),0);self.assertTrue(cache.exists());self.assertTrue(self.source.exists())
    def test_wrong_cache_path_cannot_remove_source_card(self):
        self.old_verified_job();self.m['backups']['local_cache']['path']=str(self.card)
        self.store.save_manifest(self.m['job_id'],self.m)
        self.assertEqual(self.engine.cleanup_expired_safety_cache(),0);self.assertTrue(self.source.exists())
    def test_corrupt_original_backup_prevents_cache_release(self):
        cache=self.old_verified_job();p=Path(self.m['backups']['backup1']['path'])/self.m['selected_files'][0]['renamed'];p.write_bytes(b'x'*p.stat().st_size)
        self.assertEqual(self.engine.cleanup_expired_safety_cache(),0);self.assertTrue(cache.exists());self.assertTrue(self.source.exists())
    def test_photo_only_event_log_contract_is_retained(self):
        m=self.engine.run_normal(self.spec);payload=self.engine._event_payload(m)
        expected={"import_id":m["job_id"],"date":"2026-12-30","photographer":"Steve","photographer_initials":"SW","event":"ATV Quad Bikes","event_code":"ATV","event_time":"09:00","quantity_type":"bikes","number_of_bikes":4,"number_of_guests":None,"number_of_photos":1,"excluded_photos":0,"issue_type":"No issues","notes":"","backup_status":m["status"],"primary_status":"verified","backup2_status":"verified","dropbox_status":"not_connected","emergency_status":"not_used","folder_name":m["folder_name"]}
        self.assertEqual(payload,expected)
