"""Bounded SQLite outbox over authenticated SSH; never deletes readings."""
try:
    from installation_paths import installation_root
except ModuleNotFoundError:
    from raspberry.installation_paths import installation_root
from datetime import datetime, timezone
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

TABLES = {'current': 'measurements', 'history': 'history_measurements'}


def payload(row, kind):
    item = dict(row)
    item.pop('sync_state', None)
    item.pop('confirmed_at', None)
    item['kind'] = kind
    return item


def digest(item):
    return hashlib.sha256(json.dumps(item, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def export(db, device):
    rows = []
    for kind, table in TABLES.items():
        rows.extend(payload(r, kind) for r in db.execute(
            f"SELECT * FROM {table} WHERE sync_state='pending' ORDER BY rowid LIMIT ?", (500-len(rows),)))
    pending = sum(db.execute(f"SELECT COUNT(*) FROM {t} WHERE sync_state='pending'").fetchone()[0] for t in TABLES.values())
    return {'version': 1, 'device_id': device, 'rows': rows, 'pending': pending}



def export_history_recent(db, device, request=None):
    request = request if isinstance(request, dict) else {}
    limit = request.get('limit', 500)
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 500
    limit = max(1, min(limit, 500))
    sensors = request.get('sensors')
    params = []
    where = ''
    if sensors:
        sensors = [str(sensor).upper() for sensor in sensors]
        where = 'WHERE UPPER(sensor_id) IN (%s)' % ','.join('?' for _ in sensors)
        params.extend(sensors)
    rows = [payload(r, 'history') for r in db.execute(
        f"SELECT * FROM history_measurements {where} ORDER BY received_at DESC, rowid DESC LIMIT ?",
        (*params, limit)
    )]
    total = db.execute('SELECT COUNT(*) FROM history_measurements').fetchone()[0]
    return {'version': 1, 'device_id': device, 'rows': rows, 'pending': len(rows), 'mode': 'history_recent', 'history_total': total}

def collection_snapshot(base, db):
    """No measurement contents, secrets or side effects; additive export metadata."""
    try:
        state=json.loads((base/'data/collect-state.json').read_text())
    except (OSError, ValueError):
        return None
    try:
        runs=[dict(row) for row in db.execute(
            'SELECT sensor_id,started_at,finished_at,status FROM history_runs ORDER BY started_at DESC LIMIT 100')]
    except sqlite3.OperationalError:
        runs=[]
    return {'running':bool(state.get('running')), 'phase':state.get('phase'),
            'request_pending':(base/'data/collect.request').exists(), 'history':runs}


def collect_now(base, request):
    """Queue the existing collector; never open a second Bluetooth reader."""
    if not isinstance(request, dict):
        raise ValueError('Invalid collection request')
    # The existing collector reads all configured sensors, just like the mobile button.
    data = base / 'data'
    state = json.loads((data/'collect-state.json').read_text())
    if state.get('running') and state.get('phase') == 'current':
        return {'accepted': False, 'status': 'running', 'message': 'Collecte dÃ©jÃ  en cours. Les nouvelles mesures seront rÃ©cupÃ©rÃ©es Ã  la prochaine synchronisation.'}
    try:
        with (data/'collect.request').open('x') as stream:
            stream.write('manual')
    except FileExistsError:
        return {'accepted': False, 'status': 'pending', 'message': 'Demande de collecte dÃ©jÃ  en attente.'}
    return {'accepted': True, 'status': 'pending', 'message': 'Collecte demandÃ©e pour les capteurs du Raspberry. Les nouvelles mesures seront rÃ©cupÃ©rÃ©es Ã  la prochaine synchronisation.'}


def acknowledge(db, device, request):
    if request['device_id'] != device or len(request['rows']) > 500:
        raise ValueError('Invalid acknowledgement')
    with db:
        newly_confirmed = 0
        for item in request['rows']:
            table = TABLES[item['kind']]
            row = db.execute(f'SELECT * FROM {table} WHERE measurement_id=? AND device_id=?',
                             (item['measurement_id'], device)).fetchone()
            if row is None or digest(payload(row, item['kind'])) != item['digest']:
                raise ValueError('Acknowledgement mismatch')
            newly_confirmed += db.execute(f"UPDATE {table} SET sync_state='confirmed' WHERE measurement_id=? AND sync_state='pending'", (item['measurement_id'],)).rowcount
        if newly_confirmed:
            db.execute('CREATE TABLE IF NOT EXISTS sync_receipt_status (singleton INTEGER PRIMARY KEY CHECK(singleton=1), confirmed_at TEXT NOT NULL, count INTEGER NOT NULL)')
            db.execute('INSERT INTO sync_receipt_status VALUES (1,?,?) ON CONFLICT(singleton) DO UPDATE SET confirmed_at=excluded.confirmed_at, count=excluded.count', (datetime.now(timezone.utc).isoformat(), newly_confirmed))
    return {'confirmed': len(request['rows'])}


if __name__ == '__main__':
    base = installation_root()
    device = json.loads((base/'config/collector.json').read_text())['device_id']
    if sys.argv[1:] in (['garden_export'], ['garden_ack']):
        import garden_store
        path=base/'data/collector.sqlite3'
        if sys.argv[1]=='garden_export':result=garden_store.export(path,device)
        else:
            raw=sys.stdin.read(65537)
            if len(raw)>65536:raise ValueError('size')
            result=garden_store.acknowledge(path,device,json.loads(raw))
        print(json.dumps(result));raise SystemExit(0)
    if sys.argv[1:] in (['lamp_get'], ['lamp_set']):
        from light_schedule import load,save,locked,validate,profile
        payload=sys.stdin.read(524289)
        if len(payload)>524288:raise ValueError('Request too large')
        request=json.loads(payload)
        sensor=request['sensor']
        with sqlite3.connect((base/'data/collector.sqlite3').as_uri()+'?mode=ro',uri=True) as check:
            if not check.execute('SELECT 1 FROM sensor_status WHERE sensor_id=?',(sensor,)).fetchone():raise ValueError('Unknown sensor')
        path=base/'config/light-schedules.json'
        with locked(path):
            current=load(path,sensor)
            ok=True
            if sys.argv[1]=='lamp_set':
                value=profile(request['value'])
                ok=current==request['expected']
                if ok:current=save(path,sensor,value['start'],value['end'],_locked=True,_profile=value)
            print(json.dumps({'device_id':device,'value':current,'ok':ok,'schedule_version':2}))
        raise SystemExit(0)
    if sys.argv[1:] in (['weather_export'], ['weather_ack']):
        import os
        os.umask(0o077)
        from weather_outbox import command
        try:
            command(base, device, sys.argv[1], sys.stdin.buffer, sys.stdout.buffer)
        except Exception:
            print('weather_operation_failed', file=sys.stderr)
            raise SystemExit(1)
        raise SystemExit(0)
    db = sqlite3.connect((base/'data/collector.sqlite3').as_uri()+'?mode=rw', uri=True, timeout=20)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA synchronous=FULL')
    try:
        if sys.argv[1:] == ['export']:
            result = export(db, device)
            result['collection'] = collection_snapshot(base, db)
        elif sys.argv[1:] == ['export_history_recent']:
            payload_text = sys.stdin.read(250001)
            result = export_history_recent(db, device, json.loads(payload_text) if payload_text.strip() else {})
        elif sys.argv[1:] == ['health_status']:
            import health_status
            result = health_status.main_payload()
        elif sys.argv[1:] == ['collect_now']:
            result = collect_now(base, json.loads(sys.stdin.read(250001)))
        elif sys.argv[1:] == ['ack']:
            result = acknowledge(db, device, json.loads(sys.stdin.read(250001)))
        else:
            raise ValueError('Unknown operation')
        print(json.dumps(result))
    finally:
        db.close()
