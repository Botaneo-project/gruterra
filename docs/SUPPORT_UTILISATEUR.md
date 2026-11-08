# Signaler un problème Gruterra

Guide correspondant au développement local du 26/10/2026. Les fonctions visibles dépendent de la version installée.

## Informations utiles

Indiquer version exacte (À propos), Windows ou Raspberry, mode réel ou démo, action effectuée, résultat attendu, résultat observé et heure approximative. Donner les étapes les plus courtes permettant de reproduire. Une capture recadrée peut aider ; masquer noms personnels et informations privées.

## Créer le diagnostic local

Après redémarrage de la version locale incluant cette fonction : **À propos → Diagnostic de support…**. L’aperçu présente exactement les informations retenues ; « Créer le ZIP… » demande où enregistrer un nouveau fichier. Fermer ou annuler ne produit rien. Aucun fichier n’est envoyé automatiquement.

Si Gruterra ne s’ouvre pas, lancer **Diagnostic_Gruterra.exe**, ou `Diagnostic_Gruterra.bat` depuis son dossier. L’exécutable de secours contient son propre Python et Tkinter ; il ne démarre pas Gruterra. S’il est lancé ailleurs, choisir le dossier de l’installation. La version script utilise le Python de l’installation. Ne pas confondre cet outil avec une sauvegarde.

L’archive contient seulement `manifest.json` et `events.jsonl` : version, mode réel/démo, dates UTC, identifiant de session temporaire, étapes, résultats, durées disponibles, catégories d’erreur et lignes de modules autorisés. Ni message brut, variables, configuration, bases, photos, noms de plantes, adresses de capteurs, IP, clés ou jetons. Les anciens journaux d’installation et de mise à jour ne sont pas ajoutés.

L’aperçu couvre les 7 derniers jours disponibles. Les journaux locaux sont plafonnés à cinq fichiers de 2 Mio, avec rotation quotidienne ou à la taille limite et purge des fichiers de plus de 14 jours lors des écritures. Une erreur d’écriture ne doit pas bloquer Gruterra. Aucun événement disponible peut signifier que la nouvelle version n’a pas encore été lancée ou que le dossier n’est pas accessible : ce n’est pas une preuve d’absence de bug.

Reproduire le problème après le redémarrage, puis joindre le ZIP avec les étapes et l’heure approximative. L’outil ne récupère pas les événements antérieurs à son installation et ne mesure pas à lui seul un blocage prolongé. La démo conserve ses propres journaux ; le lanceur de secours accepte `--demo` et `--language en`.

Le diagnostic de mise à jour reste distinct. Pour un chemin de données personnalisé, lancer l’outil avec le même environnement `BOTANEO_DATA_DIR` que l’application ; ne pas transmettre ce chemin au support.

## « Déjà ouvert » mais aucune fenêtre

Vérifier d’abord la barre des tâches et les autres bureaux Windows. Ne pas relancer de nombreuses fois. Signaler si l’application reste invisible ou si une fenêtre est figée. La présence du fichier de verrou n’est pas à elle seule une preuve de blocage ; ne pas le supprimer pour contourner la protection.

Une instance invisible liée à des redimensionnements répétés de l’accueil a été observée et corrigée localement le 26/10. Le correctif n’est pas dans l’installateur du 24/10. Si le problème revient, conserver l’heure du lancement et contacter le mainteneur avant de fermer un processus non identifié. Une fermeture forcée peut perdre une saisie ou interrompre un traitement.

## Capteur trouvé mais non ajouté

Après recherche, sélectionner l’appareil puis vérifier le formulaire et enregistrer explicitement. En cas de synchronisation concurrente, garder la sélection puis réessayer après sa fin. Chercher aussi dans Capteurs en attente d’attribution : la disparition d’une annonce Bluetooth ne prouve pas un enregistrement.

## À ne jamais transmettre publiquement

Base réelle, sauvegarde complète, photos privées, fichiers `_config`, clés de contribution, jetons Netatmo/Home Assistant/Météo-France, en-têtes et commandes contenant ces accès. Un journal d’installation peut contenir des chemins personnels : ne pas le poster intégralement sans relecture.

Voir [le projet de diagnostic](DIAGNOSTIC_SUPPORT_PLAN.md) et [le guide d’ajout des capteurs](AJOUT_CAPTEUR_BLUETOOTH.md).

## Diagnostic : aperçu simplifié et lancement direct

Le journal est désormais initialisé aussi lors du lancement direct de interface.py, sans imposer l’installateur. Redémarrer Gruterra après ce correctif ; les anciens événements ne peuvent pas être reconstitués. La fenêtre présente une synthèse lisible (période, nombre d’événements, version) ; le JSON est conservé dans Détails techniques, replié par défaut. Créer le ZIP reste l’action principale.

Les diagnostics reçoivent un nom avec date et heure locale (secondes incluses). Un nom déjà utilisé crée une nouvelle copie suffixée, sans écraser l’ancien ZIP ; le nom réellement créé est confirmé à l’écran.

## Diagnostic Raspberry facultatif — candidat

Depuis le diagnostic de support en mode réel, « Ajouter le diagnostic Raspberry » demande une lecture SSH avec la configuration existante. Le résultat apparaît dans l'aperçu et, si l'utilisateur crée ensuite le ZIP, dans `raspberry.json`. Aucune transmission automatique. Le diagnostic PC reste utilisable si le Raspberry est absent. La démo ne se connecte jamais au Raspberry. Les données sont agrégées ; ni identifiants, journaux bruts, adresses réseau, relevés individuels, configuration ou bases ne sont exportés. Relire avant partage. Le nombre de sauvegardes et l'absence d'erreur courante ne garantissent ni leur intégrité ni l'absence de panne passée.
