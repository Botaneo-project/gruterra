# Contrôles avant archive Gruterra

## Résultat confirmé en VM — 30/10/2026

L’utilisateur a testé `Gruterra-Setup-0.1.8-dev-preview.exe` sur une VM Hyper-V Windows installée depuis une image Microsoft en anglais, sans Python préinstallé ni mises à jour supplémentaires déclarées. Il a observé l’étape d’installation de Python et confirme que l’installation s’est terminée et que la démo s’ouvre. Une capture montre la Crassula démo et son historique. Quelques différences de rendu graphique restent à examiner ; les pilotes et la version exacte de Windows ne sont pas confirmés.

Ce résultat concerne uniquement cette candidate locale ancienne et non signée : elle ne comprend pas les dernières corrections. Il ne valide pas la prochaine candidate, la mise à jour depuis une version précédente, les pilotes matériels, ni toutes les configurations Windows. Conserver le test du nouvel installateur avant publication.


Consolidation du 26/10/2026. Les chiffres des anciens rapports datés restent historiques. Dernière candidate du 24/10 : 317 fichiers ; **ce nombre ne prouve pas la présence des ajouts ultérieurs**.

## Sélection et provenance

1. Partir d’une copie de développement identifiée, comparer ses fichiers publics à l’installation vérifiée, conserver la distinction code/données.
2. Inclure explicitement nouveaux modules, traductions, dépendances, tests et documentation. La présence d’un fichier dans le dossier ne garantit pas son inclusion par Git.
3. Relire le diff et exécuter `python verifier_avant_github.py`. Les exceptions de données fictives sont limitées à un contenu relu et à son empreinte ; toute modification demande une nouvelle relecture. Les valeurs reconnaissables de vrais secrets restent bloquées.
4. Exécuter `python -X utf8 -B prepare_release.py --check-files` : contrôle de présence uniquement, sans archive ni validation générale de la distribution.
5. Une release officielle doit correspondre à un état Git relu et validé. Ne pas utiliser `--allow-dirty` pour passer outre.

## Vérifications

- Tests appropriés aux changements, puis campagne globale si justifiée ; conserver le résultat daté. Dernier résultat connu : 603 tests.
- Démo extraite et isolée : langues, thèmes, fenêtre réduite, six vues, découverte fictive, aucun accès matériel ou réseau.
- Photos et Pillow, reprise des capteurs en attente, stabilité de l’accueil et changement d’heure.
- Installation/mise à jour, interruption, retour arrière et redémarrage, sans remplacer les données réelles pour un essai.
- Test sans Python réussi sur VM pour l’ancienne candidate ; à refaire pour la nouvelle. L’ l’EXE prépare Python, il ne l’embarque pas sous forme d’application autonome.

## Livrables et publication

Reconstruire ZIP/EXE, produire empreintes et notes cohérentes avec le contenu final, tester après extraction. Les correctifs du 25/10 et du 26/10 ne sont pas présents dans la candidate du 24/10. Ne pas modifier le manifeste officiel avant disponibilité de l’archive validée et autorisation de publication. Annonces Discord/Reddit séparées et autorisées explicitement.

Les bases, sauvegardes, configurations, diagnostics privés, photos personnelles et outils de diagnostic locaux ne font jamais partie de cette sélection publique. Voir [TODO](../TODO.md), [installateur](INSTALLATEUR_EXE_TEST.md) et [état de version](ETAT_VERSION_0.1.8_DEV.md).
