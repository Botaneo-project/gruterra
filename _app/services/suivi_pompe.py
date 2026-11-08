"""Analyse descriptive d'un arrosage prévu ; aucune commande ni écriture."""
from datetime import datetime, timedelta
import math
import sqlite3

BASELINE_WINDOW = timedelta(hours=6)
FOLLOWUP_DELAY = timedelta(minutes=15)
FOLLOWUP_WINDOW = timedelta(hours=4)
MIN_COVERAGE = timedelta(hours=2)
MIN_SPACING = timedelta(minutes=30)
MAX_GAP = timedelta(hours=2)
RISE_POINTS = 2.0


def assess(expected_at, now, readings):
    """Return reaction, no_reaction, pending or insufficient with explanations.

    Input: same validated sensor only; sequence of (datetime, percent). The
    time is when the measurement was recorded, not a guarantee of sensor time.
    Caller is responsible for provenance and explicit test flags.
    """
    if not isinstance(expected_at, datetime) or not isinstance(now, datetime):
        raise ValueError('dates nécessaires')
    try:
        if now < expected_at: return {'state':'pending'}
        buckets={}
        for dt,value in readings:
            if not isinstance(dt,datetime) or isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<=100:
                continue
            if expected_at-BASELINE_WINDOW<=dt<=min(now,expected_at+FOLLOWUP_WINDOW):
                buckets.setdefault(dt,set()).add(float(value))
        # Conflicts cannot be used as evidence for either outcome.
        points=sorted((dt,next(iter(values))) for dt,values in buckets.items() if len(values)==1)
        before=[p for p in points if expected_at-BASELINE_WINDOW<=p[0]<expected_at]
        after=[p for p in points if expected_at+FOLLOWUP_DELAY<=p[0]<=expected_at+FOLLOWUP_WINDOW]
        if not before:return {'state':'insufficient','reason':'baseline'}
        base=before[-1]
        rising=[p for p in after if p[1]>=base[1]+RISE_POINTS]
        if len(rising)>=2 and rising[-1][0]-rising[0][0]>=MIN_SPACING:
            return {'state':'reaction','baseline':base,'observed':rising[0],'latest':rising[-1]}
        if now<expected_at+FOLLOWUP_WINDOW:return {'state':'pending','baseline':base}
        if rising:return {'state':'insufficient','reason':'unconfirmed_rise','baseline':base}
        if len(after)<3 or after[-1][0]-after[0][0]<MIN_COVERAGE:
            return {'state':'insufficient','reason':'coverage','baseline':base}
        if after[0][0]>expected_at+timedelta(hours=1) or after[-1][0]<expected_at+timedelta(hours=3):
            return {'state':'insufficient','reason':'coverage','baseline':base}
        if any(b[0]-a[0]>MAX_GAP for a,b in zip(after,after[1:])):
            return {'state':'insufficient','reason':'gap','baseline':base}
        if any(len(values)>1 for t,values in buckets.items() if expected_at-BASELINE_WINDOW<=t<=expected_at+FOLLOWUP_WINDOW):
            return {'state':'insufficient','reason':'conflict','baseline':base}
        return {'state':'no_reaction','baseline':base,'latest':after[-1]}
    except TypeError:
        return {'state':'insufficient','reason':'timezone'}


def valid_local_time(dt):
    """Reject clock-change ambiguous or nonexistent wall times in Paris."""
    from datetime import timezone
    from zoneinfo import ZoneInfo
    if not isinstance(dt,datetime) or dt.tzinfo is not None:return False
    zone=ZoneInfo('Europe/Paris')
    a=dt.replace(tzinfo=zone,fold=0);b=dt.replace(tzinfo=zone,fold=1)
    if a.utcoffset()!=b.utcoffset():return False
    return a.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)==dt


def latest_expected(first, interval_days, now):
    """Calendar-day schedule; refuse ambiguous dates rather than guessing."""
    if not isinstance(first,datetime) or not isinstance(now,datetime) or type(interval_days) is not int or not 1<=interval_days<=365:
        raise ValueError('invalid_schedule')
    if not valid_local_time(first) or not valid_local_time(now):return None
    if now<first:return None
    n=(now.date()-first.date()).days//interval_days
    target=first+timedelta(days=n*interval_days)
    if target>now:target-=timedelta(days=interval_days)
    if target<first or not valid_local_time(target):return None
    return target


def validate_profile(profile):
    """Opt-in profile. No guessed cadence, amount or sensor."""
    if not isinstance(profile,dict) or type(profile.get('enabled')) is not bool:
        raise ValueError('invalid_profile')
    if not profile['enabled']:return {'enabled':False}
    raw_first=profile.get('first')
    try:first=datetime.fromisoformat(raw_first) if raw_first else None
    except (ValueError,TypeError):raise ValueError('invalid_first') from None
    interval=profile.get('interval_days');sensor=profile.get('sensor_id')
    if (first is not None and not valid_local_time(first)) or type(interval) is not int or not 1<=interval<=365 or type(sensor) is not int or sensor<1:
        raise ValueError('invalid_profile')
    return {'enabled':True,'first':first.isoformat(timespec='minutes') if first else None,'interval_days':interval,'sensor_id':sensor}


