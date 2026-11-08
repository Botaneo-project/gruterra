"""Projection stricte et collecte facultative du diagnostic Raspberry."""
import json, math, shlex, subprocess
from datetime import datetime
from pathlib import Path

SERVICES=('botaneo-collector.service','botaneo-web.service','botaneo-collect.timer','botaneo-backup.timer','gruterra-weather.timer')
STATUS={'active','inactive','failed','activating','deactivating','unknown','unavailable'}

def clean(data):
    if not isinstance(data,dict) or data.get('schema_version')!=1:raise ValueError('invalid')
    stamp=data.get('created_utc')
    try:
        dt=datetime.fromisoformat(stamp)
        if dt.tzinfo is None:raise ValueError()
        stamp=dt.isoformat(timespec='seconds')
    except (ValueError,TypeError):raise ValueError('invalid') from None
    system=data.get('system',{}); states=data.get('services',{}); backup=data.get('backups',{}); sensor=data.get('sensor_summary',{})
    if not all(isinstance(x,dict) for x in (system,states,backup,sensor)):raise ValueError('invalid')
    free=system.get('free_disk_percent')
    if free is not None and (type(free) not in (float,int) or not math.isfinite(free) or not 0<=free<=100):raise ValueError('invalid')
    def count(x):
        if x is not None and (type(x) is not int or not 0<=x<=100000000):raise ValueError('invalid')
        return x
    backups={}
    for key in ('sensor','weather'):
        item=backup.get(key,{})
        if not isinstance(item,dict) or item.get('status') not in ('ok','missing','unavailable'):raise ValueError('invalid')
        backups[key]={'status':item['status'],'count':count(item.get('count'))}
    st=sensor.get('status')
    if st not in ('ok','missing','unavailable'):raise ValueError('invalid')
    last=sensor.get('last_measurement')
    if last is not None:
        try:
            dt=datetime.fromisoformat(last)
            if dt.tzinfo is None:raise ValueError()
            last=dt.isoformat(timespec='seconds')
        except (ValueError,TypeError):raise ValueError('invalid') from None
    if any(states.get(k) not in STATUS for k in SERVICES):raise ValueError('invalid')
    bt=data.get('bluetooth')
    if bt not in ('on','off','unknown','unavailable'):raise ValueError('invalid')
    return {'schema_version':1,'created_utc':stamp,'system':{'platform':system.get('platform') if system.get('platform') in ('linux','other') else 'other','architecture':system.get('architecture') if system.get('architecture') in ('aarch64','armv7l','x86_64','other') else 'other','free_disk_percent':free},'services':{k:states[k] for k in SERVICES},'bluetooth':bt,'backups':backups,'sensor_summary':{'status':st,'measurement_count':count(sensor.get('measurement_count')),'last_measurement':last,'sensors_with_error':count(sensor.get('sensors_with_error')),'incomplete_history_runs_24h':count(sensor.get('incomplete_history_runs_24h'))}}

def collect(config, *, demo=False, runner=subprocess.run):
    if demo: return None
    from suivi_raspberry import validate
    validate(config)
    if not config.get('enabled'):raise ConnectionError('raspberry_disabled')
    root=config.get('installation_home')
    cmd='python3 -'+(' --base '+shlex.quote(root) if root else '')
    args=['ssh','-i',config['key'],'-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8',config['user']+'@'+config['host'],cmd]
    source=(Path(__file__).parent/'raspberry_diagnostic_remote.py').read_text(encoding='utf8')
    try:
        p=runner(args,input=source.encode('utf-8'),capture_output=True,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if p.returncode or len(p.stdout)>16384:raise ValueError()
        return clean(json.loads(p.stdout.decode('utf-8')))
    except (OSError,subprocess.TimeoutExpired,UnicodeError,ValueError,TypeError):raise ConnectionError('raspberry_unavailable') from None
