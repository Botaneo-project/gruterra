# État public / Public status — 13 décembre 2026

## État courant — 13 décembre 2026

La [candidate 3](https://github.com/Botaneo-project/gruterra/releases/tag/v0.1.9-dev-candidate.3) est publiée : bilan descriptif cycles/environnement, VPD quotidien et retour à l’accueil par le logo. 943 exécutions retenues dans 159 modules et 86 tests depuis le ZIP extrait ; démo complète sans erreur ni tentative réseau. Extraire dans un nouveau dossier court. Mise à jour automatique désactivée. Windows vierge sans Python, mise à jour personnelle et validations matérielles restent distincts. Aucune base commune ni arrosage automatique activé.

Candidate 3 is available as a separate test archive; automatic updates remain disabled. See the release notes for validation scope and limits.

## Sections historiques du 30 novembre 2026


## Français

Une [candidate de test 0.1.9-dev du 30 novembre](https://github.com/Botaneo-project/gruterra/releases/tag/v0.1.9-dev-candidate.2) est disponible séparément. Elle ajoute les protections de l’installateur et de la démo, sans mise à jour automatique. L’installateur avec Python présent et la migration fictive depuis la 0.1.7 sont contrôlés ; la VM Windows vierge sans Python et une mise à jour personnelle restent à valider. Elle n'active pas la nouvelle bibliothèque ESP32 ni la base commune hébergée.

Préversion de référence : [v0.1.8-dev, 8 novembre 2026](https://github.com/Botaneo-project/gruterra/releases/tag/v0.1.8-dev). Son [ZIP](https://github.com/Botaneo-project/gruterra/releases/download/v0.1.8-dev/gruterra-0.1.8-dev-preview.zip) porte l'empreinte SHA-256 `c35cd633e7b765c4c4cf7d4188574a7465bffa9d01f82d753fbeacb2dca57d81`.

| Élément | Disponibilité et limite |
|---|---|
| Windows 0.1.8-dev | ZIP de préversion publié ; installation de test séparée, pas de mise à jour automatique vers cette version |
| Installateur Windows 0.1.7-dev | Ancienne version, non signé ; ne pas le confondre avec le ZIP 0.1.8 |
| Correctifs locaux de novembre | Certains sont testés sur l'installation de développement ; ils ne sont pas annoncés comme inclus dans le téléchargement du 8 novembre |
| Raspberry Pi | Optionnel ; composants et parcours ont fait l'objet d'essais, validation générale d'installation/restauration toujours en cours |
| Zigbee / Home Assistant | Intégration optionnelle ; modèle et mesures à vérifier, tous les capteurs ne sont pas validés |
| ESP32 et bibliothèque capteurs | Collecte et aller-retour validés sur le prototype ; raccordement au stockage applicatif en cours. La nouvelle bibliothèque et ses repères horaires restent testés séparément |
| Netatmo | Compte/configuration et connexion nécessaires ; ce n'est pas un prérequis au mode démo |

La base commune hébergée sur le site est le prochain grand chantier envisagé. Elle n’est pas ouverte : pas de comptes hébergés ni de transfert automatique vers une base commune annoncé comme disponible. Les données locales et les essais de réception actuels restent distincts de cette future plateforme.

Un essai réussi d'une ancienne candidate Windows en VM ne valide pas un nouvel installateur ni la mise à jour depuis une installation existante. Les tests simulés ne démontrent pas la précision des sondes ni la couverture de toutes les configurations.

Les mesures brutes doivent être conservées. Une mesure suspecte peut être exclue des analyses sans être supprimée. Un zéro isolé n'est pas systématiquement invalide. La sonde mesure localement : aucun seuil optimal ni besoin d'arrosage automatique n'est garanti.

La nouvelle bibliothèque capteurs est indépendante : aucun SDK officiel HHCC ni catalogue botanique cloud HHCC n'est annoncé comme intégré ou redistribué. Un accès public au dépôt ne constitue pas une autorisation de réutiliser ces contenus tiers. Les conditions du SDK officiel restent distinctes.

Pour essayer : extraire le ZIP, lancer `Installer_Gruterra.bat`, puis `Lancer_Demo.bat`. Les archives GitHub « Source code » correspondent à des sources et ne remplacent pas automatiquement l'archive de préversion préparée. Sauvegarder les données avant toute mise à jour ; ne pas remplacer le dossier personnel complet par le ZIP.

## English

A separate [0.1.9-dev test candidate, 30 November](https://github.com/Botaneo-project/gruterra/releases/tag/v0.1.9-dev-candidate.2) is available. Automatic updates are disabled. Installation with Python already present and a simulated upgrade from 0.1.7 have been checked; a clean Windows VM without Python and a personal installation upgrade still require validation. The new ESP32 sensor library and shared hosted database are not enabled by it.

The reference published preview is **v0.1.8-dev, 8 November 2026**, available as the ZIP linked above. The unsigned Windows installer still listed under 0.1.7-dev installs the older version. Automatic updates do not offer 0.1.8-dev. Use a separate test folder.

Source branches, released packages and local development are distinct. Later local fixes, chart improvements and the sensor library under development are not automatically included in the 8 November download. Raspberry Pi end-to-end installation/restoration validation remains ongoing; Zigbee models need further checks; ESP32 collection and round-trip transfer have been validated on the prototype. Application database integration remains in progress. The new sensor library and timing changes still require active integration and hardware validation. Netatmo is optional and requires configuration/connectivity.

Raw readings are retained. Suspect data may be excluded from analysis, but a zero alone is not proof of corruption. No automatic watering decision or optimal threshold is guaranteed. No official HHCC SDK or HHCC cloud plant catalogue is represented as integrated or redistributed.

Extract the release ZIP, run `Installer_Gruterra.bat`, then `Lancer_Demo.bat`. Preserve your existing installation and back up personal data. An older VM trial does not validate a new installer or upgrade. Simulated tests do not establish physical sensor accuracy.

The shared database hosted on the website is a future project, not an available hosted account or automatic upload service. Existing local data and receiver trials are distinct from that platform.
