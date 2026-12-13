# Frozen pure Gruterra helpers for the isolated S0 prototype.
# No application import. See legacy-manifest.json for provenance.
import math
from datetime import datetime
MAX_PLAUSIBLE_LUX = 10_000_000
def _date_arrosage_iso(row):
    # S0 provides already validated UTC datetimes to the existing session rule.
    return row[2]

def is_suspect(row,sensor_ids):
    try:
        value=row[4]
        if value is None:
            return False
        if isinstance(value, bool):
            return True
        number = float(value)
        if not math.isfinite(number) or number < 0 or number > MAX_PLAUSIBLE_LUX:
            return True
        return number == 0 and row[7] in sensor_ids
    except (ValueError,TypeError,IndexError,OverflowError):return True

def mask_light(rows,sensor_ids):
    """Make analysis-only copies: suspect light becomes missing."""
    result=[];suspects=[]
    for row in rows:
        if is_suspect(row,sensor_ids):
            copied=list(row);copied[4]=None;result.append(tuple(copied));suspects.append(row[0])
        else:result.append(row)
    return result,suspects

def mask_corrupted_soil(rows):
    """Conservatively mask soil readings from a clearly corrupted frame.

    This is not a rule that zero humidity or low conductivity is invalid.
    Both must coincide with an implausibly high light reading in the same row.
    """
    from datetime import datetime
    rows = list(rows)
    peers = {}
    for row in rows:
        try:
            raw = row[6]
            if not isinstance(raw, str) or len(bytes.fromhex(raw)) != 16:
                continue
            key = (row[7], raw[:8].lower())
            peers.setdefault(key, []).append(row)
        except (ValueError, TypeError, IndexError):
            continue
    result = []
    suspects = []
    for row in rows:
        try:
            extreme = (float(row[4]) > MAX_PLAUSIBLE_LUX and
                       float(row[3]) == 0 and 0 <= float(row[5]) <= 4)
            duplicate = False
            raw = row[6]
            if float(row[3]) == 0 and isinstance(raw, str) and len(bytes.fromhex(raw)) == 16:
                when = datetime.fromisoformat(row[1])
                for other in peers.get((row[7], raw[:8].lower()), ()):
                    if other[0] == row[0] or other[3] is None or float(other[3]) < 5:
                        continue
                    if abs((datetime.fromisoformat(other[1]) - when).total_seconds()) <= 60:
                        duplicate = True
                        break
            corrupted = extreme or duplicate
        except (ValueError, TypeError, IndexError, OverflowError):
            corrupted = False
        if corrupted:
            copied = list(row)
            copied[3] = copied[4] = copied[5] = None
            if extreme:
                copied[2] = None  # HHCC confirms this entire historical frame is invalid.
            result.append(tuple(copied))
            suspects.append(row[0])
        else:
            result.append(row)
    return result, suspects

def construire_sessions_arrosage(arrosages, fenetre_minutes=90):
    """
    Regroupe logiquement des apports proches en sessions d'arrosage.

    Les lignes brutes restent inchangées. Une session est seulement une lecture
    calculée pour l'affichage et l'analyse : plusieurs apports rapprochés, sur
    la même plante, deviennent une session avec volume total et détail.
    """
    lignes = []
    for arrosage in arrosages or []:
        date = _date_arrosage_iso(arrosage)
        if date:
            lignes.append((date, arrosage))
    lignes.sort(key=lambda item: item[0])

    sessions = []
    fenetre_secondes = max(1, int(fenetre_minutes)) * 60
    dernieres_par_plante = {}
    for date, arrosage in lignes:
        plante = arrosage[1]
        if plante not in dernieres_par_plante:
            sessions.append({"date_debut": date, "date_fin": date, "apports": [arrosage]})
            dernieres_par_plante[plante] = sessions[-1]
            continue
        derniere = dernieres_par_plante[plante]
        ecart = (date - derniere["date_fin"]).total_seconds()
        if 0 <= ecart <= fenetre_secondes:
            derniere["apports"].append(arrosage)
            derniere["date_fin"] = date
        else:
            sessions.append({"date_debut": date, "date_fin": date, "apports": [arrosage]})
            dernieres_par_plante[plante] = sessions[-1]

    sessions.sort(key=lambda session: session["date_debut"])
    for session in sessions:
        total = 0.0
        connus = 0
        for apport in session["apports"]:
            try:
                valeur = float(apport[3]) if apport[3] is not None else None
                if valeur is not None and math.isfinite(valeur) and valeur >= 0:
                    total += valeur
                    connus += 1
            except (TypeError, ValueError, IndexError):
                pass
        session["quantite_connue_ml"] = total if connus else None
        session["quantite_partielle"] = connus != len(session["apports"])
        session["quantite_totale_ml"] = total if connus and not session["quantite_partielle"] else None
        session["premier"] = session["apports"][0]
        session["dernier"] = session["apports"][-1]
        session["fractionnee"] = len(session["apports"]) > 1
    return sessions

