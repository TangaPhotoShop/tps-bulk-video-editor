import json
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from tps_backup import manual_updates as u
from tps_backup import suite_components as c


def fake_pe(label):
    b=bytearray(128);b[:2]=b'MZ';struct.pack_into('<I',b,60,80);b[80:84]=b'PE\0\0';return bytes(b)+label


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.share=self.root/'share';self.share.mkdir();self.state=self.root/'state';self.state.mkdir()
        self.package=self.share/'release.zip'
        with zipfile.ZipFile(self.package,'w') as z:z.writestr(u.APP_EXE,fake_pe(b'new'));z.writestr('RELEASE_NOTES.txt','Test')
        self.feed={'schema':'TPS-PHOTO-IMPORT-LRC-UPDATE-1','channel':'lrc-test','build':u.BUILD_NUMBER+1,'version':'1.4.1-lrc-test.'+str(u.BUILD_NUMBER+1),'file':self.package.name,'bytes':self.package.stat().st_size,'sha256':u.digest(self.package),'notes':'Manual install only'}
        self.write_feed()
    def tearDown(self):self.temp.cleanup()
    def write_feed(self):(self.share/u.FEED_NAME).write_text(json.dumps(self.feed))
    def stage(self):return u.stage_update(u.read_feed(self.share),self.state)
    def test_check_notifies_without_copy_or_install(self):
        self.assertTrue(u.read_feed(self.share)['available']);self.assertEqual(list(self.state.iterdir()),[])
    def test_wrong_channel_and_downgrade(self):
        self.feed['build']=1;self.write_feed();self.assertFalse(u.read_feed(self.share)['available'])
        with self.assertRaises(u.UpdateError):self.stage()
        self.feed['channel']='production';self.write_feed()
        with self.assertRaises(u.UpdateError):u.read_feed(self.share)
    def test_reject_traversal_notice(self):
        self.feed['file']='../release.zip';self.write_feed()
        with self.assertRaises(u.UpdateError):u.read_feed(self.share)
    def test_bad_hash_keeps_installed_app_unchanged(self):
        self.feed['sha256']='0'*64;self.write_feed()
        with self.assertRaises(u.UpdateError):self.stage()
    def test_changed_notice_needs_new_staff_review(self):
        first=u.read_feed(self.share);self.feed['build']=u.BUILD_NUMBER+2;self.write_feed()
        with self.assertRaises(u.UpdateError):u.stage_update(first,self.state)
    def test_malicious_archive_rejected(self):
        with zipfile.ZipFile(self.package,'w') as z:z.writestr('../photo.JPG',b'wrong');z.writestr(u.APP_EXE,fake_pe(b'new'))
        self.feed.update(bytes=self.package.stat().st_size,sha256=u.digest(self.package));self.write_feed()
        with self.assertRaises(u.UpdateError):self.stage()
        self.assertFalse((self.root/'photo.JPG').exists())
    def test_no_apply_while_lightroom_runs(self):
        stage=self.stage();target=self.root/'TPS.exe';target.write_bytes(fake_pe(b'old'))
        with patch.object(u,'lightroom_running',return_value=True):
            with self.assertRaises(u.UpdateError):u.prepare_apply(stage,target)
        self.assertTrue(target.read_bytes().endswith(b'old'))
    def test_apply_preserves_settings_photos_and_rollback(self):
        stage=self.stage();target=self.root/'TPS.exe';target.write_bytes(fake_pe(b'old'))
        photo=self.root/'example.JPG';photo.write_bytes(b'original photo');db=self.root/'settings.db';db.write_bytes(b'settings')
        with patch.object(u,'lightroom_running',return_value=False):
            _,job=u.prepare_apply(stage,target);self.assertTrue(u.apply_job(job,wait=False,restart=False))
        self.assertTrue(target.read_bytes().endswith(b'new'));self.assertEqual(photo.read_bytes(),b'original photo');self.assertEqual(db.read_bytes(),b'settings')
        self.assertEqual(len(list(self.root.glob('*.rollback-*.exe'))),1)
    def test_failed_replacement_restores_previous_exe(self):
        stage=self.stage();target=self.root/'TPS.exe';target.write_bytes(fake_pe(b'old'))
        _,job=u.prepare_apply(stage,target);real=u.os.replace
        def fail(a,b):
            if str(a).endswith('.tmp') and Path(b)==target:raise OSError('Injected rename failure')
            return real(a,b)
        with patch.object(u.os,'replace',side_effect=fail):self.assertFalse(u.apply_job(job,wait=False,restart=False))
        self.assertTrue(target.read_bytes().endswith(b'old'))
    def test_stage_tampering_cannot_replace_application(self):
        stage=self.stage();target=self.root/'TPS.exe';target.write_bytes(fake_pe(b'old'));_,job=u.prepare_apply(stage,target)
        (stage/u.APP_EXE).write_bytes(fake_pe(b'changed'))
        self.assertFalse(u.apply_job(job,wait=False,restart=False));self.assertTrue(target.read_bytes().endswith(b'old'))
    def test_existing_update_lock_is_preserved(self):
        stage=self.stage();target=self.root/'TPS.exe';target.write_bytes(fake_pe(b'old'));_,job=u.prepare_apply(stage,target)
        lock=self.root/'.tps-lrc-update.lock';lock.write_text('Other updater')
        self.assertFalse(u.apply_job(job,wait=False,restart=False));self.assertEqual(lock.read_text(),'Other updater')
    def test_embedded_components_install_and_preserve_modifications(self):
        folder=c.install_component(self.state,'lightroom');self.assertTrue((folder/'Info.lua').is_file())
        self.assertEqual(c.install_component(self.state,'lightroom'),folder)
        (folder/'Export.lua').write_text('-- local custom edit')
        with self.assertRaises(u.UpdateError):c.install_component(self.state,'lightroom')
        self.assertEqual((folder/'Export.lua').read_text(),'-- local custom edit')
        memories=c.install_component(self.state,'memories');self.assertTrue((memories/'Start-Test.cmd').is_file())
    def test_foreign_component_folder_never_overwritten(self):
        folder=c.component_target(self.state,'lightroom');folder.mkdir(parents=True);(folder/'notes.txt').write_text('mine')
        with self.assertRaises(u.UpdateError):c.install_component(self.state,'lightroom')
        self.assertEqual((folder/'notes.txt').read_text(),'mine')
