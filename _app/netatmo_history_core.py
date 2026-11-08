"""30-minute Netatmo history ingestion, isolated from OAuth and existing exports."""
import math
import sqlite3
from contextlib import closing
from pathlib import Path

STEP = 1800
MAX_ROWS = 1024

class HistoryError(ValueError):
    pass


def parse_response(payload, start, end):
    """Parse optimize=false getmeasure output, rejecting ambiguous responses."""
    if not isinstance(payload, dict) or payload.get('status') != 'ok' or not isinstance(payload.get('body'), dict):
        raise HistoryError('invalid_response')
    if type(start) is not int or type(end) is not int or start >= end:
        raise HistoryError('invalid_interval')
    if len(payload['body']) > MAX_ROWS:
        raise HistoryError('too_many_measurements')
    points = []
    seen = set()
    for stamp, values in payload['body'].items():
        try:
            timestamp = int(stamp)
        except (ValueError, TypeError):
            raise HistoryError('invalid_timestamp') from None
        if timestamp in seen or not isinstance(values, list) or len(values) != 2:
            raise HistoryError('invalid_measurement')
        seen.add(timestamp)
        # Netatmo can timestamp an aggregate outside the requested bounds.
        if not start <= timestamp < end:
            continue
        checked = []
        for value, low, high in zip(values, (-80, 0), (80, 100)):
            if value is None:
                checked.append(None)
            elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
                raise HistoryError('invalid_value')
            else:
                checked.append(float(value))
        points.append((timestamp, *checked))
    if len(points) > MAX_ROWS:
        raise HistoryError('too_many_measurements')
    return sorted(points)


def ingest(db_path, device_id, module_id, points, fetched_at):
    """Atomic and idempotent import; differing revisions are preserved."""
    if not device_id or not module_id or type(fetched_at) is not int:
        raise HistoryError('invalid_identity')
    with closing(sqlite3.connect(db_path)) as db:
        db.execute('BEGIN IMMEDIATE')
        try:
            db.execute('''CREATE TABLE IF NOT EXISTS api_weather_30m_v1 (
              device_id TEXT NOT NULL, module_id TEXT NOT NULL, timestamp_utc INTEGER NOT NULL,
              temperature_c REAL, humidity_percent REAL, fetched_at_utc INTEGER NOT NULL,
              UNIQUE(device_id,module_id,timestamp_utc,temperature_c,humidity_percent))''')
            inserted = 0
            for timestamp, temperature, humidity in points:
                if db.execute('''SELECT 1 FROM api_weather_30m_v1 WHERE device_id=? AND module_id=?
                    AND timestamp_utc=? AND temperature_c IS ? AND humidity_percent IS ?''',
                    (device_id,module_id,timestamp,temperature,humidity)).fetchone():
                    continue
                db.execute('INSERT INTO api_weather_30m_v1 VALUES (?,?,?,?,?,?)',
                    (device_id,module_id,timestamp,temperature,humidity,fetched_at))
                inserted += 1
            db.commit()
            return inserted
        except BaseException:
            db.rollback()
            raise


def parameters(device_id, module_id, start, end):
    if not device_id or (module_id is not None and not module_id) or type(start) is not int or type(end) is not int or start >= end or end-start > STEP*(MAX_ROWS-2):
        raise HistoryError('invalid_request')
    result={'device_id':device_id,'scale':'30min','type':'Temperature,Humidity',
            'date_begin':start,'date_end':end-1,'limit':MAX_ROWS,'optimize':'false'}
    if module_id is not None: result['module_id']=module_id
    return result


