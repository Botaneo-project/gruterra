# Bilan nocturne Zigbee — 19/10/2026, contrôle à 09h17 Paris

Lecture seule de Home Assistant du 18/10 22h00 au 19/10 09h17. Deux fenêtres historiques HTTP 200 et aperçu courant HTTP 200. Aucun réglage, étalonnage, firmware ou base de plantes modifié. Les états reconstruits exactement aux bornes de fenêtres sont exclus de ce bilan.

Arteco Crassula-test 0946 :
- Température actuelle 21,0 °C, état à 09h14m31 ; valeurs nocturnes observées 21,0–23,2 °C.
- Humidité relative actuelle 55 %, état à 09h14m31 ; plage des états 55–64 %.
- Sol actuel 8 %, état à 09h14m31 ; plage 2–15 %. Changements d’emplacement et mise en place de la veille empêchent d’y lire une courbe de séchage fiable. Ni équivalence au Mi Flora ni décision d’arrosage déduites.
- Lumière 94 lx, état du 19/10 09h04m31. Premier changement lumineux observé sur la période ; le zéro de la veille n’est donc pas resté permanent. Ce résultat ne prouve pas l’exactitude de l’échelle.

Capteur lumineux ZG-106Z 52dd :
- Aperçu courant 12 lx, état à 09h17m21 ; plage historique 0–161 lx, 387 états enregistrés sur la fenêtre.
- Comparaison temporelle : 5 lx à 09h04m24,6 contre 94 lx Arteco à 09h04m31,6 (écart de 6,69 secondes). Deux autres états proches : 2 lx à 09h04m19,8 et 09h05m00,2. Différence importante à expliquer par emplacement/orientation, évolution de l’éclairage et/ou décodage, sans appliquer de coefficient aveugle.

Aucun état indisponible trouvé pour les cinq quantités sur l’historique retourné. Cela n’est pas une preuve d’absence de pertes radio : la disponibilité Zigbee était désactivée et des valeurs identiques peuvent ne pas créer d’entrée historique. Les nombres sont des états Home Assistant, pas des acquisitions physiques confirmées.

Priorités : comparer les cellules réellement côte à côte et orientées pareil sous une lumière stable ; vérifier la version du décodeur avant calibration ; conserver les deux sources distinctes. Ne pas arroser sur la seule valeur 8 %. Rapport technique sans secret conservé dans l’espace Codex : OVERNIGHT_ZIGBEE_2026-10-19.json.
