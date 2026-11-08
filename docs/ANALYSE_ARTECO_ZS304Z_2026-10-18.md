# Arteco ZS-304Z — analyse approfondie du 18/10/2026

## Conclusion
Le capteur est exploitable pour des tendances et des comparaisons locales, mais son décodage et la fraîcheur de chaque quantité doivent être surveillés. Plusieurs corrections publiques récentes concernent exactement cette famille. Aucun firmware binaire public explicitement compatible avec notre exemplaire n’a été trouvé ; ce résultat n’établit pas l’absence de mécanisme de mise à jour.
Cette étude ne change ni configuration Zigbee2MQTT, ni firmware, ni étalonnage. Sources et correctifs publics téléchargés comme texte dans le dossier local Codex zigbee-sensor-research, avec empreintes SHA-256. Aucun code téléchargé exécuté.

## 1. Ce que nous possédons et ce que nous ne savons pas
Modèle annoncé ZS-304Z, fabricant Zigbee Arteco, deux exemplaires, liaison Zigbee par Home Assistant/Zigbee2MQTT. Le suffixe 0946 est le test associé à la Crassula ; l’autre reste distinct. L’identité matérielle reste la référence, jamais le nom ou la description.
Le préfixe IEEE attribué à Telink ne suffit pas à identifier le microcontrôleur, sa mémoire, le bootloader ou la possibilité d’extraction. Pas de démontage, photo de circuit, identifiant OTA d’image ou firmware privé disponible. Les indications appVersion=0 rencontrées dans des rapports publics ne permettent pas de dater précisément le logiciel de notre exemplaire. Le firmware 20250321 discuté auparavant était celui du coordinateur USB, pas celui de l’Arteco.

## 2. Capacités documentées
- Humidité locale du substrat, température, humidité relative de l’air et éclairement.
- Intervalle soil_sampling réglable 5–3600 s. Dans nos états : 600 s.
- Corrections internes documentées : sol ±30 points, humidité de l’air ±30 points, température ±2 °C, lumière ±1000 lx. Il existe aussi des corrections appliquées côté décodeur : ne pas cumuler les deux sans tracer leur origine.
- Seuil d’alerte du sol configurable ; distinguer le seuil envoyé de l’état d’alerte reçu.
- Batterie exposée comme faible/moyenne/haute, pas un pourcentage précis démontré sur notre liaison.
- Aucune conductivité/fertilité ni pH exposés par cette définition.
- Aucun déclenchement immédiat de chacune des quatre mesures documenté pour cette définition. Le protocole Tuya possède des mécanismes de requête génériques, mais leur présence ne prouve pas que notre appareil réalise une acquisition fraîche à la demande.
- La résolution de température décodée au dixième n’est pas une garantie d’exactitude à 0,1 °C. Les pourcentages du substrat ne sont pas un étalon universel comparable directement au Mi Flora.
Source : https://www.zigbee2mqtt.io/devices/ZS-304Z.html

## 3. Différences concrètes entre décodeurs
Le manifeste public de Zigbee2MQTT 2.14.2 déclare zigbee-herdsman-converters 26.115.1. Cette correspondance décrit la distribution officielle attendue ; vérifier la dépendance et tout convertisseur externe de l’installation réelle avant intervention. Le numéro de Zigbee2MQTT seul n’exclut pas une définition externe.
Sources :
- https://raw.githubusercontent.com/Koenkk/zigbee2mqtt/2.14.2/package.json
- https://raw.githubusercontent.com/Koenkk/zigbee-herdsman-converters/v26.115.1/src/devices/tuya.ts
- https://raw.githubusercontent.com/Koenkk/zigbee-herdsman-converters/master/src/devices/tuya.ts

Trois changements vérifiés dans les correctifs officiels :
1. Lux : PR 13445 remplace la valeur directe du DP102 par une multiplication par dix. Publié dans converters 26.119.0. Les comparaisons d’éclairement entre versions doivent enregistrer ce changement d’échelle ; ne pas multiplier aveuglément les historiques. Zéro multiplié par dix reste zéro : cela n’explique pas à lui seul nos lux bloqués.
2. Alerte : PR 13447 sépare l’état reçu DP110 et le seuil envoyé sur le même numéro. Ce canal est asymétrique : recevoir un booléen ne signifie pas recevoir le seuil configuré. Cela éclaire le problème public soil_warning faux/null au lieu d’un nombre ; ce n’est pas la preuve que notre erreur true/0,1 vient de DP110.
3. Calibration : PR 13524 corrige le codage signé des corrections négatives d’humidité et de température. Publié dans converters 26.121.0, daté du 18/10/2026. Modifier les corrections avant de vérifier ce point pourrait produire des résultats trompeurs.
Liens :
- https://github.com/Koenkk/zigbee-herdsman-converters/pull/13445
- https://github.com/Koenkk/zigbee-herdsman-converters/pull/13447
- https://github.com/Koenkk/zigbee-herdsman-converters/pull/13524
- https://github.com/Koenkk/zigbee-herdsman-converters/releases/tag/v26.119.0
- https://github.com/Koenkk/zigbee-herdsman-converters/releases/tag/v26.121.0
Ces changements portent sur le décodeur de la passerelle ; ils n’exigent pas de flasher le capteur. Leur disponibilité dans une version stable de l’extension Home Assistant reste à vérifier, sans remplacer isolément ses dépendances à l’aveugle.

