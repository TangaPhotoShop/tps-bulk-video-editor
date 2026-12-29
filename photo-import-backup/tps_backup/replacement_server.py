"""Private loopback bridge used by the Lightroom SDK. No arbitrary shell execution."""
import hmac,secrets,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from .replacement import Replacement
from .lightroom_bridge import _atomic_write

class Controller:
    def __init__(self,storage,port=8891):
        self.storage=storage;self.replacement=Replacement(storage);self.replacement.cleanup_orphan_renders();self.token=secrets.token_hex(32);owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                if self.path!='/control' or self.headers.get('Origin') or self.headers.get('Host')!='127.0.0.1:'+str(owner.server.server_port) or not hmac.compare_digest(self.headers.get('X-TPS-Control',''),owner.token):
                    self.send_error(403);return
                try:
                    n=int(self.headers.get('Content-Length','0'))
                    if n<1 or n>1000000:raise ValueError('Invalid request size')
                    lines=self.rfile.read(n).decode('utf-8').splitlines();action=lines[0];fields={};names=[]
                    for line in lines[1:]:
                        key,sep,value=line.partition('\t')
                        if not sep or '\t' in value or '\x00' in value:raise ValueError('Invalid request')
                        if key=='NAME':names.append(value)
                        elif key in fields:raise ValueError('Duplicate field')
                        else:fields[key]=value
                    engine=owner.replacement;e=fields.get('EVENT','');tx=fields.get('TX','')
                    if action=='ALLOCATE':result=engine.allocate()
                    elif action=='CLEAN':result=engine.clean(fields.get('STAGE',''))
                    elif action=='PREPARE':result=engine.prepare(e,names,fields.get('STAGE'))
                    elif action=='RESTORE':result=engine.prepare(e,names,restore=True)
                    elif action=='APPLY':result=engine.apply(e,tx)
                    elif action=='COMMIT':result=engine.commit(e,tx)
                    elif action=='ABORT':result=engine.abort(e,tx)
                    elif action=='STATUS':result=engine.status(e,tx)
                    elif action=='PENDING':result=engine.pending(e)
                    else:raise ValueError('Unknown operation')
                    body='OK\n'+''.join(k.upper()+'\t'+str(v)+'\n' for k,v in result.items())
                except Exception as exc:body='ERROR\n'+str(exc).replace('\r',' ').replace('\n',' ').replace('\t',' ')+'\n'
                data=body.encode();self.send_response(200);self.send_header('Content-Type','text/plain; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
        self.server=ThreadingHTTPServer(('127.0.0.1',port),Handler);self.server.daemon_threads=True
        self.descriptor=storage.db_path.parent/'three-controller.tsv'
        _atomic_write(self.descriptor,'TPS-THREE-CONTROL-1\nhttp://127.0.0.1:'+str(self.server.server_port)+'/control\n'+self.token+'\n')
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def close(self):
        self.server.shutdown();self.server.server_close()
        if self.descriptor.exists() and self.token in self.descriptor.read_text():self.descriptor.unlink()
