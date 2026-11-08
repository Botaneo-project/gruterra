"""Inventaire consultatif des enregistrements de capteurs Gruterra."""
from collections import Counter
from contextlib import closing
from pathlib import Path
import sqlite3
from datetime import datetime, timezone


def read_inventory(path):
    """Lire un instantané SQLite sans initialiser ni modifier la base."""
    uri = Path(path).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.execute('BEGIN')
        rows = conn.execute('''SELECT c.id, c.nom, c.adresse_ble, c.plante_id,
            p.nom, p.espece, p.emplacement, p.zone, c.actif, c.date_fin
            FROM capteurs c LEFT JOIN plantes p ON p.id = c.plante_id
            ORDER BY c.id''').fetchall()
        diagnostics = conn.execute('''SELECT c.id, c.nom, c.adresse_ble, p.nom,
            COUNT(m.id), MAX(m.date_heure) FROM capteurs c
            LEFT JOIN plantes p ON p.id = c.plante_id
            LEFT JOIN mesures m ON m.capteur_id = c.id GROUP BY c.id''').fetchall()
        return build_inventory(rows, diagnostics)


def build_inventory(rows, diagnostics=()):
    """Ne pas fusionner les historiques de capteurs ayant la même adresse."""
    rows = list(rows)
    def address(row):
        return str(row[2] or '').strip().upper().replace('-', ':')
    active = Counter(address(r) for r in rows if r[8] and address(r))
    last = {r[0]: r[5] for r in diagnostics}
    return [dict(id=r[0], name=r[1], address=address(r), plant_id=r[3], plant=r[4],
                 active=bool(r[8]), retired_at=r[9],
                 last_measurement=last.get(r[0]),
                 duplicate_active=bool(address(r) and active[address(r)] > 1))
            for r in rows]


def filter_inventory(rows, query='', status='all'):
    query = query.strip().casefold().replace('-', ':')
    return [r for r in rows
            if (status == 'all' or status == 'active' and r['active']
                or status == 'unassigned' and r['active'] and r['plant_id'] is None
                or status == 'retired' and not r['active']
                or status == 'duplicates' and r['duplicate_active'])
            and (not query or query in ' '.join(str(r[k] or '') for k in
                  ('id', 'name', 'address', 'plant')).casefold().replace('-', ':'))]


def snapshot(rows):
    """Préparer un inventaire privé daté, sans mesures ni identifiants secrets."""
    return {'format': 'gruterra-sensor-inventory', 'version': 1,
            'created_utc': datetime.now(timezone.utc).isoformat(),
            'sensors': [{k: row[k] for k in ('id', 'name', 'address', 'plant_id', 'plant', 'active')}
                        for row in rows]}


def compare_snapshot(saved, current):
    """Comparer les fiches actives ; les adresses ambiguës ne sont pas rapprochées."""
    if not isinstance(saved, dict) or saved.get('format') != 'gruterra-sensor-inventory' or saved.get('version') != 1:
        raise ValueError('Format inventaire non reconnu')
    previous = saved.get('sensors')
    if not isinstance(previous, list) or len(previous) > 100000:
        raise ValueError('Inventaire invalide')
    def group(rows):
        result = {}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get('active'), bool):
                raise ValueError('Fiche invalide')
            address = row.get('address')
            if not isinstance(address, str) or len(address) > 100:
                raise ValueError('Adresse invalide')
            if row['active']:
                key = address.strip().upper().replace('-', ':')
                if not key:
                    key = None
                result.setdefault(key, []).append(row)
        return result
    old, new = group(previous), group(current)
    findings = []
    for address in sorted(set(old) | set(new), key=lambda item: item or ''):
        before, after = old.get(address, []), new.get(address, [])
        if address is None or len(before) > 1 or len(after) > 1:
            findings.append((address, 'ambiguous'))
        elif not before:
            findings.append((address, 'added'))
        elif not after:
            findings.append((address, 'missing'))
        elif (before[0].get('name'), before[0].get('plant')) != (after[0].get('name'), after[0].get('plant')):
            findings.append((address, 'changed'))
    return findings
