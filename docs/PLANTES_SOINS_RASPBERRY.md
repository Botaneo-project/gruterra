# Plantes et soins sur le Raspberry

Ouvrir http://botaneo-pi.local:8765/garden depuis le réseau du Pi, avec la même connexion que la page des capteurs. Au domicile, http://192.168.1.33:8765/garden reste utilisable si cette adresse est réservée.

## Utilisation
Ajouter une plante avec un nom et, éventuellement, un capteur déjà connu du Pi. Pour une plante existante sur le PC, reprendre exactement son nom et son capteur pour éviter une deuxième fiche. La plante déjà associée au capteur configuré a été reprise le 25 octobre ; aucun doublon PC ajouté.

Renommer une fiche avec son bouton. Une modification concurrente dans un autre navigateur est refusée : actualiser puis réessayer. L’association choisie à la création n’est pas modifiable dans cette première version : déplacer un capteur pourrait rendre son historique ambigu. L’ajout d’un nouveau capteur Bluetooth reste une configuration distincte. Les horaires d’éclairage se règlent sur la page des capteurs.

Noter un arrosage, un rempotage ou une observation. Le soin prend la date réelle d’enregistrement sur le Pi, présentée en heure de Paris. Préciser quantité et détails dans la note. Cette version n’offre pas la saisie d’une date passée ni la suppression d’un soin. Les 300 derniers soins sont affichés ; les autres restent stockés.

## PC, sauvegardes et limites
Les fiches et soins sont dans des tables ajoutées à collector.sqlite3 et donc incluses dans les prochaines sauvegardes quotidiennes de cette base. Les sauvegardes antérieures à leur ajout ne les contiennent pas.

Les sources PC sous C:/Plantes importent les événements avant les relevés lors de la synchronisation habituelle. Une autre installation PC doit recevoir ces modules avant de pouvoir les importer. Les soins arrivent dans le journal des observations, y compris les notes d’arrosage ; ils ne créent pas d’entrée dans le module avancé d’arrosage et ne programment aucun rappel. Les modifications PC ne sont pas renvoyées vers le Pi dans cette version.

Chaque événement dispose d’un identifiant durable : après perte d’accusé, le rejeu ne le réimporte pas. Un accusé n’est envoyé qu’après validation de la transaction PC. En cas de différence de noms ou d’association ambiguë, le lot est annulé et reste en attente sur le Pi. Aucun nom PC n’est écrasé automatiquement. Pour un conflit initial, vérifier le nom porté par la première fiche Pi et son association PC avant de relancer ; pour un conflit ultérieur, choisir explicitement le nom commun à conserver.

Actualiser la page ne déclenche aucune lecture Bluetooth ni synchronisation PC. Aucun assistant IA n’est activé. Les accès et actions utilisent l’authentification et la protection CSRF existantes.

## Vérifications du 25/10/2026
12 tests de stockage/import sur données fictives, test HTTP d’authentification et CSRF, parcours ajout/soin/renommage en français et anglais, clair/sombre, largeur mobile 390 pixels. Contrôles de régression : 7 tests accusés, 2 horaires, 8 chemins et 2 propriété des capteurs réussis. Le dernier groupe a utilisé Python 3.14 installé, le runtime de test initial ne possédant pas Bleak.

Le transfert réel de l’association existante a importé un événement puis zéro au rejeu. Aucun soin fictif n’a été introduit dans les bases actives. Le premier soin saisi par l’utilisateur et sa consultation sur le PC restent à vérifier. Les démonstrations autonomes sont sous docs/demos/pi-garden, sans réseau ni matériel.


## Photos depuis le téléphone — 26/10/2026
Sur chaque fiche : Prendre une photo (appareil arrière si le navigateur le propose), ou Choisir une photo, vérifier l’aperçu puis Enregistrer la photo. Annuler ne conserve rien. En cas de réponse perdue, réessayer le même aperçu évite les doublons.
Les images sont réduites à 1200 pixels de côté maximum et réencodées en PNG sans métadonnées EXIF avant envoi (4 Mio maximum après conversion, fichier source 30 Mo maximum). Un format non décodable par le navigateur affiche une erreur.
Photos privées protégées par la connexion existante et actions par jeton CSRF. Stockage dans garden_photos de collector.sqlite3 : inclus dans sa sauvegarde SQLite quotidienne. Les 100 dernières photos sont affichées, les précédentes conservées. Pas encore de transfert photo vers le PC ni de suppression depuis la page. La date affichée est celle de l’enregistrement, pas de prise de vue.
Tests simulés FR/EN, clair/sombre, mobile, enregistrement, réessai, sauvegarde et contrôles d’accès effectués. La prise de vue physique iPhone reste à confirmer sur l’appareil.
