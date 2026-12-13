# TODO Gruterra

Suivi actif consolidé le **27 octobre 2026**. Les anciennes listes ne sont plus des priorités actives : leurs textes sont conservés dans la sauvegarde documentaire locale et le journal technique. Ne pas relancer les travaux terminés sans bug précis.

## État de référence

- Installation locale : **0.1.8-dev**, non publiée. Dernière publication attestée dans le suivi du projet : **v0.1.7-dev, 21/10/2026**. L’état distant n’a pas été revérifié pendant cette consolidation.
- Dernière campagne complète isolée : **708 tests exécutés, dont un ignoré**, sur une copie de travail ; aucun test matériel ni accès aux données réelles. Reste à vérifier les parcours sur l’installation après redémarrage, ainsi que la restauration et un PC sans Python.
- Installateur local du 24/10 : candidate de test non signée, **antérieure aux correctifs des 25–26/10**. À reconstruire avant diffusion ; ne pas le présenter comme la version courante complète.
- Partage communautaire désactivé ; aucune annonce ou publication déclenchée par la mise à jour documentaire.

## Audit du 27 octobre — correctifs préparés

- Synchronisation Raspberry : une collecte globale par demande, résultats par capteur et suivi borné de l’historique en attente.
- Capteurs sans plante : affichage des mesures PC et conservation séparée des observations de test lors de l’attribution ; accès aux archives depuis la gestion des capteurs.
- Graphique Lumière plus lisible et contraste des alertes en mode clair amélioré. Test du jardin actualisé pour la connexion par session.
- À vérifier en conditions réelles après redémarrage : collecte Raspberry, attribution, archives et interface ; ne pas supposer que l’historique ancien possède une date d’association fiable.
- HTTPS local reporté sur décision de l’utilisateur. La connexion actuelle reste non chiffrée sur le réseau local.
- Avant toute publication : revoir explicitement les fichiers publics et privés, résoudre les contrôles de contenu, reconstruire la candidate et tester sur un PC sans Python. Une sauvegarde complète peut contenir des secrets ; un export de données n’est pas nécessairement anonyme.

## Priorité 1 — Diagnostic et stabilité avant diffusion

- [x] Journal local à événements fermés et export ZIP avec aperçu, accès À propos et outil de secours autonome ; démarrage, erreurs Python/Tk/threads, double lancement, scan, synchronisation et événements Netatmo.
- [x] Rotation, limite de taille, exclusion des données privées, annulation, export partiel, erreur d’écriture, revalidation des journaux ; essais FR/EN clair/sombre et fenêtre réduite.
- [ ] Élargir ultérieurement les étapes métier de sauvegarde/mise à jour et les diagnostics de blocage ; anciens journaux libres volontairement exclus. Voir [couverture et limites](docs/DIAGNOSTIC_SUPPORT_PLAN.md).
- [ ] Test utilisateur après redémarrage : reproduire un problème puis exporter depuis À propos et depuis l’outil de secours. Vérifier sur un PC sans Python lorsque disponible.
- [ ] Confirmer plusieurs fermetures/réouvertures réelles sans processus invisible. Une réouverture réelle a été observée après stabilisation des callbacks de mise en page le 26/10 ; le simple déverrouillage n’avait pas suffi.

## Priorité 2 — Parcours utilisateur à valider

- [ ] Tester avec le deuxième capteur Bluetooth : scan de 8 s et finalisation, adresse saisie sans scan, plante existante, création d’une plante, enregistrement sans attribution puis reprise depuis Capteurs en attente.
- [ ] Vérifier confirmation visible, conservation du capteur sélectionné si synchronisation en cours, absence de doublon et refus d’une plante déjà occupée.
- [ ] Confirmer la fluidité de l’accueil compact, des six vues Plantes et des formulaires dans les deux thèmes, sur petite fenêtre.
- [ ] Refaire un cycle réel d’arrosage avec suivi immédiat et contrôle à +10 minutes ; compléter l’observation après coup. Ne créer aucun apport pour un test automatisé.
- [ ] Confirmer la reprise des synchronisations et les relevés nocturnes après le changement d’heure. Les anciennes dates sans fuseau restent ambiguës : aucune réécriture automatique.
- [ ] Étudier séparément la conservation de l’instant UTC dans toute la chaîne PC/Raspberry avant migration. La correction d’éclairage ne constitue pas cette migration.

