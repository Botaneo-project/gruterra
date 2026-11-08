# Essai ciblé ZS-304Z — activé le 19/10/2026 à 13:17:27 (Paris)

19/10/2026. Définition adaptée depuis le tag officiel v26.122.0, limitée au modèle Zigbee ZS-304Z. Bibliothèque de test : zigbee-herdsman-converters 26.115.1, identique à la version affichée par Home Assistant. Test import/préparation de définition et vecteurs DP3, DP102, DP104–107 et DP110 réussis. Aucun script d’installation exécuté, aucune écriture radio dans le test.

## Portée

- Conversions lux et calibration corrigées selon la définition officielle.
- Les paramètres de calibration du capteur ne sont pas modifiés.
- DP3 conservé tel quel : le correctif ne résout pas les deux humidités envoyées par le capteur.
- Deux capteurs ZS-304Z peuvent être concernés ; le modèle doit être vérifié dans l’interface après chargement.
- Une valeur future de 1205 lux sera interprétée comme 12050 lux. Ne pas réécrire les archives ; marquer l’heure exacte de bascule et informer la comparaison historique.
- Le correctif général de conversion Tuya de la bibliothèque 26.122.0 n’est pas rétroporté : ce fichier remplace uniquement la définition du modèle et ses fonctions de conversion manquantes.

## Activation restant à faire

`enable_external_js` est actuellement false. Activer ce paramètre permet l’exécution de décodeurs JavaScript externes dans le service Zigbee2MQTT ; confirmation explicite requise avant cette modification de protection.

Après accord : sauvegarde vérifiée ; installer ce seul fichier dans external_converters ; activer les extensions ; redémarrer le service ; vérifier qu’un seul décodeur est chargé et les deux appareils restent associés ; attendre une émission réelle ; consigner la bascule lux. Retour arrière en cas d’erreur.

## Retour arrière

Restaurer la configuration sauvegardée avant l’essai, retirer le fichier ciblé du dossier actif en le conservant comme sauvegarde, puis redémarrer Zigbee2MQTT. Vérifier la version et les états reçus. Aucun nouvel appairage ni flash firmware requis par cet essai.

## Source officielle

https://github.com/Koenkk/zigbee-herdsman-converters/blob/v26.122.0/src/devices/tuya.ts
https://github.com/Koenkk/zigbee-herdsman-converters/blob/v26.122.0/src/lib/tuya.ts
https://www.zigbee2mqtt.io/advanced/more/external_converters.html


## Résultat de l’activation autorisée

- Accord explicite reçu pour enable_external_js ; activé uniquement après l’accord.
- Sauvegarde vérifiée par cmp : /config/zigbee2mqtt/configuration.before-zs304z-backport-20261019.yaml.
- Fichier déployé : /config/zigbee2mqtt/external_converters/gruterra-zs304z-v26.122-backport.mjs.
- SHA-256 confirmé localement et sur HA : 0db839e4bc01f50edc45763581a48cd1e18477d552533eb9a9c8e7e99391f8aa.
- Identité matérielle vérifiée dans genBasic : les deux Arteco déclarent modelId ZS-304Z, manufacturerName Arteco.
- Redémarrage demandé une fois ; journaux : deux appareils ZS-304Z détectés, un décodeur externe chargé, Zigbee2MQTT démarré à 13:17:27.
- Interface Crassula-test : External support confirmé. Trois appareils toujours associés, capteur de lumière indépendant conservé.
- Premier réveil réel observé après activation : Arteco …3498, 13:18:23 ; humidité sol 0 %, humidité air 50 %, température 22,4 °C, luminosité finale 2050 lux. Les premiers messages du réveil reprennent encore certains champs en cache avant leur mise à jour.
- Pas d’erreur de chargement ni d’exception fromZigbee dans le contrôle immédiat après démarrage. Ne constitue pas une garantie à long terme.
- Aucun étalonnage ni fréquence d’émission modifiés ; aucune archive réécrite.
- L’émission réelle suivante du capteur …0946 reste à observer ; l’utilisation du décodeur externe est déjà confirmée pour cet appareil dans l’interface.

La section « Activation restant à faire » décrit la procédure préparée avant accord ; l’état courant est celui de ce résultat d’activation.
