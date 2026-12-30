"""Read-only TPS update host. No publishing, repo token or customer data access."""
import hashlib
import hmac
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent / 'releases'
TOKEN = os.environ.get('DOWNLOAD_TOKEN', '')


def release():
    try:
        notice = json.loads((ROOT / 'latest.json').read_text(encoding='utf-8'))
        name = notice['file']
        if not re.fullmatch(r'TPS\.Photo\.Import\.Update\.\d{1,2}\.\d{1,2}\.\d{1,2}\.zip', name):
            raise ValueError('Invalid package name')
        path = ROOT / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size != notice['bytes']:
            raise ValueError('Incomplete package')
        digest = hashlib.sha256()
        with path.open('rb') as inp:
            for block in iter(lambda: inp.read(1024 * 1024), b''):
                digest.update(block)
        if not hmac.compare_digest(digest.hexdigest(), notice['sha256']):
            raise ValueError('Package verification failed')
        return notice, path
    except (OSError, ValueError, KeyError, TypeError):
        return None, None


NOTICE, PACKAGE = release()


class Handler(BaseHTTPRequestHandler):
    server_version = 'TPSUpdate/1'

    def do_GET(self):
        if self.path == '/health':
            return self.reply(200, json.dumps({'ok': True, 'release_ready': NOTICE is not None,
                                               'version': NOTICE.get('version') if NOTICE else None}).encode(), 'application/json')
        auth = self.headers.get('Authorization', '')
        if not TOKEN or not hmac.compare_digest(auth.encode(), ('Bearer ' + TOKEN).encode()):
            return self.reply(401, b'Update access unavailable.', 'text/plain')
        if not NOTICE:
            return self.reply(503, b'No verified release is published yet.', 'text/plain')
        if self.path == '/latest.json':
            return self.reply(200, json.dumps(NOTICE).encode(), 'application/json')
        if self.path == '/download/' + PACKAGE.name:
            self.send_response(200)
            self.send_header('Content-Type', 'application/zip')
            self.send_header('Content-Length', str(PACKAGE.stat().st_size))
            self.send_header('Cache-Control', 'private, no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            try:
                with PACKAGE.open('rb') as inp:
                    for block in iter(lambda: inp.read(256 * 1024), b''):
                        self.wfile.write(block)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        self.reply(404, b'Not found.', 'text/plain')

    def reply(self, status, body, kind):
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Never log auth headers, query strings or request bodies.
        print('update-request status=' + str(args[1] if len(args) > 1 else 'unknown'), flush=True)


if __name__ == '__main__':
    if len(TOKEN) < 32:
        raise SystemExit('DOWNLOAD_TOKEN must be configured before startup.')
    ThreadingHTTPServer(('0.0.0.0', int(os.environ.get('PORT', '8080'))), Handler).serve_forever()
