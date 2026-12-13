# Découvrir Gruterra sans matériel

Guide local relu le 29/11/2026. La préversion 0.1.8-dev du 8 novembre est publiée ; les améliorations locales ultérieures ne sont pas nécessairement dans cette archive. Voir [le statut public](docs/STATUT_PUBLIC.md).

## Démarrer

Télécharger et extraire une archive vérifiée du projet, lancer Installer_Gruterra.bat puis Lancer_Demo.bat. Python et les dépendances sont nécessaires ; l’installateur peut les préparer. Une ancienne candidate a été testée en VM sans Python ; cela ne valide pas le nouvel installateur ni la mise à jour d’une installation existante. Voir [l’installation](GUIDE_INSTALLATION.md).

La démo utilise plantes et relevés fictifs, ses propres réglages et caches et une découverte simulée. Aucun capteur, Home Assistant, Netatmo ou Raspberry n’est contacté, aucune contribution n’est envoyée. Les essais de démo existants ne sont pas régénérés automatiquement.

## Parcours conseillé

1. Accueil : alertes et météo compacte ; déplier les détails seulement si nécessaire.
2. Plantes : précédent/suivant, filtres et six vues — synthèse, historique, lumière, arrosages, capteurs connectés et photos.
3. Historique : unités, axes, interruptions et repères d’arrosage ; Copier la journée près des filtres, ou clic droit/Ctrl+C pour les lignes sélectionnées.
4. Lumière : horaires locaux et comparaison des observations. Aucun relevé manquant n’est inventé ; les dates anciennes sans fuseau restent parfois ambiguës lors du changement d’heure.
5. Arrosages : saisie explicite puis observations après coup. Les fractions restent séparées ; naviguer ne crée aucun arrosage.
6. Capteurs connectés : air, sol et lumière séparés ; un état Home Assistant n’est pas une date de mesure physique garantie.
7. Photos : aperçus fictifs, import réel bloqué en démo. En mode réel, copies réduites locales, dates et légendes.
8. Ajouter un capteur : recherche Bluetooth simulée, saisie manuelle et orientation Home Assistant. En mode réel, plante existante, nouvelle plante ou absence d’attribution.

Essayer français/anglais, clair/sombre et une petite fenêtre. Les saisies d’horaires non enregistrées sont protégées lors de la navigation. La campagne de 603 tests et les essais de démo ont réussi localement ; ils ne valident pas tous les appareils ni tous les PC.

Dans la version locale 0.1.8-dev, un diagnostic de support avec aperçu et export volontaire est disponible ; il ne figure pas nécessairement dans la version publiée. Voir [l’assistance](docs/SUPPORT_UTILISATEUR.md), [les photos](docs/JOURNAL_PHOTO.md) et [l’ajout de capteur](docs/AJOUT_CAPTEUR_BLUETOOTH.md). Ne pas transmettre une sauvegarde privée comme diagnostic.

## Diagnostic de support

À propos → Diagnostic de support… montre uniquement les événements de la démo. Export local après aperçu, sans envoi. Le mode réel reste séparé.

## Synthèse météo compacte

Les valeurs météo et leurs pictogrammes restent visibles. Déplier « Sources et relevés » pour les stations, dates et explications, puis replier pour retrouver une vue courte. La pluie non disponible reste distincte d’une mesure à zéro ; le résumé de pluie archivée ne signifie pas qu’il ne pleut pas actuellement.

Pression et CO₂ : pictogrammes vectoriels lisibles, couleurs adaptées aux thèmes ; le CO₂ concerne les données de station intérieure, pas la synthèse extérieure.

Prévision +2 h : six cartes équilibrées sans cases vides (6, 3, 2 ou 1 colonne selon la largeur), température complète et hauteur naturelle ; mêmes données et règles de fraîcheur.

Les cartes de station utilisent toutes les mêmes dimensions de pictogramme et le même style de libellé : température, humidité, pression, CO₂ et bruit. Aucun emoji miniature dans ces cartes.

Pluie Netatmo : les tuiles portent « Pluie sur 1 h » et « Pluie sur 24 h », avec une précision sur les cumuls en millimètres et la différence entre indisponibilité et zéro.

## Diagnostic : aperçu simplifié et lancement direct

Le journal est désormais initialisé aussi lors du lancement direct de interface.py, sans imposer l’installateur. Redémarrer Gruterra après ce correctif ; les anciens événements ne peuvent pas être reconstitués. La fenêtre présente une synthèse lisible (période, nombre d’événements, version) ; le JSON est conservé dans Détails techniques, replié par défaut. Créer le ZIP reste l’action principale.

Le mode clair emploie des fonds gris-vert doux et des contrôles cohérents dans Paramètres, les associations, les tableaux et les graphiques. Le titre Paramètres utilise un symbole de réglages à curseurs, indépendant des emojis.

