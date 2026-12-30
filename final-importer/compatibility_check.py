"""Developer check against a supplied TPS Memories 0.8.9 source tree.

Uses only disposable folders and generated silent video. No live APIs or settings.
Usage: python compatibility_check.py /path/to/Memories-source
Requires Node 24 and ffmpeg on the developer machine.
"""
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from tps_backup.backup_engine import BackupEngine, BackupJobSpec, discover_photos
from tps_backup.storage import Storage
import tps_backup.storage as storage_module


def main():
    memories = (Path(sys.argv[1]) / 'app/server/media-index.js').resolve()
    assert memories.is_file()
    with tempfile.TemporaryDirectory(prefix='tps-memories-compat-') as temp:
        root = Path(temp)
        paths = {k: root / k for k in ['card', 'cache', 'originals', 'private', 'videos', 'photos', 'manifests', 'data', 'app']}
        for p in paths.values(): p.mkdir()
        subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i',
                        'color=c=blue:s=160x120:d=1', '-c:v', 'mpeg4', '-an', str(paths['card'] / 'VID_0001.MP4')], check=True)
        subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', str(paths['card'] / 'VID_0001.MP4'),
                        '-c', 'copy', str(paths['card'] / 'VID_0002.MOV')], check=True)
        before = {p.name: p.read_bytes() for p in paths['card'].iterdir()}
        with patch.object(storage_module, 'MANIFEST_DIR', paths['manifests']):
            store = Storage(root / 'settings.db')
            for key, name in [('safety_cache_path', 'cache'), ('backup1_path', 'originals'),
                              ('backup2_path', 'private'), ('memories_videos_path', 'videos')]:
                store.set_setting(key, str(paths[name]))
            engine = BackupEngine(store)
            engine.eventlog.queue = lambda *args: None
            engine.eventlog.try_send_job = lambda *args: (False, 'offline check')
            spec = BackupJobSpec(datetime.now(ZoneInfo('Australia/Brisbane')).strftime('%Y-%m-%d'),
                                 'Steve', 'SW', 'Desert Safari', 'SAND', '09:15', 10, 'No issues', '',
                                 str(paths['card']), discover_photos(paths['card']), publish_videos=True)
            approved = engine.run_normal(spec)
            spec.event_time = '11:00'; spec.publish_videos = False
            private = engine.run_normal(spec)
        # Exercise actual renderer eligibility without asking staff to install tools.
        (paths['app'] / 'tools').mkdir()
        from PIL import Image
        Image.new('RGBA', (16, 16), (255, 255, 255, 128)).save(paths['app'] / 'tools/watermark.png')
        (paths['videos'] / approved['folder_name'] / 'unfinished.MP4.tpspartial').write_bytes(b'partial')
        script = root / 'check.cjs'
        script.write_text('''
const assert=require('node:assert/strict'),path=require('node:path');
const {MediaIndex}=require(process.argv[2]),p=JSON.parse(process.argv[3]);
(async()=>{
 const index=new MediaIndex({dataDir:p.data,appRoot:p.app,secret:'local-test',test:true,stabilityMs:0,minAgeMs:0});
 index.warm=()=>{};
 try{
  index.settings={photos:p.photos,videos:p.videos,enabled:true,days:7,allowManual:true};index.enabled=true;
  await index.scanNow();await index.scanNow();
  const rows=[...index.catalog.values()].filter(r=>index.active(r));
  assert.equal(rows.length,2);assert.equal(index.ids().length,2);
  assert.ok(rows.every(r=>r.root===p.videos&&r.meta.kind==='video'&&r.meta.folder===p.approved));
  assert.deepEqual(rows.map(r=>path.extname(r.meta.filename)).sort(),['.MOV','.MP4']);
  assert.ok(rows.every(r=>!r.rel.includes(p.private)));
  console.log('OK actual Memories 0.8.9: approved MP4/MOV available; private videos and unfinished files excluded; source folders read only');
 }finally{index.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
''', encoding='utf-8')
        args = {k: str(v) for k, v in paths.items()}
        args.update(approved=approved['folder_name'], private=private['folder_name'])
        subprocess.run(['node', str(script), str(memories), json.dumps(args)], check=True)
        assert before == {p.name: p.read_bytes() for p in paths['card'].iterdir()}
    print('OK original card bytes unchanged; generated fixtures removed')


if __name__ == '__main__': main()
