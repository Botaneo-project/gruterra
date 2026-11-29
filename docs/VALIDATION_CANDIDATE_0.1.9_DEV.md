# Validation de la candidate 0.1.9-dev — 29 novembre 2026

314 tests réussis dans 43 exécutions isolées de modules ou cas ciblés. Couverture : cœur applicatif, trames HHCC, qualité lumière, historique et reprise, arrosages et sessions, Netatmo, sauvegardes, diagnostics, mise à jour/reprise, ressources de release, navigation, historique graphique et lumière. Les essais Tkinter utilisent des données fictives en FR/EN, clair/sombre et fenêtre réduite selon les modules.

Les premiers échecs d'import étaient liés au chemin du banc de tests, corrigé avant reprise. Le test de sauvegarde Netatmo utilise sa base temporaire propre ; une variable globale du banc de tests ne doit pas remplacer ce chemin. Un échec de navigation signalant une fenêtre supplémentaire à la première campagne n'a pas été reproduit : le cas isolé puis le module complet ont réussi. Une revue utilisateur reste nécessaire pour confirmer le comportement dans la session réelle.

Le contrôle de publication a initialement signalé deux jetons fictifs dans des mocks HTTP Netatmo. Les fichiers ont été relus : stations génériques, bases temporaires et valeurs fictives. Leurs empreintes exactes sont ajoutées au registre existant de fixtures relues ; le scanner n'est pas assoupli. Aucun véritable compte ni identifiant utilisateur n'est inclus. Un contrôle complémentaire de chemins Windows personnels, adresse de contact personnelle et adresse du capteur réel n'a rien trouvé dans les fichiers texte sélectionnés.

Le contenu d'archive et les dépendances locales sont vérifiés par `prepare_release.py --check-files`. Le contrôle `verifier_avant_github.py` et le diff sans erreurs d'espacement doivent réussir avant construction. L'archive est construite depuis un commit propre, sans option de contournement.

Cette candidate ne valide pas une installation sur VM Windows vierge, les pilotes, tous les capteurs, ni une mise à jour réelle depuis une installation personnelle. Les services et données réels n'ont pas été modifiés par les tests. L'intégration de la nouvelle bibliothèque capteurs et les repères ESP32 reste séparée.

La mise à jour automatique reste désactivée. Essayer la candidate dans un dossier séparé, commencer par `Installer_Gruterra.bat` puis `Lancer_Demo.bat`, conserver l'installation existante et ses sauvegardes.
