# Sauvegardes distantes Raspberry — préparation portable

Code et modèles de services préparés pour une future intégration. Ils ne sont pas automatiquement installés ou activés. Aucun accès ni envoi n’est activé par les exemples.

`backup_dispatch.py` lit les destinataires et serveurs dans `config/backup-dispatch.json`, créé localement à partir du modèle fourni ; le fichier exemple utilise des adresses fictives. Le mot de passe ne doit jamais figurer dans ce JSON : les trois secrets sont lus via le coffre systemd du Raspberry. `archive_secure.py` produit des archives authentifiées et chiffrées ; `notify_backup_failure.py` utilise une configuration de notification distincte, également fournie en exemple.

Prévoir et vérifier séparément le certificat FTPS, les droits du compte, la confidentialité du dossier distant, la conservation indépendante de la phrase de sauvegarde et l’espace disponible. La lecture de l’archive ne prouve pas une restauration complète. Aucune suppression automatique d’archives n’est effectuée.

## Installation existante

Attention : les installations ayant déjà une version personnalisée de `backup_dispatch.py` peuvent contenir des destinations propres et ne disposent pas nécessairement de `backup-dispatch.json`. Ne pas remplacer le programme actif par cette version générique avant de créer et de valider la configuration correspondante, sauvegarder les fichiers existants, puis tester avec des données fictives. Ce dépôt ne modifie pas les minuteries ou secrets déjà en place. Les exemples systemd utilisent par défaut `%h/botaneo` et doivent être adaptés à l’installation effective.

Le code générique et les unités ne figurent pas encore dans les scripts automatiques d’installation et de mise à jour ; ne les y ajouter qu’après validation de leur disponibilité dans la version distribuée et du parcours de configuration. Une panne du Raspberry ou du réseau peut empêcher l’envoi d’une alerte.