def save_profile(connection, plant_id, profile):
    """Create/update only on an explicit action; validate sensor association."""
    if type(plant_id) is not int or plant_id<1:raise ValueError('invalid_plant')
    v=validate_profile(profile)
    if v['enabled'] and not connection.execute('SELECT 1 FROM capteurs WHERE id=? AND plante_id=? AND actif=1',(v['sensor_id'],plant_id)).fetchone():
        raise ValueError('invalid_sensor')
    with connection:
        connection.execute('CREATE TABLE IF NOT EXISTS pump_schedule_v1 (plant_id INTEGER PRIMARY KEY, enabled INTEGER NOT NULL, first TEXT, interval_days INTEGER, sensor_id INTEGER)')
        if not v['enabled']:
            connection.execute('UPDATE pump_schedule_v1 SET enabled=0 WHERE plant_id=?',(plant_id,))
        else:
            connection.execute('INSERT OR REPLACE INTO pump_schedule_v1 VALUES (?,?,?,?,?)',(plant_id,1,v['first'],v['interval_days'],v['sensor_id']))
    return v


def load_profile(connection, plant_id):
    exists=connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pump_schedule_v1'").fetchone()
    if not exists:return {'enabled':False}
    row=connection.execute('SELECT enabled,first,interval_days,sensor_id FROM pump_schedule_v1 WHERE plant_id=?',(plant_id,)).fetchone()
    if not row:return {'enabled':False}
    if not row[0]:
        return {'enabled':False,'first':row[1],'interval_days':row[2],'sensor_id':row[3]}
    return validate_profile({'enabled':True,'first':row[1],'interval_days':row[2],'sensor_id':row[3]})


def evaluate_profile(database, plant_id, now):
    """Read only; no scheduled pass or sensor measure is invented."""
    from contextlib import closing
    from botaneo_dates import vers_local_naif
    from services.suivi_arrosage_alertes import _eligible
    try:
        with closing(database.get_connection()) as connection:
            profile=load_profile(connection,plant_id)
            if not profile['enabled']:return {'state':'disabled'}
            linked=connection.execute('SELECT 1 FROM capteurs WHERE id=? AND plante_id=? AND actif=1',(profile['sensor_id'],plant_id)).fetchone()
        if not linked:return {'state':'insufficient','reason':'sensor'}
        rows=database.get_mesures_capteur(profile['sensor_id'],limite=-1)
        points=[]
        for row in rows:
            if len(row)<8 or row[7]!=profile['sensor_id'] or not _eligible(row):continue
            date=vers_local_naif(row[1])
            if date is not None and valid_local_time(date):points.append((date,row[3]))
        if profile['first'] is None:
            candidates=detect_large_rises(points,now)
            if not candidates:return {'state':'schedule_unknown'}
            candidate=candidates[-1]
            return {'state':'observed_candidate','candidate':candidate,'indicative_date':candidate['first_high'][0].date()+timedelta(days=profile['interval_days'])}
        due=latest_expected(datetime.fromisoformat(profile['first']),profile['interval_days'],now)
        if due is None:
            return {'state':'pending'} if now < datetime.fromisoformat(profile['first']) else {'state':'insufficient','reason':'timezone'}
        return {**assess(due,now,points),'expected_at':due}
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,sqlite3.Error,OSError):
        return {'state':'insufficient','reason':'configuration'}


def detect_large_rises(readings, now):
    """Candidates only: never assert irrigation, schedule, or infer missing data."""
    buckets={}
    for at,value in readings:
        if not isinstance(at,datetime) or at>now or isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<=100:continue
        buckets.setdefault(at,set()).add(float(value))
    points=sorted((at,next(iter(values))) for at,values in buckets.items() if len(values)==1)
    results=[]
    for before,after in zip(points,points[1:]):
        if before[1]==0 or after[1]-before[1]<5 or after[0]-before[0]>timedelta(hours=3):continue
        if results and after[0]-results[-1]['first_high'][0]<timedelta(hours=4):continue
        confirm=[p for p in points if after[0]+timedelta(minutes=30)<=p[0]<=after[0]+timedelta(hours=4) and p[1]>=before[1]+5]
        if not confirm:continue
        if any(len(values)>1 for at,values in buckets.items() if before[0]<=at<=confirm[0][0]):continue
        results.append({'baseline':before,'first_high':after,'confirmed':confirm[0]})
    return results
