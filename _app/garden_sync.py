"""Append Pi care events to the PC journal, with explicit name conflict detection."""
import hashlib,json,os,sqlite3
from contextlib import closing
from datetime import datetime
from zoneinfo import ZoneInfo
from sensor_assignment_boundary import ensure_schema

class Conflict(ValueError):pass

def import_batch(path,batch,config):
    if batch.get('version')!=1 or batch.get('device_id')!=config['device_id'] or len(batch['rows'])>100:raise ValueError('garden batch')
    ack={'device_id':config['device_id'],'rows':[]};added=0
    with closing(sqlite3.connect(path,timeout=20)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        ensure_schema(db)
        db.execute('CREATE TABLE IF NOT EXISTS garden_pi_map(device TEXT,remote_id TEXT,plant_id INTEGER NOT NULL,base_name TEXT NOT NULL,PRIMARY KEY(device,remote_id))')
        db.execute('CREATE TABLE IF NOT EXISTS garden_pi_receipts(device TEXT,event_id TEXT,digest TEXT NOT NULL,PRIMARY KEY(device,event_id))')
        db.execute("CREATE TABLE IF NOT EXISTS journal_plantes(id INTEGER PRIMARY KEY AUTOINCREMENT,plante_id INTEGER,date_heure TEXT NOT NULL,type TEXT NOT NULL DEFAULT 'observation',titre TEXT,commentaire TEXT NOT NULL,source TEXT DEFAULT 'manuel')")
        for event in batch['rows']:
            payload=event['payload'];checksum=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
            if checksum!=event['digest']:raise ValueError('garden digest')
            previous=db.execute('SELECT digest FROM garden_pi_receipts WHERE device=? AND event_id=?',(config['device_id'],event['event_id'])).fetchone()
            if previous:
                if previous[0]!=checksum:raise ValueError('garden reused id')
            else:
                if payload['kind']=='plant':
                    p=payload['plant'];name=p['name']
                    if not isinstance(name,str) or not 1<=len(name)<=100:raise ValueError('name')
                    mapping=db.execute('SELECT plant_id,base_name FROM garden_pi_map WHERE device=? AND remote_id=?',(config['device_id'],p['id'])).fetchone()
                    if mapping:
                        plant_id,base=mapping;current=db.execute('SELECT nom FROM plantes WHERE id=?',(plant_id,)).fetchone()
                        if current is None or current[0] not in (base,name):raise Conflict('plant name differs on PC')
                        db.execute('UPDATE plantes SET nom=? WHERE id=?',(name,plant_id))
                    else:
                        sensor=p.get('sensor');capteur=None
                        if sensor:
                            if sensor.upper() not in {s.upper() for s in config['sensors']}:raise Conflict('sensor not selected on PC')
                            sensors=db.execute('SELECT id,plante_id FROM capteurs WHERE UPPER(adresse_ble)=? AND actif=1',(sensor.upper(),)).fetchall()
                            if len(sensors)!=1:raise Conflict('sensor mapping ambiguous')
                            capteur=sensors[0]
                        plant_id=capteur[1] if capteur else None
                        if plant_id:
                            current=db.execute('SELECT nom FROM plantes WHERE id=?',(plant_id,)).fetchone()
                            if not current or current[0]!=name:raise Conflict('initial plant name differs on PC')
                            if db.execute('SELECT 1 FROM garden_pi_map WHERE device=? AND plant_id=?',(config['device_id'],plant_id)).fetchone():raise Conflict('plant already mapped')
                        else:
                            plant_id=db.execute('INSERT INTO plantes(nom) VALUES (?)',(name,)).lastrowid
                            if capteur:
                                from sensor_test_store import refresh, has_unassigned_records
                                if has_unassigned_records(db,capteur[0],sensor):
                                    from sensor_test_paths import archive_path
                                    refresh(path,archive_path(sensor),sensor)
                                if db.execute('SELECT 1 FROM mesures WHERE capteur_id=? LIMIT 1',(capteur[0],)).fetchone():
                                    db.execute('UPDATE capteurs SET actif=0,date_fin=? WHERE id=? AND actif=1 AND plante_id IS NULL',(datetime.now().isoformat(timespec='seconds'),capteur[0]))
                                    db.execute('INSERT INTO capteurs(nom,adresse_ble,plante_id,actif,date_fin) SELECT nom,adresse_ble,?,1,NULL FROM capteurs WHERE id=?',(plant_id,capteur[0]))
                                else:
                                    db.execute('UPDATE capteurs SET plante_id=? WHERE id=?',(plant_id,capteur[0]))
                    db.execute('INSERT INTO garden_pi_map VALUES (?,?,?,?) ON CONFLICT(device,remote_id) DO UPDATE SET base_name=excluded.base_name',(config['device_id'],p['id'],plant_id,name))
                elif payload['kind']=='care':
                    c=payload['care'];mapping=db.execute('SELECT plant_id FROM garden_pi_map WHERE device=? AND remote_id=?',(config['device_id'],c['plant_id'])).fetchone()
                    if not mapping or not db.execute('SELECT 1 FROM plantes WHERE id=?',(mapping[0],)).fetchone():raise Conflict('missing plant')
                    if c['kind'] not in ('watering','repotting','observation') or not isinstance(c['note'],str) or not 1<=len(c['note'])<=2000:raise ValueError('care')
                    at=datetime.fromisoformat(c['at'])
                    if at.tzinfo is None:raise ValueError('date')
                    # Stored in the PC journal's local Paris time convention.
                    at=at.astimezone(ZoneInfo('Europe/Paris')).replace(tzinfo=None).isoformat(timespec='seconds')
                    kind={'watering':'arrosage','repotting':'rempotage','observation':'observation'}[c['kind']]
                    db.execute('INSERT INTO journal_plantes(plante_id,date_heure,type,titre,commentaire,source) VALUES (?,?,?,?,?,?)',(mapping[0],at,kind,kind,c['note'],'raspberry'))
                else:raise ValueError('kind')
                db.execute('INSERT INTO garden_pi_receipts VALUES (?,?,?)',(config['device_id'],event['event_id'],checksum));added+=1
            ack['rows'].append({'event_id':event['event_id'],'digest':checksum})
    return added,ack

def synchronize(config,path,sender):
    if os.environ.get('BOTANEO_DEMO')=='1' or not config.get('enabled') or config.get('away'):return 0
    total=0
    for _ in range(10):
        batch=sender(config,'garden_export')
        added,ack=import_batch(path,batch,config);total+=added
        if ack['rows']:
            result=sender(config,'garden_ack',ack)
            if result.get('confirmed')!=len(ack['rows']):raise ValueError('ack')
        if len(batch['rows'])<100:break
    return total
