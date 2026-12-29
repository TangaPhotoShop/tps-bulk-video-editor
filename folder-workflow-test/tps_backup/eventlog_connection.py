"""Read connection settings from the existing importer; never copy history/jobs."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit
from .eventlog import DEFAULT_EVENTLOG_ENDPOINT


def read_existing_connection(file):
    file=Path(file).resolve(strict=True)
    with closing(sqlite3.connect(file.as_uri()+'?mode=ro',uri=True)) as db:
        values={k:json.loads(v) for k,v in db.execute("SELECT key,value FROM settings WHERE key IN ('eventlog_url','eventlog_api_key')")}
    endpoint=str(values.get('eventlog_url') or DEFAULT_EVENTLOG_ENDPOINT).strip()
    key=str(values.get('eventlog_api_key') or '').strip()
    validate_connection(endpoint,key)
    return endpoint,key


def validate_connection(endpoint,key):
    url=urlsplit(endpoint)
    if url.scheme!='https' or not url.hostname or url.username or url.password or url.fragment or url.query:
        raise ValueError('Use the existing HTTPS Event Log import endpoint.')
    if not key or any(c in key for c in '\r\n\0') or len(key)>1000:
        raise ValueError('An Event Log API key is required. No key is bundled with this test app.')


def is_sample_source(path):
    path=Path(path).resolve()
    known=(Path.home()/'TPS LRC TEST 1'/'Sample SD').resolve()
    if path==known or known in path.parents:return True
    return any((p/'.TPS-SAMPLE-SOURCE').is_file() for p in [path,*path.parents])
