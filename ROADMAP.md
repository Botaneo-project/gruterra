# Roadmap Gruterra

Mise à jour locale du 26/10/2026. Le suivi détaillé reste dans [TODO.md](TODO.md).

## État

La 0.1.8-dev locale rassemble navigation intégrée, journal photo, accueil compact, suivi après arrosage et ajout guidé des capteurs. Elle n’est pas publiée. La dernière publication attestée dans le suivi est v0.1.7-dev du 21/10 ; une vérification distante reste nécessaire avant annonce.

## Avant la prochaine diffusion

1. Journaux locaux fiables et export de diagnostic relisible, sans secrets ni envoi automatique.
2. Validation utilisateur du démarrage, des capteurs et des synchronisations ; contrôle des dates et des données manquantes.
3. Nouvelle candidate avec tous les correctifs, essais de mise à jour et de sauvegarde ; test sans Python encore en attente.
4. Relecture des notes, liens et captures avant publication autorisée.

## Ensuite

Restauration guidée, approfondissement des cycles d’arrosage, comparaison prudente des matériels et raccordement au site après accord sur les contrats. Les contributions restent désactivées.

Les changements locaux, le code GitHub et les téléchargements ne doivent jamais être présentés comme un seul état identique. Voir [le point de version](docs/ETAT_VERSION_0.1.8_DEV.md).

## Piste : comptes web et collecte ESP32 — 22 novembre 2026

Possibilité à étudier, sans lancement ni engagement de réalisation : permettre à des utilisateurs sans ordinateur de consulter et gérer leurs plantes depuis un téléphone via un compte Gruterra, avec collecte par ESP32 configuré pour leur Wi-Fi. Premier périmètre envisagé : quelques amis invités.

Avant tout pilote : préciser carte configurée ou appareil fini fourni sous le nom Gruterra ; vérifier les obligations applicables au matériel radio et au service hébergé, la protection des données, les accès séparés, les sauvegardes, la suppression de compte et la gestion des relevés différés. Ne pas supposer une exemption réglementaire au seul motif de la gratuité ou du cercle amical. Prévoir un identifiant révoquable par appareil et conserver les identifiants Wi-Fi sur l'appareil, sans collecte serveur inutile.

Cette piste est indépendante des correctifs graphiques et de la collecte locale existante. Aucune fonctionnalité ni service activé par cette note.
