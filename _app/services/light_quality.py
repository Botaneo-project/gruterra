"""Opt-in per-sensor light quality policy; never alters raw observations."""
import math
import sqlite3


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
        return row[7] in sensor_ids and not isinstance(value,bool) and value is not None and math.isfinite(float(value)) and float(value)==0
    except (ValueError,TypeError,IndexError):return False


def split_light(rows,sensor_ids):
    """Separate only rows with zero light; preserve the original records."""
    valid=[];suspects=[]
    for row in rows:
        (suspects if is_suspect(row,sensor_ids) else valid).append(row)
    return valid,suspects


def mask_light(rows,sensor_ids):
    """Make analysis-only copies: zero lux becomes missing, all else survives."""
    result=[];suspects=[]
    for row in rows:
        if is_suspect(row,sensor_ids):
            copied=list(row);copied[4]=None;result.append(tuple(copied));suspects.append(row[0])
        else:result.append(row)
    return result,suspects


def mask_for_plant(database,plant_id,rows):
    """Apply configured policy without creating schema or changing observations."""
    from contextlib import closing
    with closing(database.get_connection()) as connection:
        ids=configured_sensors(connection,plant_id)
    return mask_light(rows,ids)