## 4. Protocole utile pour le diagnostic
Les valeurs sont transmises via le cluster Tuya 0xEF00 sous forme de datapoints : DP3 sol, DP5 température, DP14 batterie, DP101 air, DP102 lumière, DP103 cadence, DP104/105/106/107 corrections, DP110 seuil/alerte selon le sens, DP111 water_warning. Le terme raw dans le code décrit ici l’absence de transformation supplémentaire du datapoint ; il ne prouve pas l’accès à la tension ADC brute du capteur.
Plusieurs datapoints peuvent arriver lors du même réveil. Zigbee2MQTT republie alors un état assemblé : une température nouvelle peut accompagner un lux mémorisé. Ni le nombre de publications ni le nombre de clés JSON ne donnent le nombre de mesures physiques complètes.
Notes de tests d’un développeur Homey : https://raw.githubusercontent.com/flemmingrothmann/com.arteco/main/docs/zs-304z-notes.md

## 5. Erreur true / attendu 0,1
Nos journaux situent l’erreur durant le réveil du suffixe 3498, avant d’autres publications valides. Dans la définition, le décodage de water_warning fait une correspondance stricte avec les valeurs d’énumération 0 et 1. Une différence de type de donnée est une piste crédible, mais nous n’avons pas encore la trame brute et le datapoint exact au moment de l’exception. Ne pas affirmer que le correctif DP110 ou une mise à jour la résout.
Étape nécessaire : capture diagnostique bornée autour d’une occurrence, conserver type Tuya, numéro du DP et octets du champ, puis reproduction hors ligne. Une conversion générique de tous les booléens en nombres masquerait potentiellement d’autres anomalies.
Source du problème de seuil distinct : https://github.com/Koenkk/zigbee2mqtt/issues/30747

## 6. Analyse locale disponible
Archive séparée en lecture seule, 37 états par quantité, pas 37 acquisitions physiques complètes :
- Température : 15 états, de 22,7 à 26,9 °C ; médiane d’intervalle entre états environ 600 s. Compatible avec les dix minutes observées, sans prouver une émission en cas de valeur identique.
- Humidité de l’air : 10 états, 57–62 %.
- Humidité du sol : 8 états, 0–13 % ; certains précèdent l’installation dans le pot. Ne pas calculer de vitesse de séchage sur tout ce mélange.
- Lumière : 4 états disponibles, tous à zéro ; une variation de message n’a donc pas encore démontré une mesure lumineuse utile sur cet exemplaire.
La baisse initiale de température est compatible avec la stabilisation rapportée par l’utilisateur. Elle ne démontre pas un décalage de calibration permanent.

Attention supplémentaire : plusieurs états apparaissent exactement à la borne de reprise 22:39:12.197075, égale au curseur de la précédente importation. C’est un indice fort d’états de départ reconstruits par l’historique HA plutôt que de nouveaux relevés matériels. À traiter avant toute mesure de cadence sur l’historique. L’archive reste une archive d’états HA, jamais une preuve de fraîcheur physique. Pas de correction/suppression de ces lignes dans cette étude ; contrôle du protocole de réponse et non-régression à prévoir.

## 7. Firmware : recherche et résultat
Recherches par modèle exact, famille Arteco et firmware/OTA/bin/hex, documentation, tickets, Reddit et index public Koenkk/zigbee-OTA. L’index téléchargé ne comporte aucune entrée textuelle ZS-304, Arteco ou ZS-300. Aucun binaire exact, bootloader documenté ou procédure de flash vérifiée trouvé. Un index peut identifier une image autrement : absence de correspondance textuelle n’est pas preuve d’absence mondiale.
Source de l’index : https://raw.githubusercontent.com/Koenkk/zigbee-OTA/master/index.json
Les convertisseurs JS/TS, pilotes Homey/ZHA et firmwares de coordinateurs ne sont pas des firmwares du capteur. Ne jamais flasher un binaire d’un clone sur la seule ressemblance du boîtier ou de l’adresse IEEE.

## 8. Ce que Gruterra peut en tirer
Usages raisonnables après vérification : courbes de tendance par sonde et emplacement ; suivi de la réponse locale après arrosage ; comparaison de phases de séchage dans un même pot ; comparaison d’orientation lumineuse ; température et air autour du feuillage ; diagnostic d’absence de réception et d’alertes incohérentes ; suivi de changement de pile/capteur/calibration/décodeur.
À ne pas promettre : quantité d’eau restante dans tout le pot, besoin d’arrosage certain, identité de mesure physique à chaque publication, précision absolue certifiée, mesure de fertilité ou de pH, mesure PAR à partir des seuls lux.

## 9. Suite recommandée
1. Confirmer le décodeur effectivement chargé et les éventuelles définitions externes ; comparer les trois correctifs avant toute calibration.
2. Résoudre la distinction état initial HA / nouveau changement pour ne pas rajeunir artificiellement une donnée.
3. Capturer les trames de l’erreur sans changement permanent des niveaux de logs ni divulgation des clés.
4. Comparer les sondes dans des conditions stables, puis suivre l’arteco dans son emplacement fixe. Ne pas arroser la Crassula pour provoquer une réponse.
5. Si nécessaire, tester une cadence courte pendant une période bornée, puis restaurer 600 s et mesurer le trafic réel. Les 5 s sont une limite d’interface, pas une recommandation d’usage permanent.
6. Ajouter la période de stabilisation initiale demandée, en conservant les états originaux et l’historique des exclusions.
7. Envisager une mise à jour de la passerelle compatible et sauvegardée ; aucun flash du capteur sans image identifiée.
