import os
import support_diagnostic
support_diagnostic.ensure_initialized()
import json
from instance_botaneo import exiger_instance_unique
exiger_instance_unique(graphique=True)

import tkinter as tk
from tkinter import ttk, messagebox
import ajout_capteur
from meteo_cache import CacheMeteo, recuperer_sources
from botaneo_dates import vers_local_naif
from services.alertes_temps import minutes_depuis, jours_avant, etat_prevision, trier_alertes
from datetime import datetime, timedelta
import threading
import json
import subprocess
import sys
from pathlib import Path

import database
from evolutions_lumiere import lire_evolutions
import mini_base_plantes
from capteur_infos import lire_infos, resume_infos, details_infos
from botaneo_config import LOCAL_CONFIG, lire_json, ecrire_json, normaliser_station_favorite, diagnostiquer_config_netatmo, creer_config_netatmo_exemple
from ui_preferences import charger_theme_sombre, sauvegarder_theme_sombre, charger_langue_interface, sauvegarder_langue_interface
from vue_historique import ouvrir_historique
import sync_miflora
import raspberry_sync
import botaneo_email
import botaneo_update
import sauvegarde_utilisateur
from capteurs import netatmo
import previsions_meteo
from suivi_raspberry_ui import SuiviRaspberry
from i18n import traduire, normaliser_langue
from botaneo_config import CONFIG_DIR, DATA_DIR

# ============================================================
# CONFIGURATION
# ============================================================

APP_VERSION = botaneo_update.lire_version_locale(Path(__file__).resolve().parent.parent)

root = tk.Tk()
support_diagnostic.attach_tk(root)
support_diagnostic.emit("ui_created", "ui")

root.title("Gruterra")
root.geometry("1100x850")
root.minsize(900, 650)

BG = "#E4EAE1"
CARD = "#F0F3EB"
TEXT = "#223228"
SECONDARY = "#526458"
GREEN = "#356644"
LIGHT_GREEN = "#DBE7DA"
ORANGE = "#8D571A"
LIGHT_ORANGE = "#F0E7D6"
RED = "#B94A48"
LIGHT_RED = "#F8E1E0"
BORDER = "#BACABC"
BLUE = "#315E83"
LIGHT_BLUE = "#DDE7ED"

from ui_palette import THEME_CLAIR, THEME_SOMBRE

theme_sombre_actif = charger_theme_sombre()
langue_interface = normaliser_langue(charger_langue_interface())
globals().update(THEME_SOMBRE if theme_sombre_actif else THEME_CLAIR)

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
LOGO_PATH = ASSETS_DIR / "botaneo_logo.png"
LOGO_HEADER_PATH = ASSETS_DIR / "botaneo_logo_header.png"
logo_image = None
root.configure(bg=BG)


def t(cle):
    return traduire(cle, langue_interface)


FILTER_CHOICES = {"Toutes": "filter_all", "Avec capteur": "filter_with_sensor", "Sans capteur": "filter_without_sensor"}

def nom_filtre_affiche(valeur):
    return t(FILTER_CHOICES[valeur]) if valeur in FILTER_CHOICES else valeur

class FiltreLocaleVar(tk.StringVar):
    """Localise les choix fixes sans changer les identifiants des filtres."""
    def __init__(self, master=None, value=None, name=None):
        super().__init__(master, nom_filtre_affiche(value), name)
    def get(self):
        valeur = super().get()
        return next((cle for cle in FILTER_CHOICES if nom_filtre_affiche(cle) == valeur), valeur)
    def set(self, value):
        super().set(nom_filtre_affiche(value))


def texte_interface_utf8_sur(texte):
    """Prépare un texte Unicode pour Tkinter sans supprimer accents ni emojis valides."""

    if texte is None:
        return ""
    propre = str(texte).encode("utf-8", errors="replace").decode("utf-8", errors="replace")
    return propre.replace("\ufffd", "?")


# ============================================================
# VARIABLES
# ============================================================

status_var = tk.StringVar(value=t("system_active"))

sync_var = tk.StringVar(
    value=t("no_sync")
)

sync_detail_var = tk.StringVar(value="")
sync_progress_var = tk.StringVar(value="")
sync_detail_text = None


def texte_synchronisation_copiable():
    morceaux = [
        sync_var.get().strip(),
        sync_detail_var.get().strip(),
        sync_progress_var.get().strip(),
    ]
    return "\n".join(m for m in morceaux if m)


def copier_statut_synchronisation():
    texte = texte_synchronisation_copiable()
    root.clipboard_clear()
    root.clipboard_append(texte)
    status_var.set(t("sync_status_copied"))


def rafraichir_texte_synchronisation(*_):
    if sync_detail_text is None:
        return
    sync_detail_text.configure(state="normal")
    sync_detail_text.delete("1.0", "end")
    sync_detail_text.insert("1.0", texte_synchronisation_copiable())
    sync_detail_text.configure(state="disabled")


auto_sync_var = tk.StringVar(value=t('interface_text_157'))

netatmo_status_var = tk.StringVar(
    value=t('interface_text_160')
)

netatmo_date_var = tk.StringVar(
    value=""
)

content_frame = None
sync_frame = None
sync_button = None

netatmo_frame = None

netatmo_data = []
netatmo_public_data = []
prevision_2h_data = None
prevision_2h_error = None
netatmo_loading = False
auto_sync_config = {}
auto_sync_en_cours = False
import_historique_en_cours = False
derniere_operation_bluetooth = None
netatmo_preferences = {}
interface_layout_config = {}
alertes_config = {}
netatmo_sections_ouvertes = {
    "stations_proches": False,
    "equipements_prives": False,
    "favoris_details": False
}

filtre_zone_var = FiltreLocaleVar(value="Toutes")
filtre_piece_var = FiltreLocaleVar(value="Toutes")
filtre_capteur_var = FiltreLocaleVar(value="Toutes")
filtre_attention_var = FiltreLocaleVar(value="Toutes")

NETATMO_CACHE = (
    DATA_DIR
    / "netatmo_cache.json"
)

PREVISION_CACHE = (
    DATA_DIR
    / "prevision_2h_cache.json"
)

AUTO_SYNC_CONFIG = (
    CONFIG_DIR
    / "sync_auto.local.json"
)

NETATMO_UI_CONFIG = (
    CONFIG_DIR
    / "netatmo_ui.local.json"
)

INTERFACE_LAYOUT_CONFIG = (
    CONFIG_DIR
    / "interface_layout.local.json"
)

ALERTES_CONFIG = (
    CONFIG_DIR
    / "alertes.local.json"
)

HISTORIQUE_IMPORT_CONFIG = (
    CONFIG_DIR
    / "historique_import.local.json"
)


# ============================================================
# OUTILS
# ============================================================

def formater_date(date_heure):
    if not date_heure:
        return t('interface_text_244')

    try:
        dt = datetime.fromisoformat(date_heure)
        return dt.strftime(t("display_datetime_seconds"))

    except Exception:
        return str(date_heure)


meteo_etat = CacheMeteo(NETATMO_CACHE)


def charger_config_alertes():
    config = {
        "email_actif": False,
        "email_mode": "preview",
        "email_destinataire": "",
        "seuil_batterie": 50,
        "delai_min_jours": 1,
        "plantes_rappel_email": []
    }
    try:
        if ALERTES_CONFIG.exists():
            donnees = lire_json(ALERTES_CONFIG)
            if isinstance(donnees, dict):
                config.update(donnees)
    except RuntimeError:
        pass

    try:
        seuil = int(config.get("seuil_batterie", 50))
        config["seuil_batterie"] = min(max(seuil, 1), 100)
    except (TypeError, ValueError):
        config["seuil_batterie"] = 50

    try:
        delai = int(config.get("delai_min_jours", 1))
        config["delai_min_jours"] = max(delai, 1)
    except (TypeError, ValueError):
        config["delai_min_jours"] = 1

    plantes = config.get("plantes_rappel_email", [])
    if not isinstance(plantes, list):
        plantes = []
    config["plantes_rappel_email"] = sorted({int(pid) for pid in plantes if str(pid).isdigit()})
    config["email_actif"] = bool(config.get("email_actif", False))
    if config.get("email_mode") not in {"preview", "smtp", "outlook"}:
        config["email_mode"] = "preview"
    if not isinstance(config.get("email_destinataire"), str):
        config["email_destinataire"] = ""
    return config


def sauvegarder_config_alertes():
    try:
        ecrire_json(ALERTES_CONFIG, alertes_config)
        return True
    except (OSError, RuntimeError):
        return False


def etat_batterie_capteur(info):
    batterie = info.get("batterie")
    seuil = int(alertes_config.get("seuil_batterie", 50))

    if batterie is None:
        return t('interface_text_311'), SECONDARY, BG

    if batterie <= seuil:
        return t('interface_text_314').format(v0=batterie, v1=seuil), RED, LIGHT_RED

    if batterie <= min(seuil + 15, 100):
        return t('interface_text_317').format(v0=batterie, v1=seuil), ORANGE, LIGHT_ORANGE

    return t('interface_text_319').format(v0=batterie), GREEN, LIGHT_GREEN


def plante_avec_rappel_email(plante_id):
    return plante_id in set(alertes_config.get("plantes_rappel_email", []))


def charger_resultats_import_historique():
    try:
        data = lire_json(HISTORIQUE_IMPORT_CONFIG)
        if isinstance(data, dict):
            return data
    except RuntimeError:
        pass
    return {}


def sauvegarder_resultat_import_historique(capteur_id, resultat):
    data = charger_resultats_import_historique()
    resume = resultat.get("resume", {}) if isinstance(resultat, dict) else {}
    data[str(capteur_id)] = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "ok": bool(resultat.get("ok")) if isinstance(resultat, dict) else False,
        "message": resultat.get("message", "") if isinstance(resultat, dict) else "",
        "total_lues": resume.get("total_lues"),
        "ajoutees": resume.get("ajoutees"),
        "doublons": resume.get("doublons"),
        "history_count": resume.get("history_count")
    }
    try:
        ecrire_json(HISTORIQUE_IMPORT_CONFIG, data)
    except RuntimeError:
        pass


def dernier_resultat_import_historique(capteur_id):
    return charger_resultats_import_historique().get(str(capteur_id))


def texte_dernier_import_historique(capteur_id):
    dernier = dernier_resultat_import_historique(capteur_id)
    if not dernier:
        return t('interface_text_361')

    date = formater_date(dernier.get("date"))
    if dernier.get("ok"):
        details = []
        if dernier.get("total_lues") is not None:
            details.append(t('interface_text_367').format(v0=dernier.get('total_lues')))
        if dernier.get("ajoutees") is not None:
            details.append(t('interface_text_369').format(v0=dernier.get('ajoutees')))
        if dernier.get("doublons") is not None:
            details.append(t('interface_text_371').format(v0=dernier.get('doublons')))
        suffixe = " · ".join(details) if details else dernier.get("message", t('interface_text_372'))
        return t('interface_text_373').format(v0=date, v1=suffixe)

    return t('interface_text_375').format(v0=date, v1=dernier.get('message', t('interface_text_375_more')))


def charger_layout_interface():
    config = {
        "meteo_en_haut": False,
        "vue_compacte_plantes": False,
        "plantes_sur_accueil": True
    }
    try:
        if INTERFACE_LAYOUT_CONFIG.exists():
            donnees = lire_json(INTERFACE_LAYOUT_CONFIG)
            if isinstance(donnees, dict):
                config.update(donnees)
    except RuntimeError:
        pass

    config["meteo_en_haut"] = bool(config.get("meteo_en_haut", False))
    config["vue_compacte_plantes"] = bool(config.get("vue_compacte_plantes", False))
    config["plantes_sur_accueil"] = bool(config.get("plantes_sur_accueil", True))
    return config


def sauvegarder_layout_interface():
    try:
        ecrire_json(INTERFACE_LAYOUT_CONFIG, interface_layout_config)
        return True
    except (OSError, RuntimeError):
        return False


def meteo_affichee_en_haut():
    return bool(interface_layout_config.get("meteo_en_haut", False))


def vue_compacte_plantes_active():
    return bool(interface_layout_config.get("vue_compacte_plantes", False))


def plantes_affichees_sur_accueil():
    return bool(interface_layout_config.get("plantes_sur_accueil", True))


def charger_config_sync_auto():
    """Charge la synchronisation automatique locale."""

    config = {
        "active": True,
        "heure": "18:00",
        "jours": [0, 1, 2, 3, 4, 5, 6],
        "derniere_date": None,
        "derniere_execution": None
    }

    try:
        if AUTO_SYNC_CONFIG.exists():
            donnees = lire_json(AUTO_SYNC_CONFIG)
            if isinstance(donnees, dict):
                config.update(donnees)
    except RuntimeError:
        pass

    if not isinstance(config.get("active"), bool):
        config["active"] = True

    if not isinstance(config.get("heure"), str) or len(config.get("heure", "")) != 5:
        config["heure"] = "18:00"

    jours = config.get("jours")
    if not isinstance(jours, list) or not all(isinstance(jour, int) and 0 <= jour <= 6 for jour in jours):
        config["jours"] = [0, 1, 2, 3, 4, 5, 6]
    else:
        config["jours"] = sorted(set(jours))

    return config


def sauvegarder_config_sync_auto():
    try:
        ecrire_json(AUTO_SYNC_CONFIG, auto_sync_config)
        return True
    except (OSError, RuntimeError):
        return False


def libelle_jours_sync_auto():
    jours = auto_sync_config.get("jours", [0, 1, 2, 3, 4, 5, 6])
    if sorted(jours) == [0, 1, 2, 3, 4, 5, 6]:
        return t('interface_text_463')
    if sorted(jours) == [0, 1, 2, 3, 4]:
        return t('interface_text_465')
    noms = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]
    return ", ".join(noms[jour] for jour in sorted(jours)) if jours else t('interface_text_467')


def libelle_sync_auto():
    heure = auto_sync_config.get("heure", "18:00")
    derniere = auto_sync_config.get("derniere_execution")
    jours = libelle_jours_sync_auto()
    aujourd_hui = datetime.now().strftime("%Y-%m-%d")
    faite_aujourdhui = auto_sync_config.get("derniere_date") == aujourd_hui

    if not auto_sync_config.get("active", True):
        return t('interface_text_478').format(v0=heure, v1=jours)

    if faite_aujourdhui and derniere:
        return t('interface_text_481').format(v0=heure, v1=datetime.fromisoformat(derniere).strftime('%H:%M'))

    return t('interface_text_483').format(v0=heure, v1=jours)


def actualiser_affichage_sync_auto():
    auto_sync_var.set(libelle_sync_auto())


def heure_sync_auto_atteinte(maintenant):
    heure = auto_sync_config.get("heure", "18:00")
    try:
        heure_cible, minute_cible = [int(partie) for partie in heure.split(":", 1)]
    except Exception:
        heure_cible, minute_cible = 18, 0

    return (
        maintenant.hour > heure_cible
        or (maintenant.hour == heure_cible and maintenant.minute >= minute_cible)
    )


def verifier_sync_auto():
    """Vérifie périodiquement si la synchronisation automatique doit partir."""

    if auto_sync_config.get("active", True):
        maintenant = datetime.now()
        date_jour = maintenant.strftime("%Y-%m-%d")

        jours_autorises = auto_sync_config.get("jours", [0, 1, 2, 3, 4, 5, 6])
        jour_autorise = maintenant.weekday() in jours_autorises
        deja_faite = auto_sync_config.get("derniere_date") == date_jour
        sync_occupee = netatmo_loading or str(sync_button["state"]) == "disabled"

        if jour_autorise and heure_sync_auto_atteinte(maintenant) and not deja_faite and not sync_occupee:
            lancer_sync_auto()

    actualiser_affichage_sync_auto()
    root.after(60000, verifier_sync_auto)


def lancer_sync_auto():
    """Lance la synchro du jour en réutilisant le bouton existant."""

    global auto_sync_en_cours

    if auto_sync_en_cours:
        return

    if netatmo_loading or str(sync_button["state"]) == "disabled":
        return

    auto_sync_en_cours = True
    status_var.set(t("auto_sync_running"))
    synchroniser()


def appliquer_resultats_meteo(resultats):
    global netatmo_data, netatmo_public_data
    sauvegarde_ok = meteo_etat.appliquer(resultats, archiver_pluie=False)
    netatmo_data = meteo_etat.sources['privees']['data']
    netatmo_public_data = meteo_etat.sources['publiques']['data']
    actualiser_statut_meteo()
    if not sauvegarde_ok:
        netatmo_date_var.set(netatmo_date_var.get() + t('interface_text_545'))


def actualiser_statut_meteo():
    netatmo_status_var.set(
        t('interface_text_550').format(v0=len(netatmo_data), v1='s' if len(netatmo_data) != 1 else '', v2=len(netatmo_public_data), v3='s' if len(netatmo_public_data) != 1 else ''))
    netatmo_date_var.set(meteo_etat.libelle())


def appliquer_palette(palette):

    global BG, CARD, TEXT, SECONDARY
    global GREEN, LIGHT_GREEN, ORANGE, LIGHT_ORANGE
    global RED, LIGHT_RED, BORDER, BLUE, LIGHT_BLUE

    if 'root' in globals():
        from ui_palette import recolor_widgets
        old=getattr(root,'_gruterra_palette',{key:globals()[key] for key in THEME_CLAIR})
        recolor_widgets(root,old,palette)
        root._gruterra_palette=dict(palette)

    BG = palette["BG"]
    CARD = palette["CARD"]
    TEXT = palette["TEXT"]
    SECONDARY = palette["SECONDARY"]
    GREEN = palette["GREEN"]
    LIGHT_GREEN = palette["LIGHT_GREEN"]
    ORANGE = palette["ORANGE"]
    LIGHT_ORANGE = palette["LIGHT_ORANGE"]
    RED = palette["RED"]
    LIGHT_RED = palette["LIGHT_RED"]
    BORDER = palette["BORDER"]
    BLUE = palette["BLUE"]
    LIGHT_BLUE = palette["LIGHT_BLUE"]
    if 'root' in globals():
        def notify(widget):
            callback=getattr(widget,'_gruterra_apply_palette',None)
            if callback:callback(palette)
            for child in tuple(widget.winfo_children()):notify(child)
        notify(root)


def basculer_theme():

    global theme_sombre_actif

    theme_sombre_actif = not theme_sombre_actif

    if theme_sombre_actif:
        appliquer_palette(THEME_SOMBRE)
        theme_button.config(
            text=t("light_mode")
        )
    else:
        appliquer_palette(THEME_CLAIR)
        theme_button.config(
            text=t("dark_mode")
        )

    appliquer_theme_interface()
    actualiser_interface()
    if not sauvegarder_theme_sombre(theme_sombre_actif):
        status_var.set(t("theme_applied_unsaved"))


def configurer_widget(widget, **options):

    try:
        widget.config(**options)
    except Exception:
        pass


def appliquer_theme_interface():

    root.configure(bg=BG)

    for widget in (
        header,
        toolbar,
        main_scroll_container,
        canvas,
        content_frame,
        footer,
        netatmo_frame
    ):
        configurer_widget(widget, bg=BG)

    for bouton in (refresh_button, add_plant_button, add_sensor_button,
                   plants_view_button, settings_button, about_button,
                   health_button, maintenance_button, theme_button):
        configurer_widget(bouton, bg=CARD, fg=TEXT,
                          activebackground=LIGHT_GREEN, activeforeground=TEXT)
    from ui_palette import apply_settings_button
    apply_settings_button(settings_button,t('settings'),{'TEXT': TEXT})
    configurer_widget(auto_sync_label, bg=BG, fg=SECONDARY)
    more_button_home.update_more(t('toolbar_more'),[t('health'),t('maintenance'),t('about')],
                                {'CARD':CARD,'TEXT':TEXT,'LIGHT_GREEN':LIGHT_GREEN,'LIGHT_BLUE':LIGHT_BLUE})
    toolbar.refresh_toolbar()
    configurer_widget(header, bg=CARD, highlightbackground=BORDER)
    configurer_widget(footer, bg=CARD, highlightbackground=BORDER)
    configurer_widget(netatmo_frame, bg=CARD, highlightbackground=BORDER)
    configurer_widget(sync_frame, bg=LIGHT_BLUE, highlightbackground=BORDER)

    configurer_widget(
        sync_button,
        bg=GREEN,
        fg="white",
        activebackground=GREEN,
        activeforeground="white"
    )

    for widget in header.winfo_children():
        configurer_widget(widget, bg=CARD, fg=GREEN)

    for widget in footer.winfo_children():
        configurer_widget(widget, bg=CARD, fg=SECONDARY)

    for widget in sync_frame.winfo_children():
        configurer_widget(widget, bg=LIGHT_BLUE, fg=TEXT)


def age_mesure_minutes(date_heure):
    return minutes_depuis(date_heure)


def anciennete(date_heure):
    minutes_total = age_mesure_minutes(date_heure)
    if minutes_total is None:
        return t("age_no_data") if not date_heure else t("age_unknown")

    if minutes_total < 1:
        return t("age_less_than_minute")

    if minutes_total < 60:
        return (
            t("age_minutes").format(count=minutes_total)
        )

    heures = minutes_total // 60

    if heures < 24:
        return (
            t("age_hours").format(count=heures)
        )

    jours = heures // 24

    return (
        t("age_days").format(count=jours)
    )


def etat_fraicheur_mesure(date_heure):
    minutes = age_mesure_minutes(date_heure)
    texte_age = anciennete(date_heure)
    if minutes is None:
        return (t("fresh_date_unknown") if date_heure else t("fresh_no_measure")), SECONDARY, BG
    if minutes <= 90:
        return t("fresh_recent").format(age=texte_age), GREEN, LIGHT_GREEN
    if minutes <= 8 * 60:
        return t("fresh_watch").format(age=texte_age), ORANGE, LIGHT_ORANGE
    return t("fresh_old").format(age=texte_age), RED, LIGHT_RED

def obtenir_derniere_mesure(plante_id):

    mesures = database.get_mesures(
        plante_id=plante_id,
        limite=1
    )

    if not mesures:
        return None

    return mesures[0]


def obtenir_capteur_plante(plante_id):

    capteurs = database.get_capteurs()

    for capteur in capteurs:

        if capteur[3] == plante_id and capteur[8] == 1:
            return capteur

    return None


def obtenir_capteurs_plante(plante_id):

    return [
        capteur
        for capteur in database.get_capteurs()
        if capteur[3] == plante_id
    ]


def obtenir_derniere_synchronisation_capteur(capteur_id):

    mesures = database.get_mesures_capteur(
        capteur_id,
        limite=1
    )

    if not mesures:
        return None

    return mesures[0][1]


def derniere_session_arrosage_recente(plante_id, heures=48):
    try:
        session = database.get_derniere_session_arrosage(plante_id)
    except Exception:
        return None
    if not session:
        return None
    date_source = session.get("date_debut") if isinstance(session, dict) else None
    if not date_source and isinstance(session, dict):
        premier = session.get("premier")
        date_source = premier[2] if premier and len(premier) > 2 else None
    try:
        date_arrosage = date_source if isinstance(date_source, datetime) else datetime.fromisoformat(str(date_source))
    except (TypeError, ValueError):
        return None
    age_h = (datetime.now() - date_arrosage).total_seconds() / 3600
    if 0 <= age_h <= heures:
        return {"session": session, "date": date_arrosage, "age_h": age_h}
    return None


def determiner_etat_humidite(humidite, plante_id=None):

    if humidite is None:
        return (
            t("humidity_no_measure"),
            SECONDARY,
            BG
        )

    arrosage_recent = derniere_session_arrosage_recente(plante_id) if plante_id is not None else None

    if humidite < 20:
        if arrosage_recent:
            return (
                t("humidity_post_watering_low"),
                ORANGE,
                LIGHT_ORANGE
            )
        return (
            t("humidity_very_low"),
            RED,
            LIGHT_RED
        )

    if humidite < 30:
        if arrosage_recent:
            return (
                t("humidity_post_watering"),
                GREEN,
                LIGHT_GREEN
            )
        return (
            t("humidity_watch"),
            ORANGE,
            LIGHT_ORANGE
        )

    return (
        t("humidity_ok"),
        GREEN,
        LIGHT_GREEN
    )


def analyser_lumiere_24h(plante_id):
    """
    Analyse simple de la lumiere recue sur les dernieres 24 heures.
    """

    mesures = database.get_mesures(
        plante_id=plante_id,
        limite=200
    )

    try:
        from services.light_quality import mask_for_plant
        mesures,_=mask_for_plant(database,plante_id,mesures)
    except Exception:
        return {'etat':'inconnu','message':t('light_24_not_enough'),
                'detail':t('light_zero_policy_unavailable'),'couleur':SECONDARY,'fond':BG}
    limite = datetime.now() - timedelta(hours=24)
    luminosites = []

    for mesure in mesures:

        date_heure = mesure[1]
        luminosite = mesure[4]

        if luminosite is None:
            continue

        try:
            date_mesure = datetime.fromisoformat(date_heure)
        except Exception:
            continue

        if date_mesure >= limite:
            luminosites.append(float(luminosite))

    if not luminosites:
        return {
            "etat": "inconnu",
            "message": t("light_24_not_enough"),
            "detail": t("light_24_no_usable"),
            "couleur": SECONDARY,
            "fond": BG
        }

    moyenne = sum(luminosites) / len(luminosites)
    maximum = max(luminosites)
    mesures_utiles = sum(
        1
        for luminosite in luminosites
        if luminosite >= 1000
    )
    mesures_tres_lumineuses = sum(
        1
        for luminosite in luminosites
        if luminosite >= 10000
    )

    ratio_utile = mesures_utiles / len(luminosites)
    ratio_tres_lumineux = mesures_tres_lumineuses / len(luminosites)
    detail_base = (
        t("light_detail_base").format(average=moyenne, maximum=maximum, useful=mesures_utiles, total=len(luminosites))
    )
    pic_isole = maximum >= 10000 and moyenne < 500 and ratio_tres_lumineux < 0.20

    if maximum < 800 or moyenne < 250:
        message = t("light_24_low")
        detail = detail_base + t("light_advised")
        couleur = ORANGE
        fond = LIGHT_ORANGE

    elif pic_isole:
        message = t("light_isolated_peak")
        detail = (
            detail_base
            + t("light_isolated_peak_detail")
        )
        couleur = ORANGE
        fond = LIGHT_ORANGE

    elif ratio_utile < 0.25:
        message = t("light_watch")
        detail = (
            detail_base
            + t("light_watch_detail")
        )
        couleur = ORANGE
        fond = LIGHT_ORANGE

    else:
        message = t("light_ok_today")
        detail = detail_base.rstrip()
        couleur = GREEN
        fond = LIGHT_GREEN

    return {
        "etat": "analyse",
        "message": message,
        "detail": detail,
        "moyenne": moyenne,
        "maximum": maximum,
        "nombre_mesures": len(luminosites),
        "mesures_utiles": mesures_utiles,
        "ratio_utile": ratio_utile,
        "pic_isole": pic_isole,
        "couleur": couleur,
        "fond": fond
    }


def analyser_tendance_humidite(plante_id):
    """Analyse prudente de l'humidite, sans prediction si l'historique est trop court."""

    mesures = database.get_mesures(
        plante_id=plante_id,
        limite=80
    )
    from services.light_quality import mask_corrupted_soil
    mesures, _ = mask_corrupted_soil(mesures)

    points = []

    for mesure in mesures:
        date_heure = mesure[1]
        humidite = mesure[3]

        if humidite is None:
            continue

        try:
            points.append((datetime.fromisoformat(date_heure), float(humidite)))
        except Exception:
            continue

    if len(points) < 6:
        return {
            "etat": "insuffisant",
            "message": t("forecast_not_enough"),
            "detail": t("forecast_need_more"),
            "couleur": SECONDARY,
            "fond": BG
        }

    points = sorted(points, key=lambda item: item[0])
    debut_date, debut_humidite = points[0]
    fin_date, fin_humidite = points[-1]
    duree_jours = max((fin_date - debut_date).total_seconds() / 86400, 0)

    if duree_jours < 1:
        return {
            "etat": "insuffisant",
            "message": t("forecast_too_short"),
            "detail": t("forecast_need_one_day"),
            "couleur": SECONDARY,
            "fond": BG
        }

    tendance = (fin_humidite - debut_humidite) / duree_jours

    if tendance < -3 and fin_humidite < 35:
        message = t("humidity_dropping")
        detail = t("trend_watch_detail").format(trend=tendance)
        couleur = ORANGE
        fond = LIGHT_ORANGE
    elif tendance < -1:
        message = t("humidity_dropping_slow")
        detail = t("trend_no_urgency_detail").format(trend=tendance)
        couleur = SECONDARY
        fond = BG
    else:
        message = t("humidity_no_worrying_drop")
        detail = t("trend_prudent_detail").format(trend=tendance)
        couleur = GREEN
        fond = LIGHT_GREEN

    return {
        "etat": "analyse",
        "message": message,
        "detail": detail,
        "tendance": tendance,
        "couleur": couleur,
        "fond": fond
    }


def construire_decisions_plante(plante_id, mesure, analyse_lumiere):
    """Prépare les trois messages courts du tableau de bord plante."""

    if not mesure:
        return [
            (t("decision_todo_today"), t("decision_sync_first"), BLUE, LIGHT_BLUE),
            (t("decision_watch"), t("decision_no_usable_data"), SECONDARY, BG),
            (t("forecast_not_enough").split(":")[0], t("decision_not_enough_forecast"), SECONDARY, BG),
        ]

    humidite = mesure[3]
    temperature = mesure[2]
    actions = []
    surveillances = []

    arrosage_recent = derniere_session_arrosage_recente(plante_id)

    if humidite is None:
        surveillances.append(t("watch_soil_humidity_missing"))
    elif humidite < 20:
        if arrosage_recent:
            surveillances.append(t("watch_post_watering_low_zone"))
        else:
            actions.append(t("action_watering_probably_needed"))
    elif humidite < 30:
        if arrosage_recent:
            surveillances.append(t("watch_post_watering_no_urgency"))
        else:
            surveillances.append(t("watch_soil_low"))

    if temperature is not None and (temperature < 12 or temperature > 30):
        surveillances.append(t("watch_temperature"))

    if analyse_lumiere.get("couleur") == ORANGE:
        surveillances.append(t("watch_light_low"))

    tendance = analyser_tendance_humidite(plante_id)

    if actions:
        faire = ", ".join(actions).capitalize() + "."
        couleur_faire = RED if humidite is not None and humidite < 20 else ORANGE
        fond_faire = LIGHT_RED if couleur_faire == RED else LIGHT_ORANGE
    else:
        faire = t("decision_no_urgent_action")
        couleur_faire = GREEN
        fond_faire = LIGHT_GREEN

    if surveillances:
        surveiller = ", ".join(surveillances).capitalize() + "."
        couleur_surv = ORANGE
        fond_surv = LIGHT_ORANGE
    else:
        surveiller = t("decision_nothing_special")
        couleur_surv = GREEN
        fond_surv = LIGHT_GREEN

    return [
        (t("decision_todo_today"), faire, couleur_faire, fond_faire),
        (t("decision_watch"), surveiller, couleur_surv, fond_surv),
        (t("forecast_not_enough").split(":")[0], tendance["message"] + " · " + tendance["detail"], tendance["couleur"], tendance["fond"]),
    ]


def afficher_zone_decision(parent, plante_id, mesure, analyse_lumiere):
    """Affiche une synthèse simple avant les graphiques et mesures détaillées."""

    decisions = construire_decisions_plante(plante_id, mesure, analyse_lumiere)

    zone = tk.Frame(
        parent,
        bg=CARD
    )
    zone.pack(
        fill="x",
        padx=20,
        pady=(5, 10)
    )

    for titre, detail, couleur, fond in decisions:
        bloc = tk.Frame(
            zone,
            bg=fond,
            highlightbackground=BORDER,
            highlightthickness=1
        )
        bloc.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(0, 8)
        )

        tk.Label(
            bloc,
            text=titre,
            font=("Segoe UI", 9, "bold"),
            fg=couleur,
            bg=fond,
            anchor="w"
        ).pack(
            fill="x",
            padx=10,
            pady=(8, 0)
        )

        tk.Label(
            bloc,
            text=detail,
            font=("Segoe UI", 9),
            fg=TEXT,
            bg=fond,
            anchor="nw",
            justify="left",
            wraplength=260
        ).pack(
            fill="both",
            expand=True,
            padx=10,
            pady=(2, 8)
        )


    historique = tk.Frame(parent, bg=CARD)
    historique.pack(fill="x", padx=20, pady=(0, 10))
    tk.Label(historique, text=t("light_history_7d"),
             font=("Segoe UI", 10, "bold"), fg=TEXT, bg=CARD,
             anchor="w").pack(fill="x", padx=10, pady=(8, 4))
    try:
        evenements = lire_evolutions(database, plante_id)
        vide = t('interface_text_1131')
    except Exception:
        evenements = []
        vide = t('interface_text_1134')
    for evenement in evenements:
        couleur = GREEN if evenement["sens"] == "hausse" else ORANGE
        tk.Label(historique, text=evenement["titre"], fg=couleur, bg=CARD,
                 font=("Segoe UI", 9, "bold"), anchor="w",
                 justify="left", wraplength=780).pack(fill="x", padx=10, pady=(6, 0))
        tk.Label(historique, text=evenement["detail"], fg=TEXT, bg=CARD,
                 font=("Segoe UI", 9), anchor="w", justify="left",
                 wraplength=780).pack(fill="x", padx=10)
    note = (t('interface_text_1143')) if evenements else vide
    tk.Label(historique, text=note, fg=SECONDARY, bg=CARD,
             font=("Segoe UI", 9), anchor="w", justify="left",
             wraplength=780).pack(fill="x", padx=10, pady=(6, 8))


def afficher_besoins_plante(parent, plante_id):
    besoins = database.get_besoins_plante(plante_id)
    if not besoins:
        return

    (
        _plante_id,
        type_plante,
        lumiere,
        arrosage,
        humidite_sol,
        temperature,
        notes,
        _image_url
    ) = besoins

    lignes = []
    if type_plante:
        lignes.append(t('interface_text_1166').format(v0=type_plante))
    if lumiere:
        lignes.append(t('interface_text_1170').format(v0=lumiere))
    if arrosage:
        lignes.append(t('interface_text_1172').format(v0=arrosage))
    if humidite_sol:
        lignes.append(t('interface_text_1172_more').format(v0=humidite_sol))
    if temperature:
        lignes.append(t('interface_text_1176').format(v0=temperature))
    if notes:
        lignes.append(t('interface_text_1176_more').format(v0=notes))

    if not lignes:
        return

    bloc = tk.Frame(
        parent,
        bg=LIGHT_GREEN,
        highlightbackground=BORDER,
        highlightthickness=1
    )
    bloc.pack(
        fill="x",
        padx=20,
        pady=(5, 10)
    )

    tk.Label(
        bloc,
        text=t("basic_needs"),
        font=("Segoe UI", 10, "bold"),
        fg=GREEN,
        bg=LIGHT_GREEN,
        anchor="w"
    ).pack(
        fill="x",
        padx=12,
        pady=(8, 0)
    )

    tk.Label(
        bloc,
        text="\n".join(lignes),
        font=("Segoe UI", 9),
        fg=TEXT,
        bg=LIGHT_GREEN,
        anchor="w",
        justify="left",
        wraplength=900
    ).pack(
        fill="x",
        padx=12,
        pady=(3, 8)
    )


def formater_duree_heures(heures):
    try:
        heures = float(heures)
    except (TypeError, ValueError):
        return t("duration_unknown")
    if heures < 1:
        minutes = max(1, int(round(heures * 60)))
        return t("duration_minutes").format(count=minutes)
    if heures < 48:
        return t("duration_hours").format(count=heures)
    jours = heures / 24
    return t("duration_days").format(count=jours)


def formater_session_arrosage(session):
    """Libellé prudent d'une session logique, sans fusionner les lignes brutes."""
    if not session:
        return None
    total = session.get("quantite_totale_ml")
    total_txt = f"{total:g} ml" if total is not None else t("quantity_not_specified")
    apports = session.get("apports") or []
    if len(apports) <= 1:
        apport = apports[0] if apports else None
        type_eau = apport[8] if apport and len(apport) > 8 else None
        eau_txt = t("water_suffix").format(water=type_eau) if type_eau else ""
        return f"{total_txt}{eau_txt}"
    details = []
    for apport in apports:
        try:
            heure = datetime.fromisoformat(apport[2]).strftime("%H:%M")
        except (TypeError, ValueError):
            heure = t("unknown_time")
        quantite = apport[3]
        quantite_txt = f"{quantite:g} ml" if quantite is not None else t("quantity_not_specified")
        details.append(t("watering_amount_at_time").format(amount=quantite_txt, time=heure))
    return t("watering_session_details").format(total=total_txt, details=" + ".join(details))


def date_debut_session_iso(session):
    if not session:
        return None
    date = session.get("date_debut")
    if hasattr(date, "isoformat"):
        return date.isoformat(timespec="seconds")
    return None