## Barre d’accueil allégée

Les actions quotidiennes restent visibles. Ouvrir « Plus ▾ » pour Santé, Maintenance et À propos. L’horaire automatique figure sous les boutons. La barre passe sur plusieurs lignes si la fenêtre est étroite ou le texte agrandi. Ouvrir Plus ne lance ni diagnostic réseau ni maintenance : seule la commande choisie est exécutée.

Les cartes des détails de station météo ne complètent plus les lignes par des cases vides. Leur hauteur suit le texte et la grille s’adapte à la fenêtre et aux polices agrandies. La différence entre pluie nulle et donnée indisponible est conservée.

## Protection des brouillons d’associations

Dans Capteurs Home Assistant, une ligne signale les modifications en attente. Fermer propose Enregistrer, Abandonner ou Rester ; un enregistrement refusé garde la saisie. « Annuler le dernier retrait » rétablit une association avant l’enregistrement. Valider l’éditeur d’une association alimente la préparation, puis « Enregistrer la préparation » applique le tout. Le retrait ne supprime pas l’historique. En démo, « Essayer la protection du brouillon (simulation) » présente les choix sans écrire de configuration. Un arrêt forcé de Gruterra ne conserve pas automatiquement les brouillons.


### Synchronisation : mesure actuelle et historique (27/10/2026)
La réception d’une mesure actuelle ne confirme pas la fin de récupération de l’historique. États distincts : terminé, en cours, partiel, non confirmé. Attente bornée, reprise sans doublons et relecture finale après confirmation. Scénarios fictifs testés sans matériel : historique retardé, interrompu et ancien serveur. À propos relu : description générale toujours exacte. Distance Bluetooth et zéro lux restent des diagnostics distincts ; aucune correction arbitraire des mesures.


### Connexion web Raspberry — 27/10/2026
La fenêtre d’authentification du navigateur est remplacée par `/login` : champs nommés identifiant/mot de passe, attributs autocomplete username/current-password et formulaire POST classique pour les gestionnaires de mots de passe. Identifiants et empreinte existants conservés, aucune nouvelle clé ni mot de passe en clair enregistré. Bouton de déconnexion sur les trois pages ; sessions locales en mémoire, révocation à la déconnexion, expiration après 30 minutes sans requête authentifiée et durée absolue maximale de 8 heures. L’actualisation automatique compte comme activité réseau. Un redémarrage web ferme les sessions.

Contrôles : pages redirigées vers la connexion, API non authentifiées refusées sans popup Basic, anti-CSRF de connexion/déconnexion et des opérations existantes, cookie HttpOnly/SameSite=Strict (Secure sur TLS), limitation des tentatives, tailles bornées et redirections locales uniquement. Le réseau local et le transport HTTP/HTTPS existants ne sont pas modifiés : ce changement n’ajoute pas HTTPS. Les anciens clients utilisant uniquement l’authentification HTTP Basic doivent désormais utiliser le formulaire et sa session.

Démonstration : aperçu local fictif `outputs/pi-login/preview.py` (aucun secret, aucune collecte). 18 tests simulés, contrôles navigateur FR/EN et connexion/déconnexion. Styles adaptatifs et couleurs clair/sombre ; validation visuelle sur un téléphone physique et remplissage Dashlane réel à confirmer. Aucun envoi GitHub. Textes À propos relus : description des accès locaux inchangée.


### Thèmes du tableau de bord Raspberry — 27/10/2026
Choix explicite Clair/Sombre commun à la connexion, aux capteurs, aux plantes et à la météo. Palette claire initiale identique quel que soit le thème système du navigateur ; préférence non sensible mémorisée dans chaque navigateur pendant un an. Les couleurs des champs, cartes, alertes, courbes, points et axes suivent la palette. Changement sans rechargement avec JavaScript : une saisie en cours est conservée. Liens de repli sans JavaScript. Aucun partage de préférence entre appareils.
26 tests : sessions et protection inchangées, deux thèmes/deux langues/quatre pages, couleurs SVG et contrastes des textes/boutons. Vérification navigateur : clair/sombre, saisie conservée et choix conservé au changement de langue. Pas encore de validation sur téléphone physique. Démo fictive locale partagée, sans collecte ; aucun changement de base ou d’identifiants. À propos relu, description générale inchangée. Pas de publication GitHub.


### Capteur en test et date d’attribution — 27/10/2026
Dans Ajouter un capteur, ouvrir « Capteurs en attente d’attribution », sélectionner le capteur puis « Suivre le capteur sélectionné (test) ». Les reçus déjà synchronisés sont copiés dans une base privée distincte, sans collecte, arrosage ni association. Fermer puis rouvrir le suivi après une synchronisation pour actualiser. La démo utilise un capteur et des relevés fictifs, sans matériel ni données réelles.

