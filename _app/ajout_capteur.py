"""Ajout explicite par l'interface, avec sauvegarde SQLite avant insertion."""

from i18n import traduire_courant as _tr
from datetime import datetime
from contextlib import closing
import re
import sqlite3
import database
from sensor_assignment_boundary import ensure_schema


def ajouter(nom, adresse, plante_id=None):
    nom = nom.strip()
    adresse = adresse.strip().upper().replace('-', ':')
    if not nom or len(nom) > 80:
        raise ValueError(_tr('ajout_capteur_text_13'))
    if not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}', adresse):
        raise ValueError('Adresse Bluetooth attendue : AA:BB:CC:DD:EE:FF.')
    if plante_id is not None and database.get_plante(plante_id) is None:
        raise ValueError(_tr('ajout_capteur_text_17'))
    for capteur in database.get_capteurs():
        if capteur[8] and capteur[2] and capteur[2].upper().replace('-', ':') == adresse:
            raise ValueError(_tr('ajout_capteur_text_20'))
        if plante_id is not None and capteur[8] and capteur[3] == plante_id:
            raise ValueError(_tr('ajout_capteur_text_22'))
    dossier = database.DB_PATH.parent.parent / '_security_backups' / 'ajouts_capteurs'
    dossier.mkdir(parents=True, exist_ok=True)
    sauvegarde = dossier / ('plantes_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.db')
    with closing(sqlite3.connect(database.DB_PATH.as_uri()+'?mode=ro', uri=True)) as source, closing(sqlite3.connect(sauvegarde)) as cible:
        source.backup(cible)
        if cible.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise RuntimeError(_tr('ajout_capteur_text_29'))
    with closing(database.get_connection()) as db:
        try:
            db.execute('BEGIN IMMEDIATE')
            ensure_schema(db)
            if db.execute("SELECT 1 FROM capteurs WHERE actif=1 AND UPPER(REPLACE(adresse_ble,'-',':'))=?",(adresse,)).fetchone():
                raise ValueError(_tr('ajout_capteur_text_20'))
            if plante_id is not None and db.execute('SELECT 1 FROM capteurs WHERE actif=1 AND plante_id=?',(plante_id,)).fetchone():
                raise ValueError(_tr('ajout_capteur_text_22'))
            cur=db.execute('INSERT INTO capteurs(nom,adresse_ble,plante_id,actif,date_fin) VALUES (?,?,?,1,NULL)',(nom,adresse,plante_id))
            db.commit()
            return cur.lastrowid
        except Exception:db.rollback();raise


def associer_en_attente(capteur_id, plante_id):
    """Attach an existing unassigned sensor without creating another sensor."""
    capteur=database.get_capteur(capteur_id)
    if capteur is None or not capteur[8] or capteur[3] is not None:
        raise ValueError(_tr('sensor_pending_changed'))
    if plante_id is None:return capteur_id
    if database.get_plante(plante_id) is None:raise ValueError(_tr('ajout_capteur_text_17'))
    dossier=database.DB_PATH.parent.parent/'_security_backups'/'ajouts_capteurs'
    dossier.mkdir(parents=True,exist_ok=True)
    backup=dossier/('association_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.db')
    with closing(sqlite3.connect(database.DB_PATH.as_uri()+'?mode=ro',uri=True)) as source,closing(sqlite3.connect(backup)) as target:
        source.backup(target)
        if target.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise RuntimeError(_tr('ajout_capteur_text_29'))
    with closing(database.get_connection()) as db:
        try:
            db.execute('BEGIN IMMEDIATE')
            ensure_schema(db)
            if db.execute('SELECT 1 FROM capteurs WHERE actif=1 AND plante_id=?',(plante_id,)).fetchone():
                raise ValueError(_tr('ajout_capteur_text_22'))
            from sensor_test_store import refresh, has_unassigned_records
            if has_unassigned_records(db,capteur_id,capteur[2]):
                # Snapshot while the write lock prevents new source observations racing assignment.
                from sensor_test_paths import archive_path
                refresh(database.DB_PATH,archive_path(capteur[2]),capteur[2])
            if db.execute('SELECT 1 FROM mesures WHERE capteur_id=? LIMIT 1',(capteur_id,)).fetchone():
                # Keep old unassigned observations on the retired logical sensor.
                cur=db.execute('UPDATE capteurs SET actif=0,date_fin=? WHERE id=? AND actif=1 AND plante_id IS NULL',
                               (datetime.now().isoformat(timespec='seconds'),capteur_id))
                if cur.rowcount!=1:raise ValueError(_tr('sensor_pending_changed'))
                cur=db.execute('INSERT INTO capteurs(nom,adresse_ble,plante_id,actif,date_fin) SELECT nom,adresse_ble,?,1,NULL FROM capteurs WHERE id=?',(plante_id,capteur_id))
                assigned_id=cur.lastrowid
            else:
                cur=db.execute('UPDATE capteurs SET plante_id=? WHERE id=? AND actif=1 AND plante_id IS NULL',(plante_id,capteur_id))
                if cur.rowcount!=1:raise ValueError(_tr('sensor_pending_changed'))
                assigned_id=capteur_id
            db.commit()
        except Exception:db.rollback();raise
    return assigned_id
