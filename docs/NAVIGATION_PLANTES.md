# Navigation des plantes — chantier du 22 octobre 2026

## Lecture actuelle — 26/10/2026

Le parcours possède désormais **six vues**, avec Photos. Les paragraphes datés ci-dessous relatent les étapes antérieures, notamment les cinq vues initiales. Pour le parcours actuel d’ajout Bluetooth et les capteurs non attribués, voir [le guide dédié](AJOUT_CAPTEUR_BLUETOOTH.md). Accueil : météo compacte et détails repliables. Le correctif de stabilité des redimensionnements est local, non encore publié. [État de version](ETAT_VERSION_0.1.8_DEV.md).

Le bouton **Plantes** ouvre désormais un espace dans la fenêtre principale. La recherche porte sur le nom, l’espèce, la pièce et la zone. Les filtres d’équipement et de surveillance s’appliquent à la collection parcourue ; Réinitialiser retire également les filtres de pièce/zone hérités de l’accueil.

Le sélecteur et les boutons **Précédente / Suivante** parcourent la même collection. Les boutons sont désactivés aux bornes et quand elle est vide. Une nouvelle pression sur Plantes retrouve l’espace ouvert au lieu d’empiler les fenêtres.

## Vues

- **Synthèse** : valeurs locales avec capteur et date, capteurs Home Assistant associés présentés séparément, fraîcheur, dernier arrosage et accès à la santé.
- **Historique** : graphique et tableau existants, avec conservation de la série, de la période et du jour lors du changement de plante. Un jour absent ne devient pas silencieusement une autre date.
- **Lumière** : analyse existante et horaires propres à la plante. Une modification non enregistrée des horaires doit être abandonnée explicitement avant de changer de plante ou de vue. Les horaires d’une plante ne sont jamais copiés dans l’autre.
- **Arrosages** : apports existants, dernier suivi et accès à la saisie ou au complément d’observation. Les fractions brutes restent distinctes.
- **Capteurs connectés** : graphique et tableau HA existants, filtrés sur la plante sélectionnée ; la quantité choisie est conservée, le filtre matériel est réinitialisé afin de ne jamais afficher un appareil de l’ancienne plante.

Le retour **Accueil** conserve les données et retrouve la fenêtre principale. Les formulaires d’arrosage, de santé et certaines comparaisons spécialisées restent des fenêtres de travail dédiées. Le chantier ne remplace pas tous les dialogues existants.

## Corrections de sens

Les alertes de carte et le filtre de surveillance excluent désormais les alertes météo globales. Le filtre de surveillance exige un niveau attention ou danger, pas une simple information. Les associations Home Assistant comptent pour « Avec capteur », sans déchiffrer de jeton et sans interroger le serveur. Une configuration d’associations illisible reste inconnue et ne devient pas une preuve d’absence de capteur.

## Saisies et asynchronisme

L’arrosage reste modal et associé à la plante d’origine. Annuler ou fermer une saisie modifiée exige de confirmer son abandon. Naviguer entre plantes ne crée pas d’arrosage. L’enregistrement conserve les demandes de suivi immédiat et à dix minutes déjà prévues.

Chaque vue intégrée capture l’identifiant de sa plante. Après un changement, une notification de fin de synchronisation actualise la nouvelle vue en relisant ses propres données ; elle n’y injecte pas les résultats de l’ancienne plante. Un rafraîchissement de fond ne détruit pas une vue contenant des horaires non enregistrés.

## Démonstration

Les quatre plantes fictives sont conservées. Le Pothos démo illustre maintenant une plante avec capteur HA fictif seul ; la Crassula reste la référence locale Mi Flora. Aucun appareil, configuration privée, réseau ou contribution réelle n’est utilisé. Les démos existantes ne sont pas régénérées automatiquement.

## Limites de ce lot

La navigation de consultation est intégrée ; certaines actions avancées restent dans leurs fenêtres existantes. Le formulaire d’arrosage ne passe pas automatiquement à la plante suivante. L’édition et l’enregistrement restent explicites. La 0.1.7-dev déjà publiée n’est pas remplacée par ces changements locaux.

## Parcours finalisé — 22/10/2026, développement local 0.1.8-dev

Revenir à l’accueil puis rouvrir Plantes retrouve la plante, la vue, la recherche et les réglages de consultation pendant la session en cours. Cette mémoire n’est pas un enregistrement d’arrosage ni une préférence conservée après fermeture de l’application.

Réinitialiser remet aussi à zéro la recherche et synchronise les filtres affichés. Si une saisie d’horaires doit être conservée, refuser de la quitter restaure les filtres précédents, sans appliquer partiellement la demande de navigation.

La vue Arrosages présente les apports bruts et les observations de la plante dans des tableaux copiables, en conservant les fractions distinctes. Après un enregistrement, le message nomme la plante concernée ; aucun passage automatique à la suivante. Un échec d’actualisation après sauvegarde ne transforme pas l’arrosage enregistré en échec de saisie et ne demande pas de recommencer l’apport.