def merged_pairs(db_path, home, station, device_id, module_id, start, end):
    """Read export and API without overlaps; conflicting revisions are excluded.

    API data at or before the last export timestamp + 30 minutes is omitted:
    until the two representations' time convention is validated, losing one
    transition interval is safer than counting the same period twice.
    """
    if not all((home, station, device_id, module_id)) or start >= end:
        raise HistoryError('invalid_identity')
    with closing(sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=ro', uri=True)) as db:
        last = db.execute('SELECT MAX(timestamp_utc) FROM export_observations WHERE home=? AND station=?', (home, station)).fetchone()[0]
        exported = db.execute('''SELECT timestamp_utc, temperature_c, humidity_percent
          FROM export_observations o WHERE home=? AND station=? AND timestamp_utc>=? AND timestamp_utc<?
          AND NOT EXISTS (SELECT 1 FROM export_observations x WHERE x.home=o.home AND x.station=o.station
            AND x.timestamp_utc=o.timestamp_utc AND x.revision<>o.revision)''', (home, station, start, end)).fetchall()
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='api_weather_30m_v1'").fetchone()
        if not exists:
            return sorted(exported)
        threshold = max(start, last + STEP + 1) if last is not None else start
        api = db.execute('''SELECT timestamp_utc, MIN(temperature_c), MIN(humidity_percent)
          FROM api_weather_30m_v1 WHERE device_id=? AND module_id=? AND timestamp_utc>=? AND timestamp_utc<?
          GROUP BY timestamp_utc HAVING COUNT(*)=1''', (device_id, module_id, threshold, end)).fetchall()
        return sorted(exported + api)


def sync_known_station(db_path, api, station_data, now, request_get):
    """Synchronize only an unambiguously matched main station after normal refresh.

    No credentials are copied. This function does not refresh OAuth: its caller
    must invoke it after the existing station request has completed.
    """
    from pathlib import Path
    p=Path(db_path)
    if not p.is_file():
        return {'status':'no_export','added':0}
    if not isinstance(station_data,list):
        return {'status':'unavailable','added':0}
    with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        stations=db.execute('SELECT DISTINCT home,station FROM export_observations').fetchall()
        links=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='plant_environment_links_v1'").fetchone()
        if not links:
            return {'status':'no_link','added':0}
        used=set(db.execute('SELECT DISTINCT home,station FROM plant_environment_links_v1').fetchall())
        pairs=[]
        for home,station in stations:
            if (home,station) not in used: continue
            candidates=[s for s in station_data if s.get('nom')==f'{home} ({station})' and s.get('id')]
            if len(candidates)==1: pairs.append((home,station,candidates[0]['id']))
        if len(pairs)!=1:
            return {'status':'ambiguous','added':0}
        home,station,device=pairs[0]
        last=db.execute('SELECT MAX(timestamp_utc) FROM export_observations WHERE home=? AND station=?',(home,station)).fetchone()[0]
        has_table=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='api_weather_30m_v1'").fetchone()
        latest=(db.execute('SELECT MAX(timestamp_utc) FROM api_weather_30m_v1 WHERE device_id=? AND module_id=?',(device,device)).fetchone()[0] if has_table else None)
    if last is None: return {'status':'no_export','added':0}
    start=max(last,latest-7200 if latest is not None else last)
    # Stable UTC boundaries keep repeated aggregations aligned.
    start=(start//STEP)*STEP
    if start>=now: return {'status':'up_to_date','added':0}
    config=api.charger_configuration()
    access=config.get('access_token')
    if not access: return {'status':'auth_required','added':0}
    added=0
    while start<now:
        end=min(now,start+STEP*(MAX_ROWS-2))
        try:
            result=request_get('https://api.netatmo.com/api/getmeasure', headers={'Authorization':'Bearer '+access}, params=parameters(device,None,start,end),timeout=15)
            if result.status_code==401:return {'status':'auth_required','added':added}
            if result.status_code!=200:return {'status':'network_error','added':added}
            points=parse_response(result.json(),start,end)
            added+=ingest(p,device,device,points,now)
        except (OSError,ValueError,sqlite3.Error,KeyError,TypeError):
            return {'status':'unavailable','added':added}
        start=end
    with closing(sqlite3.connect(p)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS api_station_links_v1 (home TEXT NOT NULL, station TEXT NOT NULL, device_id TEXT NOT NULL, module_id TEXT NOT NULL, PRIMARY KEY(home,station))')
        existing=db.execute('SELECT device_id,module_id FROM api_station_links_v1 WHERE home=? AND station=?',(home,station)).fetchone()
        if existing is not None and existing!=(device,device): return {'status':'ambiguous','added':added}
        db.execute('INSERT OR IGNORE INTO api_station_links_v1 VALUES (?,?,?,?)',(home,station,device,device))
    return {'status':'ok','added':added}


def environmental_pairs(db_path, home, station, start, end):
    """Read selected station, including API when an explicit local mapping exists."""
    with closing(sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=ro',uri=True)) as db:
        exists=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='api_station_links_v1'").fetchone()
        link=db.execute('SELECT device_id,module_id FROM api_station_links_v1 WHERE home=? AND station=?',(home,station)).fetchone() if exists else None
        if not link:
            return db.execute('''SELECT timestamp_utc,temperature_c,humidity_percent FROM export_observations o
             WHERE home=? AND station=? AND timestamp_utc>=? AND timestamp_utc<? AND NOT EXISTS
             (SELECT 1 FROM export_observations x WHERE x.home=o.home AND x.station=o.station
             AND x.timestamp_utc=o.timestamp_utc AND x.revision<>o.revision) ORDER BY timestamp_utc''', (home,station,start,end)).fetchall()
    return merged_pairs(db_path,home,station,*link,start,end)
