"""Vue de l'historique d'une plante, en lecture seule, sans dependance externe."""
import math
import tkinter as tk
from tkinter import ttk, messagebox, font as tkfont
from datetime import datetime, timedelta

import database
from services.analyse_arrosage import (
    analyser_cycles_arrosage,
    calculer_cycles_arrosage,
    comparer_conditions_cycles,
    date_debut_arrosage,
    formater_date_courte,
    mesurer_cycle_arrosage,
    quantite_arrosage_courte,
    quantite_arrosage_texte,
    resumer_cycles_arrosage,
)
from services.analyse_lumiere import (
    construire_expositions_balcon,
    filtrer_expositions_jour,
    filtrer_expositions_periode,
    mesure_dans_exposition as mesure_dans_exposition_historique,
    resume_expositions_jour,
)
from botaneo_dates import formater_local, maintenant_local, vers_local_naif
from ui_preferences import charger_theme_sombre, charger_langue_interface
from i18n import traduire, normaliser_langue, traduire_courant, traduire_texte_courant as _texte


def vh_t(cle):
    return traduire_courant(cle)


from ui_palette import history_palette
THEME_CLAIR = history_palette(False)
THEME_SOMBRE = history_palette(True)

SERIES = {
    "Humidité": {"colonne": 3, "titre": "Humidité du sol", "unite": "%", "couleur": "GREEN", "minimum": 0, "maximum": 100},
    "Température": {"colonne": 2, "titre": "Température", "unite": "°C", "couleur": "ORANGE"},
    "Lumière": {"colonne": 4, "titre": "Luminosité", "unite": "lux", "couleur": "BLUE", "minimum": 0},
    "Conductivité": {"colonne": 5, "titre": "Conductivité", "unite": "µS/cm", "couleur": "PURPLE", "minimum": 0}
}



SERIES_LOCALES = {"Humidité": "series_moisture_choice", "Température": "series_temperature_title", "Lumière": "series_light_choice", "Conductivité": "series_conductivity_title"}


def nom_serie_affiche(nom):
    return vh_t(SERIES_LOCALES[nom]) if nom in SERIES_LOCALES else nom


class SerieLocaleVar(tk.StringVar):
    """Affiche une traduction, retourne aux calculs l'identifiant canonique de la série."""
    def __init__(self, master=None, value=None, name=None):
        super().__init__(master, nom_serie_affiche(value) if value else value, name)

    def get(self):
        valeur = super().get()
        return next((cle for cle in SERIES if nom_serie_affiche(cle) == valeur), valeur)

    def set(self, value):
        super().set(nom_serie_affiche(value))


def theme_actuel():
    return THEME_SOMBRE if charger_theme_sombre() else THEME_CLAIR


def formater_nombre(valeur):
    try:
        nombre = float(valeur)
        if not math.isfinite(nombre):
            return "—"
        if nombre.is_integer():
            return str(int(nombre))
        return f"{nombre:.1f}"
    except (ValueError, TypeError):
        return "—"


def extraire_points(mesures, nom_serie):
    config = SERIES[nom_serie]
    points = []

    for mesure in mesures:
        try:
            date = vers_local_naif(mesure[1])
            valeur = float(mesure[config["colonne"]])

            if date and math.isfinite(valeur):
                points.append((date, valeur))

        except (ValueError, TypeError):
            pass

    return sorted(points)


def limites_graphique(points, nom_serie, *, rapprochee=False):
    config = SERIES[nom_serie]
    valeurs = [valeur for _, valeur in points]
    minimum = min(valeurs)
    maximum = max(valeurs)

    if rapprochee:
        # Keep flat series readable and avoid inflating tiny fluctuations.
        marge = max(1, (maximum - minimum) * 0.12, max(abs(minimum), abs(maximum)) * 0.005)
        bas, haut = minimum - marge, maximum + marge
        if minimum >= config.get("minimum", math.inf):
            bas = max(bas, config["minimum"])
        if maximum <= config.get("maximum", -math.inf):
            haut = min(haut, config["maximum"])
        return bas, haut
    if nom_serie == "Humidité" and 0 <= minimum <= maximum <= 100:
        return 0, 100

    if "minimum" in config:
        minimum = min(minimum, config["minimum"])

    if "maximum" in config:
        maximum = max(maximum, config["maximum"])

    if minimum == maximum:
        marge = max(1, abs(minimum) * 0.1)
        minimum -= marge
        maximum += marge

    marge = (maximum - minimum) * 0.08
    return minimum - marge, maximum + marge


def couleur_hex_vers_rgb(couleur):
    couleur = couleur.lstrip("#")
    return tuple(int(couleur[i:i + 2], 16) for i in (0, 2, 4))


def couleur_rgb_vers_hex(rgb):
    return "#" + "".join(f"{max(0, min(255, int(valeur))):02x}" for valeur in rgb)


def melanger_couleurs(couleur_a, couleur_b, ratio=0.5):
    try:
        a = couleur_hex_vers_rgb(couleur_a)
        b = couleur_hex_vers_rgb(couleur_b)
        return couleur_rgb_vers_hex(
            a[i] * (1 - ratio) + b[i] * ratio
            for i in range(3)
        )
    except Exception:
        return couleur_a


