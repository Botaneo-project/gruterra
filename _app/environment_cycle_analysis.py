"""Descriptive comparisons of local watering and imported environmental data.

No network, mutation, causal diagnosis or automatic watering.
"""
from __future__ import annotations
import math
import sqlite3
from contextlib import closing
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS=ZoneInfo('Europe/Paris')
MIN_PAIRS_PER_DAY=36  # conservative threshold for a 30-minute export
MIN_COVERED_DAYS=5


def _local(value):
    try:
        d=datetime.fromisoformat(str(value).replace('Z','+00:00'))
    except (TypeError, ValueError):
        return None
    if d.tzinfo is not None:
        return d.astimezone(PARIS)
    a=d.replace(tzinfo=PARIS,fold=0);b=d.replace(tzinfo=PARIS,fold=1)
    if a.utcoffset()!=b.utcoffset():
        return None  # ambiguous or nonexistent local time: do not guess
    return a


def _utc_midnight(day):
    return int(datetime.combine(day,time.min,tzinfo=PARIS).timestamp())


def environment_window(path,home,station,start,end):
    """Observed daily means on [start,end); never interpolate missing readings."""
    if not isinstance(start,date) or not isinstance(end,date) or end<=start:
        raise ValueError('Invalid date window')
    p=Path(path)
    if not p.is_file():
        return {'days':0,'pairs':0,'expected_days':(end-start).days,'temperature':None,'humidity':None,'vpd':None}
    from netatmo_history_core import environmental_pairs
    rows=environmental_pairs(p,home,station,_utc_midnight(start),_utc_midnight(end))
    groups={}
    for timestamp,temp,humidity in rows:
        if not isinstance(temp,(int,float)) or not isinstance(humidity,(int,float)):
            continue
        if not math.isfinite(temp) or not math.isfinite(humidity) or not -80<=temp<=80 or not 0<=humidity<=100:
            continue
        day=datetime.fromtimestamp(timestamp,timezone.utc).astimezone(PARIS).date()
        vpd=0.6108*math.exp(17.27*temp/(temp+237.3))*(1-humidity/100)
        groups.setdefault(day,[]).append((temp,humidity,vpd))
    qualified=[values for values in groups.values() if len(values)>=MIN_PAIRS_PER_DAY]
    result={'days':len(qualified),'pairs':sum(map(len,qualified)), 'expected_days':(end-start).days,
            'temperature':None,'humidity':None,'vpd':None}
    if len(qualified)>=MIN_COVERED_DAYS:
        for i,key in enumerate(('temperature','humidity','vpd')):
            result[key]=sum(sum(row[i] for row in values)/len(values) for values in qualified)/len(qualified)
    return result


def comparisons(plant_db,weather_db,plant_id,home,station,limit=4):
    """Return recent sessions and 7-day weather comparisons when well covered."""
    from database import construire_sessions_arrosage
    path=Path(plant_db)
    if not path.is_file() or not Path(weather_db).is_file():
        return []
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        water=db.execute('''SELECT id,plante_id,date_heure,quantite_ml,type,fertilisant,dosage,
             commentaire,type_eau,rappel_date,rappel_fait,etat_sante
             FROM arrosages WHERE plante_id=? ORDER BY date_heure''',(plant_id,)).fetchall()
        sensors=db.execute('SELECT id,nom FROM capteurs WHERE plante_id=? AND actif=1',(plant_id,)).fetchall()
        readings=db.execute('SELECT date_heure,humidite FROM mesures WHERE capteur_id=? AND humidite IS NOT NULL ORDER BY date_heure',(sensors[0][0],)).fetchall() if len(sensors)==1 else []
    sessions=construire_sessions_arrosage(water)
    valid=[]
    for s in sessions:
        start=_local(s['date_debut']);end=_local(s['date_fin'])
        if start is not None and end is not None:valid.append((s,start,end))
    observations=[]
    for stamp,value in readings:
        dt=_local(stamp)
        if dt is not None and isinstance(value,(int,float)) and math.isfinite(value) and 0<=value<=100:
            observations.append((dt,float(value)))
    observations.sort(key=lambda v:v[0].timestamp())
    out=[]
    for index,(session,start,end) in enumerate(valid):
        next_start=valid[index+1][1] if index+1<len(valid) else None
        cutoff=min(end+timedelta(days=7),next_start) if next_start else end+timedelta(days=7)
        prior=[r for r in observations if timedelta(0)<start-r[0]<=timedelta(hours=12)]
        after=[r for r in observations if end<=r[0]<cutoff]
        before_start=start.date()-timedelta(days=7);after_start=end.date()+timedelta(days=1)
        after_end=after_start+timedelta(days=7)
        if next_start:after_end=min(after_end,next_start.date())
        before=environment_window(weather_db,home,station,before_start,start.date())
        following=(environment_window(weather_db,home,station,after_start,after_end)
                   if after_end>after_start else {'days':0,'pairs':0,'expected_days':0,'temperature':None,'humidity':None,'vpd':None})
        out.append({'start':start,'end':end,'volume':session['quantite_totale_ml'],
                    'partial':session['quantite_partielle'],'apports':len(session['apports']),
                    'sensor':sensors[0][1] if len(sensors)==1 else None,
                    'initial':prior[-1] if prior else None,'last':after[-1] if after else None,
                    'before':before,'after':following,'before_start':before_start,
                    'before_end':start.date(),'after_start':after_start,'after_end':after_end})
    return list(reversed(out[-limit:]))
