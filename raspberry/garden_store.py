"""Local plant cards and immutable care events, kept inside the backed-up collector DB."""
import hashlib,json,sqlite3,uuid
from contextlib import contextmanager
from datetime import datetime,timezone

class Conflict(ValueError):pass

def identifier(value):
    if not isinstance(value,str) or str(uuid.UUID(value))!=value:raise ValueError('id')
    return value

def text(value,limit):
    if not isinstance(value,str) or not value.strip() or len(value)>limit:raise ValueError('text')
    return value.strip()

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

@contextmanager
def connection(path):
    db=sqlite3.connect(path,timeout=10);db.row_factory=sqlite3.Row
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA synchronous=FULL')
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS garden_plants(id TEXT PRIMARY KEY,name TEXT NOT NULL,sensor TEXT UNIQUE,revision INTEGER NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS garden_care(id TEXT PRIMARY KEY,plant_id TEXT NOT NULL REFERENCES garden_plants(id),at TEXT NOT NULL,kind TEXT NOT NULL,note TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS garden_outbox(sequence INTEGER PRIMARY KEY,event_id TEXT UNIQUE NOT NULL,payload TEXT NOT NULL,digest TEXT NOT NULL,confirmed INTEGER NOT NULL DEFAULT 0)')
        yield db
    finally:db.close()

def queue(db,event_id,payload):
    db.execute('INSERT INTO garden_outbox(event_id,payload,digest) VALUES (?,?,?)',(event_id,json.dumps(payload,ensure_ascii=False),digest(payload)))

def state(path):
    with connection(path) as db:
        return {'plants':[dict(r) for r in db.execute('SELECT * FROM garden_plants ORDER BY name')],
                'care':[dict(r) for r in db.execute('SELECT * FROM garden_care ORDER BY at DESC LIMIT 300')],
                'sensors':[r[0] for r in db.execute('SELECT sensor_id FROM sensor_status ORDER BY sensor_id')],
                'pending':db.execute('SELECT count(*) FROM garden_outbox WHERE confirmed=0').fetchone()[0]}

def mutate(path,request):
    event_id=identifier(request['event_id']);action=request['action']
    with connection(path) as db,db:
        db.execute('BEGIN IMMEDIATE')
        old=db.execute('SELECT payload FROM garden_outbox WHERE event_id=?',(event_id,)).fetchone()
        # Retry after a lost HTTP response must be identical, not a second event.
        if old:
            if json.loads(old[0])['request']!=request:raise Conflict('reused id')
            return
        at=datetime.now(timezone.utc).isoformat()
        if action=='plant_create':
            name=text(request['name'],100);sensor=request.get('sensor') or None
            if sensor and not db.execute('SELECT 1 FROM sensor_status WHERE sensor_id=?',(sensor,)).fetchone():raise ValueError('sensor')
            if sensor and db.execute('SELECT 1 FROM garden_plants WHERE sensor=?',(sensor,)).fetchone():raise Conflict('sensor in use')
            plant={'id':event_id,'name':name,'sensor':sensor,'revision':1}
            db.execute('INSERT INTO garden_plants VALUES (?,?,?,?)',tuple(plant.values()))
            payload={'kind':'plant','plant':plant,'previous_name':None}
        elif action=='plant_rename':
            plant_id=identifier(request['plant_id']);name=text(request['name'],100)
            row=db.execute('SELECT * FROM garden_plants WHERE id=?',(plant_id,)).fetchone()
            if row is None or row['revision']!=request['revision']:raise Conflict('stale plant')
            plant=dict(row);previous=plant['name'];plant.update(name=name,revision=plant['revision']+1)
            db.execute('UPDATE garden_plants SET name=?,revision=? WHERE id=?',(name,plant['revision'],plant_id))
            payload={'kind':'plant','plant':plant,'previous_name':previous}
        elif action=='care':
            plant_id=identifier(request['plant_id']);kind=request['kind'];note=text(request['note'],2000)
            if kind not in ('watering','repotting','observation'):raise ValueError('kind')
            if not db.execute('SELECT 1 FROM garden_plants WHERE id=?',(plant_id,)).fetchone():raise ValueError('plant')
            row={'id':event_id,'plant_id':plant_id,'at':at,'kind':kind,'note':note}
            db.execute('INSERT INTO garden_care VALUES (?,?,?,?,?)',tuple(row.values()))
            payload={'kind':'care','care':row}
        else:raise ValueError('action')
        payload.update(request=request,at=at)
        queue(db,event_id,payload)

def export(path,device):
    with connection(path) as db:
        rows=[{'event_id':r['event_id'],'payload':json.loads(r['payload']),'digest':r['digest']} for r in db.execute('SELECT * FROM garden_outbox WHERE confirmed=0 ORDER BY sequence LIMIT 100')]
        return {'version':1,'device_id':device,'rows':rows}

def acknowledge(path,device,request):
    if request['device_id']!=device or len(request['rows'])>100:raise ValueError('ack')
    with connection(path) as db,db:
        db.execute('BEGIN IMMEDIATE')
        for row in request['rows']:
            known=db.execute('SELECT digest FROM garden_outbox WHERE event_id=?',(row['event_id'],)).fetchone()
            if known is None or known[0]!=row['digest']:raise ValueError('ack')
            db.execute('UPDATE garden_outbox SET confirmed=1 WHERE event_id=?',(row['event_id'],))
    return {'confirmed':len(request['rows'])}
