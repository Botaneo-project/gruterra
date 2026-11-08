# Diagnostic local et export de support

Livré localement le 26/10/2026, non publié. Voir [le parcours utilisateur](SUPPORT_UTILISATEUR.md).

## Couverture initiale

Journal indépendant des imports applicatifs, initialisé dans les lanceurs réel/démo avant les imports pouvant échouer. Sa défaillance ne doit pas empêcher la récupération d’une mise à jour interrompue. Hooks des exceptions non gérées Python, threads et callbacks Tk ; démarrage, création/présentation de fenêtre, fin de processus, refus de double lancement, scan Bluetooth et synchronisation. Les événements Netatmo fermés existants alimentent aussi ce journal. Une fin de synchronisation ne signifie pas que toutes les sources réseau ont fourni une mesure : son résultat concerne la branche capteurs ; les erreurs des autres branches restent séparées.

Format JSONL à vocabulaire et champs fermés. Exceptions : classe autorisée ou OtherError, noms de modules limités et numéros de ligne ; jamais de message, code source, variables, chemin absolu ou nom de fonction libre. Dates UTC, session aléatoire par lancement. Aucun envoi automatique.

Cinq fichiers de 2 Mio maximum, rotation quotidienne ou à la taille limite, purge des anciens fichiers lors des écritures, verrou d’écriture interprocessus non bloquant et refus des liens. L’écriture échouée est ignorée pour laisser fonctionner l’application. L’export relit uniquement ces noms fixes, borne la lecture et revalide/projette chaque événement. Il ne réutilise aucun journal libre existant.

Aperçu exact avant ZIP, annulation sans écriture, refus d’écraser une archive existante et suppression d’un export partiel. Outil Python/BAT et exécutable Windows autonome de secours, sans import de la base. Démo isolée et aperçu FR/EN dans les deux thèmes.

## Limites à conserver dans le suivi

- Aucun rattrapage des événements passés, ni capture des variables ou messages bruts.
- Les anciens journaux d’installation, de mise à jour et les journaux complets du Raspberry sont exclus.
- Les arrêts forcés ne garantissent pas un événement de fermeture. Le journal indique la dernière étape connue ; pas encore de surveillance de blocage ou de crash natif.
- Sauvegarde et mise à jour ne disposent pas encore de toutes les étapes métier dédiées ; leurs exceptions non gérées sont couvertes dans le processus instrumenté, pas dans les anciens sous-processus indépendants.
- La version affichée dans le manifeste est celle installée au moment de l’export ; garder cette information en tête si des journaux précèdent une mise à jour.
- L’absence d’événements ne confirme pas l’absence de problème ; un conflit d’écriture ou disque indisponible peut empêcher le journal.

## Construction de l’exécutable

Outil de développement séparé, aucune nouvelle dépendance d’exécution de Gruterra. Depuis une copie publique relue : installer PyInstaller dans un environnement de construction puis exécuter `python -m PyInstaller --onefile --windowed --name Diagnostic_Gruterra --paths _app Diagnostic_Gruterra.py`. Conserver le résultat de test et l’empreinte. Le binaire local n’est pas une release publiée ni une signature de code. `Diagnostic_Gruterra.exe --check --root DOSSIER_TEST` vérifie le runtime embarqué sans fenêtre ni export.
