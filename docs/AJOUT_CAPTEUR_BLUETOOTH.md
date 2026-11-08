# Ajouter et attribuer un capteur Bluetooth

Parcours local 0.1.8-dev du 26/10/2026, après redémarrage de l’application. Il concerne les capteurs Bluetooth pris en charge ; un appareil Zigbee s’appaire dans Home Assistant.

## Rechercher ou saisir une adresse

Ouvrir Ajouter un capteur. Le scan écoute pendant **8 secondes** avec un compte à rebours approximatif. La préparation radio et la finalisation peuvent prolonger l’attente. Les résultats arrivent à la fin ; la recherche ne lance pas de mesure ni d’association automatique. Si rien n’apparaît, vérifier radio, proximité et annonce du capteur avant de recommencer. Le scan du PC n’est pas un scan sur le Raspberry.

Si l’adresse Bluetooth est déjà connue, utiliser la saisie manuelle : pas de scan obligatoire. Vérifier le nom et l’adresse affichés avant de sauvegarder. Un appareil trouvé par son nom est seulement présumé compatible.

## Trois choix dans le formulaire

1. Choisir une plante existante disponible, sans capteur Bluetooth actif déjà affecté par ce parcours.
2. Créer une nouvelle plante dans le formulaire commun ; le nom et l’adresse du capteur restent conservés et la nouvelle plante est présélectionnée au retour. La plante est enregistrée au moment où son propre formulaire est confirmé ; annuler ensuite le capteur ne supprime pas cette plante.
3. Conserver Sans attribution pour le moment, puis enregistrer explicitement le capteur.

Une confirmation indique le nom du capteur et son attribution. En cas d’erreur, ne pas supposer que l’ajout a réussi. Une synchronisation bloquant l’ouverture conserve le résultat et la sélection : réessayer après sa fin, sans refaire automatiquement le scan.

## Associer plus tard

Ajouter un capteur → Capteurs en attente d’attribution. Sélectionner un appareil déjà enregistré, puis choisir ou créer une plante. Aucun nouveau scan ni nouvelle fiche de capteur nécessaire. Le nom et l’adresse de la fiche existante sont conservés. Ce parcours ne déplace pas un capteur déjà affecté.

Plusieurs capteurs peuvent rester sans attribution. Une adresse Bluetooth active déjà enregistrée ne doit pas créer de doublon ; une plante déjà occupée est refusée. Les associations Mi Flora/Home Assistant restent soumises à leurs protections de provenance.

## Nom du capteur et nom de la plante

Recommandation : conserver une identité matérielle stable, par exemple **Mi Flora 2**, avec une petite étiquette sur le boîtier. Nommer séparément la plante, par exemple Romarin. Si le capteur change de pot, son nom reste stable et seule l’association change. Un nom de capteur ne prouve jamais son identité : l’adresse physique reste déterminante.

En démo, les appareils sont fictifs et aucun ajout réel n’est enregistré. Voir [le suivi Home Assistant](HOME_ASSISTANT_REPRISE_ET_SUIVI.md) et [l’assistance](SUPPORT_UTILISATEUR.md).

## Collecte sans attribution sur Raspberry

Lorsque la collecte de cette adresse sur le Pi est explicitement configurée, les observations prises sans plante sont conservées à part pendant le transfert. Elles ne deviennent pas automatiquement l’historique de la plante choisie plus tard. Leur consultation technique n’a pas encore de vue graphique dédiée dans le PC. L’ajout d’une fiche Bluetooth ne configure pas à lui seul le Raspberry.
