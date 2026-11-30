# Gruterra 0.1.9-dev — candidate 2 du 30 novembre 2026

## Correctifs depuis la candidate 1

- Installateur Windows : contrôle préventif des chemins trop longs avant création de la .venv et installation des dépendances. Limite conservatrice de 120 unités UTF-16 pour le chemin racine, afin de laisser une marge aux métadonnées des composants Bluetooth WinRT. Les espaces restent acceptés. En cas de refus, extraire le ZIP de test dans un nouveau dossier court ; ne pas déplacer une installation personnelle contenant des données.
- Démo : création à partir de son schéma fictif propre, sans lire celui de la base réelle. Création dans un fichier temporaire, validation SQLite puis remplacement atomique ; échec sans base partielle et sans perte de la démo précédente. Une démo existante est conservée par défaut par l'API ; une recréation explicite doit toujours être précédée de sa sauvegarde.
- Les tests de fenêtres de comparaison lisent leur politique qualité dans une base en mémoire, sans accès à une base utilisateur.
- Le numéro complet de candidate apparaît dans VERSION, pour distinguer cette version de la candidate 1.

## Vérifications d'intégration

Lancement complet de la démo depuis le ZIP, six vues, changement de plante et de thème ; redémarrage en anglais et conservation d'un ajout fictif. Aucune tentative réseau pendant ces parcours. Dépendances installées dans une nouvelle .venv : Pillow 13.0.0, bleak 3.1.0, cryptography 50.0.2 notamment.

Vrais Installer_Gruterra.bat et Lancer_Demo.bat exécutés dans un dossier court avec espaces et depuis un autre répertoire : réussite. Python était déjà installé sur l'hôte ; ce n'est pas une validation Windows vierge sans Python.

Mise à jour mécanique de l'archive officielle 0.1.7 avec son véritable ancien updater, sur installation fictive : données, configuration et environnement privés d'exemple conservés, sauvegarde créée et intégrité SQLite confirmée. L'autorisation de mise à jour est simulée uniquement dans ce test. L'auto-update publique reste désactivée pour la candidate.

Les tests automatisés sont exécutés en processus séparés, avec données fictives. Les résultats détaillés sont conservés dans le rapport de campagne ; des erreurs de configuration du banc d'essai ont été corrigées sans relâcher les vérifications.

## Essai conseillé et limites

Extraire dans un nouveau dossier court, lancer Installer_Gruterra.bat, puis Lancer_Demo.bat. Conserver l'installation actuelle et ses sauvegardes. Une VM Windows sans Python, les pilotes matériels et la mise à jour d'une installation personnelle restent à valider.

Le trajet ESP32 de collecte et aller-retour fonctionne sur le prototype ; les nouveaux repères horaires et le raccordement au stockage applicatif restent un travail séparé. Le paquet n'active pas la bibliothèque capteurs expérimentée séparément. La base commune hébergée reste un futur chantier. Pas d'arrosage automatique.

## English

Candidate 2 adds an early Windows path-length check (conservative 120 UTF-16-unit installation-root budget) and independent, atomic creation of the fictional demo database. Short paths containing spaces work. Existing demo data is preserved by default. Tested with the real installer and launcher, a fresh virtual environment, complete demo navigation and a simulated upgrade using the official 0.1.7 updater on fictional data. Python was preinstalled; a clean Windows VM and a real personal upgrade remain to be tested. Install separately; automatic updates remain disabled.
