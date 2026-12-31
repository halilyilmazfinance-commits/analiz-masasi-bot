"""Deduplicate scheduled attempts using the last successful run on main."""
import json
import os
import time
from pathlib import Path

def due(now, last, event):
    if event not in ('schedule','backup') or not last:
        return True
    return now // 900 > last // 900 and now - last >= 300

def bist_backup(now,state):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    local=datetime.fromtimestamp(now,ZoneInfo("Europe/Istanbul"))
    last=max(state.get("karinca_checked",0),state.get("bist_backup_at",0),
             state.get("scan_clock",{}).get("started",0))
    return (local.weekday()<5 and 9<=local.hour<19 and now-last>=180
            and not state.get("pending") and bool(state.get("sources")))


if __name__ == '__main__':
    path = Path('state.json')
    state = json.loads(path.read_text(encoding='utf8')) if path.exists() else {}
    last = state.get('scan_clock', {}).get('started', 0)
    now = time.time()
    event = 'backup' if os.getenv('BACKUP_CLOCK') == 'true' else os.environ['GITHUB_EVENT_NAME']
    from bulletin_clock import waiting,slot
    run = due(now, last, event)
    if waiting(state,now) and (now-last>=150 or last<slot(now)[2]<=now):run=True
    if not run and bist_backup(now,state):
        with open(os.environ["GITHUB_ENV"],"a") as env:
            print("BIST_BACKUP_ONLY=1",file=env)
        print("BIST yedek taraması")
        run=True
    print('Tarama gerekli'  if run else 'Yakın zamanda tarandı, yedek deneme atlandı')
    if last and now-last > 1800:
        print(f'::warning::Son başarılı taramadan beri {int((now-last)/60)} dakika geçti')
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        print('run=' + str(run).lower(), file=output)
