# Audit global Gruterra — 18 octobre 2026

## Ordre de travail actuel — 18/10/2026

1. **Sécuriser les mises à jour**.
2. **Corriger l’historique**.
3. **Fiabiliser les dates**.
4. **Améliorer la lecture**.
5. **Harmoniser les fenêtres**.
6. **Préparer la publication**.

Les constats initiaux et comptes rendus ci-dessous sont conservés dans leur ordre historique ; ils ne constituent pas une nouvelle liste de priorités. Le suivi actif des validations figure dans TODO.md.

## Périmètre et validation

Relecture des chemins installation, mise à jour, synchronisation, historique, météo, données privées et intégrations. Vérifications ciblées avec fichiers et relevés fictifs, et fenêtres Tk réelles pilotées par programme. Les 320 tests existants passent ; git diff --check ne signale aucune erreur de contenu. Deux avertissements de nettoyage de réponses HTTP fictives restent visibles dans les tests.

Aucune base utilisateur modifiée, aucune collecte réseau déclenchée par les reproductions. Ce contrôle ne constitue ni une revue de sécurité exhaustive ni une validation visuelle de toutes les fenêtres et de tous les niveaux de zoom Windows. Le test d'installation sans Python reste en attente.

## Constats initiaux de l’audit (avant corrections)

### 1. Mise à jour interrompue : restauration automatique manquante — priorité haute

Dans update_gruterra.py, appliquer_fichiers remplace les fichiers successivement. Une panne simulée au deuxième remplacement laisse le premier fichier nouveau et le second ancien. La sauvegarde existe, mais aucun retour arrière automatique n'est exécuté. Aucun endommagement de base utilisateur démontré. Prévoir restauration transactionnelle des fichiers remplacés, conservation du diagnostic et test de panne, avant diffusion publique.

### 2. Historique ouvert : données anciennes après synchronisation — priorité haute pour l'interface

Dans vue_historique.py, une synchronisation fictive ajoute un relevé à la source : le tableau reste à une ligne, puis passe à deux après Actualiser. La reproduction porte sur le callback de synchronisation, pas sur une collecte réseau complète. La relecture de synchronisation_terminee dans interface.py confirme le rafraîchissement de l'accueil sans notification aux historiques ouverts.

Prévoir une notification de fin d'import aux fenêtres ouvertes, en conservant jour, mesure, sélection et position. Afficher la date du dernier rafraîchissement et distinguer synchronisation en cours, terminée et partiellement échouée.

### 3. Historique compact : actions inaccessibles — priorité haute pour l'interface

À 860 × 600, taille minimale admise par la fenêtre, plusieurs actions sont masquées ou hors cadre : copie, comparaison, cycles, actualisation et repères du tableau. Réorganiser les commandes en plusieurs lignes ; réserver un pied de fenêtre aux actions essentielles ; rendre le contenu défilant et le tableau défilable horizontalement si nécessaire. Vérifier FR/EN, clair/sombre et texte agrandi.

### 4. Éclairage : fuseau des bilans et graphiques différent — priorité moyenne

light_schedule.analyse utilise Europe/Paris ; light_window_ui.graph_layout utilise le fuseau local du poste. Sur un poste UTC simulé, un point compté dans le bilan du jour ne figure plus dans son graphique. Ce défaut de portabilité ne démontre pas un problème sur le poste français actuel. Définir le même fuseau explicite pour les deux calculs et tester les limites de journée et changements d'heure.

## Contrôles restant nécessaires avant diffusion

- Installateur exécuté pendant que Gruterra est ouvert : CloseApplications et RestartApplications sont désactivés. Le remplacement à chaud n'a pas été validé ; prévoir fermeture maîtrisée et reprise.
- Installation réelle de Python sur poste vierge : non validée. L'installation EXE et l'ouverture de la démo sur poste avec Python sont confirmées par l'utilisateur.
- Aligner le nom de préparation 0.1.7 et la version interne encore 0.1.6 avant une version officielle.
- Inclure explicitement ui_scroll_form.py dans la prochaine sélection de fichiers de publication.

## Recommandations d'interface après audit