## Priorité 3 — Candidate et publication

- [ ] Réconcilier les fichiers publics de développement avec l’installation, inclure modules, traductions, tests, dépendances et nouveaux guides ; relire les exceptions de fixtures à chaque modification.
- [ ] Refaire contrôle de confidentialité et contrôle de contenu, puis construire ZIP et EXE dans une copie dédiée. Aucun contournement du contrôle d’arbre propre d’une release officielle.
- [ ] Vérifier l’installation extraite, les six vues de démo, les photos avec Pillow, les thèmes et les langues.
- [ ] Tester mise à jour depuis 0.1.7, conservation des données et paramètres, interruption, retour arrière et redémarrage ; ne pas appliquer ces essais à la base réelle sans validation.
- [ ] Tester sur un PC sans Python quand il sera disponible. L’essai précédent était sur un PC avec Python ; démo ouverte avec succès. Ne pas revendiquer une validation PC vierge.
- [ ] Préparer notes de version et captures fictives, vérifier liens de téléchargement et d’invitation, puis obtenir l’autorisation de publier. Publication GitHub et communication sont des étapes distinctes.

## Travaux réalisés — à ne pas recréer

- [x] Protection des sauvegardes : base active, instantanés SQLite, chemins personnalisés ; exclusion du verrou d’instance pendant une sauvegarde ouverte.
- [x] Isolement des données et réglages de démonstration ; tests silencieux sur bureau isolé.
- [x] Navigation Plantes intégrée : synthèse, historique, lumière, arrosages, capteurs connectés et photos ; précédent/suivant, garde des saisies et copie de journée/lignes.
- [x] Thèmes et textes À propos FR/EN harmonisés ; maintien obligatoire dans CONTRIBUTING.md.
- [x] Accueil météo compact : synthèse visible, équipements et favoris repliables, heure du relevé et détails techniques distincts.
- [x] Journal photo local : copies réduites hors SQLite, dates explicites ou inconnues, légendes modifiables, détection d’un même fichier par plante. Sauvegarde et récupération des copies, dates et légendes vérifiées en copie isolée.
- [x] Suivi après arrosage explicable sans arrosage automatique ni apprentissage prématuré d’un seuil optimal.
- [x] Éclairage : instants avec fuseau distincts pendant l’heure répétée, ordre et écarts en temps écoulé ; tests des journées HA de 23/25 heures et du rejeu.
- [x] Ajout Bluetooth : décompte, gestion de la synchronisation concurrente, trois choix d’attribution, capteurs en attente et confirmation.
- [x] Stabilisation de la mise en page au démarrage ; diagnostic de fenêtre local limité. Ce fichier ponctuel n’est pas un journal général.

## Chantiers conservés pour plus tard

- [ ] Raccordement application/site : valider ensemble identité, protocole, politique, reçus, retrait, expiration et tests croisés avant activation. Démo exclue du partage.
- [ ] Restauration complète guidée et protection des sauvegardes privées. Un ZIP complet n’est pas chiffré ; l’essai d’une copie ne vaut pas restauration intégrale de la machine.
- [ ] Calibration et comparaison des sondes : conserver brut, provenance et révisions ; séparer humidité air/sol, tests et observations physiques. Firmware/OTA uniquement si support identifié, sans promesse pour le matériel inconnu.
- [ ] Vérifier séparément les collectes météo/Netatmo/AROME, leur authentification, leur sauvegarde et le premier trajet réel Pi → PC après chaque changement de configuration. Aucun accès OAuth ou service Pi modifié ici.
- [ ] Approfondir la comparaison des cycles Mi Flora et la qualité des relevés ; conserver les données brutes et les incertitudes.
- [ ] Captures et guides Discord sans doublons ; prochain post Reddit et annonces soumis à autorisation.

## Règles permanentes

