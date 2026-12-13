"""S1 offline descriptive context. No application import, network or mutation."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
import math
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo
from .reader import readonly, bounded, SourceError
from .core import unique_metadata, date_value, quality, iso

UTC=timezone.utc

def optional_context(weather_path,schedule_path,plant_id,plant_name,start,end):
    """An unavailable optional source never blocks the independent soil report."""
    try:weather=weather_read(weather_path,plant_id,plant_name,start,end)
    except (OSError,ValueError,sqlite3.Error):
        weather={'status':'unavailable','rows':[],'warnings':['weather_read_failed_no_source_changed']}
    try:schedule=schedule_read(schedule_path,plant_id)
    except (OSError,ValueError,KeyError,TypeError):
        schedule={'status':'invalid_or_unreadable','history':[]}
    return weather,schedule

def table_columns(db,name):
    allowed={'export_observations','plant_environment_links_v1','api_weather_30m_v1','api_station_links_v1'}
    if name not in allowed:raise SourceError('unsupported_weather_table')
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,)).fetchone():return set()
    return {x[0] for x in db.execute('SELECT * FROM '+name+' LIMIT 0').description}

def weather_read(path,plant_id,plant_name,start,end,limit=250000):
    """One read snapshot; explicit current link only, no retrospective location claim."""
    if type(limit) is not int or not 1<=limit<=1000000:raise ValueError('invalid_limit')
    if start.tzinfo is None or end.tzinfo is None or start>=end:raise ValueError('invalid_bounds')
    result={'status':'unavailable','warnings':['current_environment_link_not_historical_location_proof'], 'rows':[]}
    if not Path(path).is_file():result['warnings'].append('weather_file_missing');return result
    with readonly(path) as db:
        required={'plant_environment_links_v1':{'plant_id','plant_name','home','station'},
                  'export_observations':{'home','station','timestamp_utc','temperature_c','humidity_percent','revision'}}
        for name,cols in required.items():
            if not cols<=table_columns(db,name):result['warnings'].append('weather_schema_missing:'+name);return result
        links=bounded(db.execute('SELECT home,station,plant_name FROM plant_environment_links_v1 WHERE plant_id=?',(plant_id,)),10)
        if len(links)!=1 or links[0][2]!=plant_name:result['warnings'].append('environment_link_missing_or_conflicting');return result
        home,station,_=links[0];result.update(station=station,status='read')
        last=db.execute('SELECT MAX(timestamp_utc) FROM export_observations WHERE home=? AND station=?',(home,station)).fetchone()[0]
        # Match installed conservative seam, but preserve ALL candidate revisions
        # for explicit conflict rejection in pure processing.
        rows=bounded(db.execute('SELECT timestamp_utc,temperature_c,humidity_percent,revision FROM export_observations WHERE home=? AND station=? AND timestamp_utc>=? AND timestamp_utc<? ORDER BY timestamp_utc',(home,station,start.timestamp(),end.timestamp())),limit)
        result['rows']=[(t,a,h,'export',str(rev)) for t,a,h,rev in rows]
        link_cols=table_columns(db,'api_station_links_v1');api_cols=table_columns(db,'api_weather_30m_v1')
        if {'home','station','device_id','module_id'}<=link_cols and {'device_id','module_id','timestamp_utc','temperature_c','humidity_percent','fetched_at_utc'}<=api_cols:
            ids=bounded(db.execute('SELECT device_id,module_id FROM api_station_links_v1 WHERE home=? AND station=?',(home,station)),10)
            if len(ids)==1:
                threshold=max(start.timestamp(),last+1801) if type(last) in (int,float) else start.timestamp()
                api=bounded(db.execute('SELECT timestamp_utc,temperature_c,humidity_percent FROM api_weather_30m_v1 WHERE device_id=? AND module_id=? AND timestamp_utc>=? AND timestamp_utc<? ORDER BY timestamp_utc',(*ids[0],threshold,end.timestamp())),limit-len(rows))
                result['rows'] += [(t,a,h,'api',None) for t,a,h in api]
                result['warnings'].append('export_api_seam_excludes_first_30min_overlap')
            else:result['warnings'].append('api_link_missing_or_conflicting')
        else:result['warnings'].append('api_optional_unavailable')
    return result

def weather_points(rows,start,end):
    groups=defaultdict(list);counts=Counter();out=[]
    for row in rows:
        t,a,h,source,revision=row
        if type(t) not in (int,float) or not math.isfinite(t):counts['invalid_timestamp']+=1;continue
        try:at=datetime.fromtimestamp(t,UTC)
        except (ValueError,OverflowError,OSError):counts['invalid_timestamp']+=1;continue
        if not start<=at<end:counts['outside_window']+=1;continue
        groups[at].append((a,h,source,revision))
    for at,items in sorted(groups.items()):
        revisions={x[3] for x in items if x[2]=='export'}
        invalid=any(type(a) not in (int,float) or type(h) not in (int,float) or not math.isfinite(a) or not math.isfinite(h) or not -80<=a<=80 or not 0<=h<=100 for a,h,_,_ in items)
        if invalid:counts['invalid_or_missing_pair_instants']+=1;continue
        values={(a,h) for a,h,_,_ in items}
        if len(values)!=1 or len(revisions)>1:counts['conflicting_instants']+=1;continue
        a,h=next(iter(values));vpd=0.6108*math.exp(17.27*a/(a+237.3))*(1-h/100)
        out.append({'at':at,'temperature_c':a,'humidity_pct':h,'vpd_kpa':vpd,'sources':sorted({x[2] for x in items})})
        counts['duplicates_collapsed']+=len(items)-1
    return out,dict(counts)

def bucket_summary(points,keys):
    """Equal weight per occupied UTC hour; no interpolation of missing hours."""
    groups=defaultdict(list)
    for p in points:groups[p['at'].replace(minute=0,second=0,microsecond=0)].append(p)
    means=[{k:sum(p[k] for p in group)/len(group) for k in keys} for group in groups.values()]
    stamps=sorted(p['at'] for p in points)
    return {'points':len(points),'occupied_utc_hours':len(groups),
            'first_at':iso(stamps[0]) if stamps else None,'last_at':iso(stamps[-1]) if stamps else None,
            'largest_gap_h':max(((b-a).total_seconds()/3600 for a,b in zip(stamps,stamps[1:])),default=None),
            **{k:sum(m[k] for m in means)/len(means) if means else None for k in keys}}

AIR_KEYS=('temperature_c','humidity_pct','vpd_kpa')

def air_daily(points,zone):
    groups=defaultdict(list)
    for p in points:groups[p['at'].astimezone(ZoneInfo(zone)).date().isoformat()].append(p)
    out=[]
    for day,ps in sorted(groups.items()):
        local=datetime.fromisoformat(day).replace(tzinfo=ZoneInfo(zone));next_day=local+timedelta(days=1)
        expected=(next_day.astimezone(UTC)-local.astimezone(UTC)).total_seconds()/3600
        out.append(dict(day=day,expected_local_day_hours=expected,**bucket_summary(ps,AIR_KEYS)))
    return out

def schedule_read(path,plant_id):
    if not Path(path).is_file():return {'status':'missing','history':[]}
    if Path(path).stat().st_size>1000000:raise ValueError('schedule_too_large')
    root=json.loads(Path(path).read_text(encoding='utf-8-sig'),object_pairs_hook=unique_metadata)
    if not isinstance(root,dict):raise ValueError('invalid_schedule')
    item=root.get(str(plant_id))
    if item is None:return {'status':'missing','history':[]}
    def clock(value):
        if not isinstance(value,str) or len(value)!=5 or value[2]!=':':raise ValueError('invalid_schedule_clock')
        h,m=value.split(':')
        if not h.isdigit() or not m.isdigit() or not 0<=int(h)<24 or not 0<=int(m)<60:raise ValueError('invalid_schedule_clock')
        return value
    def checked(row):
        s,e=clock(row['start']),clock(row['end'])
        if s==e:raise ValueError('invalid_schedule_equal')
        return {'start':s,'end':e}
    current=checked(item)
    if 'history' not in item:return dict(status='current_profile_undated',current=current,history=[])
    history=item['history']
    if not isinstance(history,list) or not 1<=len(history)<=2000:raise ValueError('invalid_schedule_history')
    out=[]
    for row in history:
        day=datetime.strptime(row['from'],'%Y-%m-%d').date().isoformat()
        out.append(dict(checked(row),**{'from':day}))
    if [r['from'] for r in out]!=sorted(set(r['from'] for r in out)) or checked(out[-1])!=current:raise ValueError('invalid_schedule_history')
    return dict(status='declared_history_not_power_confirmation',current=current,history=out)

def lamp_state(at,schedule,zone):
    local=at.astimezone(ZoneInfo(zone));wall=local.replace(tzinfo=None)
    known=False
    for day in (local.date(),local.date()-timedelta(days=1)):
        rows=[r for r in schedule.get('history',[]) if r['from']<=day.isoformat()]
        if not rows:continue
        if day==local.date():known=True
        r=rows[-1];a=datetime.fromisoformat(day.isoformat()+'T'+r['start']);b=datetime.fromisoformat(day.isoformat()+'T'+r['end'])
        if b<=a:b+=timedelta(days=1)
        if a<=wall<b:return True
    return False if known else None

def light_summary(points,schedule,zone):
    allpoints=[{'at':p['at'],'lux':p['value']} for p in points]
    on=[p for p in allpoints if lamp_state(p['at'],schedule,zone) is True]
    off=[p for p in allpoints if lamp_state(p['at'],schedule,zone) is False]
    return {'all_observed_hours':bucket_summary(allpoints,('lux',)),
            'declared_lamp_window':bucket_summary(on,('lux',)),
            'outside_declared_window':bucket_summary(off,('lux',)),
            'unclassified_points':len(allpoints)-len(on)-len(off),
            'limits':['occupied_hour_mean_not_24h_time_mean','declared_window_not_actual_power','natural_artificial_not_separable','no_lux_to_ppfd_conversion']}

def enrich(data,report,weather,schedule,start,end,zone):
    air,diag=weather_points(weather.get('rows',[]),start,end)
    q=quality(data['readings'],start,end,end,zone,data['zero_sensors'],data['boundaries'],data['plant']['id'])
    output={'schema_version':'seasonal-s1-offline-1','s0':report,'environment':{k:v for k,v in weather.items() if k!='rows'},
            'weather_quality':diag,'daily_air':air_daily(air,zone),'schedule':schedule,'segments':[],
            'limits':['cross_database_snapshots_not_atomic','environment_link_current_only','no_seasonality_or_causal_proof','no_recommendation_or_calibrated_percentage']}
    for s in report['sensors']:
        series=q['sensors'].get((s['sensor_id'],s['epoch']),{'metrics':{'illuminance_lux':[]}})['metrics']['illuminance_lux']
        cycles=[]
        for cycle in s['cycles']:
            a=date_value(cycle['session_start'])[0];following=date_value(cycle['next_session'])[0] if cycle['next_session'] else None
            b=min(end,following) if following else end
            ps=[p for p in air if a<=p['at']<b];ls=[p for p in series if a<=p['at']<b]
            cycles.append({'session_start':cycle['session_start'],'cutoff':iso(b),
                           'air':bucket_summary(ps,AIR_KEYS),'light':light_summary(ls,schedule,zone)})
        output['segments'].append({'sensor_id':s['sensor_id'],'epoch':s['epoch'],'cycles':cycles})
    return output
