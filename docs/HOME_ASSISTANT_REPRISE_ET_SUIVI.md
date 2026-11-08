# Home Assistant : reprise et suivi des capteurs

## Associations

Dans les réglages Home Assistant, associer chaque quantité à une plante et confirmer l’identité physique du capteur. L’humidité du sol et l’humidité de l’air sont deux quantités différentes. Plusieurs quantités du même appareil sont admises ; deux entités pour le même appareil et la même quantité sont bloquées lors de la collecte. Un Mi Flora déjà enregistré en Bluetooth garde la priorité, même si Home Assistant le présente sous un autre nom.

Les données Home Assistant restent dans leur archive distincte. Elles ne sont pas injectées dans les mesures Mi Flora. Les capteurs de test restent signalés comme tels.

## Après une absence ou une coupure

La synchronisation reprend au dernier point enregistré durablement. Un passage normal couvre au plus quatre fenêtres de six heures. Si une réponse est trop volumineuse, Gruterra essaie des périodes plus courtes, avec un budget maximal de seize requêtes par passage. Une réponse refusée ne fait pas avancer le point de reprise.

Après une longue absence, le message peut indiquer qu’il reste de l’historique à récupérer. Relancer une synchronisation pour poursuivre. Aucun rattrapage ne prouve que Home Assistant possède encore tout l’historique demandé : sa durée de conservation et les périodes réellement enregistrées restent déterminantes. Une réponse vide n’est pas une preuve d’absence de mesures physiques.

Une coupure après l’enregistrement ne doit pas créer de doublon lors de la reprise. La déduplication repose sur l’identité physique et les horodatages ; des révisions contradictoires sont conservées séparément.

## Lecture des graphiques

La date est celle de l’état Home Assistant. Ce n’est pas nécessairement la date de l’acquisition physique. Des états rapprochés avec des valeurs différentes restent visibles comme une plage ; leur moyenne n’est pas présentée comme une valeur vraie. Une valeur nulle est différente d’une donnée indisponible.

La démo présente désormais une série fictive sur douze heures, l’humidité du sol et de l’air, un zéro de lumière, une indisponibilité et deux valeurs contradictoires rapprochées. Elle ne lit ni les identifiants privés ni l’archive réelle et ne collecte rien.

## Validation du 20 octobre 2026

Tests locaux sur bases fictives : dix jours d’absence, reprise après coupure, réponse trop volumineuse divisée, budget de requêtes et accusé perdu après enregistrement. Les données réelles et les réglages Home Assistant ne sont pas modifiés par ces tests.

## Lire les réglages et les erreurs

La première colonne des associations indique la plante destinataire. « Aucune plante associée » signifie que le capteur reste sans affectation ; un nom indisponible reste explicitement signalé.

Les erreurs distinguent accès refusé (vérifier le jeton et ses droits), limitation de demandes (attendre), indisponibilité du serveur et coupure de connexion. Le statut HTTP peut être affiché, jamais le jeton ni les réponses brutes. Si des portions sont déjà enregistrées avant un échec, elles restent disponibles et la reprise repart de leur progression. Cette indication confirme un enregistrement des états reçus, pas une couverture physique complète.

## Choisir une quantité et un capteur

La quantité choisie charge ses propres états archivés : une luminosité très fréquente ne masque plus les données du sol. Le filtre « Capteur affiché » permet de limiter le graphique et le tableau à un appareil physique, identifié par son modèle et sa terminaison d’adresse. Le filtre ne change ni les associations ni le périmètre du rattrapage de la plante. Au-delà de 2 000 états pour la sélection, une indication précise que les états antérieurs restent conservés.

## Démo et configuration privée

En démo, les réglages Home Assistant montrent quatre associations fictives. Les champs de connexion, les modifications et la sauvegarde sont désactivés. L’aperçu fictif et les graphiques restent consultables. La configuration privée n’est pas lue ; le rattrapage et l’écriture dans l’archive sont bloqués également dans les fonctions internes.

## Navigation par plante

La vue globale propose « Toutes les plantes », les plantes associées et, si nécessaire, « Aucune plante associée ». Le choix limite le graphique et le tableau et actualise la liste des capteurs. Une fenêtre ouverte depuis une fiche plante conserve ce périmètre. Ces filtres concernent l’affichage ; ils ne changent pas les associations ni le périmètre de récupération de la fenêtre.

## Modifier une association avec des fenêtres ouvertes

