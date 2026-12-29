"""Read-only manual update notifications for the new pilot channel."""
import json
from pathlib import Path
from . import BUILD_NUMBER
from .backup_engine import sha256_file

def read_notice(folder):
    if not folder or not Path(folder).is_absolute():raise ValueError('Choose a test update folder first.')
    p=Path(folder)/'TPS.Folder.Test.latest.json'
    if not p.is_file() or p.is_symlink() or p.stat().st_size>32768:raise ValueError('No valid folder-test update notice found.')
    data=json.loads(p.read_text(encoding='utf-8-sig'))
    if data.get('schema')!='TPS-FOLDER-TEST-UPDATE-1' or data.get('channel')!='folder-test':raise ValueError('This update is for a different program or channel.')
    if type(data.get('build'))is not int or data['build']<1:raise ValueError('Invalid update build.')
    if data['build']<=BUILD_NUMBER:return 'No newer FOLDER TEST update found. Nothing was installed.'
    name=data.get('file','');sha=data.get('sha256','')
    if not name or Path(name).name!=name or any(c in name for c in '/\\:\0') or not name.endswith('.zip')or len(sha)!=64:raise ValueError('Invalid update package details.')
    package=Path(folder)/name
    if package.is_symlink()or not package.is_file()or package.stat().st_size!=data.get('bytes')or sha256_file(package)!=sha:raise ValueError('Update ZIP failed verification. Nothing was installed.')
    return 'Update available: '+str(data.get('version',''))+'\n\n'+str(package)+'\n\nClose the test app. Extract this verified ZIP into a NEW folder, then run its test EXE. Your live installation is left alone.\n\n'+str(data.get('notes',''))
