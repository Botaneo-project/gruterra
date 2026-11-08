# Mi Flora / Flower Care : mises à jour et notes de version

Recherche du 29 octobre 2026. Conclusion : le suivi des versions est réalisable ; un installateur autonome n’est pas justifié par les sources trouvées. Aucun firmware téléchargé ou installé, aucun compte constructeur utilisé.

## Résultat principal

La demande de mise à jour/downgrade existe dans WatchFlower, issue 58. Le mainteneur répond le 24/01/2022 qu’il ne prévoit pas ce support : procédure rétroconçue insuffisamment connue, risques pour les appareils, absence de fichiers firmware et de manifestes. Cette réponse historique ne prouve pas une impossibilité définitive ; elle identifie exactement les éléments manquants.
Source : https://github.com/emericg/WatchFlower/issues/58#issuecomment-1020423746

Le code actuel consulté utilise une constante « dernière version connue » 3.3.5 pour Flower Care, 3.6.6 pour Max et 9.17 pour Tuya. Dans device_flowercare.cpp, le statut à jour compare simplement la version reçue à cette constante. Il ne consulte pas un catalogue HHCC. Une constante communautaire ne permet donc pas de promettre « dernière version officielle ».
Sources :
- https://github.com/emericg/WatchFlower/blob/master/src/device_firmwares.h
- https://github.com/emericg/WatchFlower/blob/master/src/devices/device_flowercare.cpp

## Versions pertinentes

| Version | Éléments établis | Ce qui reste inconnu |
|---|---|---|
| 3.2.1 | Home Assistant indique cette version comme plus ancienne version confirmée pour son intégration Xiaomi BLE ; BLE Monitor documente l’absence de batterie dans les annonces à partir de cette version. La batterie reste accessible en connexion active. | Liste officielle complète des changements ; minimum absolu pour tous les appareils. |
| 3.3.5 | Référencée par WatchFlower ; installée et relue sur le Flower Care test de cette installation le 29/10/2026. | Notes constructeur détaillées, correctifs précis de lumière, humidité ou batterie. |
| 3.3.6 | Lue sur la Crassula ; présente dans des rapports de capteurs dès 2022–2023. | Compatibilité avec chaque variante en 3.3.5, différences exactes avec 3.3.5, version la plus récente proposée à chaque appareil. |

Sources primaires :
- https://www.home-assistant.io/integrations/xiaomi_ble/#plant-sensor-flower-care-miflora-hhccjcy01
- https://custom-components.github.io/ble_monitor/by_property
- https://github.com/home-assistant/core/issues/76236

Aucune note officielle de firmware 3.3.5 ou 3.3.6 trouvée dans le périmètre consulté. Les notes de la boutique Flower Care concernent l’application mobile, pas nécessairement le programme du capteur. Ne pas confondre non plus avec les releases de Fluora, autre produit remonté par les recherches.
Source boutique : https://play.google.com/store/apps/details?id=com.huahuacaocao.flowercare&hl=en

## Dépôts examinés

- emericg/WatchFlower : arbre de fichiers, documentation BLE, implémentation Flower Care, constantes firmware et discussion 58. Bon support de lecture, pas de chaîne de mise à jour vérifiée trouvée.
- vrachieru/xiaomi-flower-care-api : lecture mesures, historique, batterie et firmware. Aucun installateur OTA établi par les fichiers/documentation consultés.
- ChrisScheffler/miflora : interrogation informations, mesures et série. Le numéro de version retourné décrit le firmware installé, pas un firmware téléchargeable.
- vrachieru/huahuacaocao-api : recherche de plantes et conseils, pas un catalogue firmware.
- Home Assistant / BLE Monitor : compatibilité et procédure de mise à jour via Flower Care, pas un flasheur HHCC intégré.

Liens :
https://github.com/vrachieru/xiaomi-flower-care-api
https://github.com/ChrisScheffler/miflora
https://github.com/vrachieru/huahuacaocao-api

## Variantes et retours d’expérience

Mi Flora et Flower Care peuvent désigner la même famille HHCCJCY01. WatchFlower distingue aussi HHCCJCY10 Tuya, HHCCJCY09 et GCLS002. Le nom commercial ou le numéro 3.3.x ne suffit pas à identifier une révision matérielle ni un fichier compatible.
Source : https://github.com/emericg/WatchFlower/blob/master/docs/flowercare-ble-api.md

Reddit consulté : discussions des variantes Tuya et de compatibilité Home Assistant. Elles n’apportent pas de fichiers officiels ni de changelog firmware vérifiable. Les retours d’autonomie et portée sont des témoignages, non des essais contrôlés.
https://www.reddit.com/r/homeassistant/comments/13gglbx/
https://www.reddit.com/r/homeassistant/comments/vta20a/

Des utilisateurs rapportent des valeurs lumineuses non nulles dans le noir avec 3.3.6 ; d’autres décrivent des soucis de diffusion BLE qui varient selon la passerelle. Ce sont des signalements individuels, pas une démonstration que 3.3.6 est responsable ou que 3.3.5 corrige un défaut précis.
https://community.homey.app/t/app-pro-xiaomi-mi-flora-sensor-ropot-app/45?page=39
https://community.home-assistant.io/t/problem-with-miflora-sensor-and-bt-proxy/519422/30

## Raccordement recommandé à Gruterra

1. Conserver version installée, date et changements observés ; déjà disponibles dans le cache du lecteur.
2. Séparer « version observée », « version connue dans une source communautaire » et « mise à jour proposée officiellement pour cet appareil ».
3. Présenter des références datées et « notes officielles non disponibles » au lieu d’inventer des correctifs.
4. Garder l’installation via Flower Care tant qu’il manque un manifeste authentifié, la correspondance modèle/révision, le binaire officiel et le protocole de transfert avec vérification/récupération.
5. Pour avancer : relever dans l’application la proposition exacte et ses éventuelles notes, puis identifier le modèle sur l’étiquette. Une analyse d’une mise à jour officielle sur un appareil de test serait un projet séparé ; ne pas rétrograder un appareil fonctionnel pour provoquer un téléchargement.

## Observations locales, sans conclusion causale

Le 29/10 : Crassula 3.3.6, Romarin 3.2.1, Flower Care test passé de 3.2.1 à 3.3.5. Le test annonce 99 % avant puis 90 % après. Ce changement ne démontre ni une consommation réelle de 9 % ni une correction du calcul de batterie. Les écarts de lux entre capteurs doivent être contrôlés à emplacement et orientation identiques avant toute attribution au firmware.

## Limites de la recherche

Recherches web en français/anglais et quelques requêtes chinoises ; arbres publics GitHub et discussions consultés au 29/10/2026. Pas d’audit exhaustif de tous les forks, pas d’extraction d’APK, pas de capture d’une transaction de mise à jour, pas d’accès authentifié HHCC. L’absence de résultat n’est pas une preuve qu’aucun outil n’existe.
