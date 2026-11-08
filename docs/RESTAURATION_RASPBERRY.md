# Vérifier la récupération des bases du Raspberry

Le contrôle `python3 ~/botaneo/collector/check_backup_restore.py` utilise les dernières sauvegardes quotidiennes capteurs et météo. Il travaille uniquement sur des copies temporaires, supprimées en fin de contrôle. Il ne remplace aucune base active et ne déclenche aucune collecte.

Il vérifie les empreintes, l’intégrité SQLite, les nombres de lignes, la lecture par l’interface actuelle et la possibilité d’écrire une transaction puis de l’annuler. Il affiche uniquement un résultat technique et des nombres de lignes, sans relevés détaillés ni identifiants d’accès. Un résultat en erreur nécessite une investigation ; ne pas écraser la base active pour essayer.

Contrôle réel réussi le 17 octobre 2026 sur les deux sauvegardes du jour : 184 mesures ponctuelles, 805 historiques capteurs, 723 observations météo.

Il s’agit d’un essai de récupération des données, pas d’une restauration complète du Raspberry. Les sauvegardes ne contiennent pas les données arrivées après leur création. La configuration privée et les accès doivent être récupérés séparément ; ne jamais les publier dans Git. Une restauration réelle doit conserver une copie des bases actives, interrompre les services qui écrivent, vérifier les fichiers récupérés puis contrôler le redémarrage et la synchronisation. Aucune restauration réelle n’a été effectuée lors de cet essai.


## État vérifié le 28 octobre 2026

Le contrôle a de nouveau réussi sur les copies temporaires du 28 octobre : lecture par le code existant et essai d’écriture annulée pour les bases capteurs et météo. Il ne prouve pas qu’une carte SD complète puisse redémarrer. Les archives chiffrées distantes et leurs copies reçues par courriel ont été vérifiées séparément ; les deux premières archives distantes ont aussi été lues sur le PC avec la phrase de sauvegarde.

## Préparer un futur essai sur carte vierge

1. Disposer d’une carte microSD suffisante, d’un système Raspberry compatible, des archives chiffrées des bases et du programme, et de la phrase de sauvegarde conservée séparément. Vérifier l’accès à la boîte dédiée ou au stockage distant avant de commencer.
2. Identifier les services du Raspberry actuel et prévoir l’interruption. Faire un arrêt propre, puis mettre la carte d’origine à l’abri sans l’effacer. Si un second Raspberry est disponible, vérifier avant de le connecter qu’il ne démarrera pas un collecteur concurrent ou une synchronisation automatique vers les mêmes données.
3. Vérifier et déchiffrer les archives dans un dossier privé de test ; ne jamais extraire dans un dossier existant contenant des données à conserver. Contrôler l’intégrité des deux bases et les dates. Le contrôle d’archive de Gruterra est une vérification temporaire, pas un outil de restauration complète.
4. Sur la carte d’essai seulement, préparer les chemins et dépendances du programme, les services nécessaires, le réseau et les permissions, sans lancer de collecte ni de transfert avant contrôle. Les configurations privées peuvent contenir des données sensibles : ne pas les publier ni les partager.
5. Les secrets chiffrés avec systemd sur l’ancien Raspberry dépendent de sa clé système : les fichiers *.cred copiés ne garantissent pas leur utilisation sur la nouvelle installation. Prévoir de saisir à nouveau les accès FTPS et e-mail ainsi que la phrase d’archive, sans les mettre en clair dans des journaux. L’accès SSH et les paramètres matériels sont également à revérifier.
6. Avant toute activation, comparer les dates, le contenu et l’état des services sur la carte d’essai, puis valider les accès avec des données fictives. Définir les étapes exactes de réassociation et de reprise ; aucune procédure de migration automatique n’est encore validée.
7. Pour revenir à l’installation habituelle, arrêter proprement le Pi d’essai et remettre la carte d’origine. Vérifier les services et la reprise des collectes. Une interruption peut créer des trous ; l’historique des capteurs ne garantit pas de tout récupérer.

Ne pas exécuter de restauration sur l’installation réelle sans confirmer la source, la destination et les fichiers à remplacer. L’essai complet sur carte vierge reste à réaliser.