Pour toute nouvelle attribution ou déplacement, une date UTC est enregistrée atomiquement avec l’association. Les relevés Raspberry antérieurs sont conservés dans les reçus sans attribution ; les relevés directs PC antérieurs sont conservés à part. Les dates estimées de l’historique dans les deux minutes suivant la transition restent aussi à part. Cette marge ne garantit pas la précision d’une horloge défectueuse. Les associations antérieures sans date connue ne sont pas antidatées ni modifiées. Pour un capteur déjà utilisé, conserver l’historique via le déplacement. Les anciennes archives de test ne sont ni supprimées ni réattribuées automatiquement.


Dans Suivi système → Sauvegardes Raspberry, les états et la vérification sont simulés : aucun accès réseau ni fichier réel.


La démo indique également si le programme de sauvegarde est actif et si une dernière exécution est ancienne.

La section météo intérieure fictive permet de comparer des sessions d'arrosage aux conditions de l'air avant et après. La couverture et les limites sont indiquées, sans action sur un capteur, arrosage ni réseau.

Les arrosages fictifs rapprochés peuvent être affichés en session. Les repères sont illustratifs : la démo ne lance aucune collecte sur un capteur réel.

En démo, l’environnement Netatmo est entièrement fictif : aucune actualisation réseau n’est déclenchée.

En démonstration, le suivi d’arrosage et les moyennes lumineuses utilisent uniquement les données fictives existantes ; aucune collecte n’est déclenchée.

Le suivi de pompe est facultatif en démonstration ; sa configuration et ses données restent fictives et il ne commande aucun équipement.

Le repère de pompe sans horaire repose uniquement sur les mesures fictives de démonstration ; aucune commande ni collecte physique.

La politique facultative de zéro lux en démonstration agit uniquement sur les données fictives et peut être désactivée ; aucun relevé réel n’est modifié.

La section Environnement associée présente une courbe VPD sur deux journées fictives. Le graphique Lumière indique quand son échelle est agrandie. Aucun service réel n'est interrogé par cette illustration.


### Inventaire des capteurs
Dans Ajouter un capteur, ouvrir Inventaire des capteurs. Recherche, filtres, export privé et comparaison indicative sont disponibles. La fiche PC ne révèle pas l’état des collecteurs. Les adresses exportées sont privées. Les démos existantes ne sont pas réinitialisées.

Sur l’accueil, la station fictive présente un cumul sur 1 h mesuré à 0 mm et un cumul sur 24 h non disponible. Dans « Sources et relevés », les valeurs partageant les mêmes métadonnées de source et de date sont regroupées. La pression fictive a son propre horaire.

### Repères sur le graphique d’historique

Ouvrir l’historique de Crassula démo sur « Tout » et cliquer sur un relevé. Le point sélectionné et le dernier relevé sont affichés au-dessus du tracé. « Afficher les événements » donne l’heure et le détail des deux apports rapprochés et du retour de balcon. Sur une mesure d’humidité, l’échelle par défaut va de 0 à 100 % pour les valeurs dans cette plage. « Rapprocher l’échelle verticale » aide à lire de petites variations. Désactiver cette option pour comparer à la même échelle. Les anciennes démos conservent leurs événements existants.

La courbe est anticrénelée avec Pillow. Les points et les coupures restent à leur place.

Dans les événements de l’historique, cliquer sur une ligne ou la sélectionner avec les flèches du clavier met en évidence son heure sur le graphique.

Lorsque la liste a le focus, appuyer sur Échap ou cliquer de nouveau sur l’événement retire sa mise en évidence. Le relevé sélectionné reste affiché.


### Vérifier la stabilité des vues plante
Dans la démo fictive, faire défiler Historique, passer à Lumière puis revenir. Les boutons restent fixes et chaque vue retrouve son défilement. Changer de plante : la position est indépendante. Répéter en clair/sombre, FR/EN et fenêtre réduite.


### Candidate 2 : premier démarrage
La démo crée désormais sa base fictive sans reprendre le schéma de la base réelle. Un échec ne doit pas laisser de base partielle. Les essais existants sont conservés au lancement ; sauvegardez le dossier de démo avant toute recréation volontaire.


### Bilan des cycles et environnement

Dans Plantes → Synthèse, déplier « Bilan des cycles et environnement » puis « Calculer le bilan ». La démo utilise un exemple entièrement fictif en mémoire, avec apports fractionnés, retour observé et VPD. Aucun fichier réel, réseau ou arrosage déclenché. Le tableau se parcourt au clavier et défile horizontalement en fenêtre étroite ; sélectionner une session pour son détail. « Copier le bilan » copie un texte descriptif.
