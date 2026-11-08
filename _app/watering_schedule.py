"""Durable PC-side watering checks; a planned time is never a measurement time."""
from datetime import datetime,timedelta
import database
from contextlib import closing
from threading import Lock

REASONS=('post_arrosage','post_arrosage_10min','post_arrosage_30min','post_arrosage_60min')
_ACTIVE=set()
_ACTIVE_LOCK=Lock()


def release(plant_id):
    """Release an in-process reservation after a collection ends."""
    with _ACTIVE_LOCK:
        _ACTIVE.discard(plant_id)


def checkpoints_status(plant_id, watering_id):
    """Read the latest fraction's checkpoints without creating tables or data."""
    with closing(database.get_connection()) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='collectes_prioritaires'").fetchone():
            return []
        rows=db.execute('''SELECT raison,statut,date_prevue FROM collectes_prioritaires
            WHERE plante_id=? AND arrosage_id=? AND raison IN
            ('post_arrosage_10min','post_arrosage_30min','post_arrosage_60min')
            AND statut<>'remplacee' ORDER BY date_prevue,id''',(plant_id,watering_id)).fetchall()
    return rows


def prepare_session_requests(plant_id,watering_id):
    """Atomically replace pending checkpoints after the final recorded fraction.

    Existing running/completed work is never erased. The immediate check is
    scheduled at most once for the logical session; later checkpoints belong
    to the latest fraction and may be safely retried after a crash.
    """
    database.initialiser_collectes_prioritaires()
    with closing(database.get_connection()) as db:
        db.execute('BEGIN IMMEDIATE')
        try:
            water=db.execute('''SELECT id,plante_id,date_heure,quantite_ml,type,fertilisant,dosage,
                commentaire,type_eau,rappel_date,rappel_fait,etat_sante
                FROM arrosages WHERE plante_id=? ORDER BY date_heure,id''',(plant_id,)).fetchall()
            sessions=database.construire_sessions_arrosage(water)
            if not sessions or sessions[-1]['dernier'][0]!=watering_id:
                raise ValueError('La session a changé ; suivi non programmé.')
            session=sessions[-1];ids=[r[0] for r in session['apports']]
            end=session['date_fin'];end_iso=end.isoformat(timespec='seconds')
            markers=','.join('?' for _ in ids)
            existing=db.execute(f'''SELECT id,arrosage_id,raison,statut,date_prevue FROM collectes_prioritaires
                WHERE plante_id=? AND arrosage_id IN ({markers})''',(plant_id,*ids)).fetchall()
            expected={f'post_arrosage_{m}min':(end+timedelta(minutes=m)).isoformat(timespec='seconds') for m in (10,30,60)}
            current={r[2]:r[0] for r in existing if r[1]==watering_id and r[2] in expected and r[4]==expected[r[2]] and r[3]!='remplacee'}
            if len(current)==3:
                db.commit()
                return {'immediate':None,'slots':current,'in_progress':sum(r[3]=='en_cours' for r in existing)}
            for ident,_,reason,status,_ in existing:
                if reason in REASONS[1:] and status in ('en_attente','echec'):
                    db.execute("UPDATE collectes_prioritaires SET statut='remplacee' WHERE id=?",(ident,))
            immediate=next((r[0] for r in existing if r[2]=='post_arrosage' and r[3] not in ('remplacee','manquee')),None)
            if immediate is None:
                immediate=db.execute('''INSERT INTO collectes_prioritaires
                    (plante_id,arrosage_id,date_creation,raison,priorite,statut,date_prevue)
                    VALUES (?,?,?,'post_arrosage',10,'en_attente',?)''',
                    (plant_id,watering_id,end_iso,end_iso)).lastrowid
            slots={}
            for reason,due in expected.items():
                slots[reason]=db.execute('''INSERT INTO collectes_prioritaires
                    (plante_id,arrosage_id,date_creation,raison,priorite,statut,date_prevue)
                    VALUES (?,?,?,?,10,'en_attente',?)''',(plant_id,watering_id,end_iso,reason,due)).lastrowid
            db.commit()
            return {'immediate':immediate,'slots':slots,'in_progress':sum(r[3]=='en_cours' for r in existing)}
        except BaseException:
            db.rollback()
            raise


def due_requests(now=None):
    now=now or datetime.now()
    database.initialiser_collectes_prioritaires()
    with closing(database.get_connection()) as db:
        rows=db.execute("SELECT id,plante_id,date_prevue,statut,derniere_tentative FROM collectes_prioritaires WHERE date_prevue IS NOT NULL AND raison IN ('post_arrosage','post_arrosage_10min','post_arrosage_30min','post_arrosage_60min') AND statut IN ('en_attente','echec','en_cours') ORDER BY date_prevue,id").fetchall()
    result=[]
    for ident,plant,due,status,last in rows:
        try:
            if datetime.fromisoformat(due)>now:continue
            if last and (now-datetime.fromisoformat(last)).total_seconds() < (300 if status=='en_cours' else 60):continue
        except (ValueError,TypeError):continue
        result.append((ident,plant))
    return result[:5]


def claim(request_id,now=None):
    now=now or datetime.now()
    database.initialiser_collectes_prioritaires()
    with closing(database.get_connection()) as db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT date_prevue,statut,derniere_tentative,plante_id,raison FROM collectes_prioritaires WHERE id=?',(request_id,)).fetchone()
        if not row:return False
        due,status,last,plant,reason=row
        if status not in ('en_attente','echec','en_cours'):return False
        if due and datetime.fromisoformat(due)>now:return False
        if last and (now-datetime.fromisoformat(last)).total_seconds() < (300 if status=='en_cours' else 60):return False
        with _ACTIVE_LOCK:
            if plant in _ACTIVE:
                return False
        grace={'post_arrosage':5,'post_arrosage_10min':5,'post_arrosage_30min':10,'post_arrosage_60min':15}.get(reason)
        if due and grace is not None and now > datetime.fromisoformat(due)+timedelta(minutes=grace):
            db.execute("UPDATE collectes_prioritaires SET statut='manquee' WHERE id=?",(request_id,));db.commit()
            return False
        newer=db.execute('''SELECT 1 FROM collectes_prioritaires WHERE plante_id=? AND id<>?
            AND raison IN ('post_arrosage','post_arrosage_10min','post_arrosage_30min','post_arrosage_60min')
            AND statut NOT IN ('remplacee','manquee') AND date_prevue>? AND date_prevue<=? LIMIT 1''',
            (plant,request_id,due,now.isoformat(timespec='seconds'))).fetchone()
        if newer:
            db.execute("UPDATE collectes_prioritaires SET statut='manquee' WHERE id=?",(request_id,));db.commit()
            return False
        in_progress=db.execute("SELECT derniere_tentative FROM collectes_prioritaires WHERE plante_id=? AND id<>? AND statut='en_cours'",(plant,request_id)).fetchall()
        for (started,) in in_progress:
            try:
                if started and (now-datetime.fromisoformat(started)).total_seconds()<300:return False
            except (ValueError,TypeError):
                continue
        with _ACTIVE_LOCK:
            if plant in _ACTIVE:
                return False
            _ACTIVE.add(plant)
        try:
            db.execute("UPDATE collectes_prioritaires SET statut='en_cours',derniere_tentative=? WHERE id=?",(now.isoformat(timespec='seconds'),request_id))
            db.commit()
            return True
        except BaseException:
            release(plant)
            raise
