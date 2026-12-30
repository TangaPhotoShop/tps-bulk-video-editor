"""Opt-in expiration of recorded TPS media, never arbitrary folder contents."""
from datetime import datetime, timedelta
from pathlib import Path
import json
import os

from .media import MEMORIES_VIDEO_SUFFIXES


def _linked(path):
    return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())


def _drive_type(path):
    if os.name != 'nt': return 3
    import ctypes
    return int(ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(path.drive + "\\")))


def expired_plan(storage, manifest, now=None):
    now = now or datetime.now()
    if manifest.get("job_id") in storage.get_setting("kept_jobs", []): return []
    if manifest.get('backups', {}).get('dropbox', {}).get('status') != 'verified':
        return []
    if manifest.get('backups', {}).get('local_cache', {}).get('status') == 'verified':
        return []  # Release the temporary cache first; preserve its safety prerequisites.
    try:
        created = datetime.fromisoformat(manifest['created_at'])
        name = manifest['folder_name']
        if not name or Path(name).name != name or name in ('.', '..'):
            return []
        source = Path(manifest['source_path']).resolve()
        items = manifest['selected_files']
        if not items: return []
        for item in items:
            if Path(item['renamed']).name != item['renamed'] or item['renamed'] in ('.', '..'):
                return []
        backups = manifest['backups']
        for info in (backups.get('backup1', {}), backups.get('backup2', {})):
            root = Path(info.get('path', ''))
            if (root / 'TPS-KEEP').exists() or (root / '.tps-keep').exists(): return []
        plan = []
        for role, setting in [('backup2', 'working_retention_days'), ('backup1', 'originals_retention_days')]:
            days = int(storage.get_setting(setting, 0) or 0)
            info = backups.get(role, {})
            if days <= 0 or info.get('status') not in ('verified', 'retention_in_progress') or now - created < timedelta(days=days):
                continue
            configured = str(storage.get_setting(role + '_path', '') or '').strip()
            if not configured: continue
            base = Path(configured)
            folder = Path(info.get('path', ''))
            if not base.is_absolute() or _linked(base) or _linked(folder) or _drive_type(base) not in (3, 4): continue
            if folder.resolve() != base.resolve() / name or not folder.is_dir(): continue
            if base.resolve() == source or base.resolve().is_relative_to(source): continue
            marker = folder / 'TPS-IMPORT-MANIFEST.json'
            if not marker.is_file() or _linked(marker): continue
            if json.loads(marker.read_text(encoding='utf-8')).get('job_id') != manifest['job_id']: continue
            paths = []
            roots = {folder}
            for item in items:
                target = folder
                if role == 'backup2' and info.get('video_path') and Path(item['renamed']).suffix.lower() in MEMORIES_VIDEO_SUFFIXES:
                    target = Path(info['video_path'])
                    video_base = Path(str(storage.get_setting('memories_videos_path', '') or ''))
                    if not video_base.is_absolute() or target.resolve() != video_base.resolve() / name:
                        raise ValueError('Video retention location changed; keep the files')
                    if _linked(video_base) or _linked(target) or _drive_type(video_base) not in (3, 4): raise ValueError('Linked or removable video folder')
                    roots.add(target)
                path = target / item['renamed']
                if not path.exists() and info.get('status') == 'retention_in_progress':
                    continue
                if _linked(path) or not path.is_file() or path.resolve().parent != target.resolve():
                    raise ValueError('Missing or linked media; keep the files')
                if target.resolve() == source or target.resolve().is_relative_to(source):
                    raise ValueError('Source-card overlap')
                paths.append(path)
            # Preserve recently re-edited exports for a full retention period.
            if any(now.timestamp() - p.stat().st_mtime < days * 86400 for p in paths): continue
            known = set(paths)
            for root in roots:
                if (root / 'TPS-KEEP').exists() or (root / '.tps-keep').exists():
                    raise ValueError('Keep marker')
                for child in root.iterdir():
                    if child not in known and child.name not in ('TPS-IMPORT-MANIFEST.json', '.TPS-IMPORT-LOCK'):
                        raise ValueError('Untracked files or subfolders; keep this job')
            plan.append(dict(role=role, days=days, files=paths, folders=list(roots),
                             bytes=sum(p.stat().st_size for p in paths)))
        return plan
    except (OSError, ValueError, KeyError, TypeError):
        return []


def cleanup_saved_copies(engine, cloud_client):
    """Freshly confirm Dropbox originals, lock, re-plan, then remove owned media."""
    storage = engine.storage
    if not any(int(storage.get_setting(k, 0) or 0) > 0 for k in ('originals_retention_days', 'working_retention_days')):
        return 0
    removed = 0
    for row in storage.list_jobs(limit=2000):
        manifest = storage.load_manifest(row['id'])
        if not manifest or not expired_plan(storage, manifest): continue
        locks = []
        try:
            original = Path(manifest['backups']['backup1']['path'])
            plans = expired_plan(storage, manifest)
            for folder in sorted({f for p in plans for f in p['folders']} | ({original} if original.is_dir() else set()), key=str):
                locks.append(engine._acquire_folder_lock(folder, 'CLEANUP-' + manifest['job_id']))
            plans = expired_plan(storage, manifest)
            if not plans: continue
            proof = cloud_client.verify_cloud_originals(manifest)
            if set(proof) != {i['renamed'] for i in manifest['selected_files']} or any(not isinstance(v, str) or len(v) != 64 for v in proof.values()):
                raise ValueError('Incomplete cloud proof; expiry blocked')
            manifest['backups']['dropbox']['retention_proof'] = proof
            storage.save_manifest(row['id'], manifest)
            for plan in plans:
                # Re-read policy and hold markers after potentially slow cloud checks.
                refreshed = {p['role']: p for p in expired_plan(storage, manifest)}
                if plan['role'] not in refreshed: continue
                plan = refreshed[plan['role']]
                # Mark before mutation so an interrupted cleanup cannot report
                # that every saved file is still verified and present.
                info = manifest['backups'][plan['role']]
                info['status'] = 'retention_in_progress'
                storage.save_manifest(row['id'], manifest)
                row['primary_status' if plan['role'] == 'backup1' else 'backup2_status'] = info['status']
                storage.upsert_job(row)
                # The helper never removes a directory tree or any unlisted file.
                for path in plan['files']:
                    policy = 'originals_retention_days' if plan['role'] == 'backup1' else 'working_retention_days'
                    root_key = 'backup1_path' if plan['role'] == 'backup1' else ('memories_videos_path' if manifest['backups']['backup2'].get('video_path') == str(path.parent) else 'backup2_path')
                    expected_parent = Path(str(storage.get_setting(root_key, '') or '')).resolve() / manifest['folder_name']
                    if (manifest['job_id'] in storage.get_setting('kept_jobs', [])
                            or int(storage.get_setting(policy, 0) or 0) != plan['days']
                            or path.parent.resolve() != expected_parent
                            or any((f / 'TPS-KEEP').exists() or (f / '.tps-keep').exists() for f in plan['folders'])
                            or datetime.now().timestamp() - path.stat().st_mtime < plan['days'] * 86400):
                        raise ValueError('Retention policy, protection or file age changed; remaining files kept')
                    path.unlink()
                    removed += 1
                info['status'] = 'expired_by_admin_retention'
                info['expired_at'] = datetime.now().isoformat()
                storage.save_manifest(row['id'], manifest)
                row['primary_status' if plan['role'] == 'backup1' else 'backup2_status'] = info['status']
                storage.upsert_job(row)
                engine._log_stage(row['id'], 'retention', 'expired', f"{plan['role']}: {len(plan['files'])} files after {plan['days']} days")
        except Exception as exc:
            engine._log_stage(row['id'], 'retention', 'kept', str(exc))
        finally:
            for lock in reversed(locks): engine._release_lock(lock)
    return removed