Une évolution visible comprend démo fictive, langues, thèmes, petite fenêtre, guides et À propos. Sauvegarder avant intervention réelle ; ne publier aucune base, photo privée, configuration ou clé. Un seul TODO actif : ce fichier. [Roadmap courte](ROADMAP.md) · [État de version](docs/ETAT_VERSION_0.1.8_DEV.md) · [Guide de support](docs/SUPPORT_UTILISATEUR.md).

## 26/10/2026 — Import Raspberry des capteurs sans plante

Correction nécessaire au raccordement multi-capteurs : un capteur actif explicitement autorisé sans plante ne bloque plus le lot de transfert. Sa trame complète est conservée dans le reçu durable avec disposition unassigned, sans ligne dans les mesures ou archives des plantes. L’accusé suit le commit. Le rejeu après association ne rattache pas rétroactivement ces anciennes observations à la nouvelle plante. Les nouvelles observations après association peuvent rejoindre son historique. Capteurs inconnus/inactifs/non autorisés toujours refusés ; aucune fiche automatiquement créée.

605 tests passent ; cas mixte, reprise, préservation et refus d’un capteur non autorisé vérifiés avec données fictives. Reprise des fonctions garden_sync déjà présentes dans l’installation sans les supprimer, et ajout de leurs libellés FR/EN absents. Le suivi technique sans attribution n’a pas encore de vue graphique dédiée dans le PC ; les données restent dans les reçus et sur le Pi. À propos relu : pas d’activation du partage communautaire. Les essais matériels et le raccordement des nouvelles adresses sont suivis séparément ; aucun succès de bout en bout présumé par ces tests.

## 26/10/2026 — Raccordement multi-capteurs validé sur deux passages

Deux nouveaux capteurs raccordés au collecteur Raspberry et à la liste de propriété PC après sauvegardes des configurations et instantanés SQLite. Cadence existante conservée. Deux lectures réelles par nouvel appareil reçues et conservées sur PC ; les données du capteur sans plante restent hors historique des plantes. Rejeu des lots sans doublon. Une tentative intermédiaire de transfert non confirmée a été reprise avec succès ; stabilité à long terme à observer. Redémarrage de la session Gruterra nécessaire pour charger le nouvel importeur. Aucun changement météo/OAuth, de firmware ou d’association des plantes. 605 tests réussis pour le code concerné. Aucune publication.

## 26/10/2026 — Diagnostic local

Journal et aperçu de support livrés localement. Redémarrage de l’application nécessaire. Exécutable autonome préparé et vérifié dans les deux modes sans Python dans PATH ; le test sur PC réellement sans Python reste à faire. Aucun envoi automatique ni publication.

## 26/10/2026 — Synthèse météo compacte

Valeurs et pictogrammes regroupés en cartes courtes, grille adaptative 4/2/1 colonnes. Sources, dates et explications conservées dans « Sources et relevés ». Pluie 1 h et 24 h toujours visibles ; dernier épisode archivé résumé sans son bloc séparé. Aucun changement des valeurs, priorités de station ou collecte. Démo et À propos FR/EN actualisés ; essais clair/sombre et petite fenêtre.

Pression et CO₂ : pictogrammes vectoriels lisibles, couleurs adaptées aux thèmes ; le CO₂ concerne les données de station intérieure, pas la synthèse extérieure.

Prévision +2 h : six cartes équilibrées sans cases vides (6, 3, 2 ou 1 colonne selon la largeur), température complète et hauteur naturelle ; mêmes données et règles de fraîcheur.

Les cartes de station utilisent toutes les mêmes dimensions de pictogramme et le même style de libellé : température, humidité, pression, CO₂ et bruit. Aucun emoji miniature dans ces cartes.

Pluie Netatmo : les tuiles portent « Pluie sur 1 h » et « Pluie sur 24 h », avec une précision sur les cumuls en millimètres et la différence entre indisponibilité et zéro.

## Diagnostic : aperçu simplifié et lancement direct

Le journal est désormais initialisé aussi lors du lancement direct de interface.py, sans imposer l’installateur. Redémarrer Gruterra après ce correctif ; les anciens événements ne peuvent pas être reconstitués. La fenêtre présente une synthèse lisible (période, nombre d’événements, version) ; le JSON est conservé dans Détails techniques, replié par défaut. Créer le ZIP reste l’action principale.

