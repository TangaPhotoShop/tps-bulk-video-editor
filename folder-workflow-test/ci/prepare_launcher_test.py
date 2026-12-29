"""Stage verified source files and CI's official Node runtime beside the candidate EXE."""
from pathlib import Path
import shutil,hashlib,json
source=Path('Memories');target=Path('dist/Memories')
shutil.copytree(source,target,dirs_exist_ok=True)
(target/'runtime').mkdir(exist_ok=True)
shutil.copyfile(shutil.which('node'),target/'runtime/node.exe')
manifest={p.relative_to(target).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in target.rglob('*') if p.is_file()and p.name!='payload-sha256.json'}
(target/'payload-sha256.json').write_text(json.dumps(manifest))