1. Corriger d'abord la fenêtre Historique : commandes accessibles, rafraîchissement après import et maintien du contexte de lecture.
2. Donner un état de fraîcheur lisible et commun : dernière donnée, dernière synchronisation, source, éventuel cache. Une donnée indisponible doit rester distincte d'un zéro mesuré.
3. Clarifier les graphiques : points = relevés ; surface colorée = aide visuelle ; courbe lissée = représentation, pas mesure supplémentaire. Préférer une liaison fidèle aux points et signaler les interruptions de collecte. Les choix de rendu sont ici des propositions ergonomiques, pas un défaut de calcul reproduit.
4. Pour les paramètres, généraliser le corps défilant et les actions fixes déjà introduits dans certains formulaires ; séparer réglages courants et options avancées. Vérifier chaque fenêtre avant de déclarer la généralisation terminée.
5. Garder des libellés explicites et des icônes accompagnées de texte ; présenter les alertes selon leur gravité, sans dépendre uniquement de leur couleur. Il s'agit d'améliorations proposées, non de nouveaux bugs confirmés.

## Ce qui reste acquis

Les tests existants couvrent notamment les protections des bases/configurations lors d'une mise à jour, les sauvegardes uniques, la relance préparée localement, les contrôles de publication, la déduplication et les accusés météo. Leur réussite ne couvre pas les nouvelles pannes reproduites ci-dessus. Le rappel d'arrosage ancien n'est pas confirmé comme défaut actuel : le code filtre déjà les rappels antérieurs au dernier arrosage.

## Suivi du chantier autorisé le 18/10/2026

Les constats ci-dessus décrivent l'état avant correction. Le chantier a ensuite été lancé à la demande de l'utilisateur, dans cet ordre : sécurité, bugs confirmés, lisibilité, préparation de diffusion.

### Sécurité : corrections locales validées

L'updater écrit d'abord dans un fichier temporaire placé sur le volume de destination, puis remplace le fichier. En cas d'échec signalé, il restaure les fichiers déjà remplacés à partir du ZIP et supprime les nouveaux fichiers du lot. Un échec de restauration reste explicitement signalé, avec le ZIP conservé ; aucun succès ni redémarrage réussi n'est annoncé dans ce cas. Tests : fichier verrouillé après plusieurs remplacements, copie partielle, restauration elle-même bloquée et parcours réussi.

Limite : ce mécanisme traite une exception pendant l'application ; il ne garantit pas une récupération automatique après coupure électrique, arrêt forcé ou panne du système. Les répertoires vides éventuellement créés peuvent rester. La sauvegarde reste disponible pour récupération.

L'installateur prend le verrou de l'application pour le dossier cible avant remplacement et le conserve jusqu'à la fin de préparation des dépendances. Si Gruterra utilise le dossier, il demande sa fermeture puis un nouvel essai. Le script Inno réel a été compilé avec un contenu fictif et essayé : refus pendant le verrouillage sans remplacement, réussite après libération et verrou disponible à la fin. Aucun processus utilisateur n'est arrêté de force.

### Interface : corrections locales validées

- Historique : contenu défilant, filtres séparés, pied fixe pour copier/comparer/actualiser/fermer, repères sur plusieurs lignes et tableau défilable horizontalement.
- Fin d'import : notification aux historiques et fenêtres d'éclairage ouverts ; l'historique conserve le jour, la série, la ligne et le repère sélectionnés. Les notifications passent par l'actualisation principale sur le fil Tk, sans collecteur supplémentaire.
- État de lecture : dernière actualisation et dernier relevé de la sélection ; en cas d'échec de lecture, les anciennes valeurs restent visibles mais sont explicitement signalées comme non actualisées.
- Graphique principal : liaison non lissée, surfaces et segments séparés au-delà de deux heures entre relevés. La légende explique le seuil ; une coupure visuelle ne prouve pas qu'une mesure attendue manque. Les moyennes et relevés ne sont pas modifiés.
- Éclairage : même fuseau explicite Europe/Paris pour analyse, graphique et horloge de la fenêtre, même si le poste est configuré autrement.

Les contrôles programmatiques passent à 860 × 600, en français/anglais, clair/sombre et facteur Tk 2.0. Ils vérifient les actions visibles et l'accès au tableau par défilement. Ils ne remplacent pas une revue visuelle complète. Les sous-fenêtres de comparaison et cycles ont ensuite fait l’objet du lot complémentaire décrit ci-dessous.

### Validation finale du lot

330 tests réussis. Vérification Python et contrôle de publication réussis ; les nouveaux modules sont inclus dans la sélection contrôlée de l'installateur local de préparation. Compilation de cet EXE réussie (231 fichiers). Cette reconstruction n'est pas une validation de l'installation de Python sur poste vierge.

### Suite et diffusion

Restent : les essais nécessitant un PC sans Python, la revue visuelle des autres fenêtres, les états source/cache communs aux vues et une validation du parcours de mise à jour depuis la version officielle avant diffusion. Aucun push, changement de version ou nouvelle release. L'EXE local reste une préparation non signée ; sa version interne est toujours 0.1.6-dev.


