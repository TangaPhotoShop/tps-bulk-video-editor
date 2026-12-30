"""The release host exposes only a verified, authenticated package, never source."""
import hashlib,json,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer
import requests
from release_server import service as s

class ReleaseHostTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.name='TPS.Photo.Import.Update.1.4.9.zip';self.data=b'test release'
        (self.root/self.name).write_bytes(self.data)
        self.notice={'file':self.name,'bytes':len(self.data),'sha256':hashlib.sha256(self.data).hexdigest(),'version':'1.4.9'}
        (self.root/'latest.json').write_text(json.dumps(self.notice))
    def tearDown(self):self.temp.cleanup()
    def test_missing_or_tampered_package_never_published(self):
        with patch.object(s,'ROOT',self.root):
            self.assertIsNotNone(s.release()[0])
            (self.root/self.name).write_bytes(b'bad')
            self.assertEqual(s.release(),(None,None))
            (self.root/self.name).unlink()
            self.assertEqual(s.release(),(None,None))
            self.notice['file']='../credentials.zip';(self.root/'latest.json').write_text(json.dumps(self.notice))
            self.assertEqual(s.release(),(None,None))
    def test_live_http_auth_and_route_allowlist(self):
        with patch.multiple(s,NOTICE=self.notice,PACKAGE=self.root/self.name,TOKEN='test-only-download-key'),patch.object(s.Handler,'log_message'):
            server=ThreadingHTTPServer(('127.0.0.1',0),s.Handler)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            url='http://127.0.0.1:'+str(server.server_port)
            try:
                self.assertTrue(requests.get(url+'/health').json()['release_ready'])
                self.assertEqual(requests.get(url+'/latest.json').status_code,401)
                auth={'Authorization':'Bearer test-only-download-key'}
                self.assertEqual(requests.get(url+'/latest.json',headers=auth).json(),self.notice)
                self.assertEqual(requests.get(url+'/download/'+self.name,headers=auth).content,self.data)
                for path in ['/service.py','/releases/latest.json','/download/other.zip','/download/../service.py']:
                    self.assertEqual(requests.get(url+path,headers=auth).status_code,404)
                self.assertEqual(requests.post(url+'/publish',headers=auth,data=b'no').status_code,501)
            finally:server.shutdown();server.server_close();worker.join(timeout=2)
