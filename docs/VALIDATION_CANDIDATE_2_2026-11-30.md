# Campagne candidate 2 — 30 novembre 2026

156 modules de tests couverts en processus isolés ; 854 exécutions de tests dans les résultats retenus, aucun module en échec. Les modules concernés par les derniers correctifs ont été relancés. Ces chiffres ne sont pas une exécution unique de `unittest discover` dans un seul processus.

Les tests ont utilisé un environnement neuf de dépendances pour les campagnes étendues (Pillow 13, bleak 3.1, cryptography 50.0.2 notamment). Les parcours complets ont exercé les lanceurs, la démo, les six vues et les changements de thème, le redémarrage anglais et la conservation d'un ajout fictif, sans connexion réseau observée.

L'installateur réel a réussi dans un dossier court avec espaces et depuis un autre répertoire. Dans le chemin long initial, pip échouait sur des métadonnées WinRT ; le correctif refuse désormais ce cas avec une explication avant pip. Ce plafond de 120 unités UTF-16 est une politique préventive de l'installateur, pas la limite universelle de Windows. Le banc de tests isole donc la détection Python du contrôle de chemin lorsque son propre dossier temporaire est artificiellement long.

Le premier essai de migration fictive depuis la 0.1.7 a conservé base et fichiers privés. Le test de premier démarrage après migration a révélé une dépendance inutile au schéma réel pour créer la démo ; sa création utilise désormais le schéma fictif intégré et un remplacement atomique. Les essais de création échouée préservent la démo antérieure et ne laissent pas de base partielle.

Les six échecs initiaux de la campagne étendue provenaient du banc de tests : variable globale de configuration remplaçant celle de fixtures de sauvegarde et absence du fichier d'exemple normalement préparé par le lanceur. Ces contextes ont été corrigés. Le test de comparaison de fenêtres utilisait aussi un interdit global de lecture de base, incompatible avec la politique de qualité ; il utilise désormais une connexion SQLite en mémoire fermée à la fin de la fixture. La protection des données réelles n'est pas retirée.

Ce n'est pas un test de VM Windows vierge sans Python, ni une migration de l'installation personnelle. Aucun arrosage ni test matériel n'est déclenché. Les journaux détaillés sont conservés hors du paquet public ; la documentation du paquet explique ces limites.

Dernier contrôle complémentaire : 15 tests du diagnostic exécutés, dont un ignoré selon la plateforme ; aucun échec. Trois cas supplémentaires simulent la compatibilité des liens Windows avec Python 3.10/3.11. Les parcours complets précédents portaient sur l’archive avant ce dernier correctif limité au diagnostic.
