from datetime import date


def daily_status(rows, today=None):
    today = today or date.today().isoformat()
    complete = lambda r: r.get('primary_status') == 'verified' and r.get('backup2_status') == 'verified'
    return dict(saved_today=sum(str(r.get('created_at', '')).startswith(today) and complete(r) for r in rows),
                dropbox_waiting=sum(complete(r) and r.get('backup3_status') != 'verified' for r in rows),
                eventlog_waiting=sum(r.get('eventlog_status') != 'sent' for r in rows))