Après enregistrement dans les réglages Home Assistant, le suivi connecté et la synthèse d’accueil se mettent à jour sans redémarrage. Les filtres encore disponibles sont conservés ; une sélection devenue incompatible est réinitialisée. Une fenêtre ouverte depuis une fiche plante reste liée à cette plante et cesse d’afficher un capteur déplacé ailleurs.

Le bouton d’actualisation locale relit aussi les associations. Avant une récupération, Gruterra recharge la configuration ; si elle est illisible, la récupération est bloquée au lieu de réutiliser les anciens réglages. Une récupération déjà en cours peut terminer sa requête ; les données archivées restent liées au capteur physique et ne sont pas réécrites comme des mesures Mi Flora.

## Activer la récupération pendant les synchronisations

Pour enregistrer avec l’option de synchronisation cochée, il faut renseigner l’adresse et le jeton, ajouter une mesure au moins et confirmer l’identité physique de chaque capteur. Gruterra vérifie localement les doublons et la priorité des Mi Flora déjà enregistrés en Bluetooth. Si le contrôle échoue, l’enregistrement est refusé et les réglages précédents restent en vigueur. Vous pouvez décocher l’option pour enregistrer une préparation incomplète.

Ces contrôles ne testent pas la validité du jeton sur le réseau : utilisez l’aperçu pour vérifier l’accès réel. L’enregistrement ne déclenche ni requête Home Assistant ni collecte.

## Disponibilité et ancienneté dans le tableau

Le tableau distingue la disponibilité (disponible, indisponible, inconnu ou conflit), l’ancienneté de la valeur et le type d’état. Un zéro reste une valeur numérique ; un tiret n’est pas interprété comme zéro. Une mise à jour des seuls attributs ne rajeunit pas la valeur. Une date future ou une valeur d’ancienneté non confirmée est signalée.

Pendant une récupération, les filtres sont temporairement verrouillés pour que le titre et le graphique restent cohérents. Ils redeviennent accessibles après réussite ou échec. Fermer la fenêtre annule son rappel d’interface ; une requête déjà lancée peut finir son enregistrement dans l’archive séparée.

## Performances des archives

Gruterra ajoute des index de lecture lors du prochain archivage Home Assistant réussi. Ils accélèrent les recherches par capteur, quantité et date sans supprimer ni recalculer les états. L’ouverture d’un graphique reste en lecture seule et fonctionne aussi avant cette mise à niveau. Les index sont ajoutés dans la transaction d’archivage : en cas d’échec, l’opération est annulée.

Essai local sur une archive entièrement fictive de 6 000 états, avec 2 000 états affichés : médiane de trois lectures de 5.9699 s avant indexation et 0.0287 s après, résultats identiques. Ce résultat ne garantit pas les mêmes temps sur une autre installation. L’archive réelle n’a pas été modifiée par cette mesure.

La limite d’affichage est aussi appliquée avant le décodage des contenus sur l’ensemble des capteurs sélectionnés. Essai avec vingt capteurs fictifs, 20 000 états et 2 000 affichés : 0.3541 s avant cette optimisation, 0.0421 s après, médianes de trois essais et résultats identiques. Les archives restent complètes ; cette optimisation réduit uniquement le travail nécessaire à l’affichage.

## Erreur de lecture et nombreux capteurs

Si la lecture échoue après un changement de filtre, Gruterra retire l’ancien affichage et montre un message d’erreur. Cela ne supprime aucune donnée de l’archive. Le message reste visible après redimensionnement ; réessayez l’actualisation une fois la cause corrigée.

Quand de nombreux capteurs sont affichés, la légende se répartit en colonnes et la hauteur du graphique augmente pour préserver son tracé. Le défilement de la fenêtre permet de le consulter. En revenant à un seul capteur, le graphique reprend sa hauteur habituelle.

## Récupération depuis une sous-fenêtre

À la fin d’une récupération, la synthèse d’accueil et les autres vues ouvertes sont prévenues, même si la fenêtre de départ est fermée. Fermer cette fenêtre ne retire pas les états déjà archivés et ne relance aucune requête. Le résultat d’une opération encore en cours reste suivi localement jusqu’à sa fin tant que Gruterra reste ouvert. Un aperçu fermé, qui n’enregistre rien, n’a plus de rappel d’interface actif.

La fenêtre qui a lancé la récupération conserve son récapitulatif, notamment lorsqu’il reste une période à récupérer.
