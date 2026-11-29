# Gruterra

> **Candidate de test 0.1.9-dev disponible :** [candidate 1 du 29 novembre](https://github.com/Botaneo-project/gruterra/releases/tag/v0.1.9-dev-candidate.1). Installation dans un dossier séparé, sans mise à jour automatique. La préversion 0.1.8 ci-dessous reste le téléchargement de référence.

## Télécharger la préversion publiée

- [Archive ZIP 0.1.8-dev du 8 novembre 2026](https://github.com/Botaneo-project/gruterra/releases/download/v0.1.8-dev/gruterra-0.1.8-dev-preview.zip)
- [Notes et limites de cette préversion](https://github.com/Botaneo-project/gruterra/releases/tag/v0.1.8-dev)
- [État des versions et des intégrations](docs/STATUT_PUBLIC.md)

La 0.1.8-dev est une préversion pour une installation de test séparée ; elle n'est pas proposée par la mise à jour automatique. Extraire le ZIP puis utiliser `Installer_Gruterra.bat` et `Lancer_Demo.bat`.

L'[installateur Windows 0.1.7-dev](https://github.com/Botaneo-project/gruterra/releases/download/v0.1.7-dev/Gruterra-Setup-0.1.7-dev-candidate.exe) reste disponible pour l'ancienne version : ce n'est pas un installateur 0.1.8. Les fichiers sources de cette branche, les téléchargements et les développements locaux peuvent différer.

**Raspberry Pi : validation du parcours complet en cours. Zigbee : essais complémentaires nécessaires. ESP32 : collecte et aller-retour validés sur le prototype ; raccordement au stockage applicatif en cours.** Les corrections locales postérieures au 8 novembre ne sont pas incluses automatiquement dans le ZIP publié. Le partage communautaire reste désactivé.

English entry point: [README_EN.md](README_EN.md) · Demo guide: [GUIDE_DEMO_EN.md](GUIDE_DEMO_EN.md)


Gruterra est une application locale de suivi des plantes. Elle aide à centraliser les plantes, les mesures Mi Flora, l’historique, les arrosages, les rappels, la météo locale et les premières analyses de cycles d’arrosage.

Le projet est né d’un besoin simple : ne pas seulement afficher des mesures, mais comprendre ce qui se passe pour une plante au fil du temps. Par exemple : est-ce qu’un arrosage a réellement fait monter l’humidité dans la zone du capteur ? Combien de temps faut-il pour revenir au niveau de départ ? Est-ce qu’une journée lumineuse vient d’une vraie exposition ou seulement d’un pic ponctuel ?

> Nom officiel du projet : **Gruterra**. Certains fichiers, variables d’environnement, services Raspberry et chemins conservent encore le nom technique historique `botaneo` pour préserver la compatibilité avec les installations existantes.

## Tester rapidement sans matériel

Le plus simple pour découvrir Gruterra est le mode démonstration. Il ne demande ni capteur Mi Flora, ni Raspberry Pi, ni compte Netatmo, ni base personnelle.

```text
1. Télécharger et extraire Gruterra.
2. Double-cliquer sur Installer_Gruterra.bat.
3. Double-cliquer sur `Lancer_Demo.bat` (éviter le double-clic sur le fichier Python sur un PC neuf).
```

Le guide détaillé est ici : [GUIDE_DEMO.md](GUIDE_DEMO.md). Pour installer depuis une archive ZIP de release, voir [GUIDE_INSTALLATION.md](GUIDE_INSTALLATION.md).

## Démo ou utilisation réelle ?

- `Lancer_Demo.bat` ouvre Gruterra avec des plantes et mesures fictives. C’est le meilleur choix pour découvrir le projet sans matériel.
- `Lancer_Gruterra.bat` ouvre Gruterra pour une utilisation réelle, avec une base locale vide au départ. Vos futures données restent sur votre machine.

Les deux lanceurs `.bat` sont à la racine du dossier Gruterra et utilisent des chemins relatifs au dossier décompressé. Ils relancent automatiquement `Installer_Gruterra.bat` si l’environnement local `.venv` manque. Le double-clic sur les fichiers `.py` dépend de l’association Python de Windows et peut ne rien afficher sur un PC vierge ; les `.bat` sont les lanceurs recommandés.

## Aperçu de la démo

Les captures ci-dessous utilisent uniquement les données fictives du mode démo.

### Accueil

![Accueil Gruterra en mode démo](docs/screenshots/accueil-demo.png)

### Historique des mesures

![Historique des mesures démo](docs/screenshots/historique-demo.png)

### Comparaison des cycles d’arrosage

![Cycles d’arrosage démo](docs/screenshots/cycles-arrosage-demo.png)

## Ce que Gruterra sait déjà faire

- Suivre des plantes avec ou sans capteur actif.
- Associer un capteur Mi Flora à une plante.
- Lire les mesures Mi Flora : humidité du sol, température, luminosité, conductivité, batterie.
- Importer l’historique interne Mi Flora sans effacer les données du capteur.
- Afficher un historique graphique avec qualité des données, repères d’arrosage et sélection de journée.
- Enregistrer des arrosages manuels, des rappels et des observations.
- Analyser les cycles d’arrosage : humidité avant, pic, 24 h, 48 h, retour au niveau de départ et qualité des mesures.
- Distinguer les sorties balcon / retours intérieur pour contextualiser la lumière.
- Afficher les besoins de base d’une plante depuis une mini base locale.
- Afficher Netatmo privé/public et une synthèse météo locale quand la configuration existe.
- Synchroniser avec un Raspberry Pi optionnel pour récupérer les mesures plus régulièrement.
- Préparer une vérification de mise à jour GitHub non destructive.

## État du projet

Gruterra est en développement actif. L’application fonctionne déjà en local pour un usage personnel, mais l’installation pour d’autres utilisateurs est encore en cours de stabilisation.

Priorités actuelles :

- améliorer la lisibilité de l’historique et des cycles d’arrosage ;
- renforcer le mode démo pour tester le projet sans matériel ;
- préparer une mise à jour guidée sans risque pour les données personnelles ;
- documenter plus clairement l’installation Raspberry Pi ;
- garder les secrets, bases réelles et configurations privées hors du dépôt.

La roadmap courte est dans [ROADMAP.md](ROADMAP.md). Le fichier [TODO.md](TODO.md) garde l’historique détaillé du développement.

## Données personnelles et sécurité

Gruterra est pensé pour fonctionner localement. Les fichiers personnels suivants ne doivent pas être publiés :

- base SQLite réelle ;
- dossier `_config/` ;
- tokens Netatmo, Météo-France ou e-mail ;
- favoris locaux ;
- sauvegardes ;
- caches runtime et données collectées.

Le dépôt fournit seulement des fichiers d’exemple anonymes.

## Audit local avant envoi GitHub

Une commande permet de lancer les contrôles principaux sans capteur :

```powershell
cd <dossier Gruterra décompressé>
py audit_botaneo.py
```

Elle exécute les tests automatisés, la vérification avant GitHub, un contrôle du diff Git et affiche les fichiers encore modifiés à relire avant commit. La couverture détaillée est décrite dans [tests/README.md](tests/README.md).

## Fonctionnalités principales

- Interface graphique Tkinter.
- Interface console.
- Suivi de plantes avec ou sans capteur actif.
- Association d’un capteur Mi Flora à une plante.
- Lecture Bluetooth Mi Flora avec plusieurs tentatives de scan.
- Enregistrement des mesures dans SQLite.
- Historique des mesures avec vue graphique.
- Mini base de plantes avec autocomplétion.
- Besoins de base par plante : lumière, arrosage, sol, température.
- Arrosage manuel et rappel programmable.
- Centre d’alertes local : batterie, rappels, données anciennes, météo proche.
- Intégration Netatmo privée et publique.
- Synthèse météo locale à partir des meilleures données disponibles.
- Prévision locale à environ +2 h.
- Mode sombre et options d’affichage.
- Fenêtre `À propos` avec version locale, chemins utiles, état Raspberry et rappel sécurité.
- Sauvegarde locale du projet vers un ou plusieurs disques.

## Installation

Gruterra nécessite Python 3.10 ou plus récent. Le développement actuel est testé avec des versions récentes de Python, notamment Python 3.14.

Installer les dépendances sans PowerShell : double-cliquer sur `Installer_Gruterra.bat`. Le script installe Python automatiquement s’il est absent, puis vérifie pip, les dépendances et les imports essentiels avant d’annoncer la réussite.

Méthode manuelle :

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Si le lanceur `py` n’est pas disponible, Gruterra cherche aussi `python`. Si Python est introuvable, `Installer_Gruterra.bat` tente maintenant d’installer Python automatiquement depuis python.org avant de reprendre l’installation.

Tkinter et SQLite sont fournis avec une installation Python Windows standard.

## Lancement

Interface graphique :

```powershell
.\.venv\Scripts\python.exe Lancer_Gruterra.py
```

Interface console :

```powershell
.\.venv\Scripts\python.exe _app\app.py
```

Pour un raccourci Windows, pointer vers `Lancer_Gruterra.bat` ou `Lancer_Demo.bat` à la racine du dossier Gruterra.

## Langue et traduction

Gruterra est pour l'instant un projet principalement francophone. L'interface, les analyses métier et une partie importante de la documentation sont d'abord rédigées en français.

L'anglais est accueilli pour GitHub, Reddit et Discord. La traduction de l'application est maintenant engagée dans les écrans principaux : les boutons, sections courantes, paramètres et messages essentiels passent progressivement par le sélecteur de langue français / anglais. Certains textes longs, journaux techniques et messages de diagnostic peuvent encore rester en français pendant la stabilisation.

## Mode démo

Le mode démo permet de tester l’interface sans capteur Mi Flora, sans compte Netatmo et sans base personnelle. Il crée une base SQLite fictive dans `_app/data/demo/plantes_demo.db`, avec quelques plantes, mesures, arrosages et observations d’exemple.

```powershell
py Lancer_Demo.py
```

La base démo est recréable avec :

```powershell
py _app\creer_base_demo.py
```

Cette base reste locale et n’est pas publiée dans Git. Les données sont volontairement fictives.

## Structure principale

```text
Gruterra/
├── README.md
├── TODO.md
├── requirements.txt
├── Installer_Gruterra.bat
├── Lancer_Demo.py
├── Lancer_Gruterra.py
├── backup_botaneo.py
├── botaneo.local.example.json
├── netatmo_config.example.json
└── _app/
    ├── interface.py
    ├── app.py
    ├── database.py
    ├── creer_base_demo.py
    ├── lancer_demo.py
    ├── mini_base_plantes.py
    ├── previsions_meteo.py
    ├── meteo_cache.py
    ├── sync_miflora.py
    ├── vue_historique.py
    ├── capteurs/
    ├── services/              # logique testable extraite de l'interface
    ├── ui/
    └── assets/
```

## Vérification avant envoi GitHub

Avant de faire un commit ou un push, lancer :

```powershell
cd <dossier Gruterra décompressé>
py verifier_avant_github.py
```

Le script affiche les fichiers qui vont partir, bloque si un fichier sensible est suivi ou non ignoré, cherche des mots-clés de secrets dans les fichiers versionnés et vérifie que les fichiers Python compilent.


### Alertes e-mail SMTP local

Gruterra prépare une future option d’alertes e-mail via SMTP sécurisé local. Les paramètres réels doivent rester dans `_config/email.local.json`, ignoré par Git. Le dépôt contient seulement `email.local.example.json`, avec des valeurs fictives. Par défaut, le mode prévu est `preview` : Gruterra prépare le message sans l’envoyer. L’envoi réel ne devra être activé qu’après validation du destinataire, des plantes concernées et des règles d’alerte.

## Configuration locale

Les fichiers privés ne doivent pas être publiés.

Créer localement un dossier `_config` à côté de `_app`, puis y placer les fichiers nécessaires.

Exemple Netatmo privé :

```text
_config/netatmo_config.json
```

Un modèle publiable est fourni :

```text
netatmo_config.example.json
```

Exemple de configuration locale générale :

```text
_config/botaneo.local.json
```

Un modèle publiable est fourni :

```text
botaneo.local.example.json
```

## Base de données

La base active est locale :

```text
_app/plantes.db
```

Elle contient les plantes, capteurs, mesures, arrosages, rappels et besoins de base. Cette base réelle ne doit pas être publiée sur GitHub.

Si une base d’exemple est nécessaire plus tard, elle devra être générée séparément, sans données personnelles, sans tokens et sans historique réel.

## Mi Flora

Le module principal est :

```text
_app/capteurs/miflora.py
```

Comportement actuel :

- recherche du capteur par adresse Bluetooth ;
- plusieurs tentatives de scan pour réveiller le capteur ;
- lecture batterie et firmware quand disponibles ;
- demande de mesure via la caractéristique Mi Flora ;
- lecture température, humidité du sol, luminosité et conductivité.

Il faut éviter de modifier cette partie sans test réel avec le capteur.

## Netatmo et météo

Pour configurer une station ou un compte Netatmo, consultez [GUIDE_NETATMO.md](GUIDE_NETATMO.md).

Le module Netatmo est :

```text
_app/capteurs/netatmo.py
```

Les tokens Netatmo doivent rester dans `_config/netatmo_config.json`.

Gruterra peut afficher :

- les équipements Netatmo privés ;
- les stations publiques proches ;
- les stations favorites ;
- pluie, vent, rafales, température, humidité, pression ;
- une synthèse locale choisissant la meilleure source disponible ;
- une prévision locale à environ +2 h.

## Sauvegardes

Le script :

```text
backup_botaneo.py
```

crée une archive ZIP du projet local sur les disques configurés dans le script. Les sauvegardes restent locales et ne doivent pas être publiées.

## Fichiers exclus de GitHub

Le fichier `.gitignore` exclut notamment :

- `_config/` ;
- `_security_backups/` ;
- `_historique/` ;
- `_app/data/` ;
- les bases SQLite réelles ;
- les caches Python ;
- les fichiers `.bak`, `.tmp`, `.lock` ;
- les archives ZIP ;
- les scripts locaux de diagnostic, migration et test ponctuel.

## Sauvegarde utilisateur

Gruterra distingue deux usages :

- **Exporter mes données** : export destiné au partage, au diagnostic ou à l'analyse, sans configuration privée volontaire.
- **Sauvegarde complète privée** : archive de récupération après formatage ou changement de PC, pouvant contenir `plantes.db`, `_config/`, les données runtime, historiques, paramètres et secrets nécessaires à la restauration.

Une sauvegarde complète privée peut contenir des tokens ou identifiants techniques. Elle doit rester locale, ne jamais être partagée et ne jamais être publiée sur GitHub. Les dossiers `_user_backups/`, `_config/`, `_security_backups/`, `_historique/` et `_app/data/` sont exclus ou bloqués par les garde-fous GitHub.

Les boutons `Exporter mes données` et `Sauvegarde complète privée` sont disponibles depuis `Base & synthèses`. La restauration automatique complète n’est pas encore exposée dans l’interface ; elle devra créer une sauvegarde de l’état existant avant toute restauration.

## Mise à jour assistée

Gruterra dispose maintenant d'un assistant de mise à jour prudent. Il vérifie les informations publiées par GitHub, peut simuler une mise à jour, prépare une sauvegarde locale et ne remplace les fichiers programme qu'après validation explicite.

Le module `_app/botaneo_update.py` applique les garde-fous :

- protéger la base `plantes.db` ;
- préserver `_config/`, `_security_backups/`, `_historique/` et `_app/data/` ;
- distinguer le programme remplaçable des données utilisateur ;
- bloquer le diagnostic si la séparation programme / données est absente ou incomplète ;
- éviter d’afficher les noms détaillés des fichiers secrets.

La fenêtre `À propos` affiche l’état de cette préparation, permet de copier un diagnostic JSON et propose un bouton `Vérifier les mises à jour`. Cette vérification lit seulement le manifeste GitHub quand il est accessible, puis affiche le résultat ; elle ne télécharge rien, n’écrit aucun fichier et n’autorise pas l’application automatique. Le même diagnostic peut être lancé depuis PowerShell avec :

```powershell
py update_gruterra.py
```

Quand une release officielle fournit une archive et une empreinte SHA256 dans `version_manifest.json`, le même assistant peut simuler puis appliquer la mise à jour :

```powershell
py update_gruterra.py --prepare
py update_gruterra.py --dry-run
py update_gruterra.py --apply
```

Le mode `--apply` reste volontairement strict : il refuse toute mise à jour sans `mise_a_jour_automatique=true`, sans `archive_url`, sans SHA256 valide ou si les protections locales sont bloquantes. Avant de remplacer les fichiers programme, il crée une archive de sauvegarde dans `_security_backups/` et préserve les données personnelles (`plantes.db`, `_config/`, `_historique/`, `_app/data/`, `.env` Discord et dépôt Git local).

La comparaison de version lit maintenant le manifeste public `version_manifest.json` publié sur GitHub, avec version, notes et lien informatif. Si GitHub n’est pas joignable, Gruterra peut retomber sur un manifeste local. Tant qu’aucune archive officielle et aucun SHA256 ne sont publiés, l’assistant reste en vérification ou simulation refusée.

Toute mise à jour réelle reste précédée d'une sauvegarde locale et d'une validation explicite. Le bouton de l'application sert à guider l'utilisateur ; il n'installe rien en arrière-plan sans action de sa part.

## Analyse des cycles d’arrosage

Gruterra analyse les cycles d’arrosage sans conclure pour toute la motte : le Mi Flora mesure seulement sa zone. L’analyse compare l’humidité avant arrosage, le pic, la fin de cycle, la hausse après arrosage, l’écart final par rapport au départ, la baisse après pic, la vitesse observée et la qualité des mesures disponibles.

## Maintenance

- Sauvegarder la base avant toute migration.
- Ne pas exposer les tokens Netatmo, Météo-France ou e-mail.
- Garder les fichiers `.example.json` anonymes.
- Tester la lecture Bluetooth après toute modification Mi Flora.
- Garder Netatmo indépendant de Mi Flora : une erreur météo ne doit pas bloquer le capteur.

## Licence

Le dépôt est public ; aucune licence n’y est encore définie. Le choix d’une licence adaptée au partage souhaité reste à décider explicitement.


## Raspberry Pi : collecte et synchronisation

Le Raspberry demande une collecte Mi Flora quatre fois par jour, à 06 h, 12 h, 18 h et 23 h, et conserve les mesures localement. Son interface mobile permet de demander une lecture immédiate. Le PC reste actuellement le centre de consultation ; le remplacement du PC par un serveur Raspberry et les collecteurs ESP32 sont des évolutions futures.

Gruterra récupère les mesures à chaque ouverture, puis toutes les quinze minutes par défaut tant que l’application est ouverte. Cet intervalle est réglable et ne déclenche pas une nouvelle lecture Bluetooth. Le mode déplacement suspend les transferts. Aucun service Windows permanent n’est nécessaire.

La réception est confirmée après enregistrement dans la base PC. Les reprises évitent les doublons ; les données sans date fiable restent archivées. Quand Gruterra indique des mesures rapatriées depuis le Raspberry, cela signifie qu'elles sont nouvelles pour le PC : elles peuvent avoir été collectées pendant que l'application était fermée. Pour une synchronisation manuelle, le PC récupère d'abord les données Raspberry puis peut tenter une lecture Bluetooth locale de secours. Les collectes régulières restent confiées au Raspberry.

La lecture historique Mi Flora côté PC fonctionne sans effacement. Elle peut lire en plusieurs passes pour contourner les coupures BLE de Windows, accepte les lectures partielles valides, et signale clairement les entrées que le capteur annonce mais qui n’ont pas encore été récupérées.

Après une récupération réussie, le PC copie la dernière sauvegarde quotidienne disponible du Pi et vérifie sa taille, son empreinte et son intégrité SQLite. Un échec de copie est signalé sans annuler les mesures reçues ; la prochaine synchronisation réessaie. Les copies restent dans `_security_backups/raspberry_daily/`, sans remplacer la base active.

La configuration privée est dans `_config/raspberry.local.json`. La clé SSH reste sur le PC ; l’identité du Raspberry est vérifiée. Le suivi est conservé dans `_app/data/raspberry_sync_suivi.sqlite3`. La connexion locale doit être disponible ; aucun port Internet n’est requis pour ce fonctionnement.

Les scripts Raspberry sont dans `raspberry/`. Une base d’installation et de mise à jour est disponible dans `raspberry/install/`, sans secrets ni configuration privée. Voir [la fiche Raspberry](RASPBERRY.md) pour les limites et les vérifications. Relancer Gruterra après une mise à jour pour charger les nouveaux modules.


## Dépôt GitHub

Le dépôt public/privé attendu pour Gruterra est `https://github.com/Botaneo-project/gruterra`. L’ancien dépôt `Botaneo-project/botaneo` peut continuer à rediriger côté GitHub après renommage, mais les liens de documentation et les scripts d’installation pointent désormais vers `gruterra`.

## Compatibilité technique avec l’ancien nom Botaneo

Le nom officiel du projet est désormais **Gruterra**. Pour éviter de casser les installations existantes, certains éléments techniques conservent temporairement le nom historique `botaneo` : noms de fichiers Python, variables d’environnement `BOTANEO_*`, fichier local `_config/botaneo.local.json`, scripts d’audit, services Raspberry `botaneo-*` et chemin Raspberry `~/botaneo`. Ces noms sont gardés volontairement pour la compatibilité et pourront être migrés plus tard avec une procédure dédiée.
### Parcours de mise à jour dans les paramètres

Cliquez sur **Vérifier les mises à jour**. Si Gruterra est à jour, aucune installation n’est proposée. Sinon, **Préparer la mise à jour** vérifie le paquet officiel, son SHA-256 et les protections locales, puis crée une sauvegarde du programme sans remplacer de fichiers. **Appliquer la mise à jour** devient disponible après une préparation réussie. Les contrôles sont répétés avant remplacement ; les données privées restent préservées et le redémarrage est proposé après succès. Une nouvelle vérification réinitialise la préparation.

### Source du contrôle et redémarrage

Le diagnostic indique si la version a été vérifiée sur GitHub ou si seules les informations locales sont disponibles. En cas de repli local après un échec réseau, aucune installation n’est proposée ; relancez la vérification avec une connexion disponible. Après une mise à jour réussie, Gruterra ferme sa fenêtre et un auxiliaire attend la fin effective de l’ancienne instance avant de relancer le même mode, démo ou réel. Si l’ancienne instance ne se termine pas dans le délai de sécurité, aucune seconde instance n’est lancée ; le diagnostic est conservé dans `update_restart.log` du dossier de configuration local.

### Lisibilité de la météo locale

La synthèse météo est placée sur l’accueil juste après le centre d’alertes, indépendamment de la position des détails Netatmo. Sans station, un bloc de prévision (ou son état indisponible) reste visible. L’actualisation météo rafraîchit également les alertes. La synthèse affiche la source et la date du relevé sous chaque indicateur. Les tuiles passent de quatre à deux ou une colonne selon la largeur disponible. Une date absente reste explicitement inconnue ; la date de consultation ne remplace pas celle du relevé. Les messages sont disponibles en français et en anglais.

### Contributions locales — préparation

Une information facultative sur les futures contributions est disponible au premier lancement et dans les paramètres. Aucun envoi n’est activé. Une clé privée durable peut être préparée et sauvegardée explicitement ; sa restauration ne remplace pas une autre identité existante. La clé locale est incluse dans les sauvegardes complètes privées et exclue des exports partageables. En mode démo, aucune identité réelle n’est créée et les données fictives restent exclues du partage. La réception web et les règles de conservation/retrait restent à définir avant activation.


Les nouvelles identités de contribution préparées sur main utilisent Ed25519. La sauvegarde séparée de la clé est chiffrée par mot de passe ; sa restauration vérifie l’identité. Les anciennes clés restent conservées en attendant une migration explicite. Le fichier local de fonctionnement et les ZIP complets restent privés, ces ZIP ne sont pas chiffrés. Aucun partage réseau n’est activé.


### Centre d’alertes

Le code actuel distingue les données non vérifiées des mesures récentes, donnent priorité aux alertes importantes et permettent de déplier la liste complète. Les prévisions expirées ne sont plus utilisées comme météo à venir. Voir le [guide du centre d’alertes](docs/HISTORIQUE_ECLAIRAGE_INTERFACE.md#centre-alertes). Ces changements ne constituent pas encore une nouvelle version téléchargeable.


### Récupération d’une mise à jour interrompue

Le mécanisme actuel conserve un journal et une sauvegarde vérifiée. Les nouveaux lanceurs peuvent restaurer le programme précédent avant ouverture après un arrêt forcé, ou bloquer le lancement si la récupération est impossible. Voir le [guide de récupération](docs/RECUPERATION_MISE_A_JOUR.md). Les essais sur processus arrêtés ne constituent pas une validation de coupure électrique matérielle ; vérifier le contenu de la version téléchargée avant de s’appuyer sur ces fonctions.

## Guides du développement local

[Ajouter un capteur](docs/AJOUT_CAPTEUR_BLUETOOTH.md) · [Journal photo](docs/JOURNAL_PHOTO.md) · [Assistance](docs/SUPPORT_UTILISATEUR.md) · [Diagnostic local et limites](docs/DIAGNOSTIC_SUPPORT_PLAN.md). Ces guides décrivent le développement local ; toutes les fonctions ne sont pas encore dans le téléchargement publié.
