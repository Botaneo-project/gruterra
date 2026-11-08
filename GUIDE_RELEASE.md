# Publier une release Gruterra pour l’auto-update

## État avant prochaine diffusion — 26/10/2026

Dernière publication attestée dans le suivi : 0.1.7-dev du 21/10. Développement local 0.1.8-dev non publié ; candidate du 24/10 à reconstruire. Le journal et l’export de diagnostic existent localement ; vérifier leur inclusion et leurs limites avant diffusion. Vérifier la sélection finale, les secrets, les essais de mise à jour et les limites du test PC vierge. Les commandes ci-dessous sont une procédure à appliquer après validation, pas une autorisation de publication. [Contrôles](docs/PREPARATION_ARCHIVE_CONTROLES.md) · [TODO](TODO.md).

Ce guide sert à publier une archive officielle que le bouton `Update` de Gruterra pourra vérifier puis appliquer.

## 1. Préparer l’archive locale

Depuis le dossier du projet :

```powershell
py prepare_release.py
```

Le script refuse de travailler si Git contient des changements non validés. C’est volontaire : l’archive doit correspondre exactement au code publié.

Le script doit terminer avec `Validation release : OK`.

Le résultat est créé dans `_dist/` :

- `gruterra-<version>.zip` : archive à envoyer dans GitHub Release ;
- `gruterra-<version>-release-info.txt` : SHA256 et lignes à reporter dans `version_manifest.json` ;
- `version_manifest-<version>-ready.json` : manifeste complet prêt à copier après publication de la release ;
- `gruterra-<version>-changelog.md` : note de release groupée, avec les changements importants en haut.

Le dossier `_dist/` est ignoré par Git.

## 2. Créer la release GitHub

Sur GitHub :

1. Ouvrir le dépôt Gruterra.
2. Aller dans `Releases`.
3. Créer une nouvelle release.
4. Utiliser un tag du type `v0.1.3-dev` ou `v0.1.4`.
5. Joindre l’archive ZIP générée dans `_dist/`.
6. Publier la release.

## 3. Activer l’auto-update

Après publication, modifier `version_manifest.json` avec les valeurs indiquées dans le fichier `release-info` :

```json
{
  "archive_url": "https://github.com/Botaneo-project/gruterra/releases/download/v0.1.3-dev/gruterra-0.1.3-dev.zip",
  "sha256": "SHA256_DE_L_ARCHIVE",
  "mise_a_jour_automatique": true
}
```

Puis lancer :

```powershell
py audit_botaneo.py
git add -- version_manifest.json
git commit -m "Activer auto update version <version>"
git push origin main
```

## 4. Annoncer la release sur Discord

Si le bot Gruterra tourne, lancer dans Discord :

```text
!release_gruterra
```

La commande publie un message dans #changelog si le salon existe, sinon dans #announcements ou #useful-links.

## 5. Vérifier côté application

Dans Gruterra :

1. Ouvrir `Paramètres`.
2. Cliquer `Vérifier les mises à jour`. Si la version est à jour, aucune installation n’est proposée.
3. Si une version plus récente existe, cliquer `Préparer la mise à jour`.
4. Utiliser `Appliquer la mise à jour` après préparation réussie, puis vérifier le redémarrage et les données dans le même mode.

## Sécurité

L’update reste bloqué si :

- `mise_a_jour_automatique` vaut `false` ;
- `archive_url` est vide ;
- le SHA256 est absent ou invalide ;
- les protections locales ne sont pas détectées.

Les données utilisateur sont préservées : base locale, configuration privée, sauvegardes, historique, dossier de données et token Discord local.

### Annonce Discord automatique anti-bruit

Le bot peut annoncer automatiquement une vraie release si `DISCORD_AUTO_RELEASE_ENABLED=1` dans `discord_bot/.env`.

La publication reste limitée :

- pas d'annonce pour les petits commits ;
- pas d'annonce si `version_manifest.json` n'a pas d'archive ;
- pas d'annonce si le SHA256 manque ou est invalide ;
- pas d'annonce si `mise_a_jour_automatique=false` ;
- pas de deuxième annonce pour la même version et le même SHA256.

L'état local anti-spam est stocké dans `discord_bot/.release_state.json`, ignoré par Git.

Commande de test manuel :

```text
!auto_release_check
```

Forcer une republication seulement si nécessaire :

```text
!auto_release_check force
```
