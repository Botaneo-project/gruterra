# Gruterra 0.1.9-dev — candidate de test du 29 novembre 2026

Candidate locale de préversion, non publiée à ce stade. Installer dans un dossier séparé et commencer par la démo ; conserver l'installation et les données existantes. La mise à jour automatique n'est pas activée.

## Changements proposés

- Navigation et historique : repères interactifs, tracé anticrénelé, échelle et informations plus lisibles ; restauration du défilement entre vues par plante.
- Qualité HHCC : validation des trames vides et des valeurs impossibles, compteurs historiques contrôlés, lecture historique avant mesure directe, conservation des données brutes.
- Météo compacte, environnement Netatmo et suivi des cycles dans l'état local de développement ; sources et données manquantes restent distinctes.
- Notices FR/EN et téléchargements réconciliés ; démo et diagnostic disponibles sans matériel.

## Statuts et limites

Le trajet de collecte/aller-retour ESP32 a été validé sur le prototype. Le raccordement au stockage applicatif et la nouvelle bibliothèque capteurs restent séparés de cette candidate : elle ne les active pas. Raspberry Pi : parcours complet encore en validation ; Zigbee : modèles et mesures à vérifier. La base commune hébergée reste un futur chantier.

Les validations de cette candidate doivent être lues dans le rapport joint ; les nombres de tests historiques dans les guides ne valident pas automatiquement ce nouveau paquet. Un essai sur PC sans Python et le parcours de mise à jour depuis une installation existante restent distincts. Aucun arrosage automatique.

## English

Local test candidate, not published yet. Use a separate directory and start with the fictional demo. Automatic update is disabled. This candidate includes local navigation/chart improvements and sensor-quality controls. ESP32 round-trip collection worked on the prototype; the new sensor library and application database integration are not enabled by this package. Raspberry Pi end-to-end validation and Zigbee model checks remain ongoing. The shared hosted database is a future project.
