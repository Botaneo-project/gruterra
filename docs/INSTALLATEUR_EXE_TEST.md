# Installateur Windows de test

## Résultat confirmé en VM — 30/10/2026

L’utilisateur a testé `Gruterra-Setup-0.1.8-dev-preview.exe` sur une VM Hyper-V Windows installée depuis une image Microsoft en anglais, sans Python préinstallé ni mises à jour supplémentaires déclarées. Il a observé l’étape d’installation de Python et confirme que l’installation s’est terminée et que la démo s’ouvre. Une capture montre la Crassula démo et son historique. Quelques différences de rendu graphique restent à examiner ; les pilotes et la version exacte de Windows ne sont pas confirmés.

Ce résultat concerne uniquement cette candidate locale ancienne et non signée : elle ne comprend pas les dernières corrections. Il ne valide pas la prochaine candidate, la mise à jour depuis une version précédente, les pilotes matériels, ni toutes les configurations Windows. Conserver le test du nouvel installateur avant publication.


État au 26/10/2026. La candidate locale 0.1.8-dev a été construite le 24/10 avec 317 fichiers publics contrôlés. Elle est non signée et non publiée ; elle est désormais **antérieure aux correctifs des 25–26/10**. Ne pas la diffuser comme version complète actuelle. La référence publiée connue du suivi est la 0.1.7-dev du 21/10.

L’EXE est un installateur : il prépare Python et les dépendances, notamment Pillow pour les photos. Ce n’est pas un binaire autonome hors ligne embarquant déjà Python. Le dossier de test est séparé par défaut de l’installation habituelle. L’absence de signature n’est pas une signature fournie par le site web.

## Validations acquises et limites

- Installation et ouverture de la démo confirmées par l’utilisateur sur un PC ayant déjà Python.
- Parcours simulés d’installation, échec, réinstallation, conservation des données et désinstallation testés ; ces essais ne prouvent pas le téléchargement/installateur Python sur un PC vierge.
- Dernière campagne applicative locale : 603 tests et démo FR/EN clair/sombre réussis.
- Test sur VM sans Python réussi pour l’ancienne candidate ; à refaire sur la nouvelle candidate : [protocole](TEST_INSTALLATION_PC_VIERGE.md).

## Avant la prochaine candidate

Reconstituer une sélection publique relue incluant photos, nouveaux tests et guides, puis exécuter le contrôle de contenu et de confidentialité. Ne pas contourner les contrôles de release officielle. Reconstruire, calculer l’empreinte et tester l’extraction/installation dans un dossier distinct. Vérifier mises à jour depuis 0.1.7, retour arrière, conservation des bases et photos, démarrage et absence de processus invisible.

L’installateur conserve un journal `_config/installation-windows.log`, à ne pas publier sans relecture. Un export de diagnostic volontaire existe dans le développement local ; vérifier son inclusion dans la version distribuée. Voir [état courant](ETAT_VERSION_0.1.8_DEV.md), [support](SUPPORT_UTILISATEUR.md), [release](../GUIDE_RELEASE.md).