Les changements d’apparence actualisent les vues sans saisie en cours ; une saisie non enregistrée est préservée, avec indication si l’apparence complète attend sa fermeture. La lumière est présentée en premier dans la synthèse.

Les formulaires d’arrosage et de santé ainsi que certaines comparaisons restent des dialogues dédiés. Les cinq vues de consultation principales restent intégrées. Aucune publication ou modification de la 0.1.7-dev GitHub pour ce lot.

## Parcours Plantes — graphique, arrosage et découverte (22/10/2026)

La synthèse présente le graphique détaillé de l’historique, avec la lumière au départ, les unités, les dates, les interruptions et les repères d’arrosage. Les filtres restent accessibles ; les détails des capteurs se déplient à la demande. Une absence de mesures locales n’est pas remplacée par des valeurs Zigbee : leur suivi reste distinct. Les alertes de la plante restent visibles dans la synthèse.

Dans Arrosages, « Enregistrer un arrosage » ouvre la saisie. Le dernier apport est résumé, les fractions restent des événements distincts dans le tableau. « Compléter l’observation après arrosage » permet de renseigner ensuite les observations. Les observations et la santé se déplient ; aucun grand tableau vide n’est affiché. Les en-têtes restent lisibles en sombre.

« Ajouter un capteur » distingue deux parcours :
- Bluetooth : « Rechercher en Bluetooth sur ce PC », choisir un Mi Flora présumé puis vérifier et enregistrer le formulaire. La recherche ne se connecte pas au capteur et ne lance pas de mesure. La saisie manuelle reste disponible. Une radio Bluetooth sur le PC est nécessaire ; cela ne scanne pas le Raspberry.
- Zigbee / Home Assistant : appairer d’abord dans Home Assistant, ouvrir ses réglages puis « Rechercher les capteurs dans Home Assistant ». Choisir une entité prépare son association ; vérifier le modèle, l’identité physique et la plante avant enregistrement. La recherche ne confirme pas l’identité ni n’active la collecte. Les règles existantes bloquant les doublons et le Mi Flora déjà collecté restent appliquées à l’autorisation.

Aucun accès réseau à l’ouverture du guide d’ajout. Les recherches sont des actions explicites. Dans la démo, elles renvoient des exemples fictifs sans réseau ni Bluetooth ; aucune association réelle n’est enregistrée. Ne pas confondre la réussite des tests simulés avec un essai matériel.

### Actions de l’historique — ajustement du 22/10/2026

« Copier la journée » se trouve près des filtres, aussi dans la synthèse graphique. Choisir la période Journée et un jour : la date à copier est indiquée. Le bouton devient disponible lorsqu’un bilan journalier existe ; une confirmation apparaît près de lui après copie. Le contenu copié et les événements restent inchangés.

Les outils du bas gardent leur emplacement et des boutons ajustés au texte, répartis sur plusieurs lignes si nécessaire. « Compléter l’observation » est visuellement distingué ; Fermer reste séparé des outils d’analyse. Aucun outil n’est déplacé dans un menu caché.

## 22/10/2026 — Thèmes et graphiques lisibles

La fiche et l’historique utilisent désormais le thème réellement affiché dans la fenêtre principale. Un changement de thème recolore aussi les fenêtres ouvertes, les champs et les graphiques, sans effacer leurs saisies. À propos est redimensionnable, son texte défile et les actions se répartissent en petite fenêtre.

Lorsque la lumière est sélectionnée et qu’une plage a été configurée pour la plante, une ligne indique la moyenne des relevés de cette plage, ses horaires et le nombre d’instants retenus. Les changements historiques de plage et les plages traversant minuit sont respectés. Les doublons identiques d’un instant sont comptés une fois ; un instant comportant des valeurs contradictoires est exclu de ce calcul d’affichage. Avec moins de trois instants, « Données insuffisantes » apparaît. Il s’agit d’une moyenne des observations sélectionnées, pas d’une moyenne pondérée sur toute la durée : aucune lumière n’est inventée entre les relevés. Les données brutes ne changent pas.

Capteurs connectés : choisir le capteur et la mesure, puis Tout, Journée, 24 heures ou 7 jours. Une date peut être sélectionnée ou saisie en JJ/MM/AAAA puis validée par Entrée ; les requêtes filtrent avant la limite de 2 000 états. Les journées suivent Europe/Paris, y compris les changements d’heure. Les dates proposées proviennent des états chargés ; saisir une date permet de consulter une journée plus ancienne. Les unités sont indiquées sur les graduations verticales et les sources sont identifiées dans la légende et au survol. Les couleurs s’adaptent au thème ; aucune fusion ou moyenne entre le capteur de luminosité et le capteur sol/air n’est effectuée.

Arrosages : un texte court distingue ajouter un apport et compléter ensuite son observation. Le style et le fonctionnement d’enregistrement restent conservés.

## 23/10/2026 — Compléter le bon apport

