# ZS-304Z — états rapprochés, 19 octobre 2026

## Faits vérifiés

- Archive HA lue sans modification : 10 paires sol et 2 paires température espacées de moins d’une seconde, valeurs différentes. Ces paires ne sont pas des doublons identiques.
- Journaux Zigbee2MQTT : plusieurs publications MQTT successives au réveil du capteur, mises à jour de champs dans un état complet. Le phénomène existe avant l’import Gruterra.
- Home Assistant : Zigbee2MQTT 2.14.2-1, aucune mise à jour proposée par le superviseur au moment du contrôle.
- Page À propos : zigbee-herdsman-converters 26.115.1, zigbee-herdsman 10.10.0.
- Accès direct Docker refusé par la protection du terminal ; protection laissée active. La version a été vérifiée par la page À propos.

## Limites

La dernière valeur d’une rafale n’est pas automatiquement la valeur physiquement juste. Ne pas supprimer les premières valeurs, moyenner les rafales ni calibrer à partir de ce seul constat. Les correctifs publics de luminosité/calibration ne démontrent pas une résolution de l’alternance du sol.

## Références

- https://github.com/Koenkk/zigbee-herdsman-converters/blob/v26.115.1/src/devices/tuya.ts
- https://github.com/Koenkk/zigbee-herdsman-converters/blob/master/src/devices/tuya.ts
- https://www.zigbee2mqtt.io/devices/ZS-304Z.html

## Capture ciblée

Journal temporairement passé de info à debug pour comparer les messages reçus avec les publications MQTT ; retour au niveau info prévu à la fin du contrôle. Aucune calibration, modification de fréquence, mise à jour firmware ou suppression de données.

## Capture confirmée à 11:54:15 (Paris)
Deux messages commandDataReport, cluster manuSpecificTuya, DP 3, datatype 2 : octets [0,0,0,14] (seq 14082), puis [0,0,0,9] (seq 15362). Publications MQTT respectives soil_moisture 14 puis 9. La contradiction est déjà présente dans le contenu radio reçu, pas créée par le graphique ou le convertisseur de DP 3. Cause interne firmware/cycle de mesure non établie.
Niveau info rétabli à 11:55:40, réponse options OK. Correction applicative : une rafale contradictoire récente apparaît comme une plage à vérifier dans la synthèse, plutôt qu’une dernière valeur présentée seule comme récente. États bruts conservés. Aucun firmware/calibration/filtrage MQTT appliqué.