## Lot complémentaire — comparaisons et cycles, 18/10/2026

Les deux fenêtres disposent désormais d'un corps défilant et d'un pied fixe Copier/Actualiser/Fermer. Les tableaux ont un défilement horizontal et vertical, des en-têtes dont la largeur minimale tient compte du texte et des styles adaptés aux deux palettes. Les choix de cycles et de série sont répartis sur plusieurs lignes. Les légendes du graphique passent à la ligne selon la largeur réellement disponible. Les intervalles de plus de deux heures sont visibles comme des coupures, sans modifier relevés ni calculs.

Après notification d'import, les vues relisent la base locale et recalculent leurs résultats. Elles conservent les journées/cycles, la série, les lignes et positions de lecture. La sélection de cycle repose sur l'identité du premier apport et sa date, pas sur le libellé ou le volume : l'ajout d'une fraction ne sélectionne pas un autre cycle. Si une ancienne sélection disparaît ou sort de la liste, la comparaison et le graphique correspondants sont effacés et l'utilisateur est invité à choisir une sélection disponible.

Une lecture impossible conserve la vue précédente et la signale comme non actualisée ; cet avertissement figure aussi dans le texte copié. Une erreur d'ouverture est distinguée d'une absence de données. Le redimensionnement du graphique ne reconstruit plus le rapport et ne le ramène pas au début.

Validation : huit tests supplémentaires, avec variantes FR/EN et clair/sombre à facteur Tk 2.0 ; dimensions compactes 640 × 440 pour les journées et 700 × 480 pour les cycles. Vérifications de géométrie, défilement, actualisation, ajout d'une fraction, nouveau cycle, sélection supprimée, échec de lecture et reprise, contenu copié et redimensionnement. Suite complète : **338 tests réussis**. Tous les relevés utilisés sont fictifs ; aucune base utilisateur modifiée et aucune collecte réseau déclenchée.

Le contrôle de contenu public inclut les nouveaux fichiers. La revue visuelle complète sur les différents écrans Windows reste distincte de ces contrôles programmatiques. Toujours aucun push, changement de version ni nouvelle release.


## Lot complémentaire — états météo et cache, 18/10/2026

La vue des observations météo importées participe maintenant à la notification d'import. Elle conserve la sélection et le défilement, distingue la consultation de la base locale de la récupération enregistrée à la source et garde les dates UTC originales des relevés. Les boutons restent dans un pied fixe, avec un statut sur sa propre ligne pour ne pas les repousser hors fenêtre.

Toutes les lignes et les libellés sont préparés avant de remplacer le tableau. Si une lecture ou un contenu mal formé empêche l'actualisation, l'affichage précédent est conservé avec un avertissement explicite. Une vue vide indique qu'aucune observation n'est importée, sans conclure à une absence de pluie. Une valeur zéro reste une mesure, une valeur absente reste indisponible, et une date inconnue reste distincte de l'heure de récupération.

Le cache Netatmo précise que sa date est celle de la récupération. Une réponse mal formée est traitée comme un échec et ne remplace ni les anciennes données ni leur date. Une réponse valide vide est distinguée d'un échec de connexion. Les structures de cache illisibles ou de forme inattendue ne font plus échouer l'initialisation ; aucune valeur météo n'est inventée pour les remplacer.

Validation : dix tests supplémentaires, dont six sur la vue Tk et quatre sur le cache. Import réel dans une base SQLite fictive, import suivant avec conservation de sélection, zéro/absence/date inconnue, contenu mal formé, erreur et reprise, fenêtre compacte à 620 × 360 en FR/EN et clair/sombre avec facteur Tk 2.0. Suite complète : **348 tests réussis**. Pas de collecte réseau, changement OAuth, modification de base utilisateur ni nouvelle écriture d'historique sur le PC.

La consultation n'est pas une promesse de fraîcheur du capteur : l'utilisateur voit séparément l'actualisation de la vue et les dates conservées dans les observations. La revue visuelle générale des autres fenêtres et des alertes reste à poursuivre. Toujours aucune publication ni modification de version.


## Lot complémentaire — centre d’alertes, 18/10/2026

Les alertes de relevés anciens reconnaissent les dates avec fuseau, notamment UTC : la soustraction naïf/UTC n'est plus silencieusement ignorée. Une date absente, invalide ou située de plus de cinq minutes dans le futur ne prouve pas une mesure récente. La tolérance de cinq minutes ne sert qu'à absorber un petit écart d'horloge. Les rappels utilisent le jour calendaire local : une échéance dans trois jours ne passe plus dans le seuil de deux jours à cause de l'arrondi des durées.