Les diagnostics reçoivent un nom avec date et heure locale (secondes incluses). Un nom déjà utilisé crée une nouvelle copie suffixée, sans écraser l’ancien ZIP ; le nom réellement créé est confirmé à l’écran.

## Mode clair et petites fenêtres

Palette gris-vert adoucie, texte et accents plus contrastés ; champs et rapports sans blanc pur, boutons et menus harmonisés, titres de tableaux liés au thème. Paramètres utilise une icône de réglages vectorielle sobre. Les graphiques suivent la palette partagée et les formulaires conservent leurs valeurs/associations. Essais silencieux FR/EN, clair/sombre et fenêtre réduite avant installation.

Paramètres : même symbole de réglages à curseurs dans le titre de fenêtre et le bouton de l’accueil ; couleur recalculée lors du changement de thème et texte FR/EN sans emoji en doublon.

Paramètres : icône 18 px dans la barre d’accueil, 26 px dans le titre ; même motif et proportions, sans imposer au bouton la hauteur d’un titre.

Repères de l’accueil : œil pour À surveiller, cloche conservée pour Centre d’alertes. Paramètres réduit optiquement à 16 px, traits affinés ; titre de fenêtre inchangé.

## Barre d’accueil — menu Plus

Santé, Maintenance et À propos regroupés dans Plus. Actions usuelles visibles, Synchroniser en premier, statut automatique sur sa propre ligne. Barre à retour automatique selon largeur, textes de synchronisation, langue et taille de police ; les commandes existantes restent identiques. Démo et À propos FR/EN actualisés, contrôle des huit variantes langue/thème/grossissement. Les cartes météo à hauteur fixe restent un chantier séparé de l’audit.

## Cartes de station météo adaptatives

Suppression de la hauteur fixe de 76 px et des cellules de remplissage. Valeur/libellé entièrement affichés, hauteur naturelle et grille calculée selon largeur et métriques de police. Zéro reste distinct d’indisponible. Contrôle FR/EN, clair/sombre, cinq largeurs et deux grossissements ; les données et choix de station sont inchangés.

## Brouillons Home Assistant protégés

État non enregistré visible pour adresse, clé locale, option de récupération et associations. Bouton Fermer, croix et Échap passent par Enregistrer / Abandonner / Rester ; un échec d’enregistrement conserve la fenêtre. L’éditeur d’association a son propre brouillon, validé vers la préparation avant l’enregistrement final. Dernier retrait annulable, sans suppression d’historique, avec refus de réintroduire une entité déjà présente. Simulation explicite dans la démo. Les fermetures forcées du processus ne constituent pas une sauvegarde automatique du brouillon.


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

## Suivi des sauvegardes Raspberry

- Fenêtre « Sauvegardes Raspberry » dans Suivi système : dernier état par tâche ; vérifier une archive chiffrée sans restaurer de données. La démo utilise des données fictives.
- À confirmer : présentation par l’utilisateur, première exécution périodique, alerte reçue en cas d’échec, politique de conservation, restauration complète sur carte vierge et assistance pour exporter une copie.

- Suivi sauvegardes : avertir si la dernière exécution est trop ancienne ou si le programme est arrêté ; seuils indicatifs, pas preuve de disponibilité ni de réception.

- 28 octobre : bases Raspberry vérifiées sur copies temporaires ; guide du futur test sur carte vierge mis à jour. Test de restauration complète et de reprise de service toujours en attente de carte.

- Sauvegardes Raspberry : version portable préparée avec configuration d’exemple sans adresses personnelles ; tests fictifs réussis. Migration de l’installation active, inclusion dans les scripts et test sur carte vierge restent à réaliser avant diffusion.


### Informations firmware Pi — 29/10/2026
- [x] Afficher batterie et version issues de la connexion existante, avec dates de lecture et état inconnu si absent.
- [x] Ajouter « Vérifier les mises à jour » avec procédure Flower Care et disponibilité explicitement non vérifiée.
- [x] Démo mobile FR/EN clair/sombre et tests du cache (zéro, absent, invalide).
- [ ] Catalogue officiel par modèle/variante : aucune source vérifiable raccordée, aucune alerte automatique de nouvelle version.

