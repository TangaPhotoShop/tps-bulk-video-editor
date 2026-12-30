"""Protect an event locally and across PCs using an owned TPS-KEEP marker."""
import json
from pathlib import Path
from .completion import saved_folders
from .manual_updates import atomic_json


def set_event_keep(storage, manifest, keep):
    job = manifest['job_id']
    kept = set(storage.get_setting('kept_jobs', []))
    kept.add(job)  # Fail closed while protection is being changed.
    storage.set_setting('kept_jobs', sorted(kept))
    source = Path(manifest['source_path']).resolve()
    markers = []
    for raw in set(saved_folders(manifest).values()):
        folder = Path(raw)
        if not folder.is_dir(): continue
        if (folder.name != manifest['folder_name'] or folder.is_symlink()
                or (hasattr(folder, 'is_junction') and folder.is_junction())
                or folder.resolve() == source or folder.resolve().is_relative_to(source)):
            raise ValueError('Unexpected saved folder; event remains protected')
        marker = folder / 'TPS-KEEP'
        if marker.exists():
            try: owner = json.loads(marker.read_text(encoding='utf-8'))
            except (OSError, ValueError): owner = {}
            if not keep and (owner.get('owner') != 'TPS-IMPORT' or owner.get('job_id') != job):
                raise ValueError('A manual or other-computer keep marker remains. Event protection was kept.')
        markers.append(marker)
    if keep:
        for marker in markers:
            if not marker.exists(): atomic_json(marker, dict(owner='TPS-IMPORT', job_id=job))
    else:
        for marker in markers: marker.unlink(missing_ok=True)
        kept.discard(job)
        storage.set_setting('kept_jobs', sorted(kept))
