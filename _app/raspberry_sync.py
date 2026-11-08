"""Pi first: durable receipts, replay-safe import, acknowledgement after commit."""
from raspberry_paths import remote_command, remote_backup
from sensor_assignment_boundary import ensure_schema, is_within_assignment
from raspberry_history_state import history_state

from i18n import traduire_courant as _tr
import hashlib
import json
import math
import sqlite3
import subprocess
import threading
import time
from pathlib import Path
from datetime import datetime, timezone, timedelta

from botaneo_dates import iso_utc, iso_depuis_local, vers_utc

LOCK = threading.Lock()


def digest(item):
    return hashlib.sha256(json.dumps(item, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def config_path():
    from botaneo_config import CONFIG_DIR
    return Path(CONFIG_DIR) / 'raspberry.local.json'


def owned(address):
    # Keep ownership independent of availability/away: no surprise BLE fallback.
    # If Raspberry is not configured on this installation, Gruterra must behave like a PC-only app.
    try:
        path = config_path()
        if not path.exists():
            return False
        config = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, json.JSONDecodeError):
        return False
    if not config.get('enabled', False):
        return False
    return str(address).upper() in [s.upper() for s in config.get('sensors', [])]


def transport(config, operation, request=None):
    from suivi_raspberry import validate
    validate(config)
    args = ['ssh', '-i', config['key'], '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes',
            '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=8',
            '-o', 'ServerAliveInterval=5', '-o', 'ServerAliveCountMax=2',
            config['user']+'@'+config['host'],
            remote_command(config, 'sync_export.py', operation)]
    result = subprocess.run(args, input=json.dumps(request) if request is not None else None,
                            capture_output=True, text=True, timeout=60,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode:
        raise ConnectionError(_tr('raspberry_sync_text_52'))
    return json.loads(result.stdout)


def import_batch(db_path, batch, config):
    if batch.get('version') != 1 or batch.get('device_id') != config['device_id'] or len(batch['rows']) > 500:
        raise ValueError(_tr('raspberry_sync_text_58'))
    counts = {'added': 0, 'duplicates': 0, 'undated': 0, 'unassigned': 0, 'history_unassigned': 0, 'current_unassigned': 0, 'history_added': 0, 'history_duplicates': 0, 'history_undated': 0, 'current_added': 0, 'current_duplicates': 0, 'current_undated': 0}
    ack = []
    db = sqlite3.connect(Path(db_path).resolve().as_uri()+'?mode=rw', uri=True, timeout=30)
    try:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        ensure_schema(db)
        db.execute('''CREATE TABLE IF NOT EXISTS raspberry_receipts (
            device_id TEXT NOT NULL, measurement_id TEXT NOT NULL, digest TEXT NOT NULL,
            payload TEXT NOT NULL, received_at TEXT NOT NULL, disposition TEXT NOT NULL,
            PRIMARY KEY(device_id,measurement_id))''')
        db.execute('''CREATE TABLE IF NOT EXISTS historique_miflora_brut (
            id INTEGER PRIMARY KEY AUTOINCREMENT, capteur_id INTEGER NOT NULL,
            index_capteur INTEGER NOT NULL, timestamp_capteur INTEGER, date_heure_utc TEXT,
            temperature REAL, humidite REAL, luminosite REAL, conductivite REAL,
            raw_hex TEXT NOT NULL, import_date TEXT NOT NULL, statut TEXT NOT NULL DEFAULT 'importe',
            UNIQUE(capteur_id,raw_hex))''')
        for row in batch['rows']:
            checksum = digest(row)
            if row['device_id'] != config['device_id'] or row['schema_version'] != 1 or row['kind'] not in ('history', 'current'):
                raise ValueError(_tr('raspberry_sync_text_78'))
            previous = db.execute('SELECT digest FROM raspberry_receipts WHERE device_id=? AND measurement_id=?',
                                  (row['device_id'], row['measurement_id'])).fetchone()
            if previous:
                if previous[0] != checksum:
                    raise ValueError(_tr('raspberry_sync_text_83'))
                counts['duplicates'] += 1
                counts[row['kind'] + '_duplicates'] += 1
            else:
                sensors = db.execute('SELECT id,plante_id,actif FROM capteurs WHERE UPPER(adresse_ble)=? AND actif=1',
                                     (row['sensor_id'].upper(),)).fetchall()
                if row['sensor_id'].upper() not in [s.upper() for s in config['sensors']] or len(sensors) != 1 or not sensors[0][2]:
                    raise ValueError(_tr('raspberry_sync_text_90'))
                values = [row[k] for k in ('temperature_c', 'moisture_percent', 'illuminance_lux', 'conductivity_us_cm')]
                if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values) or not -20 <= values[0] <= 60 or not 0 <= values[1] <= 100 or min(values[2:]) < 0:
                    raise ValueError('Valeurs invalides.')
                if row['kind'] == 'history':
                    raw = bytes.fromhex(row['raw']).hex()
                    frame = bytes.fromhex(raw)
                    if len(frame) != 16 or int.from_bytes(frame[:4], 'little') != row['sensor_seconds']:
                        raise ValueError('Historique brut invalide.')
                    decoded = [int.from_bytes(frame[4:6], 'little', signed=True)/10, frame[11],
                               int.from_bytes(frame[7:11], 'little'), int.from_bytes(frame[12:14], 'little')]
                    if decoded != values:
                        raise ValueError(_tr('raspberry_sync_text_102'))
                    # Legacy archive deduplicates by raw frame; keep only dated historical rows.
                    # A row without reliable date is acknowledged as undated, but not stored.
                    if (sensors[0][1] is not None and row['measured_at'] and row['time_quality'] == 'estimated_from_sensor_clock'
                            and is_within_assignment(db,sensors[0][0],row['measured_at'],history=True)):
                        db.execute('''INSERT OR IGNORE INTO historique_miflora_brut
                            (capteur_id,index_capteur,timestamp_capteur,date_heure_utc,temperature,
                             humidite,luminosite,conductivite,raw_hex,import_date,statut)
                            VALUES (?,-1,?,?,?,?,?,?,?,?,?)''',
                            (sensors[0][0], row['sensor_seconds'], row['measured_at'],
                             *values, raw, iso_utc(), 'raspberry_'+row['time_quality']))
                else:
                    try:
                        raw = bytes.fromhex(row['raw']).hex()
                    except (TypeError, ValueError):
                        raw = str(row['raw'])
                disposition = 'unassigned' if sensors[0][1] is None else 'undated'
                quality = 'estimated_from_sensor_clock' if row['kind'] == 'history' else 'ntp'
                if row['measured_at'] and row['time_quality'] == quality:
                    instant = vers_utc(row['measured_at'])
                    # Independently synchronized clocks can differ slightly. Keep
                    # the original timestamp, while rejecting material future dates.
                    if instant is None or instant > datetime.now(timezone.utc) + timedelta(seconds=5):
                        raise ValueError('Date invalide.')
                    date = iso_depuis_local(row['measured_at'])
                    if not date:
                        raise ValueError('Date invalide.')
                    if sensors[0][1] is None or not is_within_assignment(db,sensors[0][0],row['measured_at'],history=row['kind']=='history'):
                        # Preserve the exact observation in its durable receipt, not in
                        # plant history. A later association must not rewrite its context.
                        counts['unassigned'] += 1
                        counts[row['kind']+'_unassigned'] += 1
                        db.execute('INSERT INTO raspberry_receipts VALUES (?,?,?,?,?,?)',
                                   (row['device_id'],row['measurement_id'],checksum,json.dumps(row),iso_utc(),'unassigned'))
                        ack.append({'kind':row['kind'],'measurement_id':row['measurement_id'],'digest':checksum})
                        continue
                    # History contains internal time: absorb clock estimation drift.
                    tolerance = 120 if row['kind'] == 'history' else 1
                    duplicate = db.execute('''SELECT 1 FROM mesures WHERE capteur_id=?
                        AND LOWER(REPLACE(donnees_brutes,' ',''))=?
                        AND ABS(julianday(date_heure)-julianday(?))*86400 < ? LIMIT 1''',
                        (sensors[0][0], raw, date, tolerance)).fetchone()
                    disposition = 'duplicates' if duplicate else 'added'
                    if not duplicate:
                        db.execute('''INSERT INTO mesures(date_heure,temperature,humidite,luminosite,
                            conductivite,donnees_brutes,capteur_id) VALUES (?,?,?,?,?,?,?)''',
                            (date, *values, raw, sensors[0][0]))
                counts[disposition] += 1
                counts[row['kind'] + '_' + disposition] += 1
                db.execute('INSERT INTO raspberry_receipts VALUES (?,?,?,?,?,?)',
                           (row['device_id'], row['measurement_id'], checksum, json.dumps(row),
                            iso_utc(), disposition))
            ack.append({'kind': row['kind'], 'measurement_id': row['measurement_id'], 'digest': checksum})
        db.commit()
        return counts, {'device_id': config['device_id'], 'rows': ack}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def synchronize(config=None, sender=transport, db_path=None, collect_now=False, reason=None):
    import database
    from suivi_raspberry import load_config
    config = config or load_config(config_path())
    if config.get('away') or not config.get('enabled'):
        return {'ok': False, 'message': _tr('raspberry_sync_text_157')}
    with LOCK:
        totals = {'added': 0, 'duplicates': 0, 'undated': 0, 'unassigned': 0, 'history_unassigned': 0, 'current_unassigned': 0, 'history_added': 0, 'history_duplicates': 0, 'history_undated': 0, 'current_added': 0, 'current_duplicates': 0, 'current_undated': 0}
        pending_remaining = None
        wait_deadline = time.monotonic() + 120
        fresh_after = datetime.now(timezone.utc) - timedelta(seconds=5)
        fresh_sensors = set()
        wanted_sensors = {str(v).upper() for v in config.get('sensors', [])}
        imported_batches = 0
        wait_message = ''
        collect_message = ''
        collect_status = None
        collect_accepted = None
        running_retry_done = False
        history_status = 'unknown'
        history_completion_seen = False
        try:
            if collect_now:
                try:
                    request = {'reason': reason or 'manual', 'sensors': config.get('sensors', [])}
                    collect_response = sender(config, 'collect_now', request)
                    collect_status = collect_response.get('status')
                    collect_accepted = collect_response.get('accepted')
                    if collect_accepted:
                        collect_prefix = _tr('raspberry_sync_text_174')
                    elif collect_status == 'running':
                        collect_prefix = _tr('raspberry_sync_text_176')
                    elif collect_status == 'pending':
                        collect_prefix = _tr('raspberry_sync_text_178')
                    else:
                        collect_prefix = _tr('raspberry_sync_text_180')
                    collect_message = collect_prefix + ' ' + collect_response.get('message', '') + ' '
                except Exception as collect_error:
                    collect_status = 'unavailable'
                    collect_accepted = False
                    collect_message = _tr('raspberry_sync_text_185').format(v0=collect_error)
            garden_message = ''
            if sender is transport and db_path is None:
                try:
                    from garden_sync import synchronize as sync_garden
                    count=sync_garden(config,database.DB_PATH,sender)
                    garden_message=' '+_tr('garden_sync_ok').format(count=count)
                except Exception:
                    garden_message=' '+_tr('garden_sync_pending')
            # Bounded work: remaining batches resume at the next retry.
            for _ in range(81):
                batch = sender(config, 'export')
                pending_remaining = max(int(batch.get('pending', 0)) - len(batch.get('rows', [])), 0)
                counts, ack = import_batch(db_path or database.DB_PATH, batch, config)
                for key in totals:
                    totals[key] += counts.get(key,0)
                if batch['rows']:
                    imported_batches += 1
                for row in batch['rows']:
                    if row.get('kind') == 'current' and row.get('time_quality') == 'ntp':
                        measured = vers_utc(row.get('measured_at'))
                        if measured and fresh_after <= measured <= datetime.now(timezone.utc) + timedelta(seconds=5):
                            fresh_sensors.add(str(row.get('sensor_id', '')).upper())
                if ack['rows']:
                    response = sender(config, 'ack', ack)
                    if response.get('confirmed') != len(ack['rows']):
                        raise ValueError(_tr('raspberry_sync_text_241'))
                if batch['pending'] <= len(batch['rows']):
                    fresh_confirmed = bool(wanted_sensors) and wanted_sensors <= fresh_sensors
                    # A request made during the current-read phase is not queued by
                    # the Pi. Once that cycle has ended, request one replacement if
                    # it did not produce all the readings required by this attempt.
                    collection = batch.get('collection')
                    if (collect_now and not fresh_confirmed and collect_status == 'running'
                            and collect_accepted is False and not running_retry_done
                            and isinstance(collection, dict)
                            and collection.get('running') is False
                            and collection.get('request_pending') is False
                            and time.monotonic() < wait_deadline):
                        running_retry_done = True
                        retry = sender(config, 'collect_now', request)
                        collect_status = retry.get('status')
                        collect_accepted = retry.get('accepted')
                    history_status = history_state(batch.get('collection'), wanted_sensors, fresh_after) if collect_now else 'unknown'
                    collection_pending = collect_now and not fresh_confirmed and collect_status in ('pending', 'running')
                    history_pending = (collect_now and fresh_confirmed and history_status == 'pending') or (not collect_now and isinstance(batch.get('collection'),dict) and (batch['collection'].get('running') or batch['collection'].get('request_pending')))
                    if history_status != 'complete':
                        history_completion_seen = False
                    # Completion metadata can race with the preceding SELECT of outbox rows.
                    # Drain once more after first observing completion, before confirming it.
                    if collect_now and fresh_confirmed and history_status == 'complete' and not history_completion_seen:
                        history_completion_seen = True
                        continue
                    if (collection_pending or history_pending) and time.monotonic() < wait_deadline:
                        wait_message = _tr('raspberry_sync_text_200')
                        time.sleep(2)
                        continue
                    if collect_now and not fresh_confirmed:
                        return {'ok': False, 'message': _tr('sync_fresh_still_pending'),
                                'collection_pending': collection_pending, 'fresh_measurement_confirmed': False,
                                'collect_status': collect_status, 'collect_accepted': collect_accepted,
                                'pending_remaining': pending_remaining or 0, 'fresh_sensor_ids': sorted(fresh_sensors), **totals}

                    backup_message = ''
                    if sender is transport and db_path is None:
                        try:
                            from raspberry_backup import retrieve
                            backup_message = retrieve(config, Path(database.DB_PATH).parent.parent / '_security_backups/raspberry_daily')
                        except Exception:
                            backup_message = _tr('raspberry_sync_text_210')
                    if sender is transport and db_path is None:
                        try:
                            from lamp_sync import synchronize as sync_lamp
                            backup_message += ' ' + sync_lamp(config)
                        except Exception:
                            backup_message += _tr('lamp_sync_retry')
                    backup_message += garden_message
                    if collect_now:
                        backup_message += ' ' + _tr('raspberry_history_' + history_status)
                    if totals['unassigned']:
                        backup_message += ' '+_tr('raspberry_unassigned_kept').format(count=totals['unassigned'])
                    attente_message = ''
                    if pending_remaining:
                        attente_message = _tr('raspberry_sync_text_213').format(v0=pending_remaining)
                    history_message = (
                        _tr('raspberry_sync_text_215').format(v0=totals['history_added'], v1=totals['history_duplicates'], v2=totals['history_undated'])
                    )
                    return {'backup_message': backup_message, 'ok': True, 'fresh_measurement_confirmed': fresh_confirmed if collect_now else None, 'collection_pending': False, 'history_status': history_status, 'history_complete': history_status == 'complete', 'history_pending': bool(history_pending), 'fresh_sensor_ids': sorted(fresh_sensors), 'message': collect_message + wait_message + backup_message + ' ' + _tr('raspberry_sync_text_219').format(v0=totals['added'], v1=totals['duplicates'], v2=totals['undated']) + history_message + attente_message, 'collect_status': collect_status, 'collect_accepted': collect_accepted, 'pending_remaining': pending_remaining or 0, **totals}
                if imported_batches >= 20:
                    break
            raise RuntimeError(_tr('raspberry_sync_text_220'))
        except Exception as error:
            message = str(error) if isinstance(error, (ValueError, ConnectionError, RuntimeError)) else _tr('raspberry_sync_text_222')
            return {'ok': False, 'message': message, 'collect_status': collect_status, 'collect_accepted': collect_accepted, 'pending_remaining': pending_remaining, **totals}


def replay_recent_history(config=None, sender=transport, db_path=None, limit=500):
    """Re-import recent Raspberry history rows, including rows already confirmed on the Pi."""
    import database
    from suivi_raspberry import load_config
    config = config or load_config(config_path())
    if config.get('away') or not config.get('enabled'):
        return {'ok': False, 'message': _tr('raspberry_sync_text_157')}
    with LOCK:
        try:
            request = {'limit': limit, 'sensors': config.get('sensors', [])}
            batch = sender(config, 'export_history_recent', request)
            counts, ack = import_batch(db_path or database.DB_PATH, batch, config)
            if ack['rows']:
                response = sender(config, 'ack', ack)
                if response.get('confirmed') != len(ack['rows']):
                    raise ValueError(_tr('raspberry_sync_text_241'))
            message = (
                _tr('raspberry_sync_text_243').format(v0=counts['history_added'], v1=counts['history_duplicates'], v2=counts['history_undated'])
            )
            if not ack['rows']:
                message += _tr('raspberry_sync_text_248')
            return {'ok': True, 'message': message, 'mode': 'history_recent', **counts}
        except Exception as error:
            message = str(error) if isinstance(error, (ValueError, ConnectionError, RuntimeError)) else 'Relecture historique Raspberry interrompue.'
            return {'ok': False, 'message': message, 'mode': 'history_recent'}
def health_status(config=None, sender=transport):
    """Retourne le diagnostic santé Raspberry si la configuration est disponible."""
    from suivi_raspberry import load_config
    config = config or load_config(config_path())
    if config.get('away') or not config.get('enabled'):
        return {'ok': False, 'message': _tr('raspberry_sync_text_258')}
    try:
        return sender(config, 'health_status')
    except Exception as error:
        return {'ok': False, 'message': str(error)}
