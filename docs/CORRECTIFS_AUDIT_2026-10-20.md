# Suites de l’audit — 20 octobre 2026

Correctifs réunis avec les changements récents et installés sur le PC et le
Raspberry le 20/10/2026, après essais en copie isolée. Des sauvegardes privées
cohérentes ont été vérifiées ; aucune restauration sur les bases actives n’a été faite.
L’audit ne confirmait aucune vulnérabilité exploitable ; ces corrections portent
sur la fiabilité et l’isolation.

## Sauvegarde

- La base transmise par l’application (`database.DB_PATH`) est prioritaire.
  Sans paramètre explicite : `BOTANEO_DB_PATH`, puis `_app/plantes.db`.
- La copie de cette base figure dans le ZIP sous `_app/plantes.db`, même si la
  source utilise un autre nom ou se trouve hors du dossier d’installation.
  Le manifeste indique ce chemin d’archive, sans révéler le chemin absolu source.
- Chaque base SQLite est sauvegardée par l’API SQLite backup et contrôlée par
  `integrity_check`. Les écritures validées du WAL sont comprises ; les journaux
  actifs ne sont pas copiés comme des fichiers ordinaires. Limite de 30 secondes
  par instantané pour éviter une attente indéfinie.
- Une base active absente ou illisible interrompt la création. Le fichier final
  n’apparaît qu’après fermeture complète et synchronisation du ZIP.
- Les dossiers de configuration et de données personnalisés sont pris en compte.
  Les anciennes archives utilisateur et les sous-dossiers de configuration ne
  sont pas entraînés dans l’export de données.
- Les instantanés de plusieurs bases sont cohérents individuellement, sans
  garantir une transaction commune entre toutes les bases et fichiers.

Le ZIP complet reste **privé et non chiffré**. L’export de données ne constitue pas
une promesse d’anonymisation. Aucun outil de restauration automatique n’est ajouté.
L’ancien script indépendant `backup_botaneo.py` n’est pas remplacé par ce travail.

## Démonstration

`botaneo_config.DATA_DIR` centralise le dossier de données. En démonstration,
données, réglages, caches météo et verrou utilisent `_app/data/demo/` ; les
surcharges de configuration et de données de l’installation réelle sont ignorées.
Les fenêtres Home Assistant utilisent aussi le dossier centralisé. Les protections
contre les collectes et contributions de démonstration restent nécessaires.

Les sauvegardes lancées depuis la démo prennent la base de démonstration et ses
dossiers propres. Elles ne parcourent pas les sauvegardes privées de l’installation.
Les essais existants de la démo n’ont pas été régénérés.

## Raspberry : chemin personnalisé

Les utilitaires partagent `installation_paths.py`. Une installation déployée
retrouve sa racine depuis son dossier `collector/` ; `BOTANEO_HOME` reste une
surcharge explicite. Depuis les sources, le défaut historique reste `~/botaneo`.
Les installateurs téléchargent ce module, mettent à jour les utilitaires concernés
et adaptent les services à la racine choisie avant leur activation.

Pour un chemin personnalisé, la configuration PC `raspberry.local.json` peut
contenir le champ facultatif :

```json
{"installation_home": "/srv/gruterra-pi"}
```

Cet extrait complète la configuration existante, sans la remplacer. Le champ
doit correspondre à l’installation réelle sur le Pi. En son absence, les commandes
et transferts conservent les chemins historiques. Les commandes SSH et les copies
des sauvegardes météo/capteurs utilisent cette même valeur.

Les chemins personnalisés sont absolus, sans espaces, caractères de shell,
segments `.`/`..`, doubles séparateurs ou séparateur final. Cette restriction
volontaire évite les différences de traitement entre shell, systemd et SCP/SFTP.
Aucun jeton OAuth ou appairage n’est modifié.

## Vérifications avant installation

- Tests de sauvegarde et réouverture sur données fictives, dont WAL et base externe.
- Test d’écriture de réglage de démo avec fichier témoin réel fictif inchangé.
- Tests des chemins PC/Pi et exécution locale d’un utilitaire déployé dans une
  racine fictive différente ; aucun SSH réel.
- Suite générale Windows et vérification syntaxique Python.
- Résultat du 20/10/2026 : **524 tests réussis** en 38,721 secondes, sur un bureau Windows de test invisible dans la copie
  isolée, avec dossiers temporaires dédiés. La boucle asynchrone de Windows a
  nécessité une exécution hors de la restriction initiale ; les accès matériels
  et réseau concernés par les tests sont simulés.
- La relecture a conservé le verrou historique de l’application réelle, utilisé
  par la mise à jour, même avec une configuration personnalisée. Seule la démo
  reçoit un verrou séparé ; un test couvre les deux modes.
- Vérifié sur Linux/Pi : compilation Python, syntaxe des installateurs Bash,
  simulation d’une racine personnalisée et redémarrage des services concernés.
- Sauvegarde privée réelle PC : base active incluse, intégrité SQLite et nombres
  de mesures/arrosages identiques dans une copie temporaire rouverte indépendamment.
- Démo installée : chemins isolés confirmés et réglages/caches réels inchangés.
- Une installation réelle du Pi dans une autre racine n’a pas été effectuée ; le
  cas personnalisé est couvert par simulation, sans déplacer l’installation utilisateur.
- Aucun GitHub, release, nouvelle version ou exécutable créé par ce lot.