Les alertes sont triées de façon stable : priorité, surveillance, information. Un bouton permet d'afficher les éléments au-delà des six premières alertes, avec conservation du choix après actualisation. Le niveau est écrit en toutes lettres ; les titres et détails s'adaptent à la largeur sans dépendre uniquement des couleurs.

Une lecture impossible des rappels, du suivi ou de la liste des capteurs produit un état non vérifié plutôt qu'un faux contrôle réussi. Des métadonnées de capteur d'une forme inattendue ne font plus échouer le chargement. L'essai complet sur base temporaire confirme qu'un nouvel arrosage ferme l'ancien rappel en retard ; cette règle SQL existait déjà et n'a pas été réécrite.

Les prévisions conservées depuis au moins deux heures, sans date fiable ou clairement futures ne servent plus aux alertes de pluie/rafales à venir et ne sont plus présentées comme une météo imminente dans la carte. Le fournisseur n'utilise plus les premières heures passées de la journée lorsqu'aucun créneau futur n'est disponible. Les heures naïves sont interprétées dans le fuseau explicitement demandé au fournisseur. Une prévision de pluie absente, non numérique ou partielle reste indisponible ; deux valeurs zéro valides restent un véritable zéro prévisionnel. Cela ne change pas les observations météo ni leur historique.

Validation : quinze tests supplémentaires exécutent les vraies fonctions de l'interface, isolées de son démarrage, avec dépendances fictives ; test intégré d'arrosage sur SQLite temporaire, contrôles Tk FR/EN et palettes clair/sombre, prévisions simulées sans réseau. Suite complète : **363 tests réussis**. Le seuil de rafale existant est conservé ; aucun nouveau seuil horticole, aucune alerte officielle de sécurité et aucune collecte n'ont été ajoutés.

Le module services/alertes_temps.py doit figurer dans la prochaine sélection publique. L'installateur local de préparation a été reconstruit avec ce module. Toujours aucun push, changement de version ni nouvelle release. La validation terrain sur des données réelles et la revue visuelle générale restent distinctes des essais automatiques.


## Lot complémentaire — récupération après arrêt forcé, 18/10/2026

Un journal durable d'intention est maintenant écrit avant les remplacements. Il conserve la sauvegarde exacte et son empreinte, les empreintes anciennes/nouvelles et la liste des remplacements tentés. Le moteur autonome est copié dans le dossier des sauvegardes avant l'application ; les lanceurs réels et démo l'utilisent avant tout import applicatif lorsqu'une opération reste en attente. Une récupération réussie indique explicitement le retour à la version précédente. Une transaction validée est vérifiée et conservée plutôt que réappliquée ou annulée.

Le verrou exclut un autre updater, une récupération concurrente et un lancement pendant l'application. L'installateur partage ce verrou et refuse également une opération dont le journal reste présent. Les chemins de récupération sont validés avant mutation : pas de sortie du dossier d'installation, de lien redirigé, ni de base/configuration privée. Les fichiers nouveaux dont le contenu a été modifié localement ne sont pas supprimés pour forcer la récupération. Toute récupération incomplète conserve son journal et sa sauvegarde, et bloque l'ouverture.

Validation : huit nouveaux tests avec de vrais processus enfants arrêtés brutalement, sur installations fictives. Couverture : deux lanceurs, moteur principal remplacé par une version incompatible, préparation partielle, arrêt après validation mais avant nettoyage, sauvegarde corrompue, journal visant une base ou l'extérieur, conflit de verrou, nouvelle modification locale, récupération elle-même interrompue puis reprise. Suite complète : **371 tests réussis**. Le script Inno réel a été compilé et essayé sur une installation fictive : refus avec application active, updater actif et récupération en attente, puis réussite après libération. Aucun utilisateur ou service réel interrompu.

Limites : pas de coupure électrique matérielle ni de panne de disque reproduite. Les écritures sont vidées et les remplacements atomiques utilisés ; Windows ne fournit pas ici de vidage POSIX des répertoires. Une sauvegarde corrompue provoque un blocage explicite. Les anciennes versions et anciens lanceurs ne bénéficient pas rétroactivement de cette préparation. Guide utilisateur bilingue : docs/RECUPERATION_MISE_A_JOUR.md. Aucun changement de version ni publication.

### Vérification intégrée du 18/10/2026 — candidat de 234 fichiers

