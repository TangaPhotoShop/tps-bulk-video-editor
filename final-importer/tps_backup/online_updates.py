"""HTTPS release checks; download only on an explicit Install update click."""
from __future__ import annotations
import json
import os
import re
import shutil
import tempfile
import time
from pathlib import Path
import requests
from .manual_updates import UpdateError, MAX_PACKAGE, validate_notice, is_newer, unpack_verified_update
from .update_endpoint import BASE_URL, DOWNLOAD_TOKEN

MAX_NOTICE = 32768
FIELDS = ('build', 'file', 'sha256', 'bytes', 'version', 'channel', 'notes')


def response(path):
    # One compiled-in HTTPS origin. Metadata cannot redirect downloads elsewhere.
    if not BASE_URL.startswith('https://') or '/' in BASE_URL.removeprefix('https://'):
        raise UpdateError('TPS update service configuration is invalid.')
    try:
        r = requests.get(BASE_URL + path, headers={'Authorization': 'Bearer ' + DOWNLOAD_TOKEN,
                         'Accept-Encoding': 'identity'}, timeout=(8, 30), stream=True, allow_redirects=False)
        if r.status_code != 200:
            r.close()
            raise UpdateError('Online update service unavailable (HTTP %s). Try again later.' % r.status_code)
        return r
    except requests.RequestException as exc:
        raise UpdateError('Cannot reach the online update service. Check the internet connection and try again. Importing still works.') from exc


def chunks(r, maximum, seconds):
    start = time.monotonic()
    length = r.headers.get('Content-Length')
    if length is not None and (not length.isascii() or not length.isdecimal() or int(length) > maximum):
        raise UpdateError('The online update response has an invalid size.')
    total = 0
    try:
        for block in r.iter_content(256 * 1024):
            total += len(block)
            if total > maximum or time.monotonic() - start > seconds:
                raise UpdateError('The online update response exceeded its safe size or time limit.')
            if block:
                yield block
    except requests.RequestException as exc:
        raise UpdateError('The update download was interrupted. The installed application is unchanged; try again later.') from exc
    if length is not None and total != int(length):
        raise UpdateError('The online update response is incomplete.')


def read_feed():
    with response('/latest.json') as r:
        try:
            obj = validate_notice(json.loads(b''.join(chunks(r, MAX_NOTICE, 45)).decode('utf-8-sig')))
        except (ValueError, UnicodeError) as exc:
            raise UpdateError('The online update notice is unreadable.') from exc
    if not re.fullmatch(r'TPS\.Photo\.Import\.Update\.\d{1,2}\.\d{1,2}\.\d{1,2}\.zip', obj['file']) or obj['file'] != 'TPS.Photo.Import.Update.' + obj['version'] + '.zip':
        raise UpdateError('Unexpected online update package name.')
    return {**obj, 'available': is_newer(obj), 'source': 'railway'}


def stage_update(notice, state_root):
    current = read_feed()
    if any(current.get(k) != notice.get(k) for k in FIELDS):
        raise UpdateError('The available update changed. Check for updates and review it again.')
    if not current['available']:
        raise UpdateError('This version is already current; no downgrade or repeated install.')
    parent = Path(state_root) / 'updates'
    parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='stage-', dir=parent))
    try:
        with response('/download/' + current['file']) as r, (stage / 'download.zip').open('xb') as out:
            for block in chunks(r, min(MAX_PACKAGE, current['bytes']), 900):
                out.write(block)
            out.flush()
            os.fsync(out.fileno())
        unpack_verified_update(stage, current)
        return stage
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise
