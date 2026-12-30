"""Completion guidance relies on the engine's final verification record."""


def card_removal_ready(manifest, emergency=False):
    if emergency or not manifest.get('final_verified_at'):
        return False
    if not str(manifest.get('status', '')).startswith('verified_safety_plus_2_network'):
        return False
    files = manifest.get('selected_files', [])
    if not files:
        return False
    try:
        expected = int(manifest.get('photo_count', 0)) + int(manifest.get('video_count', 0))
    except (TypeError, ValueError):
        return False
    if expected != len(files):
        return False
    backups = manifest.get('backups', {})
    return all(backups.get(k, {}).get('status') == 'verified'
               for k in ('local_cache', 'backup1', 'backup2'))


def saved_folders(manifest):
    """Use recorded job paths, never today's editable event form or Admin paths."""
    backups = (manifest or {}).get('backups', {})
    result = {}
    for key in ('backup1', 'backup2'):
        info = backups.get(key, {})
        if info.get('status') == 'verified' and info.get('path'):
            result[key] = info['path']
    second = backups.get('backup2', {})
    if second.get('status') == 'verified' and second.get('video_path'):
        result['videos'] = second['video_path']
    elif second.get('status') == 'verified' and (manifest or {}).get('video_count'):
        result['videos'] = second.get('path', '')
    return result


def lightroom_source_folder(manifest):
    """Only a fully completed import can expose its recorded Lightroom source."""
    m = manifest or {}
    if not m.get('final_verified_at') or not str(m.get('status', '')).startswith('verified_safety_plus_2_network'):
        return None
    files = m.get('selected_files', [])
    try:
        count = int(m.get('photo_count', 0)) + int(m.get('video_count', 0))
    except (TypeError, ValueError):
        return None
    if not files or count != len(files):
        return None
    # Cache release or later working-copy expiry does not invalidate originals.
    return saved_folders(m).get('backup1')