def analyser_cycle_arrosage(plante_id):
    sessions = database.get_sessions_arrosage_plante(plante_id, limite=50)
    session_arrosage = sessions[0] if sessions else None
    dernier = session_arrosage.get("premier") if session_arrosage else database.get_dernier_arrosage(plante_id)
    date_session_iso = date_debut_session_iso(session_arrosage) if session_arrosage else (dernier[2] if dernier else None)
    if not dernier or not date_session_iso:
        return None
    try:
        date_arrosage = datetime.fromisoformat(date_session_iso)
    except (TypeError, ValueError):
        return None

    date_arrosage_suivant = None
    if len(sessions) >= 2:
        date_arrosage_suivant = sessions[1].get("date_debut")

    mesures = database.get_mesures(plante_id=plante_id, limite=-1)
    from services.light_quality import mask_corrupted_soil
    mesures, _ = mask_corrupted_soil(mesures)
    points_avant = []
    points_apres = []
    for mesure in mesures:
        date_mesure = _date_locale_depuis_mesure(mesure[1])
        if not date_mesure or mesure[3] is None:
            continue
        try:
            humidite = float(mesure[3])
        except (TypeError, ValueError):
            continue
        if date_mesure < date_arrosage:
            points_avant.append((date_mesure, humidite))
        elif date_arrosage_suivant is None or date_mesure < date_arrosage_suivant:
            points_apres.append((date_mesure, humidite))

    points_avant.sort(key=lambda item: item[0])
    points_apres.sort(key=lambda item: item[0])
    if not points_apres:
        return None

    avant = points_avant[-1] if points_avant else None
    premiere = points_apres[0]
    pic = max(points_apres, key=lambda item: item[1])
    derniere = points_apres[-1]
    duree_suivi_h = max((derniere[0] - date_arrosage).total_seconds() / 3600, 0)
    vitesse_baisse = None
    if derniere[0] > pic[0] and derniere[1] < pic[1]:
        jours = max((derniere[0] - pic[0]).total_seconds() / 86400, 0.05)
        vitesse_baisse = (pic[1] - derniere[1]) / jours

    ecarts = [(b[0] - a[0]).total_seconds() / 3600 for a, b in zip(points_apres, points_apres[1:])]
    plus_grand_trou = max(ecarts) if ecarts else 0
    if plus_grand_trou > 6:
        qualite = t("data_quality_caution_gap").format(hours=f"{plus_grand_trou:.1f}")
    elif plus_grand_trou > 1.8:
        qualite = t("data_quality_ok_with_gaps").format(hours=f"{plus_grand_trou:.1f}")
    else:
        qualite = t("data_quality_good_available")

    session_txt = formater_session_arrosage(session_arrosage) if session_arrosage else None
    if session_txt:
        quantite_txt = session_txt
        eau_txt = ""
    else:
        quantite = dernier[3]
        quantite_txt = f"{quantite:g} ml" if quantite is not None else t("quantity_not_specified")
        type_eau = dernier[8] if len(dernier) > 8 else None
        eau_txt = f" · {type_eau}" if type_eau else ""
    contexte = dernier[7] if len(dernier) > 7 else None

    lignes = [
        t("watering_cycle_header").format(date=formater_date(date_session_iso), quantity=quantite_txt, water=eau_txt),
    ]
    if avant:
        ecart_avant = (date_arrosage - avant[0]).total_seconds() / 3600
        lignes.append(t("watering_cycle_before").format(value=f"{avant[1]:.0f}", delay=formater_duree_heures(ecart_avant)))
    else:
        lignes.append(t("watering_cycle_before_missing"))
    lignes.append(t("watering_cycle_first_after").format(value=f"{premiere[1]:.0f}"))
    lignes.append(t("watering_cycle_peak").format(value=f"{pic[1]:.0f}"))
    lignes.append(t("watering_cycle_last").format(value=f"{derniere[1]:.0f}", duration=formater_duree_heures(duree_suivi_h)))
    if date_arrosage_suivant:
        lignes.append(t("watering_cycle_bounded").format(date=formater_date(date_arrosage_suivant.isoformat(timespec="seconds"))))
    if vitesse_baisse is not None:
        lignes.append(t("watering_cycle_drying_speed").format(speed=f"{vitesse_baisse:.1f}"))
    else:
        lignes.append(t("watering_cycle_drying_speed_missing"))
    lignes.append(t("data_quality_line").format(quality=qualite))
    lignes.append(t("watering_cycle_prudent_reading"))
    if contexte:
        lignes.append(t("context_noted").format(context=contexte))

    return {
        "titre": t("watering_cycle_title"),
        "resume": " ".join(lignes),
        "lignes": lignes,
        "qualite": qualite,
    }

def _resume_reperes_post_arrosage(points, date_arrosage, avant=None):
    """Repères distincts à partir de la fin d'une session d'arrosage."""
    par_date = {}
    for date_mesure, humidite in points:
        if date_mesure >= date_arrosage and isinstance(humidite, (int,float)) and 0 <= humidite <= 100:
            par_date.setdefault(date_mesure,set()).add(humidite)
    # Identical replays count once; contradictory values at one instant are
    # ambiguous and cannot be used as a checkpoint.
    points = sorted((d,next(iter(values))) for d,values in par_date.items() if len(values)==1)
    if not points:
        return t("post_watering_markers_waiting")

    utilises = set()
    def mesure_proche(minutes, tolerance_minutes):
        cible = date_arrosage + timedelta(minutes=minutes)
        candidates = []
        tolerance = timedelta(minutes=tolerance_minutes)
        for date_mesure, humidite in points:
            if date_mesure in utilises:
                continue
            ecart = abs(date_mesure - cible)
            if ecart <= tolerance:
                candidates.append((ecart, date_mesure, humidite))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        utilises.add(candidates[0][1])
        return candidates[0][1], candidates[0][2]

    morceaux = []
    for libelle, minutes, tolerance in (("10 min",10,5),("30 min",30,10),("1 h",60,15),("24 h",1440,240),("48 h",2880,480)):
        trouve = mesure_proche(minutes, tolerance)
        if trouve:
            morceaux.append(t("post_watering_marker_value_at").format(label=libelle, value=f"{trouve[1]:.0f}", date=trouve[0].strftime('%d/%m %H:%M')))
        else:
            morceaux.append(t("post_watering_marker_missing").format(label=libelle))

    if avant:
        premiere = points[0]
        comparaison = t("post_watering_before_after").format(before=f"{avant[1]:.0f}", after=f"{premiere[1]:.0f}")
    else:
        comparaison = t("post_watering_before_missing")
    return comparaison +  " " + t("post_watering_markers_prefix") + " "  + " · ".join(morceaux) + "."


def analyser_apres_arrosage(plante_id):
    """Analyse prudente des mesures qui suivent le dernier arrosage."""
    session_arrosage = database.get_derniere_session_arrosage(plante_id)
    dernier = session_arrosage.get("premier") if session_arrosage else database.get_dernier_arrosage(plante_id)
    date_session_iso = date_debut_session_iso(session_arrosage) if session_arrosage else (dernier[2] if dernier else None)
    if not dernier or not date_session_iso:
        return None

    try:
        date_arrosage = datetime.fromisoformat(date_session_iso)
    except (TypeError, ValueError):
        return None

    maintenant = datetime.now()
    heures_depuis = (maintenant - date_arrosage).total_seconds() / 3600
    if heures_depuis < 0 or heures_depuis > 10 * 24:
        return None

    # On utilise toutes les mesures disponibles depuis l'arrosage.
    # La limite historique de 200 créait un écart avec le résumé exporté,
    # qui comptait bien toutes les mesures depuis le dernier arrosage.
    mesures = database.get_mesures(plante_id=plante_id, limite=-1)
    from services.light_quality import mask_corrupted_soil
    mesures, _ = mask_corrupted_soil(mesures)
    points = []
    for mesure in mesures:
        date_heure = mesure[1]
        humidite = mesure[3]
        if humidite is None:
            continue
        try:
            date_mesure = datetime.fromisoformat(date_heure)
            if date_mesure.tzinfo:
                date_mesure = date_mesure.astimezone().replace(tzinfo=None)
        except (TypeError, ValueError):
            continue
        if date_arrosage <= date_mesure <= maintenant:
            try:
                points.append((date_mesure, float(humidite)))
            except (TypeError, ValueError):
                pass

    points = sorted(points, key=lambda item: item[0])
    derniere_avant = None
    for mesure in mesures:
        date_heure = mesure[1]
        humidite = mesure[3]
        if humidite is None:
            continue
        try:
            date_mesure = datetime.fromisoformat(date_heure)
            if date_mesure.tzinfo:
                date_mesure = date_mesure.astimezone().replace(tzinfo=None)
        except (TypeError, ValueError):
            continue
        if date_mesure < date_arrosage:
            if derniere_avant is None or date_mesure > derniere_avant[0]:
                try:
                    derniere_avant = (date_mesure, float(humidite))
                except (TypeError, ValueError):
                    pass
    date_fin_session = session_arrosage.get('date_fin') if session_arrosage else date_arrosage
    if not isinstance(date_fin_session, datetime):
        date_fin_session = date_arrosage
    if date_fin_session.tzinfo:
        date_fin_session = date_fin_session.astimezone().replace(tzinfo=None)
    reperes_post_arrosage = _resume_reperes_post_arrosage(points, date_fin_session, derniere_avant)
    arrosage_txt = formater_session_arrosage(session_arrosage) if session_arrosage else None
    if not arrosage_txt:
        quantite = dernier[3]
        quantite_txt = f"{quantite:g} ml" if quantite is not None else t("quantity_not_specified")
        type_eau = dernier[8] if len(dernier) > 8 else None
        eau_txt = t("water_suffix").format(water=type_eau) if type_eau else ""
        arrosage_txt = f"{quantite_txt}{eau_txt}"

    if not points:

        if derniere_avant:
            ecart_heures = (date_arrosage - derniere_avant[0]).total_seconds() / 3600
            resume = (
                t('post_watering_waiting_previous_summary').format(v0=derniere_avant[1], v1=ecart_heures)
            )
            detail = (
                t('post_watering_waiting_previous_detail').format(v0=formater_date(date_session_iso), v1=arrosage_txt, v2=derniere_avant[1], v3=ecart_heures, v4=reperes_post_arrosage)
            )
        else:
            resume = t('post_watering_status_3')
            detail = t('post_watering_waiting_detail').format(v0=formater_date(dernier[2]), v1=arrosage_txt, v2=reperes_post_arrosage)

        return {
            "niveau": "info",
            "titre": t('post_watering_status_4'),
            "detail": detail,
            "resume": resume,
            "couleur": BLUE,
            "fond": LIGHT_BLUE
        }

    derniere_date, derniere_humidite = points[-1]
    heures_depuis_derniere = (maintenant - derniere_date).total_seconds() / 3600
    duree_suivi = max((derniere_date - date_arrosage).total_seconds() / 3600, 0)
    resume_contexte = (
        t('post_watering_measurement_context').format(v0=len(points), v1=formater_duree_heures(duree_suivi), v2=anciennete(derniere_date.isoformat(timespec='seconds')))
    )

    if len(points) == 1 or heures_depuis < 12:
        return {
            "niveau": "info",
            "titre": t('post_watering_status_5'),
            "detail": t('post_watering_started_detail').format(v0=derniere_humidite, v1=resume_contexte, v2=reperes_post_arrosage),
            "resume": t('post_watering_status_6').format(v0=derniere_humidite, v1=reperes_post_arrosage),
            "couleur": BLUE,
            "fond": LIGHT_BLUE
        }

    premiere_humidite = points[0][1]
    variation = derniere_humidite - premiere_humidite
    duree_jours = max((points[-1][0] - points[0][0]).total_seconds() / 86400, 0.05)
    tendance_jour = variation / duree_jours

    if heures_depuis >= 72 and derniere_humidite >= 40:
        return {
            "niveau": "danger",
            "titre": t('post_watering_status_7'),
            "detail": t('post_watering_persistent_detail').format(v0=derniere_humidite, v1=formater_duree_heures(heures_depuis), v2=resume_contexte, v3=reperes_post_arrosage),
            "resume": t('post_watering_status_8').format(v0=derniere_humidite, v1=formater_duree_heures(heures_depuis), v2=reperes_post_arrosage),
            "couleur": RED,
            "fond": LIGHT_RED
        }

    if heures_depuis >= 48 and derniere_humidite >= 35 and tendance_jour > -3:
        return {
            "niveau": "attention",
            "titre": t('post_watering_status_9'),
            "detail": t('post_watering_slow_drying_detail').format(v0=derniere_humidite, v1=formater_duree_heures(heures_depuis), v2=tendance_jour, v3=resume_contexte, v4=reperes_post_arrosage),
            "resume": t('post_watering_status_10').format(v0=derniere_humidite, v1=tendance_jour, v2=reperes_post_arrosage),
            "couleur": ORANGE,
            "fond": LIGHT_ORANGE
        }

    # A fall below a fixed threshold is not a return to the pre-watering
    # baseline. Require a recent same-sensor baseline and sustained evidence.
    from services.suivi_arrosage_alertes import retour_durable
    sensors = {m[7] for m in mesures if len(m) > 7 and m[7] is not None
               and _date_locale_depuis_mesure(m[1]) is not None
               and date_arrosage - timedelta(hours=24) <= _date_locale_depuis_mesure(m[1]) <= maintenant}
    apres_session = [point for point in points if point[0] > date_fin_session]
    baseline_ok = derniere_avant and (date_arrosage - derniere_avant[0]).total_seconds() <= 24 * 3600
    values_by_time = {}
    for at, value in apres_session:
        values_by_time.setdefault(at, set()).add(value)
    conflicts = sum(len(values) > 1 for values in values_by_time.values())
    retour = retour_durable({'soil_before': derniere_avant if baseline_ok else None,
                             'peak': max(apres_session, key=lambda p: p[1]) if apres_session else None,
                             'soil_points': apres_session, 'conflicts': conflicts}, maintenant) if len(sensors) == 1 else {'state': 'insufficient'}
    if retour['state'] == 'sustained':
        return {
            "niveau": "ok",
            "titre": t('post_watering_status_11'),
            "detail": t('post_watering_initial_level_detail').format(v0=derniere_humidite, v1=resume_contexte, v2=reperes_post_arrosage),
            "resume": t('post_watering_status_12').format(v0=derniere_humidite, v1=reperes_post_arrosage),
            "couleur": GREEN,
            "fond": LIGHT_GREEN
        }

    return {
        "niveau": "info",
        "titre": t('post_watering_status_1'),
        "detail": t('post_watering_general_detail').format(v0=derniere_humidite, v1=tendance_jour, v2=resume_contexte, v3=reperes_post_arrosage),
        "resume": t('post_watering_status_2').format(v0=derniere_humidite, v1=tendance_jour, v2=reperes_post_arrosage),
        "couleur": BLUE,
        "fond": LIGHT_BLUE
    }



def afficher_resume_arrosage(parent, plante_id):
    session_arrosage = database.get_derniere_session_arrosage(plante_id)
    dernier = session_arrosage.get("dernier") if session_arrosage else database.get_dernier_arrosage(plante_id)
    rappel = database.get_rappel_arrosage_actif(plante_id)
    suivi = analyser_apres_arrosage(plante_id)
    cycle = analyser_cycle_arrosage(plante_id)

    if not dernier and not rappel and not suivi and not cycle:
        return

    lignes = []

    if dernier:
        if session_arrosage:
            session_txt = formater_session_arrosage(session_arrosage)
            date_txt = formater_date(date_debut_session_iso(session_arrosage))
            prefixe = t("last_watering_session") if session_arrosage.get("fractionnee") else t("last_watering")
            lignes.append(t("last_watering_line").format(prefix=prefixe, date=date_txt, details=session_txt))
        else:
            quantite = dernier[3]
            quantite_txt = f"{quantite:g} ml" if quantite is not None else t("quantity_not_specified")
            type_eau = dernier[8] if len(dernier) > 8 else None
            eau_txt = t("water_suffix").format(water=type_eau) if type_eau else ""
            lignes.append(t("last_watering_line").format(prefix=t("last_watering"), date=formater_date(dernier[2]), details=quantite_txt + eau_txt))

    if suivi:
        lignes.append(suivi["resume"])

    if cycle:
        lignes.append(cycle["resume"])

    if rappel:
        texte_rappel = t("reminder_planned").format(date=formater_date(rappel[9]))
        if plante_avec_rappel_email(plante_id):
            texte_rappel += t("email_planned_when_configured_suffix")
        lignes.append(texte_rappel)

    bloc = tk.Frame(parent, bg=LIGHT_BLUE, highlightbackground=BORDER, highlightthickness=1)
    bloc.pack(fill="x", padx=20, pady=(0, 10))

    tk.Label(
        bloc,
        text=t("watering"),
        font=("Segoe UI", 10, "bold"),
        fg=BLUE,
        bg=LIGHT_BLUE,
        anchor="w"
    ).pack(fill="x", padx=12, pady=(8, 0))

    tk.Label(
        bloc,
        text="\n".join(lignes),
        font=("Segoe UI", 9),
        fg=TEXT,
        bg=LIGHT_BLUE,
        anchor="w",
        justify="left"
    ).pack(fill="x", padx=12, pady=(3, 8))


def lancer_collecte_prioritaire(
    plante_id,
    reason="controle",
    libelle="contrôle",
    delai_ms=1000,
    demande_id=None,
    message_sans_capteur=t('interface_text_1623'),
    message_lancement=t('interface_text_1624')
):
    """Demande une collecte prioritaire au collecteur responsable du capteur."""

    def lancer():
        reservation = False
        try:
            if demande_id:
                from watering_schedule import claim
                if not claim(demande_id):
                    return
                reservation = True
            capteur = obtenir_capteur_plante(plante_id)
            if capteur is None:
                if demande_id:
                    try:
                        database.marquer_collecte_prioritaire_tentee(demande_id,statut='sans_capteur',commentaire=message_sans_capteur)
                    except Exception:
                        pass
                    from watering_schedule import release
                    release(plante_id)
                    reservation = False
                status_var.set(message_sans_capteur)
                return

            status_var.set(message_lancement)

            def arriere_plan():
                try:
                    resultat = sync_miflora.synchroniser_capteur_prioritaire_sync(
                        capteur[0],
                        reason=reason
                    )
                except Exception as erreur:
                    resultat = {
                        "ok": False,
                        "message": t('interface_text_1644').format(v0=erreur)
                    }

                def terminer():
                    message = resultat.get("message", t('interface_text_1648'))
                    collecteur = resultat.get("collecteur")
                    prefixe = "Raspberry" if collecteur == "raspberry" else "PC"
                    if demande_id:
                        try:
                            database.marquer_collecte_prioritaire_tentee(
                                demande_id,
                                statut="reussie" if resultat.get("ok") else "echec",
                                commentaire=message
                            )
                        except Exception:
                            pass
                        from watering_schedule import release
                        release(plante_id)
                    status_var.set(t('interface_text_1660').format(v0=libelle, v1=prefixe, v2=message))
                    actualiser_interface()

                try:
                    root.after(0, terminer)
                except Exception:
                    if demande_id:
                        from watering_schedule import release
                        release(plante_id)

            threading.Thread(target=arriere_plan, daemon=True).start()
        except Exception:
            if reservation:
                from watering_schedule import release
                release(plante_id)
            status_var.set(t('interface_text_1669').format(v0=libelle))

    root.after(delai_ms, lancer)


def lancer_collecte_prioritaire_apres_arrosage(plante_id, demande_id=None, delai_ms=1000):
    lancer_collecte_prioritaire(
        plante_id,
        reason="post_arrosage",
        libelle="post-arrosage",
        delai_ms=delai_ms,
        demande_id=demande_id,
        message_sans_capteur=t('interface_text_1681'),
        message_lancement=t('interface_text_1682')
    )



def verifier_collectes_arrosage():
    if os.environ.get('BOTANEO_DEMO') != '1':
        try:
            from watering_schedule import due_requests
            for request_id, plant_id in due_requests():
                lancer_collecte_prioritaire_apres_arrosage(plant_id, request_id, 1)
        except Exception:
            pass
    root.after(5000, verifier_collectes_arrosage)

def lancer_controle_humidite_zero(plante_id, delai_ms=10 * 60 * 1000):
    lancer_collecte_prioritaire(
        plante_id,
        reason="controle_humidite_zero",
        libelle="contrôle humidité 0 %",
        delai_ms=delai_ms,
        message_sans_capteur=t('interface_text_1692'),
        message_lancement=t('interface_text_1693')
    )


def parser_date_saisie_utilisateur(valeur):
    valeur = (valeur or "").strip()
    formats = (
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%dT%H:%M:%S",
    )
    for format_date in formats:
        try:
            return datetime.strptime(valeur, format_date)
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(valeur)
    except Exception:
        return None