Dans Arrosages, sélectionner une ligne pour afficher sa date et son volume, puis utiliser « Compléter l’observation après arrosage ». Le double-clic ou Entrée ouvre aussi cet apport. Sans sélection, l’action reste inactive. Les fractions restent séparées et aucun nouvel arrosage n’est créé par cette action.

L’éditeur ouvre l’identifiant de l’apport choisi. Si cet apport n’est plus disponible, il ne bascule pas silencieusement vers un autre. Une observation non enregistrée est protégée par une confirmation avant changement d’apport ou fermeture. Refuser l’abandon conserve le choix et la saisie. La date et le volume de l’apport ne sont pas modifiés.

## Copie de la synthèse complète
Dans Plantes > Synthèse, le bouton Copier la synthèse complète copie l'analyse de la plante sélectionnée et confirme la copie sur place. Le même libellé est utilisé sur les cartes de l'accueil. Cette copie réutilise l'analyse existante ; elle ne remplace pas un export complet de base ni les relevés séparés des capteurs connectés.

## Environnement Netatmo importé — 03/11/2026
Dans Plantes > Synthèse, ouvrir Environnement Netatmo importé pour choisir ou dissocier une station locale et consulter les derniers jours disponibles : nombre de relevés, température, humidité et VPD de l'air estimé. Ce n'est pas une mesure de la feuille. Un export déjà importé est nécessaire ; l'import de nouveaux fichiers n'est pas encore proposé dans l'interface. La démo utilise des données fictives.

La section offre des périodes de 14, 30, 90 ou 365 jours disponibles. Pour retrouver septembre dans l'export actuel, choisir 90 jours. Les journées sans paires exploitables ne sont pas inventées.

## Comparer l'environnement aux arrosages — 04/11/2026
Dans Plantes > Synthèse > Environnement Netatmo importé, ouvrir Comparer avec les arrosages. La comparaison donne les sessions, le volume et les observations de sol disponibles, puis les moyennes de l'air avant et après lorsque la couverture est suffisante. Le nombre de jours et de paires est indiqué. Cette lecture descriptive ne remplace pas l'observation de la plante et ne déclenche aucun arrosage.

## Sessions d’arrosage

Les apports rapprochés apparaissent en session dans la synthèse, tandis que chaque apport reste visible et modifiable individuellement. Les repères après arrosage partent du dernier apport ; leur heure réelle est indiquée. Le regroupement automatique à 90 minutes reste une hypothèse, pas une preuve d’une session commune.

## Actualisation Netatmo locale

L’environnement reprend l’export puis les relevés disponibles via Netatmo pour la station intérieure associée, lorsque son identité est reconnue sans ambiguïté. La récupération s’effectue environ toutes les heures lorsque Gruterra est ouvert. Contrôler la date du dernier jour affiché ; un manque de données n’est pas interpolé. Les comparaisons restent descriptives.

## Suivi d’humidité et lumière

La synthèse de l’arrosage peut indiquer si le dernier relevé est au-dessus du niveau initial ou si un retour durable est observé, avec ses limites. Dans l’historique de lumière, les dernières 24 heures de la sélection et la plage d’éclairage configurée montrent chacune leur moyenne des relevés et leur nombre ; cela ne confirme pas l’allumage réel de la lampe.

## Suivi facultatif de pompe

Dans Plantes > Arrosages, ouvrir le suivi de pompe. L’activation demande un intervalle en jours et un capteur actif affecté à la plante. La première date et heure de passage prévues sont facultatives ; sans elles, aucun passage n’est vérifié. Le volume est facultatif et n’est pas estimé. Le résultat peut être en attente, réaction observée, absence de réaction nette ou vérification impossible. L’application ne commande pas la pompe et ne prouve pas le passage de l’eau.

Sans horaire connu, le suivi de pompe peut présenter une hausse significative et confirmée comme repère possible. Une date suivante indicative dépend de la fréquence choisie ; elle n’atteste ni passage ni panne. Les données originales ne sont pas modifiées.

## Zéros lux suspects

Dans l’historique d’une plante disposant d’un seul capteur local actif, on peut activer ou désactiver le signalement des zéros lux pour ce capteur. Les zéros restent visibles dans les relevés bruts ; les graphiques et moyennes concernés les écartent et le graphique interrompt la ligne à ces emplacements. Un vrai zéro peut aussi être écarté si ce réglage est inadapté.

## Graphiques et accès depuis l'accueil — 6 novembre 2026
Historique et analyse depuis une carte ouvre l'espace Plantes et l'historique de cette plante. Si les filtres de l'espace la masquent, le parcours historique antérieur reste disponible. Dans Synthèse > Environnement Netatmo, la courbe présente le VPD moyen quotidien en kPa pour la période choisie ; les journées manquantes ne sont pas reliées et les nombres de mesures figurent en dessous. Dans Lumière, le graphique de la lampe signale lorsque son échelle est agrandie et ne commence pas à zéro. Les relevés ne sont pas modifiés.
