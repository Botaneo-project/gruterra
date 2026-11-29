"""Lance Gruterra avec une base fictive de démonstration."""

from __future__ import annotations

import json
import os
from pathlib import Path

from creer_base_demo import DEMO_DB, creer_base_demo

if not DEMO_DB.exists():
    creer_base_demo(force=True)

os.environ["BOTANEO_DB_PATH"] = str(DEMO_DB)
os.environ["BOTANEO_DEMO"] = "1"
os.environ["BOTANEO_DATA_DIR"] = str(DEMO_DB.parent)
os.environ["BOTANEO_CONFIG_DIR"] = str(DEMO_DB.parent / "config")

demo_config = DEMO_DB.parent / "config"
demo_config.mkdir(parents=True, exist_ok=True)
local_config = demo_config / "botaneo.local.json"
if not local_config.exists():
    import shutil
    shutil.copyfile(Path(__file__).resolve().parent.parent / "botaneo.local.example.json", local_config)

# Seed a fictional weather cache once, preserving any existing demo experiments.
weather_cache = DEMO_DB.with_name("netatmo_cache.json")
sample_date = "2026-10-26T14:00:00"
sample_weather = {
    "schema": 2,
    "stations_publiques": [{
        "id": "demo-weather",
        "nom": "Station démo / Demo station",
        "distance_m": 250,
        "mesures": {
            "temperature": 15.2, "humidite": 74, "pression": 1018,
            "pluie_1h": 0, "vent": 8, "rafale": 15, "direction_vent": 225,
            "date_mesure": sample_date,
            "dates_mesures": {"pression": "2026-10-26T13:00:00"},
        },
    }],
}
try:
    with weather_cache.open("x", encoding="utf-8") as stream:
        json.dump(sample_weather, stream, ensure_ascii=False)
except FileExistsError:
    pass

import interface  # noqa: E402,F401 - ouvre l'interface Tkinter