def ouvrir_exposition_balcon_passee(plante_id, nom_plante):
    """Ajoute une sortie balcon passée avec date de sortie et de retour."""

    maintenant = datetime.now().replace(second=0, microsecond=0)
    sortie_defaut = maintenant - timedelta(hours=2)

    fenetre = tk.Toplevel(root)
    fenetre.title(t("past_balcony_exposure_title"))
    fenetre.configure(bg=CARD)
    fenetre.resizable(False, False)
    fenetre.transient(root)
    fenetre.grab_set()

    tk.Label(
        fenetre,
        text=t('interface_text_1730').format(v0=nom_plante),
        font=("Segoe UI", 15, "bold"),
        fg=TEXT,
        bg=CARD
    ).pack(anchor="w", padx=20, pady=(16, 6))

    tk.Label(
        fenetre,
        text=t("past_balcony_exposure_help"),
        font=("Segoe UI", 9),
        fg=SECONDARY,
        bg=CARD,
        wraplength=420,
        justify="left"
    ).pack(anchor="w", padx=20, pady=(0, 12))

    tk.Label(fenetre, text=t("out"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(4, 3))
    sortie_var = tk.StringVar(value=sortie_defaut.strftime("%d/%m/%Y %H:%M"))
    sortie_entry = tk.Entry(fenetre, textvariable=sortie_var, width=42, bg=BG, fg=TEXT, insertbackground=TEXT)
    sortie_entry.pack(fill="x", padx=20)

    tk.Label(fenetre, text=t("return_in"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(10, 3))
    retour_var = tk.StringVar(value=maintenant.strftime("%d/%m/%Y %H:%M"))
    retour_entry = tk.Entry(fenetre, textvariable=retour_var, width=42, bg=BG, fg=TEXT, insertbackground=TEXT)
    retour_entry.pack(fill="x", padx=20)

    tk.Label(fenetre, text=t("optional_comment"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(10, 3))
    commentaire_entry = tk.Entry(fenetre, width=42, bg=BG, fg=TEXT, insertbackground=TEXT)
    commentaire_entry.pack(fill="x", padx=20)

    erreur = tk.StringVar()
    tk.Label(fenetre, textvariable=erreur, bg=CARD, fg=RED, wraplength=420, justify="left").pack(fill="x", padx=20, pady=8)

    def enregistrer():
        sortie = parser_date_saisie_utilisateur(sortie_var.get())
        retour = parser_date_saisie_utilisateur(retour_var.get())
        if sortie is None or retour is None:
            erreur.set(t('interface_text_1769'))
            return
        if retour <= sortie:
            erreur.set(t('interface_text_1772'))
            return

        commentaire_libre = commentaire_entry.get().strip()
        duree = formater_duree_heures((retour - sortie).total_seconds() / 3600)
        suffixe = t('interface_text_1775').format(v0=commentaire_libre) if commentaire_libre else ""

        try:
            database.ajouter_observation_plante(
                plante_id,
                sortie.isoformat(timespec="seconds"),
                t('interface_text_1783').format(v0=duree, v1=suffixe),
                titre="Sortie balcon",
                type_evenement="exposition",
                source="botaneo"
            )
            database.ajouter_observation_plante(
                plante_id,
                retour.isoformat(timespec="seconds"),
                t('interface_text_1791').format(v0=duree, v1=suffixe),
                titre="Retour intérieur",
                type_evenement="exposition",
                source="botaneo"
            )
        except Exception as exception:
            erreur.set(t('interface_text_1795').format(v0=exception))
            return

        fenetre.destroy()
        actualiser_interface()
        status_var.set(t('interface_text_1802').format(v0=nom_plante, v1=duree))

    boutons = tk.Frame(fenetre, bg=CARD)
    boutons.pack(fill="x", padx=20, pady=(0, 15))
    tk.Button(boutons, text=t("save"), command=enregistrer, bg=LIGHT_GREEN, fg=GREEN, activebackground=LIGHT_GREEN, relief="flat", cursor="hand2").pack(side="right")
    tk.Button(boutons, text=t("cancel"), command=fenetre.destroy, bg=BG, fg=TEXT, relief="flat", cursor="hand2").pack(side="left")

    sortie_entry.focus_set()


def enregistrer_evenement_balcon(plante_id, nom_plante, action):
    """Enregistre un événement d'exposition extérieure dans le journal de la plante après validation."""

    maintenant_dt = datetime.now()
    maintenant = maintenant_dt.isoformat(timespec="seconds")
    heure_lisible = maintenant_dt.strftime(t("display_datetime_minutes"))
    if action == "sortie":
        titre = "Sortie balcon"
        commentaire = "Plante sortie temporairement sur le balcon. Les pics de lumière suivants doivent être interprétés comme une exposition extérieure ponctuelle."
        message = t('interface_text_1821').format(v0=nom_plante)
        question = t('interface_text_1822').format(v0=nom_plante, v1=heure_lisible)
    else:
        titre = "Retour intérieur"
        commentaire = "Plante rentrée à l'intérieur. Les mesures suivantes correspondent de nouveau à l'emplacement habituel."
        message = t('interface_text_1826').format(v0=nom_plante)
        question = t('interface_text_1827').format(v0=nom_plante, v1=heure_lisible)

    if not messagebox.askyesno(t("confirm_balcony_exposure"), question, parent=root):
        status_var.set(t('interface_text_1830').format(v0=titre))
        return

    try:
        database.ajouter_observation_plante(
            plante_id,
            maintenant,
            commentaire,
            titre=titre,
            type_evenement="exposition",
            source="botaneo"
        )
    except Exception as erreur:
        status_var.set(t('interface_text_1843').format(v0=erreur))
        return

    actualiser_interface()
    status_var.set(message)


def code_etat_sante_depuis_libelle(libelle):
    return {
        t("plant_health_good"): "bon_etat",
        t("plant_health_watch"): "a_surveiller",
        t("plant_health_degraded"): "degrade",
        t("plant_health_unknown"): "inconnu",
    }.get((libelle or "").strip(), "inconnu")


def ouvrir_evaluation_sante_plante(plante_id, nom_plante):
    fenetre = tk.Toplevel(root)
    fenetre.title(t("plant_health_eval_title"))
    fenetre.configure(bg=CARD)
    fenetre.resizable(False, False)
    fenetre.transient(root)
    fenetre.grab_set()

    tk.Label(
        fenetre,
        text=f"🩺 {t('plant_health_eval_title')} · {nom_plante}",
        font=("Segoe UI", 15, "bold"),
        fg=TEXT,
        bg=CARD
    ).pack(anchor="w", padx=20, pady=(16, 6))

    tk.Label(
        fenetre,
        text=t("plant_health_eval_help"),
        font=("Segoe UI", 9),
        fg=SECONDARY,
        bg=CARD,
        wraplength=420,
        justify="left"
    ).pack(anchor="w", padx=20, pady=(0, 12))

    tk.Label(fenetre, text=t("plant_health_optional"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(4, 3))
    etat_sante_combo = ttk.Combobox(
        fenetre,
        state="readonly",
        values=[
            t("plant_health_unknown"),
            t("plant_health_good"),
            t("plant_health_watch"),
            t("plant_health_degraded"),
        ],
        width=39
    )
    etat_sante_combo.pack(fill="x", padx=20)
    etat_sante_combo.current(0)

    tk.Label(fenetre, text=t("plant_health_signs"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(10, 3))
    signes_frame = tk.Frame(fenetre, bg=CARD)
    signes_frame.pack(fill="x", padx=20)
    signes_options = [
        ("leaf_drop", t("plant_sign_leaf_drop")),
        ("soft_leaf", t("plant_sign_soft_leaf")),
        ("brown_spot", t("plant_sign_brown_spot")),
        ("soft_stem", t("plant_sign_soft_stem")),
        ("new_growth", t("plant_sign_new_growth")),
    ]
    signes_vars = []
    for index, (code, libelle) in enumerate(signes_options):
        var = tk.BooleanVar(value=False)
        signes_vars.append((code, libelle, var))
        tk.Checkbutton(
            signes_frame,
            text=libelle,
            variable=var,
            bg=CARD,
            fg=TEXT,
            activebackground=CARD,
            activeforeground=TEXT,
            selectcolor=BG
        ).grid(row=index // 2, column=index % 2, sticky="w", padx=(0, 12), pady=2)

    tk.Label(fenetre, text=t("comment"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(10, 3))
    commentaire_entry = tk.Entry(fenetre, width=42, bg=BG, fg=TEXT, insertbackground=TEXT)
    commentaire_entry.pack(fill="x", padx=20)

    erreur = tk.StringVar()
    tk.Label(fenetre, textvariable=erreur, bg=CARD, fg=RED, wraplength=420, justify="left").pack(fill="x", padx=20, pady=8)

    def enregistrer():
        etat_libelle = etat_sante_combo.get().strip()
        etat_code = code_etat_sante_depuis_libelle(etat_libelle)
        commentaire_libre = commentaire_entry.get().strip()
        signes_selectionnes = [(code, libelle) for code, libelle, var in signes_vars if var.get()]
        lignes = [
            f"etat_sante={etat_code}",
            t('interface_text_1939').format(v0=etat_libelle),
        ]
        if signes_selectionnes:
            lignes.append("signes=" + ",".join(code for code, _libelle in signes_selectionnes))
            lignes.append(t('interface_text_1943') + "; ".join(libelle for _code, libelle in signes_selectionnes) + ".")
        if commentaire_libre:
            lignes.append(t('interface_text_1943_more').format(v0=commentaire_libre))
        try:
            database.ajouter_observation_plante(
                plante_id,
                datetime.now().isoformat(timespec="seconds"),
                " ".join(lignes),
                titre=t("plant_health_eval_title"),
                type_evenement="evaluation_sante",
                source="botaneo"
            )
        except Exception as exception:
            erreur.set(f"{t('plant_health_eval_save_failed')} {exception}")
            return
        fenetre.destroy()
        actualiser_interface()
        status_var.set(t("plant_health_eval_saved").format(plant=nom_plante))

    boutons = tk.Frame(fenetre, bg=CARD)
    boutons.pack(fill="x", padx=20, pady=(0, 15))
    tk.Button(boutons, text=t("save"), command=enregistrer, bg=LIGHT_GREEN, fg=GREEN, activebackground=LIGHT_GREEN, relief="flat", cursor="hand2").pack(side="right")
    tk.Button(boutons, text=t("cancel"), command=fenetre.destroy, bg=BG, fg=TEXT, relief="flat", cursor="hand2").pack(side="left")
    commentaire_entry.focus_set()


def ouvrir_arrosage_plante(plante_id, nom_plante, *, on_saved=None):
    fenetre = tk.Toplevel(root)
    fenetre.title(t("watering_title"))
    fenetre.configure(bg=CARD)
    fenetre.geometry(f"560x{min(820, max(540, fenetre.winfo_screenheight()-100))}")
    fenetre.minsize(460, 500)
    fenetre.resizable(True, True)
    from ui_scroll_form import create
    contenu, pied = create(fenetre, {key:globals()[key] for key in ('BG','CARD','TEXT','BLUE','LIGHT_BLUE','BORDER')})
    fenetre.transient(root)
    fenetre.grab_set()

    tk.Label(
        contenu,
        text=t('interface_text_1979').format(v0=nom_plante),
        font=("Segoe UI", 15, "bold"),
        fg=TEXT,
        bg=CARD
    ).pack(anchor="w", padx=20, pady=(16, 8))

    tk.Label(contenu, text=t("quantity_ml"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(6, 3))
    quantite_entry = tk.Entry(contenu, width=42, bg=BG, fg=TEXT, insertbackground=TEXT)
    quantite_entry.pack(fill="x", padx=20)

    tk.Label(contenu, text=t("type"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(10, 3))
    type_combo = ttk.Combobox(contenu, state="readonly", values=[t("watering_type_normal"), t("watering_type_fertilizer")], width=39)
    type_combo.pack(fill="x", padx=20)
    type_combo.current(0)

    tk.Label(contenu, text=t("water_type"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(10, 3))
    type_eau_combo = ttk.Combobox(
        contenu,
        state="readonly",
        values=[
            t("not_specified"),
            t("water_tap"),
            t("water_rested"),
            t("water_filtered"),
            t("water_rain"),
            t("water_mineral"),
            "Volvic",
            t("other")
        ],
        width=39
    )
    type_eau_combo.pack(fill="x", padx=20)
    type_eau_combo.current(0)

    tk.Label(contenu, text=t("plant_health_optional"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(10, 3))
    etat_sante_combo = ttk.Combobox(
        contenu,
        state="readonly",
        values=[
            t("plant_health_unknown"),
            t("plant_health_good"),
            t("plant_health_watch"),
            t("plant_health_degraded"),
        ],
        width=39
    )
    etat_sante_combo.pack(fill="x", padx=20)
    etat_sante_combo.current(0)

    contexte_frame = tk.Frame(contenu, bg=CARD)
    contexte_frame.pack(fill="x", padx=20, pady=(10, 0))

    tk.Label(contexte_frame, text=t("optional_context"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 3))

    tk.Label(contexte_frame, text=t("distribution"), bg=CARD, fg=SECONDARY, font=("Segoe UI", 8)).grid(row=1, column=0, sticky="w")
    repartition_combo = ttk.Combobox(
        contexte_frame,
        state="readonly",
        values=[t("not_specified"), t("distribution_surface"), t("distribution_one_side"), t("distribution_center"), t("distribution_edges"), t("other")],
        width=18
    )
    repartition_combo.grid(row=2, column=0, sticky="ew", padx=(0, 8))
    repartition_combo.current(0)

    tk.Label(contexte_frame, text=t("cache_pot"), bg=CARD, fg=SECONDARY, font=("Segoe UI", 8)).grid(row=3, column=0, sticky="w", pady=(6, 0))
    cachepot_combo = ttk.Combobox(
        contexte_frame,
        state="readonly",
        values=[t("not_specified"), t("cachepot_no_standing_water"), t("cachepot_water_removed"), t("cachepot_water_present"), t("cachepot_none")],
        width=18
    )
    cachepot_combo.grid(row=4, column=0, sticky="ew", padx=(0, 8))
    cachepot_combo.current(0)

    tk.Label(contexte_frame, text=t("substrate"), bg=CARD, fg=SECONDARY, font=("Segoe UI", 8)).grid(row=3, column=1, sticky="w", pady=(6, 0))
    substrat_combo = ttk.Combobox(
        contexte_frame,
        state="readonly",
        values=[t("not_specified"), t("substrate_dry_surface"), t("substrate_slightly_moist"), t("substrate_moist"), t("substrate_very_moist"), t("not_checked")],
        width=20
    )
    substrat_combo.grid(row=4, column=1, sticky="ew")
    substrat_combo.current(0)

    tk.Label(contexte_frame, text=t("mode"), bg=CARD, fg=SECONDARY, font=("Segoe UI", 8)).grid(row=5, column=0, sticky="w", pady=(6, 0))
    progressif_combo = ttk.Combobox(
        contexte_frame,
        state="readonly",
        values=[t("not_specified"), t("watering_mode_once"), t("watering_mode_progressive"), t("watering_mode_complement"), t("other")],
        width=18
    )
    progressif_combo.grid(row=6, column=0, sticky="ew", padx=(0, 8))
    progressif_combo.current(0)

    tk.Label(contexte_frame, text=t("pot"), bg=CARD, fg=SECONDARY, font=("Segoe UI", 8)).grid(row=5, column=1, sticky="w", pady=(6, 0))
    pot_combo = ttk.Combobox(
        contexte_frame,
        state="readonly",
        values=[t("not_specified"), t("pot_out_cachepot"), t("pot_in_cachepot"), t("cachepot_none"), t("not_checked")],
        width=20
    )
    pot_combo.grid(row=6, column=1, sticky="ew")
    pot_combo.current(0)

    tk.Label(contexte_frame, text=t('watering_observation_later'), bg=CARD, fg=SECONDARY,
             wraplength=340, justify='left').grid(row=7, column=0, columnspan=2, sticky='w', pady=(6,0))

    contexte_frame.columnconfigure(0, weight=1)
    contexte_frame.columnconfigure(1, weight=1)

    tk.Label(contenu, text=t("comment"), bg=CARD, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(10, 3))
    commentaire_entry = tk.Entry(contenu, width=42, bg=BG, fg=TEXT, insertbackground=TEXT)
    commentaire_entry.pack(fill="x", padx=20)

    rappel_var = tk.BooleanVar(value=False)
    tk.Checkbutton(
        contenu,
        text=t("schedule_reminder"),
        variable=rappel_var,
        bg=CARD,
        fg=TEXT,
        activebackground=CARD,
        activeforeground=TEXT,
        selectcolor=BG
    ).pack(anchor="w", padx=20, pady=(12, 3))

    rappel_frame = tk.Frame(contenu, bg=CARD)
    rappel_frame.pack(fill="x", padx=20)
    tk.Label(rappel_frame, text=t("in_days_prefix"), bg=CARD, fg=TEXT).pack(side="left")
    rappel_jours_entry = tk.Entry(rappel_frame, width=6, bg=BG, fg=TEXT, insertbackground=TEXT)
    rappel_jours_entry.pack(side="left", padx=6)
    rappel_jours_entry.insert(0, "7")
    tk.Label(rappel_frame, text=t("days"), bg=CARD, fg=TEXT).pack(side="left")

    erreur = tk.StringVar()
    tk.Label(contenu, textvariable=erreur, bg=CARD, fg=RED, wraplength=390).pack(fill="x", padx=20, pady=8)

    def enregistrer():
        quantite_txt = quantite_entry.get().strip().replace(",", ".")
        quantite = None
        if quantite_txt:
            try:
                quantite = float(quantite_txt)
                if not __import__('math').isfinite(quantite) or quantite < 0:
                    raise ValueError()
            except ValueError:
                erreur.set(t("watering_quantity_invalid"))
                return

        rappel_date = None
        if rappel_var.get():
            try:
                jours = int(rappel_jours_entry.get().strip())
                if jours <= 0:
                    raise ValueError()
                rappel_date = (datetime.now() + timedelta(days=jours)).isoformat(timespec="seconds")
            except ValueError:
                erreur.set(t("watering_reminder_days_invalid"))
                return

        rappel_conserve = False
        if not rappel_var.get():
            try:
                rappel_date = database.rappel_a_conserver_pour_complement(database.get_dernier_arrosage(plante_id), datetime.now().isoformat(timespec='seconds'))
                rappel_conserve = rappel_date is not None
            except Exception:
                pass

        commentaire_libre = commentaire_entry.get().strip()
        type_eau = type_eau_combo.get().strip()
        if type_eau == t("not_specified"):
            type_eau = None

        etat_sante_libelle = etat_sante_combo.get().strip()
        etat_sante = code_etat_sante_depuis_libelle(etat_sante_libelle)

        contexte_arrosage = []
        for libelle, combo in (
                (t("distribution"), repartition_combo),
                (t("cache_pot"), cachepot_combo),
                (t("substrate_session_start"), substrat_combo),
                (t("mode"), progressif_combo),
                (t("pot"), pot_combo)):
            valeur = combo.get().strip()
            if valeur and valeur != t("not_specified"):
                contexte_arrosage.append(f"{libelle} : {valeur}")


        commentaire_lignes = []
        if commentaire_libre:
            commentaire_lignes.append(commentaire_libre)
        commentaire_lignes.extend(contexte_arrosage)
        commentaire = " | ".join(commentaire_lignes) or None

        confirmation = [
            t("confirm_plant").format(plant=nom_plante),
            t("confirm_quantity_ml").format(quantity=f"{quantite:g}") if quantite is not None else t("confirm_quantity_unknown"),
            t("confirm_type").format(type=type_combo.get()),
            t("confirm_water_type").format(water=type_eau or t("not_specified_lower")),
            t("confirm_health_state").format(state=etat_sante_libelle),
        ]
        confirmation.extend(contexte_arrosage)
        if rappel_date:
            confirmation.append(t("confirm_reminder").format(date=formater_date(rappel_date)))
            if rappel_conserve:
                confirmation.append(t('watering_fraction_reminder_kept'))
        if commentaire_libre:
            confirmation.append(t("confirm_comment").format(comment=commentaire_libre))

        if not messagebox.askyesno(
            t("confirm_watering_title"),
            t("confirm_watering_message") + "\n\n" + "\n".join(confirmation),
            parent=fenetre
        ):
            return

        date_arrosage = datetime.now().isoformat(timespec="seconds")
        try:
            arrosage_id = database.enregistrer_arrosage_plante(
                plante_id,
                date_arrosage,
                quantite_ml=quantite,
                type_arrosage=type_combo.get(),
                commentaire=commentaire,
                rappel_date=rappel_date,
                type_eau=type_eau,
                etat_sante=etat_sante
            )
        except Exception:
            erreur.set(t("watering_save_failed"))
            return

        plan_suivi = None
        collecte_indisponible = False
        try:
            from watering_schedule import prepare_session_requests
            plan_suivi = prepare_session_requests(plante_id, arrosage_id)
        except Exception:
            # Watering is already committed: do not invite a duplicate retry.
            collecte_indisponible = True

        fenetre.destroy()
        affichage_indisponible = False
        try:
            actualiser_interface()
        except Exception:
            # Watering is durable: refresh errors must never invite another save.
            affichage_indisponible = True
        try:
            suivi = analyser_apres_arrosage(plante_id)
        except Exception:
            suivi = None
            affichage_indisponible = True
        if on_saved is not None:
            try: on_saved(plante_id, arrosage_id)
            except Exception: affichage_indisponible = True
        suffixe_suivi = " · " + t("post_watering_started") if suivi else ""
        if rappel_date:
            status_var.set(t("watering_saved_with_reminder").format(date=formater_date(rappel_date)) + suffixe_suivi)
        else:
            status_var.set(t("watering_saved") + suffixe_suivi + ".")
        if collecte_indisponible:
            status_var.set(status_var.get()+" "+t('watering_saved_collect_unavailable'))
        elif os.environ.get('BOTANEO_DEMO') == '1':
            status_var.set(status_var.get()+" "+t('watering_followup_demo'))
        elif os.environ.get('BOTANEO_DEMO') != '1':
            status_var.set(status_var.get()+" "+t('watering_followup_planned'))
            if plan_suivi.get('immediate'):
                lancer_collecte_prioritaire_apres_arrosage(plante_id, plan_suivi['immediate'], 1000)
            for minutes in (10,30,60):
                ident=plan_suivi['slots'].get(f'post_arrosage_{minutes}min')
                if ident:
                    lancer_collecte_prioritaire_apres_arrosage(plante_id, ident, minutes*60*1000)
        if affichage_indisponible:
            status_var.set(status_var.get()+' '+t('nav_saved_refresh_pending'))

    tracked_entries = []
    def collect_entries(widget):
        if isinstance(widget, (tk.Entry, ttk.Combobox)):
            tracked_entries.append((widget, widget.get()))
        for child in widget.winfo_children(): collect_entries(child)
    collect_entries(contenu)
    initial_reminder = rappel_var.get()
    def annuler_saisie():
        dirty = rappel_var.get() != initial_reminder or any(widget.get() != value for widget, value in tracked_entries)
        if dirty and not messagebox.askyesno(t("nav_unsaved_title"), t("nav_discard_watering"), parent=fenetre): return
        fenetre.destroy()
    fenetre.protocol("WM_DELETE_WINDOW", annuler_saisie)
    boutons = tk.Frame(pied, bg=CARD)
    boutons.pack(fill="x", padx=20, pady=(0, 15))
    tk.Button(boutons, text=t("save"), command=enregistrer, bg=LIGHT_GREEN, fg=TEXT, activebackground=LIGHT_GREEN, relief="flat", cursor="hand2").pack(side="right")
    tk.Button(boutons, text=t("cancel"), command=annuler_saisie, bg=BG, fg=TEXT, relief="flat", cursor="hand2").pack(side="left")

    from meteo_nappes import harmoniser
    def harmoniser_choix(widget):
        if isinstance(widget,ttk.Combobox):
            harmoniser(widget,{key:globals()[key] for key in ('BG','CARD','TEXT','BLUE','LIGHT_BLUE','BORDER')})
        for child in widget.winfo_children():harmoniser_choix(child)
    harmoniser_choix(contenu)
    quantite_entry.focus_set()



# ============================================================
# WIDGET VALEUR
# ============================================================

def creer_valeur(parent, titre, valeur):

    bloc = tk.Frame(
        parent,
        bg=CARD
    )

    bloc.pack(
        side="left",
        expand=True,
        fill="x",
        padx=5
    )

    tk.Label(
        bloc,
        text=titre,
        font=("Segoe UI", 9),
        fg=SECONDARY,
        bg=CARD
    ).pack()

    tk.Label(
        bloc,
        text=valeur,
        font=("Segoe UI", 14, "bold"),
        fg=TEXT,
        bg=CARD
    ).pack(
        pady=(2, 0)
    )

    return bloc


# ============================================================
# CARTE PLANTE
# ============================================================

def alerte_principale_plante(plante_id):
    try:
        plante = database.get_plante(plante_id)
        alertes = construire_alertes([plante], inclure_globales=False) if plante else []
    except Exception:
        alertes = []
    for niveau in ("danger", "attention", "info"):
        for alerte in alertes:
            if alerte["niveau"] == niveau:
                return alerte
    return None


def valeur_filtre_plante(valeur):
    if valeur is None:
        return t('not_specified')
    texte = str(valeur).strip()
    return texte if texte else t('not_specified')


def options_filtre_plantes(plantes, index):
    valeurs = sorted({valeur_filtre_plante(plante[index]) for plante in plantes}, key=str.casefold)
    return ["Toutes"] + valeurs


def plante_passe_filtres(plante):
    plante_id, nom, espece, emplacement, zone = plante

    if filtre_zone_var.get() != "Toutes" and valeur_filtre_plante(zone) != filtre_zone_var.get():
        return False

    if filtre_piece_var.get() != "Toutes" and valeur_filtre_plante(emplacement) != filtre_piece_var.get():
        return False

    capteur = obtenir_capteur_plante(plante_id)
    filtre_capteur = filtre_capteur_var.get()
    from plant_navigation import connected_mappings, has_sensor
    if filtre_capteur in ("Avec capteur", "Sans capteur"):
        try:
            equipee = has_sensor(plante_id, capteur, connected_mappings())
        except Exception:
            # Unknown associations must not silently become "without sensor".
            equipee = None if not capteur else True
        if equipee is not None and ((filtre_capteur == "Avec capteur") != equipee):
            return False

    filtre_attention = filtre_attention_var.get()
    if filtre_attention == t("decision_watch"):
        alerte = alerte_principale_plante(plante_id)
        if not alerte or alerte.get("niveau") not in ("danger", "attention"):
            return False

    return True


def reinitialiser_filtres_plantes(commande=None):
    filtre_zone_var.set("Toutes")
    filtre_piece_var.set("Toutes")
    filtre_capteur_var.set("Toutes")
    filtre_attention_var.set("Toutes")
    if commande:
        commande()
    else:
        actualiser_interface()


def creer_menu_filtre(parent, titre, variable, valeurs, commande=None):
    bloc = tk.Frame(parent, bg=CARD)
    bloc.pack(side="left", padx=(0, 10), pady=(0, 8))

    tk.Label(
        bloc,
        text=titre,
        bg=CARD,
        fg=SECONDARY,
        font=("Segoe UI", 8, "bold")
    ).pack(anchor="w")

    action = commande or actualiser_interface
    menu = tk.OptionMenu(bloc, variable, *(nom_filtre_affiche(v) for v in valeurs), command=lambda _=None: action())
    menu.configure(
        bg=BG,
        fg=TEXT,
        activebackground=LIGHT_GREEN,
        activeforeground=TEXT,
        relief="flat",
        highlightthickness=1,
        highlightbackground=BORDER,
        cursor="hand2",
        width=13
    )
    menu["menu"].configure(bg=CARD, fg=TEXT)
    menu.pack(anchor="w")


def afficher_filtres_plantes(parent, plantes, plantes_filtrees, commande=None):
    bloc = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
    bloc.pack(fill="x", padx=20, pady=(0, 10))

    haut = tk.Frame(bloc, bg=CARD)
    haut.pack(fill="x", padx=14, pady=(10, 4))

    tk.Label(
        haut,
        text=t("search_plants"),
        font=("Segoe UI", 11, "bold"),
        fg=GREEN,
        bg=CARD
    ).pack(side="left")

    tk.Label(
        haut,
        text=t('interface_text_7832').format(v0=len(plantes_filtrees), v1=len(plantes)),
        font=("Segoe UI", 8),
        fg=SECONDARY,
        bg=CARD
    ).pack(side="right")

    ligne = tk.Frame(bloc, bg=CARD)
    ligne.pack(fill="x", padx=14, pady=(0, 8))

    action = commande or actualiser_interface
    creer_menu_filtre(ligne, t('interface_text_2400'), filtre_zone_var, options_filtre_plantes(plantes, 4), action)
    creer_menu_filtre(ligne, t('interface_text_2401'), filtre_piece_var, options_filtre_plantes(plantes, 3), action)
    creer_menu_filtre(ligne, t('sensor'), filtre_capteur_var, ["Toutes", "Avec capteur", "Sans capteur"], action)
    creer_menu_filtre(ligne, t('interface_text_2403'), filtre_attention_var, ["Toutes", t("decision_watch")], action)

    tk.Button(
        ligne,
        text=t("reset"),
        command=lambda: reinitialiser_filtres_plantes(action),
        bg=BG,
        fg=TEXT,
        activebackground=LIGHT_GREEN,
        relief="flat",
        cursor="hand2"
    ).pack(side="right", pady=(13, 8))


def creer_carte_plante_compacte(parent, plante):
    plante_id, nom, espece, emplacement, zone = plante
    mesure = obtenir_derniere_mesure(plante_id)
    capteur = obtenir_capteur_plante(plante_id)
    dernier = database.get_dernier_arrosage(plante_id)
    rappel = database.get_rappel_arrosage_actif(plante_id)
    alerte = alerte_principale_plante(plante_id)

    carte = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
    carte.pack(fill="x", padx=20, pady=6)

    ligne = tk.Frame(carte, bg=CARD)
    ligne.pack(fill="x", padx=14, pady=(10, 8))

    tk.Label(ligne, text=f"🌿 {nom}", font=("Segoe UI", 13, "bold"), fg=TEXT, bg=CARD, anchor="w").pack(side="left")

    details = []
    if espece:
        details.append(espece)
    if zone:
        details.append(zone)
    elif emplacement:
        details.append(emplacement)
    if details:
        tk.Label(ligne, text=" • ".join(details), font=("Segoe UI", 8), fg=SECONDARY, bg=CARD).pack(side="left", padx=10)

    if capteur:
        etat_capteur = t('interface_text_2444')
        couleur_capteur = GREEN
    else:
        etat_capteur = t('interface_text_2449')
        couleur_capteur = BLUE
    tk.Label(ligne, text=etat_capteur, font=("Segoe UI", 8, "bold"), fg=couleur_capteur, bg=CARD).pack(side="right")

    ligne2 = tk.Frame(carte, bg=CARD)
    ligne2.pack(fill="x", padx=14, pady=(0, 8))

    if mesure:
        date_heure = mesure[1]
        humidite = mesure[3]
        luminosite = mesure[4]
        humidite_txt = f"{humidite:.0f} %" if humidite is not None else "—"
        lumiere_txt = f"{luminosite:.0f} lux" if luminosite is not None else "—"
        mesure_txt = anciennete(date_heure)
        fraicheur_txt, fraicheur_couleur, fraicheur_fond = etat_fraicheur_mesure(date_heure)
    else:
        humidite_txt = "—"
        lumiere_txt = "—"
        mesure_txt = t('interface_text_2467')
        fraicheur_txt, fraicheur_couleur, fraicheur_fond = etat_fraicheur_mesure(None)

    infos = [
        (t('interface_text_2469'), humidite_txt),
        (t('interface_text_2472'), lumiere_txt),
        (t('interface_text_2473'), mesure_txt),
    ]

    if dernier:
        infos.append((t('interface_text_2477'), formater_date(dernier[2])))
    if rappel and rappel[9]:
        infos.append((t('interface_text_2477_more'), formater_date(rappel[9])))

    for titre, valeur in infos:
        bloc = tk.Frame(ligne2, bg=BG, highlightbackground=BORDER, highlightthickness=1)
        bloc.pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Label(bloc, text=titre, font=("Segoe UI", 8), fg=SECONDARY, bg=BG).pack(pady=(4, 0))
        tk.Label(bloc, text=valeur, font=("Segoe UI", 9, "bold"), fg=TEXT, bg=BG, wraplength=150, justify="center").pack(pady=(0, 5))

    fraicheur_frame = tk.Frame(carte, bg=fraicheur_fond)
    fraicheur_frame.pack(fill="x", padx=14, pady=(0, 8))
    tk.Label(fraicheur_frame, text=fraicheur_txt, font=("Segoe UI", 9, "bold"), fg=fraicheur_couleur, bg=fraicheur_fond, anchor="w", wraplength=950, justify="left").pack(fill="x", padx=8, pady=5)

    if alerte:
        alerte_frame = tk.Frame(carte, bg=alerte["fond"])
        alerte_frame.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(alerte_frame, text=f"{alerte['titre']} · {alerte['detail']}", font=("Segoe UI", 9, "bold"), fg=alerte["couleur"], bg=alerte["fond"], anchor="w", wraplength=950, justify="left").pack(fill="x", padx=8, pady=6)

    boutons = tk.Frame(carte, bg=CARD)
    boutons.pack(fill="x", padx=14, pady=(0, 10))
    tk.Button(boutons, text=t("watering"), font=("Segoe UI", 8, "bold"), bg=LIGHT_BLUE, fg=BLUE, relief="flat", cursor="hand2", command=lambda pid=plante_id, n=nom: ouvrir_arrosage_plante(pid, n)).pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("plant_health_button"), font=("Segoe UI", 8, "bold"), bg=LIGHT_GREEN, fg=GREEN, relief="flat", cursor="hand2", command=lambda pid=plante_id, n=nom: ouvrir_evaluation_sante_plante(pid, n)).pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("balcony_out"), font=("Segoe UI", 8, "bold"), bg=BG, fg=ORANGE, relief="flat", cursor="hand2", command=lambda pid=plante_id, n=nom: enregistrer_evenement_balcon(pid, n, "sortie")).pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("back_inside"), font=("Segoe UI", 8, "bold"), bg=BG, fg=BLUE, relief="flat", cursor="hand2", command=lambda pid=plante_id, n=nom: enregistrer_evenement_balcon(pid, n, "retour")).pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("past_exposure"), font=("Segoe UI", 8, "bold"), bg=BG, fg=SECONDARY, relief="flat", cursor="hand2", command=lambda pid=plante_id, n=nom: ouvrir_exposition_balcon_passee(pid, n)).pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("analysis"), font=("Segoe UI", 8, "bold"), bg=LIGHT_GREEN, fg=GREEN, relief="flat", cursor="hand2", command=lambda pid=plante_id: afficher_message_analyse(pid)).pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("copy_plant_analysis"), font=("Segoe UI", 8, "bold"), bg=BG, fg=BLUE, relief="flat", cursor="hand2", command=lambda pid=plante_id: copier_analyse_plante(pid)).pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("history"), font=("Segoe UI", 8, "bold"), bg=BG, fg=TEXT, relief="flat", cursor="hand2", command=lambda pid=plante_id: afficher_message_historique(pid)).pack(side="left")


def creer_carte_plante(parent, plante):

    (
        plante_id,
        nom,
        espece,
        emplacement,
        zone
    ) = plante

    carte = tk.Frame(
        parent,
        bg=CARD,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    carte.pack(
        fill="x",
        padx=20,
        pady=10
    )

    # --------------------------------------------------------
    # En-tête
    # --------------------------------------------------------

    entete = tk.Frame(
        carte,
        bg=CARD
    )

    entete.pack(
        fill="x",
        padx=20,
        pady=(15, 5)
    )

    tk.Label(
        entete,
        text=f"🌿 {nom}",
        font=("Segoe UI", 17, "bold"),
        fg=TEXT,
        bg=CARD
    ).pack(
        side="left"
    )

    details = []

    if espece:
        details.append(espece)

    if emplacement:
        details.append(emplacement)

    if zone:
        details.append(zone)

    if details:

        tk.Label(
            entete,
            text=" • ".join(details),
            font=("Segoe UI", 9),
            fg=SECONDARY,
            bg=CARD
        ).pack(
            side="left",
            padx=15
        )

    afficher_besoins_plante(
        carte,
        plante_id
    )

    afficher_resume_arrosage(
        carte,
        plante_id
    )

    # --------------------------------------------------------
    # Mesures et decision
    # --------------------------------------------------------

    mesure = obtenir_derniere_mesure(plante_id)
    analyse_lumiere = analyser_lumiere_24h(plante_id)

    if mesure:
        afficher_zone_decision(
            carte,
            plante_id,
            mesure,
            analyse_lumiere
        )

        ligne_mesures = tk.Frame(
            carte,
            bg=CARD
        )

        ligne_mesures.pack(
            fill="x",
            padx=15,
            pady=10
        )

        if mesure:

            date_heure = mesure[1]
            temperature = mesure[2]
            humidite = mesure[3]
            luminosite = mesure[4]
            conductivite = mesure[5]

            temp_txt = (
                f"{temperature:.1f} °C"
                if temperature is not None
                else "—"
            )

            humidite_txt = (
                f"{humidite:.0f} %"
                if humidite is not None
                else "—"
            )

            luminosite_txt = (
                f"{luminosite:.0f} lux"
                if luminosite is not None
                else "—"
            )

            conductivite_txt = (
                f"{conductivite:.0f} µS/cm"
                if conductivite is not None
                else "—"
            )

        else:

            date_heure = None
            humidite = None

            temp_txt = "—"
            humidite_txt = "—"
            luminosite_txt = "—"
            conductivite_txt = "—"

        creer_valeur(
            ligne_mesures,
            t('temperature'),
            temp_txt
        )

        creer_valeur(
            ligne_mesures,
            t('interface_text_2665'),
            humidite_txt
        )

        creer_valeur(
            ligne_mesures,
            t('interface_text_2671'),
            luminosite_txt
        )

        creer_valeur(
            ligne_mesures,
            t('interface_text_2677'),
            conductivite_txt
        )

        # --------------------------------------------------------
        # État humidité
        # --------------------------------------------------------

        etat, couleur, fond = determiner_etat_humidite(
            humidite,
            plante_id
        )

        etat_frame = tk.Frame(
            carte,
            bg=fond
        )

        etat_frame.pack(
            fill="x",
            padx=20,
            pady=(0, 10)
        )

        tk.Label(
            etat_frame,
            text=etat,
            font=("Segoe UI", 10, "bold"),
            fg=couleur,
            bg=fond,
            anchor="w"
        ).pack(
            fill="x",
            padx=12,
            pady=8
        )

        # --------------------------------------------------------
        # Lumiere sur 24 h
        # --------------------------------------------------------

        lumiere_frame = tk.Frame(
            carte,
            bg=analyse_lumiere["fond"]
        )

        lumiere_frame.pack(
            fill="x",
            padx=20,
            pady=(0, 10)
        )

        tk.Label(
            lumiere_frame,
            text=f"☀️ {analyse_lumiere['message']}",
            font=("Segoe UI", 10, "bold"),
            fg=analyse_lumiere["couleur"],
            bg=analyse_lumiere["fond"],
            anchor="w"
        ).pack(
            fill="x",
            padx=12,
            pady=(8, 0)
        )

        tk.Label(
            lumiere_frame,
            text=analyse_lumiere["detail"],
            font=("Segoe UI", 9),
            fg=SECONDARY,
            bg=analyse_lumiere["fond"],
            anchor="w"
        ).pack(
            fill="x",
            padx=12,
            pady=(2, 8)
        )

    else:
        date_heure = None
        tk.Label(carte, text=t('plant_home_no_history'), bg=CARD, fg=SECONDARY,
                 anchor='w', justify='left', wraplength=650).pack(fill='x', padx=20, pady=10)

    # --------------------------------------------------------
    # Capteur
    # --------------------------------------------------------

    capteur = obtenir_capteur_plante(plante_id)

    capteur_frame = tk.Frame(
        carte,
        bg=CARD
    )

    capteur_frame.pack(
        fill="x",
        padx=20,
        pady=(0, 5)
    )

    if capteur:

        capteur_id = capteur[0]
        nom_capteur = capteur[1]
        adresse_ble = capteur[2]

        tk.Label(
            capteur_frame,
            text=f"📡 {nom_capteur}",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT,
            bg=CARD,
            anchor="w"
        ).pack(
            fill="x"
        )

        tk.Label(
            capteur_frame,
            text=t('interface_text_2789').format(v0=adresse_ble),
            font=("Segoe UI", 8),
            fg=SECONDARY,
            bg=CARD,
            anchor="w"
        ).pack(
            fill="x"
        )

        infos = lire_infos(adresse_ble)
        texte_batterie, couleur_batterie, fond_batterie = etat_batterie_capteur(infos)
        batterie_frame = tk.Frame(capteur_frame, bg=fond_batterie, highlightbackground=BORDER, highlightthickness=1)
        batterie_frame.pack(fill="x", pady=(5, 4))
        tk.Label(batterie_frame, text=texte_batterie, font=("Segoe UI", 9, "bold"),
                 fg=couleur_batterie, bg=fond_batterie, anchor="w", wraplength=800,
                 justify="left").pack(fill="x", padx=10, pady=(6, 0))
        tk.Label(batterie_frame, text=t('interface_text_2805') + (infos.get("firmware") or t('capteur_infos_text_84')), font=("Segoe UI", 8),
                 fg=SECONDARY, bg=fond_batterie, anchor="w", wraplength=800,
                 justify="left").pack(fill="x", padx=10, pady=(0, 6))
        date_infos = infos.get("derniere_tentative")
        if date_infos:
            indication = t('interface_text_2812') + formater_date(date_infos)
            if not infos.get("lecture_complete"):
                indication += t('interface_text_2814')
        else:
            indication = t('interface_text_2816')
        tk.Label(capteur_frame, text=indication, font=("Segoe UI", 8),
                 fg=SECONDARY, bg=CARD, anchor="w", wraplength=800,
                 justify="left").pack(fill="x")
        tk.Button(capteur_frame, text=t("sensor_details"), bg=LIGHT_BLUE, fg=TEXT,
                  activebackground=LIGHT_BLUE, activeforeground=TEXT, relief="flat",
                  cursor="hand2", command=lambda a=adresse_ble, n=nom_capteur:
                  afficher_details_capteur(a, n)).pack(anchor="w", pady=(4, 5))

        tk.Label(
            capteur_frame,
            text=texte_dernier_import_historique(capteur_id),
            font=("Segoe UI", 8),
            fg=SECONDARY,
            bg=CARD,
            anchor="w",
            wraplength=850,
            justify="left"
        ).pack(fill="x", pady=(0, 4))

        derniere_sync = (
            obtenir_derniere_synchronisation_capteur(
                capteur_id
            )
        )

        if derniere_sync:

            texte_fraicheur, couleur_fraicheur, fond_fraicheur = etat_fraicheur_mesure(derniere_sync)
            fraicheur_frame = tk.Frame(
                capteur_frame,
                bg=fond_fraicheur
            )
            fraicheur_frame.pack(
                fill="x",
                pady=(4, 2)
            )

            tk.Label(
                fraicheur_frame,
                text=texte_fraicheur,
                font=("Segoe UI", 9, "bold"),
                fg=couleur_fraicheur,
                bg=fond_fraicheur,
                anchor="w"
            ).pack(
                fill="x",
                padx=10,
                pady=6
            )

            tk.Label(
                capteur_frame,
                text=(
                    t('interface_text_2870').format(v0=formater_date(derniere_sync))
                ),
                font=("Segoe UI", 9),
                fg=SECONDARY,
                bg=CARD,
                anchor="w"
            ).pack(
                fill="x"
            )

        else:

            tk.Label(
                capteur_frame,
                text=t("no_sync_badge"),
                font=("Segoe UI", 9),
                fg=SECONDARY,
                bg=CARD,
                anchor="w"
            ).pack(
                fill="x",
                pady=(4, 0)
            )

    else:

        capteurs_historique = [
            capteur
            for capteur in obtenir_capteurs_plante(plante_id)
            if not capteur[8]
        ]

        if capteurs_historique:
            texte_capteur = (
                t('interface_text_2905').format(v0=len(capteurs_historique), v1='s' if len(capteurs_historique) != 1 else '')
            )
            couleur_capteur = ORANGE
            fond_capteur = LIGHT_ORANGE
        else:
            texte_capteur = (
                t('interface_text_2914')
            )
            couleur_capteur = BLUE
            fond_capteur = LIGHT_BLUE

        etat_capteur_frame = tk.Frame(
            capteur_frame,
            bg=fond_capteur
        )

        etat_capteur_frame.pack(
            fill="x"
        )

        tk.Label(
            etat_capteur_frame,
            text=texte_capteur,
            font=("Segoe UI", 9, "bold"),
            fg=couleur_capteur,
            bg=fond_capteur,
            anchor="w"
        ).pack(
            fill="x",
            padx=12,
            pady=8
        )

    capteur_frame.pack_forget()
    def afficher_details():
        if capteur_frame.winfo_manager():
            capteur_frame.pack_forget()
        else:
            capteur_frame.pack(fill='x', padx=20, pady=5, after=details_capteur)
    details_capteur = tk.Button(carte, text=t('plant_home_sensor_details'),
                               bg=CARD, fg=BLUE, relief='flat', command=afficher_details)
    details_capteur.pack(anchor='w', padx=20, pady=4)

    # --------------------------------------------------------
    # Dernière mesure
    # --------------------------------------------------------

    if mesure:
        texte_fraicheur_mesure, couleur_fraicheur_mesure, fond_fraicheur_mesure = etat_fraicheur_mesure(date_heure)
        derniere_mesure_frame = tk.Frame(carte, bg=fond_fraicheur_mesure)
        derniere_mesure_frame.pack(fill="x", padx=20, pady=(5, 10))
        tk.Label(
            derniere_mesure_frame,
            text=(
                f"{texte_fraicheur_mesure} · "
                f"{formater_date(date_heure)}"
            ),
            font=("Segoe UI", 9, "bold"),
            fg=couleur_fraicheur_mesure,
            bg=fond_fraicheur_mesure,
            anchor="w"
        ).pack(
            fill="x",
            padx=10,
            pady=6
        )

    # --------------------------------------------------------
    # Boutons
    # --------------------------------------------------------

    def ouvrir_suivi_connecte(pid=plante_id):
        try:
            import meteo_nappes
            from home_assistant_dashboard import open_window
            open_window(root, {key: globals()[key] for key in meteo_nappes.PALETTE}, plant_id=pid)
        except Exception:
            messagebox.showerror(t('ha_view_title'), t('ha_view_open_failed'), parent=root)
    tk.Button(carte, text=t('ha_view_title'), bg=BG, fg=BLUE,
              command=ouvrir_suivi_connecte).pack(anchor='w', padx=20, pady=6)

    boutons = tk.Frame(
        carte,
        bg=CARD
    )

    boutons.pack(
        fill="x",
        padx=20,
        pady=(0, 15)
    )

    tk.Button(
        boutons,
        text=t("history_analysis"),
        font=("Segoe UI", 9, "bold"),
        bg=LIGHT_GREEN,
        fg=GREEN,
        activebackground=LIGHT_GREEN,
        relief="flat",
        cursor="hand2",
        command=lambda pid=plante_id:
            historique_depuis_accueil(pid)
    ).pack(
        side="left",
        padx=(0, 8)
    )

    tk.Button(
        boutons,
        text=t("copy_plant_analysis"),
        font=("Segoe UI", 9, "bold"),
        bg=BG,
        fg=BLUE,
        activebackground=BG,
        activeforeground=BLUE,
        relief="flat",
        cursor="hand2",
        command=lambda pid=plante_id:
            copier_analyse_plante(pid)
    ).pack(
        side="left",
        padx=(0, 8)
    )

    tk.Button(
        boutons,
        text=t("watering"),
        font=("Segoe UI", 9, "bold"),
        bg=LIGHT_BLUE,
        fg=TEXT,
        activebackground=LIGHT_BLUE,
        activeforeground=TEXT,
        relief="flat",
        cursor="hand2",
        command=lambda pid=plante_id, nom=nom:
            ouvrir_arrosage_plante(pid, nom)
    ).pack(
        side="left",
        padx=(0, 8)
    )

    tk.Button(
        boutons,
        text=t("plant_health_button"),
        font=("Segoe UI", 9, "bold"),
        bg=LIGHT_GREEN,
        fg=GREEN,
        activebackground=LIGHT_GREEN,
        activeforeground=GREEN,
        relief="flat",
        cursor="hand2",
        command=lambda pid=plante_id, nom=nom:
            ouvrir_evaluation_sante_plante(pid, nom)
    ).pack(
        side="left",
        padx=(0, 8)
    )

    tk.Button(
        boutons,
        text=t("balcony_out"),
        font=("Segoe UI", 9, "bold"),
        bg=BG,
        fg=ORANGE,
        activebackground=BG,
        activeforeground=ORANGE,
        relief="flat",
        cursor="hand2",
        command=lambda pid=plante_id, nom=nom:
            enregistrer_evenement_balcon(pid, nom, "sortie")
    ).pack(
        side="left",
        padx=(0, 8)
    )

    tk.Button(
        boutons,
        text=t("back_inside"),
        font=("Segoe UI", 9, "bold"),
        bg=BG,
        fg=BLUE,
        activebackground=BG,
        activeforeground=BLUE,
        relief="flat",
        cursor="hand2",
        command=lambda pid=plante_id, nom=nom:
            enregistrer_evenement_balcon(pid, nom, "retour")
    ).pack(
        side="left",
        padx=(0, 8)
    )

    tk.Button(
        boutons,
        text=t("past_exposure"),
        font=("Segoe UI", 9, "bold"),
        bg=BG,
        fg=SECONDARY,
        activebackground=BG,
        activeforeground=SECONDARY,
        relief="flat",
        cursor="hand2",
        command=lambda pid=plante_id, nom=nom:
            ouvrir_exposition_balcon_passee(pid, nom)
    ).pack(
        side="left",
        padx=(0, 8)
    )

    historique_disponible = plante_a_historique_mesures(plante_id)
    texte_bouton_historique = (
        t("history_measurements_button")
        if historique_disponible
        else t("history_shortcut_button")
    )
    fond_bouton_historique = LIGHT_BLUE if historique_disponible else BG
    couleur_bouton_historique = TEXT if historique_disponible else SECONDARY

    tk.Button(
        boutons,
        text=texte_bouton_historique,
        font=("Segoe UI", 9, "bold"),
        bg=fond_bouton_historique,
        fg=couleur_bouton_historique,
        activebackground=fond_bouton_historique,
        activeforeground=couleur_bouton_historique,
        relief="flat",
        cursor="hand2",
        command=lambda pid=plante_id:
            afficher_message_historique(pid)
    ).pack(
        side="left"
    )

    if capteur is not None:

        tk.Button(
            boutons,
            text=t("import_simple_history"),
            font=("Segoe UI", 9, "bold"),
            bg=LIGHT_GREEN,
            fg=GREEN,
            activebackground=LIGHT_GREEN,
            activeforeground=GREEN,
            relief="flat",
            cursor="hand2",
            command=lambda pid=plante_id, nom=nom:
                importer_historique_miflora_plante(pid, nom)
        ).pack(
            side="left",
            padx=(8, 0)
        )

    if capteur is None:

        tk.Button(
            boutons,
            text=t("associate_sensor"),
            font=("Segoe UI", 9, "bold"),
            bg=LIGHT_BLUE,
            fg=TEXT,
            activebackground=LIGHT_BLUE,
            activeforeground=TEXT,
            relief="flat",
            cursor="hand2",
            command=ouvrir_ajout_capteur
        ).pack(
            side="left",
            padx=(8, 0)
        )


# ============================================================
    from ui_action_flow import reflow_actions
    reflow_actions(boutons)

# CARTE METEO NETATMO
# ============================================================

def charger_cache_prevision_2h():
    try:
        data = lire_json(PREVISION_CACHE)
        if isinstance(data, dict):
            return data
    except RuntimeError:
        pass
    return None


def sauvegarder_cache_prevision_2h(data):
    if not isinstance(data, dict):
        return False
    try:
        PREVISION_CACHE.parent.mkdir(parents=True, exist_ok=True)
        ecrire_json(PREVISION_CACHE, data)
        return True
    except (OSError, RuntimeError):
        return False


def recuperer_prevision_2h_avec_cache():
    global prevision_2h_data, prevision_2h_error

    try:
        data = previsions_meteo.recuperer_prevision_2h()
        prevision_2h_data = data
        prevision_2h_error = None
        sauvegarder_cache_prevision_2h(data)
    except RuntimeError as probleme:
        prevision_2h_error = str(probleme)
        if prevision_2h_data is None:
            prevision_2h_data = charger_cache_prevision_2h()
    except Exception:
        prevision_2h_error = t("forecast_2h_unavailable")
        if prevision_2h_data is None:
            prevision_2h_data = charger_cache_prevision_2h()


def formater_prevision_valeur(valeur, unite=""):
    if valeur is None:
        return "—"
    try:
        if isinstance(valeur, float):
            if valeur.is_integer():
                return f"{int(valeur)}{unite}"
            return f"{valeur:.1f}{unite}"
        return f"{valeur}{unite}"
    except Exception:
        return f"{valeur}{unite}"


def afficher_prevision_2h(parent):
    bloc = tk.Frame(parent, bg=LIGHT_BLUE, highlightbackground=BORDER, highlightthickness=1)
    bloc.pack(fill="x", padx=20, pady=(12, 8))

    entete = tk.Frame(bloc, bg=LIGHT_BLUE)
    entete.pack(fill="x", padx=12, pady=(8, 2))

    tk.Label(entete, text=t("local_forecast_2h"), font=("Segoe UI", 11, "bold"), fg=BLUE, bg=LIGHT_BLUE).pack(side="left")

    source = prevision_2h_data.get("source", t("local_weather")) if prevision_2h_data else t("local_weather")
    tk.Label(entete, text=source, font=("Segoe UI", 8), fg=SECONDARY, bg=LIGHT_BLUE).pack(side="right")

    if not prevision_2h_data:
        message = prevision_2h_error or t("forecast_not_loaded")
        tk.Label(bloc, text=message, font=("Segoe UI", 9), fg=SECONDARY, bg=LIGHT_BLUE, anchor="w", wraplength=900, justify="left").pack(fill="x", padx=12, pady=(2, 10))
        return

    etat = etat_prevision(prevision_2h_data)
    if etat != "current":
        message = t("alerts_forecast_expired" if etat == "expired" else "alerts_forecast_unknown")
        tk.Label(bloc, text=message, font=("Segoe UI", 9), fg=SECONDARY, bg=LIGHT_BLUE,
                 anchor="w", wraplength=900, justify="left").pack(fill="x", padx=12, pady=(2, 10))
        return

    pluie = formater_prevision_valeur(prevision_2h_data.get("pluie_2h"), " mm")
    intensite = formater_prevision_valeur(prevision_2h_data.get("intensite_max"), " mm/h")
    temperature_debut = formater_prevision_valeur(prevision_2h_data.get("temperature_debut"), " °C")
    temperature_fin = formater_prevision_valeur(prevision_2h_data.get("temperature_fin"), " °C")
    temperature = f"{temperature_debut} → {temperature_fin}"
    vent = formater_prevision_valeur(prevision_2h_data.get("vent"), " km/h")
    rafale = formater_prevision_valeur(prevision_2h_data.get("rafale"), " km/h")
    ciel = prevision_2h_data.get("lumiere") or "—"

    from prevision_resume_ui import render
    render(bloc, [
        ('pluie_2h', t('rain_2h'), pluie, BLUE),
        ('pluie_intensite', t('forecast_intensity_label'), intensite, BLUE),
        ('temperature', t('temperature'), temperature, ORANGE),
        ('vent', t('wind'), vent, BLUE),
        ('rafale', t('gusts'), rafale, BLUE),
        ('ciel', t('sky'), ciel, TEXT),
    ], {'LIGHT_BLUE': LIGHT_BLUE, 'CARD': CARD, 'SECONDARY': SECONDARY})


    message = prevision_2h_data.get("message_pluie") or t("local_forecast_loaded")
    if prevision_2h_error:
        message += t("displayed_from_cache")

    tk.Label(bloc, text=message, font=("Segoe UI", 9, "bold"), fg=TEXT, bg=LIGHT_BLUE, anchor="w", wraplength=900, justify="left").pack(fill="x", padx=12, pady=(0, 10))


def charger_preferences_netatmo():
    preferences = {
        "noms": {},
        "ordre_favoris": []
    }

    try:
        if NETATMO_UI_CONFIG.exists():
            donnees = lire_json(NETATMO_UI_CONFIG)
            if isinstance(donnees, dict):
                preferences.update(donnees)
    except RuntimeError:
        pass

    if not isinstance(preferences.get("noms"), dict):
        preferences["noms"] = {}

    if not isinstance(preferences.get("ordre_favoris"), list):
        preferences["ordre_favoris"] = []

    return preferences


def sauvegarder_preferences_netatmo():
    try:
        ecrire_json(NETATMO_UI_CONFIG, netatmo_preferences)
        return True
    except (OSError, RuntimeError):
        return False


def id_station_netatmo(station):
    return station.get("id") or station.get("_id") or station.get("station_id")


def nom_station_netatmo(station):
    station_id = id_station_netatmo(station)
    nom_local = netatmo_preferences.get("noms", {}).get(station_id)
    return nom_local or station.get("nom") or t("public_station_default")


def trier_favoris_netatmo(stations):
    ordre = netatmo_preferences.get("ordre_favoris", [])
    rang = {station_id: index for index, station_id in enumerate(ordre)}
    return sorted(
        stations,
        key=lambda station: (
            rang.get(id_station_netatmo(station), 9999),
            station.get("distance_m") if station.get("distance_m") is not None else 999999
        )
    )


def deplacer_favori_netatmo(station_id, direction):
    if not station_id:
        return

    favoris = [id_station_netatmo(station) for station in netatmo_public_data if station.get("favorite")]
    favoris = [station for station in favoris if station]
    ordre = [station for station in netatmo_preferences.get("ordre_favoris", []) if station in favoris]

    for station in favoris:
        if station not in ordre:
            ordre.append(station)

    if station_id not in ordre:
        return

    index = ordre.index(station_id)
    nouveau = index + direction

    if nouveau < 0 or nouveau >= len(ordre):
        return

    ordre[index], ordre[nouveau] = ordre[nouveau], ordre[index]
    netatmo_preferences["ordre_favoris"] = ordre
    sauvegarder_preferences_netatmo()
    afficher_netatmo()


def ajouter_favori_netatmo_config(station_saisie, nom_local=""):
    station_id = normaliser_station_favorite(station_saisie)
    if not station_id:
        return False, t("netatmo_station_input_help")

    try:
        config = lire_json(LOCAL_CONFIG)
    except RuntimeError:
        config = {}

    netatmo_public = config.setdefault("netatmo_public", {})
    favoris = netatmo_public.setdefault("stations_favorites", [])
    if not isinstance(favoris, list):
        favoris = []

    favoris_normalises = []
    for favori in favoris:
        favori_normalise = normaliser_station_favorite(favori)
        if favori_normalise and favori_normalise not in favoris_normalises:
            favoris_normalises.append(favori_normalise)

    deja_present = station_id in favoris_normalises
    if not deja_present:
        favoris_normalises.append(station_id)

    netatmo_public["stations_favorites"] = favoris_normalises

    try:
        ecrire_json(LOCAL_CONFIG, config)
    except RuntimeError:
        return False, t("netatmo_favorite_save_failed")

    if nom_local.strip():
        netatmo_preferences.setdefault("noms", {})[station_id] = nom_local.strip()
        sauvegarder_preferences_netatmo()

    if station_id not in netatmo_preferences.get("ordre_favoris", []):
        netatmo_preferences.setdefault("ordre_favoris", []).append(station_id)
        sauvegarder_preferences_netatmo()

    if deja_present:
        return True, t("netatmo_favorite_already_exists")

    return True, t("netatmo_favorite_added")


def renommer_station_netatmo(station):
    station_id = id_station_netatmo(station)
    if not station_id:
        messagebox.showinfo(t("netatmo"), t("netatmo_station_no_local_id"), parent=root)
        return

    fenetre = tk.Toplevel(root)
    fenetre.title(t("rename_station_title"))
    fenetre.configure(bg=CARD)
    fenetre.resizable(False, False)
    fenetre.transient(root)
    fenetre.grab_set()

    tk.Label(
        fenetre,
        text=t("local_station_name"),
        bg=CARD,
        fg=TEXT,
        font=("Segoe UI", 9, "bold")
    ).pack(anchor="w", padx=20, pady=(15, 3))

    entree = tk.Entry(
        fenetre,
        width=45,
        bg=BG,
        fg=TEXT,
        insertbackground=TEXT
    )
    entree.pack(padx=20, fill="x")
    entree.insert(0, nom_station_netatmo(station))

    erreur = tk.StringVar()
    tk.Label(fenetre, textvariable=erreur, bg=CARD, fg=RED).pack(padx=20, pady=8)

    def enregistrer():
        nouveau_nom = entree.get().strip()
        if not nouveau_nom:
            erreur.set(t('interface_text_3421'))
            return
        netatmo_preferences.setdefault("noms", {})[station_id] = nouveau_nom
        sauvegarder_preferences_netatmo()
        fenetre.destroy()
        afficher_netatmo()

    boutons = tk.Frame(fenetre, bg=CARD)
    boutons.pack(fill="x", pady=(0, 10))

    tk.Button(
        boutons,
        text=t("save"),
        command=enregistrer,
        bg=LIGHT_GREEN,
        fg=TEXT,
        activebackground=LIGHT_GREEN,
        relief="flat",
        cursor="hand2"
    ).pack(side="right", padx=20, pady=10)

    tk.Button(
        boutons,
        text=t("cancel"),
        command=fenetre.destroy,
        bg=BG,
        fg=TEXT,
        relief="flat",
        cursor="hand2"
    ).pack(side="left", padx=20, pady=10)

    entree.focus_set()
    entree.selection_range(0, "end")


def basculer_section_netatmo(cle):
    netatmo_sections_ouvertes[cle] = not netatmo_sections_ouvertes.get(cle, True)
    afficher_netatmo()


def creer_titre_netatmo_repliable(parent, cle, titre, sous_titre=None, nombre=None):
    ouvert = netatmo_sections_ouvertes.get(cle, True)
    libelle = ("▼ " if ouvert else "▶ ") + titre
    if nombre is not None:
        libelle += f" ({nombre})"

    bouton = tk.Button(
        parent,
        text=libelle,
        command=lambda: basculer_section_netatmo(cle),
        font=("Segoe UI", 14, "bold"),
        fg=TEXT,
        bg=CARD,
        activebackground=CARD,
        activeforeground=TEXT,
        relief="flat",
        cursor="hand2",
        anchor="w"
    )
    bouton.pack(fill="x", padx=16, pady=(18, 2))

    if sous_titre:
        tk.Label(
            parent,
            text=sous_titre,
            font=("Segoe UI", 9),
            fg=SECONDARY,
            bg=CARD,
            anchor="w",
            wraplength=900,
            justify="left"
        ).pack(fill="x", padx=20, pady=(0, 6))

    return ouvert


def formater_nombre(valeur, unite=""):

    if valeur is None:
        return "—"

    try:

        if isinstance(valeur, float):
            return f"{valeur:.1f}{unite}"

        return f"{valeur}{unite}"

    except Exception:
        return f"{valeur}{unite}"


NETATMO_LIBELLES_BRUTS = {
    "Temperature": t('series_temperature_short'),
    "Humidity": t('series_soil_humidity_short'),
    "Pressure": t('canonical_pressure'),
    "CO2": "CO₂",
    "Noise": t('canonical_noise'),
    "WindStrength": t('canonical_wind'),
    "WindAngle": t('interface_text_3514'),
    "GustStrength": t('canonical_gust'),
    "GustAngle": t('canonical_gust_angle'),
    "Rain": t('canonical_rain_now'),
    "sum_rain_1": t('canonical_rain_hour'),
    "sum_rain_24": t('canonical_rain_day'),
    "min_temp": t('interface_text_3520'),
    "max_temp": t('interface_text_3521'),
    "date_min_temp": "Date temp. min",
    "date_max_temp": "Date temp. max",
    "time_utc": t('interface_text_3524'),
    "time": t('interface_text_3525')
}


NETATMO_UNITES_BRUTES = {
    "Temperature": " °C",
    "min_temp": " °C",
    "max_temp": " °C",
    "Humidity": " %",
    "Pressure": " hPa",
    "CO2": " ppm",
    "Noise": " dB",
    "WindStrength": " km/h",
    "GustStrength": " km/h",
    "WindAngle": "°",
    "GustAngle": "°",
    "Rain": " mm",
    "sum_rain_1": " mm",
    "sum_rain_24": " mm"
}


NETATMO_CHAMPS_AFFICHES = {
    "Temperature",
    "Humidity",
    "Pressure",
    "CO2",
    "Noise",
    "WindStrength",
    "WindAngle",
    "GustStrength",
    "Rain",
    "sum_rain_1",
    "sum_rain_24",
    "time"
}


def formater_valeur_netatmo(cle, valeur):

    if valeur is None:
        return "—"

    if cle in {
        "date_min_temp",
        "date_max_temp",
        "time",
        "time_utc"
    }:

        date_lisible = netatmo.convertir_date(valeur)

        if date_lisible:
            return date_lisible

    unite = NETATMO_UNITES_BRUTES.get(cle, "")

    if isinstance(valeur, float):
        return f"{valeur:.1f}{unite}"

    return f"{valeur}{unite}"


def creer_titre_section(parent, titre):

    tk.Label(
        parent,
        text=titre,
        font=("Segoe UI", 9, "bold"),
        fg=SECONDARY,
        bg=CARD,
        anchor="w"
    ).pack(
        fill="x",
        padx=15,
        pady=(8, 2)
    )


def style_valeur_netatmo(titre, valeur):

    valeur_txt = str(valeur)

    if valeur_txt in ("—", t('interface_text_4100'), t('interface_text_5146')):
        return CARD, SECONDARY

    titre_min = titre.lower()

    if "pluie" in titre_min or "☔" in titre_min or "🌧" in titre_min:
        return CARD, BLUE

    if "vent" in titre_min or "rafale" in titre_min or "direction" in titre_min or "💨" in titre_min or "🧭" in titre_min:
        return CARD, "#16898D"

    if "temp" in titre_min or "🌡" in titre_min:
        return CARD, ORANGE

    if "humid" in titre_min or "💧" in titre_min:
        return CARD, GREEN

    if "pression" in titre_min or "pressure" in titre_min or "🔵" in titre_min:
        return CARD, BLUE

    if "co₂" in titre_min or "co2" in titre_min or "🌬" in titre_min:
        return CARD, BLUE

    if "bruit" in titre_min or "noise" in titre_min or "sound" in titre_min or "🔊" in titre_min:
        return CARD, SECONDARY

    return CARD, TEXT


def creer_valeur_netatmo(parent, titre, valeur):
    fond, couleur = style_valeur_netatmo(titre, valeur)
    bloc = tk.Frame(parent, bg=fond, highlightbackground=BORDER, highlightthickness=1)
    bloc.pack(side='left', expand=True, fill='both', padx=4)
    absent = str(valeur) in ('—', t('interface_text_4100'), t('interface_text_5146'))
    value_label = tk.Label(bloc, text=valeur, font=('Segoe UI',9 if absent else 14,'bold'),
                           fg=couleur, bg=fond, width=1, wraplength=180, justify='center')
    value_label.pack(fill='x', padx=6, pady=(6,0))
    from meteo_synthese import dessiner_picto, cle_picto
    heading = tk.Frame(bloc,bg=fond)
    heading.pack(padx=6,pady=(2,5))
    dessiner_picto(heading,cle_picto(titre),couleur,fond)
    label = titre
    while label and not label[0].isalnum():label=label[1:]
    title_label=tk.Label(heading,text=label,font=('Segoe UI',9,'bold'),fg=TEXT,bg=fond,
                         wraplength=150,justify='left',anchor='w')
    title_label.pack(side='left')
    previous=[None]
    def adapt(event):
        width=max(60,event.width-14)
        if previous[0]==width:return
        previous[0]=width
        value_label.configure(wraplength=width)
        title_label.configure(wraplength=max(45,width-36))
    bloc.bind('<Configure>',adapt)
    return bloc


def creer_ligne_netatmo_compacte(parent, valeurs, colonnes=4):
    if not valeurs:return
    from tkinter import font as tkfont
    ligne=tk.Frame(parent,bg=CARD)
    ligne.pack(fill='x',padx=12,pady=(0,8))
    tiles=[]
    for titre,valeur in valeurs:
        tile=creer_valeur_netatmo(ligne,titre,valeur)
        tile.pack_forget();tiles.append(tile)
    previous=[None]
    def adapt(event=None):
        width=ligne.winfo_width()
        if width<2:return
        minimum=max(170,tkfont.Font(ligne,font=('Segoe UI',14,'bold')).measure('1000 hPa')+48)
        columns=min(max(1,colonnes),len(tiles),max(1,width//minimum))
        signature=(width,columns)
        if previous[0]==signature:return
        previous[0]=signature
        for col in range(max(1,colonnes)):
            ligne.columnconfigure(col,weight=1 if col<columns else 0,
                                  uniform='station' if col<columns else '')
        for index,tile in enumerate(tiles):
            tile.grid(row=index//columns,column=index%columns,sticky='nsew',padx=4,pady=3)
    ligne.bind('<Configure>',adapt);adapt()
    return ligne


def contient_mesure(mesures, cles):

    return any(
        mesures.get(cle) is not None
        for cle in cles
    )


def creer_badge_netatmo(parent, texte, fond, couleur):
    tk.Label(
        parent,
        text=texte,
        font=("Segoe UI", 8, "bold"),
        fg=couleur,
        bg=fond,
        padx=8,
        pady=3
    ).pack(side="left", padx=(0, 6))


def libelle_capteur_public(disponible, present):
    if disponible:
        return "dispo"
    if present:
        return t('interface_text_3764')
    return "absent"


def adresse_station_netatmo(station):
    mesures = station.get("mesures", {}) if isinstance(station, dict) else {}
    brut = mesures.get("brut") if isinstance(mesures, dict) else None
    place = brut.get("place", {}) if isinstance(brut, dict) else {}

    rue = place.get("street")
    ville = place.get("city")

    morceaux = []
    if rue:
        morceaux.append(str(rue))
    if ville:
        morceaux.append(str(ville))

    if morceaux:
        return " · ".join(morceaux)

    latitude = station.get("latitude")
    longitude = station.get("longitude")
    if latitude is not None and longitude is not None:
        return t('interface_text_3788').format(v0=latitude, v1=longitude)

    return t('interface_text_3784')


def resume_station_publique(mesures):
    morceaux = []
    temperature = formater_nombre(mesures.get("temperature"), " °C")
    humidite = formater_nombre(mesures.get("humidite"), " %")

    if temperature != "—":
        morceaux.append(t('interface_text_3799').format(v0=temperature))
    if humidite != "—":
        morceaux.append(t('interface_text_3801').format(v0=humidite))

    pluie_dispo = any(mesures.get(cle) is not None for cle in ("pluie", "pluie_1h", "pluie_24h"))
    vent_dispo = any(mesures.get(cle) is not None for cle in ("vent", "rafale", "direction_vent", "direction_rafale"))

    morceaux.append("pluie " + libelle_capteur_public(pluie_dispo, bool(mesures.get("pluviometre"))))
    morceaux.append("vent " + libelle_capteur_public(vent_dispo, bool(mesures.get("anemometre"))))

    return " · ".join(morceaux)


def creer_bloc_netatmo(parent, element):

    nom = element.get("nom") or t('interface_text_3814')
    type_element = element.get("type") or t('plant_health_unknown')
    mesures = element.get("mesures", {})

    bloc = tk.Frame(
        parent,
        bg=CARD,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    bloc.pack(
        fill="x",
        padx=20,
        pady=6
    )

    # --------------------------------------------------------
    # Nom
    # --------------------------------------------------------

    entete = tk.Frame(
        bloc,
        bg=CARD
    )

    entete.pack(
        fill="x",
        padx=15,
        pady=(10, 5)
    )

    tk.Label(
        entete,
        text=f"🌦️ {nom}",
        font=("Segoe UI", 12, "bold"),
        fg=TEXT,
        bg=CARD
    ).pack(
        side="left"
    )

    tk.Label(
        entete,
        text=type_element,
        font=("Segoe UI", 8),
        fg=SECONDARY,
        bg=CARD
    ).pack(
        side="left",
        padx=10
    )

    brut = mesures.get("brut", {})

    creer_titre_section(
        bloc,
        t('interface_text_3865')
    )

    creer_ligne_netatmo_compacte(
        bloc,
        [
        (
            t('temperature'),
            formater_nombre(
                mesures.get("temperature"),
                " °C"
            )
        ),
        (
            t('interface_text_2665'),
            formater_nombre(
                mesures.get("humidite"),
                " %"
            )
        ),
        (
            t('interface_text_4456'),
            formater_nombre(
                mesures.get("pression"),
                " hPa"
            )
        )
        ]
    )

    if contient_mesure(mesures, ("co2", "bruit")):

        creer_titre_section(
            bloc,
            t('interface_text_3905')
        )

        creer_ligne_netatmo_compacte(
            bloc,
            [
            (
                "🌬️ CO₂",
                formater_nombre(
                    mesures.get("co2"),
                    " ppm"
                )
            ),
            (
                t('interface_text_3913'),
                formater_nombre(
                    mesures.get("bruit"),
                    " dB"
                )
            )
            ]
        )

    if contient_mesure(
        mesures,
        ("pluie", "pluie_1h", "pluie_24h")
    ):

        creer_titre_section(
            bloc,
            t('interface_text_3929')
        )

        creer_ligne_netatmo_compacte(
            bloc,
            [
            (
                t('interface_text_3936'),
                formater_nombre(
                    mesures.get("pluie"),
                    " mm"
                )
            ),
            (
                t('weather_rain_period_1h'),
                formater_nombre(
                    mesures.get("pluie_1h"),
                    " mm"
                )
            ),
            (
                t('weather_rain_period_24h'),
                formater_nombre(
                    mesures.get("pluie_24h"),
                    " mm"
                )
            )
            ]
        )

    if contient_mesure(mesures, ('pluie', 'pluie_1h', 'pluie_24h')):
        tk.Label(bloc, text=t('weather_rain_period_help'), font=('Segoe UI', 8),
                 fg=SECONDARY, bg=CARD, anchor='w', justify='left', wraplength=700).pack(fill='x', padx=15, pady=(0, 7))

    if contient_mesure(
        mesures,
        ("vent", "rafale", "direction_vent")
    ):

        creer_titre_section(
            bloc,
            t('canonical_wind')
        )

        creer_ligne_netatmo_compacte(
            bloc,
            [
            (
                t('wind'),
                formater_nombre(
                    mesures.get("vent"),
                    " km/h"
                )
            ),
            (
                t('interface_text_4488'),
                formater_nombre(
                    mesures.get("rafale"),
                    " km/h"
                )
            ),
            (
                t('interface_text_4495'),
                formater_nombre(
                    mesures.get("direction_vent"),
                    "°"
                )
            )
            ]
        )

    # Keep freshness visible; technical dates and raw fields are optional details.
    stamp = mesures.get("date_mesure")
    if stamp:
        tk.Label(bloc, text=t('home_weather_reading').format(value=stamp),
                 font=("Segoe UI", 8), fg=SECONDARY, bg=CARD,
                 anchor="w").pack(fill="x", padx=15, pady=(2, 4))

    details = []
    for key, label in (("date_max_temp", "home_weather_max_time"),
                       ("date_min_temp", "home_weather_min_time")):
        if mesures.get(key):
            details.append((t(label), mesures[key]))
    for key in sorted(brut):
        if key not in NETATMO_CHAMPS_AFFICHES and brut[key] is not None:
            details.append((NETATMO_LIBELLES_BRUTS.get(key, key),
                            formater_valeur_netatmo(key, brut[key])))
    if details:
        detail_frame = tk.Frame(bloc, bg=CARD)
        def toggle_details():
            if detail_frame.winfo_manager():
                detail_frame.pack_forget()
                detail_button.configure(text="▶ " + t('home_weather_details'))
            else:
                detail_frame.pack(fill="x", padx=0, pady=(0, 4))
                detail_button.configure(text="▼ " + t('home_weather_details'))
        detail_button = tk.Button(bloc, text="▶ " + t('home_weather_details'),
                                  command=toggle_details, bg=CARD, fg=TEXT,
                                  activebackground=CARD, activeforeground=TEXT,
                                  relief="flat", anchor="w", cursor="hand2")
        detail_button.pack(fill="x", padx=12, pady=(0, 4))
        for index in range(0, len(details), 4):
            creer_ligne_netatmo_compacte(detail_frame, details[index:index + 4])


def creer_bloc_station_publique(parent, station):

    mesures = station.get("mesures", {})
    distance = station.get("distance_m")
    favorite = station.get("favorite")
    station_id = id_station_netatmo(station)

    fond_carte = CARD
    fond_entete = CARD

    bloc = tk.Frame(
        parent,
        bg=fond_carte,
        highlightbackground=BLUE if favorite else BORDER,
        highlightthickness=2 if favorite else 1
    )

    bloc.pack(
        fill="x",
        padx=20,
        pady=(8 if favorite else 6)
    )

    entete = tk.Frame(
        bloc,
        bg=fond_entete
    )

    entete.pack(
        fill="x",
        padx=10,
        pady=(10, 6)
    )

    distance_txt = (
        f"{distance:.0f} m"
        if distance is not None
        else t('interface_text_4085')
    )

    pluie_txt = formater_nombre(
        mesures.get("pluie"),
        " mm"
    )

    if pluie_txt == "—" and mesures.get("pluviometre"):
        pluie_txt = t('interface_text_4100')
    elif pluie_txt == "—":
        pluie_txt = t('interface_text_5146')

    vent_txt = formater_nombre(
        mesures.get("vent"),
        " km/h"
    )

    if vent_txt == "—" and mesures.get("anemometre"):
        vent_txt = t('interface_text_4100')
    elif vent_txt == "—":
        vent_txt = t('interface_text_5146')

    pluie_1h_txt = formater_nombre(
        mesures.get("pluie_1h"),
        " mm"
    )

    if pluie_1h_txt == "—" and mesures.get("pluviometre"):
        pluie_1h_txt = t('interface_text_4100')
    elif pluie_1h_txt == "—":
        pluie_1h_txt = t('interface_text_5146')

    pluie_24h_txt = formater_nombre(
        mesures.get("pluie_24h"),
        " mm"
    )

    if pluie_24h_txt == "—" and mesures.get("pluviometre"):
        pluie_24h_txt = t('interface_text_4100')
    elif pluie_24h_txt == "—":
        pluie_24h_txt = t('interface_text_5146')

    rafale_txt = formater_nombre(
        mesures.get("rafale"),
        " km/h"
    )

    if rafale_txt == "—" and mesures.get("anemometre"):
        rafale_txt = t('interface_text_4100')
    elif rafale_txt == "—":
        rafale_txt = t('interface_text_5146')

    direction_txt = formater_nombre(
        mesures.get("direction_vent"),
        "°"
    )

    if direction_txt == "—" and mesures.get("anemometre"):
        direction_txt = t('interface_text_4100')
    elif direction_txt == "—":
        direction_txt = t('interface_text_5146')

    direction_rafale_txt = formater_nombre(
        mesures.get("direction_rafale"),
        "°"
    )

    if direction_rafale_txt == "—" and mesures.get("anemometre"):
        direction_rafale_txt = t('interface_text_4100')
    elif direction_rafale_txt == "—":
        direction_rafale_txt = t('interface_text_5146')

    titre_station = t('interface_text_4158_more') if favorite else t('interface_text_4158')

    bloc_titre = tk.Frame(entete, bg=fond_entete)
    bloc_titre.pack(fill="x")

    tk.Label(
        bloc_titre,
        text=f"{titre_station} · {nom_station_netatmo(station)}",
        font=("Segoe UI", 13, "bold"),
        fg=TEXT,
        bg=fond_entete,
        anchor="w"
    ).pack(
        side="left",
        fill="x",
        expand=True
    )

    adresse_txt = adresse_station_netatmo(station)
    tk.Label(
        entete,
        text=f"📍 {adresse_txt}",
        font=("Segoe UI", 9),
        fg=SECONDARY,
        bg=fond_entete,
        anchor="w",
        wraplength=900,
        justify="left"
    ).pack(fill="x", pady=(4, 0))

    if favorite:
        tk.Button(
            bloc_titre,
            text=t("rename"),
            command=lambda s=station: renommer_station_netatmo(s),
            bg=CARD,
            fg=BLUE,
            activebackground=CARD,
            relief="flat",
            cursor="hand2"
        ).pack(side="right", padx=(6, 0))

        tk.Button(
            bloc_titre,
            text="↓",
            command=lambda sid=station_id: deplacer_favori_netatmo(sid, 1),
            bg=CARD,
            fg=TEXT,
            relief="flat",
            cursor="hand2"
        ).pack(side="right", padx=(6, 0))

        tk.Button(
            bloc_titre,
            text="↑",
            command=lambda sid=station_id: deplacer_favori_netatmo(sid, -1),
            bg=CARD,
            fg=TEXT,
            relief="flat",
            cursor="hand2"
        ).pack(side="right")

    ligne_infos = tk.Frame(entete, bg=fond_entete)
    ligne_infos.pack(fill="x", pady=(6, 0))

    creer_badge_netatmo(ligne_infos, distance_txt, CARD, SECONDARY)

    pluie_dispo = any(mesures.get(cle) is not None for cle in ("pluie", "pluie_1h", "pluie_24h"))
    vent_dispo = any(mesures.get(cle) is not None for cle in ("vent", "rafale", "direction_vent", "direction_rafale"))

    creer_badge_netatmo(
        ligne_infos,
        t('interface_text_4230') + libelle_capteur_public(pluie_dispo, bool(mesures.get("pluviometre"))),
        LIGHT_BLUE if pluie_dispo else BG,
        BLUE if pluie_dispo else SECONDARY
    )
    creer_badge_netatmo(
        ligne_infos,
        t('interface_text_4236') + libelle_capteur_public(vent_dispo, bool(mesures.get("anemometre"))),
        LIGHT_BLUE if vent_dispo else BG,
        BLUE if vent_dispo else SECONDARY
    )

    tk.Label(
        bloc,
        text=resume_station_publique(mesures),
        font=("Segoe UI", 9),
        fg=SECONDARY,
        bg=fond_carte,
        anchor="w",
        wraplength=950,
        justify="left"
    ).pack(fill="x", padx=14, pady=(0, 8))

    creer_ligne_netatmo_compacte(
        bloc,
        [
        (
            t('temperature'),
            formater_nombre(
                mesures.get("temperature"),
                " °C"
            )
        ),
        (
            t('interface_text_2665'),
            formater_nombre(
                mesures.get("humidite"),
                " %"
            )
        ),
        (
            "🌧️ Pluie",
            pluie_txt
        ),
        (
            "☔ 1 h",
            pluie_1h_txt
        )
        ]
    )

    creer_ligne_netatmo_compacte(
        bloc,
        [
        (
            "🌧️ 24 h",
            pluie_24h_txt
        ),
        (
            "💨 Vent",
            vent_txt
        ),
        (
            "🌪️ Rafale",
            rafale_txt
        ),
        (
            "🧭 Direction",
            direction_txt
        ),
        (
            "🌪️ Dir. rafale",
            direction_rafale_txt
        )
        ]
    )


def source_station_netatmo(station, privee=False):
    if privee:
        return station.get("nom") or t('interface_text_4315')
    return nom_station_netatmo(station)


def choisir_mesure_netatmo(cle, unite=""):
    from meteo_synthese import choisir_mesure
    return choisir_mesure(cle, netatmo_data, netatmo_public_data,
                          nom_station_netatmo, formater_nombre, unite)


def creer_tuile_synthese_netatmo(parent, titre, info, couleur_fond, couleur):
    fond_auto, couleur_auto = style_valeur_netatmo(titre, info["texte"])
    if info["etat"] == "ok":
        couleur_fond = fond_auto
        couleur = couleur_auto
    else:
        couleur_fond = BG
        couleur = SECONDARY

    bloc = tk.Frame(
        parent,
        bg=couleur_fond,
        highlightbackground=BORDER,
        highlightthickness=1
    )
    tuiles = getattr(parent, "tuiles_meteo", [])
    tuiles.append(bloc)
    parent.tuiles_meteo = tuiles

    previous_layout=[None]
    def disposer(event=None):
        colonnes = 4 if parent.winfo_width() >= 800 else 2 if parent.winfo_width() >= 400 else 1
        signature=(colonnes,len(parent.tuiles_meteo))
        if previous_layout[0]==signature:return
        previous_layout[0]=signature
        for colonne in range(4):
            parent.grid_columnconfigure(colonne, weight=1 if colonne < colonnes else 0)
        for index, tuile in enumerate(parent.tuiles_meteo):
            tuile.grid(row=index // colonnes, column=index % colonnes,
                       sticky="nsew", padx=4, pady=4)

    parent.bind("<Configure>", disposer)
    disposer()

    from meteo_synthese import dessiner_picto
    entete=tk.Frame(bloc,bg=couleur_fond)
    entete.pack(pady=(7,0))
    dessiner_picto(entete,info['cle'],couleur,couleur_fond)
    titre_sans_emoji=titre
    while titre_sans_emoji and not titre_sans_emoji[0].isalnum():
        titre_sans_emoji=titre_sans_emoji[1:]
    tk.Label(entete,text=titre_sans_emoji,font=('Segoe UI',10,'bold'),
             fg=couleur,bg=couleur_fond).pack(side='left')

    tk.Label(
        bloc,
        text=info["texte"],
        font=("Segoe UI", 14, "bold") if info["etat"] == "ok" else ("Segoe UI", 9, "bold"),
        fg=couleur,
        bg=couleur_fond,
        wraplength=135,
        justify="center"
    ).pack(pady=(2, 0))

    if info.get('source'):
        tk.Label(bloc,text=t('weather_measurement_source').format(source=info['source']),
                 font=('Segoe UI',8),fg=SECONDARY,bg=couleur_fond,
                 wraplength=185,justify='center').pack(pady=(0,5))
    if info.get('explication'):
        tk.Label(bloc,text=info['explication'],font=('Segoe UI',8),fg=SECONDARY,
                 bg=couleur_fond,wraplength=185,justify='center').pack(pady=(0,8))
    # Un horaire absent n'est pas un relevé « jamais ».
    if info['etat']=='ok' and info.get('date'):
        tk.Label(bloc,text=t('weather_measurement_time').format(date=formater_date(info['date'])),
                 font=('Segoe UI',8),fg=SECONDARY,bg=couleur_fond,
                 wraplength=185,justify='center').pack(pady=(0,8))


def afficher_synthese_netatmo(parent):
    if not netatmo_data and not netatmo_public_data:
        # Un accueil sans station conserve un bloc explicite de prévision météo.
        afficher_prevision_2h(parent)
        return

    items = [
        {'title': t(key), 'info': choisir_mesure_netatmo(field, unit), 'color': color}
        for key, field, unit, color in [
            ('temperature', 'temperature', ' °C', ORANGE),
            ('interface_text_2665', 'humidite', ' %', GREEN),
            ('interface_text_4456', 'pression', ' hPa', BLUE),
            ('weather_rain_period_1h', 'pluie_1h', ' mm', BLUE),
            ('weather_rain_period_24h', 'pluie_24h', ' mm', BLUE),
            ('wind', 'vent', ' km/h', BLUE),
            ('interface_text_4488', 'rafale', ' km/h', BLUE),
            ('interface_text_4495', 'direction_vent', '°', TEXT),
        ]
    ]

    from meteo_pluie import derniere_pluie
    import sqlite3
    try:
        dernier = derniere_pluie(DATA_DIR / 'netatmo_pluie.sqlite3')
    except sqlite3.Error:
        dernier = None
    texte_pluie = t('weather_rain_history_empty')
    if dernier:
        date, mm, source, periode = dernier
        texte_pluie = t('weather_rain_history_last').format(date=date.replace('T', ' '), mm=mm, source=source, periode='1 h' if periode == 'pluie_1h' else '24 h')
    from meteo_resume_ui import render
    return render(parent, items, {'BG': BG, 'CARD': CARD, 'TEXT': TEXT,
                  'SECONDARY': SECONDARY, 'BORDER': BORDER, 'GREEN': GREEN, 'BLUE': BLUE},
                  title=t('local_weather_summary'), subtitle=t('best_netatmo_source'),
                  format_date=formater_date, history_title=t('weather_rain_history_title'),
                  history_text=texte_pluie, history_scope=t('weather_rain_history_scope'))



def creer_titre_netatmo_liste(parent, titre, sous_titre=None):

    tk.Label(
        parent,
        text=titre,
        font=("Segoe UI", 14, "bold"),
        fg=TEXT,
        bg=CARD,
        anchor="w"
    ).pack(
        fill="x",
        padx=20,
        pady=(18, 2)
    )

    if sous_titre:

        tk.Label(
            parent,
            text=sous_titre,
            font=("Segoe UI", 9),
            fg=SECONDARY,
            bg=CARD,
            anchor="w",
            wraplength=900,
            justify="left"
        ).pack(
            fill="x",
            padx=20,
            pady=(0, 6)
        )


def synchroniser_historique_netatmo(resultats):
    """Optional history runs after the existing Netatmo authentication flow."""
    if os.environ.get('BOTANEO_DEMO') == '1':
        return
    try:
        import requests
        import time
        from netatmo_history_core import sync_known_station
        sources=resultats.get('privees', {})
        stations=sources.get('data')
        if sources.get('error') or stations is None:
            return
        sync_known_station(DATA_DIR / 'netatmo_interieur_export.sqlite3',netatmo,stations,int(time.time()),requests.get)
    except Exception as exc:
        # Optional environmental history cannot block local plant functions.
        support_diagnostic.exception(type(exc),exc.__traceback__,'netatmo_history')


def programmer_historique_netatmo():
    """When open, use the normal guarded weather refresh about once an hour."""
    if os.environ.get('BOTANEO_DEMO') != '1':
        actualiser_netatmo_seul()
        root.after(60*60*1000,programmer_historique_netatmo)


def actualiser_netatmo_seul():
    global netatmo_loading
    if netatmo_loading or str(sync_button['state']) == 'disabled':
        return
    netatmo_loading = True
    sync_button.config(state='disabled')
    netatmo_status_var.set(t("netatmo_refreshing"))
    def terminer(resultats):
        global netatmo_loading
        try:
            appliquer_resultats_meteo(resultats)
            # La prévision nourrit aussi les alertes : reconstruire tout l’accueil.
            actualiser_interface()
        finally:
            netatmo_loading = False
            sync_button.config(state='normal')
    def charger():
        resultats = recuperer_sources(netatmo)
        synchroniser_historique_netatmo(resultats)
        recuperer_prevision_2h_avec_cache()
        root.after(0, terminer, resultats)
    threading.Thread(target=charger, daemon=True).start()



def afficher_netatmo():

    # --------------------------------------------------------
    # Nettoyage
    # --------------------------------------------------------

    for widget in netatmo_frame.winfo_children():
        widget.destroy()

    # --------------------------------------------------------
    # Titre
    # --------------------------------------------------------

    titre_frame = tk.Frame(
        netatmo_frame,
        bg=CARD
    )

    titre_frame.pack(
        fill="x",
        padx=20,
        pady=(15, 5)
    )

    tk.Label(
        titre_frame,
        text=t("netatmo_title"),
        font=("Segoe UI", 16, "bold"),
        fg=TEXT,
        bg=CARD
    ).pack(
        side="left"
    )

    tk.Label(
        titre_frame,
        textvariable=netatmo_status_var,
        font=("Segoe UI", 9, "bold"),
        fg=GREEN,
        bg=CARD
    ).pack(
        side="right"
    )

    tk.Button(titre_frame, text=t("refresh_netatmo"), command=actualiser_netatmo_seul,
              bg=LIGHT_BLUE, fg=BLUE, relief="flat", cursor="hand2").pack(side="right", padx=12)

    # --------------------------------------------------------
    # Dernière synchronisation
    # --------------------------------------------------------

    tk.Label(
        netatmo_frame,
        textvariable=netatmo_date_var,
        font=("Segoe UI", 8),
        fg=SECONDARY,
        bg=CARD,
        anchor="w"
    ).pack(
        fill="x",
        padx=20
    )

    afficher_prevision_2h(netatmo_frame)

    # --------------------------------------------------------
    # Pas encore de données
    # --------------------------------------------------------

    if not netatmo_data and not netatmo_public_data:

        tk.Label(
            netatmo_frame,
            text=t("netatmo_no_data"),
            font=("Segoe UI", 10),
            fg=SECONDARY,
            bg=CARD
        ).pack(
            pady=25
        )

        return

    # --------------------------------------------------------
    # Stations
    # --------------------------------------------------------

    equipements_prives_ouverts = True

    if netatmo_data:

        equipements_prives_ouverts = creer_titre_netatmo_repliable(
            netatmo_frame,
            "equipements_prives",
            t('interface_text_4659'),
            None,
            len(netatmo_data)
        )

    if not equipements_prives_ouverts:
        station_iterable = []
    else:
        station_iterable = netatmo_data

    for station in station_iterable:

        station_element = {
            "nom": station.get("nom"),
            "type": station.get("type"),
            "mesures": station.get("mesures", {})
        }

        creer_bloc_netatmo(
            netatmo_frame,
            station_element
        )

        for module in station.get("modules", []):

            module_element = {
                "nom": module.get("nom"),
                "type": module.get("type"),
                "mesures": module.get("mesures", {})
            }

            creer_bloc_netatmo(
                netatmo_frame,
                module_element
            )

    stations_favorites = [
        station
        for station in netatmo_public_data
        if station.get("favorite")
    ]

    stations_proches = [
        station
        for station in netatmo_public_data
        if not station.get("favorite")
    ]

    stations_favorites = trier_favoris_netatmo(stations_favorites)

    if stations_favorites:

        favoris_ouverts = creer_titre_netatmo_repliable(
            netatmo_frame, "favoris_details",
            t('interface_text_4707'), None, len(stations_favorites)
        )

        for station_publique in (stations_favorites if favoris_ouverts else []):

            creer_bloc_station_publique(
                netatmo_frame,
                station_publique
            )

    stations_proches_ouvertes = creer_titre_netatmo_repliable(
        netatmo_frame,
        "stations_proches",
        t('interface_text_4721'),
        t('interface_text_4728'),
        len(stations_proches)
    )

    if not stations_proches_ouvertes:
        return

    if not stations_proches:

        tk.Label(
            netatmo_frame,
            text=(
                t('interface_text_4740')
            ),
            font=("Segoe UI", 9),
            fg=SECONDARY,
            bg=CARD,
            anchor="w",
            wraplength=900,
            justify="left"
        ).pack(
            fill="x",
            padx=20,
            pady=(0, 10)
        )

    for station_publique in stations_proches:

        creer_bloc_station_publique(
            netatmo_frame,
            station_publique
        )


# ============================================================
# SYNCHRONISATION
# ============================================================

def afficher_etape_netatmo(texte, progression=None):

    sync_detail_var.set(texte)

    if progression is not None:

        sync_progress_var.set(
            t('interface_text_4767').format(v0=progression)
        )

    root.update_idletasks()


def resume_acquisition_miflora(resultat_miflora):
    resultats = resultat_miflora.get("resultats") or []
    if not resultats:
        return None

    nouvelles_pc = sum(1 for resultat in resultats if resultat.get("mesure"))
    nouvelles_pi = sum(resultat.get("raspberry_current_added", 0) or 0 for resultat in resultats)
    historiques_pi = sum(resultat.get("raspberry_added", 0) or 0 for resultat in resultats)
    attente_pi = sum(1 for resultat in resultats if resultat.get("collect_accepted") is True and not resultat.get("raspberry_current_added", 0) and not resultat.get("mesure"))

    lignes = []
    if nouvelles_pc or nouvelles_pi:
        morceaux = []
        if nouvelles_pi:
            morceaux.append(t('interface_text_4787').format(v0=nouvelles_pi))
        if nouvelles_pc:
            morceaux.append(t('interface_text_4789').format(v0=nouvelles_pc))
        lignes.append(t('interface_text_4798') + ", ".join(morceaux) + ".")
    else:
        lignes.append(t('interface_text_4800'))

    if historiques_pi:
        lignes.append(t('interface_text_4803').format(v0=historiques_pi))
    if attente_pi:
        lignes.append(t('interface_text_4805'))
    return texte_interface_utf8_sur("\n".join(lignes))


def synchroniser():
    if netatmo_loading or str(sync_button['state']) == 'disabled':
        return

    sync_button.config(
        state="disabled",
        text=t("syncing")
    )

    status_var.set(
        t("sync_running_status")
    )

    sync_var.set(
        t("sync_running_summary")
    )

    sync_detail_var.set(
        t("sync_preparing")
    )

    sync_progress_var.set(
        t("sync_progress_percent").format(percent=0)
    )

    afficher_synchronisation_visible()

    thread = threading.Thread(
        target=synchroniser_arriere_plan,
        daemon=True
    )

    thread.start()


def synchroniser_arriere_plan():
    support_diagnostic.emit("sync_start", "sync")

    # --------------------------------------------------------
    # Mi Flora
    # --------------------------------------------------------

    try:

        root.after(
            0,
            afficher_etape_netatmo,
            t("sync_searching_miflora"),
            5
        )

        def progression_miflora(index, total, nom, etape="mesure", info=None):
            info = info or {}
            if etape == "historique_detail":
                phase = info.get("phase")
                passe = info.get("passe")
                max_passes = info.get("max_passes")
                index_depart = info.get("index_depart", 0)
                total_lues = info.get("total_lues", 0)
                history_count = info.get("history_count")
                compteur = f"{total_lues}/{history_count}" if history_count else f"{total_lues}"
                progression = 10 + int(18 * (min(passe or 1, max_passes or 5) - 1) / max(max_passes or 5, 1))

                if phase == "historique_scan_tentative":
                    texte = (
                        t('interface_text_4873').format(v0=index, v1=total, v2=nom, v3=passe, v4=max_passes, v5=info.get('tentative'), v6=info.get('tentatives'), v7=index_depart, v8=compteur)
                    )
                elif phase == "historique_connexion":
                    texte = (
                        t('interface_text_4879').format(v0=index, v1=total, v2=nom, v3=passe, v4=max_passes, v5=compteur)
                    )
                elif phase == "historique_lecture":
                    texte = (
                        t('interface_text_4884').format(v0=index, v1=total, v2=nom, v3=index_depart, v4=passe, v5=max_passes, v6=compteur)
                    )
                elif phase == "historique_passe_finie":
                    texte = (
                        t('interface_text_4889').format(v0=index, v1=total, v2=nom, v3=passe, v4=max_passes, v5=info.get('entries_passe', 0), v6=compteur)
                    )
                elif phase == "historique_enregistrement":
                    progression = 28
                    texte = (
                        t('interface_text_4895').format(v0=index, v1=total, v2=nom, v3=compteur, v4=info.get('passes', 0))
                    )
                elif phase == "historique_raspberry":
                    texte = t('interface_text_4899').format(v0=index, v1=total, v2=nom)
                else:
                    texte = t('interface_text_4887').format(v0=index, v1=total, v2=nom)
            elif etape == "historique":
                texte = t('interface_text_4903').format(v0=index, v1=total, v2=nom)
                progression = 8 + int(22 * (index - 1) / max(total, 1))
            else:
                texte = t('interface_text_4906').format(v0=index, v1=total, v2=nom)
                progression = 30 + int(20 * (index - 1) / max(total, 1))
            root.after(0, afficher_etape_netatmo, texte, progression)

        resultat_miflora = (
            sync_miflora.synchroniser_tous_avec_historique_sync(
                progression_miflora
            )
        )

    except Exception as e:
        support_diagnostic.exception(type(e), e.__traceback__, "sync")

        resultat_miflora = {
            "ok": False,
            "message": str(e)
        }

    # --------------------------------------------------------
    # Netatmo : lectures et dates independantes.
    root.after(0, afficher_etape_netatmo, t("sync_netatmo_reading"), 55)
    import weather_sync
    if os.environ.get('BOTANEO_DEMO') != '1':
        resultat_miflora['weather_result'] = weather_sync.synchronize()
    import home_assistant_sync
    resultat_miflora['ha_result'] = home_assistant_sync.synchronize()
    resultats_meteo = recuperer_sources(netatmo)
    synchroniser_historique_netatmo(resultats_meteo)
    root.after(0, afficher_etape_netatmo, t("sync_forecast_reading"), 70)
    recuperer_prevision_2h_avec_cache()
    root.after(0, synchronisation_terminee, resultat_miflora, resultats_meteo)


def controle_raspberry_a_programmer(resultat_miflora):
    for resultat in resultat_miflora.get("resultats", []) or []:
        raspberry_resultat = resultat.get("raspberry_result") or {}
        if not raspberry_resultat:
            # Quand le Raspberry suffit, ses champs sont directement dans le résultat capteur.
            raspberry_resultat = resultat
        if raspberry_resultat.get("history_pending"):
            return True
        if not raspberry_resultat.get("collection_pending") and raspberry_resultat.get("collect_accepted") is not True:
            continue
        if raspberry_resultat.get("fresh_measurement_confirmed") is True:
            continue
        if (raspberry_resultat.get("current_added", raspberry_resultat.get("raspberry_current_added", 0)) or 0) > 0:
            continue
        return True
    return False


def programmer_controle_raspberry(delai_ms=2 * 60 * 1000, tentatives=5):
    def lancer():
        if str(sync_button['state']) == 'disabled':
            root.after(60 * 1000, lancer)
            return
        status_var.set(t("sync_raspberry_auto_check"))

        def arriere_plan():
            try:
                resultat = raspberry_sync.synchronize(collect_now=False)
            except Exception as erreur:
                resultat = {"ok": False, "message": t("sync_raspberry_check_failed").format(error=erreur)}

            def terminer():
                message = resultat.get("message", t("sync_raspberry_check_done"))
                if resultat.get("ok"):
                    status_var.set(t("sync_raspberry_check_done_with_message").format(message=message))
                    actualiser_interface()
                    if resultat.get('history_pending') and tentatives > 1:
                        programmer_controle_raspberry(delai_ms, tentatives-1)
                else:
                    status_var.set(message)

            root.after(0, terminer)

        threading.Thread(target=arriere_plan, daemon=True).start()

    root.after(delai_ms, lancer)


def controles_humidite_zero_a_programmer(resultat_miflora):
    controles = []
    deja_vus = set()
    for resultat in resultat_miflora.get("resultats", []) or []:
        mesure = resultat.get("mesure") or {}
        try:
            humidite = float(mesure.get("humidite"))
        except (TypeError, ValueError):
            continue
        if humidite != 0:
            continue
        plante_id = mesure.get("plante_id")
        capteur_id = resultat.get("capteur_id") or mesure.get("capteur_id")
        cle = (plante_id, capteur_id)
        if cle in deja_vus:
            continue
        deja_vus.add(cle)
        controles.append({
            "plante_id": plante_id,
            "nom": resultat.get("nom") or mesure.get("capteur") or "Mi Flora",
            "date": mesure.get("date_heure")
        })
    return controles


def synchronisation_terminee(resultat_miflora, resultats_meteo):
    global auto_sync_en_cours

    support_diagnostic.emit("sync_done" if resultat_miflora.get("ok") else "sync_failed", "sync")
    appliquer_resultats_meteo(resultats_meteo)
    erreur_netatmo = resultats_meteo['privees']['error']
    donnees_netatmo = resultats_meteo['privees']['data']
    erreur_netatmo_publique = resultats_meteo['publiques']['error']

    # Mi Flora
    # --------------------------------------------------------

    if resultat_miflora.get("ok"):

        afficher_etape_netatmo(
            t("sync_miflora_done"),
            90
        )

    else:

        afficher_etape_netatmo(
            "⚠ Mi Flora : "
            + resultat_miflora.get(
                "message",
                t("sync_error_fallback")
            ),
            90
        )

    # --------------------------------------------------------
    # Actualisation
    # --------------------------------------------------------

    actualiser_interface()
    afficher_netatmo()

    def rafraichir_apres_synchronisation():
        """Relit l'affichage peu après la synchro pour éviter un reste visuel."""
        try:
            actualiser_interface()
            if meteo_affichee_en_haut():
                afficher_netatmo()
        except Exception:
            pass

    root.after(1500, rafraichir_apres_synchronisation)

    sources_en_echec = []
    if not resultat_miflora.get("ok"):
        sources_en_echec.append("Mi Flora")
    if erreur_netatmo or donnees_netatmo is None:
        sources_en_echec.append(t("sync_netatmo_private_source"))
    if erreur_netatmo_publique:
        sources_en_echec.append(t("sync_netatmo_public_source"))
    bilan_sync = t("sync_finished_with_errors") if sources_en_echec else t("sync_finished")
    sync_var.set(
        bilan_sync + " · "
        + f"{datetime.now().strftime(t('display_datetime_seconds'))}"
    )

    lignes_detail = [resultat_miflora.get("message", t("sync_miflora_default_done"))]
    import weather_sync
    weather_message=weather_sync.result_message(resultat_miflora.get('weather_result',{'status':'disabled'}))
    if weather_message:lignes_detail.append(weather_message)
    import home_assistant_sync
    ha_message=home_assistant_sync.result_message(resultat_miflora.get('ha_result',{'status':'disabled'}))
    if ha_message:lignes_detail.append(ha_message)
    lignes_detail.append(t("sync_display_refreshed"))
    acquisition_miflora = resume_acquisition_miflora(resultat_miflora)
    if acquisition_miflora:
        lignes_detail.append(acquisition_miflora)

    historiques_incomplets = resultat_miflora.get("historiques_incomplets") or []
    historiques_complets = resultat_miflora.get("historiques_complets") or []
    if historiques_incomplets:
        lignes_detail.append(t("sync_history_missing_title"))
        for historique in historiques_incomplets:
            lignes_detail.append(
                t("sync_history_missing_line").format(
                    name=historique.get('nom'),
                    read=historique.get('historique_total_lues', 0),
                    total=historique.get('historique_total_annonce', '?'),
                    missing=historique.get('historique_manque', 0),
                    passes=historique.get('historique_passes', '?'),
                    max_passes=historique.get('historique_passes_max', '?'),
                )
            )
        lignes_detail.append(t("sync_history_missing_help"))
    elif historiques_complets:
        lignes_detail.append(t("sync_history_complete"))

    if controle_raspberry_a_programmer(resultat_miflora):
        programmer_controle_raspberry()
        lignes_detail.append(
            t("sync_raspberry_pending")
        )

    controles_zero = controles_humidite_zero_a_programmer(resultat_miflora)
    for controle in controles_zero:
        if controle.get("plante_id"):
            lancer_controle_humidite_zero(controle["plante_id"])
        lignes_detail.append(
            t("sync_zero_humidity_warning").format(name=controle.get('nom'))
        )

    if resultat_miflora.get('detail'):
        lignes_detail.append(resultat_miflora['detail'])
    if sources_en_echec:
        lignes_detail.append(t("sync_to_check").format(sources=", ".join(sources_en_echec)))

    sync_detail_var.set("\n".join(lignes_detail))

    sync_progress_var.set(
        t("sync_progress_percent").format(percent=100)
    )

    status_var.set(
        t("system_active")
    )

    global derniere_operation_bluetooth
    derniere_operation_bluetooth = datetime.now()

    sync_button.config(
        state="normal",
        text=t("sync_plain")
    )

    if auto_sync_en_cours:
        maintenant = datetime.now()
        auto_sync_config["derniere_date"] = maintenant.strftime("%Y-%m-%d")
        auto_sync_config["derniere_execution"] = maintenant.isoformat(timespec="seconds")
        auto_sync_en_cours = False
        sauvegarder_config_sync_auto()
        actualiser_affichage_sync_auto()



# ============================================================
# PANNEAU SYNCHRONISATION
# ============================================================

def afficher_synchronisation_visible():

    sync_frame.pack(
        fill="x",
        padx=20,
        pady=(0, 10),
        before=main_scroll_container
    )



def git_revision_courte():
    try:
        resultat = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=Path(__file__).resolve().parent.parent,
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        if resultat.returncode == 0:
            return resultat.stdout.strip()
    except Exception:
        pass
    return t('interface_text_5146')


def etat_raspberry_a_propos():
    try:
        chemin = CONFIG_DIR / "raspberry.local.json"
        if not chemin.exists():
            return t('interface_text_5167')
        config = lire_json(chemin)
        if not config.get("enabled", False):
            return t('interface_text_5170')
        capteurs = len(config.get("sensors", []) or [])
        return t('interface_text_5172').format(v0=capteurs)
    except Exception:
        return t('interface_text_5174')


def resume_mise_a_jour_a_propos(racine, verifier_distant=False):
    try:
        diagnostic = botaneo_update.construire_diagnostic_mise_a_jour(racine, verifier_distant=verifier_distant)
        return texte_interface_utf8_sur(botaneo_update.formater_diagnostic_mise_a_jour(diagnostic))
    except Exception as erreur:
        return t('interface_text_5182').format(v0=erreur)


def texte_diagnostic_update_json_a_propos(verifier_distant=False):
    racine = Path(__file__).resolve().parent.parent
    try:
        diagnostic = botaneo_update.construire_diagnostic_mise_a_jour(racine, verifier_distant=verifier_distant)
        return texte_interface_utf8_sur(botaneo_update.exporter_diagnostic_mise_a_jour_json(diagnostic))
    except Exception as erreur:
        return json.dumps(
            {
                t("sync_error_fallback"): t('interface_text_5193'),
                "message": str(erreur),
                "application_autorisee": False,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )



def patch_note_update_a_propos(verifier_distant=True):
    racine = Path(__file__).resolve().parent.parent
    try:
        diagnostic = botaneo_update.construire_diagnostic_mise_a_jour(racine, verifier_distant=verifier_distant)
    except Exception as erreur:
        return t('interface_text_5195').format(v0=erreur)
    version = diagnostic.get("version", {})
    version_distante = version.get("version_distante") or version.get("version") or t('interface_text_5211')
    notes = str(version.get("notes") or "").strip()
    lignes = [
        t('interface_text_5200'),
        t('interface_text_5201').format(v0=version_distante),
    ]
    if notes:
        lignes.extend(["", notes])
    else:
        lignes.extend(["", t('interface_text_5220')])
    return texte_interface_utf8_sur("\n".join(lignes))


class ResultatAssistantUpdate(str):
    def __new__(cls, texte, code_retour):
        resultat = super().__new__(cls, texte)
        resultat.code_retour = code_retour
        return resultat


def executer_assistant_update_a_propos(appliquer=False, preparer=False):
    racine = Path(__file__).resolve().parent.parent
    script = racine / "update_gruterra.py"
    if not script.exists():
        return "Assistant update introuvable : update_gruterra.py"
    commande = ["py", str(script), "--apply" if appliquer else ("--prepare" if preparer else "--dry-run")]
    environnement = os.environ.copy()
    environnement["PYTHONIOENCODING"] = "utf-8"
    environnement["PYTHONUTF8"] = "1"
    try:
        resultat = subprocess.run(
            commande,
            cwd=str(racine),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=environnement,
            timeout=180,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        return t('interface_text_5246')
    except Exception as erreur:
        return t('interface_text_5234').format(v0=erreur)

    sortie = (resultat.stdout or "").strip()
    erreur = (resultat.stderr or "").strip()
    lignes = [
        t('interface_text_5239'),
        t('interface_text_5240').format(v0='application' if appliquer else 'simulation'),
        t('interface_text_5241').format(v0=resultat.returncode),
        "",
    ]
    if sortie:
        lignes.append(sortie)
    if erreur:
        lignes.extend(["", t("updater_errors_label"), erreur])
    if appliquer:
        lignes.extend(["", patch_note_update_a_propos(verifier_distant=True)])
    return ResultatAssistantUpdate(texte_interface_utf8_sur("\n".join(lignes)).strip(), resultat.returncode)



def update_appliquee_depuis_resultat(contenu):
    texte = str(contenu or "")
    return any(
        traduire("interface_text_5241", langue).format(v0=0) in texte
        and traduire("updater_applied", langue).split("{count}", 1)[0] in texte
        for langue in ("fr", "en")
    )


def script_lancement_courant(racine):
    if os.environ.get("BOTANEO_DEMO") == "1":
        return racine / "Lancer_Demo.py"
    return racine / "Lancer_Gruterra.py"


_redemarrage_update_lance = False


def redemarrer_gruterra(parent=None):
    global _redemarrage_update_lance
    if _redemarrage_update_lance:
        return True
    racine = Path(__file__).resolve().parent.parent
    helper = racine / "_app" / "restart_gruterra.py"
    script = script_lancement_courant(racine)
    if not helper.is_file() or not script.is_file():
        messagebox.showwarning(t("update_restart_title"), t("update_restart_missing_launcher"), parent=parent)
        return False
    environnement = os.environ.copy()
    environnement["PYTHONIOENCODING"] = "utf-8"
    environnement["PYTHONUTF8"] = "1"
    try:
        subprocess.Popen([sys.executable, str(helper), "--parent-pid", str(os.getpid()),
                          "--mode", "demo" if os.environ.get("BOTANEO_DEMO") == "1" else "real"],
                         cwd=str(racine), env=environnement,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as erreur:
        messagebox.showwarning(t("update_restart_title"), f"{t('update_restart_failed')}\n\n{erreur}", parent=parent)
        return False
    _redemarrage_update_lance = True
    status_var.set(t("update_restarting"))
    def fermer():
        root.quit()
        root.destroy()
    root.after_idle(fermer)
    return True


def proposer_redemarrage_apres_update(parent, contenu):
    if not update_appliquee_depuis_resultat(contenu):
        status_var.set(t("update_apply_done"))
        return
    redemarrer_gruterra(parent=parent)


def lancer_application_update(parent, afficher_resultat=None):
    try:
        diagnostic = botaneo_update.construire_diagnostic_mise_a_jour(Path(__file__).resolve().parent.parent, verifier_distant=True)
        if not update_installable_depuis_diagnostic(diagnostic):
            texte = message_parcours_update(diagnostic)
            if afficher_resultat:
                afficher_resultat(texte)
            else:
                messagebox.showinfo(t("updates_section"), texte, parent=parent)
            return False
    except Exception as erreur:
        messagebox.showerror(t("updates_section"), str(erreur), parent=parent)
        return False
    if not messagebox.askyesno(
        t("update_apply_title"),
        t("update_apply_confirm"),
        parent=parent,
    ):
        return False
    status_var.set(t("update_apply_running"))

    def tache():
        contenu = executer_assistant_update_a_propos(appliquer=True)

        def terminer():
            if afficher_resultat:
                afficher_resultat(contenu)
            elif not update_appliquee_depuis_resultat(contenu):
                messagebox.showinfo(t("update_apply_result_title"), contenu, parent=parent)
            proposer_redemarrage_apres_update(parent, contenu)

        root.after(0, terminer)

    threading.Thread(target=tache, daemon=True).start()
    return True


def update_installable_depuis_diagnostic(diagnostic):
    version = diagnostic.get("version", {}) if isinstance(diagnostic, dict) else {}
    statut_version = version.get("statut")
    archive_url = str(version.get("archive_url") or "").strip()
    sha256 = str(version.get("sha256") or "").strip()
    auto_update = bool(version.get("manifest_auto_update"))
    version_disponible = statut_version in {"mise_a_jour_disponible", "version_stable_disponible"}
    protections_ok = diagnostic.get("statut_global") != "bloque" and version.get("type_source") != "repli_local"
    return version_disponible and protections_ok and auto_update and archive_url and len(sha256) == 64 and all(c in "0123456789abcdefABCDEF" for c in sha256)


def message_parcours_update(diagnostic):
    version = diagnostic.get("version", {})
    if version.get("statut") == "a_jour" and version.get("type_source") == "github":
        return t("update_current_version").format(version=version.get("version_locale") or APP_VERSION) + "\n" + botaneo_update.formater_source_verification(version)
    return botaneo_update.formater_diagnostic_mise_a_jour(diagnostic)


def verifier_update_au_demarrage():
    if os.environ.get("BOTANEO_DEMO") == "1":
        return

    racine = Path(__file__).resolve().parent.parent

    def tache():
        try:
            diagnostic = botaneo_update.construire_diagnostic_mise_a_jour(racine, verifier_distant=True)
        except Exception:
            return
        if not update_installable_depuis_diagnostic(diagnostic):
            return

        version = diagnostic.get("version", {})
        version_distante = version.get("version_distante") or version.get("version") or "nouvelle version"
        notes = str(version.get("notes") or "").strip()

        def proposer():
            message = (
                t("update_open_settings_prompt").format(version=version_distante)
            )
            if notes:
                message += t('interface_text_5372').format(v0=notes[:500])
            if not messagebox.askyesno(t("update_available_title"), message, parent=root):
                status_var.set(t("update_ignored"))
                return

            ouvrir_parametres()

        root.after(0, proposer)

    threading.Thread(target=tache, daemon=True).start()


def texte_a_propos(verifier_distant=False):
    racine = Path(__file__).resolve().parent.parent
    lignes = [
        'Gruterra',
        t('interface_text_5403').format(v0=APP_VERSION),
        t('about_version_note'),
        '',
        t('about_purpose'),
        '',
        t('interface_text_5412'),
        t('interface_text_5430'),
        t('interface_text_5431'),
        t('about_connected_sensors'),
        t('about_ha_drafts'),
        t('about_sensor_assignment'),
        t('interface_text_5435'),
        t('about_lighting'),
        t('interface_text_5434'),
        t('about_watering_observations'),
        t('about_watering_sessions'),
        t('about_photo_journal'),
        t('about_support_diagnostic'),
        t('about_toolbar_more'),
        t('about_weather_compact'),
        t('about_environment_history'),
        t('about_history_chart'),
        t('interface_text_5433'),
        t('interface_text_5415'),
        '',
        t('about_limits'),
        '',
        t('about_community'),
        '',
        t('interface_text_5441'),
        t('interface_text_5442'),
        t('about_backup_note'),
        '',
        t('about_technical'),
        t('interface_text_5421').format(v0=git_revision_courte()),
        t('interface_text_5407').format(v0=racine),
        t('interface_text_5408').format(v0=Path(__file__).resolve().parent),
        t('interface_text_5409').format(v0=database.DB_PATH),
        t('interface_text_5427').format(v0=CONFIG_DIR),
        t('interface_text_5420').format(v0=etat_raspberry_a_propos()),
        '',
        resume_mise_a_jour_a_propos(racine, verifier_distant=verifier_distant),
    ]
    return texte_interface_utf8_sur("\n".join(lignes))


def ouvrir_a_propos():
    fenetre = tk.Toplevel(root)
    fenetre.title(t("about_title"))
    fenetre.configure(bg=CARD)
    fenetre.resizable(True, True)
    fenetre.geometry('780x650');fenetre.minsize(560,420)
    fenetre.transient(root)

    tk.Label(
        fenetre,
        text="🌿 Gruterra",
        font=("Segoe UI", 18, "bold"),
        fg=GREEN,
        bg=CARD
    ).pack(anchor="w", padx=20, pady=(18, 4))

    tk.Label(
        fenetre,
        text=t("about_subtitle"),
        font=("Segoe UI", 10),
        fg=SECONDARY,
        bg=CARD
    ).pack(anchor="w", padx=20, pady=(0, 12))

    zone = tk.Text(
        fenetre,
        width=86,
        height=25,
        wrap="word",
        bg=BG,
        fg=TEXT,
        relief="flat",
        font=("Segoe UI", 9)
    )
    zone.pack(fill="both", expand=True, padx=20, pady=(0, 12))
    zone.insert("1.0", texte_a_propos(verifier_distant=False))
    zone.configure(state="disabled")

    boutons = tk.Frame(fenetre, bg=CARD)
    boutons.pack(side="bottom", fill="x", padx=20, pady=(0, 16), before=zone)
    about_scroll=ttk.Scrollbar(fenetre,orient="vertical",command=zone.yview)
    about_scroll.pack(side="right",fill="y",before=zone)
    zone.configure(yscrollcommand=about_scroll.set,insertbackground=TEXT,selectbackground=LIGHT_BLUE,selectforeground=TEXT)

    dernier_verifier_distant = {"valeur": False}

    def remplacer_texte_a_propos(contenu):
        zone.configure(state="normal")
        zone.delete("1.0", "end")
        zone.insert("1.0", contenu)
        zone.configure(state="disabled")

    def verifier_mise_a_jour():
        status_var.set(t("update_checking"))
        dernier_verifier_distant["valeur"] = True
        contenu = texte_a_propos(verifier_distant=True) + "\n\n" + patch_note_update_a_propos(verifier_distant=True)
        remplacer_texte_a_propos(contenu)
        status_var.set(t("update_check_done"))

    def lancer_update_simule():
        status_var.set(t("update_sim_running"))

        def tache():
            contenu = executer_assistant_update_a_propos(appliquer=False)
            root.after(0, lambda: remplacer_texte_a_propos(contenu))
            root.after(0, lambda: status_var.set(t("update_sim_done")))

        threading.Thread(target=tache, daemon=True).start()

    def appliquer_update():
        lancer_application_update(fenetre, afficher_resultat=remplacer_texte_a_propos)

    def copier():
        root.clipboard_clear()
        root.clipboard_append(texte_a_propos(verifier_distant=dernier_verifier_distant["valeur"]))
        status_var.set(t("about_copied"))

    def diagnostic_support():
        from support_diagnostic_ui import open_window
        open_window(fenetre, Path(__file__).resolve().parent.parent,
                    demo=os.environ.get('BOTANEO_DEMO') == '1', language=langue_interface,
                    palette={'BG': BG, 'TEXT': TEXT, 'CARD': CARD})

    tk.Button(boutons, text=t('support_diagnostic_button'), command=diagnostic_support,
              bg=BG, fg=TEXT, activebackground=CARD, relief='flat', cursor='hand2').pack(side='left', padx=8)

    def copier_diagnostic_update_json():
        root.clipboard_clear()
        root.clipboard_append(texte_diagnostic_update_json_a_propos(verifier_distant=dernier_verifier_distant["valeur"]))
        status_var.set(t("update_json_copied"))

    tk.Button(
        boutons,
        text=t("copy"),
        command=copier,
        bg=LIGHT_BLUE,
        fg=BLUE,
        activebackground=LIGHT_BLUE,
        relief="flat",
        cursor="hand2"
    ).pack(side="left")

    tk.Button(
        boutons,
        text=t("copy_update_json"),
        command=copier_diagnostic_update_json,
        bg=BG,
        fg=TEXT,
        activebackground=BG,
        relief="flat",
        cursor="hand2"
    ).pack(side="left", padx=(8, 0))

    tk.Button(
        boutons,
        text=t("check_updates"),
        command=verifier_mise_a_jour,
        bg=LIGHT_GREEN,
        fg=GREEN,
        activebackground=LIGHT_GREEN,
        relief="flat",
        cursor="hand2"
    ).pack(side="left", padx=(8, 0))

    tk.Button(boutons, text=t("settings"), command=ouvrir_parametres, bg=BG, fg=TEXT,
              relief="flat", cursor="hand2").pack(side="left", padx=(8, 0))

    tk.Button(
        boutons,
        text=t("close"),
        command=fenetre.destroy,
        bg=BG,
        fg=TEXT,
        relief="flat",
        cursor="hand2"
    ).pack(side="right")

    from ui_action_flow import reflow_actions
    reflow_actions(boutons)


def format_octets(nombre):
    try:
        valeur = float(nombre)
    except (TypeError, ValueError):
        valeur = 0
    unites = ["o", "Ko", "Mo", "Go", "To"]
    index = 0
    while valeur >= 1024 and index < len(unites) - 1:
        valeur /= 1024
        index += 1
    if index == 0:
        return f"{int(valeur)} {unites[index]}"
    return f"{valeur:.2f} {unites[index]}"


def format_valeur_synthese(valeur, suffixe="", decimales=0):
    if valeur is None:
        return "—"
    try:
        nombre = float(valeur)
    except (TypeError, ValueError):
        return "—"
    if decimales:
        texte = f"{nombre:.{decimales}f}"
    elif nombre.is_integer():
        texte = str(int(nombre))
    else:
        texte = f"{nombre:.1f}"
    return f"{texte}{suffixe}"


def format_plage_synthese(minimum, maximum, suffixe=""):
    if minimum is None and maximum is None:
        return "—"
    if minimum == maximum:
        return format_valeur_synthese(minimum, suffixe)
    return f"{format_valeur_synthese(minimum)}–{format_valeur_synthese(maximum, suffixe)}"


def texte_maintenance():
    diagnostic = database.diagnostic_compactage_mesures()
    try:
        nombre_mesures = database.get_nombre_mesures()
    except Exception:
        nombre_mesures = t('interface_text_5620')
    try:
        syntheses = database.lister_syntheses_journalieres(limite=8)
        toutes_syntheses = database.lister_syntheses_journalieres(limite=100000)
        syntheses_info = t('interface_text_5641').format(v0=len(toutes_syntheses)) if toutes_syntheses else t('interface_text_5641_more')
    except Exception:
        syntheses = []
        syntheses_info = t('interface_text_5644')

    etat = t('interface_text_5646') if diagnostic.get("compactage_conseille") else t('interface_text_5646_more')
    lignes = [
        t('maintenance_title'),
        "",
        t('interface_text_5650').format(v0=database.DB_PATH),
        t('interface_text_5634').format(v0=format_octets(diagnostic.get('taille_octets'))),
        t('interface_text_5652').format(v0=format_octets(diagnostic.get('seuil_octets'))),
        t('interface_text_5653').format(v0=etat),
        t('interface_text_5654').format(v0=nombre_mesures),
        t('interface_text_5655').format(v0=syntheses_info),
        "",
        t('interface_text_5657'),
        t('interface_text_5658'),
        t('interface_text_5659'),
        t('interface_text_5660'),
        t('interface_text_5661'),
        "",
        t('interface_text_5663'),
    ]

    return texte_interface_utf8_sur("\n".join(lignes))


def ouvrir_maintenance():
    fenetre = tk.Toplevel(root)
    fenetre.title(t("maintenance_title"))
    fenetre.configure(bg=CARD)
    fenetre.resizable(False, False)
    fenetre.transient(root)

    tk.Label(fenetre, text=t("maintenance"), font=("Segoe UI", 18, "bold"), fg=GREEN, bg=CARD).pack(anchor="w", padx=20, pady=(18, 4))
    tk.Label(fenetre, text=t("maintenance_subtitle"), font=("Segoe UI", 10), fg=SECONDARY, bg=CARD).pack(anchor="w", padx=20, pady=(0, 12))

    zone = tk.Text(fenetre, width=86, height=14, wrap="word", bg=BG, fg=TEXT, relief="flat", font=("Segoe UI", 9))
    zone.pack(fill="both", expand=True, padx=20, pady=(0, 12))

    tk.Label(fenetre, text=t("latest_summaries"), font=("Segoe UI", 10, "bold"), fg=TEXT, bg=CARD).pack(anchor="w", padx=20, pady=(0, 6))
    tableau_frame = tk.Frame(fenetre, bg=CARD)
    tableau_frame.pack(fill="both", expand=False, padx=20, pady=(0, 12))
    colonnes = ("jour", "plante", "capteur", "mesures", "humidite", "lumiere", "sources")
    tableau_syntheses = ttk.Treeview(tableau_frame, columns=colonnes, show="headings", height=6)
    tableau_syntheses.heading("jour", text=t("day"))
    tableau_syntheses.heading("plante", text=t("plant"))
    tableau_syntheses.heading("capteur", text=t("sensor"))
    tableau_syntheses.heading("mesures", text=t("measurements"))
    tableau_syntheses.heading("humidite", text=t("humidity"))
    tableau_syntheses.heading("lumiere", text=t("max_light"))
    tableau_syntheses.heading("sources", text=t("sources"))
    tableau_syntheses.column("jour", width=95, anchor="center")
    tableau_syntheses.column("plante", width=130, anchor="w")
    tableau_syntheses.column("capteur", width=110, anchor="w")
    tableau_syntheses.column("mesures", width=80, anchor="center")
    tableau_syntheses.column("humidite", width=95, anchor="center")
    tableau_syntheses.column("lumiere", width=105, anchor="center")
    tableau_syntheses.column("sources", width=190, anchor="w")
    tableau_syntheses.pack(side="left", fill="both", expand=True)
    scrollbar_syntheses = ttk.Scrollbar(tableau_frame, orient="vertical", command=tableau_syntheses.yview)
    scrollbar_syntheses.pack(side="right", fill="y")
    tableau_syntheses.configure(yscrollcommand=scrollbar_syntheses.set)
    tableau_syntheses.bind("<Double-1>", lambda _event: ouvrir_detail_synthese())

    def rafraichir():
        zone.configure(state="normal")
        zone.delete("1.0", "end")
        zone.insert("1.0", texte_maintenance())
        zone.configure(state="disabled")
        for item in tableau_syntheses.get_children():
            tableau_syntheses.delete(item)
        try:
            syntheses = database.lister_syntheses_journalieres(limite=50)
        except Exception:
            syntheses = []
        for row in syntheses:
            if hasattr(database, "synthese_journaliere_exploitable") and not database.synthese_journaliere_exploitable(row):
                continue
            infos_capteur = database.get_infos_capteur_pour_synthese(row[1])
            tableau_syntheses.insert("", "end", values=(
                row[2],
                infos_capteur["plante_nom"],
                row[1],
                row[5],
                format_plage_synthese(row[9], row[10], " %"),
                format_valeur_synthese(row[13], " lux"),
                row[18] or "—",
            ))

    def copier():
        texte = texte_maintenance()
        root.clipboard_clear()
        root.clipboard_append(texte)
        status_var.set(t('interface_text_5736'))

    def ouvrir_detail_synthese():
        selection = tableau_syntheses.selection()
        if not selection:
            messagebox.showinfo(t('interface_text_5741'), t('interface_text_5741_more'), parent=fenetre)
            return
        valeurs = tableau_syntheses.item(selection[0], "values")
        if not valeurs:
            return
        jour = valeurs[0]
        capteur_id = int(valeurs[2])
        syntheses = database.lister_syntheses_journalieres(capteur_id=capteur_id, limite=500)
        synthese = None
        for row in syntheses:
            if row[2] == jour:
                synthese = row
                break
        if synthese is None:
            messagebox.showwarning(t('interface_text_5741'), t('interface_text_5755'), parent=fenetre)
            return

        detail = tk.Toplevel(fenetre)
        detail.title(t('interface_text_5759').format(v0=jour))
        detail.configure(bg=CARD)
        detail.resizable(False, False)
        detail.transient(fenetre)

        infos_capteur = database.get_infos_capteur_pour_synthese(capteur_id)
        lignes = [
            t('interface_text_5766').format(v0=synthese[2]),
            t('interface_text_5767').format(v0=infos_capteur['plante_nom']),
            t('interface_text_5751').format(v0=infos_capteur['capteur_nom'], v1=synthese[1]),
            t('interface_text_5752').format(v0=infos_capteur['adresse_ble']),
            t('interface_text_5770').format(v0=synthese[3]),
            t('interface_text_5771').format(v0=synthese[4]),
            t('interface_text_5772').format(v0=synthese[5]),
            "",
            t('interface_text_5774').format(v0=synthese[6], v1=synthese[7], v2=synthese[8]),
            t('interface_text_5775').format(v0=synthese[9], v1=synthese[10], v2=synthese[11]),
            t('interface_text_5776').format(v0=synthese[12], v1=synthese[13], v2=synthese[14]),
            t('interface_text_5777').format(v0=synthese[15], v1=synthese[16], v2=synthese[17]),
            "",
            t('interface_text_5762').format(v0=synthese[18]),
            t('interface_text_5780').format(v0=synthese[19]),
            t('interface_text_5764').format(v0=synthese[20]),
            "",
            t('interface_text_5783'),
        ]
        texte_detail = "\n".join(lignes)

        tk.Label(detail, text=t("summary_detail_title"), font=("Segoe UI", 16, "bold"), fg=GREEN, bg=CARD).pack(anchor="w", padx=18, pady=(16, 4))
        zone_detail = tk.Text(detail, width=82, height=21, wrap="word", bg=BG, fg=TEXT, relief="flat", font=("Segoe UI", 9))
        zone_detail.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        zone_detail.insert("1.0", texte_detail)
        zone_detail.configure(state="disabled")

        boutons_detail = tk.Frame(detail, bg=CARD)
        boutons_detail.pack(fill="x", padx=18, pady=(0, 14))

        def copier_detail():
            root.clipboard_clear()
            root.clipboard_append(texte_detail)
            status_var.set(t('interface_text_5799'))

        tk.Button(boutons_detail, text=t("copy"), command=copier_detail, bg=LIGHT_BLUE, fg=BLUE, activebackground=LIGHT_BLUE, relief="flat", cursor="hand2").pack(side="left")
        tk.Button(boutons_detail, text=t("close"), command=detail.destroy, bg=BG, fg=TEXT, relief="flat", cursor="hand2").pack(side="right")

    def preparer_syntheses():
        if not messagebox.askyesno(
            t('prepare_summaries'),
            t('interface_text_5807'),
            parent=fenetre
        ):
            return
        resultat = database.preparer_syntheses_journalieres()
        rafraichir()
        messagebox.showinfo(
            t('interface_text_5814'),
            t('interface_text_5815').format(v0=resultat['syntheses_preparees'], v1=resultat['jours_ignores']),
            parent=fenetre
        )
        status_var.set(t('interface_text_5820'))

    def creer_sauvegarde(mode):
        if mode == "complete":
            if not messagebox.askyesno(
                t("private_full_backup"),
                t('sauvegarde_utilisateur_text_20')
                + "\n\n" + t("create_private_backup_question"),
                parent=fenetre,
            ):
                return
        try:
            racine_gruterra = DATA_DIR if os.environ.get("BOTANEO_DEMO") == "1" else Path(__file__).resolve().parent.parent
            archive = sauvegarde_utilisateur.creer_sauvegarde_utilisateur(racine_gruterra, mode=mode, db_path=database.DB_PATH, config_dir=CONFIG_DIR, data_dir=DATA_DIR)
            manifest = sauvegarde_utilisateur.construire_manifest_sauvegarde(racine_gruterra, mode=mode, db_path=database.DB_PATH, config_dir=CONFIG_DIR, data_dir=DATA_DIR)
            rapport = sauvegarde_utilisateur.formater_rapport_sauvegarde(manifest)
        except Exception as erreur:
            messagebox.showerror(t("backup_error_title"), f"{t('backup_impossible')} : {erreur}", parent=fenetre)
            status_var.set(t("backup_status_impossible"))
            return

        root.clipboard_clear()
        root.clipboard_append(str(archive))
        messagebox.showinfo(
            t("backup_error_title"),
            f"{t('backup_created')} :\n{archive}\n\n{t('backup_path_copied')}\n\n{rapport}",
            parent=fenetre,
        )
        status_var.set(f"{t('backup_status_created')} : {archive.name}")

    rafraichir()

    boutons = tk.Frame(fenetre, bg=CARD)
    boutons.pack(fill="x", padx=20, pady=(0, 16))
    tk.Button(boutons, text=t("refresh_button"), command=rafraichir, bg=LIGHT_GREEN, fg=GREEN, activebackground=LIGHT_GREEN, relief="flat", cursor="hand2").pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("copy"), command=copier, bg=LIGHT_BLUE, fg=BLUE, activebackground=LIGHT_BLUE, relief="flat", cursor="hand2").pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("prepare_summaries"), command=preparer_syntheses, bg=LIGHT_ORANGE, fg=ORANGE, activebackground=LIGHT_ORANGE, relief="flat", cursor="hand2").pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("export_my_data"), command=lambda: creer_sauvegarde("donnees"), bg=LIGHT_BLUE, fg=BLUE, activebackground=LIGHT_BLUE, relief="flat", cursor="hand2").pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("private_full_backup"), command=lambda: creer_sauvegarde("complete"), bg=LIGHT_ORANGE, fg=ORANGE, activebackground=LIGHT_ORANGE, relief="flat", cursor="hand2").pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("summary_detail"), command=ouvrir_detail_synthese, bg=BG, fg=TEXT, activebackground=BG, relief="flat", cursor="hand2").pack(side="left")
    tk.Button(boutons, text=t("close"), command=fenetre.destroy, bg=BG, fg=TEXT, relief="flat", cursor="hand2").pack(side="right")

def format_duree_courte(secondes):
    if secondes is None:
        return t('interface_text_5845')
    try:
        secondes = int(secondes)
    except (TypeError, ValueError):
        return t('interface_text_5845')
    jours, reste = divmod(max(secondes, 0), 86400)
    heures, reste = divmod(reste, 3600)
    minutes = reste // 60
    if jours:
        return t('uptime_days_hours').format(days=jours, hours=heures)
    if heures:
        return f"{heures} h {minutes} min"
    return f"{minutes} min"


def resume_sante_raspberry(etat=None):
    etat = etat if etat is not None else raspberry_sync.health_status()
    if not etat.get("ok"):
        return {
            "etat": etat,
            "texte": t('interface_text_5865').format(v0=etat.get('message', t('interface_text_5889'))),
            "couleur": RED,
            "fond": LIGHT_RED,
        }
    disque = etat.get("disk") or {}
    memoire = etat.get("memory") or {}
    statut = etat.get("status") or "ok"
    alertes = etat.get("warnings") or []
    libelle = "OK" if statut == "ok" and not alertes else t('interface_text_5892')
    texte = (
        t('interface_text_5894').format(v0=libelle, v1=etat.get('hostname', 'Raspberry'), v2=etat.get('temperature_c', 'n/d'), v3=disque.get('free_percent', 'n/d'), v4=memoire.get('available_percent', 'n/d'))
    )
    return {
        "etat": etat,
        "texte": texte,
        "couleur": GREEN if libelle == "OK" else ORANGE,
        "fond": LIGHT_GREEN if libelle == "OK" else LIGHT_ORANGE,
    }


def lignes_sante_raspberry(etat=None):
    etat = etat if etat is not None else raspberry_sync.health_status()
    lignes = [t('interface_text_5887')]
    if not etat.get("ok"):
        lignes.append(t('interface_text_5911').format(v0=etat.get('message', t('interface_text_5889'))))
        return lignes

    disque = etat.get("disk") or {}
    memoire = etat.get("memory") or {}
    charge = etat.get("load_average") or {}
    statut = etat.get("status") or "ok"
    libelle_statut = "OK" if statut == "ok" else t('interface_text_5892')
    lignes.extend([
        t('interface_text_5920').format(v0=libelle_statut, v1=etat.get('hostname', 'Raspberry')),
        t('interface_text_5921').format(v0=etat.get('temperature_c', 'n/d')),
        t('interface_text_5900').format(v0=disque.get('free_percent', 'n/d'), v1=format_octets(disque.get('free_bytes'))),
        t('interface_text_5923').format(v0=memoire.get('available_percent', 'n/d'), v1=format_octets(memoire.get('available_bytes'))),
        t('interface_text_5902').format(v0=charge.get('1m', 'n/d'), v1=charge.get('5m', 'n/d'), v2=charge.get('15m', 'n/d')),
        t('interface_text_5903').format(v0=t('yes') if etat.get('writable') else t('no')),
        t('interface_text_5904').format(v0=etat.get('backup_files', 0)),
        t('interface_text_5927').format(v0=format_duree_courte(etat.get('uptime_seconds'))),
    ])
    alertes = etat.get("warnings") or []
    erreurs_disque = etat.get("disk_errors") or []
    if alertes:
        lignes.append("- Alertes : " + "; ".join(str(alerte) for alerte in alertes))
    if erreurs_disque:
        lignes.append(t('interface_text_5934').format(v0=len(erreurs_disque)))
    else:
        lignes.append(t('interface_text_5936'))
    return lignes


def texte_sante_systeme(etat_raspberry=None):
    diagnostic = database.get_diagnostic_global()
    base = diagnostic["base"]
    syntheses = diagnostic["syntheses"]
    lignes = [
        t('health_title'),
        "",
        t('interface_text_5925').format(v0=database.DB_PATH),
        t('interface_text_5926').format(v0=format_octets(base.get('taille_octets')), v1=format_octets(base.get('seuil_octets'))),
        t('interface_text_5949').format(v0=diagnostic['nombre_mesures']),
        t('interface_text_5950').format(v0=diagnostic.get('mesures_entierement_zero', 0)),
        t('interface_text_5951').format(v0=syntheses['nombre'], v1=syntheses['premier_jour'], v2=syntheses['dernier_jour']),
        t('interface_text_5952').format(v0=diagnostic.get('syntheses_entierement_zero', 0)),
        t('interface_text_5953').format(v0=t('botaneo_update_text_346') if base.get('compactage_conseille') else t('botaneo_update_text_346_more')),
        "",
    ]
    lignes.extend(lignes_sante_raspberry(etat_raspberry))
    lignes.extend(["", t('interface_text_5935')])
    for capteur in diagnostic["capteurs"]:
        lignes.append(
            t('interface_text_5960').format(v0=capteur[3] or t('interface_text_5960_more'), v1=capteur[1] or t('sensor'), v2=capteur[4], v3=capteur[5] or t('capteur_infos_text_97_more'), v4=capteur[6] or 0, v5=capteur[8] or 0)
        )
    from home_assistant_summary import health_lines
    lignes.extend(health_lines())
    return texte_interface_utf8_sur("\n".join(lignes))


def ouvrir_sante_systeme():
    fenetre = tk.Toplevel(root)
    fenetre.title(t("health_title"))
    fenetre.configure(bg=CARD)
    fenetre.resizable(True, True)
    fenetre.transient(root)

    tk.Label(fenetre, text=t("health_header"), font=("Segoe UI", 18, "bold"), fg=GREEN, bg=CARD).pack(anchor="w", padx=20, pady=(18, 4))
    tk.Label(fenetre, text=t("health_subtitle"), font=("Segoe UI", 10), fg=SECONDARY, bg=CARD).pack(anchor="w", padx=20, pady=(0, 12))

    resume_raspberry_var = tk.StringVar(value=t('interface_text_5977'))
    resume_raspberry = tk.Label(
        fenetre,
        textvariable=resume_raspberry_var,
        font=("Segoe UI", 10, "bold"),
        fg=GREEN,
        bg=LIGHT_GREEN,
        anchor="w",
        padx=12,
        pady=8,
        relief="flat",
    )
    resume_raspberry.pack(fill="x", padx=20, pady=(0, 12))

    zone = tk.Text(fenetre, width=104, height=17, wrap="word", bg=BG, fg=TEXT, relief="flat", font=("Segoe UI", 9))
    zone.pack(fill="both", expand=True, padx=20, pady=(0, 12))

    tableau_frame = tk.Frame(fenetre, bg=CARD)
    tableau_frame.pack(fill="both", expand=False, padx=20, pady=(0, 12))
    colonnes = ("plante", "capteur", "mesures", "derniere", "passif", "historique")
    tableau_capteurs = ttk.Treeview(tableau_frame, columns=colonnes, show="headings", height=7)
    for colonne, titre, largeur, ancre in [
        ("plante", t('plant'), 140, "w"),
        ("capteur", t('sensor'), 130, "w"),
        ("mesures", t('comparison_report_20'), 80, "center"),
        ("derniere", t('interface_text_6002'), 150, "center"),
        ("passif", t('interface_text_5979'), 70, "center"),
        ("historique", t('history_title'), 80, "center"),
    ]:
        tableau_capteurs.heading(colonne, text=titre)
        tableau_capteurs.column(colonne, width=largeur, anchor=ancre)
    tableau_capteurs.pack(side="left", fill="both", expand=True)
    scrollbar_capteurs = ttk.Scrollbar(tableau_frame, orient="vertical", command=tableau_capteurs.yview)
    scrollbar_capteurs.pack(side="right", fill="y")
    tableau_capteurs.configure(yscrollcommand=scrollbar_capteurs.set)

    def rafraichir():
        resume = resume_sante_raspberry()
        resume_raspberry_var.set(resume["texte"])
        resume_raspberry.configure(fg=resume["couleur"], bg=resume["fond"])
        zone.configure(state="normal")
        zone.delete("1.0", "end")
        zone.insert("1.0", texte_sante_systeme(resume["etat"]))
        zone.configure(state="disabled")
        for item in tableau_capteurs.get_children():
            tableau_capteurs.delete(item)
        diagnostic = database.get_diagnostic_global()
        for capteur in diagnostic["capteurs"]:
            tableau_capteurs.insert("", "end", values=(
                capteur[3] or t('interface_text_5960_more'),
                capteur[1] or t('interface_text_6003').format(v0=capteur[0]),
                capteur[4] or 0,
                capteur[5] or t('capteur_infos_text_97_more'),
                capteur[6] or 0,
                capteur[8] or 0,
            ))

    fenetre.bind('<<GruterraDataChanged>>', lambda event: rafraichir())

    def copier():
        texte = texte_sante_systeme()
        root.clipboard_clear()
        root.clipboard_append(texte)
        status_var.set(t('interface_text_6038'))

    rafraichir()

    boutons = tk.Frame(fenetre, bg=CARD)
    boutons.pack(fill="x", padx=20, pady=(0, 16))
    tk.Button(boutons, text=t("refresh_button"), command=rafraichir, bg=LIGHT_GREEN, fg=GREEN, activebackground=LIGHT_GREEN, relief="flat", cursor="hand2").pack(side="left", padx=(0, 8))
    tk.Button(boutons, text=t("copy"), command=copier, bg=LIGHT_BLUE, fg=BLUE, activebackground=LIGHT_BLUE, relief="flat", cursor="hand2").pack(side="left")
    def ouvrir_suivi_sauvegardes():
        from raspberry_backup_status_ui import open_window
        open_window(fenetre, palette={'card':CARD,'bg':BG,'text':TEXT,'secondary':SECONDARY,'button_bg':LIGHT_BLUE,'button_fg':BLUE}, t=t, demo=os.environ.get('BOTANEO_DEMO')=='1')
    tk.Button(boutons, text=t('backup_status_title'), command=ouvrir_suivi_sauvegardes, bg=LIGHT_BLUE, fg=BLUE, activebackground=LIGHT_BLUE, relief='flat', cursor='hand2').pack(side='left', padx=(8,0))
    tk.Button(boutons, text=t("close"), command=fenetre.destroy, bg=BG, fg=TEXT, relief="flat", cursor="hand2").pack(side="right")

def ouvrir_parametres():
    fenetre = tk.Toplevel(root)
    fenetre.title(t("settings_title"))
    fenetre.configure(bg=CARD)
    fenetre.resizable(True, True)
    hauteur = min(760, max(400, fenetre.winfo_screenheight() - 120))
    fenetre.geometry(f"760x{hauteur}")
    fenetre.minsize(560, min(440, hauteur))
    pied = tk.Frame(fenetre, bg=CARD)
    pied.pack(side="bottom", fill="x")
    zone = tk.Frame(fenetre, bg=CARD)
    zone.pack(fill="both", expand=True)
    defilement = tk.Canvas(zone, bg=CARD, highlightthickness=0)
    barre_defilement = ttk.Scrollbar(zone, orient="vertical", command=defilement.yview)
    barre_defilement.pack(side="right", fill="y")
    defilement.pack(side="left", fill="both", expand=True)
    defilement.configure(yscrollcommand=barre_defilement.set)
    contenu = tk.Frame(defilement, bg=CARD)
    contenu_id = defilement.create_window((0, 0), window=contenu, anchor="nw")
    contenu.bind("<Configure>", lambda event: defilement.configure(scrollregion=defilement.bbox("all")))
    defilement.bind("<Configure>", lambda event: defilement.itemconfigure(contenu_id, width=event.width))

    def defiler_parametres(event):
        if isinstance(event.widget, (tk.Text, tk.Listbox, ttk.Treeview, ttk.Combobox)):
            return
        if defilement.yview() == (0.0, 1.0):
            return
        delta = getattr(event, "delta", 0)
        pas = (-1 if delta > 0 else 1) if delta else (-1 if getattr(event, "num", None) == 4 else 1)
        defilement.yview_scroll(pas * 3, "units")
        return "break"

    fenetre.bind("<MouseWheel>", defiler_parametres, add="+")
    fenetre.bind("<Button-4>", defiler_parametres, add="+")
    fenetre.bind("<Button-5>", defiler_parametres, add="+")
    fenetre.transient(root)
    fenetre.grab_set()

    from ui_palette import draw_settings_icon
    settings_heading = tk.Frame(contenu, bg=CARD)
    settings_heading.pack(fill='x',padx=20,pady=(18,8))
    draw_settings_icon(settings_heading, {'BG': CARD, 'TEXT': TEXT})
    tk.Label(settings_heading,text=t('settings_header').lstrip('⚙️ '),font=('Segoe UI',16,'bold'),
             fg=TEXT,bg=CARD).pack(side='left',padx=(8,0))


    import meteo_nappes
    import home_assistant_ui
    tk.Button(contenu,text=t('ha_settings_title'),command=lambda:home_assistant_ui.open_window(fenetre,{key:globals()[key] for key in meteo_nappes.PALETTE}),bg=LIGHT_BLUE,fg=BLUE).pack(anchor='w',padx=20,pady=(0,8))
    import arome_credentials_ui
    tk.Button(contenu,text=t('arome_auth_title'),command=lambda:arome_credentials_ui.open_window(fenetre,{key:globals()[key] for key in meteo_nappes.PALETTE}),bg=LIGHT_BLUE,fg=BLUE).pack(anchor='w',padx=20,pady=(0,8))
    import pluie_meteofrance
    tk.Button(contenu,text=t('mf_rain_title'),command=lambda:pluie_meteofrance.open_window(fenetre,{key:globals()[key] for key in meteo_nappes.PALETTE}),bg=LIGHT_BLUE,fg=BLUE).pack(anchor='w',padx=20,pady=(0,8))
    import weather_sync
    tk.Button(contenu,text=t('weather_pi_preferences'),command=lambda:weather_sync.preferences(fenetre,{key:globals()[key] for key in meteo_nappes.PALETTE}),bg=LIGHT_BLUE,fg=BLUE).pack(anchor='w',padx=20,pady=(0,8))
    tk.Button(contenu, text=t('groundwater_settings'), command=lambda:meteo_nappes.ouvrir(fenetre,{key:globals()[key] for key in meteo_nappes.PALETTE}), bg=LIGHT_BLUE, fg=BLUE).pack(anchor='w', padx=20, pady=(0,8))

    affichage_bloc = tk.Frame(contenu, bg=LIGHT_GREEN, highlightbackground=BORDER, highlightthickness=1)
    affichage_bloc.pack(fill="x", padx=20, pady=(0, 12))

    tk.Label(
        affichage_bloc,
        text=t("display"),
        font=("Segoe UI", 11, "bold"),
        fg=GREEN,
        bg=LIGHT_GREEN
    ).pack(anchor="w", padx=12, pady=(10, 4))

    from ui_widgets import creer_drapeau
    options_langue = {"Français": "fr", "English": "en"}
    libelle_langue_courante = next((libelle for libelle, code in options_langue.items() if code == langue_interface), "Français")
    langue_var = tk.StringVar(value=libelle_langue_courante)
    ligne_langue = tk.Frame(affichage_bloc, bg=LIGHT_GREEN)
    ligne_langue.pack(fill="x", padx=12, pady=(0, 8))
    tk.Label(ligne_langue, text=t("language"), bg=LIGHT_GREEN, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left")
    drapeaux = {code: creer_drapeau(fenetre, code) for code in ("fr", "en")}
    choix_langue = tk.Menubutton(ligne_langue, textvariable=langue_var, image=drapeaux[langue_interface],
                               compound="left", bg=CARD, fg=TEXT, relief="raised", padx=8, pady=4,
                               activebackground=LIGHT_GREEN, activeforeground=TEXT, cursor="hand2")
    choix_langue.drapeaux = drapeaux
    menu_langue = tk.Menu(choix_langue, tearoff=False, bg=CARD, fg=TEXT)
    def selectionner_langue(libelle, code):
        langue_var.set(libelle)
        choix_langue.configure(image=drapeaux[code])
    for libelle, code in options_langue.items():
        menu_langue.add_command(label=libelle, image=drapeaux[code], compound="left",
                               command=lambda l=libelle, c=code: selectionner_langue(l, c))
    choix_langue.configure(menu=menu_langue)
    choix_langue.pack(side="left", padx=(10, 8))
    tk.Label(
        affichage_bloc,
        text=t("language_note"),
        bg=LIGHT_GREEN,
        fg=SECONDARY,
        font=("Segoe UI", 8),
        wraplength=420,
        justify="left",
    ).pack(anchor="w", padx=12, pady=(0, 8))

    def ouvrir_contributions():
        from contribution_locale import ouvrir_information
        ouvrir_information(fenetre)
    tk.Button(affichage_bloc, text=t('contribution_title'), command=ouvrir_contributions,
              bg=CARD, fg=TEXT, relief='flat').pack(anchor='w', padx=12, pady=(0,10))

    meteo_haut_var = tk.BooleanVar(value=meteo_affichee_en_haut())
    tk.Checkbutton(
        affichage_bloc,
        text=t("show_weather_top"),
        variable=meteo_haut_var,
        bg=LIGHT_GREEN,
        fg=TEXT,
        activebackground=LIGHT_GREEN,
        activeforeground=TEXT,
        selectcolor=CARD
    ).pack(anchor="w", padx=12, pady=(0, 10))

    plantes_accueil_var = tk.BooleanVar(value=plantes_affichees_sur_accueil())
    tk.Checkbutton(
        affichage_bloc,
        text=t("show_plants_home"),
        variable=plantes_accueil_var,
        bg=LIGHT_GREEN,
        fg=TEXT,
        activebackground=LIGHT_GREEN,
        activeforeground=TEXT,
        selectcolor=CARD
    ).pack(anchor="w", padx=12, pady=(0, 8))

    vue_compacte_var = tk.BooleanVar(value=vue_compacte_plantes_active())
    tk.Checkbutton(
        affichage_bloc,
        text=t("compact_plants"),
        variable=vue_compacte_var,
        bg=LIGHT_GREEN,
        fg=TEXT,
        activebackground=LIGHT_GREEN,
        activeforeground=TEXT,
        selectcolor=CARD
    ).pack(anchor="w", padx=12, pady=(0, 10))

    update_bloc = tk.Frame(contenu, bg=LIGHT_ORANGE, highlightbackground=BORDER, highlightthickness=1)
    update_bloc.pack(fill="x", padx=20, pady=(0, 12))
    tk.Label(update_bloc, text=t("updates_section"), font=("Segoe UI", 11, "bold"), fg=ORANGE, bg=LIGHT_ORANGE).pack(anchor="w", padx=12, pady=(10, 4))

    update_texte_frame = tk.Frame(update_bloc, bg=LIGHT_ORANGE)
    update_texte_frame.pack(fill="x", padx=12, pady=(0, 8))
    update_info_zone = tk.Text(
        update_texte_frame,
        width=68,
        height=7,
        wrap="word",
        bg=BG,
        fg=SECONDARY,
        insertbackground=TEXT,
        relief="flat",
        font=("Segoe UI", 8),
    )
    update_info_scroll = ttk.Scrollbar(update_texte_frame, orient="vertical", command=update_info_zone.yview)
    update_info_zone.configure(yscrollcommand=update_info_scroll.set)
    update_info_zone.pack(side="left", fill="both", expand=True)
    update_info_scroll.pack(side="right", fill="y")

    def set_update_info(texte):
        update_info_zone.configure(state="normal")
        update_info_zone.delete("1.0", "end")
        update_info_zone.insert("1.0", texte_interface_utf8_sur(texte))
        update_info_zone.configure(state="normal")

    set_update_info(t("updates_settings_help"))

    update_etat = {"prepare": False, "occupe": False}

    def actions_update(prepare=False, appliquer=False, occupe=False):
        update_etat["occupe"] = occupe
        verifier_button.configure(state="disabled" if occupe else "normal")
        preparer_button.pack_forget()
        appliquer_button.pack_forget()
        if prepare:
            preparer_button.configure(state="disabled" if occupe else "normal")
            preparer_button.pack(side="left", padx=(0, 8))
        if appliquer:
            appliquer_button.configure(state="disabled" if occupe else "normal")
            appliquer_button.pack(side="left")

    def settings_verifier_update():
        update_etat["prepare"] = False
        actions_update(occupe=True)
        set_update_info(t("update_checking"))
        def tache():
            try:
                diagnostic = botaneo_update.construire_diagnostic_mise_a_jour(Path(__file__).resolve().parent.parent, verifier_distant=True)
                texte = message_parcours_update(diagnostic)
                installable = update_installable_depuis_diagnostic(diagnostic)
                notes = str(diagnostic.get("version", {}).get("notes") or "").strip()
                if installable and notes:
                    texte += "\n\n" + notes
            except Exception as erreur:
                texte, installable = str(erreur), False
            def terminer():
                if not fenetre.winfo_exists():
                    return
                set_update_info(texte)
                actions_update(prepare=bool(installable))
            root.after(0, terminer)
        threading.Thread(target=tache, daemon=True).start()

    def settings_preparer_update():
        update_etat["prepare"] = False
        actions_update(prepare=True, occupe=True)
        set_update_info(t("update_preparing"))
        def tache():
            resultat = executer_assistant_update_a_propos(preparer=True)
            def terminer():
                if not fenetre.winfo_exists():
                    return
                update_etat["prepare"] = getattr(resultat, "code_retour", None) == 0
                set_update_info(resultat)
                actions_update(appliquer=update_etat["prepare"])
            root.after(0, terminer)
        threading.Thread(target=tache, daemon=True).start()

    def settings_appliquer_update():
        if not update_etat["prepare"] or update_etat["occupe"]:
            return
        actions_update(occupe=True)
        def afficher(texte):
            if fenetre.winfo_exists():
                set_update_info(texte)
                update_etat["prepare"] = False
                actions_update()
        lance = lancer_application_update(fenetre, afficher_resultat=afficher)
        # La confirmation peut être annulée : permettre un nouvel essai.
        if not lance and fenetre.winfo_exists() and update_etat["prepare"]:
            actions_update(appliquer=True)

    update_actions = tk.Frame(update_bloc, bg=LIGHT_ORANGE)
    update_actions.pack(fill="x", padx=12, pady=(0, 10))
    verifier_button = tk.Button(update_actions, text=t("check_updates"), command=settings_verifier_update, bg=BG, fg=TEXT, relief="flat", cursor="hand2")
    verifier_button.pack(side="left", padx=(0, 8))
    preparer_button = tk.Button(update_actions, text=t("prepare_update"), command=settings_preparer_update, bg=BG, fg=TEXT, relief="flat", cursor="hand2")
    appliquer_button = tk.Button(update_actions, text=t("apply_update"), command=settings_appliquer_update, bg=BG, fg=TEXT, relief="flat", cursor="hand2")

    bloc = tk.Frame(contenu, bg=LIGHT_BLUE, highlightbackground=BORDER, highlightthickness=1)
    bloc.pack(fill="x", padx=20, pady=(0, 12))

    tk.Label(
        bloc,
        text=t("auto_sync"),
        font=("Segoe UI", 11, "bold"),
        fg=BLUE,
        bg=LIGHT_BLUE
    ).pack(anchor="w", padx=12, pady=(10, 4))

    active_var = tk.BooleanVar(value=bool(auto_sync_config.get("active", True)))
    tk.Checkbutton(
        bloc,
        text=t("enable_auto_sync"),
        variable=active_var,
        bg=LIGHT_BLUE,
        fg=TEXT,
        activebackground=LIGHT_BLUE,
        activeforeground=TEXT,
        selectcolor=CARD
    ).pack(anchor="w", padx=12, pady=(0, 8))

    ligne_heure = tk.Frame(bloc, bg=LIGHT_BLUE)
    ligne_heure.pack(fill="x", padx=12, pady=(0, 8))

    tk.Label(ligne_heure, text=t("time"), bg=LIGHT_BLUE, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left")
    heure_var = tk.StringVar(value=auto_sync_config.get("heure", "18:00"))
    heure_entry = tk.Entry(ligne_heure, textvariable=heure_var, width=8, bg=BG, fg=TEXT, insertbackground=TEXT)
    heure_entry.pack(side="left", padx=(10, 4))
    tk.Label(ligne_heure, text=t("time_format_hint"), bg=LIGHT_BLUE, fg=SECONDARY, font=("Segoe UI", 8)).pack(side="left")

    tk.Label(
        bloc,
        text=t("allowed_days"),
        bg=LIGHT_BLUE,
        fg=TEXT,
        font=("Segoe UI", 9, "bold")
    ).pack(anchor="w", padx=12, pady=(4, 3))

    jours_frame = tk.Frame(bloc, bg=LIGHT_BLUE)
    jours_frame.pack(fill="x", padx=12, pady=(0, 8))

    jours_vars = []
    jours_config = set(auto_sync_config.get("jours", [0, 1, 2, 3, 4, 5, 6]))
    for index, nom in enumerate([t('interface_text_6210'), t('interface_text_6210_more'), t('interface_text_6210_more_more'), t('interface_text_6210_more_more_more'), t('interface_text_6210_more_more_more_more'), t('interface_text_6210_more_more_more_more_more'), t('interface_text_6210_more_more_more_more_more_more')]):
        var = tk.BooleanVar(value=index in jours_config)
        jours_vars.append(var)
        tk.Checkbutton(
            jours_frame,
            text=nom,
            variable=var,
            bg=LIGHT_BLUE,
            fg=TEXT,
            activebackground=LIGHT_BLUE,
            activeforeground=TEXT,
            selectcolor=CARD
        ).pack(side="left", padx=(0, 6))

    netatmo_bloc = tk.Frame(contenu, bg=LIGHT_GREEN, highlightbackground=BORDER, highlightthickness=1)
    netatmo_bloc.pack(fill="x", padx=20, pady=(0, 12))

    tk.Label(netatmo_bloc, text=t("netatmo"), font=("Segoe UI", 11, "bold"), fg=GREEN, bg=LIGHT_GREEN).pack(anchor="w", padx=12, pady=(10, 4))

    tk.Label(
        netatmo_bloc,
        text=t("add_public_favorite_station"),
        bg=LIGHT_GREEN,
        fg=TEXT,
        font=("Segoe UI", 9, "bold")
    ).pack(anchor="w", padx=12, pady=(0, 3))

    ligne_favori_netatmo = tk.Frame(netatmo_bloc, bg=LIGHT_GREEN)
    ligne_favori_netatmo.pack(fill="x", padx=12, pady=(0, 6))

    favori_netatmo_var = tk.StringVar(value="")
    tk.Entry(ligne_favori_netatmo, textvariable=favori_netatmo_var, width=42, bg=BG, fg=TEXT, insertbackground=TEXT).pack(side="left", fill="x", expand=True)

    nom_favori_netatmo_var = tk.StringVar(value="")
    tk.Entry(ligne_favori_netatmo, textvariable=nom_favori_netatmo_var, width=20, bg=BG, fg=TEXT, insertbackground=TEXT).pack(side="left", padx=(8, 0))

    tk.Label(netatmo_bloc, text=t("netatmo_favorite_hint"),
             bg=LIGHT_GREEN, fg=SECONDARY, font=("Segoe UI", 8), wraplength=420,
             justify="left").pack(anchor="w", padx=12, pady=(0, 8))

    diagnostic_netatmo = diagnostiquer_config_netatmo()
    couleur_netatmo = GREEN if diagnostic_netatmo.get("ok") else ORANGE
    tk.Label(
        netatmo_bloc,
        text=t("netatmo_connection_prefix").format(message=diagnostic_netatmo.get("message", t("netatmo_unknown_status"))),
        bg=LIGHT_GREEN,
        fg=couleur_netatmo,
        font=("Segoe UI", 9, "bold"),
        wraplength=520,
        justify="left"
    ).pack(anchor="w", padx=12, pady=(0, 2))
    tk.Label(
        netatmo_bloc,
        text=diagnostic_netatmo.get("details", ""),
        bg=LIGHT_GREEN,
        fg=SECONDARY,
        font=("Segoe UI", 8),
        wraplength=520,
        justify="left"
    ).pack(anchor="w", padx=12, pady=(0, 6))

    def creer_fichier_netatmo_depuis_parametres():
        ok, message = creer_config_netatmo_exemple()
        if ok:
            erreur.set(message)
            status_var.set(message)
        else:
            erreur.set(message)

    actions_netatmo = tk.Frame(netatmo_bloc, bg=LIGHT_GREEN)
    actions_netatmo.pack(fill="x", padx=12, pady=(0, 8))
    tk.Button(
        actions_netatmo,
        text=t("create_netatmo_file"),
        command=creer_fichier_netatmo_depuis_parametres,
        bg=BG,
        fg=TEXT,
        relief="flat",
        cursor="hand2"
    ).pack(side="left")
    tk.Label(
        actions_netatmo,
        text=t("netatmo_file_next_step"),
        bg=LIGHT_GREEN,
        fg=SECONDARY,
        font=("Segoe UI", 8),
        wraplength=360,
        justify="left"
    ).pack(side="left", padx=(10, 0))

    tk.Label(
        netatmo_bloc,
        text=t("netatmo_help_settings"),
        bg=LIGHT_GREEN,
        fg=SECONDARY,
        font=("Segoe UI", 8),
        wraplength=520,
        justify="left"
    ).pack(anchor="w", padx=12, pady=(0, 8))

    alertes_bloc = tk.Frame(contenu, bg=LIGHT_ORANGE, highlightbackground=BORDER, highlightthickness=1)
    alertes_bloc.pack(fill="x", padx=20, pady=(0, 12))

    tk.Label(alertes_bloc, text=t("alerts_section"), font=("Segoe UI", 11, "bold"), fg=ORANGE, bg=LIGHT_ORANGE).pack(anchor="w", padx=12, pady=(10, 4))

    email_var = tk.BooleanVar(value=bool(alertes_config.get("email_actif", False)))
    tk.Checkbutton(alertes_bloc, text=t("email_alerts_test_mode"), variable=email_var,
                  bg=LIGHT_ORANGE, fg=TEXT, activebackground=LIGHT_ORANGE,
                  activeforeground=TEXT, selectcolor=CARD).pack(anchor="w", padx=12, pady=(0, 6))

    ligne_email = tk.Frame(alertes_bloc, bg=LIGHT_ORANGE)
    ligne_email.pack(fill="x", padx=12, pady=(0, 6))
    tk.Label(ligne_email, text=t("recipient"), bg=LIGHT_ORANGE, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left")
    email_destinataire_var = tk.StringVar(value=alertes_config.get("email_destinataire", ""))
    tk.Entry(ligne_email, textvariable=email_destinataire_var, width=32, bg=BG, fg=TEXT, insertbackground=TEXT).pack(side="left", padx=(10, 4))

    ligne_batterie = tk.Frame(alertes_bloc, bg=LIGHT_ORANGE)
    ligne_batterie.pack(fill="x", padx=12, pady=(0, 6))
    tk.Label(ligne_batterie, text=t("battery_threshold"), bg=LIGHT_ORANGE, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left")
    seuil_batterie_var = tk.StringVar(value=str(alertes_config.get("seuil_batterie", 50)))
    tk.Entry(ligne_batterie, textvariable=seuil_batterie_var, width=6, bg=BG, fg=TEXT, insertbackground=TEXT).pack(side="left", padx=(10, 4))
    tk.Label(ligne_batterie, text="%", bg=LIGHT_ORANGE, fg=TEXT).pack(side="left")

    tk.Label(alertes_bloc, text=t("plants_with_email_reminder"), bg=LIGHT_ORANGE, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=12, pady=(4, 3))
    plantes_alertes_frame = tk.Frame(alertes_bloc, bg=LIGHT_ORANGE)
    plantes_alertes_frame.pack(fill="x", padx=12, pady=(0, 10))
    plantes_alertes_vars = []
    plantes_email = set(alertes_config.get("plantes_rappel_email", []))
    for plante in database.get_plantes():
        plante_id_param, nom_param = plante[0], plante[1]
        var = tk.BooleanVar(value=plante_id_param in plantes_email)
        plantes_alertes_vars.append((plante_id_param, var))
        tk.Checkbutton(plantes_alertes_frame, text=nom_param, variable=var,
                      bg=LIGHT_ORANGE, fg=TEXT, activebackground=LIGHT_ORANGE,
                      activeforeground=TEXT, selectcolor=CARD).pack(anchor="w")

    tk.Label(alertes_bloc, text=t("email_alerts_test_help"),
             bg=LIGHT_ORANGE, fg=SECONDARY, font=("Segoe UI", 8), wraplength=520,
             justify="left").pack(anchor="w", padx=12, pady=(0, 8))

    erreur = tk.StringVar()
    tk.Label(pied, textvariable=erreur, bg=CARD, fg=RED, wraplength=420).pack(fill="x", padx=20, pady=(0, 6))

    def selectionner_tous():
        for var in jours_vars:
            var.set(True)

    def jours_semaine():
        for index, var in enumerate(jours_vars):
            var.set(index < 5)

    raccourcis = tk.Frame(contenu, bg=CARD)
    raccourcis.pack(fill="x", padx=20, pady=(0, 8))

    tk.Button(raccourcis, text=t("every_day"), command=selectionner_tous, bg=BG, fg=TEXT, relief="flat", cursor="hand2").pack(side="left", padx=(0, 8))
    tk.Button(raccourcis, text=t("monday_to_friday"), command=jours_semaine, bg=BG, fg=TEXT, relief="flat", cursor="hand2").pack(side="left")

    def enregistrer():
        global langue_interface
        heure = heure_var.get().strip()
        try:
            heure_part, minute_part = heure.split(":", 1)
            heure_int = int(heure_part)
            minute_int = int(minute_part)
            if not (0 <= heure_int <= 23 and 0 <= minute_int <= 59):
                raise ValueError()
            heure = f"{heure_int:02d}:{minute_int:02d}"
        except Exception:
            erreur.set(t("invalid_time_example"))
            return

        jours = [index for index, var in enumerate(jours_vars) if var.get()]
        if not jours:
            erreur.set(t("select_day_or_disable_auto_sync"))
            return

        ancienne_heure = auto_sync_config.get("heure", "18:00")
        anciens_jours = list(auto_sync_config.get("jours", [0, 1, 2, 3, 4, 5, 6]))
        ancien_actif = bool(auto_sync_config.get("active", True))

        auto_sync_config["active"] = bool(active_var.get())
        auto_sync_config["heure"] = heure
        auto_sync_config["jours"] = jours

        reglages_changes = (
            ancienne_heure != heure
            or sorted(anciens_jours) != sorted(jours)
            or ancien_actif != bool(active_var.get())
        )

        if reglages_changes:
            auto_sync_config["derniere_date"] = None

        try:
            seuil_batterie = int(seuil_batterie_var.get().strip())
            if not (1 <= seuil_batterie <= 100):
                raise ValueError()
        except ValueError:
            erreur.set(t("invalid_battery_threshold_example"))
            return

        station_favorite_saisie = favori_netatmo_var.get().strip()
        if station_favorite_saisie:
            favori_ok, favori_message = ajouter_favori_netatmo_config(
                station_favorite_saisie,
                nom_favori_netatmo_var.get()
            )
            if not favori_ok:
                erreur.set(favori_message)
                return

        interface_layout_config["meteo_en_haut"] = bool(meteo_haut_var.get())
        interface_layout_config["plantes_sur_accueil"] = bool(plantes_accueil_var.get())
        interface_layout_config["vue_compacte_plantes"] = bool(vue_compacte_var.get())
        destinataire = email_destinataire_var.get().strip()
        if email_var.get() and not destinataire:
            erreur.set(t("email_recipient_required"))
            return

        alertes_config["email_actif"] = bool(email_var.get())
        alertes_config["email_mode"] = "preview"
        alertes_config["email_destinataire"] = destinataire
        alertes_config["seuil_batterie"] = seuil_batterie
        alertes_config["plantes_rappel_email"] = [pid for pid, var in plantes_alertes_vars if var.get()]

        nouvelle_langue = normaliser_langue(options_langue.get(langue_var.get(), langue_var.get()))

        sauvegarde_sync = sauvegarder_config_sync_auto()
        sauvegarde_layout = sauvegarder_layout_interface()
        sauvegarde_alertes = sauvegarder_config_alertes()
        sauvegarde_langue = sauvegarder_langue_interface(nouvelle_langue)

        if sauvegarde_sync and sauvegarde_layout and sauvegarde_alertes and sauvegarde_langue:
            langue_interface = nouvelle_langue
            actualiser_textes_interface()
            actualiser_affichage_sync_auto()
            fenetre.destroy()
            actualiser_interface()
            if station_favorite_saisie:
                status_var.set(favori_message)
            else:
                status_var.set(t("settings_saved"))
        else:
            erreur.set(t("settings_save_failed"))

    boutons = tk.Frame(pied, bg=CARD)
    boutons.pack(fill="x", padx=20, pady=(0, 15))

    tk.Button(boutons, text=t("save"), command=enregistrer, bg=LIGHT_GREEN, fg=TEXT, activebackground=LIGHT_GREEN, relief="flat", cursor="hand2").pack(side="right")
    tk.Button(boutons, text=t("cancel"), command=fenetre.destroy, bg=BG, fg=TEXT, relief="flat", cursor="hand2").pack(side="left")

    from ui_palette import polish_controls
    polish_controls(fenetre, {'BG': BG, 'CARD': CARD, 'TEXT': TEXT, 'SECONDARY': SECONDARY,
                             'BLUE': BLUE, 'LIGHT_BLUE': LIGHT_BLUE, 'GREEN': GREEN,
                             'LIGHT_GREEN': LIGHT_GREEN, 'BORDER': BORDER})
    heure_entry.focus_set()


# ============================================================
# ACTIONS
# ============================================================

def ouvrir_ajout_plante(*, on_created=None, parent=None):

    fenetre = tk.Toplevel(parent or root)
    fenetre.title(t("add_plant_title"))
    fenetre.configure(bg=CARD)
    fenetre.resizable(False, False)
    fenetre.transient(parent or root)
    fenetre.grab_set()

    champs = {}
    plante_selectionnee = tk.StringVar(value="")

    tk.Label(
        fenetre,
        text=t("plant_name"),
        bg=CARD,
        fg=TEXT,
        font=("Segoe UI", 9, "bold")
    ).pack(
        anchor="w",
        padx=20,
        pady=(12, 3)
    )

    nom_plante = ttk.Combobox(
        fenetre,
        width=46,
        values=mini_base_plantes.noms_plantes_connues()
    )
    nom_plante.pack(
        padx=20,
        fill="x"
    )
    champs["nom"] = nom_plante

    tk.Label(
        fenetre,
        text=t("plant_choose_known_help"),
        bg=CARD,
        fg=SECONDARY,
        font=("Segoe UI", 8)
    ).pack(
        anchor="w",
        padx=20,
        pady=(3, 0)
    )

    for cle, titre in (
        ("espece", t("species")),
        ("zone", t("room_or_zone"))
    ):
        tk.Label(
            fenetre,
            text=titre,
            bg=CARD,
            fg=TEXT,
            font=("Segoe UI", 9, "bold")
        ).pack(
            anchor="w",
            padx=20,
            pady=(12, 3)
        )

        entree = tk.Entry(
            fenetre,
            width=48,
            bg=BG,
            fg=TEXT,
            insertbackground=TEXT
        )

        entree.pack(
            padx=20,
            fill="x"
        )

        champs[cle] = entree

    tk.Label(
        fenetre,
        text=t("known_needs"),
        bg=CARD,
        fg=TEXT,
        font=("Segoe UI", 9, "bold")
    ).pack(
        anchor="w",
        padx=20,
        pady=(12, 3)
    )

    besoins = tk.Label(
        fenetre,
        textvariable=plante_selectionnee,
        bg=BG,
        fg=TEXT,
        justify="left",
        anchor="nw",
        wraplength=410,
        padx=10,
        pady=8
    )
    besoins.pack(
        padx=20,
        fill="x"
    )

    plante_selectionnee.set(
        t("known_plant_help")
    )

    def appliquer_plante_connue(event=None):

        plante = mini_base_plantes.trouver_plante(nom_plante.get())
        if not plante:
            plante_selectionnee.set(
                mini_base_plantes.resume_besoins(None)
            )
            return

        espece = plante.get("espece") or ""
        if espece:
            champs["espece"].delete(0, "end")
            champs["espece"].insert(0, espece)

        plante_selectionnee.set(
            mini_base_plantes.resume_besoins(plante)
        )

    def actualiser_propositions(event=None):

        texte = nom_plante.get()
        propositions = mini_base_plantes.chercher_plantes(texte)
        nom_plante.configure(values=propositions)

        plante = mini_base_plantes.trouver_plante(texte)
        if plante:
            appliquer_plante_connue()
        elif texte.strip():
            plante_selectionnee.set(
                t("unknown_plant_help")
            )
        else:
            plante_selectionnee.set(
                t("known_plant_help")
            )

    nom_plante.bind("<KeyRelease>", actualiser_propositions)
    nom_plante.bind("<<ComboboxSelected>>", appliquer_plante_connue)
    nom_plante.bind("<FocusOut>", appliquer_plante_connue)

    tk.Label(
        fenetre,
        text=t("location"),
        bg=CARD,
        fg=TEXT,
        font=("Segoe UI", 9, "bold")
    ).pack(
        anchor="w",
        padx=20,
        pady=(12, 3)
    )

    emplacement = ttk.Combobox(
        fenetre,
        state="readonly",
        width=46,
        values=[
            t("indoor"),
            t("outdoor")
        ]
    )

    emplacement.pack(
        padx=20,
        fill="x"
    )

    emplacement.current(0)

    erreur = tk.StringVar()

    tk.Label(
        fenetre,
        textvariable=erreur,
        bg=CARD,
        fg=RED,
        wraplength=390
    ).pack(
        padx=20,
        pady=8
    )

    def enregistrer():

        appliquer_plante_connue()

        nom = champs["nom"].get().strip()
        espece = champs["espece"].get().strip() or None
        zone = champs["zone"].get().strip() or None

        if not nom:
            erreur.set(t("plant_name_required"))
            return

        try:
            nouvelle_plante_id = database.ajouter_plante(
                nom,
                espece,
                emplacement.get(),
                zone
            )

        except Exception:
            erreur.set(
                t("plant_add_failed_db")
            )
            return

        fenetre.destroy()
        actualiser_interface()
        status_var.set(
            t("plant_added_status")
        )
        if on_created is not None:
            on_created(nouvelle_plante_id)

    boutons = tk.Frame(
        fenetre,
        bg=CARD
    )
    boutons.pack(
        fill="x",
        padx=0,
        pady=(0, 5)
    )

    tk.Button(
        boutons,
        text=t("add"),
        command=enregistrer,
        bg=LIGHT_GREEN,
        fg=TEXT,
        activebackground=LIGHT_GREEN,
        activeforeground=TEXT
    ).pack(
        side="right",
        padx=20,
        pady=15
    )

    tk.Button(
        boutons,
        text=t("cancel"),
        command=fenetre.destroy,
        bg=BG,
        fg=TEXT
    ).pack(
        side="left",
        padx=20,
        pady=15
    )

    champs["nom"].focus_set()
    return fenetre

def ouvrir_ajout_capteur():
    from sensor_setup_ui import open_window
    open_window(root, {key: globals()[key] for key in ('BG','CARD','TEXT','SECONDARY','BORDER','BLUE','LIGHT_BLUE','GREEN','LIGHT_GREEN','ORANGE','RED')},
                on_bluetooth=_ouvrir_ajout_capteur_ble,
                busy=lambda: netatmo_loading or str(sync_button['state']) == 'disabled')


def _ouvrir_ajout_capteur_ble(candidate=None):
    existing_id=(candidate or {}).get('registered_id')
    if netatmo_loading or str(sync_button['state']) == 'disabled':
        messagebox.showinfo(t("add_sensor_title"), t("wait_sync_before_sensor"), parent=root)
        return False
    plantes = database.get_plantes()
    occupes = {c[3] for c in database.get_capteurs() if c[8]}
    disponibles = [p for p in plantes if p[0] not in occupes]
    fenetre = tk.Toplevel(root)
    fenetre.title(t("add_sensor_title"))
    fenetre.configure(bg=CARD)
    fenetre.resizable(False, False)
    fenetre.transient(root)
    fenetre.grab_set()
    champs = []
    for titre in (t("sensor_name"), t("bluetooth_address")):
        tk.Label(fenetre, text=titre, bg=CARD, fg=TEXT).pack(anchor='w', padx=20, pady=(12, 3))
        entree = tk.Entry(fenetre, width=48, bg=BG, fg=TEXT, insertbackground=TEXT)
        entree.pack(padx=20, fill='x')
        champs.append(entree)
    tk.Label(fenetre, text=t("plant_to_link"), bg=CARD, fg=TEXT).pack(anchor='w', padx=20, pady=(12,3))
    choix = ttk.Combobox(fenetre, state='readonly', width=46,
                          values=[t('sensor_unassigned_choice')]+[f"{p[1]} (n° {p[0]})" for p in disponibles])
    choix.pack(padx=20, fill='x')
    choix.current(0)
    def creer_plante():
        def created(pid):
            occupes = {c[3] for c in database.get_capteurs() if c[8]}
            disponibles[:] = [p for p in database.get_plantes() if p[0] not in occupes]
            choix.configure(values=[t('sensor_unassigned_choice')]+[f"{p[1]} (n° {p[0]})" for p in disponibles])
            ids=[p[0] for p in disponibles]
            choix.current(ids.index(pid)+1 if pid in ids else 0)
        child=ouvrir_ajout_plante(on_created=created,parent=fenetre)
        def restore_grab(event):
            if event.widget is child and fenetre.winfo_exists():fenetre.grab_set()
        child.bind('<Destroy>',restore_grab,add='+')
    tk.Button(fenetre,text=t('sensor_create_plant'),command=creer_plante,
              bg=CARD,fg=TEXT,activebackground=CARD,activeforeground=TEXT).pack(anchor='w',padx=20,pady=6)
    tk.Label(fenetre,text=t('sensor_unassigned_help'),bg=CARD,fg=SECONDARY,
             wraplength=390,justify='left').pack(fill='x',padx=20,pady=4)
    erreur = tk.StringVar()
    tk.Label(fenetre, textvariable=erreur, bg=CARD, fg=RED, wraplength=390).pack(padx=20, pady=8)
    def enregistrer():
        try:
            index=choix.current()
            if index < 0:raise ValueError(t('plant_to_link'))
            pid=disponibles[index-1][0] if index else None
            sensor_name=champs[0].get()
            if existing_id is not None:
                ajout_capteur.associer_en_attente(existing_id,pid)
            else:
                ajout_capteur.ajouter(sensor_name, champs[1].get(), pid)
        except (ValueError, RuntimeError) as probleme:
            erreur.set(str(probleme))
            return
        except Exception:
            erreur.set(t("sensor_add_failed_db_backup"))
            return
        fenetre.destroy()
        actualiser_interface()
        status_var.set(t("sensor_added_status"))
        messagebox.showinfo(t('add_sensor_title'),t('sensor_registration_confirmed').format(
            name=sensor_name,
            plant=t('sensor_unassigned_choice') if pid is None else database.get_plante(pid)[1]),parent=root)
    tk.Button(fenetre, text=t("add"), command=enregistrer, bg=LIGHT_GREEN, fg=TEXT,
              activebackground=LIGHT_GREEN, activeforeground=TEXT).pack(side='right', padx=20, pady=15)
    tk.Button(fenetre, text=t("cancel"), command=fenetre.destroy, bg=BG, fg=TEXT).pack(side='left', padx=20, pady=15)
    if candidate:
        champs[0].insert(0,candidate['name'])
        champs[1].insert(0,candidate['address'])
        if existing_id is not None:
            for champ in champs:champ.configure(state='readonly')
    from meteo_nappes import harmoniser
    harmoniser(choix, {key: globals()[key] for key in ('BG','CARD','TEXT','SECONDARY','BORDER','BLUE','LIGHT_BLUE','GREEN','LIGHT_GREEN','ORANGE','RED')})
    champs[0].focus_set()
    return True


def _date_locale_depuis_mesure(valeur):
    try:
        date = datetime.fromisoformat(valeur)
        if date.tzinfo:
            date = date.astimezone().replace(tzinfo=None)
        return date
    except Exception:
        return None


def _resume_mesures_export(mesures, debut):
    points = []
    for mesure in mesures:
        date = _date_locale_depuis_mesure(mesure[1])
        if date and date >= debut:
            points.append((date, mesure))
    points.sort(key=lambda item: item[0])
    if not points:
        return None
    resume = {"count": len(points), "first": points[0], "last": points[-1]}
    for nom, index in (("temperature", 2), ("humidite", 3), ("luminosite", 4), ("conductivite", 5)):
        valeurs = [item[1][index] for item in points if item[1][index] is not None]
        if valeurs:
            resume[nom] = {
                "min": min(valeurs),
                "max": max(valeurs),
                "moy": sum(valeurs) / len(valeurs),
                "dernier": valeurs[-1]
            }
    if len(points) > 1:
        ecarts = [(b[0] - a[0]).total_seconds() / 3600 for a, b in zip(points, points[1:])]
        resume["plus_grand_trou"] = max(ecarts)
        resume["trous_importants"] = sum(1 for ecart in ecarts if ecart > 1.8)
    else:
        resume["plus_grand_trou"] = 0
        resume["trous_importants"] = 0
    return resume


def _ligne_stat(label, data, unite=""):
    if not data:
        return None
    suffixe = f" {unite}" if unite else ""
    return t('interface_text_6844').format(v0=label, v1=data['min'], v2=suffixe, v3=data['max'], v4=suffixe, v5=data['moy'], v6=suffixe, v7=data['dernier'], v8=suffixe)


def _format_export_valeur(valeur, unite="", decimales=0):
    if valeur is None:
        return t('interface_text_5146')
    try:
        nombre = float(valeur)
    except (TypeError, ValueError):
        return str(valeur)
    suffixe = f" {unite}" if unite else ""
    return f"{nombre:.{decimales}f}{suffixe}"


def _ajouter_resume_export(lignes, titre, resume):
    lignes.append(f"{titre} :")
    if not resume:
        lignes.append(t('interface_text_6861'))
        lignes.append("")
        return
    lignes.append(t('interface_text_6864').format(v0=resume['count']))
    for label, cle, unite in (
        (t('series_soil_humidity_short'), "humidite", "%"),
        (t('series_light_short'), "luminosite", "lux"),
        (t('series_temperature_short'), "temperature", "°C"),
        (t('series_conductivity_short'), "conductivite", "µS/cm"),
    ):
        ligne = _ligne_stat(label, resume.get(cle), unite)
        if ligne:
            lignes.append(ligne)
    lignes.append(t('interface_text_6874').format(v0=resume.get('plus_grand_trou', 0)))
    if resume.get("trous_importants"):
        lignes.append(t('interface_text_6876').format(v0=resume['trous_importants']))
    lignes.append("")


def _construire_expositions_export(evenements):
    points = []
    for evenement in evenements or []:
        date = _date_locale_depuis_mesure(evenement[2] if len(evenement) > 2 else None)
        type_evenement = (evenement[3] if len(evenement) > 3 and evenement[3] else "").strip().lower()
        titre = (evenement[4] if len(evenement) > 4 and evenement[4] else "").strip().lower()
        if not date or type_evenement != "exposition":
            continue
        if "sortie balcon" in titre:
            points.append((date, "sortie"))
        elif "retour intérieur" in titre or "retour interieur" in titre:
            points.append((date, "retour"))
    points.sort(key=lambda item: item[0])
    periodes = []
    sortie = None
    for date, action in points:
        if action == "sortie":
            sortie = date
        elif action == "retour" and sortie:
            if date > sortie:
                periodes.append((sortie, date))
            sortie = None
    if sortie:
        periodes.append((sortie, None))
    return periodes


def _mesure_dans_exposition(date, expositions, fin_defaut=None):
    for sortie, retour in expositions or []:
        fin = retour or fin_defaut or datetime.now()
        if sortie <= date <= fin:
            return True
    return False


def _resume_lumiere_contexte(mesures, expositions, debut):
    points = []
    fin_defaut = datetime.now()
    for mesure in mesures:
        date = _date_locale_depuis_mesure(mesure[1])
        if not date or date < debut or mesure[4] is None:
            continue
        try:
            lux = float(mesure[4])
        except (TypeError, ValueError):
            continue
        points.append((date, lux, _mesure_dans_exposition(date, expositions, fin_defaut)))
    if not points:
        return None

    valeurs = [lux for _, lux, _ in points]
    interieur = [lux for _, lux, dehors in points if not dehors]
    balcon = [lux for _, lux, dehors in points if dehors]
    return {
        "count": len(points),
        "moyenne": sum(valeurs) / len(valeurs),
        "maximum": max(valeurs),
        "interieur_count": len(interieur),
        "interieur_moyenne": (sum(interieur) / len(interieur)) if interieur else None,
        "interieur_maximum": max(interieur) if interieur else None,
        "balcon_count": len(balcon),
        "balcon_maximum": max(balcon) if balcon else None,
    }


def _ajouter_contexte_lumiere_export(lignes, mesures, evenements):
    expositions = _construire_expositions_export(evenements)
    maintenant = datetime.now()
    recentes = [
        (sortie, retour)
        for sortie, retour in expositions
        if sortie >= maintenant - timedelta(days=14)
    ]
    resume_7j = _resume_lumiere_contexte(mesures, expositions, maintenant - timedelta(days=7))
    resume_24h = _resume_lumiere_contexte(mesures, expositions, maintenant - timedelta(days=1))

    if not recentes and not resume_7j:
        return

    lignes.append(t('interface_text_6959'))
    if recentes:
        lignes.append(t('interface_text_6961').format(v0=len(recentes)))
        for sortie, retour in recentes[-4:]:
            if retour:
                duree = formater_duree_heures((retour - sortie).total_seconds() / 3600)
                lignes.append(t('interface_text_6965').format(v0=sortie.strftime('%d/%m %H:%M'), v1=retour.strftime('%H:%M'), v2=duree))
            else:
                lignes.append(t('interface_text_6967').format(v0=sortie.strftime('%d/%m %H:%M')))
    else:
        lignes.append(t('interface_text_6969'))

    for titre, resume in (("24 h", resume_24h), (t('period_7d'), resume_7j)):
        if not resume:
            continue
        ligne = t('interface_text_6974').format(v0=titre, v1=resume['moyenne'], v2=resume['maximum'])
        if resume["interieur_moyenne"] is not None:
            ligne += t('interface_text_6976').format(v0=resume['interieur_moyenne'])
            if resume["interieur_maximum"] is not None:
                ligne += t('interface_text_6954').format(v0=resume['interieur_maximum'])
        if resume["balcon_count"]:
            ligne += t('interface_text_6980').format(v0=resume['balcon_count'])
            if resume["balcon_maximum"] is not None:
                ligne += t('interface_text_6982').format(v0=resume['balcon_maximum'])
        lignes.append(ligne + ".")

    if resume_7j and resume_7j.get("balcon_count") and resume_7j.get("interieur_moyenne") is not None:
        lignes.append(t('interface_text_6986'))
    lignes.append("")


def generer_texte_analyse_plante(plante_id):
    plante = database.get_plante(plante_id)
    if not plante:
        return t('interface_text_6993')
    _, nom, espece, emplacement, zone = plante
    capteur = obtenir_capteur_plante(plante_id)
    mesures = database.get_mesures(plante_id=plante_id, limite=-1)
    mesures = sorted(mesures, key=lambda item: item[1] or "")
    dernier_arrosage = database.get_dernier_arrosage(plante_id)
    arrosages = database.get_arrosages_plante(plante_id, limite=10)
    sessions = database.get_sessions_arrosage_plante(plante_id, limite=50)
    derniere_session = sessions[0] if sessions else None

    lignes = []
    details = []
    if espece:
        details.append(espece)
    if emplacement:
        details.append(emplacement)
    if zone:
        details.append(zone)
    lignes.append(t('interface_text_7009').format(v0=nom) + (f" / {' · '.join(details)}" if details else ""))
    if capteur:
        lignes.append(t('interface_text_6987').format(v0=capteur[1], v1=capteur[2]))
    else:
        lignes.append(t('interface_text_7013'))
    lignes.append("")

    if dernier_arrosage and derniere_session and derniere_session.get('fractionnee'):
        lignes.append(t('last_watering_session'))
        lignes.append(f"- {formater_date(date_debut_session_iso(derniere_session))} : {formater_session_arrosage(derniere_session)}.")
        lignes.append("")
    elif dernier_arrosage:
        quantite = dernier_arrosage[3]
        quantite_txt = f"{quantite:g} ml" if quantite is not None else t("quantity_not_specified")
        type_eau = dernier_arrosage[8] if len(dernier_arrosage) > 8 else None
        commentaire = dernier_arrosage[7] if len(dernier_arrosage) > 7 else None
        lignes.append(t('interface_text_7021'))
        ligne = f"- {formater_date(dernier_arrosage[2])} : {quantite_txt}"
        if type_eau:
            ligne += t('interface_text_7000').format(v0=type_eau)
        if commentaire:
            ligne += t('interface_text_7002').format(v0=commentaire)
        lignes.append(ligne + ".")
        lignes.append("")

    if arrosages:
        lignes.append(t('interface_text_7031'))
        for arrosage in arrosages[:5]:
            quantite = arrosage[3]
            quantite_txt = f"{quantite:g} ml" if quantite is not None else t("quantity_not_specified")
            type_eau = arrosage[8] if len(arrosage) > 8 else None
            commentaire = arrosage[7] if len(arrosage) > 7 else None
            morceaux = [quantite_txt]
            if type_eau:
                morceaux.append(t('interface_text_7015').format(v0=type_eau))
            if commentaire:
                morceaux.append(t('interface_text_7017').format(v0=commentaire))
            lignes.append(f"- {formater_date(arrosage[2])} : " + ", ".join(morceaux) + ".")
        lignes.append("")

    try:
        evenements = database.get_journal_plante(plante_id, limite=50)
    except Exception:
        evenements = []
    if evenements:
        lignes.append(t('interface_text_7050'))
        for evenement in evenements:
            type_evenement = evenement[3] if len(evenement) > 3 else "observation"
            titre = evenement[4] if len(evenement) > 4 and evenement[4] else "Observation"
            commentaire = evenement[5] if len(evenement) > 5 else None
            date = evenement[2] if len(evenement) > 2 else ""
            texte = f"- {formater_date(date)} : {titre}"
            if type_evenement and type_evenement != titre:
                texte += f" ({type_evenement})"
            if commentaire:
                texte += f" — {commentaire}"
            lignes.append(texte)
        lignes.append("")

    try:
        from services.light_quality import mask_for_plant, mask_corrupted_soil
        _, soil_excluded = mask_corrupted_soil(mesures)
        mesures_export,light_excluded=mask_for_plant(database,plante_id,mesures)
        if light_excluded:lignes.append(t('light_zero_export_excluded').format(count=len(light_excluded)))
        if soil_excluded:lignes.append(t('soil_suspect_export_excluded').format(count=len(soil_excluded)))
    except Exception:
        mesures_export=[tuple(list(row[:4])+[None]+list(row[5:])) for row in mesures]
        lignes.append(t('light_zero_policy_unavailable'))
    _ajouter_contexte_lumiere_export(lignes, mesures_export, evenements)

    maintenant = datetime.now()
    for titre, debut in (
        (t('interface_text_7068'), maintenant - timedelta(days=1)),
        (t('interface_text_7069'), maintenant - timedelta(days=2)),
        (t('interface_text_7070'), maintenant - timedelta(days=7)),
    ):
        _ajouter_resume_export(lignes, titre, _resume_mesures_export(mesures_export, debut))

    if dernier_arrosage:
        debut_session = date_debut_session_iso(derniere_session) if derniere_session else dernier_arrosage[2]
        date_arrosage = _date_locale_depuis_mesure(debut_session)
        if date_arrosage:
            _ajouter_resume_export(lignes, t('interface_text_7077'), _resume_mesures_export(mesures_export, date_arrosage))
            autour = []
            for mesure in mesures_export:
                date = _date_locale_depuis_mesure(mesure[1])
                if date and date_arrosage - timedelta(hours=8) <= date <= date_arrosage + timedelta(hours=6):
                    autour.append((date, mesure))
            if autour:
                lignes.append(t('interface_text_7084'))
                for date, mesure in autour[-18:]:
                    lignes.append(
                        t('interface_text_7087').format(v0=date.strftime('%d/%m %H:%M'), v1=_format_export_valeur(mesure[3], '%'), v2=_format_export_valeur(mesure[4], 'lux'), v3=_format_export_valeur(mesure[2], '°C', 1), v4=_format_export_valeur(mesure[5], 'µS/cm'))
                    )
                lignes.append("")

    suivi = analyser_apres_arrosage(plante_id)
    if suivi:
        lignes.append(t('interface_text_7069_more'))
        lignes.append(f"- {suivi['titre']} : {suivi['detail']}")
        lignes.append("")

    lignes.append(t('interface_text_7101'))
    lignes.append(t('interface_text_7102'))
    lignes.append(t('interface_text_7103'))
    return texte_interface_utf8_sur("\n".join(lignes)).strip()


def copier_analyse_plante(plante_id):
    try:
        texte = generer_texte_analyse_plante(plante_id)
    except Exception as erreur:
        status_var.set(t('interface_text_7111').format(v0=erreur))
        return False
    try:
        root.clipboard_clear()
        root.clipboard_append(texte)
    except tk.TclError:
        status_var.set(t('plant_summary_copy_failed'))
        return False
    status_var.set(t('interface_text_7115'))
    return True


def afficher_message_analyse(plante_id):

    analyse_lumiere = analyser_lumiere_24h(plante_id)

    status_var.set(
        f"🔎 {analyse_lumiere['message']} - "
        f"{analyse_lumiere['detail']}"
    )


def afficher_details_capteur(adresse, nom):
    fenetre = tk.Toplevel(root)
    fenetre.title(t('interface_text_7130') + str(nom))
    fenetre.geometry("720x520")
    fenetre.configure(bg=BG)
    zone = tk.Text(fenetre, bg=CARD, fg=TEXT, insertbackground=TEXT,
                   wrap="word", relief="flat", font=("Segoe UI", 10), padx=15, pady=15)
    scroll = tk.Scrollbar(fenetre, command=zone.yview)
    zone.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    zone.pack(fill="both", expand=True, padx=12, pady=12)
    zone.insert("1.0", t('interface_text_7111_more') + str(adresse) + "\n\n" + details_infos(lire_infos(adresse)))
    zone.configure(state="disabled")


def bluetooth_pret_pour_historique():
    if derniere_operation_bluetooth is None:
        return True, 0

    ecoule = (datetime.now() - derniere_operation_bluetooth).total_seconds()
    attente = 45

    if ecoule >= attente:
        return True, 0

    return False, int(attente - ecoule) + 1


def importer_historique_miflora_plante(plante_id, nom_plante):
    """Import manuel de l'historique Mi Flora, sans effacement."""

    global import_historique_en_cours

    if import_historique_en_cours:
        messagebox.showinfo(
            t('interface_text_7135'),
            t('interface_text_7164'),
            parent=root
        )
        return

    if netatmo_loading or str(sync_button["state"]) == "disabled":
        messagebox.showinfo(
            t('interface_text_7135'),
            t('interface_text_7172'),
            parent=root
        )
        return

    pret_bluetooth, secondes_attente = bluetooth_pret_pour_historique()
    if not pret_bluetooth:
        messagebox.showinfo(
            t('interface_text_7135'),
            t('interface_text_7181').format(v0=secondes_attente),
            parent=root
        )
        return

    capteur = obtenir_capteur_plante(plante_id)
    if capteur is None:
        messagebox.showinfo(
            t('interface_text_7135'),
            t('interface_text_7190'),
            parent=root
        )
        return

    import_historique_en_cours = True
    status_var.set(t('interface_text_7168').format(v0=nom_plante))
    sync_detail_var.set(t('interface_text_7197'))

    def arriere_plan():
        global import_historique_en_cours
        try:
            resultat = sync_miflora.importer_historique_capteur_sync(capteur[0], force_pc=False)
        except Exception as erreur:
            resultat = {
                "ok": False,
                "message": t('interface_text_7178').format(v0=erreur)
            }

        def terminer():
            global import_historique_en_cours, derniere_operation_bluetooth
            import_historique_en_cours = False
            derniere_operation_bluetooth = datetime.now()
            sauvegarder_resultat_import_historique(capteur[0], resultat)

            if resultat.get("ok"):
                action = resultat.get("historique_action")
                if action == "rien_de_nouveau":
                    status_var.set(t('interface_text_7218'))
                    titre_message = t('interface_text_7219')
                else:
                    status_var.set(t('interface_text_7221'))
                    titre_message = t('interface_text_7135')
                sync_detail_var.set(resultat.get("message", t('interface_text_7195')))
                actualiser_interface()
                messagebox.showinfo(
                    titre_message,
                    resultat.get("message", t('interface_text_7195')),
                    parent=root
                )
            else:
                status_var.set(t('history_import_failed'))
                sync_detail_var.set(resultat.get("message", t('interface_text_7204')))
                actualiser_interface()
                messagebox.showerror(
                    t('interface_text_7135'),
                    resultat.get("message", t('interface_text_7204')),
                    parent=root
                )

        root.after(0, terminer)

    threading.Thread(
        target=arriere_plan,
        daemon=True
    ).start()


def plante_a_historique_mesures(plante_id):
    try:
        return bool(database.get_mesures(plante_id=plante_id, limite=1))
    except Exception:
        return False



def plantes_avec_historique_mesures(exclure_plante_id=None, limite=6):
    plantes = []
    try:
        for plante in database.get_plantes():
            if exclure_plante_id is not None and plante[0] == exclure_plante_id:
                continue
            if plante_a_historique_mesures(plante[0]):
                plantes.append(plante)
            if len(plantes) >= limite:
                break
    except Exception:
        pass
    return plantes



def afficher_raccourcis_historique(plante_id):
    plante = database.get_plante(plante_id)
    nom_plante = plante[1] if plante else t('interface_text_7274')
    raccourcis = plantes_avec_historique_mesures(
        exclure_plante_id=plante_id
    )

    fenetre = tk.Toplevel(root)
    fenetre.title(t("history_title"))
    fenetre.configure(bg=CARD)
    fenetre.transient(root)
    fenetre.grab_set()
    fenetre.geometry("520x320")
    fenetre.minsize(480, 260)

    contenu = tk.Frame(fenetre, bg=CARD)
    contenu.pack(fill="both", expand=True, padx=22, pady=18)

    tk.Label(
        contenu,
        text=t("measurement_history_title"),
        font=("Segoe UI", 15, "bold"),
        fg=TEXT,
        bg=CARD,
        anchor="w"
    ).pack(fill="x")

    tk.Label(
        contenu,
        text=(
            t("plant_no_sensor_measurements").format(plant=nom_plante)
        ),
        font=("Segoe UI", 10),
        fg=SECONDARY,
        bg=CARD,
        wraplength=460,
        justify="left",
        anchor="w"
    ).pack(fill="x", pady=(10, 12))

    if raccourcis:
        tk.Label(
            contenu,
            text=t("open_available_history"),
            font=("Segoe UI", 10, "bold"),
            fg=TEXT,
            bg=CARD,
            anchor="w"
        ).pack(fill="x", pady=(0, 6))

        for plante_historique in raccourcis:
            nom_historique = plante_historique[1]
            tk.Button(
                contenu,
                text=f"📈 {nom_historique}",
                font=("Segoe UI", 9, "bold"),
                bg=LIGHT_GREEN,
                fg=GREEN,
                activebackground=LIGHT_GREEN,
                activeforeground=GREEN,
                relief="flat",
                cursor="hand2",
                command=lambda pid=plante_historique[0]: (
                    fenetre.destroy(),
                    historique_depuis_accueil(pid)
                )
            ).pack(fill="x", pady=3)
    else:
        tk.Label(
            contenu,
            text=(
                t("no_history_any_plant")
            ),
            font=("Segoe UI", 10),
            fg=SECONDARY,
            bg=CARD,
            wraplength=460,
            justify="left",
            anchor="w"
        ).pack(fill="x", pady=(0, 10))

    tk.Button(
        contenu,
        text=t("close"),
        font=("Segoe UI", 9, "bold"),
        bg=BG,
        fg=TEXT,
        activebackground=BG,
        activeforeground=TEXT,
        relief="flat",
        cursor="hand2",
        command=fenetre.destroy
    ).pack(anchor="e", pady=(12, 0))



def historique_depuis_accueil(plante_id):
    """Open plant navigation first; retain the existing fallback for filtered plants."""
    ouvrir_vue_plantes()
    if consulter_plante_integree(plante_id, "history"):
        return
    if plante_a_historique_mesures(plante_id):
        ouvrir_historique(root, plante_id, synchroniser)
    else:
        afficher_raccourcis_historique(plante_id)


def afficher_message_historique(plante_id):
    if consulter_plante_integree(plante_id, "history"): return
    if plante_a_historique_mesures(plante_id):
        ouvrir_historique(root, plante_id, synchroniser)
    else:
        afficher_raccourcis_historique(plante_id)



def capteurs_actifs_par_plante():
    capteurs = {}
    try:
        for capteur in database.get_capteurs():
            plante_id = capteur[3]
            actif = bool(capteur[8]) if len(capteur) > 8 else False
            if plante_id is not None and actif:
                capteurs.setdefault(plante_id, []).append(capteur)
    except Exception:
        return None
    return capteurs


def delai_rappel_arrosage(date_rappel, reference=None):
    jours = jours_avant(date_rappel, reference)
    if jours is None:
        return t('interface_text_7368')

    if jours < 0:
        return t('interface_text_7399').format(v0=abs(jours), v1='s' if abs(jours) != 1 else '')
    if jours == 0:
        return t('interface_text_7373')
    if jours == 1:
        return t('interface_text_7375')
    return t('interface_text_7404').format(v0=jours)


def rappel_mail_texte(plante_id, date_rappel, reference=None):
    if not plante_avec_rappel_email(plante_id):
        return None
    reference = reference or datetime.now()
    try:
        date_rappel = vers_local_naif(date_rappel)
        date_mail = date_rappel - timedelta(days=7)
    except Exception:
        return t('interface_text_7416')
    if date_mail.date() <= reference.date():
        return t('interface_text_7418')
    return t('interface_text_7419').format(v0=formater_date(date_mail.isoformat(timespec='seconds')))


def ajouter_alerte(liste, niveau, titre, detail):
    couleurs = {
        "danger": (RED, LIGHT_RED),
        "attention": (ORANGE, LIGHT_ORANGE),
        "info": (BLUE, LIGHT_BLUE),
        "ok": (GREEN, LIGHT_GREEN),
    }
    couleur, fond = couleurs.get(niveau, (SECONDARY, BG))
    liste.append({"niveau": niveau, "titre": titre, "detail": detail, "couleur": couleur, "fond": fond})


def alerte_humidite_basse(capteur, dernier_arrosage, maintenant):
    """Dernier relevé du capteur local actif ; aucune donnée de test HA."""
    import math
    mesures = database.get_mesures_capteur(capteur[0], limite=1)
    if not mesures:
        return None
    mesure = mesures[0]
    if mesure[3] is None or isinstance(mesure[3], bool):
        return None
    try:
        humidite = float(mesure[3])
        age = minutes_depuis(mesure[1], maintenant)
        if vers_local_naif(mesure[1]) > maintenant:
            return None
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(humidite) or not 0 <= humidite < 20 or age is None or age >= 48 * 60:
        return None
    # Une valeur antérieure à un nouvel apport ne décrit pas sa réponse.
    if dernier_arrosage and dernier_arrosage[2]:
        try:
            if vers_local_naif(dernier_arrosage[2]) >= vers_local_naif(mesure[1]):
                return None
        except (TypeError, ValueError, OverflowError):
            return None
    return t("alerts_low_soil_detail").format(
        sensor=capteur[1], value=f"{humidite:g}", date=formater_date(mesure[1]))


def construire_alertes(plantes, *, inclure_globales=True):
    alertes = []
    capteurs_par_plante = capteurs_actifs_par_plante()
    capteurs_inconnus = capteurs_par_plante is None
    if capteurs_inconnus:
        capteurs_par_plante = {}
        ajouter_alerte(alertes, "info", t("alerts_sensor_list_unavailable"), t("alerts_data_unavailable_detail"))
    maintenant = datetime.now()

    for plante in plantes:
        plante_id = plante[0]
        nom = plante[1]
        capteurs = capteurs_par_plante.get(plante_id, [])

        try:
            from services.suivi_pompe import evaluate_profile
            pompe=evaluate_profile(database,plante_id,maintenant)
            if pompe['state'] in ('no_reaction','insufficient','schedule_unknown'):
                detail=t('pump_status_'+pompe['state'])
                if pompe.get('expected_at'):
                    detail+=' '+t('pump_expected').format(date=pompe['expected_at'].strftime('%d/%m/%Y %H:%M'))
                ajouter_alerte(alertes,'attention' if pompe['state']=='no_reaction' else 'info',
                               t('pump_alert_title').format(plant=nom),detail)
        except Exception:
            # An optional pump check must not block any existing alert.
            pass

        from services.suivi_arrosage_alertes import charger_contextes, dernier_signal_sante
        try:
            contextes_arrosage = charger_contextes(database, plante_id, capteurs, maintenant)
            signal_sante = dernier_signal_sante(database, plante_id, maintenant)
        except Exception:
            contextes_arrosage = {}
            signal_sante = None
            ajouter_alerte(alertes, "info", t("alerts_data_unavailable_title").format(plant=nom),
                           t("alerts_data_unavailable_detail"))
        if signal_sante:
            ajouter_alerte(alertes, "attention", t("watering_context_health_title").format(plant=nom), signal_sante)

        try:
            suivi_arrosage = analyser_apres_arrosage(plante_id)
        except Exception:
            suivi_arrosage = None
            ajouter_alerte(alertes, "info", t("alerts_data_unavailable_title").format(plant=nom),
                           t("alerts_data_unavailable_detail"))
        if suivi_arrosage and (suivi_arrosage["niveau"] == "danger" or (not contextes_arrosage and suivi_arrosage["niveau"] == "attention")):
            ajouter_alerte(
                alertes,
                suivi_arrosage["niveau"],
                f"{suivi_arrosage['titre']} · {nom}",
                suivi_arrosage["detail"]
            )

        try:
            rappel = database.get_rappel_arrosage_actif(plante_id)
        except Exception:
            rappel = None
            ajouter_alerte(alertes, "info", t("alerts_reminder_unavailable").format(plant=nom),
                           t("alerts_data_unavailable_detail"))

        try:
            dernier_arrosage = database.get_dernier_arrosage(plante_id)
        except Exception:
            dernier_arrosage = None

        if not capteurs and not capteurs_inconnus:
            details_sans_capteur = [t('interface_text_7463')]
            niveau_sans_capteur = "info"
            titre_sans_capteur = t('interface_text_7465').format(v0=nom)

            if rappel and rappel[9]:
                try:
                    date_rappel = vers_local_naif(rappel[9])
                    delai_txt = delai_rappel_arrosage(date_rappel, maintenant)
                    details_sans_capteur.append(t('interface_text_7471').format(v0=delai_txt, v1=formater_date(rappel[9])))
                    mail_txt = rappel_mail_texte(plante_id, date_rappel, maintenant)
                    if mail_txt:
                        details_sans_capteur.append(mail_txt)
                    if date_rappel.date() <= maintenant.date():
                        niveau_sans_capteur = "danger"
                        titre_sans_capteur = t('interface_text_7477').format(v0=nom)
                    elif (date_rappel.date() - maintenant.date()).days <= 2:
                        niveau_sans_capteur = "attention"
                        titre_sans_capteur = t('interface_text_7480').format(v0=nom)
                except Exception:
                    details_sans_capteur.append(t('interface_text_7471').format(v0=delai_rappel_arrosage(rappel[9], maintenant), v1=formater_date(rappel[9])))
                    mail_txt = rappel_mail_texte(plante_id, rappel[9], maintenant)
                    if mail_txt:
                        details_sans_capteur.append(mail_txt)

            if dernier_arrosage and dernier_arrosage[2]:
                quantite = dernier_arrosage[3]
                quantite_txt = f"{quantite:g} ml" if quantite is not None else t("quantity_not_specified")
                details_sans_capteur.append(t('interface_text_7490').format(v0=formater_date(dernier_arrosage[2]), v1=quantite_txt))

            if not rappel:
                details_sans_capteur.append(t('interface_text_7493'))

            ajouter_alerte(alertes, niveau_sans_capteur, titre_sans_capteur, " ".join(details_sans_capteur))
        else:
            for capteur in capteurs:
                adresse = capteur[2]
                nom_capteur = capteur[1]
                try:
                    detail_humidite = alerte_humidite_basse(capteur, dernier_arrosage, maintenant)
                except Exception:
                    detail_humidite = None
                    ajouter_alerte(alertes, "info", t("alerts_low_soil_unavailable").format(plant=nom),
                                   t("alerts_data_unavailable_detail"))
                contexte_arrosage = contextes_arrosage.get(capteur[0])
                if contexte_arrosage:
                    detail_contexte = contexte_arrosage["detail"]
                    bouton_sync = globals().get('sync_button')
                    if bouton_sync is not None and str(bouton_sync['state']) == 'disabled':
                        detail_contexte += ' ' + t('watering_context_sync_pending')
                    ajouter_alerte(alertes, contexte_arrosage["niveau"],
                                   t("watering_context_title").format(plant=nom), detail_contexte)
                elif detail_humidite:
                    ajouter_alerte(alertes, "attention", t("alerts_low_soil_title").format(plant=nom),
                                   detail_humidite)
                infos = lire_infos(adresse)
                batterie = infos.get("batterie")
                seuil = int(alertes_config.get("seuil_batterie", 50))
                if batterie is not None and batterie <= seuil:
                    ajouter_alerte(alertes, "danger", t('interface_text_7476').format(v0=nom), t('interface_text_7476_more').format(v0=nom_capteur, v1=batterie, v2=seuil))
                elif batterie is not None and batterie <= min(seuil + 15, 100):
                    ajouter_alerte(alertes, "attention", t('interface_text_7506').format(v0=nom), f"{nom_capteur} : {batterie} %.")

                try:
                    derniere_sync = obtenir_derniere_synchronisation_capteur(capteur[0])
                    age_sync = minutes_depuis(derniere_sync, maintenant)
                    if age_sync is None:
                        ajouter_alerte(alertes, "info", t("alerts_sensor_unknown").format(plant=nom),
                                       t("alerts_sensor_unknown_detail").format(sensor=nom_capteur))
                    elif age_sync >= 48 * 60:
                        ajouter_alerte(alertes, "attention", t('interface_text_7514').format(v0=nom), t('interface_text_7514_more').format(v0=anciennete(derniere_sync)))
                except Exception:
                    ajouter_alerte(alertes, "info", t("alerts_sensor_unknown").format(plant=nom),
                                   t("alerts_data_unavailable_detail"))

        if (capteurs or capteurs_inconnus) and rappel and rappel[9]:
            try:
                date_rappel = vers_local_naif(rappel[9])
                if date_rappel.date() <= maintenant.date():
                    detail = t('interface_text_7494').format(v0=delai_rappel_arrosage(date_rappel, maintenant), v1=formater_date(rappel[9]))
                    mail_txt = rappel_mail_texte(plante_id, date_rappel, maintenant)
                    if mail_txt:
                        detail += " " + mail_txt
                    ajouter_alerte(alertes, "danger", t('interface_text_7526').format(v0=nom), detail)
                elif (date_rappel.date() - maintenant.date()).days <= 2:
                    detail = t('interface_text_7494').format(v0=delai_rappel_arrosage(date_rappel, maintenant), v1=formater_date(rappel[9]))
                    mail_txt = rappel_mail_texte(plante_id, date_rappel, maintenant)
                    if mail_txt:
                        detail += " " + mail_txt
                    ajouter_alerte(alertes, "attention", t('interface_text_7532').format(v0=nom), detail)
                elif plante_avec_rappel_email(plante_id) and (date_rappel.date() - maintenant.date()).days <= 7:
                    ajouter_alerte(alertes, "info", t('interface_text_7534').format(v0=nom), t('interface_text_7534_more').format(v0=delai_rappel_arrosage(date_rappel, maintenant), v1=formater_date(rappel[9]), v2=rappel_mail_texte(plante_id, date_rappel, maintenant)))
            except Exception:
                pass

    if not inclure_globales:
        return trier_alertes(alertes)

    etat_meteo = etat_prevision(prevision_2h_data, maintenant)
    if etat_meteo in ("expired", "unknown"):
        ajouter_alerte(alertes, "info", t("alerts_forecast_unavailable_title"),
                       t("alerts_forecast_expired" if etat_meteo == "expired" else "alerts_forecast_unknown"))
    if etat_meteo == "current":
        try:
            pluie = prevision_2h_data.get("pluie_2h")
            if pluie is not None and float(pluie) > 0:
                ajouter_alerte(alertes, "info", t('interface_text_7542'), t('interface_text_7542_more').format(v0=pluie))
        except Exception:
            pass
        try:
            rafale = prevision_2h_data.get("rafale")
            if rafale is not None and float(rafale) >= 35:
                ajouter_alerte(alertes, "attention", t('interface_text_7548'), t('interface_text_7548_more').format(v0=rafale))
        except Exception:
            pass

    return trier_alertes(alertes)


def lignes_email_depuis_alertes(alertes):
    lignes = [
        t('interface_text_7557'),
        "",
        t('interface_text_7559'),
        t('interface_text_7560'),
        "",
    ]
    if not alertes:
        lignes.append(t('interface_text_7564'))
        return lignes

    try:
        settings_email = botaneo_email.charger_parametres_email()
    except Exception:
        settings_email = None

    for alerte in alertes:
        niveau = alerte.get("niveau", "info")
        titre = alerte.get("titre", t('interface_text_7546'))
        detail = alerte.get("detail", "")
        try:
            statut_email = botaneo_email.resume_memoire_alerte(
                type_alerte=niveau,
                titre=titre,
                settings=settings_email,
            )
        except Exception:
            statut_email = t('interface_text_7583')
        lignes.append(f"[{niveau.upper()}] {titre}")
        if detail:
            lignes.append(str(detail))
        lignes.append(statut_email)
        lignes.append("")
    return lignes


def ouvrir_apercu_email_alertes(alertes):
    fenetre = tk.Toplevel(root)
    fenetre.title(t('interface_text_7594'))
    fenetre.configure(bg=CARD)
    fenetre.geometry("760x560+90+70")
    fenetre.transient(root)

    tk.Label(
        fenetre,
        text=t('interface_text_7601'),
        font=("Segoe UI", 16, "bold"),
        fg=TEXT,
        bg=CARD
    ).pack(anchor="w", padx=18, pady=(16, 4))

    tk.Label(
        fenetre,
        text=t('interface_text_7609'),
        font=("Segoe UI", 9),
        fg=SECONDARY,
        bg=CARD
    ).pack(anchor="w", padx=18, pady=(0, 10))

    zone = tk.Text(
        fenetre,
        wrap="word",
        bg=BG,
        fg=TEXT,
        insertbackground=TEXT,
        relief="flat",
        font=("Segoe UI", 9),
        padx=12,
        pady=12
    )
    zone.pack(fill="both", expand=True, padx=18, pady=(0, 12))

    try:
        apercu = botaneo_email.apercu_message_alerte(
            t('interface_text_7602'),
            lignes_email_depuis_alertes(alertes)
        )
    except Exception as erreur:
        lignes = [
            t('interface_text_7635'),
            "",
            t('interface_text_7637'),
            t('interface_text_7638'),
            str(CONFIG_DIR / "email.local.json"),
            "",
            t('interface_text_7641').format(v0=erreur),
            "",
            t('interface_text_7643'),
            "",
            *lignes_email_depuis_alertes(alertes),
        ]
        apercu = "\n".join(lignes)

    zone.insert("1.0", apercu)
    zone.configure(state="disabled")

    boutons = tk.Frame(fenetre, bg=CARD)
    boutons.pack(fill="x", padx=18, pady=(0, 14))

    def copier():
        fenetre.clipboard_clear()
        fenetre.clipboard_append(apercu)
        status_var.set(t('interface_text_7658'))

    tk.Button(
        boutons,
        text=t('interface_text_7662'),
        command=copier,
        bg=LIGHT_GREEN,
        fg=GREEN,
        relief="flat",
        cursor="hand2"
    ).pack(side="left")
    tk.Button(
        boutons,
        text=t("close"),
        command=fenetre.destroy,
        bg=BG,
        fg=TEXT,
        relief="flat",
        cursor="hand2"
    ).pack(side="right")


def afficher_tuile_alerte(parent, alerte):
    tuile = tk.Frame(parent, bg=alerte["fond"], highlightbackground=BORDER, highlightthickness=1)
    tuile.pack(fill="x", padx=12, pady=(0, 6))

    titre = tk.Label(tuile, text=t("alerts_level_" + alerte["niveau"]) + " · " + alerte["titre"],
                    font=("Segoe UI", 10, "bold"), fg=alerte["couleur"], bg=alerte["fond"],
                    anchor="w", justify="left")
    titre.pack(fill="x", padx=10, pady=(7, 0))
    detail = tk.Label(tuile, text=alerte["detail"], font=("Segoe UI", 9), fg=TEXT,
                     bg=alerte["fond"], anchor="w", justify="left")
    detail.pack(fill="x", padx=10, pady=(0, 7))
    def adapter(event):
        titre.configure(wraplength=max(180, event.width-24))
        detail.configure(wraplength=max(180, event.width-24))
    tuile.bind("<Configure>", adapter, add="+")


def afficher_centre_alertes(parent, plantes):
    alertes = construire_alertes(plantes)

    bloc = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
    bloc.pack(fill="x", padx=20, pady=(10, 12))

    entete = tk.Frame(bloc, bg=CARD)
    entete.pack(fill="x", padx=12, pady=(10, 6))

    nb_urgentes = sum(1 for a in alertes if a["niveau"] == "danger")
    nb_surveillance = sum(1 for a in alertes if a["niveau"] == "attention")

    if nb_urgentes:
        resume = t('interface_text_7701').format(v0=nb_urgentes, v1=nb_surveillance)
        couleur = RED
    elif nb_surveillance:
        resume = t('interface_text_7704').format(v0=nb_surveillance)
        couleur = ORANGE
    elif alertes:
        resume = t('interface_text_7679').format(v0=len(alertes))
        couleur = BLUE
    else:
        resume = t("alerts_no_important")
        couleur = GREEN

    tk.Label(entete, text=t('interface_text_7685'), font=("Segoe UI", 13, "bold"), fg=TEXT, bg=CARD, anchor="w").pack(side="left")
    tk.Button(
        entete,
        text=t('interface_text_7716'),
        font=("Segoe UI", 8, "bold"),
        bg=BG,
        fg=BLUE,
        activebackground=BG,
        activeforeground=BLUE,
        relief="flat",
        cursor="hand2",
        command=lambda a=alertes: ouvrir_apercu_email_alertes(a)
    ).pack(side="right", padx=(8, 0))
    tk.Label(bloc, text=resume, font=("Segoe UI", 9, "bold"), fg=couleur, bg=CARD,
             anchor="w", justify="left", wraplength=850).pack(fill="x", padx=12, pady=(0, 6))

    if not alertes:
        tk.Label(bloc, text=t('interface_text_7729'), font=("Segoe UI", 9), fg=SECONDARY, bg=CARD, anchor="w").pack(fill="x", padx=12, pady=(0, 10))
        return

    liste = tk.Frame(bloc, bg=CARD)
    liste.pack(fill="x")
    toutes = tk.BooleanVar(value=bool(getattr(parent, "alertes_depliees", False)))
    bascule = None
    def remplir_alertes():
        for widget in liste.winfo_children():
            widget.destroy()
        for alerte in (alertes if toutes.get() else alertes[:6]):
            afficher_tuile_alerte(liste, alerte)
        if bascule is not None:
            bascule.configure(text=t("alerts_show_less") if toutes.get() else t("alerts_show_all").format(count=len(alertes)-6))
    def basculer():
        toutes.set(not toutes.get())
        parent.alertes_depliees = toutes.get()
        remplir_alertes()
    if len(alertes) > 6:
        bascule = tk.Button(bloc, command=basculer, bg=BG, fg=BLUE, relief="flat", cursor="hand2")
        bascule.pack(anchor="w", padx=12, pady=(0, 10))
    remplir_alertes()


# ============================================================
# ACTUALISATION PLANTES
# ============================================================

def afficher_titre_section(parent, titre, detail=None):
    bloc = tk.Frame(parent, bg=BG)
    bloc.pack(fill="x", padx=20, pady=(10, 4))

    ligne = tk.Frame(bloc, bg=BG)
    ligne.pack(fill="x")

    tk.Label(
        ligne,
        text=titre,
        font=("Segoe UI", 15, "bold"),
        fg=TEXT,
        bg=BG,
        anchor="w"
    ).pack(side="left")

    if detail:
        tk.Label(
            ligne,
            text=detail,
            font=("Segoe UI", 9),
            fg=SECONDARY,
            bg=BG,
            anchor="e"
        ).pack(side="right")

    tk.Frame(
        bloc,
        bg=BORDER,
        height=1
    ).pack(fill="x", pady=(4, 0))



def actualiser_interface():

    from ui_data_events import notifier_donnees_modifiees
    notifier_donnees_modifiees(root)
    for widget in content_frame.winfo_children():
        if widget is not netatmo_frame:
            widget.destroy()
    netatmo_frame.pack_forget()

    plantes = database.get_plantes()
    meteo_en_haut = meteo_affichee_en_haut()

    if meteo_en_haut:
        afficher_titre_section(
            content_frame,
            t('interface_text_7790'),
            t('interface_text_7791')
        )
        netatmo_frame.pack(fill="x", padx=20, pady=(4, 8))
        afficher_netatmo()

    afficher_titre_section(
        content_frame,
        t('interface_text_7798'),
        t('interface_text_7771')
    )
    afficher_centre_alertes(content_frame, plantes)
    afficher_synthese_netatmo(content_frame)
    import meteo_nappes
    meteo_nappes.carte(content_frame,{key:globals()[key] for key in meteo_nappes.PALETTE})

    afficher_titre_section(
        content_frame,
        t('interface_text_7805'),
        t('interface_text_7806')
    )
    system_row=tk.Frame(content_frame,bg=BG)
    system_row.pack(fill='x',padx=20,pady=(0,8))
    system_row._home_system_row=True
    holders=[tk.Frame(system_row,bg=BG) for _ in range(2)]
    suivi_raspberry.card(holders[0],globals())
    from home_assistant_summary import card as carte_capteurs_home_assistant
    carte_capteurs_home_assistant(holders[1],{key:globals()[key] for key in (*meteo_nappes.PALETTE,'GREEN','SECONDARY')})
    for holder in holders:
        for card in holder.winfo_children():
            card.pack_configure(padx=0,pady=0)
            def wrap(event,card=card,previous_width=[None]):
                if previous_width[0]==event.width:return
                previous_width[0]=event.width
                for child in card.winfo_children():
                    if isinstance(child,tk.Label):
                        length=max(160,event.width-26)
                        if int(child.cget('wraplength'))!=length:child.configure(wraplength=length)
            card.bind('<Configure>',wrap,add='+')
    from ui_action_flow import reflow_actions
    for card in holders[0].winfo_children():
        for child in card.winfo_children():
            if isinstance(child,tk.Frame) and child.winfo_children():reflow_actions(child)
    previous_columns=[None]
    def arrange_system(event=None):
        columns=2 if system_row.winfo_width()>=1100 else 1
        if previous_columns[0]==columns:return
        previous_columns[0]=columns
        for index,holder in enumerate(holders):
            holder.grid(row=index//columns,column=index%columns,sticky='new',padx=(0,10 if columns==2 and index==0 else 0),pady=(0,8 if columns==1 and index==0 else 0))
        system_row.columnconfigure(0,weight=1,uniform='system')
        system_row.columnconfigure(1,weight=1 if columns==2 else 0,uniform='system' if columns==2 else '')
    system_row.bind('<Configure>',arrange_system)
    system_row.after_idle(arrange_system)

    if not plantes:

        tk.Label(
            content_frame,
            text=t("no_plants"),
            font=("Segoe UI", 16, "bold"),
            fg=TEXT,
            bg=BG
        ).pack(
            pady=80
        )

        if not meteo_en_haut:
            netatmo_frame.pack(fill="x", padx=20, pady=15)
            afficher_netatmo()
        return

    if plantes_affichees_sur_accueil():
        plantes_filtrees = [plante for plante in plantes if plante_passe_filtres(plante)]
        afficher_titre_section(
            content_frame,
            t('plants'),
            t('interface_text_7832').format(v0=len(plantes_filtrees), v1=len(plantes))
        )
        afficher_filtres_plantes(content_frame, plantes, plantes_filtrees)

        if not plantes_filtrees:
            tk.Label(
                content_frame,
                text=t("no_plant_filters"),
                font=("Segoe UI", 11, "bold"),
                fg=SECONDARY,
                bg=BG
            ).pack(pady=25)

        for plante in plantes_filtrees:

            if vue_compacte_plantes_active():
                creer_carte_plante_compacte(
                    content_frame,
                    plante
                )
            else:
                creer_carte_plante(
                    content_frame,
                    plante
                )
    else:
        afficher_titre_section(
            content_frame,
            t('plants'),
            t('interface_text_7861').format(v0=len(plantes))
        )
        bloc_plantes_masquees = tk.Frame(content_frame, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        bloc_plantes_masquees.pack(fill="x", padx=20, pady=(0, 12))
        tk.Label(
            bloc_plantes_masquees,
            text=t("plants_hidden_home"),
            font=("Segoe UI", 10),
            fg=SECONDARY,
            bg=CARD,
            anchor="w",
            justify="left",
            wraplength=900
        ).pack(fill="x", padx=12, pady=(10, 6))
        tk.Button(
            bloc_plantes_masquees,
            text=t("open_plants_view"),
            command=ouvrir_vue_plantes,
            bg=LIGHT_GREEN,
            fg=GREEN,
            relief="flat",
            cursor="hand2"
        ).pack(anchor="w", padx=12, pady=(0, 10))

    if not meteo_en_haut:
        afficher_titre_section(
            content_frame,
            t('interface_text_7790'),
            t('interface_text_7791')
        )
        netatmo_frame.pack(fill="x", padx=20, pady=(4, 8))
        afficher_netatmo()


def retourner_accueil():
    workspace = getattr(root, '_plant_workspace', None)
    if workspace is not None and workspace.winfo_exists():
        if not workspace.can_leave(): return
        root._plant_navigation_context = workspace.snapshot()
        workspace.destroy()
    root._plant_workspace = None
    scrollbar.pack(side='right', fill='y')
    canvas.pack(side='left', fill='both', expand=True)
    actualiser_interface()


def ouvrir_vue_plantes():
    from plant_workspace import Workspace
    current = getattr(root, '_plant_workspace', None)
    if current is not None and current.winfo_exists():
        current.focus_set()
        return
    canvas.pack_forget()
    scrollbar.pack_forget()
    workspace = Workspace(main_scroll_container, globals(), retourner_accueil, state=getattr(root, "_plant_navigation_context", None))
    root._plant_workspace = workspace
    workspace.pack(fill='both', expand=True)


def consulter_plante_integree(plante_id, vue):
    workspace = getattr(root, '_plant_workspace', None)
    if workspace is None or not workspace.winfo_exists(): return False
    if not workspace.can_leave(): return True
    if plante_id not in workspace.selection.ids: return False
    workspace.selection.current = plante_id
    workspace.show(vue)
    return True


# ============================================================
# HEADER
# ============================================================

header = tk.Frame(
    root,
    bg=CARD,
    height=105,
    highlightbackground=BORDER,
    highlightthickness=1
)

header.pack(
    fill="x"
)

header.pack_propagate(False)

try:
    logo_source = tk.PhotoImage(file=str(LOGO_PATH))
    logo_image = tk.PhotoImage(file=str(LOGO_HEADER_PATH))
    root.iconphoto(True, logo_source)
except tk.TclError:
    logo_image = None

if logo_image:
    logo_home_button = tk.Button(
        header, image=logo_image, text=t('nav_home'),
        bg=CARD, activebackground=CARD, relief='flat', borderwidth=0,
        highlightthickness=1, highlightbackground=CARD, highlightcolor=GREEN,
        cursor='hand2', takefocus=True, command=retourner_accueil
    )
    logo_home_button.pack(side='left', padx=(18, 10))
    logo_home_button.bind('<Return>', lambda event: logo_home_button.invoke())

brand_home_button = tk.Button(
    header, text='GRUTERRA', font=('Segoe UI', 21, 'bold'),
    fg=GREEN, bg=CARD, activeforeground=GREEN, activebackground=CARD,
    relief='flat', borderwidth=0, highlightthickness=1,
    highlightbackground=CARD, highlightcolor=GREEN,
    cursor='hand2', takefocus=True, command=retourner_accueil
)
brand_home_button.pack(side='left', padx=(0, 25))
brand_home_button.bind('<Return>', lambda event: brand_home_button.invoke())


tk.Label(
    header,
    textvariable=status_var,
    font=("Segoe UI", 9, "bold"),
    fg=GREEN,
    bg=CARD
).pack(
    side="left",
    padx=10
)


# ============================================================
# BARRE OUTILS
# ============================================================

toolbar = tk.Frame(
    root,
    bg=BG
)

toolbar.pack(
    fill="x",
    padx=20,
    pady=15
)


refresh_button = tk.Button(
    toolbar,
    text=t("refresh"),
    font=("Segoe UI", 9, "bold"),
    bg=CARD,
    fg=TEXT,
    activebackground=CARD,
    relief="flat",
    cursor="hand2",
    command=actualiser_interface
)

refresh_button.pack(
    side="left",
    padx=(0, 8)
)


sync_button = tk.Button(
    toolbar,
    text=t("sync_plain"),
    font=("Segoe UI", 9, "bold"),
    bg=GREEN,
    fg="white",
    activebackground=GREEN,
    activeforeground="white",
    relief="flat",
    cursor="hand2",
    command=synchroniser
)

sync_button.pack(
    side="left"
)


add_plant_button = tk.Button(
    toolbar,
    text=t("add_plant"),
    command=ouvrir_ajout_plante,
    font=("Segoe UI", 9, "bold"),
    bg=CARD,
    fg=TEXT,
    activebackground=CARD,
    activeforeground=TEXT,
    relief="flat",
    cursor="hand2"
)

add_plant_button.pack(
    side="left",
    padx=(8, 0)
)


add_sensor_button = tk.Button(toolbar, text=t("add_sensor"), command=ouvrir_ajout_capteur,
                              font=("Segoe UI", 9, "bold"), bg=CARD, fg=TEXT,
                              activebackground=CARD, activeforeground=TEXT, relief="flat", cursor="hand2")
add_sensor_button.pack(side="left", padx=8)

plants_view_button = tk.Button(toolbar, text=t("plants"), command=ouvrir_vue_plantes,
                               font=("Segoe UI", 9, "bold"), bg=CARD, fg=TEXT,
                               activebackground=CARD, activeforeground=TEXT, relief="flat", cursor="hand2")
plants_view_button.pack(side="left", padx=(0, 8))


settings_button = tk.Button(
    toolbar,
    text=t("settings"),
    command=ouvrir_parametres,
    font=("Segoe UI", 9, "bold"),
    bg=CARD,
    fg=TEXT,
    activebackground=CARD,
    activeforeground=TEXT,
    relief="flat",
    cursor="hand2"
)
from ui_palette import apply_settings_button
apply_settings_button(settings_button,t('settings'),{'TEXT': TEXT})
settings_button.pack(side="left", padx=(0, 8))

auto_sync_label = tk.Label(
    toolbar,
    textvariable=auto_sync_var,
    font=("Segoe UI", 8),
    bg=BG,
    fg=SECONDARY
)
auto_sync_label.pack(side="left", padx=(0, 8))


theme_button = tk.Button(
    toolbar,
    text=t("light_mode") if theme_sombre_actif else t("dark_mode"),
    font=("Segoe UI", 9, "bold"),
    bg=CARD,
    fg=TEXT,
    activebackground=CARD,
    relief="flat",
    cursor="hand2",
    command=basculer_theme
)

theme_button.pack(
    side="right"
)


about_button = tk.Button(
    toolbar,
    text=t("about"),
    command=ouvrir_a_propos,
    font=("Segoe UI", 9, "bold"),
    bg=CARD,
    fg=TEXT,
    activebackground=CARD,
    activeforeground=TEXT,
    relief="flat",
    cursor="hand2"
)
# Accessible from the More menu; retained for existing command references.

health_button = tk.Button(
    toolbar,
    text=t("health"),
    command=ouvrir_sante_systeme,
    font=("Segoe UI", 9, "bold"),
    bg=CARD,
    fg=TEXT,
    activebackground=CARD,
    activeforeground=TEXT,
    relief="flat",
    cursor="hand2"
)
# Accessible from the More menu; retained for existing command references.
maintenance_button = tk.Button(
    toolbar,
    text=t("maintenance"),
    command=ouvrir_maintenance,
    font=("Segoe UI", 9, "bold"),
    bg=CARD,
    fg=TEXT,
    activebackground=CARD,
    activeforeground=TEXT,
    relief="flat",
    cursor="hand2"
)
# Accessible from the More menu; retained for existing command references.


from home_toolbar import more_button, arrange
more_button_home = more_button(toolbar,
    [(t('health'), health_button.invoke), (t('maintenance'), maintenance_button.invoke),
     (t('about'), about_button.invoke)], t('toolbar_more'),
    {'CARD':CARD,'TEXT':TEXT,'LIGHT_GREEN':LIGHT_GREEN,'LIGHT_BLUE':LIGHT_BLUE})
arrange(toolbar,[sync_button, plants_view_button, add_plant_button, add_sensor_button,
                 settings_button, refresh_button, theme_button, more_button_home], auto_sync_label)


def actualiser_textes_interface():
    root.title(t("app_title"))
    add_plant_button.config(text=t("add_plant"))
    add_sensor_button.config(text=t("add_sensor"))
    plants_view_button.config(text=t("plants"))
    from ui_palette import apply_settings_button
    apply_settings_button(settings_button,t('settings'),{'TEXT': TEXT})
    about_button.config(text=t("about"))
    health_button.config(text=t("health"))
    maintenance_button.config(text=t("maintenance"))
    theme_button.config(text=t("light_mode") if theme_sombre_actif else t("dark_mode"))
    more_button_home.update_more(t('toolbar_more'),[t('health'),t('maintenance'),t('about')],
                                {'CARD':CARD,'TEXT':TEXT,'LIGHT_GREEN':LIGHT_GREEN,'LIGHT_BLUE':LIGHT_BLUE})
    toolbar.refresh_toolbar()


# ============================================================
# PANNEAU SYNCHRONISATION
# ============================================================

sync_frame = tk.Frame(
    root,
    bg=LIGHT_BLUE,
    highlightbackground=BORDER,
    highlightthickness=1
)

tk.Label(
    sync_frame,
    text=t("sync_panel_title"),
    font=("Segoe UI", 10, "bold"),
    fg=BLUE,
    bg=LIGHT_BLUE,
    anchor="w"
).pack(
    fill="x",
    padx=15,
    pady=(10, 2)
)


sync_detail_header = tk.Frame(sync_frame, bg=LIGHT_BLUE)
sync_detail_header.pack(fill="x", padx=15)

tk.Button(
    sync_detail_header,
    text=t("copy_status"),
    font=("Segoe UI", 8, "bold"),
    bg=CARD,
    fg=BLUE,
    activebackground=CARD,
    relief="flat",
    cursor="hand2",
    command=copier_statut_synchronisation
).pack(side="right")

tk.Label(
    sync_detail_header,
    text=t("copyable_status"),
    font=("Segoe UI", 8, "bold"),
    fg=SECONDARY,
    bg=LIGHT_BLUE,
    anchor="w"
).pack(side="left")

sync_detail_text = tk.Text(
    sync_frame,
    height=3,
    wrap="word",
    font=("Segoe UI", 9),
    fg=TEXT,
    bg=LIGHT_BLUE,
    relief="flat",
    borderwidth=0,
    highlightthickness=0,
    cursor="xterm"
)
sync_detail_text.pack(fill="x", padx=15, pady=(2, 0))
sync_detail_text.configure(state="disabled")
sync_var.trace_add("write", rafraichir_texte_synchronisation)
sync_detail_var.trace_add("write", rafraichir_texte_synchronisation)
sync_progress_var.trace_add("write", rafraichir_texte_synchronisation)
rafraichir_texte_synchronisation()


tk.Label(
    sync_frame,
    textvariable=sync_progress_var,
    font=("Segoe UI", 8, "bold"),
    fg=BLUE,
    bg=LIGHT_BLUE,
    anchor="w"
).pack(
    fill="x",
    padx=15,
    pady=(3, 10)
)


# ============================================================
# ZONE PRINCIPALE SCROLLABLE
# ============================================================

main_scroll_container = tk.Frame(
    root,
    bg=BG
)

main_scroll_container.pack(
    fill="both",
    expand=True
)


canvas = tk.Canvas(
    main_scroll_container,
    bg=BG,
    highlightthickness=0
)

scrollbar = tk.Scrollbar(
    main_scroll_container,
    orient="vertical",
    command=canvas.yview
)

canvas.configure(
    yscrollcommand=scrollbar.set
)

scrollbar.pack(
    side="right",
    fill="y"
)

canvas.pack(
    side="left",
    fill="both",
    expand=True
)


content_frame = tk.Frame(
    canvas,
    bg=BG
)

canvas_window = canvas.create_window(
    (0, 0),
    window=content_frame,
    anchor="nw"
)


def ajuster_scroll(event=None):

    canvas.configure(
        scrollregion=canvas.bbox("all")
    )


def ajuster_largeur(event):

    canvas.itemconfig(
        canvas_window,
        width=event.width
    )


_reste_molette = 0


def defiler_molette(event):
    global _reste_molette
    widget = root.winfo_containing(event.x_root, event.y_root)
    if widget is None or widget.winfo_toplevel() is not root:
        return
    while widget is not None and widget is not canvas:
        widget = getattr(widget, 'master', None)
    if widget is not canvas:
        return
    if canvas.yview() == (0.0, 1.0):
        return
    if getattr(event, 'num', None) in (4, 5):
        pas = -3 if event.num == 4 else 3
    else:
        _reste_molette += event.delta
        crans = int(_reste_molette / 120)
        _reste_molette -= crans * 120
        pas = -3 * crans
    if pas:
        canvas.yview_scroll(pas, 'units')
    return 'break'


root.bind('<MouseWheel>', defiler_molette, add='+')
root.bind('<Button-4>', defiler_molette, add='+')
root.bind('<Button-5>', defiler_molette, add='+')


content_frame.bind(
    "<Configure>",
    ajuster_scroll
)

canvas.bind(
    "<Configure>",
    ajuster_largeur
)


# ============================================================
# CARTE NETATMO
# ============================================================

netatmo_frame = tk.Frame(
    content_frame,
    bg=CARD,
    highlightbackground=BORDER,
    highlightthickness=1
)

netatmo_frame.pack(
    fill="x",
    padx=20,
    pady=15
)


afficher_netatmo()


# ============================================================
# FOOTER
# ============================================================

footer = tk.Frame(
    root,
    bg=CARD,
    height=35,
    highlightbackground=BORDER,
    highlightthickness=1
)

footer.pack(
    fill="x"
)

footer.pack_propagate(False)


tk.Label(
    footer,
    text="Gruterra",
    font=("Segoe UI", 8),
    fg=SECONDARY,
    bg=CARD
).pack(
    side="left",
    padx=20
)


tk.Label(
    footer,
    textvariable=sync_var,
    font=("Segoe UI", 8),
    fg=SECONDARY,
    bg=CARD
).pack(
    side="right",
    padx=20
)


# ============================================================
# DÉMARRAGE
# ============================================================

def restaurer_fenetre_demarrage():
    import support_diagnostic
    """Map the requested main window after Tk has initialized its window manager."""
    diagnostic={'pid':os.getpid(),'time':datetime.now().isoformat(timespec='seconds')}
    try:
        root.deiconify()
        width,height=root.winfo_width(),root.winfo_height()
        x,y=root.winfo_x(),root.winfo_y()
        if x+width<40 or y+height<40 or x>root.winfo_screenwidth()-40 or y>root.winfo_screenheight()-40:
            root.geometry('+40+40')
        root.lift()
        diagnostic.update(state=root.state(),viewable=bool(root.winfo_viewable()),geometry=root.geometry())
        support_diagnostic.emit('ui_ready', 'ui')
    except tk.TclError:
        diagnostic['code']='window_unavailable'
    try:
        DATA_DIR.mkdir(parents=True,exist_ok=True)
        (DATA_DIR/'window-startup-status.json').write_text(json.dumps(diagnostic),encoding='utf-8')
    except OSError:
        pass

root.after(100,restaurer_fenetre_demarrage)

netatmo_data = meteo_etat.sources['privees']['data']
netatmo_public_data = meteo_etat.sources['publiques']['data']
actualiser_statut_meteo()

auto_sync_config = charger_config_sync_auto()
actualiser_affichage_sync_auto()
netatmo_preferences = charger_preferences_netatmo()

suivi_raspberry = SuiviRaspberry(root, CONFIG_DIR, DATA_DIR)
actualiser_interface()
if os.environ.get("BOTANEO_DEMO") != "1":
    root.after(1000, suivi_raspberry.start)
    root.after(500, actualiser_netatmo_seul)
    root.after(60*60*1000, programmer_historique_netatmo)
    root.after(5000, verifier_sync_auto)
root.after(3000, verifier_update_au_demarrage)

from contribution_locale import proposer_premier_lancement
root.after(1800, lambda: proposer_premier_lancement(root))

if os.environ.pop("GRUTERRA_RECOVERED_UPDATE", "") == "1":
    root.after(500, lambda: messagebox.showinfo(t("update_recovered_title"), t("update_recovered_notice"), parent=root))

root.after(5000, verifier_collectes_arrosage)
root.mainloop()
