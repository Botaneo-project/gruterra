"""Optional local environmental history; never contacts Netatmo."""
from __future__ import annotations
import math
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


def stations(path):
    path = Path(path)
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        return db.execute('SELECT DISTINCT home, station FROM export_observations ORDER BY home,station').fetchall()


def link(path, plant_id, plant_name, home, station):
    """Explicitly associate one existing export station with a plant."""
    path = Path(path)
    if not path.is_file() or not isinstance(plant_id, int) or not plant_name:
        raise ValueError('Station ou plante indisponible')
    with closing(sqlite3.connect(path)) as db:
        db.execute('BEGIN IMMEDIATE')
        try:
            if not db.execute('SELECT 1 FROM export_observations WHERE home=? AND station=? LIMIT 1', (home,station)).fetchone():
                raise ValueError('Station inconnue')
            db.execute('CREATE TABLE IF NOT EXISTS plant_environment_links_v1 (plant_id INTEGER PRIMARY KEY, plant_name TEXT NOT NULL, home TEXT NOT NULL, station TEXT NOT NULL)')
            db.execute('INSERT OR REPLACE INTO plant_environment_links_v1 VALUES (?,?,?,?)', (plant_id,plant_name,home,station))
            db.commit()
        except BaseException:
            db.rollback()
            raise


def linked(path, plant_id, plant_name):
    path = Path(path)
    if not path.is_file():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='plant_environment_links_v1'").fetchone():
            return None
        row = db.execute('SELECT home,station,plant_name FROM plant_environment_links_v1 WHERE plant_id=?', (plant_id,)).fetchone()
        return (row[0],row[1]) if row and row[2] == plant_name else None


def unlink(path, plant_id, plant_name):
    """Remove only the association, never the environmental observations."""
    path=Path(path)
    if not path.is_file():
        return False
    with closing(sqlite3.connect(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='plant_environment_links_v1'").fetchone():
            return False
        result=db.execute('DELETE FROM plant_environment_links_v1 WHERE plant_id=? AND plant_name=?',(plant_id,plant_name))
        db.commit()
        return result.rowcount == 1


def daily(path, home, station, limit=14):
    """Daily means of unambiguous exported pairs; counts reveal missing data."""
    if type(limit) is not int or not 1 <= limit <= 366:
        raise ValueError('Période invalide')
    path=Path(path)
    if not path.is_file():
        return []
    from netatmo_history_core import environmental_pairs
    # Period is bounded relative to the latest available export or API reading.
    rows=environmental_pairs(path,home,station,0,4102444800)
    rows.sort(key=lambda row:row[0],reverse=True)
    groups={}
    if not rows:
        return []
    last_day=datetime.fromtimestamp(rows[0][0],timezone.utc).astimezone(ZoneInfo('Europe/Paris')).date()
    first_day=(last_day-timedelta(days=limit-1)).isoformat()
    for ts,temp,humidity in reversed(rows):
        if temp is None or humidity is None or not (-80 <= temp <= 80 and 0 <= humidity <= 100):
            continue
        day=datetime.fromtimestamp(ts,timezone.utc).astimezone(ZoneInfo('Europe/Paris')).date().isoformat()
        if day < first_day:
            continue
        vpd=0.6108*math.exp(17.27*temp/(temp+237.3))*(1-humidity/100)
        groups.setdefault(day,[]).append((temp,humidity,vpd))
    return [{'day':day,'count':len(vals),'temperature':sum(x[0] for x in vals)/len(vals),
             'humidity':sum(x[1] for x in vals)/len(vals),'vpd':sum(x[2] for x in vals)/len(vals)}
            for day,vals in sorted(groups.items(),reverse=True)[:limit]]