### Recherche firmwares Mi Flora / Flower Care — 29/10/2026
- [x] Examiner dépôts GitHub, réponse du mainteneur WatchFlower, documentation Home Assistant/BLE Monitor et discussions Reddit ; synthèse : docs/RECHERCHE_FIRMWARE_MIFLORA_FLOWERCARE.md.
- [x] Distinguer version communautaire connue, version installée et disponibilité officielle ; aucune note officielle détaillée 3.3.5/3.3.6 trouvée.
- [ ] Relever le modèle matériel exact et les éventuelles notes présentées par Flower Care.
- [ ] Catalogue / installation OTA autonome : restent non implémentés faute de manifeste, binaires officiels et protocole validé par variante. Ne pas déclarer les 3.3.5 obsolètes par comparaison avec un autre capteur en 3.3.6.

- [x] 29/10/2026 : historique des versions observées et références datées affichés sur le Pi ; inconnus préservés et aucun statut « mise à jour disponible » déduit du numéro d’un autre capteur. Démo FR/EN clair/sombre actualisée.

## Préparation installation Raspberry neuve — 29/10/2026
L’exemple du collecteur comprend désormais interval_seconds et l’installation ne démarre plus le timer de collecte lorsqu’aucune configuration réelle n’existe. Le script ne fournit toujours pas le collecteur complet, ses modules historiques ni sa mise en service : installation neuve et test sur carte vierge restent à préparer. Contrôles statiques uniquement ; aucune installation réelle ni publication.

- [ ] Finaliser le diagnostic Raspberry facultatif : revue de sécurité et confidentialité, tests de fermeture pendant lecture, vérification de l'exécutable final, puis contrôles de distribution. Ne pas publier avant validation.

## Environnement intérieur Netatmo — suite
- Ajouter un import XLSX utilisateur et vérifier sa dépendance dans l'installateur ; conserver valeurs originales, provenance, fuseau et conflits sans doublons.
- Vérifier le module Bal avec son export futur et préparer l'association au Romarin ; ne pas supposer que la station intérieure est extérieure.
- Étudier l'API d'historique et la collecte optionnelle, leurs droits et limites ; aucune collecte supplémentaire n'est activée.
- Vérifier la nouvelle vue réelle après redémarrage, les sauvegardes/restauration sur un autre poste et les distributions avant publication.
- Poursuivre la validation des capteurs Zigbee ; aucune calibration automatique.


## Comparaison environnement / arrosages — suivi 04/11/2026
- Réalisé localement : comparaison descriptive des sessions et températures, humidités et VPD issus d'un export intérieur ; démo et limites de couverture.
- À poursuivre : import XLSX dans l'interface, récupération Netatmo optionnelle, sources extérieures, graphiques et validation Zigbee.
- Toujours à traiter séparément : parcours accueil/historique et demandes de mesure après session à +10, +30 et +60 minutes ; aucune planification créée par cette comparaison.


- [ ] Suivi des sessions d’arrosage : vérifier après installation le parcours avec un capteur réel et le Raspberry, y compris interruption et reprise. Étudier une correction manuelle des regroupements ambigus.
- [ ] Netatmo : préparer la récupération API de l’historique et la continuité avec l’export existant. Un écran d’import Excel reste facultatif ; conserver provenance et historique séparé.

- [ ] Vérifier sur installation réelle la récupération Netatmo, le rejeu et la reprise après arrêt prolongé ; étudier une association explicite de modules autres que la station principale et une indication détaillée des erreurs.

- [ ] Après redémarrage, vérifier le suivi d’humidité et les deux moyennes lumineuses sur une plante réelle, sans générer d’arrosage pour le test.

- [ ] Tester le suivi de pompe avec un horaire confirmé, après sauvegarde et sans supposer le volume ; examiner l’effet des pluies et des interventions manuelles. Étudier la personnalisation des fenêtres et seuils.

- [ ] Comparer le repérage des hausses aux pluies et passages de pompe si connus ; envisager une confirmation ou une correction facultative par l’utilisateur et une calibration du seuil.