- Archive temporaire construite à partir des mêmes fichiers publics que le candidat EXE, avec contrôle de publication.
- Démo réelle démarrée avant et après application de la mise à jour sur une installation temporaire.
- Sauvegarde de la version précédente vérifiée ; empreintes des fichiers privés fictifs et des données de démonstration conservées.
- Relance automatique vérifiée depuis le lanceur BAT, avec attente de la fermeture du premier processus.
- Résultat : aucune erreur graphique détectée et aucune tentative réseau.
- Limites : téléchargement simulé localement ; dépendances déjà disponibles ; ce contrôle ne valide ni un PC sans Python ni une coupure électrique physique. Aucune publication et aucune modification des données utilisateur réelles.

### 18/10/2026 — récupération avec la démo complète
Contrôle supplémentaire sur une copie complète de 234 fichiers : démarrage de la vraie démo, arrêt brutal du processus de mise à jour après remplacement du module de récupération par un module de test incompatible, puis lancement officiel de la démo. La copie figée de récupération restaure le programme précédent et supprime le journal uniquement après succès. La démo et sa fenêtre éclairage se rouvrent ; empreintes de la base de démonstration et des fichiers de configuration conservées. Zéro tentative réseau et zéro erreur graphique détectée. Ce test d'arrêt de processus ne simule pas une coupure physique de courant. Rapport local : REAL_DEMO_RECOVERY_20261018.json ; lanceur : verify_real_demo_recovery.py. Données réelles et GitHub inchangés.

### 18/10/2026 — rattrapage Home Assistant : compte rendu accessible
Compte rendu remplacé par un texte en lecture seule, sélectionnable et copiable, avec son propre défilement. Corps de fenêtre défilant, note adaptée à la largeur, confirmation et fermeture fixes sur deux lignes pour éviter les débordements. Aucun changement du protocole ni activation de collecte. Test graphique sur données fictives : rapport long, copie Unicode, erreur de préparation affichée, actions accessibles à 620 × 420 et facteur Tk 2.0, FR/EN, clair/sombre. Les 371 tests existants passent ; le nouveau test (quatre combinaisons langue/thème) passe également. Aucun contrôle visuel natif revendiqué. L'EXE déjà construit précède cette correction et devra être reconstruit avant diffusion.

### 18/10/2026 — classement en six priorités et réglages Home Assistant
Ordre actif enregistré dans TODO.md : sécuriser les mises à jour, corriger l'historique, fiabiliser les dates, améliorer la lecture, harmoniser les fenêtres, préparer la publication. L'audit reprend cet ordre en tête tout en conservant les constats historiques.
Réglages Home Assistant : corps défilant, actions sur lignes séparées, messages adaptés à la largeur, boutons Enregistrer/Fermer fixes. Aucun changement du stockage privé, du protocole ou des autorisations ; aucun jeton réel lu pour les essais. Deux tests graphiques couvrent les réglages et le rattrapage, en FR/EN, dans les deux thèmes et avec facteur Tk 2.0. Suite complète : 373 tests réussis. Empreinte de l'exception fictive existante renouvelée seulement pour _app/home_assistant_ui.py après relecture (valeur draft-only inchangée) ; protections contre les vrais secrets conservées.
EXE de préparation reconstruit avec les corrections : 234 fichiers, version interne 0.1.6-dev conservée, non signé, non publié. SHA-256 : 210427977732eb88bba3413e3af1a3ea3ec21a5e09d58639ba5269e0dc426189.
Restent avant diffusion : PC sans Python, revue visuelle native générale, décision de version définitive et essai depuis l'archive officielle. Les validations programmatiques ne remplacent pas la revue visuelle.

### 18/10/2026 — fenêtres locales de contribution
Information : texte et commandes dans un corps défilant, fermeture fixe, sauvegarde/restauration/suivi disposés verticalement, palette héritée de la fenêtre parente ou transmise explicitement. Suivi : notice adaptée à la largeur, fermeture fixe, tableau défilable sur deux axes et couleurs du thème principal. Les opérations de gestion des clés, la signification des reçus, les protections de la démo et le protocole restent inchangés ; partage désactivé.
Trois tests supplémentaires : accès aux actions à 440 × 320, lecture du suivi à 460 × 300, facteur Tk 2.0, FR/EN et clair/sombre ; aucune action de clé en démo. Identités et reçus fictifs ou simulés uniquement. Suite complète : 376 tests réussis. La validation est programmatique, pas une revue visuelle native exhaustive. Aucun push ni changement de version.
