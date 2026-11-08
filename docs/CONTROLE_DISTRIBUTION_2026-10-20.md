# Contrôle local de préparation de la distribution — 20 octobre 2026

Aucune version, archive ou installation créée. Aucune modification de Git ni publication.

## Complétude
La sélection Git seule est incomplète : certains nouveaux modules restent locaux. Avec les 16 modules explicitement ajoutés au contrôle, les dépendances locales de la sélection (245 fichiers) sont complètes.

Modules locaux à inclure lors de la préparation de la prochaine version :

- `_app/home_assistant_chart.py`
- `_app/home_assistant_dashboard.py`
- `_app/home_assistant_feedback.py`
- `_app/home_assistant_summary.py`
- `_app/home_assistant_sync.py`
- `_app/home_assistant_test_data.py`
- `_app/home_assistant_test_ui.py`
- `_app/home_assistant_timing.py`
- `_app/home_assistant_view.py`
- `_app/sensor_conversion_notes.py`
- `_app/services/alertes_temps.py`
- `_app/services/comparaison_sechage.py`
- `_app/ui_action_flow.py`
- `_app/ui_data_events.py`
- `_app/ui_scroll_form.py`
- `update_recovery.py`

## Protections de publication
Le contrôle des chemins ne signale pas de fichier privé dans cette sélection. Le vérificateur de valeurs signale encore les fichiers suivants ; aucune exception ni protection n’a été modifiée :

- `_app/home_assistant_ui.py` — contrôle de valeur à relire, contenu masqué.
- `tests/test_home_assistant_catchup.py` — contrôle de valeur à relire, contenu masqué.
- `tests/test_home_assistant_history.py` — contrôle de valeur à relire, contenu masqué.

## Vérification ajoutée
La préparation refuse désormais les catalogues français/anglais manquants, illisibles, avec clés dupliquées ou avec des listes de clés différentes. Le contrôle local peut inclure explicitement un module supplémentaire, sans permettre son inclusion dans une archive officielle par cette option.

## Reste à valider
- Sélection finale et relecture des fichiers avant publication.
- Test sur un PC sans Python, toujours en attente.
- L’installeur prépare Python et les composants : ce n’est pas la preuve d’un exécutable autonome déjà validé sur PC vierge.
- Aucun numéro de version ou manifeste modifié.
