# Gruterra — dépendances et modes dégradés

Document de travail pour la version locale 0.1.8-dev. Cette carte indique les dépendances à vérifier et le comportement attendu ; elle ne certifie pas que tous les cas ont déjà été testés. La mettre à jour avec chaque évolution et indiquer les résultats réels des essais.

| Fonction | Dépendances | Si absent, désactivé ou en panne : comportement attendu | Vérifications à prévoir |
|---|---|---|---|
| Plantes, notes et arrosages manuels | Application, base locale accessible | Rester disponible sans capteur, réseau, Raspberry ou compte ; erreur explicite si base inaccessible. | Base vide, plante sans capteur, données conservées après redémarrage ; sauvegarde de la base effectivement utilisée. |
| Capteurs Bluetooth directs | Matériel compatible, Bluetooth, autorisations et pile logicielle | L’application et les données déjà enregistrées restent accessibles ; expliquer scan vide, désactivation ou erreur. | Bluetooth absent, accès refusé, capteur occupé ou hors portée, scan terminé sans résultat ; pas de doublon. |
| Collecte Raspberry et import PC | Raspberry configuré et joignable, collecteur, capteur ; liaison PC/Pi | Indiquer l’indisponibilité et l’âge du dernier relevé, sans inventer de valeur ; les données locales restent accessibles. | Pi absent ou hors ligne, capteur sans plante, interruption et reprise, lots répétés, horloges, aucune réattribution implicite. |
| Home Assistant / Zigbee | Home Assistant, accès local configuré et entités choisies ; Zigbee dépend aussi du coordinateur et de son intégration | Ne pas bloquer les autres sources ni fusionner des mesures de capteurs distincts ; distinguer zéro et valeur indisponible. | Pas de serveur, jeton invalide, entité absente, état ancien ; même capteur déjà suivi en Bluetooth ; démo sans connexion réelle. |
| Historique, graphiques et alertes | Mesures et événements disponibles, dates et sources exploitables | Montrer les lacunes, la provenance et l’incertitude ; aucune conclusion certaine si les données ne suffisent pas. | Aucun relevé, relevés anciens, doublons, changement de source, tests manuels, fenêtre petite et thèmes/langues. |
| Météo et pluie | Selon source : réseau, service externe, configuration ou station | Distinguer indisponible de zéro ; mentionner source, fraîcheur et observations versus prévisions ; ne pas bloquer l’usage local. | Sans réseau, station sans pluviomètre, données périmées, service ou accès refusé. |
| Photos des plantes | Fichiers photo locaux, stockage et composants image requis | Informer si fichier absent ou illisible ; les autres données de la plante restent accessibles. | Pas de photo, fichier déplacé, sauvegarde/restauration des images, droits d’accès. |
| Sauvegarde et restauration | Base réellement utilisée, stockage accessible ; selon destination : service, réseau et identifiants | Expliquer l’échec ; ne pas annoncer une restauration vérifiée sur la seule création ou réception d’une archive. | Base active et chemins personnalisés, manque d’espace, absence de réseau, archive chiffrée, restauration isolée ; test carte SD encore à faire. |
| Tableau de bord Raspberry | Service web et authentification configurés ; certains écrans nécessitent leurs modules | Afficher les fonctions disponibles et les erreurs utiles ; conserver configuration et données lors d’une mise à jour. | Installation et mise à jour depuis zéro, modules présents, sans appareil ni météo, langues et thèmes ; HTTP local n’est pas HTTPS. |
| Contributions communautaires | Identité locale, consentement, protocole et serveur compatibles | Partage désactivé tant que non validé ; refus ou panne sans bloquer les fonctions locales ; démo ne contribue jamais. | Absence réseau, identité perdue/restaurée, reçu, retrait, échéance distincte d’une suppression confirmée. |
| Diagnostic et mise à jour | Stockage local ; accès réseau seulement pour les opérations distantes | Export volontaire sans secrets ni données privées ; erreur compréhensible et conservation des données si mise à jour impossible. | Export vide, destination existante, absence réseau, droits insuffisants, arrêt et reprise, retour arrière. |

## À remplir pour chaque nouvelle fonctionnalité

