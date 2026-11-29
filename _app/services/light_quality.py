"""Light quality for analysis; never alters raw observations."""
import math
import sqlite3

# Conservative sanity limit, not a sensor specification or a calibration.
# Values above this limit are implausible for ambient light; keep the raw row.
MAX_PLAUSIBLE_LUX = 10_000_000


def configured_sensors(connection,plant_id):
    """Read only; absent policy table means default: preserve all zeros."""
    exists=connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='light_zero_policy_v1'").fetchone()
    if not exists:return set()
    return {row[0] for row in connection.execute('''SELECT p.sensor_id FROM light_zero_policy_v1 p
        JOIN capteurs c ON c.id=p.sensor_id WHERE c.plante_id=? AND c.actif=1 AND p.enabled=1''',(plant_id,))}


def set_policy(connection,plant_id,sensor_id,enabled):
    if type(plant_id) is not int or type(sensor_id) is not int or type(enabled) is not bool:raise ValueError('invalid_policy')
    if not connection.execute('SELECT 1 FROM capteurs WHERE id=? AND plante_id=? AND actif=1',(sensor_id,plant_id)).fetchone():raise ValueError('invalid_sensor')
    with connection:
        connection.execute('CREATE TABLE IF NOT EXISTS light_zero_policy_v1 (sensor_id INTEGER PRIMARY KEY, enabled INTEGER NOT NULL)')
        connection.execute('INSERT OR REPLACE INTO light_zero_policy_v1(sensor_id,enabled) VALUES(?,?)',(sensor_id,int(enabled)))


def is_suspect(row,sensor_ids):
    try:
        value=row[4]
        if value is None:
            return False
        if isinstance(value, bool):
            return True
        number = float(value)
        if not math.isfinite(number) or number < 0 or number > MAX_PLAUSIBLE_LUX:
            return True
        return number == 0 and row[7] in sensor_ids
    except (ValueError,TypeError,IndexError,OverflowError):return True


def split_light(rows,sensor_ids):
    """Separate suspect light readings; preserve the original records."""
    valid=[];suspects=[]
    for row in rows:
        (suspects if is_suspect(row,sensor_ids) else valid).append(row)
    return valid,suspects


def mask_light(rows,sensor_ids):
    """Make analysis-only copies: suspect light becomes missing."""
    result=[];suspects=[]
    for row in rows:
        if is_suspect(row,sensor_ids):
            copied=list(row);copied[4]=None;result.append(tuple(copied));suspects.append(row[0])
        else:result.append(row)
    return result,suspects


def mask_corrupted_soil(rows):
    """Conservatively mask soil readings from a clearly corrupted frame.

    This is not a rule that zero humidity or low conductivity is invalid.
    Both must coincide with an implausibly high light reading in the same row.
    """
    from datetime import datetime
    rows = list(rows)
    peers = {}
    for row in rows:
        try:
            raw = row[6]
            if not isinstance(raw, str) or len(bytes.fromhex(raw)) != 16:
                continue
            key = (row[7], raw[:8].lower())
            peers.setdefault(key, []).append(row)
        except (ValueError, TypeError, IndexError):
            continue
    result = []
    suspects = []
    for row in rows:
        try:
            extreme = (float(row[4]) > MAX_PLAUSIBLE_LUX and
                       float(row[3]) == 0 and 0 <= float(row[5]) <= 4)
            duplicate = False
            raw = row[6]
            if float(row[3]) == 0 and isinstance(raw, str) and len(bytes.fromhex(raw)) == 16:
                when = datetime.fromisoformat(row[1])
                for other in peers.get((row[7], raw[:8].lower()), ()):
                    if other[0] == row[0] or other[3] is None or float(other[3]) < 5:
                        continue
                    if abs((datetime.fromisoformat(other[1]) - when).total_seconds()) <= 60:
                        duplicate = True
                        break
            corrupted = extreme or duplicate
        except (ValueError, TypeError, IndexError, OverflowError):
            corrupted = False
        if corrupted:
            copied = list(row)
            copied[3] = copied[4] = copied[5] = None
            if extreme:
                copied[2] = None  # HHCC confirms this entire historical frame is invalid.
            result.append(tuple(copied))
            suspects.append(row[0])
        else:
            result.append(row)
    return result, suspects


def mask_for_plant(database,plant_id,rows):
    """Apply configured policy without creating schema or changing observations."""
    from contextlib import closing
    with closing(database.get_connection()) as connection:
        ids=configured_sensors(connection,plant_id)
    soil_masked, soil_suspects = mask_corrupted_soil(rows)
    masked, light_suspects = mask_light(soil_masked,ids)
    return masked, list(dict.fromkeys(soil_suspects + light_suspects))