- [ ] Vérifier l’option zéro lux sur le Flower-care réel après redémarrage ; étendre la sélection aux plantes à plusieurs capteurs et permettre la confirmation au cas par cas. Examiner les exports et les capteurs Home Assistant séparés.

## Vérifications interfaces — 06/11/2026
- [ ] Vérifier dans l'application réelle l'accès depuis l'accueil, le changement de plante et le retour Accueil, y compris avec des filtres actifs.
- [ ] Contrôler visuellement les graphiques VPD et lampe en clair/sombre, FR/EN et fenêtre réduite ; demander une capture si le graphique de journée critiqué est une autre vue.
- [ ] Vérifier les autres exports et capteurs liés à la politique zéro lux ; elle ne supprime pas les mesures brutes.
- [ ] Valider séparément la reprise de l'historique Netatmo après interruption et la convention des agrégats à la jonction avec l'export.
- [x] Quinze tests ciblés fictifs : navigation, VPD, échelle lampe. Ces tests ne constituent pas une validation visuelle ni matérielle.

- [ ] Historique Flower Care : correctif de reprise préparé pour les sources locales ; comparer avec l'installation Raspberry effective, sauvegarder et tester le déploiement avant activation. Les cinq tests simulés passent ; aucune collecte réelle ni écriture sur capteur effectuée.

- [x] 06/11/2026 : correctif de reprise historique déployé sur le Raspberry botaneo-pi après sauvegarde des deux fichiers. Service actif et cycle de contrôle terminé : 202/202, 271/271 et 164/164 entrées ; aucune erreur signalée. Tests de coupure et échec de stockage simulés seulement ; ne prouvent pas une coupure matérielle réelle.


## Inventaire des capteurs
Inventaire PC consultatif, export privé et comparaison indicative installés. Reste : modèle et version, dernier contact réel, états des collecteurs, et validation sur restauration complète. Ne pas confondre fiche active et collecte Raspberry ou ESP32.


Inventaire : la version du capteur et sa date de lecture sont maintenant affichées lorsqu’elles existent dans le cache local. Elles ne prouvent pas un contact récent ni la disponibilité d’une mise à jour. La démo ne lit pas ce cache privé.

## Pilote · Météo locale

- [x] Compacter les tuiles de synthèse, harmoniser les pictogrammes météo et expliciter les cumuls dans les détails FR/EN.
- [ ] Revoir le rendu de la synthèse sur l’installation après intégration du pilote.

## Pilote · Graphique d’historique

- [x] Séparer les lectures et les événements du tracé, espacer les graduations selon la place et proposer une échelle rapprochée explicite.
- [ ] Contrôler le parcours complet dans la démo intégrée après revue.

- [x] Relier la liste des événements au tracé de l’historique, par clic et au clavier.

- [x] Permettre de retirer la mise en évidence d’un événement avec Échap ou un second clic, et conserver la sélection au rafraîchissement si l’événement reste identifiable.


### Suite audit HHCC du 25 novembre 2026
- [ ] Quarantaine durable des trames rejetées sur PC/Pi/ESP32.
- [ ] Conflits compteur identique/trames distinctes et changement époque pendant lot.
- [ ] Validation matérielle et déploiement distinct Pi puis ESP32.
- [ ] Extraire une bibliothèque indépendante avec simulateur BLE et vecteurs partagés Python/C++.


- [x] 27/11/2026 : stabiliser la zone des onglets plante et retrouver le défilement par plante/vue. Essais fictifs FR/EN, clair/sombre et fenêtre réduite.


- [x] Candidate 2 : contrôle du chemin Windows, génération de démo indépendante et atomique, parcours BAT et migration fictive.
- [ ] Valider sur VM Windows sans Python et effectuer la revue utilisateur avant promotion.


## Candidate 3 — 13 décembre 2026
- [x] Bilan descriptif intégré en lecture seule et retour accueil par le logo, démo/FR-EN/À propos actualisés.
- [ ] VM vierge sans Python, mise à jour personnelle et validations matérielles distinctes.
- [ ] Modèle saisonnier et calibrations : validation chronologique future requise, aucun score arbitraire.