1. Lister les éléments indispensables et facultatifs, leurs versions, fichiers et paramètres ; vérifier leur présence dans le code, la distribution et les scripts PC/Pi.
2. Tester une installation minimale fictive : sans compte, matériel, Raspberry, Home Assistant, Internet ou identifiants lorsque ces éléments ne sont pas indispensables à la fonction. Tester aussi une dépendance présente mais défaillante et la reprise.
3. S’assurer que la démo utilise des données fictives isolées et ne déclenche aucun appareil, partage ou service réel ; vérifier langues et thèmes si l’écran change.
4. Préserver les données et indiquer clairement indisponibilité, provenance et ancienneté ; ne pas transformer une absence en zéro. Éviter doublons et changements implicites d’association.
5. Produire un diagnostic utile : fonctionnalité, étape, statut et code d’erreur autorisé ; exclure secrets, adresses privées, contenus et exceptions brutes. L’export doit rester volontaire.
6. Noter les essais effectivement réussis, ceux simulés et les cas non vérifiés ; actualiser les guides, la démo et À propos. Ne pas qualifier de fonctionnel un parcours seulement préparé.

## Avant publication

Vérifier les dépendances croisées entre code, archives, installateurs et mises à jour ; tester l’extraction isolée et au moins une configuration minimale. Les noms historiques `botaneo` et les configurations existantes ne doivent pas être renommés ou écrasés sans migration vérifiée. Ne publier aucune base, photo personnelle, clé, identifiant de connexion ou configuration privée.

## Installation neuve Raspberry — point ouvert

Le script actuel ne fournit pas encore le collecteur complet et ses dépendances historiques. Il n’active pas le timer de collecte si collector.json est absent ; la présence du fichier ne prouve ni sa validité ni celle du service. Contrôles statiques réalisés, installation neuve et reprise sur carte à tester. Ne pas assimiler un timer à un collecteur actif.

## Diagnostic Raspberry facultatif — candidat

- Dépend de SSH, de la configuration locale valide, de l'accès au Raspberry et de Python sur celui-ci. Le script de lecture est fourni avec le logiciel ; aucun secret ni script distant existant n'est requis.
- Une panne ou une absence du Raspberry ne doit jamais empêcher l'aperçu ni l'export PC ; la démo reste fictive, sans accès réseau. Données agrégées à champs fermés et validation avant export ; ne pas récupérer les logs bruts ni les bases.
- Essais effectués : projection et export fictifs, refus d'écrasement, langues et thèmes en démo, fenêtre réduite, panne simulée, connexion SSH réelle depuis Windows et test de transport embarqué. À achever : vérification du binaire final via l'interface, fermeture pendant une collecte, contrôle des ressources et confidentialité avant distribution.

### Reprise après collecte Raspberry déjà en cours (02/11/2026)
Si une demande est refusée car les lectures sont en cours, le PC attend leur fin puis demande au maximum une reprise si des capteurs ne sont pas confirmés et si aucune demande ne reste en attente. Les relevés anciens ne deviennent pas des confirmations. Si délai ou déconnexion, la synchronisation reste non confirmée ; les données reçues restent conservées et les accusés protègent contre les doublons. Essais simulés : reprise, attente existante, ancien relevé, déconnexion et imports rejoués. Test réel : trois lectures confirmées ; le scénario précis de collision reste à vérifier sur matériel.

Le 02/11/2026, le Pi avait environ 1 à 2 secondes d'avance sur le PC : l'import refusait alors une date légèrement future. Une tolérance maximale de cinq secondes conserve la date d'origine ; un écart plus grand reste refusé. Tests fictifs : léger écart accepté, une minute refusée et transaction annulée. Test réel de la copie corrigée : trois capteurs confirmés, historique encore en cours.

La copie de synthèse depuis Plantes utilise l'analyse locale existante et le presse-papiers du poste. Aucun réseau n'est requis ; une erreur empêche la confirmation de copie. Testé sur bureau isolé avec données fictives, en français et anglais, thèmes clair et sombre et changement de plante. Les données Home Assistant séparées ne constituent pas un export complet.

## Historique Netatmo intérieur local — 03/11/2026
La vue facultative utilise une base SQLite distincte d'export et ne contacte ni Netatmo, ni le Raspberry. Une absence de base ou de station laisse les autres vues disponibles. Une association explicite conserve la plante et la station, et peut être retirée sans supprimer les observations. Le nom de plante est contrôlé lors de la lecture pour éviter une association périmée. Les versions contradictoires sont écartées des calculs. La moyenne quotidienne et le VPD de l'air portent sur les paires disponibles ; leur nombre est affiché et les trous ne sont pas interpolés. L'import XLSX n'est pas encore dans l'interface : le module de préparation nécessite openpyxl. En démo, les données et associations sont fictives sans écriture réseau. La base privée est incluse dans la sauvegarde complète et exclue de l'export partageable ; tests fictifs de reprise, conflits, dissociation, thèmes et langues. La nouvelle vue réelle reste à vérifier après redémarrage.