def simplifier_coordonnees(coords, largeur_graphique):
    if len(coords) <= 240:
        return coords

    points = list(zip(coords[::2], coords[1::2]))
    cible = max(120, min(260, int(largeur_graphique / 4)))
    pas = max(1, len(points) // cible)
    retenus = points[::pas]
    if retenus[-1] != points[-1]:
        retenus.append(points[-1])

    resultat = []
    for x, y in retenus:
        resultat.extend((x, y))
    return resultat


def rasteriser_courbes(segments, origine, dimensions, couleur, halo):
    """Anticrénelage des segments existants, sans interpoler les relevés."""
    from PIL import Image, ImageDraw

    largeur, hauteur = dimensions
    if not segments or min(dimensions) <= 0 or largeur * hauteur > 1_500_000:
        return None
    facteur = 3
    image = Image.new("RGBA", (largeur * facteur, hauteur * facteur))
    dessin = ImageDraw.Draw(image)
    x0, y0 = origine
    traces = [
        [((x - x0) * facteur, (y - y0) * facteur)
         for x, y in zip(coords[::2], coords[1::2])]
        for coords in segments
    ]
    for teinte, epaisseur in ((halo, 7), (couleur, 3)):
        for trace in traces:
            dessin.line(trace, fill=teinte, width=epaisseur * facteur, joint="curve")
    return image.resize(dimensions, Image.Resampling.LANCZOS)


def analyser_points(points, nom_serie):
    if not points:
        return {
            "tendance": "—",
            "lecture": vh_t("history_reading_no_usable_measure"),
            "couleur": "SECONDARY"
        }

    if len(points) == 1:
        return {
            "tendance": vh_t("trend_stable"),
            "lecture": vh_t("history_reading_single_measure"),
            "couleur": "SECONDARY"
        }

    debut_date, debut_valeur = points[0]
    fin_date, fin_valeur = points[-1]
    duree_heures = max((fin_date - debut_date).total_seconds() / 3600, 0.01)
    variation = fin_valeur - debut_valeur
    variation_jour = variation / duree_heures * 24
    unite = SERIES[nom_serie]["unite"]

    if abs(variation_jour) < 0.5:
        tendance = vh_t("trend_stable")
        couleur = "GREEN"
    elif variation_jour > 0:
        tendance = vh_t('vue_historique_text_190').format(v0=formater_nombre(variation_jour), v1=unite)
        couleur = "BLUE"
    else:
        tendance = vh_t('vue_historique_text_193').format(v0=formater_nombre(variation_jour), v1=unite)
        couleur = "ORANGE"

    if nom_serie == "Humidité":
        derniere = fin_valeur
        if derniere < 20 and variation_jour < -1:
            lecture = vh_t("history_reading_soil_low_down")
            couleur = "ORANGE"
        elif derniere > 35 and variation_jour > -0.5:
            lecture = vh_t("history_reading_soil_still_wet")
            couleur = "BLUE"
        else:
            lecture = vh_t("history_reading_soil_no_global_trend")
    elif nom_serie == "Lumière":
        valeurs = [valeur for _, valeur in points]
        moyenne = sum(valeurs) / len(valeurs)
        valeurs_eclairees = [valeur for valeur in valeurs if valeur >= 50]
        moyenne_eclairee = sum(valeurs_eclairees) / len(valeurs_eclairees) if valeurs_eclairees else 0
        if moyenne < 250 and moyenne_eclairee >= 250:
            lecture = (
                vh_t("history_reading_light_ok_when_lit")
            )
            couleur = "BLUE"
        elif moyenne < 250:
            lecture = vh_t("history_reading_light_low")
            couleur = "ORANGE"
        else:
            lecture = vh_t("history_reading_light_usable")
    elif nom_serie == "Température":
        if abs(variation_jour) >= 2:
            lecture = vh_t("history_reading_temp_change")
            couleur = "ORANGE"
        else:
            lecture = vh_t("history_reading_temp_stable")
    else:
        lecture = vh_t("history_reading_conductivity_prudent")

    return {
        "tendance": tendance,
        "lecture": lecture,
        "couleur": couleur
    }


def ids_humidite_zero_suspects(mesures):
    points = []
    for mesure in mesures:
        try:
            date = vers_local_naif(mesure[1])
            if not date:
                continue
            humidite = float(mesure[3])
            points.append((date, mesure, humidite))
        except (TypeError, ValueError):
            continue

    points.sort(key=lambda item: item[0])
    suspects = set()

    for index, (date, mesure, humidite) in enumerate(points):
        if humidite != 0:
            continue
        avant = next((item for item in reversed(points[:index]) if item[2] > 0), None)
        apres = next((item for item in points[index + 1:] if item[2] > 0), None)
        if not avant or not apres:
            continue
        ecart_avant_h = (date - avant[0]).total_seconds() / 3600
        ecart_apres_h = (apres[0] - date).total_seconds() / 3600
        if ecart_avant_h <= 3 and ecart_apres_h <= 3 and avant[2] >= 5 and apres[2] >= 5:
            suspects.add(mesure[0])

    return suspects


def filtrer_mesures_pour_serie(mesures, nom_serie):
    if nom_serie != "Humidité":
        return list(mesures), set()
    suspects = ids_humidite_zero_suspects(mesures)
    if not suspects:
        return list(mesures), suspects
    return [mesure for mesure in mesures if mesure[0] not in suspects], suspects


def date_locale_depuis_iso(valeur):
    return vers_local_naif(valeur)


def libelle_jour(date_jour):
    return date_jour.strftime("%d/%m/%Y")


def jours_disponibles_mesures(mesures):
    jours = set()
    for mesure in mesures:
        date = date_locale_depuis_iso(mesure[1])
        if date:
            jours.add(date.date())
    return sorted(jours, reverse=True)


def filtrer_mesures_jour(mesures, jour):
    resultat = []
    for mesure in mesures:
        date = date_locale_depuis_iso(mesure[1])
        if date and date.date() == jour:
            resultat.append(mesure)
    return resultat


def filtrer_arrosages_jour(arrosages, jour):
    resultat = []
    for arrosage in arrosages:
        date = date_locale_depuis_iso(arrosage[2])
        if date and date.date() == jour:
            resultat.append(arrosage)
    return resultat


def valeurs_colonne(mesures, index):
    valeurs = []
    for mesure in mesures:
        try:
            valeur = float(mesure[index])
            if math.isfinite(valeur):
                valeurs.append(valeur)
        except (TypeError, ValueError):
            pass
    return valeurs


def moyenne_colonne(mesures, index):
    valeurs = valeurs_colonne(mesures, index)
    if not valeurs:
        return None
    return sum(valeurs) / len(valeurs)


def statistiques_colonne(mesures, index):
    valeurs = valeurs_colonne(mesures, index)
    if not valeurs:
        return None
    return {
        "moyenne": sum(valeurs) / len(valeurs),
        "minimum": min(valeurs),
        "maximum": max(valeurs),
    }


def formater_statistique_jour(nom, stats, unite):
    if not stats:
        return f"- {nom} : —"
    return (
        vh_t('vue_historique_text_366').format(v0=nom, v1=formater_nombre(stats['moyenne']), v2=unite, v3=formater_nombre(stats['minimum']), v4=formater_nombre(stats['maximum']))
    )


def resume_stats_jour_dict(mesures, arrosages=None):
    arrosages = arrosages or []
    return {
        "mesures": len(mesures),
        "arrosages": len(arrosages),
        "humidite": statistiques_colonne(mesures, 3),
        "temperature": statistiques_colonne(mesures, 2),
        "lumiere": statistiques_colonne(mesures, 4),
        "conductivite": statistiques_colonne(mesures, 5),
    }


def formater_moyenne_stats(stats, unite):
    if not stats:
        return "—"
    return f"{formater_nombre(stats['moyenne'])} {unite}"


def identite_cycle(cycle):
    if not cycle:
        return None
    arrosage = cycle.get("arrosage")
    if isinstance(arrosage, dict):
        apports = arrosage.get("apports") or []
        premier = apports[0] if apports else None
    else:
        premier = arrosage
    return (premier[0] if premier else None, cycle.get("date"))


def libelle_cycle(cycle):
    arrosage = cycle.get("arrosage")
    quantite = quantite_arrosage_courte(arrosage)
    return f"{formater_date_courte(cycle.get('date'))} · {quantite}"


def valeur_cycle(cycle, cle):
    valeur = cycle.get(cle)
    if isinstance(valeur, (int, float)) and math.isfinite(valeur):
        return valeur
    return None


def points_cycle(cycle, nom_serie):
    debut = cycle.get("date")
    if not debut:
        return []
    config = SERIES.get(nom_serie, SERIES["Humidité"])
    index = config["colonne"]
    points = []
    for mesure in cycle.get("mesures") or []:
        date = date_locale_depuis_iso(mesure[1])
        if not date:
            continue
        try:
            valeur = float(mesure[index])
        except (TypeError, ValueError):
            continue
        if math.isfinite(valeur):
            heures = (date - debut).total_seconds() / 3600
            if heures >= 0:
                points.append((heures, valeur))
    return sorted(points)


def valeur_cycle_proche_repere(cycle, nom_serie, heures_cible, tolerance_h=3):
    points = points_cycle(cycle, nom_serie)
    if not points:
        return None
    meilleur = min(points, key=lambda point: abs(point[0] - heures_cible))
    ecart = abs(meilleur[0] - heures_cible)
    if ecart > tolerance_h:
        return None
    return {"heures": meilleur[0], "valeur": meilleur[1], "ecart_h": ecart}


def heures_depuis_debut_cycle(cycle, date):
    debut = cycle.get("date")
    if not debut or not date:
        return None
    try:
        heures = (date - debut).total_seconds() / 3600
    except TypeError:
        return None
    if not math.isfinite(heures) or heures < 0:
        return None
    return heures


def reperes_visuels_cycle(cycle):
    """Repères simples pour dessiner un cycle : arrosage, pic, 24 h, 48 h."""

    reperes = [{"cle": "arrosage", "heures": 0, "libelle": vh_t("watering"), "couleur": "WATER", "style": "plein"}]
    pic_heures = heures_depuis_debut_cycle(cycle, cycle.get("pic_date"))
    if pic_heures is not None:
        reperes.append({"cle": "pic", "heures": pic_heures, "libelle": vh_t('canonical_peak'), "couleur": "ORANGE", "style": "plein"})
    reperes.extend([
        {"cle": "24h", "heures": 24, "libelle": "24 h", "couleur": "PURPLE", "style": "pointille"},
        {"cle": "48h", "heures": 48, "libelle": "48 h", "couleur": "PURPLE", "style": "pointille"},
    ])
    return reperes


def comparer_deux_cycles(cycle_a, cycle_b):
    mesures_a = len(cycle_a.get("mesures") or [])
    mesures_b = len(cycle_b.get("mesures") or [])
    depart_a = valeur_cycle(cycle_a, "premiere_humidite")
    depart_b = valeur_cycle(cycle_b, "premiere_humidite")
    pic_a = valeur_cycle(cycle_a, "pic_humidite")
    pic_b = valeur_cycle(cycle_b, "pic_humidite")
    fin_a = valeur_cycle(cycle_a, "derniere_humidite")
    fin_b = valeur_cycle(cycle_b, "derniere_humidite")
    sechage_a = valeur_cycle(cycle_a, "sechage")
    sechage_b = valeur_cycle(cycle_b, "sechage")
    hausse_a = pic_a - depart_a if pic_a is not None and depart_a is not None else None
    hausse_b = pic_b - depart_b if pic_b is not None and depart_b is not None else None

    def fmt(valeur, unite=""):
        return "—" if valeur is None else f"{formater_nombre(valeur)}{(' ' + unite) if unite else ''}"

    vitesse_24h_a = valeur_cycle(cycle_a, "vitesse_24h")
    vitesse_24h_b = valeur_cycle(cycle_b, "vitesse_24h")
    trou_a = valeur_cycle(cycle_a, "plus_grand_trou_h")
    trou_b = valeur_cycle(cycle_b, "plus_grand_trou_h")

    repere_24_a = valeur_cycle_proche_repere(cycle_a, "Humidité", 24)
    repere_24_b = valeur_cycle_proche_repere(cycle_b, "Humidité", 24)
    repere_48_a = valeur_cycle_proche_repere(cycle_a, "Humidité", 48)
    repere_48_b = valeur_cycle_proche_repere(cycle_b, "Humidité", 48)

    def fmt_repere(repere):
        if not repere:
            return "—"
        return vh_t('comparison_report_1').format(v0=formater_nombre(repere['valeur']), v1=formater_nombre(repere['heures']))

    def valeur_repere(repere):
        return repere["valeur"] if repere else None

    comparabilite = comparer_conditions_cycles(cycle_a, cycle_b)

    lignes = [
        vh_t('comparison_report_2'),
        "",
        vh_t('comparison_report_3').format(v0=libelle_cycle(cycle_a)),
        vh_t('comparison_report_4').format(v0=libelle_cycle(cycle_b)),
        "",
        vh_t('comparison_report_5').format(v0=mesures_a, v1=mesures_b, v2=mesures_a - mesures_b),
        vh_t('comparison_report_6').format(v0=fmt(depart_a, '%'), v1=fmt(depart_b, '%')),
        vh_t('comparison_report_7').format(v0=fmt(pic_a, '%'), v1=fmt(pic_b, '%')),
        vh_t('comparison_report_8').format(v0=fmt_repere(repere_24_a), v1=fmt_repere(repere_24_b)),
        vh_t('comparison_report_9').format(v0=fmt_repere(repere_48_a), v1=fmt_repere(repere_48_b)),
        vh_t('comparison_report_10').format(v0=fmt(fin_a, '%'), v1=fmt(fin_b, '%')),
        vh_t('comparison_report_11').format(v0=fmt(hausse_a, vh_t('comparison_report_34')), v1=fmt(hausse_b, vh_t('comparison_report_34'))),
        vh_t('comparison_report_12').format(v0=fmt(sechage_a, vh_t('comparison_report_35')), v1=fmt(sechage_b, vh_t('comparison_report_35'))),
        vh_t('comparison_report_13').format(v0=fmt(vitesse_24h_a, vh_t('comparison_report_35')), v1=fmt(vitesse_24h_b, vh_t('comparison_report_35'))),
        vh_t('comparison_report_14').format(v0=cycle_a.get('qualite') or '—', v1=cycle_b.get('qualite') or '—'),
        comparabilite["texte"],
    ]
    if sechage_a is not None and sechage_b is not None:
        diff = sechage_a - sechage_b
        if abs(diff) < 0.4:
            lecture = vh_t('comparison_report_16')
        elif diff < 0:
            lecture = vh_t('comparison_report_18')
        else:
            lecture = vh_t('comparison_report_19')
        lignes.append(vh_t('comparison_report_17').format(v0=lecture, v1=formater_nombre(diff)))
    lignes.append(vh_t('comparison_report_15'))
    return {
        "texte": "\n".join(lignes),
        "lignes_tableau": [
            (vh_t('comparison_report_20'), str(mesures_a), str(mesures_b), str(mesures_a - mesures_b)),
            (vh_t('comparison_report_21'), fmt(depart_a, "%"), fmt(depart_b, "%"), fmt((depart_a - depart_b) if depart_a is not None and depart_b is not None else None, vh_t('comparison_report_34'))),
            (vh_t('comparison_report_22'), fmt(pic_a, "%"), fmt(pic_b, "%"), fmt((pic_a - pic_b) if pic_a is not None and pic_b is not None else None, vh_t('comparison_report_34'))),
            (vh_t('comparison_report_23'), fmt_repere(repere_24_a), fmt_repere(repere_24_b), fmt((valeur_repere(repere_24_a) - valeur_repere(repere_24_b)) if valeur_repere(repere_24_a) is not None and valeur_repere(repere_24_b) is not None else None, vh_t('comparison_report_34'))),
            (vh_t('comparison_report_24'), fmt_repere(repere_48_a), fmt_repere(repere_48_b), fmt((valeur_repere(repere_48_a) - valeur_repere(repere_48_b)) if valeur_repere(repere_48_a) is not None and valeur_repere(repere_48_b) is not None else None, vh_t('comparison_report_34'))),
            (vh_t('comparison_report_25'), fmt(fin_a, "%"), fmt(fin_b, "%"), fmt((fin_a - fin_b) if fin_a is not None and fin_b is not None else None, vh_t('comparison_report_34'))),
            (vh_t('comparison_report_26'), fmt(hausse_a, vh_t('comparison_report_34')), fmt(hausse_b, vh_t('comparison_report_34')), fmt((hausse_a - hausse_b) if hausse_a is not None and hausse_b is not None else None, vh_t('comparison_report_34'))),
            (vh_t('comparison_report_27'), fmt(sechage_a, vh_t('comparison_report_35')), fmt(sechage_b, vh_t('comparison_report_35')), fmt((sechage_a - sechage_b) if sechage_a is not None and sechage_b is not None else None, vh_t('comparison_report_35'))),
            (vh_t('comparison_report_28'), fmt(vitesse_24h_a, vh_t('comparison_report_35')), fmt(vitesse_24h_b, vh_t('comparison_report_35')), fmt((vitesse_24h_a - vitesse_24h_b) if vitesse_24h_a is not None and vitesse_24h_b is not None else None, vh_t('comparison_report_35'))),
            (vh_t('comparison_report_29'), cycle_a.get("lecture_sechage") or "—", "", ""),
            (vh_t('comparison_report_30'), cycle_b.get("lecture_sechage") or "—", "", ""),
            (vh_t('comparison_report_31'), fmt(trou_a, "h"), fmt(trou_b, "h"), fmt((trou_a - trou_b) if trou_a is not None and trou_b is not None else None, "h")),
            (vh_t('comparison_report_32'), cycle_a.get("qualite") or "—", cycle_b.get("qualite") or "—", "—"),
            (vh_t('comparison_report_33'), _texte(comparabilite["niveau"]), "", "; ".join(comparabilite["alertes"])),
        ],
    }


def comparer_deux_jours(mesures, arrosages, jour_a, jour_b):
    mesures_a = filtrer_mesures_jour(mesures, jour_a)
    mesures_b = filtrer_mesures_jour(mesures, jour_b)
    arrosages_a = filtrer_arrosages_jour(arrosages, jour_a)
    arrosages_b = filtrer_arrosages_jour(arrosages, jour_b)
    stats_a = resume_stats_jour_dict(mesures_a, arrosages_a)
    stats_b = resume_stats_jour_dict(mesures_b, arrosages_b)
    lignes = [
        vh_t('comparison_report_36').format(v0=libelle_jour(jour_a), v1=libelle_jour(jour_b)),
        "",
        vh_t('comparison_report_37').format(v0=stats_a['mesures'], v1=stats_b['mesures']),
        vh_t('comparison_report_38').format(v0=stats_a['arrosages'], v1=stats_b['arrosages']),
        vh_t('comparison_report_39').format(v0=formater_moyenne_stats(stats_a['humidite'], '%'), v1=formater_moyenne_stats(stats_b['humidite'], '%')),
        vh_t('comparison_report_40').format(v0=formater_moyenne_stats(stats_a['temperature'], '°C'), v1=formater_moyenne_stats(stats_b['temperature'], '°C')),
        vh_t('comparison_report_41').format(v0=formater_moyenne_stats(stats_a['lumiere'], 'lux'), v1=formater_moyenne_stats(stats_b['lumiere'], 'lux')),
        vh_t('comparison_report_42').format(v0=formater_moyenne_stats(stats_a['conductivite'], 'µS/cm'), v1=formater_moyenne_stats(stats_b['conductivite'], 'µS/cm')),
    ]
    if stats_a['humidite'] and stats_b['humidite']:
        ecart = stats_a['humidite']['moyenne'] - stats_b['humidite']['moyenne']
        lignes.append(vh_t('comparison_report_43').format(v0=formater_nombre(ecart)))
    if stats_a['lumiere'] and stats_b['lumiere']:
        ecart_lumiere = stats_a['lumiere']['moyenne'] - stats_b['lumiere']['moyenne']
        lignes.append(vh_t('comparison_report_44').format(v0=formater_nombre(ecart_lumiere)))
    return {
        "texte": "\n".join(lignes),
        "stats_a": stats_a,
        "stats_b": stats_b,
        "mesures_a": mesures_a,
        "mesures_b": mesures_b,
        "arrosages_a": arrosages_a,
        "arrosages_b": arrosages_b,
    }


def resume_moyennes_jour(mesures, jour, arrosages=None):
    if not jour:
        return vh_t("history_day_no_date")
    arrosages = arrosages or []
    if not mesures:
        if arrosages:
            details = []
            for arrosage in arrosages:
                quantite = f"{formater_nombre(arrosage[3])} ml" if arrosage[3] is not None else vh_t("quantity_not_noted")
                details.append(quantite)
            return vh_t("history_day_no_measure_with_watering").format(day=libelle_jour(jour), details=', '.join(details))
        return vh_t("history_day_no_measure").format(day=libelle_jour(jour))

    mesures_ordonnees = sorted(mesures, key=lambda mesure: mesure[1] or "")
    premiere = date_locale_depuis_iso(mesures_ordonnees[0][1])
    derniere = date_locale_depuis_iso(mesures_ordonnees[-1][1])
    humidite = statistiques_colonne(mesures, 3)
    temperature = statistiques_colonne(mesures, 2)
    lumiere = statistiques_colonne(mesures, 4)
    conductivite = statistiques_colonne(mesures, 5)

    lignes = [vh_t("history_day_measure_count").format(day=libelle_jour(jour), count=len(mesures))]
    if premiere and derniere:
        lignes.append(vh_t("history_day_measured_range").format(start=premiere.strftime('%H:%M'), end=derniere.strftime('%H:%M')))
    if arrosages:
        details = []
        for arrosage in arrosages:
            heure = date_locale_depuis_iso(arrosage[2])
            heure_txt = heure.strftime('%H:%M') if heure else vh_t("unknown_time")
            quantite = f"{formater_nombre(arrosage[3])} ml" if arrosage[3] is not None else vh_t("quantity_not_noted")
            eau = f" · {arrosage[8]}" if len(arrosage) > 8 and arrosage[8] else ""
            details.append(f"{heure_txt} : {quantite}{eau}")
        lignes.append(vh_t("history_day_watering_list").format(details=" ; ".join(details)))
    else:
        lignes.append(vh_t("history_day_no_watering"))

    lignes.extend([
        formater_statistique_jour(vh_t("series_soil_humidity_short"), humidite, "%"),
        formater_statistique_jour(vh_t("series_temperature_short"), temperature, "°C"),
        formater_statistique_jour(vh_t("series_light_short"), lumiere, "lux"),
        formater_statistique_jour(vh_t("series_conductivity_short"), conductivite, "µS/cm"),
    ])

    if len(mesures) < 6:
        lignes.append(vh_t("history_day_few_measurements"))
    return "\n".join(lignes)


def decouper_releves(points, intervalle_max=timedelta(hours=2), interruptions=()):
    """Separate visual segments; a gap does not prove missing expected readings."""
    segments = []
    for point in points:
        if not segments or point[0] - segments[-1][-1][0] > intervalle_max or any(segments[-1][-1][0] < d < point[0] for d in interruptions):
            segments.append([])
        segments[-1].append(point)
    return segments


def ouvrir_historique(parent, plante_id, action_synchroniser=None, *, host=None, navigation_state=None, on_close=None, on_lighting=None, overview=False, palette=None, database_view=None, test_mode=False):
    database = database_view if database_view is not None else __import__('database')
    from ui_palette import graph_palette
    couleurs = graph_palette(palette or getattr(parent._root(),"_gruterra_palette",None) or theme_actuel())
    plante = database.get_plante(plante_id)

    fenetre = host if host is not None else tk.Toplevel(parent)
    fenetre.title(vh_t("history_window_title").format(plant=(plante[1] if plante else vh_t("plant_missing"))))
    largeur_fenetre = min(1080, max(900, fenetre.winfo_screenwidth() - 90))
    hauteur_fenetre = min(740, max(620, fenetre.winfo_screenheight() - 120))
    fenetre.geometry(f"{largeur_fenetre}x{hauteur_fenetre}+40+30")
    fenetre.minsize(860, 600)
    fenetre.configure(bg=couleurs["BG"])

    from ui_scroll_form import create as creer_formulaire
    contenu, pied = creer_formulaire(fenetre, couleurs)
    tk.Label(contenu, text=plante[1] if plante else vh_t("plant_missing"),
             bg=couleurs["BG"], fg=couleurs["TEXT"],
             font=("Segoe UI", 21, "bold")).pack(anchor="w", padx=24, pady=(18, 2))
    tk.Label(contenu, text=vh_t("history_subtitle"),
             bg=couleurs["BG"], fg=couleurs["SECONDARY"],
             font=("Segoe UI", 10)).pack(anchor="w", padx=24)

    from light_window_ui import open_window as open_lighting_window
    if not test_mode:
        ttk.Button(contenu, text=vh_t("lighting_title"), command=on_lighting or (lambda: open_lighting_window(fenetre, plante_id))).pack(anchor="w", padx=24, pady=6)
    barre = tk.Frame(contenu, bg=couleurs["BG"])
    barre.pack(fill="x", padx=24, pady=12)

    state = navigation_state if navigation_state is not None else {}
    periode_keys = ("period_day", "period_24h", "period_7d", "period_all")
    periode = tk.StringVar(value=vh_t(state.get('period', 'period_all')))
    serie = SerieLocaleVar(value=state.get('series', "Lumière"))
    jour_selectionne = tk.StringVar(value=state.get('day', ''))
    def remember(*args):
        state.update(period=next((key for key in periode_keys if vh_t(key)==periode.get()), 'period_all'), series=serie.get(), day=jour_selectionne.get())
    for variable in (periode, serie, jour_selectionne): variable.trace_add('write', remember)
    bilan = tk.StringVar()
    tri_table = {"colonne": None}
    jours_par_libelle = {}

    barre.columnconfigure(3, weight=1)
    def filtre(column, key, variable, values, state, width):
        bloc = tk.Frame(barre, bg=couleurs["BG"])
        bloc.grid(row=0, column=column, sticky="w", padx=(0, 12))
        tk.Label(bloc, text=vh_t(key), bg=couleurs["BG"], fg=couleurs["TEXT"]).pack(side="left", padx=(0, 6))
        choix = ttk.Combobox(bloc, textvariable=variable, values=values,
                             state=state, width=width, height=12)
        choix.pack(side="left", pady=(3, 0))
        return choix
    choix_periode = filtre(0, "period", periode,
                           (vh_t("period_day"), vh_t("period_24h"), vh_t("period_7d"), vh_t("period_all")), "readonly", 14)
    choix_jour = filtre(1, "day", jour_selectionne, (), "disabled", 12)
    choix_serie = filtre(2, "measurement", serie,
                         tuple(nom_serie_affiche(nom) for nom in ("Lumière", "Humidité", "Température", "Conductivité")), "readonly", 16)
    if action_synchroniser:
        ttk.Button(barre, text=vh_t("resync"), command=action_synchroniser).grid(
            row=0, column=3, sticky="w", padx=(4, 0))
    # Explicit, per-sensor opt-in. A real zero remains valid by default.
    try:
        from contextlib import closing
        from services.light_quality import configured_sensors, set_policy
        sensor_options=[c for c in database.get_capteurs() if c[3]==plante_id and c[8]]
        if len(sensor_options)==1:
            chosen_sensor=sensor_options[0]
            with closing(database.get_connection()) as connection:
                active_policy=chosen_sensor[0] in configured_sensors(connection,plante_id)
            light_zero_option=tk.BooleanVar(value=active_policy)
            light_policy_message=tk.StringVar(value='')
            policy_row=tk.Frame(contenu,bg=couleurs['BG']);policy_row.pack(fill='x',padx=24,pady=(0,4))
            def change_light_policy():
                try:
                    with closing(database.get_connection()) as connection:
                        set_policy(connection,plante_id,chosen_sensor[0],bool(light_zero_option.get()))
                    light_policy_message.set(vh_t('light_zero_saved'))
                    actualiser()
                except Exception:
                    light_zero_option.set(not light_zero_option.get());light_policy_message.set(vh_t('light_zero_failed'))
            tk.Checkbutton(policy_row,text=vh_t('light_zero_option').format(sensor=chosen_sensor[1]),variable=light_zero_option,
                command=change_light_policy,bg=couleurs['BG'],fg=couleurs['TEXT'],activebackground=couleurs['BG'],
                activeforeground=couleurs['TEXT'],selectcolor=couleurs['CARD']).pack(anchor='w')
            tk.Label(policy_row,text=vh_t('light_zero_policy_help'),bg=couleurs['BG'],fg=couleurs['SECONDARY'],anchor='w',justify='left',wraplength=760).pack(fill='x')
            tk.Label(policy_row,textvariable=light_policy_message,bg=couleurs['BG'],fg=couleurs['TEXT']).pack(anchor='w')
    except Exception:
        # No sensor or optional policy unavailable: retain normal history.
        pass
    tk.Label(contenu, textvariable=bilan, bg=couleurs["BG"], fg=couleurs["TEXT"],
             anchor="w", justify="left").pack(fill="x", padx=24, pady=(0, 6))
    fraicheur = tk.StringVar()
    freshness_label = tk.Label(contenu, textvariable=fraicheur, bg=couleurs["BG"], fg=couleurs["SECONDARY"],
             anchor="w", justify="left")
    freshness_label.pack(fill="x", padx=24, pady=(0, 8))

    resume_frame = tk.Frame(contenu, bg=couleurs["CARD"],
                            highlightbackground=couleurs["BORDER"],
                            highlightthickness=1)
    resume_frame.pack(fill="x", padx=24, pady=(0, 10))

    resume_vars = {
        "dernier": tk.StringVar(value="—"),
        "moyenne": tk.StringVar(value="—"),
        "minimum": tk.StringVar(value="—"),
        "maximum": tk.StringVar(value="—"),
        "tendance": tk.StringVar(value="—")
    }

    for index, (titre, variable) in enumerate(((vh_t("latest"), resume_vars["dernier"]),
                            (vh_t("average"), resume_vars["moyenne"]),
                            (vh_t("minimum"), resume_vars["minimum"]),
                            (vh_t("maximum"), resume_vars["maximum"]),
                            (vh_t("trend"), resume_vars["tendance"]))):
        bloc = tk.Frame(resume_frame, bg=couleurs["CARD"])
        resume_frame.columnconfigure(index, weight=1, uniform="summary")
        bloc.grid(row=0, column=index, sticky="ew", padx=8, pady=8)
        tk.Label(bloc, textvariable=variable, bg=couleurs["CARD"],
                 fg=couleurs["TEXT"], font=("Segoe UI", 14, "bold")).pack()
        tk.Label(bloc, text=titre, bg=couleurs["CARD"],
                 fg=couleurs["SECONDARY"], font=("Segoe UI", 8)).pack()

    schedule_value=tk.StringVar()
    schedule_card=tk.Frame(resume_frame,bg=couleurs['CARD'])
    schedule_card.grid(row=1,column=0,columnspan=5,sticky='ew',padx=8,pady=5)
    schedule_label=tk.Label(schedule_card,textvariable=schedule_value,bg=couleurs['CARD'],fg=couleurs['TEXT'],justify='left',anchor='w')
    schedule_label.pack(fill='x')
    schedule_label.bind('<Configure>',lambda event:schedule_label.configure(wraplength=max(160,event.width-12)))

    jour_resume_var = tk.StringVar(value=vh_t("history_day_help"))
    jour_resume_label = tk.Label(
        contenu,
        textvariable=jour_resume_var,
        bg=couleurs["CARD"],
        fg=couleurs["TEXT"],
        font=("Segoe UI", 9),
        anchor="w",
        justify="left",
        wraplength=980,
        highlightbackground=couleurs["BORDER"],
        highlightthickness=1
    )
    qualite_var = tk.StringVar(value=vh_t("data_quality_waiting"))
    qualite_label = tk.Label(
        contenu,
        textvariable=qualite_var,
        bg=couleurs["CARD"],
        fg=couleurs["SECONDARY"],
        font=("Segoe UI", 9, "bold"),
        anchor="w",
        justify="left",
        wraplength=980,
        highlightbackground=couleurs["BORDER"],
        highlightthickness=1
    )
    qualite_label.pack(fill="x", padx=24, pady=(0, 8), ipady=6)

    lecture_var = tk.StringVar(value=vh_t("history_select_measure"))
    lecture_label = tk.Label(
        contenu,
        textvariable=lecture_var,
        bg=couleurs["CARD"],
        fg=couleurs["TEXT"],
        font=("Segoe UI", 10, "bold"),
        anchor="w",
        justify="left",
        wraplength=980,
        highlightbackground=couleurs["BORDER"],
        highlightthickness=1
    )
    lecture_label.pack(fill="x", padx=24, pady=(0, 10), ipady=8)

    echelle_rapprochee = tk.BooleanVar(value=False)
    echelle = tk.Checkbutton(
        contenu, text=vh_t("history_scale_close"), variable=echelle_rapprochee,
        command=lambda: dessiner(), bg=couleurs["BG"], fg=couleurs["TEXT"],
        activebackground=couleurs["BG"], activeforeground=couleurs["TEXT"],
        selectcolor=couleurs["CARD"], anchor="w")
    echelle.pack(fill="x", padx=24)
    lecture_graphique = tk.StringVar()
    etiquette_lecture = tk.Label(
        contenu, name="graph_readout", textvariable=lecture_graphique,
        bg=couleurs["CARD"], fg=couleurs["TEXT"], font=("Segoe UI", 10, "bold"),
        anchor="w", justify="left", padx=8, pady=5)
    etiquette_lecture.pack(fill="x", padx=24)
    etiquette_lecture.bind("<Configure>", lambda event: etiquette_lecture.configure(
        wraplength=max(1, event.width - 20)))

    canvas = tk.Canvas(contenu, bg=couleurs["CARD"],
                       highlightbackground=couleurs["BORDER"],
                       highlightthickness=1, height=260)
    canvas.pack(fill="both", expand=True, padx=24)

    cadre_evenements = tk.Frame(contenu, bg=couleurs["BG"])
    liste_evenements = tk.Text(
        cadre_evenements, name="graph_events", height=5, wrap="word", state="disabled",
        takefocus=True, bg=couleurs["CARD"], fg=couleurs["TEXT"],
        font=("Segoe UI", 10), padx=8, pady=4)
    ascenseur = ttk.Scrollbar(cadre_evenements, orient="vertical", command=liste_evenements.yview)
    liste_evenements.configure(yscrollcommand=ascenseur.set)
    ascenseur.pack(side="right", fill="y")
    liste_evenements.pack(side="left", fill="both", expand=True)

    def faire_defiler_evenements(event):
        if event.keysym in ("Home", "End"):
            liste_evenements.yview_moveto(0 if event.keysym == "Home" else 1)
        else:
            sens = -1 if event.keysym == "Prior" else 1
            liste_evenements.yview_scroll(sens, "pages" if event.keysym in ("Prior", "Next") else "units")
        return "break"

    for touche in ("Prior", "Next", "Home", "End"):
        liste_evenements.bind(f"<{touche}>", faire_defiler_evenements)
    evenements_affiches = []
    evenement_selectionne = None
    liste_evenements.tag_configure("active_event", background=couleurs["BLUE"], foreground=couleurs["BG"])

    def selectionner_evenement(index):
        nonlocal evenement_selectionne
        if not 0 <= index < len(evenements_affiches):
            return
        evenement_selectionne = index
        ligne = index + 1
        liste_evenements.tag_remove("active_event", "1.0", "end")
        liste_evenements.tag_add("active_event", f"{ligne}.0", f"{ligne}.end")
        liste_evenements.see(f"{ligne}.0")
        dessiner()

    def cliquer_evenement(event):
        position = liste_evenements.index(f"@{event.x},{event.y}")
        ligne = liste_evenements.dlineinfo(position)
        if ligne and ligne[1] <= event.y < ligne[1] + ligne[3]:
            liste_evenements.focus_set()
            index = int(position.split(".")[0]) - 1
            if index == evenement_selectionne:
                effacer_selection_evenement(event)
            else:
                selectionner_evenement(index)
        return "break"

    def parcourir_evenements(event):
        index = evenement_selectionne
        if index is None:
            index = int(liste_evenements.index("@0,0").split(".")[0]) - 1
        else:
            index += -1 if event.keysym == "Up" else 1
        selectionner_evenement(index)
        return "break"

    def effacer_selection_evenement(_event):
        nonlocal evenement_selectionne
        if evenement_selectionne is None:
            return
        evenement_selectionne = None
        liste_evenements.tag_remove("active_event", "1.0", "end")
        dessiner()
        return "break"

    liste_evenements.bind("<Escape>", effacer_selection_evenement)
    liste_evenements.bind("<Button-1>", cliquer_evenement)
    for touche in ("Up", "Down"):
        liste_evenements.bind(f"<{touche}>", parcourir_evenements)

    def libelle_bouton_evenements():
        cle = "history_events_hide" if cadre_evenements.winfo_manager() else "history_events_show"
        return vh_t(cle).format(count=nombre_evenements)

    def basculer_evenements():
        if cadre_evenements.winfo_manager():
            cadre_evenements.pack_forget()
        else:
            cadre_evenements.pack(fill="x", padx=24, pady=(0, 6), after=bouton_evenements)
        bouton_evenements.configure(text=libelle_bouton_evenements())

    nombre_evenements = 0
    bouton_evenements = tk.Button(
        contenu, name="graph_events_toggle", text=libelle_bouton_evenements(),
        command=basculer_evenements, relief="flat", anchor="w",
        bg=couleurs["BG"], fg=couleurs["BLUE"], activebackground=couleurs["CARD"],
        activeforeground=couleurs["TEXT"])
    bouton_evenements.pack(fill="x", padx=24, pady=(2, 4))
    police_axe = tkfont.Font(family="Segoe UI", size=8)
    cle_courbes = None
    image_courbes = None

    outils_table = tk.Frame(contenu, bg=couleurs["BG"])
    outils_table.pack(fill="x", padx=24, pady=(6, 8))

    tk.Label(
        outils_table,
        text=vh_t("history_quick_markers"),
        bg=couleurs["BG"],
        fg=couleurs["SECONDARY"],
        font=("Segoe UI", 9, "bold")
    ).pack(anchor="w", pady=(0, 4))

    boutons_reperes = tk.Frame(outils_table, bg=couleurs["BG"])
    boutons_reperes.pack(fill="x")
    outils_post_arrosage = tk.Frame(contenu, bg=couleurs["BG"])

    tk.Label(
        outils_post_arrosage,
        text=vh_t("after_watering"),
        bg=couleurs["BG"],
        fg=couleurs["WATER"],
        font=("Segoe UI", 9, "bold")
    ).pack(anchor="w", pady=(0, 4))

    cadre = tk.Frame(contenu, bg=couleurs["BG"])
    cadre.pack(fill="both", expand=True, padx=24, pady=(0, 18))

    colonnes = ("date", "humidite", "temperature", "lumiere", "conductivite", "_mesure_id")
    table = ttk.Treeview(cadre, columns=colonnes, show="headings", height=7)
    titres = (vh_t("date_time"), vh_t("humidity_percent"), vh_t("temperature_c"), vh_t("light_lux"), vh_t("conductivity_us"))

    for nom, titre, largeur in zip(colonnes[:5], titres, (185, 110, 130, 120, 165)):
        table.heading(nom, text=titre, command=lambda col=nom: trier_table(col))
        table.column(nom, width=largeur, minwidth=80, anchor="center")
    table.heading("_mesure_id", text="")
    table.column("_mesure_id", width=0, minwidth=0, stretch=False)
    from ui_table_copy import attach as attach_table_copy
    attach_table_copy(table, colonnes[:5], couleurs)

    scroll = ttk.Scrollbar(cadre, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    cadre.rowconfigure(0, weight=1)
    cadre.columnconfigure(0, weight=1)
    scroll.grid(row=0, column=1, sticky="ns")
    horizontal = ttk.Scrollbar(cadre, orient="horizontal", command=table.xview)
    horizontal.grid(row=1, column=0, sticky="ew")
    table.configure(xscrollcommand=horizontal.set)
    table.grid(row=0, column=0, sticky="nsew")

    points = []
    mesures_courantes = []
    arrosages_courants = []
    expositions_courantes = []
    points_graphique_courants = []
    light_breaks = []
    repere_graphique = {"index": None}
    bilan_jour_courant = {"texte": "", "jour": ""}

    def analyser_qualite_donnees(mesures, periode_affichee):
        dates = []
        for mesure in mesures:
            date = vers_local_naif(mesure[1])
            if date:
                dates.append(date)
        dates.sort()
        if not dates:
            return vh_t('vue_historique_text_796'), "SECONDARY"
        debut = dates[0]
        fin = dates[-1]
        if periode_affichee == vh_t("period_all"):
            return (
                vh_t('vue_historique_text_801').format(v0=len(dates), v1=debut.strftime('%d/%m %H:%M'), v2=fin.strftime('%d/%m %H:%M')),
                "SECONDARY"
            )
        duree_heures = max((fin - debut).total_seconds() / 3600, 0)
        ecarts = []
        for avant, apres in zip(dates, dates[1:]):
            ecarts.append((apres - avant).total_seconds() / 3600)
        plus_grand_trou = max(ecarts) if ecarts else 0
        trous_importants = sum(1 for ecart in ecarts if ecart > 1.8)
        attendu = int(duree_heures) + 1 if duree_heures >= 1 else len(dates)
        manque_estime = max(attendu - len(dates), 0)
        couverture = f"{len(dates)}/{attendu}" if attendu else str(len(dates))
        texte = (
            vh_t('vue_historique_text_816').format(v0=couverture, v1=debut.strftime('%d/%m %H:%M'), v2=fin.strftime('%d/%m %H:%M'), v3=plus_grand_trou)
        )
        if manque_estime or trous_importants:
            texte += vh_t('vue_historique_text_821').format(v0=manque_estime, v1=trous_importants)
            return texte, "ORANGE"
        texte += vh_t('vue_historique_text_823')
        return texte, "GREEN"

    def valeur_tri_mesure(mesure, colonne):
        index_par_colonne = {
            "date": 1,
            "temperature": 2,
            "humidite": 3,
            "lumiere": 4,
            "conductivite": 5
        }
        index = index_par_colonne.get(colonne)
        if index is None:
            return float("-inf")
        valeur = mesure[index]
        if colonne == "date":
            try:
                date = vers_local_naif(valeur)
                return date.timestamp() if date else float("-inf")
            except (ValueError, TypeError):
                return float("-inf")
        try:
            nombre = float(valeur)
            return nombre if math.isfinite(nombre) else float("-inf")
        except (ValueError, TypeError):
            return float("-inf")


    def libelle_tri(colonne):
        return {
            "date": vh_t('vue_historique_text_853'),
            "humidite": vh_t('vue_historique_text_854'),
            "temperature": vh_t('vue_historique_text_855'),
            "lumiere": vh_t('vue_historique_text_856'),
            "conductivite": vh_t('vue_historique_text_857')
        }.get(colonne, vh_t('vue_historique_text_874'))


    def afficher_mesures_table(mesures, colonne_tri=None):
        for item in table.get_children():
            table.delete(item)

        for mesure in mesures:
            try:
                date = formater_local(mesure[1], str(mesure[1] or "—"))
            except (ValueError, TypeError):
                date = str(mesure[1] or "—")

            item_id = table.insert("", "end", values=(date, formater_nombre(mesure[3]),
                                                       formater_nombre(mesure[2]),
                                                       formater_nombre(mesure[4]),
                                                       formater_nombre(mesure[5])))
            try:
                table.set(item_id, "_mesure_id", mesure[0])
            except Exception:
                pass

        if mesures and colonne_tri:
            enfants = table.get_children()
            if enfants:
                table.selection_set(enfants[0])
                table.focus(enfants[0])
                table.see(enfants[0])


    def trier_table(colonne):
        tri_table["colonne"] = colonne
        mesures_triees = sorted(
            mesures_courantes,
            key=lambda mesure: valeur_tri_mesure(mesure, colonne),
            reverse=True
        )
        afficher_mesures_table(mesures_triees, colonne)
        if mesures_triees:
            meilleure = mesures_triees[0]
            valeur = valeur_tri_mesure(meilleure, colonne)
            if colonne == "date":
                try:
                    date = formater_local(meilleure[1], str(meilleure[1] or "—"))
                except (ValueError, TypeError):
                    date = str(meilleure[1] or "—")
                bilan.set(vh_t('vue_historique_text_904').format(v0=len(mesures_courantes), v1=libelle_tri(colonne), v2=date))
            elif math.isfinite(valeur):
                unite = {
                    "humidite": "%",
                    "temperature": "°C",
                    "lumiere": "lux",
                    "conductivite": "µS/cm"
                }.get(colonne, "")
                bilan.set(vh_t('vue_historique_text_912').format(v0=len(mesures_courantes), v1=libelle_tri(colonne), v2=formater_nombre(valeur), v3=unite))
            else:
                bilan.set(vh_t('vue_historique_text_914').format(v0=len(mesures_courantes), v1=libelle_tri(colonne)))


    def colonne_serie_actuelle():
        return {
            "Humidité": "humidite",
            "Température": "temperature",
            "Lumière": "lumiere",
            "Conductivité": "conductivite"
        }.get(serie.get(), "humidite")


    def selectionner_mesure(mesure, libelle, valeur=None, unite=""):
        if not mesure:
            bilan.set(vh_t('vue_historique_text_928').format(v0=len(mesures_courantes)))
            return
        mesure_id = str(mesure[0])
        for item in table.get_children():
            if str(table.set(item, "_mesure_id")) == mesure_id:
                table.selection_set(item)
                table.focus(item)
                table.see(item)
                break
        detail = f" · {formater_nombre(valeur)} {unite}" if valeur is not None and math.isfinite(valeur) else ""
        bilan.set(vh_t('vue_historique_text_938').format(v0=len(mesures_courantes), v1=libelle, v2=detail))


    def selectionner_repere(type_repere):
        colonne = colonne_serie_actuelle()
        valeurs = []
        for mesure in mesures_courantes:
            valeur = valeur_tri_mesure(mesure, colonne)
            if math.isfinite(valeur):
                valeurs.append((mesure, valeur))
        if not valeurs:
            selectionner_mesure(None, vh_t('vue_historique_text_965'))
            return

        unite = SERIES[serie.get()]["unite"]
        if type_repere == "max":
            mesure, valeur = max(valeurs, key=lambda item: item[1])
            selectionner_mesure(mesure, f"maximum {nom_serie_affiche(serie.get()).lower()}", valeur, unite)
        elif type_repere == "min":
            mesure, valeur = min(valeurs, key=lambda item: item[1])
            selectionner_mesure(mesure, f"minimum {nom_serie_affiche(serie.get()).lower()}", valeur, unite)
        elif type_repere == "moyenne":
            moyenne = sum(valeur for _, valeur in valeurs) / len(valeurs)
            mesure, valeur = min(valeurs, key=lambda item: abs(item[1] - moyenne))
            selectionner_mesure(mesure, vh_t('vue_historique_text_962').format(v0=formater_nombre(moyenne), v1=unite), valeur, unite)
        elif type_repere == "derniere":
            mesure = max(mesures_courantes, key=lambda item: valeur_tri_mesure(item, "date"))
            valeur = valeur_tri_mesure(mesure, colonne)
            selectionner_mesure(mesure, vh_t('vue_historique_text_966').format(v0=nom_serie_affiche(serie.get()).lower()), valeur, unite)


    def minutes_repere(repere):
        valeur = repere[4]
        unite = repere[5]
        if unite == "minutes":
            return valeur
        if unite == "heures":
            return valeur * 60
        if unite == "jours":
            return valeur * 24 * 60
        return valeur


    def selectionner_apres_arrosage(repere):
        if not arrosages_courants:
            selectionner_mesure(None, vh_t('vue_historique_text_983'))
            return
        if not mesures_courantes:
            selectionner_mesure(None, vh_t('vue_historique_text_986'))
            return

        dernier_arrosage = max(
            arrosages_courants,
            key=lambda item: valeur_tri_mesure((None, item[2], None, None, None, None), "date")
        )
        date_arrosage = date_locale_depuis_iso(dernier_arrosage[2])
        if not date_arrosage:
            selectionner_mesure(None, vh_t('vue_historique_text_995'))
            return

        cible = date_arrosage + timedelta(minutes=minutes_repere(repere))
        mesures_apres = []
        for mesure in mesures_courantes:
            date_mesure = date_locale_depuis_iso(mesure[1])
            if not date_mesure:
                continue
            if date_mesure >= date_arrosage:
                mesures_apres.append((mesure, date_mesure))

        if not mesures_apres:
            selectionner_mesure(None, vh_t('vue_historique_text_1008').format(v0=repere[2]))
            return

        mesure, date_mesure = min(mesures_apres, key=lambda item: abs((item[1] - cible).total_seconds()))
        colonne = colonne_serie_actuelle()
        valeur = valeur_tri_mesure(mesure, colonne)
        unite = SERIES[serie.get()]["unite"]
        ecart_min = abs((date_mesure - cible).total_seconds()) / 60
        selectionner_mesure(
            mesure,
            vh_t('vue_historique_text_1018').format(v0=repere[2], v1=ecart_min),
            valeur,
            unite
        )


    def remettre_ordre_normal():
        tri_table["colonne"] = None
        afficher_mesures_table(mesures_courantes)
        bilan.set(vh_t('vue_historique_text_1027').format(v0=len(mesures_courantes)))


    def graduations_temps(start, end):
        duree_heures = max((end - start).total_seconds() / 3600, 0)
        if duree_heures <= 8:
            pas_heures = 1
        elif duree_heures <= 30:
            pas_heures = 3
        elif duree_heures <= 72:
            pas_heures = 6
        elif duree_heures <= 24 * 10:
            pas_heures = 24
        else:
            pas_heures = 24 * 7

        base = start.replace(minute=0, second=0, microsecond=0)
        while base < start:
            base += timedelta(hours=pas_heures)
        graduations = []
        courant = base
        while courant <= end:
            graduations.append(courant)
            courant += timedelta(hours=pas_heures)
        return graduations


    def libelle_graduation(date, start, end):
        duree_heures = max((end - start).total_seconds() / 3600, 0)
        if duree_heures <= 36:
            return date.strftime("%H:%M")
        if date.hour == 0 or duree_heures > 72:
            return date.strftime("%d/%m")
        return date.strftime("%Hh")


    def selectionner_point_graphique_depuis_x(x_souris):
        if not points_graphique_courants:
            return
        index, date, valeur, x, y = min(
            points_graphique_courants,
            key=lambda item: abs(item[3] - x_souris)
        )
        repere_graphique["index"] = index
        unite = SERIES[serie.get()]["unite"]
        bilan.set(
            vh_t('vue_historique_text_1073').format(v0=len(mesures_courantes), v1=date.strftime('%d/%m/%Y %H:%M'), v2=formater_nombre(valeur), v3=unite)
        )
        dessiner()


    def dessiner(event=None):
        nonlocal points_graphique_courants, nombre_evenements, evenements_affiches, evenement_selectionne, cle_courbes, image_courbes
        canvas.delete("all")
        arrosages_dates = [
            (date, arrosage[3]) for arrosage in arrosages_courants
            if (date := date_locale_depuis_iso(arrosage[2])) is not None
        ]
        evenements = [
            (date, vh_t("history_event_watering_ml").format(amount=f"{quantite:g}")
             if quantite is not None else vh_t("history_event_watering"))
            for date, quantite in arrosages_dates
        ]
        for sortie, retour in expositions_courantes:
            cle = "history_event_out" if retour is not None else "history_event_out_open"
            evenements.append((sortie, vh_t(cle)))
            if retour is not None:
                evenements.append((retour, vh_t("history_event_back")))
        nombre_evenements = len(evenements)
        if not evenements:
            cadre_evenements.pack_forget()
        bouton_evenements.configure(text=libelle_bouton_evenements(), state="normal" if evenements else "disabled")
        evenements.sort(key=lambda event: event[0])
        if evenements != evenements_affiches:
            selection = None
            if evenement_selectionne is not None:
                candidat = evenements_affiches[evenement_selectionne]
                if evenements_affiches.count(candidat) == 1 and evenements.count(candidat) == 1:
                    selection = evenements.index(candidat)
            evenement_selectionne = selection
            evenements_affiches = evenements
            nouveau_texte = "\n".join(
                f"{date.strftime(vh_t('display_datetime_minutes'))} · {libelle}"
                for date, libelle in evenements
            )
            liste_evenements.configure(state="normal")
            liste_evenements.delete("1.0", "end")
            liste_evenements.insert("1.0", nouveau_texte)
            liste_evenements.configure(state="disabled")
            if evenement_selectionne is not None:
                ligne = evenement_selectionne + 1
                liste_evenements.tag_add("active_event", f"{ligne}.0", f"{ligne}.end")
                liste_evenements.see(f"{ligne}.0")

        w, h = canvas.winfo_width(), canvas.winfo_height()
        if w < 160 or h < 160:
            return
        x0, x1, y0, y1 = 72, w - 38, 48, h - 54
        config = SERIES[serie.get()]
        couleur_ligne = couleurs[config["couleur"]]
        couleur_secondaire = couleurs["SECONDARY"]
        couleur_grille = melanger_couleurs(couleurs["GRID"], couleurs["CARD"], 0.35)
        couleur_zone = melanger_couleurs(couleur_ligne, couleurs["CARD"], 0.82)

        titre = f"{_texte(config['titre'])} ({config['unite']})"
        compte = vh_t("vue_historique_text_1101").format(v0=len(points))
        titre_id = canvas.create_text(x0, 10, text=f"{titre} · {compte}", anchor="nw",
                                      width=x1 - x0, fill=couleurs["TEXT"],
                                      font=("Segoe UI", 11, "bold"))
        zoom_actif = echelle_rapprochee.get() and bool(points)
        if zoom_actif:
            aide_graphique = vh_t("history_graph_zoom_help")
        else:
            aide_graphique = vh_t("history_light_graph_help" if serie.get() == "Lumière" else "history_graph_help")
        segments = decouper_releves(points, interruptions=light_breaks if serie.get()=="Lumière" else ())
        if len(segments) > 1:
            aide_graphique += " · " + vh_t("history_graph_gap_help")
        aide_id = canvas.create_text(
            x0, canvas.bbox(titre_id)[3] + 4, text=aide_graphique, anchor="nw",
            width=x1 - x0, fill=couleur_secondaire, font=police_axe
        )
        y0 = max(y0, canvas.bbox(aide_id)[3] + 8)
        config_unite = config["unite"]
        if not points:
            lecture_graphique.set("—")
            points_graphique_courants = []
            canvas.create_text(w / 2, max(h / 2, y0 + 12), text=vh_t("history_no_measure_period"),
                               fill=couleur_secondaire, font=("Segoe UI", 11), width=w - 24)
            return

        index_selection = repere_graphique.get("index")
        lecture = []
        if isinstance(index_selection, int) and 0 <= index_selection < len(points):
            date_selection, valeur_selection = points[index_selection]
            lecture.append(vh_t("history_graph_selection").format(
                date=date_selection.strftime(vh_t("display_datetime_minutes")),
                value=formater_nombre(valeur_selection), unit=config_unite))
        lecture.append(vh_t("history_graph_latest").format(
            value=formater_nombre(points[-1][1]), unit=config_unite))
        lecture_graphique.set("   |   ".join(lecture))
        low, high = limites_graphique(points, serie.get(), rapprochee=zoom_actif)

        canvas.create_rectangle(x0, y0, x1, y1, outline=couleurs["BORDER"], fill="")

        nb_intervalles = max(1, min(4, int((y1 - y0) / (police_axe.metrics("linespace") + 4))))
        for i in range(nb_intervalles + 1):
            value = low + (high - low) * i / nb_intervalles
            y = y1 - (y1 - y0) * i / nb_intervalles
            canvas.create_line(x0, y, x1, y, fill=couleur_grille)
            canvas.create_text(x0 - 14, y, text=formater_nombre(value),
                               anchor="e", fill=couleur_secondaire,
                               font=("Segoe UI", 8))

        start, end = points[0][0], points[-1][0]
        if evenements:
            start = min(start, min(date for date, _ in evenements))
            end = max(end, max(date for date, _ in evenements))
        span = (end - start).total_seconds()
        coords = []

        for sortie_balcon, retour_balcon in expositions_courantes:
            retour_effectif = retour_balcon or end
            if retour_effectif < start or sortie_balcon > end:
                continue
            debut_zone = max(sortie_balcon, start)
            fin_zone = min(retour_effectif, end)
            if fin_zone < debut_zone:
                continue
            x_debut = x0 + (x1 - x0) * (debut_zone - start).total_seconds() / span if span else (x0 + x1) / 2
            x_fin = x0 + (x1 - x0) * (fin_zone - start).total_seconds() / span if span else x_debut
            couleur_balcon = melanger_couleurs(couleurs["ORANGE"], couleurs["CARD"], 0.80)
            canvas.create_rectangle(x_debut, y0, x_fin, y1, fill=couleur_balcon, outline="")
            canvas.create_line(x_debut, y0, x_debut, y1, fill=couleurs["ORANGE"], dash=(2, 4),
                               tags="history_event_marker")
            if retour_balcon:
                canvas.create_line(x_fin, y0, x_fin, y1, fill=couleurs["BLUE"], dash=(7, 3, 2, 3),
                                   tags="history_event_marker")

        for date_arrosage, _ in arrosages_dates:
            x_arrosage = x0 + (x1 - x0) * (date_arrosage - start).total_seconds() / span if span else (x0 + x1) / 2
            canvas.create_line(
                x_arrosage, y0, x_arrosage, y1,
                fill=couleurs["WATER"],
                width=2,
                dash=(5, 4),
                tags="history_event_marker"
            )
            canvas.create_oval(
                x_arrosage - 4, y0, x_arrosage + 4, y0 + 8,
                fill=couleurs["WATER"], outline=couleurs["CARD"], width=1
            )

        points_graphique_courants = []
        for index_point, (date, valeur) in enumerate(points):
            x = x0 + (x1 - x0) * (date - start).total_seconds() / span if span else (x0 + x1) / 2
            y = y1 - (y1 - y0) * (valeur - low) / (high - low)
            coords.extend((x, y))
            points_graphique_courants.append((index_point, date, valeur, x, y))

        offset = 0
        traces = []
        for segment in segments:
            coords_ligne = simplifier_coordonnees(coords[offset:offset + 2 * len(segment)], x1 - x0)
            offset += 2 * len(segment)
            if len(coords_ligne) >= 4:
                if not zoom_actif:
                    zone = [coords_ligne[0], y1] + coords_ligne + [coords_ligne[-2], y1]
                    canvas.create_polygon(*zone, fill=couleur_zone, outline="", tags="measurement_area")
                traces.append(tuple(coords_ligne))
            elif coords_ligne:
                x, y = coords_ligne[0], coords_ligne[1]
                canvas.create_oval(x - 5, y - 5, x + 5, y + 5,
                                   fill=couleur_ligne, outline=couleurs["CARD"])

        halo = melanger_couleurs(couleur_ligne, couleurs["CARD"], 0.55)
        origine = (x0 - 5, y0 - 5)
        dimensions = (x1 - x0 + 10, y1 - y0 + 10)
        nouvelle_cle = (tuple(traces), origine, dimensions, couleur_ligne, halo)
        if nouvelle_cle != cle_courbes:
            cle_courbes = nouvelle_cle
            image_courbes = None
            if traces:
                try:
                    from PIL import ImageTk
                    image = rasteriser_courbes(traces, origine, dimensions, couleur_ligne, halo)
                    if image is not None:
                        image_courbes = ImageTk.PhotoImage(image, master=canvas)
                except (ImportError, tk.TclError):
                    # Conserve la courbe native si Pillow ou la création d’image échoue.
                    pass
        if image_courbes is not None:
            canvas.create_image(*origine, anchor="nw", image=image_courbes, tags="measurement_antialiased")
        else:
            for trace in traces:
                canvas.create_line(*trace, fill=halo, width=7, tags="measurement_halo")
                canvas.create_line(*trace, fill=couleur_ligne, width=3, tags="measurement_line")

        canvas.tag_raise("history_event_marker")
        if evenement_selectionne is not None:
            date, _ = evenements_affiches[evenement_selectionne]
            x = x0 + (x1 - x0) * (date - start).total_seconds() / span if span else (x0 + x1) / 2
            canvas.create_line(x, y0, x, y1, fill=couleurs["CARD"], width=5, tags="active_event_marker")
            canvas.create_line(x, y0, x, y1, fill=couleurs["BLUE"], width=2,
                               dash=(8, 4), tags="active_event_marker")
            canvas.create_polygon(x, y0 - 5, x + 5, y0, x, y0 + 5, x - 5, y0,
                                  fill=couleurs["BLUE"], outline=couleurs["CARD"], tags="active_event_marker")
        points_marqueurs = list(zip(coords[::2], coords[1::2]))
        if len(points_marqueurs) <= 28:
            marqueurs = points_marqueurs
        else:
            pas = max(1, len(points_marqueurs) // 10)
            marqueurs = points_marqueurs[::pas]
            if marqueurs[-1] != points_marqueurs[-1]:
                marqueurs.append(points_marqueurs[-1])

        rayon = 3 if len(points_marqueurs) <= 28 else 4
        for x, y in marqueurs:
            canvas.create_oval(x - rayon, y - rayon, x + rayon, y + rayon,
                               fill=couleurs["CARD"], outline=couleur_ligne, width=2)

        index_selection = repere_graphique.get("index")
        if isinstance(index_selection, int) and 0 <= index_selection < len(points_graphique_courants):
            _index, _date, _valeur, x_selection, y_selection = points_graphique_courants[index_selection]
            canvas.create_line(x_selection, y0, x_selection, y1, fill=couleurs["ORANGE"], width=2, dash=(4, 3))
            canvas.create_oval(x_selection - 7, y_selection - 7, x_selection + 7, y_selection + 7,
                               fill=couleurs["ORANGE"], outline=couleurs["CARD"], width=2)

        dernier_x, dernier_y = points_marqueurs[-1]
        if index_selection != len(points) - 1:
            canvas.create_oval(dernier_x - 6, dernier_y - 6, dernier_x + 6, dernier_y + 6,
                               fill=couleur_ligne, outline=couleurs["CARD"], width=2)

        fin_etiquette = x0
        if span:
            for graduation in graduations_temps(start, end):
                x_tick = x0 + (x1 - x0) * (graduation - start).total_seconds() / span
                texte_graduation = libelle_graduation(graduation, start, end)
                demi = (police_axe.measure(texte_graduation) + 4) / 2
                if x_tick - demi < fin_etiquette or x_tick + demi > x1:
                    continue
                canvas.create_line(x_tick, y1, x_tick, y1 + 5, fill=couleur_secondaire)
                canvas.create_text(x_tick, y1 + 15, text=texte_graduation, fill=couleur_secondaire,
                                   font=police_axe, tags="history_axis_label")
                fin_etiquette = x_tick + demi + 8
        debut_txt, fin_txt = (borne.strftime("%d/%m %H:%M") for borne in (start, end))
        if span and sum(police_axe.measure(texte) for texte in (debut_txt, fin_txt)) + 8 > x1 - x0:
            debut_txt = f"{debut_txt} → {fin_txt}"
            fin_txt = ""
        canvas.create_text(x0, y1 + 26, text=debut_txt, anchor="nw", fill=couleur_secondaire,
                           width=x1 - x0, font=police_axe, tags="history_axis_label")
        if span and fin_txt:
            canvas.create_text(x1, y1 + 26, text=fin_txt, anchor="ne", fill=couleur_secondaire,
                               font=police_axe, tags="history_axis_label")

    def ouvrir_comparaison_jours():
        try:
            toutes_mesures = database.get_mesures(plante_id=plante_id, limite=-1)
            from services.light_quality import mask_for_plant
            toutes_mesures, _ = mask_for_plant(database, plante_id, toutes_mesures)
            tous_arrosages = database.get_arrosages_plante(plante_id, limite=200)
        except Exception:
            messagebox.showerror(vh_t("compare_days_dialog"), vh_t("history_read_failed"), parent=fenetre)
            return
        jours = jours_disponibles_mesures(toutes_mesures)
        if len(jours) < 2:
            messagebox.showinfo(vh_t('compare_days_dialog'), vh_t('compare_days_minimum'), parent=fenetre)
            return
        libelles = [libelle_jour(jour) for jour in jours]
        jours_lookup = dict(zip(libelles, jours))
        detail = tk.Toplevel(fenetre)
        detail.title(vh_t('compare_days_window'))
        detail.configure(bg=couleurs["CARD"])
        detail.transient(fenetre)
        detail.geometry("820x520+90+90")
        detail.minsize(640, 440)
        contenu_detail, boutons = creer_formulaire(detail, couleurs)
        from ui_scroll_form import create_table, create_text
        etat_detail = tk.StringVar(value=vh_t("history_local_read").format(
            refreshed=maintenant_local().strftime("%d/%m/%Y %H:%M:%S")))
        statut = tk.Label(boutons, textvariable=etat_detail, bg=couleurs["BG"],
                          fg=couleurs["SECONDARY"], justify="left", anchor="w")
        statut.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 6))
        boutons.bind("<Configure>", lambda event: statut.configure(wraplength=max(200, event.width-16)), add="+")
        tk.Label(contenu_detail, text=vh_t('compare_days_header'), bg=couleurs["CARD"], fg=couleurs["GREEN"], font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=18, pady=(16, 4))
        choix = tk.Frame(contenu_detail, bg=couleurs["CARD"])
        choix.pack(fill="x", padx=18, pady=(6, 10))
        jour_a_var = tk.StringVar(value=libelles[0])
        jour_b_var = tk.StringVar(value=libelles[1])
        for column in range(2):
            choix.columnconfigure(column, weight=1, uniform="days")
        tk.Label(choix, text=vh_t('compare_day_a'), bg=couleurs["CARD"], fg=couleurs["TEXT"]).grid(row=0, column=0, sticky="w")
        combo_a = ttk.Combobox(choix, textvariable=jour_a_var, values=libelles, state="readonly", width=12)
        combo_a.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        tk.Label(choix, text=vh_t('compare_day_b'), bg=couleurs["CARD"], fg=couleurs["TEXT"]).grid(row=0, column=1, sticky="w")
        combo_b = ttk.Combobox(choix, textvariable=jour_b_var, values=libelles, state="readonly", width=12)
        combo_b.grid(row=1, column=1, sticky="ew")

        colonnes_cmp = ("mesure", "jour_a", "jour_b", "ecart")
        tableau = create_table(contenu_detail, couleurs, columns=colonnes_cmp, height=8, padx=18, pady=(0, 10))
        for colonne, titre, largeur in (("mesure", vh_t('compare_measurement'), 180), ("jour_a", vh_t('compare_day_a'), 150), ("jour_b", vh_t('compare_day_b'), 150), ("ecart", vh_t('compare_difference'), 150)):
            tableau.heading(colonne, text=titre)
            tableau.column(colonne, width=largeur, minwidth=largeur, anchor="center")

        zone = create_text(contenu_detail, couleurs, height=9, padx=18, pady=(0, 12))
        resultat_courant = {"texte": ""}

        def valeur_stat(stats, cle, unite):
            bloc = stats.get(cle)
            if not bloc:
                return "—", None
            return f"{formater_nombre(bloc['moyenne'])} {unite}", bloc['moyenne']

        def rafraichir_comparaison(_event=None):
            jour_a = jours_lookup.get(jour_a_var.get())
            jour_b = jours_lookup.get(jour_b_var.get())
            if not jour_a or not jour_b:
                resultat_courant["texte"] = ""
                tableau.delete(*tableau.get_children())
                zone.configure(state="normal")
                zone.delete("1.0", "end")
                zone.insert("1.0", vh_t("history_choose_comparison"))
                zone.configure(state="disabled")
                return
            resultat = comparer_deux_jours(toutes_mesures, tous_arrosages, jour_a, jour_b)
            resultat_courant["texte"] = resultat["texte"]
            selection = tableau.selection()
            x_table, y_table, y_texte = tableau.xview(), tableau.yview(), zone.yview()
            for item in tableau.get_children():
                tableau.delete(item)
            lignes = [
                (vh_t('compare_measurement_count'), str(resultat['stats_a']['mesures']), str(resultat['stats_b']['mesures']), str(resultat['stats_a']['mesures'] - resultat['stats_b']['mesures'])),
                (vh_t('compare_watering_count'), str(resultat['stats_a']['arrosages']), str(resultat['stats_b']['arrosages']), str(resultat['stats_a']['arrosages'] - resultat['stats_b']['arrosages'])),
            ]
            for titre, cle, unite in ((vh_t('compare_average_moisture'), "humidite", "%"), (vh_t('compare_average_temperature'), "temperature", "°C"), (vh_t('compare_average_light'), "lumiere", "lux"), (vh_t('compare_average_conductivity'), "conductivite", "µS/cm")):
                texte_a, valeur_a = valeur_stat(resultat['stats_a'], cle, unite)
                texte_b, valeur_b = valeur_stat(resultat['stats_b'], cle, unite)
                ecart = "—" if valeur_a is None or valeur_b is None else f"{formater_nombre(valeur_a - valeur_b)} {unite}"
                lignes.append((titre, texte_a, texte_b, ecart))
            for index, ligne in enumerate(lignes):
                tableau.insert("", "end", iid=str(index), values=ligne)
            for item in selection:
                if tableau.exists(item): tableau.selection_add(item)
            if x_table: tableau.xview_moveto(x_table[0])
            if y_table: tableau.yview_moveto(y_table[0])
            zone.configure(state="normal")
            zone.delete("1.0", "end")
            zone.insert("1.0", resultat["texte"])
            zone.configure(state="disabled")
            if y_texte: zone.yview_moveto(y_texte[0])

        combo_a.bind("<<ComboboxSelected>>", rafraichir_comparaison)
        combo_b.bind("<<ComboboxSelected>>", rafraichir_comparaison)
        def recharger_comparaison(event=None):
            nonlocal toutes_mesures, tous_arrosages, jours_lookup
            try:
                nouvelles_mesures = database.get_mesures(plante_id=plante_id, limite=-1)
                from services.light_quality import mask_for_plant
                nouvelles_mesures, _ = mask_for_plant(database, plante_id, nouvelles_mesures)
                nouveaux_arrosages = database.get_arrosages_plante(plante_id, limite=200)
                nouveaux_jours = jours_disponibles_mesures(nouvelles_mesures)
            except Exception:
                etat_detail.set(vh_t("history_refresh_failed"))
                return
            toutes_mesures, tous_arrosages = nouvelles_mesures, nouveaux_arrosages
            nouveaux_libelles = [libelle_jour(jour) for jour in nouveaux_jours]
            jours_lookup = dict(zip(nouveaux_libelles, nouveaux_jours))
            for combo, variable in ((combo_a, jour_a_var), (combo_b, jour_b_var)):
                combo.configure(values=nouveaux_libelles, state="readonly" if nouveaux_libelles else "disabled")
                if variable.get() not in jours_lookup:
                    variable.set("")
            rafraichir_comparaison()
            etat_detail.set(vh_t("history_local_read").format(
                refreshed=maintenant_local().strftime("%d/%m/%Y %H:%M:%S")))
        detail.bind("<<GruterraDataChanged>>", recharger_comparaison, add="+")
        def copier_comparaison():
            if not resultat_courant.get("texte"):
                return
            detail.clipboard_clear()
            detail.clipboard_append(etat_detail.get() + "\n\n" + resultat_courant["texte"])
            bilan.set(vh_t("compare_copied_status").format(status=bilan.get()))
        for column in range(3):
            boutons.columnconfigure(column, weight=1, uniform="actions")
        ttk.Button(boutons, text=vh_t('compare_copy'), command=copier_comparaison).grid(row=1, column=0, sticky="ew", padx=3)
        ttk.Button(boutons, text=vh_t('refresh_plain'), command=recharger_comparaison).grid(row=1, column=1, sticky="ew", padx=3)
        ttk.Button(boutons, text=vh_t('compare_close'), command=detail.destroy).grid(row=1, column=2, sticky="ew", padx=3)
        rafraichir_comparaison()
        harmoniser_controles(contenu_detail)


    def ouvrir_cycles_arrosage():
        try:
            toutes_mesures = database.get_mesures(plante_id=plante_id, limite=-1)
            from services.light_quality import mask_for_plant
            toutes_mesures, _ = mask_for_plant(database, plante_id, toutes_mesures)
            tous_arrosages = database.get_arrosages_plante(plante_id, limite=200)
        except Exception:
            messagebox.showerror(vh_t('vue_historique_text_1400'), vh_t("history_read_failed"), parent=fenetre)
            return
        cycles = calculer_cycles_arrosage(toutes_mesures, tous_arrosages)
        texte = resumer_cycles_arrosage(toutes_mesures, tous_arrosages)
        if not cycles:
            messagebox.showinfo(vh_t('vue_historique_text_1400'), vh_t('vue_historique_text_1397'), parent=fenetre)
            return
        detail = tk.Toplevel(fenetre)
        detail.title(vh_t('vue_historique_text_1400'))
        detail.configure(bg=couleurs["CARD"])
        detail.transient(fenetre)
        detail.geometry("980x690+70+50")
        detail.minsize(700, 480)
        contenu_detail, boutons = creer_formulaire(detail, couleurs)
        from ui_scroll_form import create_table, create_text
        etat_detail = tk.StringVar(value=vh_t("history_local_read").format(
            refreshed=maintenant_local().strftime("%d/%m/%Y %H:%M:%S")))
        statut = tk.Label(boutons, textvariable=etat_detail, bg=couleurs["BG"],
                          fg=couleurs["SECONDARY"], justify="left", anchor="w")
        statut.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 6))
        boutons.bind("<Configure>", lambda event: statut.configure(wraplength=max(200, event.width-16)), add="+")
        tk.Label(contenu_detail, text=vh_t('vue_historique_text_1404'), bg=couleurs["CARD"], fg=couleurs["WATER"], font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=18, pady=(16, 4))
        tk.Label(contenu_detail, text=vh_t('vue_historique_text_1405') + " · " + vh_t("history_graph_gap_help"), bg=couleurs["CARD"], fg=couleurs["SECONDARY"], font=("Segoe UI", 9)).pack(anchor="w", padx=18, pady=(0, 6))
        analyse_cycles_var = tk.StringVar(value=analyser_cycles_arrosage(cycles))
        fond_analyse = melanger_couleurs(couleurs["BLUE"], couleurs["CARD"], 0.88)
        tk.Label(contenu_detail, textvariable=analyse_cycles_var, bg=fond_analyse, fg=couleurs["BLUE"], font=("Segoe UI", 9, "bold"), anchor="w", justify="left", wraplength=860, padx=10, pady=7).pack(fill="x", padx=18, pady=(0, 10))

        colonnes_cycles = ("date", "quantite", "mesures", "avant", "depart", "pic", "fin", "sechage", "vitesse24", "trou", "qualite", "suivi")
        tableau = create_table(contenu_detail, couleurs, columns=colonnes_cycles, height=6, padx=18, pady=(0, 10))
        titres_cycles = {
            "date": vh_t('watering_title'),
            "quantite": vh_t('vue_historique_text_1414'),
            "mesures": vh_t('comparison_report_20'),
            "avant": vh_t('canonical_before'),
            "depart": vh_t('vue_historique_text_1417'),
            "pic": vh_t('canonical_peak'),
            "fin": vh_t('canonical_end'),
            "sechage": vh_t('vue_historique_text_1420'),
            "vitesse24": "24 h",
            "trou": vh_t('vue_historique_text_1437'),
            "qualite": vh_t('comparison_report_32'),
            "suivi": vh_t('canonical_tracking'),
        }
        largeurs_cycles = {
            "date": 135,
            "quantite": 80,
            "mesures": 75,
            "avant": 70,
            "depart": 70,
            "pic": 70,
            "fin": 70,
            "sechage": 95,
            "vitesse24": 75,
            "trou": 80,
            "qualite": 145,
            "suivi": 125,
        }
        for colonne in colonnes_cycles:
            tableau.heading(colonne, text=titres_cycles[colonne])
            tableau.column(colonne, width=largeurs_cycles[colonne], minwidth=largeurs_cycles[colonne], anchor="center")

        cycles_affiches = list(reversed(cycles))
        def remplir_cycles():
            selection = tableau.selection()
            x, y = tableau.xview(), tableau.yview()
            tableau.delete(*tableau.get_children())
            for cycle in cycles_affiches:
                arrosage = cycle.get("arrosage")
                quantite = quantite_arrosage_courte(arrosage)
                suivi = f"→ {formater_date_courte(cycle.get('fin'))}" if cycle.get("fin") else vh_t('vue_historique_text_1464')
                tableau.insert("", "end", iid=str(identite_cycle(cycle)), values=(
                    formater_date_courte(cycle.get("date")),
                    quantite,
                    len(cycle.get("mesures") or []),
                    formater_nombre(cycle.get("humidite_avant")) if cycle.get("humidite_avant") is not None else "—",
                    formater_nombre(cycle.get("premiere_humidite")) if cycle.get("premiere_humidite") is not None else "—",
                    formater_nombre(cycle.get("pic_humidite")) if cycle.get("pic_humidite") is not None else "—",
                    formater_nombre(cycle.get("derniere_humidite")) if cycle.get("derniere_humidite") is not None else "—",
                    f"{formater_nombre(cycle.get('sechage'))} pt/j" if cycle.get("sechage") is not None else "—",
                    f"{formater_nombre(cycle.get('vitesse_24h'))} pt/j" if cycle.get("vitesse_24h") is not None else "—",
                    f"{formater_nombre(cycle.get('plus_grand_trou_h'))} h" if cycle.get("plus_grand_trou_h") is not None else "—",
                    cycle.get("qualite") or "—",
                    suivi,
                ))
            for item in selection:
                if tableau.exists(item):
                    tableau.selection_add(item)
            if x: tableau.xview_moveto(x[0])
            if y: tableau.yview_moveto(y[0])
        remplir_cycles()

        comparaison_frame = tk.Frame(contenu_detail, bg=couleurs["CARD"])
        comparaison_frame.pack(fill="x", padx=18, pady=(0, 8))
        tk.Label(comparaison_frame, text=vh_t('vue_historique_text_1462'), bg=couleurs["CARD"], fg=couleurs["TEXT"], font=("Segoe UI", 10, "bold")).pack(anchor="w")
        choix_cycles = tk.Frame(comparaison_frame, bg=couleurs["CARD"])
        choix_cycles.pack(fill="x", pady=(6, 6))
        libelles_cycles = [libelle_cycle(cycle) for cycle in cycles_affiches]
        cycles_lookup = dict(zip(libelles_cycles, cycles_affiches))
        cycle_a_var = tk.StringVar(value=libelles_cycles[0] if libelles_cycles else "")
        cycle_b_var = tk.StringVar(value=libelles_cycles[1] if len(libelles_cycles) > 1 else (libelles_cycles[0] if libelles_cycles else ""))
        serie_cycle_var = SerieLocaleVar(value="Humidité")
        def choix_cycle(row, key, variable, values, width):
            choix_cycles.columnconfigure(1, weight=1)
            tk.Label(choix_cycles, text=vh_t(key), bg=couleurs["CARD"], fg=couleurs["TEXT"]).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=3)
            combo = ttk.Combobox(choix_cycles, textvariable=variable, values=values, state="readonly", width=width)
            combo.grid(row=row, column=1, sticky="ew", pady=3)
            return combo
        combo_cycle_a = choix_cycle(0, 'vue_historique_text_1469', cycle_a_var, libelles_cycles, 28)
        combo_cycle_b = choix_cycle(1, 'vue_historique_text_1472', cycle_b_var, libelles_cycles, 28)
        combo_serie_cycle = choix_cycle(2, 'vue_historique_text_1476', serie_cycle_var,
                                       tuple(nom_serie_affiche(nom) for nom in SERIES), 13)

        colonnes_cmp_cycles = ("indicateur", "cycle_a", "cycle_b", "ecart")
        tableau_cmp = create_table(comparaison_frame, couleurs, columns=colonnes_cmp_cycles, height=8)
        for colonne, titre, largeur in (("indicateur", vh_t('canonical_indicator'), 155), ("cycle_a", vh_t('vue_historique_text_1469'), 130), ("cycle_b", vh_t('vue_historique_text_1472'), 130), ("ecart", vh_t('compare_difference'), 130)):
            tableau_cmp.heading(colonne, text=titre)
            tableau_cmp.column(colonne, width=largeur, minwidth=largeur, anchor="center")

        graphique_cycles = tk.Canvas(comparaison_frame, height=250, bg=couleurs["BG"], highlightbackground=couleurs["BORDER"], highlightthickness=1)
        graphique_cycles.pack(fill="x", pady=(8, 0))

        def dessiner_comparaison_cycles(cycle_a, cycle_b):
            graphique_cycles.delete("all")
            largeur = max(graphique_cycles.winfo_width(), 520)
            hauteur = max(graphique_cycles.winfo_height(), 230)
            x0, x1, y0, y1 = 64, largeur - 34, 54, hauteur - 46
            nom_serie = serie_cycle_var.get() or "Humidité"
            config_serie = SERIES.get(nom_serie, SERIES["Humidité"])
            points_a = points_cycle(cycle_a, nom_serie)
            points_b = points_cycle(cycle_b, nom_serie)
            tous_points = points_a + points_b
            if not tous_points:
                graphique_cycles.create_text(largeur / 2, hauteur / 2, text=vh_t('vue_historique_text_1506').format(v0=nom_serie.lower()), fill=couleurs["SECONDARY"], font=("Segoe UI", 10))
                return
            reperes_a = reperes_visuels_cycle(cycle_a)
            reperes_b = reperes_visuels_cycle(cycle_b)
            max_repere = max((repere["heures"] for repere in reperes_a + reperes_b if repere["cle"] in {"24h", "48h"}), default=0)
            max_heures = max(1, max(point[0] for point in tous_points), min(48, max_repere))
            if max(point[0] for point in tous_points) >= 24:
                max_heures = max(max_heures, 24)
            if max(point[0] for point in tous_points) >= 48:
                max_heures = max(max_heures, 48)
            valeurs = [point[1] for point in tous_points]
            marge = max(1, (max(valeurs) - min(valeurs)) * 0.10)
            bas = min(valeurs) - marge
            haut = max(valeurs) + marge
            if "minimum" in config_serie:
                bas = min(bas, config_serie["minimum"])
            if "maximum" in config_serie:
                haut = max(haut, config_serie["maximum"])
            if bas == haut:
                bas -= 1
                haut += 1

            def x_depuis_heures(heures):
                return x0 + (x1 - x0) * heures / max_heures

            def y_depuis_valeur(valeur):
                return y1 - (y1 - y0) * (valeur - bas) / (haut - bas)

            graphique_cycles.create_text(x0, 17, text=vh_t('vue_historique_text_1534').format(v0=_texte(config_serie['titre']), v1=config_serie['unite']), anchor="w", fill=couleurs["TEXT"], font=("Segoe UI", 10, "bold"))
            legendes = [
                (couleurs["GREEN"], vh_t('vue_historique_text_1469')),
                (couleurs["BLUE"], vh_t('vue_historique_text_1472')),
                (couleurs["WATER"], vh_t('watering_title')),
                (couleurs["ORANGE"], vh_t('canonical_peak')),
                (couleurs["PURPLE"], "24 h / 48 h"),
            ]
            from tkinter.font import Font
            police_legende = Font(family="Segoe UI", size=8, weight="bold")
            hauteur_ligne = police_legende.metrics("linespace") + 10
            x_legende, y_legende = x0, 35
            for couleur, libelle in legendes:
                largeur_legende = police_legende.measure(libelle) + 32
                if x_legende > x0 and x_legende + largeur_legende > x1:
                    x_legende, y_legende = x0, y_legende + hauteur_ligne
                centre_y = y_legende + hauteur_ligne / 2
                graphique_cycles.create_oval(x_legende, centre_y - 4, x_legende + 9, centre_y + 5,
                                             fill=couleur, outline=couleur, tags="cycle_legend")
                graphique_cycles.create_text(x_legende + 14, centre_y, text=libelle, anchor="w",
                                             fill=couleurs["SECONDARY"], font=("Segoe UI", 8, "bold"), tags="cycle_legend")
                x_legende += largeur_legende
            y0 = max(y0, y_legende + hauteur_ligne + 8)
            graphique_cycles.create_rectangle(x0, y0, x1, y1, outline=couleurs["BORDER"], tags="cycle_plot")

            couleur_grille = melanger_couleurs(couleurs["GRID"], couleurs["CARD"], 0.25)
            for i in range(4):
                valeur = bas + (haut - bas) * i / 3
                y = y_depuis_valeur(valeur)
                graphique_cycles.create_line(x0, y, x1, y, fill=couleur_grille)
                graphique_cycles.create_text(x0 - 8, y, text=formater_nombre(valeur), anchor="e", fill=couleurs["SECONDARY"], font=("Segoe UI", 8))
            graduations = [0]
            if max_heures > 24:
                graduations.append(24)
            if max_heures > 48:
                graduations.append(48)
            graduations.extend([max_heures / 2, max_heures])
            for heures in sorted({round(item, 2) for item in graduations if 0 <= item <= max_heures}):
                x = x_depuis_heures(heures)
                graphique_cycles.create_line(x, y1, x, y1 + 4, fill=couleurs["SECONDARY"])
                graphique_cycles.create_text(x, y1 + 16, text=f"{formater_nombre(heures)} h", fill=couleurs["SECONDARY"], font=("Segoe UI", 8))

            def dessiner_repere(repere):
                heures = repere["heures"]
                if heures > max_heures:
                    return
                couleur = couleurs.get(repere["couleur"], couleurs["SECONDARY"])
                x = x_depuis_heures(heures)
                dash = (4, 4) if repere.get("style") == "pointille" else None
                graphique_cycles.create_line(x, y0, x, y1, fill=couleur, dash=dash, width=2 if repere["cle"] in {"arrosage", "pic"} else 1)
                texte_y = y0 + 13 if repere["cle"] in {"arrosage", "24h"} else y0 + 29
                graphique_cycles.create_text(x + 5, texte_y, text=repere["libelle"], anchor="w", fill=couleur, font=("Segoe UI", 8, "bold"))

            for repere in reperes_a:
                if repere["cle"] != "pic":
                    dessiner_repere(repere)
            for cycle, suffixe in ((cycle_a, "A"), (cycle_b, "B")):
                pic_heures = heures_depuis_debut_cycle(cycle, cycle.get("pic_date"))
                if pic_heures is not None:
                    dessiner_repere({
                        "cle": "pic",
                        "heures": pic_heures,
                        "libelle": vh_t('vue_historique_text_1603').format(v0=suffixe),
                        "couleur": "ORANGE",
                        "style": "plein",
                    })

            def dessiner_ligne(points, couleur, etiquette, cycle):
                if not points:
                    return
                coords = []
                for heures, valeur in points:
                    x = x_depuis_heures(heures)
                    y = y_depuis_valeur(valeur)
                    coords.extend((x, y))
                segment = []
                previous_hour = None
                for heures, valeur in points:
                    if previous_hour is not None and heures - previous_hour > 2:
                        if len(segment) >= 4:
                            graphique_cycles.create_line(*segment, fill=couleur, width=3, smooth=False)
                        segment = []
                    segment.extend((x_depuis_heures(heures), y_depuis_valeur(valeur)))
                    previous_hour = heures
                if len(segment) >= 4:
                    graphique_cycles.create_line(*segment, fill=couleur, width=3, smooth=False)
                for heures, valeur in points:
                    x = x_depuis_heures(heures)
                    y = y_depuis_valeur(valeur)
                    rayon = 2
                    graphique_cycles.create_oval(x - rayon, y - rayon, x + rayon, y + rayon, fill=couleur, outline="")
                pic_heures = heures_depuis_debut_cycle(cycle, cycle.get("pic_date"))
                if pic_heures is not None and pic_heures <= max_heures:
                    pic_valeur = valeur_cycle(cycle, "pic_humidite")
                    if pic_valeur is not None:
                        x_pic = x_depuis_heures(pic_heures)
                        y_pic = y_depuis_valeur(pic_valeur)
                        graphique_cycles.create_oval(x_pic - 6, y_pic - 6, x_pic + 6, y_pic + 6, fill=couleurs["ORANGE"], outline=couleurs["CARD"], width=2)
                x_fin, y_fin = coords[-2], coords[-1]
                graphique_cycles.create_oval(x_fin - 5, y_fin - 5, x_fin + 5, y_fin + 5, fill=couleur, outline=couleurs["CARD"], width=1)
                graphique_cycles.create_text(x_fin + 7, y_fin, text=etiquette, anchor="w", fill=couleur, font=("Segoe UI", 8, "bold"))

            dessiner_ligne(points_a, couleurs["GREEN"], "A", cycle_a)
            dessiner_ligne(points_b, couleurs["BLUE"], "B", cycle_b)

        zone = create_text(contenu_detail, couleurs, height=6, padx=18, pady=(0, 12))
        zone.insert("1.0", texte)
        zone.configure(state="disabled")
        comparaison_texte = {"texte": ""}

        def rafraichir_comparaison_cycles(_event=None):
            cycle_a = cycles_lookup.get(cycle_a_var.get())
            cycle_b = cycles_lookup.get(cycle_b_var.get())
            selection = tableau_cmp.selection()
            x_table, y_table, y_texte = tableau_cmp.xview(), tableau_cmp.yview(), zone.yview()
            for item in tableau_cmp.get_children():
                tableau_cmp.delete(item)
            if not cycle_a or not cycle_b:
                comparaison_texte["texte"] = ""
                graphique_cycles.delete("all")
                zone.configure(state="normal")
                zone.delete("1.0", "end")
                zone.insert("1.0", texte + "\n\n" + vh_t("history_choose_comparison"))
                zone.configure(state="disabled")
                return
            resultat = comparer_deux_cycles(cycle_a, cycle_b)
            comparaison_texte["texte"] = resultat["texte"]
            dessiner_comparaison_cycles(cycle_a, cycle_b)
            for index, ligne in enumerate(resultat["lignes_tableau"]):
                tableau_cmp.insert("", "end", iid=str(index), values=ligne)
            for item in selection:
                if tableau_cmp.exists(item): tableau_cmp.selection_add(item)
            if x_table: tableau_cmp.xview_moveto(x_table[0])
            if y_table: tableau_cmp.yview_moveto(y_table[0])
            zone.configure(state="normal")
            zone.delete("1.0", "end")
            zone.insert("1.0", texte + "\n\n" + resultat["texte"])
            zone.configure(state="disabled")
            if y_texte: zone.yview_moveto(y_texte[0])

        combo_cycle_a.bind("<<ComboboxSelected>>", rafraichir_comparaison_cycles)
        combo_cycle_b.bind("<<ComboboxSelected>>", rafraichir_comparaison_cycles)
        combo_serie_cycle.bind("<<ComboboxSelected>>", rafraichir_comparaison_cycles)
        def redessiner_cycles(event=None):
            cycle_a, cycle_b = cycles_lookup.get(cycle_a_var.get()), cycles_lookup.get(cycle_b_var.get())
            if cycle_a and cycle_b:
                dessiner_comparaison_cycles(cycle_a, cycle_b)
            else:
                graphique_cycles.delete("all")
        graphique_cycles.bind("<Configure>", redessiner_cycles)
        rafraichir_comparaison_cycles()

        def recharger_cycles(event=None):
            nonlocal toutes_mesures, tous_arrosages, cycles, texte, cycles_affiches, cycles_lookup
            cle_a = identite_cycle(cycles_lookup.get(cycle_a_var.get()))
            cle_b = identite_cycle(cycles_lookup.get(cycle_b_var.get()))
            try:
                nouvelles_mesures = database.get_mesures(plante_id=plante_id, limite=-1)
                from services.light_quality import mask_for_plant
                nouvelles_mesures, _ = mask_for_plant(database, plante_id, nouvelles_mesures)
                nouveaux_arrosages = database.get_arrosages_plante(plante_id, limite=200)
                nouveaux_cycles = calculer_cycles_arrosage(nouvelles_mesures, nouveaux_arrosages)
                nouveau_texte = resumer_cycles_arrosage(nouvelles_mesures, nouveaux_arrosages)
            except Exception:
                etat_detail.set(vh_t("history_refresh_failed"))
                return
            toutes_mesures, tous_arrosages = nouvelles_mesures, nouveaux_arrosages
            cycles, texte = nouveaux_cycles, nouveau_texte
            cycles_affiches = list(reversed(cycles))
            nouveaux_libelles = [libelle_cycle(item) for item in cycles_affiches]
            cycles_lookup = dict(zip(nouveaux_libelles, cycles_affiches))
            for combo, variable, cle in ((combo_cycle_a, cycle_a_var, cle_a), (combo_cycle_b, cycle_b_var, cle_b)):
                combo.configure(values=nouveaux_libelles, state="readonly" if nouveaux_libelles else "disabled")
                variable.set(next((libelle_cycle(item) for item in cycles_affiches if identite_cycle(item) == cle), ""))
            remplir_cycles()
            analyse_cycles_var.set(analyser_cycles_arrosage(cycles))
            rafraichir_comparaison_cycles()
            etat_detail.set(vh_t("history_local_read").format(
                refreshed=maintenant_local().strftime("%d/%m/%Y %H:%M:%S")))
        detail.bind("<<GruterraDataChanged>>", recharger_cycles, add="+")
        def copier_cycles():
            detail.clipboard_clear()
            detail.clipboard_append((etat_detail.get() + "\n\n" + texte + "\n\n" + comparaison_texte.get("texte", "")).strip())
            bilan.set(vh_t('vue_historique_text_1656').format(v0=bilan.get()))
        for column in range(3):
            boutons.columnconfigure(column, weight=1, uniform="actions")
        ttk.Button(boutons, text=vh_t('compare_copy'), command=copier_cycles).grid(row=1, column=0, sticky="ew", padx=3)
        ttk.Button(boutons, text=vh_t('refresh_plain'), command=recharger_cycles).grid(row=1, column=1, sticky="ew", padx=3)
        ttk.Button(boutons, text=vh_t('compare_close'), command=detail.destroy).grid(row=1, column=2, sticky="ew", padx=3)
        harmoniser_controles(contenu_detail)


    def copier_journee():
        nom_plante = plante[1] if plante else vh_t('plant')
        texte_jour = bilan_jour_courant.get("texte") or ""
        if periode.get() != vh_t("period_day") or not texte_jour:
            bilan.set(vh_t('vue_historique_text_1665').format(v0=bilan.get()))
            return
        texte_expositions = bilan_jour_courant.get("expositions") or ""
        lignes = [
            vh_t('vue_historique_text_1685').format(v0=nom_plante),
            "",
            texte_jour,
        ]
        if texte_expositions:
            lignes.extend(["", texte_expositions])
        lignes.extend([
            "",
            qualite_var.get(),
        ])
        fenetre.clipboard_clear()
        fenetre.clipboard_append("\n".join(lignes).strip())
        bilan.set(vh_t('vue_historique_text_1681').format(v0=bilan.get()))
        copy_hint.set(vh_t("history_copy_done").format(day=jour_selectionne.get()))


    def copier_resume_historique():
        nom_plante = plante[1] if plante else vh_t('plant')
        lignes = [
            vh_t('vue_historique_text_1703').format(v0=nom_plante),
            vh_t('vue_historique_text_1688').format(v0=periode.get()),
            vh_t('vue_historique_text_1689').format(v0=nom_serie_affiche(serie.get())),
            "",
            vh_t('vue_historique_text_1691'),
            vh_t('vue_historique_text_1692').format(v0=resume_vars['dernier'].get()),
            vh_t('vue_historique_text_1709').format(v0=resume_vars['moyenne'].get()),
            vh_t('vue_historique_text_1710_more').format(v0=resume_vars['minimum'].get()),
            vh_t('vue_historique_text_1711').format(v0=resume_vars['maximum'].get()),
            vh_t('vue_historique_text_1712_more').format(v0=resume_vars['tendance'].get()),
            "",
            jour_resume_var.get(),
            qualite_var.get(),
            lecture_var.get(),
            vh_t('vue_historique_text_1717').format(v0=bilan.get()),
        ]

        selection = table.selection()
        if selection:
            valeurs = table.item(selection[0], "values")
            if valeurs:
                lignes.extend([
                    "",
                    vh_t('vue_historique_text_1710'),
                    vh_t('vue_historique_text_1727').format(v0=valeurs[0]),
                    vh_t('vue_historique_text_1712').format(v0=valeurs[1]),
                    vh_t('interface_text_5921').format(v0=valeurs[2]),
                    vh_t('vue_historique_text_1714').format(v0=valeurs[3]),
                    vh_t('vue_historique_text_1715').format(v0=valeurs[4]),
                ])

        fenetre.clipboard_clear()
        fenetre.clipboard_append("\n".join(lignes).strip())
        bilan.set(vh_t('vue_historique_text_1720').format(v0=bilan.get()))


    def actualiser(event=None):
        nonlocal points, mesures_courantes, arrosages_courants, expositions_courantes, jours_par_libelle, light_breaks

        selection_date = None
        index_selection = repere_graphique.get("index")
        if isinstance(index_selection, int) and 0 <= index_selection < len(points):
            selection_date = points[index_selection][0]
        selection_ids = [table.item(item, "values")[-1] for item in table.selection()]
        position_table = table.yview()
        try:
            mesures = database.get_mesures(plante_id=plante_id, limite=-1)
        except Exception:
            bilan.set(vh_t('vue_historique_text_1729'))
            fraicheur.set(vh_t("history_refresh_failed"))
            return

        from contextlib import closing
        from services.light_quality import configured_sensors, mask_light, mask_corrupted_soil
        light_policy_unavailable=False
        try:
            with closing(database.get_connection()) as connection:
                light_sensor_ids=configured_sensors(connection,plante_id)
        except Exception:
            light_sensor_ids=set();light_policy_unavailable=True
        try:
            arrosages = database.get_arrosages_plante(plante_id, limite=200)
        except Exception:
            fraicheur.set(vh_t("history_refresh_failed"))
            return

        try:
            evenements = database.get_journal_plante(plante_id, limite=500)
        except Exception:
            fraicheur.set(vh_t("history_refresh_failed"))
            return
        expositions = construire_expositions_balcon(evenements)

        dates_importees=[d for row in mesures if (d:=vers_local_naif(row[1])) is not None]
        dernier_import=max(dates_importees) if dates_importees else None
        jours_disponibles = jours_disponibles_mesures(mesures)
        jours_par_libelle = {libelle_jour(jour): jour for jour in jours_disponibles}
        libelles_jours = tuple(jours_par_libelle.keys())
        choix_jour.configure(values=libelles_jours)

        if periode.get() == vh_t("period_day"):
            if libelles_jours and (not jour_selectionne.get() or (host is None and jour_selectionne.get() not in jours_par_libelle)):
                jour_selectionne.set(libelles_jours[0])
            if not jour_resume_label.winfo_ismapped():
                jour_resume_label.pack(fill="x", padx=24, pady=(0, 8), ipady=8, before=qualite_label)
            choix_jour.configure(state="readonly" if libelles_jours else "disabled")
            jour = jours_par_libelle.get(jour_selectionne.get())
            if jour:
                mesures = filtrer_mesures_jour(mesures, jour)
                arrosages = filtrer_arrosages_jour(arrosages, jour)
                expositions = filtrer_expositions_jour(expositions, jour)
                soil_masked,_=mask_corrupted_soil(mesures)
                light_masked,_=mask_light(soil_masked,light_sensor_ids)
                if light_policy_unavailable:light_masked=[tuple(list(row[:4])+[None]+list(row[5:])) for row in mesures]
                texte_jour = resume_moyennes_jour(light_masked, jour, arrosages)
                texte_exposition_jour = resume_expositions_jour(light_masked, expositions)
                jour_resume_var.set(texte_jour)
                bilan_jour_courant["texte"] = texte_jour
                bilan_jour_courant["expositions"] = texte_exposition_jour
                bilan_jour_courant["jour"] = libelle_jour(jour)
                jour_resume_label.configure(fg=couleurs["TEXT"])
            else:
                mesures = []
                arrosages = []
                expositions = []
                jour_resume_var.set(vh_t('vue_historique_text_1770'))
                bilan_jour_courant["texte"] = ""
                bilan_jour_courant["expositions"] = ""
                bilan_jour_courant["jour"] = ""
                jour_resume_label.configure(fg=couleurs["SECONDARY"])
        else:
            choix_jour.configure(state="readonly" if libelles_jours else "disabled")
            bilan_jour_courant["texte"] = ""
            bilan_jour_courant["jour"] = ""
            jour_resume_label.pack_forget()

        jours = {vh_t("period_24h"): 1, vh_t("period_7d"): 7}.get(periode.get())

        if jours:
            maintenant = maintenant_local().replace(tzinfo=None)
            limite = maintenant - timedelta(days=jours)
            filtre = []
            for mesure in mesures:
                date = date_locale_depuis_iso(mesure[1])
                if date and limite <= date <= maintenant:
                    filtre.append(mesure)
            mesures = filtre

            arrosages_filtres = []
            for arrosage in arrosages:
                date = date_locale_depuis_iso(arrosage[2])
                if date and limite <= date <= maintenant:
                    arrosages_filtres.append(arrosage)
            arrosages = arrosages_filtres
            expositions = filtrer_expositions_periode(expositions, limite, maintenant)

        arrosages_courants = list(arrosages)
        expositions_courantes = list(expositions)

        # Hide implausible light values in the usual table without discarding
        # the other fields or changing the original rows in the database.
        # The separate opt-in zero policy still leaves zeroes visible here.
        mesures_courantes, _ = mask_corrupted_soil(mesures)
        mesures_courantes, _ = mask_light(mesures_courantes, set())
        if tri_table["colonne"]:
            afficher_mesures_table(
                sorted(
                    mesures_courantes,
                    key=lambda mesure: valeur_tri_mesure(mesure, tri_table["colonne"]),
                    reverse=True
                ),
                tri_table["colonne"]
            )
        else:
            afficher_mesures_table(mesures_courantes)

        mesures_soil, soil_suspect_ids = mask_corrupted_soil(mesures)
        mesures_stats, mesures_suspectes_ids = filtrer_mesures_pour_serie(mesures_soil, serie.get())
        if serie.get() in ('Humidité', 'Conductivité'):
            mesures_suspectes_ids = set(mesures_suspectes_ids) | set(soil_suspect_ids)
        light_breaks=[]
        if serie.get()=='Lumière':
            from services.light_quality import split_light
            mesures_stats,light_suspects=split_light(mesures_stats,light_sensor_ids)
            if light_policy_unavailable:mesures_stats=[]
            mesures_suspectes_ids={row[0] for row in light_suspects} | set(soil_suspect_ids)
            light_breaks=[d for row in mesures if row[0] in mesures_suspectes_ids if (d:=vers_local_naif(row[1])) is not None]
        points = extraire_points(mesures_stats, serie.get())
        if selection_date is not None:
            repere_graphique["index"] = next((i for i, point in enumerate(points) if point[0] == selection_date), None)
        elif repere_graphique.get("index") is not None and repere_graphique["index"] >= len(points):
            repere_graphique["index"] = None
        for item in table.get_children():
            if table.item(item, "values")[-1] in selection_ids:
                table.selection_add(item)
        if position_table:
            table.yview_moveto(position_table[0])
        dates = [date for row in mesures for date in [vers_local_naif(row[1])] if date is not None]
        fraicheur.set(vh_t("history_freshness").format(
            refreshed=maintenant_local().strftime("%d/%m/%Y %H:%M:%S"),
            latest=max(dates).strftime("%d/%m/%Y %H:%M") if dates else vh_t("history_no_measure_period")))
        if dernier_import:
            anciennete=(maintenant_local().replace(tzinfo=None)-dernier_import).total_seconds()
            if anciennete>7200:
                fraicheur.set(fraicheur.get()+'\n'+vh_t('history_import_old').format(date=dernier_import.strftime('%d/%m/%Y %H:%M')))
        config = SERIES[serie.get()]

        if serie.get() == 'Lumière':
            from light_window_ui import CONFIG as lighting_config
            from light_schedule import load, selected_window_summary, recent_light_comparison
            settings=load(lighting_config,plante_id)
            light_points=[{'at':r[1],'lux':r[4]} for r in mesures_stats]
            recent=recent_light_comparison(light_points,settings)
            if recent['end'] is not None:
                from zoneinfo import ZoneInfo
                local=ZoneInfo('Europe/Paris')
                fmt=lambda dt:dt.astimezone(local).strftime('%d/%m %H:%M')
                whole=(formater_nombre(recent['mean'])+' lux') if recent['mean'] is not None else vh_t('lighting_window_insufficient')
                window=recent['window']
                wmean=(formater_nombre(window['mean'])+' lux') if window and window['mean'] is not None else vh_t('lighting_window_insufficient')
                text=vh_t('lighting_recent_compare').format(start=fmt(recent['start']),end=fmt(recent['end']),whole=whole,count=recent['count'],hours=window['hours'] if window else '—',window=wmean,window_count=window['count'] if window else 0)
                if settings:
                    result=selected_window_summary(light_points,settings)
                    value=(formater_nombre(result['mean'])+' lux') if result['mean'] is not None else vh_t('lighting_window_insufficient')
                    text+='\n'+vh_t('lighting_window_average').format(value=value,hours=result['hours'],count=result['count'])
                schedule_value.set(text);schedule_card.grid()
            else:schedule_card.grid_remove()
        else:schedule_card.grid_remove()
        analyse = analyser_points(points, serie.get())
        if points:
            valeurs = [valeur for _, valeur in points]
            resume_vars["dernier"].set(f"{formater_nombre(points[-1][1])} {config['unite']}")
            resume_vars["moyenne"].set(f"{formater_nombre(sum(valeurs) / len(valeurs))} {config['unite']}")
            resume_vars["minimum"].set(f"{formater_nombre(min(valeurs))} {config['unite']}")
            resume_vars["maximum"].set(f"{formater_nombre(max(valeurs))} {config['unite']}")
            resume_vars["tendance"].set(analyse["tendance"])
        else:
            for variable in resume_vars.values():
                variable.set("—")

        qualite_texte, qualite_couleur = analyser_qualite_donnees(mesures, periode.get())
        if light_policy_unavailable and serie.get()=='Lumière':
            qualite_texte += ' · '+vh_t('light_zero_policy_unavailable')
            qualite_couleur='ORANGE'
        if mesures_suspectes_ids:
            qualite_texte += (
                vh_t('light_zero_excluded' if serie.get()=='Lumière' else 'soil_suspect_excluded').format(v0=len(mesures_suspectes_ids))
            )
            qualite_couleur = "ORANGE"
        qualite_var.set(qualite_texte)
        qualite_label.configure(fg=couleurs.get(qualite_couleur, couleurs["SECONDARY"]))

        lecture_var.set(analyse["lecture"])
        lecture_label.configure(fg=couleurs.get(analyse["couleur"], couleurs["TEXT"]))
        suffixe_arrosage = vh_t('vue_historique_text_1847').format(v0=len(arrosages_courants)) if arrosages_courants else ""
        suffixe_exposition = vh_t('vue_historique_text_1863').format(v0=len(expositions_courantes)) if expositions_courantes else ""
        if periode.get() == vh_t("period_day"):
            if outils_post_arrosage.winfo_ismapped():
                outils_post_arrosage.pack_forget()
        else:
            if not outils_post_arrosage.winfo_ismapped():
                outils_post_arrosage.pack(fill="x", padx=24, pady=(0, 8), before=cadre)

        if tri_table["colonne"]:
            bilan.set(vh_t('vue_historique_text_1857').format(v0=len(mesures), v1=suffixe_arrosage, v2=suffixe_exposition, v3=libelle_tri(tri_table['colonne'])))
        else:
            bilan.set(vh_t('vue_historique_text_1859').format(v0=len(mesures), v1=suffixe_arrosage, v2=suffixe_exposition))
        ready = periode.get() == vh_t('period_day') and bool(bilan_jour_courant.get('texte'))
        copy_button.configure(state='normal' if ready else 'disabled')
        copy_hint.set(vh_t('history_copy_target').format(day=jour_selectionne.get()) if ready else vh_t('history_copy_choose'))
        dessiner()

    for index, (texte, repere) in enumerate((
            (vh_t("history_marker_max"), "max"),
            (vh_t("history_marker_min"), "min"),
            (vh_t("history_marker_average"), "moyenne"),
            (vh_t("history_marker_latest"), "derniere"))):
        ttk.Button(
            boutons_reperes,
            text=texte,
            command=lambda r=repere: selectionner_repere(r)
        ).grid(row=0, column=index, sticky="w", padx=(0, 6), pady=2)
        boutons_reperes.columnconfigure(index, weight=0)

    try:
        reperes_analyse = database.get_reperes_analyse_actifs()
    except Exception:
        reperes_analyse = []

    boutons_arrosage = tk.Frame(outils_post_arrosage, bg=couleurs["BG"])
    boutons_arrosage.pack(fill="x")
    for index, repere in enumerate(r for r in reperes_analyse if r[3] == "apres_arrosage"):
        boutons_arrosage.columnconfigure(index % 2, weight=1)
        ttk.Button(boutons_arrosage, text=repere[2],
                   command=lambda r=repere: selectionner_apres_arrosage(r)).grid(
            row=index // 2, column=index % 2, sticky="ew", padx=(0, 6), pady=2)

    def action_button(parent, key, command, *, prominent=False):
        from ui_palette import readable_text
        background = couleurs['GREEN'] if prominent else couleurs['CARD']
        foreground = readable_text(background) if prominent else couleurs['TEXT']
        button = tk.Button(parent, text=vh_t(key), command=command,
                           bg=background, fg=foreground, activebackground=couleurs['LIGHT_BLUE'],
                           activeforeground=couleurs['TEXT'], relief='solid', borderwidth=1,
                           padx=10, pady=5, highlightthickness=2,
                           highlightbackground=couleurs['BG'], highlightcolor=couleurs['BLUE'])
        return button

    copy_actions = tk.Frame(barre, bg=couleurs['BG'])
    copy_actions.grid(row=1, column=0, columnspan=4, sticky='ew', pady=(8,0))
    copy_button = action_button(copy_actions, 'copy_day', copier_journee)
    copy_button.pack(side='left')
    copy_hint = tk.StringVar(value=vh_t('history_copy_choose'))
    copy_label = tk.Label(copy_actions, textvariable=copy_hint, bg=couleurs['BG'], fg=couleurs['TEXT'], justify='left', anchor='w')
    copy_label.pack(side='left', fill='x', expand=True, padx=10)
    copy_label.bind('<Configure>', lambda event:copy_label.configure(wraplength=max(120,event.width-8)))

    actions = (
        ('refresh_plain', lambda: actualiser()),
        ('copy_summary', copier_resume_historique),
        ('compare_days', ouvrir_comparaison_jours),
        *([] if test_mode else [('cycles', ouvrir_cycles_arrosage)]),
        ('normal_order', remettre_ordre_normal),
    )
    tools = tk.Frame(pied, bg=couleurs['BG']);tools.pack(fill='x')
    for key, command in actions:
        action_button(tools, key, command).pack(side='left')
    from ui_action_flow import reflow_actions
    reflow_actions(tools)
    followup = tk.Frame(pied, bg=couleurs['BG']);followup.pack(fill='x',pady=(5,0))
    def completer_observation_arrosage():
        from watering_observations import open_editor
        open_editor(fenetre, plante_id, couleurs, on_saved=actualiser)
    if not test_mode:
        action_button(followup, 'watering_observation_edit', completer_observation_arrosage, prominent=True).pack(side='left')
    action_button(followup, 'lighting_close', on_close or fenetre.destroy).pack(side='left')
    reflow_actions(followup)

    def selectionner_periode(_event=None):
        if periode.get() == vh_t("period_day"):
            if host is None: serie.set("Lumière")
            if not jour_selectionne.get():
                try:
                    mesures = database.get_mesures(plante_id=plante_id, limite=-1)
                    jours = jours_disponibles_mesures(mesures)
                    if jours:
                        jour_selectionne.set(libelle_jour(jours[0]))
                except Exception:
                    pass
        actualiser()

    def selectionner_jour(_event=None):
        if jour_selectionne.get():
            periode.set(vh_t("period_day"))
            if host is None: serie.set("Lumière")
        actualiser()

    choix_periode.bind("<<ComboboxSelected>>", selectionner_periode)
    choix_jour.bind("<<ComboboxSelected>>", selectionner_jour)
    choix_serie.bind("<<ComboboxSelected>>", actualiser)
    canvas.bind("<Configure>", dessiner)
    canvas.bind("<Button-1>", lambda event: selectionner_point_graphique_depuis_x(event.x))
    canvas.bind("<B1-Motion>", lambda event: selectionner_point_graphique_depuis_x(event.x))
    def donnees_importees(event=None):
        if fenetre.winfo_exists():
            actualiser()
    fenetre.bind("<<GruterraDataChanged>>", donnees_importees, add="+")
    actualiser()
    from meteo_nappes import harmoniser
    def harmoniser_controles(widget):
        if isinstance(widget, (ttk.Treeview, ttk.Combobox)):
            harmoniser(widget, couleurs)
        if isinstance(widget, ttk.Treeview):
            from tkinter.font import Font
            style = ttk.Style(widget)
            heading_font = Font(font=style.lookup(widget.cget("style") + ".Heading", "font") or "TkHeadingFont")
            for column in widget.cget("columns"):
                title = widget.heading(column, "text")
                if title:
                    minimum = max(widget.column(column, "minwidth"), heading_font.measure(title) + 22)
                    widget.column(column, minwidth=minimum, width=max(minimum, widget.column(column, "width")))
        for child in widget.winfo_children():
            harmoniser_controles(child)
    harmoniser_controles(contenu)

    if overview:
        # Reuse the exact history renderer, including gaps and event markers.
        retained = {barre, resume_frame, qualite_label, lecture_label, canvas, freshness_label,
                    echelle, etiquette_lecture, bouton_evenements, cadre_evenements}
        history_children = tuple(contenu.winfo_children())
        def compact():
            for child in history_children:
                if child not in retained: child.pack_forget()
            pied.pack_forget()
        compact()
        for selector in (choix_periode, choix_jour, choix_serie):
            selector.bind("<<ComboboxSelected>>", lambda event: fenetre.after_idle(compact), add="+")
        canvas.configure(height=280)
        canvas.pack_configure(fill='x', expand=False, pady=4)
        fenetre.overview_body = contenu
        fenetre.overview_graph = canvas
        fenetre.overview_filters = barre
        fenetre.bind('<<GruterraDataChanged>>', lambda event: fenetre.after_idle(compact), add='+')

    def apply_palette(new):
        couleurs.update(graph_palette(new))
        echelle.configure(bg=couleurs["BG"], fg=couleurs["TEXT"], activebackground=couleurs["BG"],
                          activeforeground=couleurs["TEXT"], selectcolor=couleurs["CARD"])
        etiquette_lecture.configure(bg=couleurs["CARD"], fg=couleurs["TEXT"])
        bouton_evenements.configure(bg=couleurs["BG"], fg=couleurs["BLUE"],
                                    activebackground=couleurs["CARD"], activeforeground=couleurs["TEXT"])
        cadre_evenements.configure(bg=couleurs["BG"])
        liste_evenements.configure(bg=couleurs["CARD"], fg=couleurs["TEXT"])
        liste_evenements.tag_configure("active_event", background=couleurs["BLUE"], foreground=couleurs["BG"])
        actualiser()
    fenetre._gruterra_apply_palette=apply_palette

    return fenetre
