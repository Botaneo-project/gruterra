"""Diagnostic Raspberry local à champs fermés. Aucun envoi, secret ni journal brut."""
import argparse, json, os, platform, shutil, sqlite3, subprocess, sys, zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

SERVICES=('botaneo-collector.service','botaneo-web.service','botaneo-collect.timer','botaneo-backup.timer','gruterra-weather.timer')
ALLOWED={'active','inactive','failed','activating','deactivating','unknown','unavailable'}

def service(name, runner=subprocess.run):
    try:
        p=runner(['systemctl','--user','is-active',name],capture_output=True,text=True,timeout=4)
        value=p.stdout.strip()
        return value if value in ALLOWED else 'unknown'
    except (OSError,subprocess.TimeoutExpired):return 'unavailable'

def database(base):
    path=base/'data/collector.sqlite3'
    if path.is_symlink() or not path.is_file():return {'status':'missing'}
    try:
        db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=2)
        try:
            count=db.execute('SELECT count(*) FROM measurements').fetchone()[0]
            last=db.execute('SELECT max(measured_at) FROM measurements').fetchone()[0]
            errors=db.execute('SELECT count(*) FROM sensor_status WHERE last_error IS NOT NULL').fetchone()[0]
            # Timestamp is validated; arbitrary database text is never exported.
            try:last=datetime.fromisoformat(last.replace('Z','+00:00')).isoformat() if last else None
            except (ValueError,AttributeError,TypeError):last=None
            try:
                cutoff=(datetime.now(timezone.utc)-timedelta(hours=24)).isoformat()
                incomplete=db.execute("SELECT count(*) FROM history_runs WHERE started_at >= ? AND status IN ('partial','failed','error','interrupted')",(cutoff,)).fetchone()[0]
            except sqlite3.Error:incomplete=None
            return {'status':'ok','measurement_count':count,'last_measurement':last,'sensors_with_error':errors,'incomplete_history_runs_24h':incomplete}
        finally:db.close()
    except (OSError,sqlite3.Error,ValueError):return {'status':'unavailable'}

def bluetooth(runner=subprocess.run):
    try:
        p=runner(['bluetoothctl','show'],capture_output=True,text=True,timeout=5)
        if p.returncode != 0:return 'unavailable'
        for line in p.stdout.splitlines():
            if line.strip()=='Powered: yes':return 'on'
            if line.strip()=='Powered: no':return 'off'
        return 'unknown'
    except (OSError,subprocess.TimeoutExpired):return 'unavailable'

def backups(base, kind):
    folder=base/'backups'/kind
    if folder.is_symlink():return {'status':'unavailable'}
    if not folder.exists():return {'status':'missing'}
    if not folder.is_dir():return {'status':'unavailable'}
    try:
        pattern='collector-????-??-??.sqlite3' if kind=='daily' else 'weather-????-??-??.sqlite3'
        count=sum(1 for p in folder.glob(pattern) if p.is_file() and not p.is_symlink())
        return {'status':'ok','count':count}
    except OSError:return {'status':'unavailable'}

def report(base):
    try:
        usage=shutil.disk_usage(base); free=round(100*usage.free/usage.total,1)
    except (OSError,ZeroDivisionError):free=None
    return {'schema_version':1,'created_utc':datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'system':{'platform':'linux' if platform.system()=='Linux' else 'other','architecture':platform.machine() if platform.machine() in ('aarch64','armv7l','x86_64') else 'other','free_disk_percent':free},
            'services':{name:service(name) for name in SERVICES},'bluetooth':bluetooth(),'backups':{'sensor':backups(base,'daily'),'weather':backups(base,'weather')},'sensor_summary':database(base),
            'note':'Aucune adresse, journal brut, configuration ou donnée individuelle n’est inclus. Les services inconnus ne sont pas nécessairement défaillants.'}

def save_zip(destination, payload):
    path=Path(destination)
    if path.exists() or path.is_symlink():raise FileExistsError('Le fichier existe déjà.')
    data=json.dumps(payload,ensure_ascii=False,indent=2).encode('utf-8')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as f:
            with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('diagnostic.json',data)
    except Exception:
        path.unlink(missing_ok=True);raise

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,default=Path.home()/'botaneo');p.add_argument('--zip',type=Path)
    a=p.parse_args();result=report(a.base)
    if a.zip:
        try:save_zip(a.zip,result)
        except OSError:print('Impossible de créer le ZIP : vérifier le nom et les droits.',file=sys.stderr);return 1
        print('ZIP créé localement. Relisez son contenu avant de le partager.')
    else:print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0
if __name__=='__main__':raise SystemExit(main())