## Comparaison environnement et arrosages — 04/11/2026
Dans l'environnement Netatmo importé, la comparaison optionnelle lit en mode lecture seule la base des plantes et la base météo locale. Elle réutilise les sessions calculées existantes et ne contacte aucun appareil ni service. Elle compare jusqu'à sept jours civils avant la session et sept jours après son dernier apport ; la période après s'arrête avant la session suivante. Un capteur de sol unique est requis pour afficher ses valeurs ; aucun mélange automatique. La moyenne d'air exige au moins cinq jours avec 36 paires par jour, seuil adapté à l'export choisi de 30 minutes sans garantir une couverture complète. Révisions contradictoires, dates locales ambiguës et valeurs invalides sont exclues. Les lacunes restent indiquées ; aucune relation causale ou mesure de feuille n'est affirmée. Démo fictive hors réseau. Tests : sessions fractionnées, absence de données, révisions, capteurs multiples, changement d'heure et affichage sur données réelles en lecture seule. Le rafraîchissement automatique Netatmo et la planification +10/+30/+60 minutes restent séparés et non modifiés.

## Suivi des arrosages fractionnés (préparation locale)

Les apports successifs séparés de 90 minutes au plus sont regroupés par déduction ; les enregistrements d’origine restent intacts. Une session peut être incorrectement regroupée si deux arrosages distincts sont rapprochés. Les contrôles à +10, +30 et +60 minutes partent de la fin de session et nécessitent Gruterra ouvert, un capteur associé et le collecteur disponible. Un contrôle trop tardif est marqué manqué ; aucune valeur n’est inventée. Sans capteur, l’arrosage reste enregistré. La démo n’interroge aucun équipement.

Vérifié sur données fictives : fractionnement, reprise, dédoublonnage et interface. Non vérifié : fonctionnement complet avec matériel réel et Raspberry, après installation. Aucun arrosage automatique.

## Historique intérieur Netatmo — actualisation automatique

L’export local reste intact. Lorsque Gruterra est ouvert, une actualisation météo environ horaire complète le suivi en 30 minutes pour une station intérieure déjà associée, à condition que le nom de la station principale corresponde sans ambiguïté à l’export. La démo ne contacte aucun service. Sans fichier, association, connexion ou station reconnue, les fonctions locales restent disponibles. La récupération conserve les révisions ; les périodes contradictoires et un intervalle à la jonction avec l’export sont exclus des calculs. Aucune collecte ne peut être garantie pendant la fermeture du PC. Le renouvellement OAuth passe par le mécanisme Netatmo existant ; la synchronisation d’historique ne renouvelle pas elle-même de jeton. Les données restent dans le stockage météo séparé déjà inclus dans la sauvegarde complète privée.

Tests : données fictives, rejeu sans doublon, erreurs et station ambiguë, démo FR/EN clair/sombre ; test réseau en base temporaire. À vérifier : intégration réelle après installation et reprise après arrêt prolongé.

## Tendance après arrosage et lumière récente

Le suivi de la dernière session utilise un capteur local actif unique et ses mesures admissibles. Un retour est dit durable seulement après au moins six heures, quatre créneaux horaires, sans trou de plus de huit heures dans la période considérée ; les conflits entraînent une réserve. Il s’agit d’un constat local, sans interpolation ni prescription d’arrosage. Une valeur au-dessus du niveau initial signifie uniquement que le dernier relevé est au-dessus.

La comparaison lumineuse porte sur les relevés disponibles durant les 24 heures précédant le dernier relevé de la sélection, et sur la plage configurée dans cette même fenêtre. Ce sont des moyennes de relevés, non des moyennes pondérées dans le temps ; les périodes vides ne sont pas remplies. Le fonctionnement réel de la lampe n’est pas déduit du programme. Les sources absentes n’empêchent pas l’accès aux autres fonctions.

Tests : relevés fictifs, retour ponctuel ou durable, conflits, plage et doublons ; navigation et démo en environnement isolé. À vérifier sur la vue installée après redémarrage.

## Suivi facultatif de pompe

