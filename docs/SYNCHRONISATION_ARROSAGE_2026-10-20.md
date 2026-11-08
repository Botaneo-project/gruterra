# Mesures fraîches et observation d’arrosage

## Modifications préparées

- Le collecteur Pi mesure tous les capteurs avant de parcourir leur mémoire.
- Une demande reçue pendant l’historique provoque son annulation propre, puis
  une nouvelle lecture prioritaire par le même collecteur Bluetooth.
- Le PC réinterroge la file d’export pendant au plus deux minutes pour récupérer
  une mesure actuelle datée et enregistrée, y compris si le Pi travaillait déjà.
  Un ancien relevé importé ne valide pas ce contrôle.
- La lecture immédiate et celle prévue dix minutes après l’apport ont des demandes
  différentes. L’échéance est conservée dans la base locale. Un contrôle en retard
  reste daté à l’heure où la mesure a effectivement été prise.
- La fenêtre d’arrosage ne demande plus une observation d’écoulement avant
  l’apport. Le bouton « Compléter l’observation » de l’historique ouvre une saisie
  après coup, modifiable, sans nouvel arrosage ni modification de son volume/date.
- « Temps avant les premières gouttes » signifie : du début de l’apport jusqu’à
  l’apparition d’eau sous le pot ou le géotextile. L’absence de saisie reste inconnue,
  jamais transformée en absence d’écoulement.

## Limites et déploiement

La lecture Bluetooth garde ses propres délais et peut échouer ; aucune mesure
instantanée n’est garantie. Le contrôle à +10 min dépend du PC allumé et de
Gruterra ouvert. Après fermeture, la demande est reprise à la réouverture ; elle
ne prouve pas une observation à l’heure initialement prévue. Une planification
autonome sur le Pi pendant l’arrêt du PC reste distincte.

Les anciennes demandes sans échéance ne sont pas réinterprétées automatiquement.
Un arrosage déjà saisi avant ce correctif demande une vérification de son suivi.
Les données réelles et les essais déjà conservés dans la démo ne sont pas effacés.

Ces changements nécessitent la fermeture de Gruterra et l’installation coordonnée
des modules PC et des deux fichiers Pi `collector.py` / `sync_export.py`. Aucune
publication GitHub, nouvelle release ou modification OAuth n’est comprise.

## Installation confirmée

Installé sur PC et Pi le 20/10/2026, application rouverte. 507 tests réussis ;
essai réel d’actualisation confirmé en 23,4 secondes, mesure enregistrée à
21:53:29. Aucun arrosage ajouté ou modifié. Le prochain contrôle réel à +10 min
reste à vérifier avec un arrosage effectué par l’utilisateur.
