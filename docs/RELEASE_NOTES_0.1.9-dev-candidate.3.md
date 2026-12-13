# Gruterra 0.1.9-dev — candidate 3, 13 décembre 2026

## Changements importants

- Nouveau volet **Plantes → Synthèse → Bilan des cycles et environnement** : calcul local sur demande, sessions d’apports, pics pendant/après distincts, retour observé au niveau initial et contexte air/lumière. Tableau avec détail sélectionnable et courbe VPD quotidienne, copie d’un résumé. Pas de nouvelle fenêtre.
- Qualité commune du bilan : valeurs suspectes par indicateur, doublons, conflits et dates ambiguës ; données brutes conservées. Les heures occupées et les manques restent explicites. Une température de sol n’est pas assimilée à la température de l’air.
- Netatmo et lampe facultatifs : données absentes ou illisibles signalées, bilan du sol disponible. Pas d’appel API déclenché par le volet. Un profil de lampe sans historique daté n’est jamais appliqué rétroactivement.
- Retour à l’accueil par le logo ou le titre GRUTERRA, avec contrôle des saisies en cours. Le clavier Entrée/Espace reste utilisable.
- Guides, démo fictive et À propos FR/EN actualisés. Les protections d’installation et de création atomique de démo de la candidate 2 sont conservées.

## Essai et limites

Extraire dans un **nouveau dossier court**, lancer Installer_Gruterra.bat puis Lancer_Demo.bat. Pour découvrir le bilan, ouvrir Plantes → Synthèse, déplier le volet et cliquer Calculer le bilan. L’exemple de démonstration est entièrement fictif et ne lit pas les données personnelles.

La version reste une candidate de test. **Mise à jour automatique désactivée** ; ne pas recopier le ZIP sur une installation contenant des données. Le test Windows vierge sans Python et une mise à jour personnelle restent à valider. Les trois fiabilités sont distinguées sans pourcentage calibré : mesures descriptives avec limites, modèle saisonnier non évalué, recommandation non évaluée. Aucune fréquence imposée ni commande d’arrosage. La saisonnalité annuelle n’est pas démontrée.

Le bilan graphique ne modifie ni bases, ni associations, ni réglages d’arrosage. Les essais PC ne valident pas l’étalonnage des capteurs, le parcours Raspberry complet ou tous les modèles Zigbee. Les développements ESP32 et la base partagée hébergée gardent leur statut distinct ; aucune activation de service ou de partage public par cette archive.

## English

Candidate 3 adds an embedded read-only cycles/environment report, a daily air VPD chart, explicit quality and missing-data limits, and home navigation through the logo/title. Demo data is entirely fictional. No calibrated reliability score, seasonal watering schedule, automatic watering or new API call. Extract to a new short folder and run Installer_Gruterra.bat then Lancer_Demo.bat. Automatic updates remain disabled; do not overwrite personal data. Clean Windows installation without Python, real personal upgrade and hardware validation remain separate.


## Vérifications avant publication
943 exécutions retenues dans 159 modules, sans échec ; démo complète et nouveau bilan fictif contrôlés sans réseau. Les 66 cas ciblés du nouveau bilan sont inclus. [Détail](VALIDATION_CANDIDATE_3_2026-12-13.md).