Le suivi s’active seulement après configuration volontaire de la fréquence en jours et d’un capteur actif associé à la plante. La première date et heure locale sont facultatives ; sans elles, la vérification des passages est impossible. La quantité reste inconnue. La désactivation conserve les paramètres sans exécuter de suivi. Le changement d’heure ambigu est signalé sans supposer un instant. Une hausse d’au moins deux points, confirmée par deux mesures espacées d’au moins 30 minutes dans les quatre heures, est une réaction locale possible ; la pluie ou une intervention peuvent aussi en être la cause. Sans référence ou couverture suffisante, le résultat est indéterminé. Les valeurs marquées tests, les autres capteurs et les doublons ne constituent pas une preuve. Aucun arrosage n’est enregistré ni déclenché. Les horaires sont une prévision, pas un reçu de la pompe.

La configuration est stockée dans la base locale de la plante, qui doit être sauvegardée avec les autres données. Le suivi ne dépend pas du réseau ni de Netatmo et ne bloque pas les autres alertes. La démo utilise sa base et ses données fictives ; aucune commande matérielle. Tests fictifs : configuration, réactivation volontaire, absence de capteur, changement d’heure, couverture, doublons, valeurs contradictoires et interface FR/EN clair/sombre. À vérifier : affichage après installation et comportement avec un horaire réel confirmé.

## Pompe sans horaire connu

Une hausse locale d’au moins 5 points entre deux relevés espacés de 3 h au maximum et confirmée 30 minutes à 4 heures plus tard constitue un repère possible ; un zéro initial est écarté par prudence, les tests explicites et conflits aussi. Des hausses séparées d’au moins 4 h restent distinctes. La date indicative suivante reprend la fréquence configurée, sans horaire ni diagnostic de panne. Une pluie, un déplacement ou un apport manuel peuvent expliquer la hausse. Aucune donnée de plante n’est écrite ni aucun arrosage créé. Si les données ou le capteur manquent, le programme reste inconnu. Le moteur calcule uniquement sur les relevés du capteur associé et actifs ; la date de récupération peut différer de la mesure physique.

Tests : hausses réelles en lecture seule, cas fictifs de pointe isolée, doublons, conflit, lacunes, changement d’heure et deux hausses distinctes, ainsi que vue fictive en FR/EN et deux thèmes. La règle est provisoire et non calibrée ; aucun passage de pompe n’est confirmé.

## Qualité des zéros lux par capteur

Réglage facultatif dans l’historique pour une plante avec un seul capteur local actif : les zéros lux du capteur choisi sont signalés et exclus des analyses lumineuses. Par défaut, le zéro reste une valeur valable. Le réglage est réversible et stocké dans la base locale, sans effacer les mesures ni modifier humidité, température ou conductivité ; le tableau des relevés reste brut. Les courbes et les calculs de durée sont interrompus aux relevés exclus. La règle reflète un choix utilisateur, non une preuve automatique de défaut ; elle peut écarter une vraie obscurité. La démo possède sa propre base, sans collecte réelle.

Couverture : historique, résumé de journée, éclairage, synthèse lumière de l’accueil, évolutions et résumé copié ; d’autres exports spécifiques doivent être revus avant d’affirmer une couverture générale. Réglage indisponible : analyse lumineuse non vérifiée. Tests fictifs, graphique et navigation ; vérification visuelle et intégrations matérielles à effectuer après installation.

## Graphiques et navigation — 6 novembre 2026
Depuis l'accueil, Historique et analyse ouvre l'espace Plantes sur la plante sélectionnée ; si un filtre la masque, l'accès historique existant reste disponible. Le graphique VPD utilise les moyennes quotidiennes déjà stockées, sans requête réseau supplémentaire ; il ne relie pas les jours manquants et la liste détaille le nombre de relevés. Sans données environnementales le graphique est absent, sans bloquer les autres fonctions. La démo utilise des données fictives. Dans le graphique de la lampe, une échelle agrandie est indiquée lorsqu'elle ne commence pas à zéro ; aucun relevé n'est modifié. Les tests ciblés sur données fictives passent ; valider le rendu et la navigation dans la fenêtre réelle, en FR/EN, clair/sombre et en taille réduite.

## Historique Flower Care et reprise — 6 novembre 2026
Le collecteur lit l'horloge, le nombre puis les blocs historiques et stocke les trames brutes dans SQLite. Le pointeur progresse seulement après acceptation et validation de l'écriture locale ; en cas de coupure Bluetooth ou d'échec de stockage, le relevé concerné reste à reprendre. Le compteur d'entrées reçues ne progresse qu'après validation de la transaction. Les doublons bruts d'une même époque sont ignorés ; une horloge qui recule crée une nouvelle époque. La date reconstruite reste une estimation et peut être non vérifiée. Le traitement n'efface pas l'historique du capteur. Tests fictifs de coupure, erreur d'écriture, rejeu, remise à zéro de l'horloge et parcours par lots ; Raspberry et firmware réels non testés. Les résultats statiques Flower Care 3.6.0 ne valident ni commandes ni unités sur tous les modèles.


