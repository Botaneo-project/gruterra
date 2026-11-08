"""Record future sensor assignments and quarantine uncertain older readings."""
from datetime import timedelta
import json
import sqlite3
from botaneo_dates import vers_utc

HISTORY_MARGIN_SECONDS=120


def ensure_schema(db):
    # Each statement participates in the caller's transaction; executescript
    # would implicitly commit, breaking the atomic sensor assignment.
    db.execute('''CREATE TABLE IF NOT EXISTS sensor_assignment_boundaries (
        sensor_id INTEGER PRIMARY KEY, plant_id INTEGER NOT NULL, started_utc TEXT NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS sensor_unassigned_history (
        sensor_id INTEGER NOT NULL, raw_hex TEXT NOT NULL, measured_at TEXT NOT NULL,
        payload TEXT NOT NULL, PRIMARY KEY(sensor_id,raw_hex,measured_at))''')
    db.execute('''CREATE TRIGGER IF NOT EXISTS sensor_assignment_insert
        AFTER INSERT ON capteurs WHEN NEW.plante_id IS NOT NULL AND NEW.actif=1
        BEGIN INSERT OR REPLACE INTO sensor_assignment_boundaries VALUES
        (NEW.id,NEW.plante_id,strftime('%Y-%m-%dT%H:%M:%fZ','now')); END''')
    db.execute('''CREATE TRIGGER IF NOT EXISTS sensor_assignment_update
        AFTER UPDATE OF plante_id ON capteurs
        WHEN NEW.plante_id IS NOT NULL AND NEW.actif=1 AND OLD.plante_id IS NOT NEW.plante_id
        BEGIN INSERT OR REPLACE INTO sensor_assignment_boundaries VALUES
        (NEW.id,NEW.plante_id,strftime('%Y-%m-%dT%H:%M:%fZ','now')); END''')
    db.execute('''CREATE TRIGGER IF NOT EXISTS sensor_assignment_remove
        AFTER UPDATE OF plante_id ON capteurs WHEN NEW.plante_id IS NULL AND OLD.plante_id IS NOT NULL
        BEGIN DELETE FROM sensor_assignment_boundaries WHERE sensor_id=NEW.id; END''')


def is_within_assignment(db,sensor_id,measured_at,*,history):
    try:
        row=db.execute('SELECT plant_id,started_utc FROM sensor_assignment_boundaries WHERE sensor_id=?',(sensor_id,)).fetchone()
    except sqlite3.OperationalError as exc:
        if 'no such table' in str(exc):return True  # legacy database, no invented date
        raise
    if not row:return True  # pre-existing assignment; no retroactive cutoff
    current=db.execute('SELECT plante_id FROM capteurs WHERE id=?',(sensor_id,)).fetchone()
    if not current or current[0]!=row[0]:return False
    start=vers_utc(row[1]);at=vers_utc(measured_at)
    if start is None or at is None:return False
    return at >= start + timedelta(seconds=HISTORY_MARGIN_SECONDS if history else 0)


def save_unassigned_history(db,sensor_id,raw_hex,measured_at,payload):
    db.execute('INSERT OR IGNORE INTO sensor_unassigned_history VALUES (?,?,?,?)',
               (sensor_id,raw_hex,measured_at,json.dumps(payload,ensure_ascii=False,sort_keys=True)))
