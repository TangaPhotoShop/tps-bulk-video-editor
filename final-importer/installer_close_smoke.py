"""Run on Windows CI with the real compiled app and real installer.

All app settings, dummy jobs and installation destinations are disposable.
"""
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path
from tps_backup import __version__


def main():
    app = (Path('dist') / 'TPS Photo Import & Backup.exe').resolve()
    setup = (Path('dist') / f'TPS.Photo.Import.Backup.Setup.v{__version__}.exe').resolve()
    with tempfile.TemporaryDirectory(prefix='tps-installer-idle-check-') as tmp:
        root = Path(tmp)
        for mode in ['idle', 'import', 'upload', 'legacy']:
            case = root / mode; case.mkdir()
            target = case / 'installed'; target.mkdir()
            existing = target / app.name; existing.write_bytes(b'existing application sentinel')
            photo = target / 'existing-photo.jpg'; photo.write_bytes(b'untouched photo')
            settings = target / 'existing-settings.txt'; settings.write_bytes(b'untouched settings')
            config = dict(mode=mode, data=str(case / 'data'), ready=str(case / 'ready'), stop=str(case / 'stop'))
            config_path = case / 'fixture.json'; config_path.write_text(json.dumps(config), encoding='utf-8')
            fixture = subprocess.Popen([str(app), '--installer-close-fixture', str(config_path)])
            try:
                deadline = time.monotonic() + 25
                while not Path(config['ready']).exists():
                    if fixture.poll() is not None: raise RuntimeError(f'{mode} fixture exited: {fixture.returncode}')
                    if time.monotonic() > deadline: raise RuntimeError(f'{mode} fixture did not become ready')
                    time.sleep(.1)
                result = subprocess.run([str(setup), '/VERYSILENT', '/SUPPRESSMSGBOXES',
                    '/NORESTART', '/NOICONS', '/DIR=' + str(target), '/LOG=' + str(case / 'setup.log')], timeout=90)
                if mode == 'idle':
                    assert result.returncode == 0, f'Idle installer failed: {result.returncode}'
                    fixture.wait(timeout=15)
                    assert fixture.returncode == 0
                    assert hashlib.sha256(existing.read_bytes()).digest() == hashlib.sha256(app.read_bytes()).digest()
                else:
                    assert result.returncode != 0, f'Installer did not refuse {mode}'
                    assert fixture.poll() is None, f'Installer closed a {mode} application'
                    assert existing.read_bytes() == b'existing application sentinel'
                assert photo.read_bytes() == b'untouched photo'
                assert settings.read_bytes() == b'untouched settings'
                print('OK real installer:', mode, 'closed and updated' if mode == 'idle' else 'left running; installation blocked', flush=True)
            finally:
                Path(config['stop']).write_text('stop', encoding='utf-8')
                # Only the fixture itself exits. There is deliberately no kill path.
                fixture.wait(timeout=20)
    Path('tps_installer_close_self_test.txt').write_text(
        'OK real Windows installer: idle app closed and updated; import/upload stayed running; legacy app required manual close; photo/settings sentinels preserved', encoding='utf-8')


if __name__ == '__main__': main()
