"""Read-only source, separate test archive. No hardware, network or calibration."""
import json
import math
import sqlite3
from pathlib import Path
from contextlib import contextmanager

@contextmanager
def connection(*args, **kwargs):
    db=sqlite3.connect(*args, **kwargs)
    try:
        with db:
            yield db
    finally:
        db.close()


def has_unassigned_records(db,sensor_id,address):
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='mesures'").fetchone() and db.execute('SELECT 1 FROM mesures WHERE capteur_id=? LIMIT 1',(sensor_id,)).fetchone():
        return True
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='raspberry_receipts'").fetchone():
        return False
    for (payload,) in db.execute("SELECT payload FROM raspberry_receipts WHERE disposition='unassigned'"):
        try:
            if str(json.loads(payload).get('sensor_id','')).upper()==address.upper():return True
        except (ValueError,TypeError,AttributeError):
            continue
    return False


def refresh(source, target, address):
    source, target = Path(source).resolve(), Path(target).resolve()
    if source == target:
        raise ValueError('Source and test archive must differ')
    target.parent.mkdir(parents=True, exist_ok=True)
    with connection(source.as_uri()+'?mode=ro', uri=True) as src:
        src.execute('BEGIN')
        sensors = src.execute('SELECT id,nom,plante_id FROM capteurs WHERE UPPER(adresse_ble)=? AND actif=1', (address.upper(),)).fetchall()
        if len(sensors) != 1:
            raise ValueError('Expected exactly one active sensor')
        sid, name, plant = sensors[0]
        # Assignment ends this test session. Never migrate or delete test rows.
        if plant is not None:
            return {'status':'frozen_assigned','added':0}
        rows = src.execute("SELECT device_id,measurement_id,payload,received_at FROM raspberry_receipts WHERE disposition='unassigned'").fetchall() if src.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='raspberry_receipts'").fetchone() else []
        local_rows = src.execute("SELECT id,date_heure,temperature,humidite,luminosite,conductivite,donnees_brutes FROM mesures WHERE capteur_id=?",(sid,)).fetchall() if src.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='mesures'").fetchone() else []
    added = invalid = 0
    with connection(target) as dst:
        dst.execute('CREATE TABLE IF NOT EXISTS plantes(id INTEGER PRIMARY KEY,nom TEXT,espece TEXT,emplacement TEXT,zone TEXT)')
        dst.execute('CREATE TABLE IF NOT EXISTS capteurs(id INTEGER PRIMARY KEY,nom TEXT,adresse_ble TEXT,plante_id INTEGER,actif INTEGER,date_fin TEXT)')
        dst.execute('CREATE TABLE IF NOT EXISTS mesures(id INTEGER PRIMARY KEY,date_heure TEXT,temperature REAL,humidite REAL,luminosite REAL,conductivite REAL,donnees_brutes TEXT,capteur_id INTEGER)')
        dst.execute('CREATE TABLE IF NOT EXISTS test_receipts(device TEXT,observation TEXT,kind TEXT,time_quality TEXT,measured_at TEXT,received_at TEXT,raw_payload TEXT,PRIMARY KEY(device,observation))')
        dst.execute("INSERT OR IGNORE INTO plantes VALUES(1,?,NULL,'Test',NULL)",(name+' — TEST',))
        dst.execute('INSERT OR IGNORE INTO capteurs VALUES(1,?,?,1,1,NULL)',(name,address))
        saved=dst.execute('SELECT adresse_ble FROM capteurs WHERE id=1').fetchone()
        if not saved or str(saved[0]).upper()!=address.upper():
            raise ValueError('Test archive belongs to another sensor')
        for device, mid, payload, received in rows:
            try:
                row=json.loads(payload)
                if str(row.get('sensor_id','')).upper()!=address.upper():
                    continue
                kind=row['kind']
                if kind not in ('current','history'):
                    raise ValueError()
                quality='ntp' if kind=='current' else 'estimated_from_sensor_clock'
                if row.get('time_quality')!=quality:
                    raise ValueError()
                from botaneo_dates import iso_depuis_local, vers_utc
                if not vers_utc(row.get('measured_at')):
                    raise ValueError()
                date=iso_depuis_local(row['measured_at'])
                values=[row[k] for k in ('temperature_c','moisture_percent','illuminance_lux','conductivity_us_cm')]
                if not all(type(v) in (int,float) and math.isfinite(v) for v in values):
                    raise ValueError()
            except (KeyError,ValueError,TypeError):
                invalid+=1
                continue
            inserted=dst.execute('INSERT OR IGNORE INTO test_receipts VALUES(?,?,?,?,?,?,?)',(device,mid,kind,quality,row['measured_at'],received,payload)).rowcount
            if inserted:
                dst.execute('INSERT INTO mesures(date_heure,temperature,humidite,luminosite,conductivite,donnees_brutes,capteur_id) VALUES(?,?,?,?,?,?,1)',(date,*values,row.get('raw','')))
                added+=1
        for mid, date, temp, moisture, light, conductivity, raw in local_rows:
            from botaneo_dates import vers_utc
            values=(temp,moisture,light,conductivity)
            if not vers_utc(date) or not all(v is None or (type(v) in (int,float) and math.isfinite(v)) for v in values):
                invalid+=1
                continue
            payload=json.dumps({'source':'pc','measured_at':date,'temperature_c':temp,'moisture_percent':moisture,'illuminance_lux':light,'conductivity_us_cm':conductivity,'raw':raw},ensure_ascii=False)
            inserted=dst.execute('INSERT OR IGNORE INTO test_receipts VALUES(?,?,?,?,?,?,?)',('pc-local',str(sid)+':'+str(mid),'pc','local',date,date,payload)).rowcount
            if inserted:
                duplicate=bool(raw) and dst.execute('''SELECT 1 FROM mesures WHERE donnees_brutes=?
                    AND ABS(julianday(date_heure)-julianday(?))*86400<1 LIMIT 1''',(raw,date)).fetchone()
                if not duplicate:
                    dst.execute('INSERT INTO mesures(date_heure,temperature,humidite,luminosite,conductivite,donnees_brutes,capteur_id) VALUES(?,?,?,?,?,?,1)',(date,*values,raw))
                    added+=1
        count=dst.execute('SELECT count(*) FROM mesures').fetchone()[0]
    return {'status':'test','added':added,'total':count,'invalid':invalid}
