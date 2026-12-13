"""Explicit, bounded SQLite reader. No schema initialization or app imports."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3

class SourceError(ValueError):
    pass


@contextmanager
def readonly(path):
    path=Path(path).resolve(strict=True)
    if not path.is_file():raise SourceError('not_a_file')
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=5)
    try:
        db.execute('PRAGMA query_only=ON')
        # All subsequent actions limited to read-only fixed SELECTs/transactions.
        allowed={sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ,sqlite3.SQLITE_TRANSACTION}
        def authorize(action,arg1,arg2,*rest):
            if action==sqlite3.SQLITE_FUNCTION:
                return sqlite3.SQLITE_OK if (arg2 or '').lower() in {'count','min','max'} else sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY
        db.set_authorizer(authorize)
        db.execute('BEGIN')
        yield db
    finally:
        db.close()


TABLES={'plantes','capteurs','mesures','arrosages','journal_plantes','sensor_assignment_boundaries','light_zero_policy_v1'}


def columns(db,table):
    if table not in TABLES:raise SourceError('unsupported_table')
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():return set()
    return {col[0] for col in db.execute('SELECT * FROM '+table+' LIMIT 0').description}


def require(db,table,required):
    cols=columns(db,table)
    if not set(required)<=cols:raise SourceError('unsupported_schema:'+table)
    return cols


def bounded(cursor,limit):
    rows=cursor.fetchmany(limit+1)
    if len(rows)>limit:raise SourceError('row_limit_exceeded')
    return rows


def list_plants(path):
    with readonly(path) as db:
        require(db,'plantes',{'id','nom'})
        return [{'id':r[0],'name':r[1]} for r in bounded(db.execute('SELECT id,nom FROM plantes ORDER BY id'),1000)]


def read_plant(path,plant_id,limit=250000):
    if type(plant_id) is not int or plant_id<=0:raise SourceError('invalid_plant_id')
    if type(limit) is not int or not 1<=limit<=1000000:raise SourceError('invalid_limit')
    with readonly(path) as db:
        require(db,'plantes',{'id','nom'});sensor_cols=require(db,'capteurs',{'id','nom','plante_id'})
        require(db,'mesures',{'id','date_heure','temperature','humidite','luminosite','conductivite','donnees_brutes','capteur_id'})
        plant=db.execute('SELECT id,nom FROM plantes WHERE id=?',(plant_id,)).fetchone()
        if not plant:raise SourceError('unknown_plant')
        sensors=bounded(db.execute('SELECT id,nom FROM capteurs WHERE plante_id=? ORDER BY id',(plant_id,)),1000)
        readings=[]
        for sensor,_ in sensors:
            rows=bounded(db.execute('SELECT id,date_heure,temperature,humidite,luminosite,conductivite,donnees_brutes,capteur_id FROM mesures WHERE capteur_id=? ORDER BY id',(sensor,)),limit-len(readings))
            readings.extend(rows)
        warnings=['current_sensor_associations_only','physical_measurement_time_not_proven_by_recorded_time']
        water=[]
        if columns(db,'arrosages'):
            cols=require(db,'arrosages',{'id','plante_id','date_heure','quantite_ml'})
            names=['id','plante_id','date_heure','quantite_ml','type','fertilisant','dosage','commentaire','type_eau','rappel_date','rappel_fait','etat_sante']
            expressions=','.join(n if n in cols else 'NULL' for n in names)
            water=bounded(db.execute('SELECT '+expressions+' FROM arrosages WHERE plante_id=? ORDER BY id',(plant_id,)),limit)
        else:warnings.append('watering_table_absent')
        boundaries={}
        if columns(db,'sensor_assignment_boundaries'):
            require(db,'sensor_assignment_boundaries',{'sensor_id','plant_id','started_utc'})
            boundaries={r[0]:r[1:] for r in bounded(db.execute('SELECT b.sensor_id,b.plant_id,b.started_utc FROM sensor_assignment_boundaries b JOIN capteurs c ON c.id=b.sensor_id WHERE c.plante_id=?',(plant_id,)),1000)}
        else:warnings.append('assignment_boundaries_absent')
        zeros=set()
        if columns(db,'light_zero_policy_v1'):
            require(db,'light_zero_policy_v1',{'sensor_id','enabled'})
            if 'actif' in sensor_cols:
                zeros={r[0] for r in bounded(db.execute('SELECT p.sensor_id FROM light_zero_policy_v1 p JOIN capteurs c ON c.id=p.sensor_id WHERE c.plante_id=? AND c.actif=1 AND p.enabled=1',(plant_id,)),1000)}
            else:warnings.append('zero_policy_activity_unknown_not_applied')
        journal=[]
        if columns(db,'journal_plantes'):
            require(db,'journal_plantes',{'id','plante_id','date_heure','type'})
            # Do not export arbitrary personal notes or infer diagnoses from prose.
            journal=bounded(db.execute('SELECT id,date_heure,type FROM journal_plantes WHERE plante_id=? ORDER BY id',(plant_id,)),limit)
        else:warnings.append('physical_observation_journal_absent')
        return dict(plant={'id':plant[0],'name':plant[1]},sensors=sensors,readings=readings,
                    waterings=water,boundaries=boundaries,zero_sensors=zeros,journal=journal,warnings=warnings)
