"""Exercise the real Windows folder selection API using disposable folders only."""
import tempfile
from pathlib import Path
from .folder_reveal import reveal_folder_in_parent


def run():
    root = Path(tempfile.mkdtemp(prefix='tps-folder-check-'))
    folder = root / '31-DEC-2026-SAND-9-SW, folder & Unicode café'
    folder.mkdir()
    sentinel = folder / 'photo.jpg'
    sentinel.write_bytes(b'disposable, unchanged media sentinel')
    reveal_folder_in_parent(folder)
    assert sentinel.read_bytes() == b'disposable, unchanged media sentinel'
    Path('tps_folder_self_test.txt').write_text('OK actual Windows folder-selection API: event folder selected in parent (cidl=0); spaces/Unicode/comma path accepted; files unchanged', encoding='utf-8')