# Inventaire des capteurs — note de préparation

L'inventaire PC utilise la base locale configurée par `BOTANEO_DB_PATH`, sinon la base de l'application. Il ouvre SQLite en lecture seule et ne crée pas de base ni de table. Il n'utilise ni Bluetooth, ni réseau, ni Raspberry, ni ESP32 ; il reste consultable lorsque ces services sont absents. Si la base est absente, invalide ou inaccessible, un message est affiché et l'utilisateur peut réessayer après correction.

La colonne « fiche active » décrit seulement l'enregistrement du PC. Elle ne reflète pas l'état du collecteur Raspberry ni d'un relais ESP32. Le dernier relevé est celui présent dans la table de mesures PC et ne prouve pas un contact physique récent. Les anciens enregistrements d'une même adresse ne sont pas fusionnés. Plusieurs fiches actives avec la même adresse sont signalées ; elles ne sont jamais modifiées automatiquement. Une adresse Bluetooth n'est pas une preuve d'identité sécurisée.

Export JSON volontaire : fichier privé non chiffré contenant adresses et noms des plantes ; la comparaison est indicative, s'appuie sur les adresses et noms, et ne confirme ni l'identité ni la restauration des historiques. Une adresse absente ou répétée est signalée ambiguë. Aucun changement automatique n'est effectué.

La démo doit utiliser sa base fictive isolée. Les contrôles actuels utilisent une base temporaire fictive, sans réseau : lecture seule, absence de base, anciens enregistrements, doublons actifs, recherche, association manquante et comparaison de jeux fictifs. Ouverture testée en français et anglais, clair et sombre, à 500 × 350 ; l'accès aux colonnes supplémentaires se fait par défilement horizontal. L'export puis la comparaison ont été exercés en simulant les dialogues de fichiers. Aucun test matériel, reprise après restauration ou diagnostic réseau n'a été effectué. La version et le modèle ne sont pas encore affichés.


Inventaire : la version du capteur et sa date de lecture sont maintenant affichées lorsqu’elles existent dans le cache local. Elles ne prouvent pas un contact récent ni la disponibilité d’une mise à jour. La démo ne lit pas ce cache privé.

## Pilote météo locale · Synthèse PC

L’affichage utilise Tkinter, les traductions locales et les résultats existants par mesure. Aucun nouvel accès réseau, équipement, réglage ou stockage réel. Le regroupement des métadonnées exige source et date communes. Une date différente garde son propre en-tête et une date absente reste omise. Sans stations, la prévision de repli existante reste disponible. Valeur nulle et valeur manquante restent distinctes. Le lanceur de démo crée un cache fictif seulement si le fichier est absent. Les erreurs de récupération et la reprise restent gérées par le cache météo existant. Le composant isolé est vérifié sous Windows en FR/EN, clair/sombre et fenêtre réduite. Le parcours complet de la démo reste à vérifier après intégration.

## Graphique d’historique · Repères et échelle

Le tracé Tkinter utilise les mêmes mesures, arrosages et périodes d’exposition que l’historique. Le zoom est local à la vue et change uniquement le dessin. Le panneau d’événements est en lecture seule et réutilise la période filtrée. Sans mesure, le tracé l’indique et les événements existants restent consultables. Sans événement, le bouton est grisé. Les lacunes de la courbe et la reprise après erreur de lecture continuent de suivre l’historique. Aucune configuration, dépendance ou source réseau supplémentaire. Démo fictive et essais du composant Windows en FR/EN, clair/sombre et fenêtre réduite. Le démarrage complet reste à vérifier lors de l’intégration.

Le trait est anticrénelé via Pillow, déjà requis par le projet. Sans Pillow, en cas d’échec Tkinter ou sur un tracé trop grand, le trait natif reste disponible. Le cache d’image vit seulement dans la vue et se renouvelle quand le tracé ou les couleurs changent.

La sélection est conservée au rafraîchissement si le même événement est identifiable sans ambiguïté. La sélection d’un événement utilise son horodatage local et les mêmes coordonnées que les repères du tracé. Elle est réinitialisée si l’événement disparaît ou si son identification devient ambiguë. Sans relevés, la sélection de ligne reste possible. Aucun accès supplémentaire aux données.

