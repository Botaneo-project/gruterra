"""Read-only status of the Raspberry backup services, without credentials or data."""
import subprocess
from datetime import datetime, timezone
from pathlib import Path

STALE_HOURS={'local':36,'data_ftps':36,'program_ftps':192,'data_mail':120,'program_mail':192}
TIMERS={'local':'botaneo-backup.timer','data_ftps':'gruterra-backup-data-ftps.timer','program_ftps':'gruterra-backup-program-ftps.timer','data_mail':'gruterra-backup-data-mail.timer','program_mail':'gruterra-backup-program-mail.timer'}
UNITS={'local':'botaneo-backup.service','data_ftps':'gruterra-backup-data-ftps.service','program_ftps':'gruterra-backup-program-ftps.service','data_mail':'gruterra-backup-data-mail.service','program_mail':'gruterra-backup-program-mail.service','alert':'gruterra-backup-alert.service'}

def parse(text, *, now=None):
    now=now or datetime.now(timezone.utc)
    blocks=[];current={}
    for line in text.splitlines():
        if not line.strip():
            if current:blocks.append(current);current={}
            continue
        if '=' in line:
            key,value=line.split('=',1)
            if key in ('Id','LoadState','Result','ExecMainStartTimestamp','ExecMainExitTimestamp','ActiveState','UnitFileState'):current[key]=value
    if current:blocks.append(current)
    by_id={b.get('Id'):b for b in blocks};result={}
    for key,unit in UNITS.items():
        row=by_id.get(unit,{})
        if not row or row.get('LoadState')!='loaded':state='unavailable'
        elif row.get('ActiveState') in ('active','activating'):state='running'
        elif not row.get('ExecMainStartTimestamp'):state='never'
        elif row.get('Result')=='success' and row.get('ExecMainExitTimestamp'):state='success'
        elif row.get('Result') in ('','success'):state='running'
        else:state='failed'
        stamp=row.get('ExecMainExitTimestamp') or row.get('ExecMainStartTimestamp') or ''
        display=stamp
        if stamp.startswith('@'):
            try:
                dt=datetime.fromtimestamp(int(stamp[1:]),timezone.utc);display=dt.astimezone().strftime('%d/%m/%Y %H:%M')
                age=(now-dt).total_seconds()
                if state=='success' and key in STALE_HOURS:
                    if age < -300:state='clock_unknown'
                    elif age > STALE_HOURS[key]*3600:state='stale'
            except (ValueError,OverflowError,OSError):display='';state='clock_unknown' if state=='success' else state
        timer=by_id.get(TIMERS.get(key,''),{})
        schedule='not_applicable' if key=='alert' else 'unknown' if not timer or timer.get('LoadState')!='loaded' else 'active' if timer.get('ActiveState')=='active' and timer.get('UnitFileState') in ('enabled','enabled-runtime') else 'disabled'
        result[key]={'state':state,'time':display,'schedule':schedule}
    return result

def read_status(*,demo=False,runner=subprocess.run):
    if demo:
        return {'ok':True,'demo':True,'items':{k:{'state':('never' if k=='alert' else 'success'),'time':('' if k=='alert' else '2026-01-02 05:00'),'schedule':('not_applicable' if k=='alert' else 'active')} for k in UNITS}}
    try:
        from raspberry_sync import config_path
        from suivi_raspberry import load_config
        cfg=load_config(config_path())
        if not cfg.get('enabled'):return {'ok':False,'code':'disabled'}
        cmd=['ssh','-i',cfg['key'],'-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8',cfg['user']+'@'+cfg['host'],
             'systemctl --user show '+ ' '.join(list(UNITS.values())+list(TIMERS.values()))+' --timestamp=unix --property=Id,LoadState,Result,ExecMainStartTimestamp,ExecMainExitTimestamp,ActiveState,UnitFileState']
        response=runner(cmd,capture_output=True,text=True,timeout=18,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if response.returncode or len(response.stdout)>30000:return {'ok':False,'code':'unavailable'}
        return {'ok':True,'demo':False,'items':parse(response.stdout)}
    except (OSError,ValueError,KeyError,subprocess.SubprocessError):return {'ok':False,'code':'unavailable'}
