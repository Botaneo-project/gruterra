# État de la 0.1.8-dev — vérification du 29 novembre 2026

La préversion du 8 novembre est publiée ; voir [le statut public](STATUT_PUBLIC.md). Les sections ci-dessous conservent les constats historiques : leurs mentions « non publié » et « publication connue » décrivent leur date de rédaction, pas l’état actuel.

## Archives des constats d’octobre

## Résultat confirmé en VM — 30/10/2026

L’utilisateur a testé `Gruterra-Setup-0.1.8-dev-preview.exe` sur une VM Hyper-V Windows installée depuis une image Microsoft en anglais, sans Python préinstallé ni mises à jour supplémentaires déclarées. Il a observé l’étape d’installation de Python et confirme que l’installation s’est terminée et que la démo s’ouvre. Une capture montre la Crassula démo et son historique. Quelques différences de rendu graphique restent à examiner ; les pilotes et la version exacte de Windows ne sont pas confirmés.

Ce résultat concerne uniquement cette candidate locale ancienne et non signée : elle ne comprend pas les dernières corrections. Il ne valide pas la prochaine candidate, la mise à jour depuis une version précédente, les pilotes matériels, ni toutes les configurations Windows. Conserver le test du nouvel installateur avant publication.


## Trois états à distinguer

| Élément | État attesté |
|---|---|
| Publication connue | v0.1.7-dev publiée le 21/10/2026, selon le reçu de publication conservé localement ; pas de revalidation distante aujourd’hui |
| Installation de travail | 0.1.8-dev avec correctifs jusqu’au 26/10, non publiée |
| Installateur local du 24/10 | Candidate non signée, 317 fichiers au moment de sa construction ; ne contient pas les correctifs ultérieurs |

Les 603 tests de la dernière campagne complète et les essais de démo FR/EN clair/sombre ont réussi. Ce nombre décrit une campagne datée, pas une garantie de couverture de tout le matériel. Le test sur VM sans Python a depuis réussi avec l’ancienne candidate ; les contrôles de la nouvelle candidate et de la prochaine mise à jour restent à compléter.

## Changements locaux principaux

- Six vues Plantes intégrées et navigation entre plantes ; arrosages et observations explicites.
- Historique, lumière et suivi Home Assistant lisibles ; air et sol séparés, sources non fusionnées.
- Journal photo avec copies réduites, légendes, dates confirmées ou inconnues ; sauvegarde privée avec images.
- Météo compacte, détails repliables et provenance des sources conservée.
- Scan Bluetooth de 8 secondes avec décompte ; ajout par adresse, plante existante/nouvelle/sans attribution et reprise des capteurs en attente.
- Correction de sauvegarde avec l’application ouverte ; stabilisation des redimensionnements de l’accueil. Fenêtre réelle réapparue après correction.
- Prise en compte de l’heure répétée dans l’analyse d’éclairage lorsque l’instant conserve son fuseau.

## Limites connues

Les dates anciennes sans fuseau ne permettent pas toujours de distinguer les deux passages d’une heure. La conservation complète de l’UTC PC/Pi reste un chantier distinct. Le suivi Home Assistant ne garantit pas une date de mesure physique. Les observations d’un capteur de sol ne représentent pas toute la motte.

Actualisation du 28/10 : un journal de diagnostic local et un export volontaire sont implémentés dans le développement local, avec une couverture limitée et sans envoi automatique ; voir le guide de diagnostic. Les anciens journaux ne sont pas automatiquement inclus. Le partage communautaire reste désactivé. Aucune annonce ni nouvelle release n’a été publiée avec cette consolidation.

Voir [le TODO actif](../TODO.md), [la préparation de diffusion](PREPARATION_ARCHIVE_CONTROLES.md) et [le chantier de diagnostic](DIAGNOSTIC_SUPPORT_PLAN.md).
