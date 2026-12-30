import io,json,struct,tempfile,unittest,zipfile,hashlib
from pathlib import Path
from unittest.mock import patch
import requests
from tps_backup import online_updates as u
from tps_backup import manual_updates as m


def pe():
    b=bytearray(128);b[:2]=b'MZ';struct.pack_into('<I',b,60,80);b[80:84]=b'PE\0\0'
    return bytes(b)+b'updated'

class Reply:
    def __init__(self,body=b'',code=200,headers=None,error=None):
        self.body=body;self.status_code=code;self.headers=headers if headers is not None else {'Content-Length':str(len(body))};self.closed=False;self.error=error
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def close(self):self.closed=True
    def iter_content(self,size):
        yield self.body
        if self.error:raise self.error

class OnlineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z:z.writestr(m.APP_EXE,pe())
        self.package=out.getvalue()
        self.feed={'schema':'TPS-PHOTO-IMPORT-UPDATE-1','channel':'stable','version':'1.4.11','build':10411,'file':'TPS.Photo.Import.Update.1.4.11.zip','bytes':len(self.package),'sha256':hashlib.sha256(self.package).hexdigest(),'notes':'Reviewed release'}
    def tearDown(self):self.temp.cleanup()
    def reply(self):return Reply(json.dumps(self.feed).encode())
    def test_check_only_downloads_small_manifest(self):
        with patch.object(u.requests,'get',return_value=self.reply()) as get:
            self.assertTrue(u.read_feed()['available']);self.assertEqual(get.call_count,1)
            self.assertTrue(get.call_args.args[0].endswith('/latest.json'));self.assertFalse(get.call_args.kwargs['allow_redirects']);self.assertEqual(list(self.root.iterdir()),[])
    def test_manual_stage_uses_same_origin_and_preserves_files(self):
        sentinel=self.root/'photo.jpg';sentinel.write_bytes(b'original')
        with patch.object(u.requests,'get',side_effect=[self.reply(),self.reply(),Reply(self.package)]) as get:
            stage=u.stage_update(u.read_feed(),self.root)
            self.assertEqual((stage/m.APP_EXE).read_bytes(),pe());self.assertEqual(sentinel.read_bytes(),b'original');self.assertEqual(get.call_count,3)
            self.assertEqual(get.call_args.args[0],u.BASE_URL+'/download/'+self.feed['file'])
    def test_offline_is_error_not_up_to_date(self):
        with patch.object(u.requests,'get',side_effect=requests.ConnectionError('offline')):
            with self.assertRaisesRegex(m.UpdateError,'Cannot reach'):u.read_feed()
    def test_redirect_refused_and_closed(self):
        r=Reply(code=302,headers={'Location':'https://other.example/payload'})
        with patch.object(u.requests,'get',return_value=r):
            with self.assertRaises(m.UpdateError):u.read_feed()
        self.assertTrue(r.closed)
    def test_manifest_limit_without_content_length(self):
        with patch.object(u.requests,'get',return_value=Reply(b' '*32769,headers={})):
            with self.assertRaises(m.UpdateError):u.read_feed()
    def test_unsafe_filename_and_channel_refused(self):
        for key,value in [('file','../bad.zip'),('file','TPS.zip?wrong=.zip'),('channel','test')]:
            original=self.feed[key];self.feed[key]=value
            with patch.object(u.requests,'get',return_value=self.reply()):
                with self.assertRaises(m.UpdateError):u.read_feed()
            self.feed[key]=original
    def test_same_version_not_installable(self):
        from tps_backup import __version__,BUILD_NUMBER
        self.feed.update(version=__version__,build=BUILD_NUMBER,file='TPS.Photo.Import.Update.'+__version__+'.zip')
        with patch.object(u.requests,'get',side_effect=[self.reply(),self.reply()]):
            notice=u.read_feed();self.assertFalse(notice['available'])
            with self.assertRaises(m.UpdateError):u.stage_update(notice,self.root)
        self.assertFalse((self.root/'updates').exists())
    def test_changed_notice_needs_review_before_download(self):
        with patch.object(u.requests,'get',return_value=self.reply()):notice=u.read_feed()
        self.feed['notes']='Changed notes'
        with patch.object(u.requests,'get',return_value=self.reply()) as get:
            with self.assertRaisesRegex(m.UpdateError,'changed'):u.stage_update(notice,self.root)
            self.assertEqual(get.call_count,1)
    def test_tampered_or_interrupted_download_removed(self):
        for reply in [Reply(self.package[:-1]+b'x'),Reply(self.package,error=requests.ConnectionError('dropped')),Reply(self.package,headers={'Content-Length':str(len(self.package)+1)})]:
            with patch.object(u.requests,'get',return_value=self.reply()):notice=u.read_feed()
            with patch.object(u.requests,'get',side_effect=[self.reply(),reply]):
                with self.assertRaises(m.UpdateError):u.stage_update(notice,self.root)
            self.assertEqual(list((self.root/'updates').iterdir()),[])
    def test_unsafe_archive_refused_even_with_matching_hash(self):
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z:z.writestr('../photo.jpg',b'oops');z.writestr(m.APP_EXE,pe())
        self.package=out.getvalue();self.feed.update(bytes=len(self.package),sha256=hashlib.sha256(self.package).hexdigest())
        with patch.object(u.requests,'get',side_effect=[self.reply(),self.reply(),Reply(self.package)]):
            notice=u.read_feed()
            with self.assertRaises(m.UpdateError):u.stage_update(notice,self.root)
        self.assertFalse((self.root/'photo.jpg').exists())