Échap ou un second clic dans la liste retire le repère d’événement sans modifier le relevé sélectionné. Lorsque la liste est sans sélection, Échap conserve le comportement standard. Vérifié avec la liste et le tracé Tkinter en FR/EN et clair/sombre.


## Validation des trames HHCC — 25 novembre 2026

Décodeurs PC/Pi et import manuel : validation sans réseau, catalogue ni SDK HHCC. Blocs vides, bornes physiques et ordre des compteurs contrôlés ; lecture historique avant le direct. En cas de rejet, arrêt partiel et brut dans le résultat erreur, sans acquittement destructif. Pas de quarantaine durable générale à ce stade. La trame extrême confirmée invalide est masquée dans les copies analytiques, sans écriture en base. Zéro seul conservé. 13 tests hors ligne ; aucun nouveau test matériel ni déploiement Pi/ESP32. Voir AUDIT_HHCC_2026-11-25.md pour les dépendances, limites et suites.


## Stabilité des onglets plante — 27 novembre 2026
La zone de contenu conserve sa taille allouée au lieu de la propager depuis la vue courante. Les positions verticales en pixels sont mémorisées en mémoire par plante et par vue, puis restaurées après le placement du contenu. Pas de fichier de configuration ni d'écriture de mesures. Sans position mémorisée, départ en haut ; en cas de réduction du contenu, Tk limite à la zone disponible. Les rappels différés vérifient que la page est toujours active. Les formulaires exposent leur canvas de défilement au conteneur, sans changer leurs contrôles natifs.
Démo : mêmes composants et données fictives. Essais Tkinter en FR/EN, clair/sombre, 900x720 et 640x540, changement de plante, retours entre historique/lumière et navigation rapide. Vingt tests de navigation existants et un test de stabilité ont réussi ; le cas ciblé a été répété en fenêtre réduite. Aucun accès matériel ni synchronisation. À propos FR/EN inchangés : aucune fonction ni dépendance nouvelle annoncée. Les positions ne sont pas conservées après fermeture de l'espace plantes ou de l'application.


## Installation et création de démo — candidate 2, 30 novembre 2026
L'installateur nécessite installer/check_install_path.py ; le contrôle de contenu de release refuse son omission. Limite préventive de 120 unités UTF-16 pour le dossier racine ; les espaces sont autorisés et un dossier trop long reçoit une explication avant pip. Ce contrôle ne modifie aucun réglage Windows ni dossier utilisateur.
La génération de démo utilise son schéma fictif intégré, sans dépendance à la base réelle. Fichier temporaire, commit et intégrité SQLite avant remplacement atomique. Échec à l'ouverture ou au remplissage : nettoyage du temporaire et conservation de l'ancienne démo. Sans force explicite, l'existant est conservé. Une recréation volontaire exige sa sauvegarde préalable.
Essais : 5 cas de chemin/ressource, 5 cas de création atomique, vraie installation et lancement BAT depuis un autre répertoire avec espaces, lancement complet FR/EN, persistance fictive et simulation de mise à jour de la 0.1.7. VM vierge sans Python et matériel non validés par cette campagne. À propos conserve les mêmes fonctions ; VERSION porte le numéro complet de candidate.

### Diagnostic — compatibilité Python 3.10 et 3.11

La détection des liens utilise les attributs Windows de reparse lorsque `Path.is_junction` est indisponible. Tous ces points sont refusés par prudence ; une erreur d’accès ne devient pas une autorisation. Tests simulant l’absence de cette méthode, les chemins manquants et les erreurs d’accès ; aucun interpréteur 3.10/3.11 réel testé dans cette campagne.


## Candidate 3 — bilan descriptif et accueil
Package seasonal_analysis (reader/core/context/legacy_rules/demo) et seasonal_panel requis par le volet de Synthèse ; ui_async_result livre le worker sur Tk. SQLite lecture seule, sans initialisation de schéma ; météo et lampe facultatives, absences non bloquantes pour le sol. Dates locales déclarées Europe/Paris, heures occupées distinctes d’une moyenne temporelle complète. Démo fictive en mémoire, aucun accès personnel ou réseau. Traductions FR/EN obligatoires. Logo/titre réutilisent le retour existant et la garde des saisies. Aucun arrosage ni score calibré. Consulter SAISONNALITE_INTERFACE.md et les notes de candidate 3 pour les limites ; installation Windows vierge sans Python et matériel toujours à valider.
