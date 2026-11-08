# Journal photo local

Dans Plantes, choisir la plante puis Photos. Importer un ou plusieurs fichiers JPEG, PNG ou WebP (50 Mo maximum chacun). Chaque photo est montrée avant confirmation. La date de prise de vue issue des métadonnées est proposée lorsqu’elle existe ; la confirmer ou la corriger. Laisser vide si elle est inconnue, notamment pour des images récupérées d’une conversation. Ne pas confondre date du message, date de téléchargement et date de prise de vue. Une légende est facultative. Annuler arrête la suite du lot ; les photos déjà confirmées restent importées.

Les photos datées sont classées de la plus récente à la plus ancienne, puis les dates inconnues. Modifier date / légende permet une correction après import. Le fichier source n’est jamais déplacé ni modifié. Un même fichier réimporté pour la même plante est reconnu par son empreinte ; cette règle ne prétend pas reconnaître deux versions recadrées ou recompressées d’une image.

Gruterra conserve une copie JPEG réduite à 2 048 pixels maximum et une miniature à 320 pixels, sans métadonnées EXIF/GPS. Les octets des images restent dans DATA_DIR/plant_photos (normalement _app/data/plant_photos), jamais dans un champ BLOB de la base. La table additive plant_photos_v1 de la base active contient les références relatives, la date confirmée, sa provenance, la légende, l’empreinte du fichier importé et la taille des copies. Garder ses originaux séparément pour conserver la pleine résolution.

La sauvegarde complète privée inclut les copies et les références ; son rapport indique leur taille. L’export de données exclut les fichiers image. Une sauvegarde complète contenant des photos doit être conservée dans un emplacement privé. La restauration doit conserver ensemble la base et le dossier de données ; déplacer seulement la base peut rendre les images indisponibles. Un fichier manquant est signalé sans effacer sa référence.

Cette première version n’envoie aucune photo au site, ne réalise aucune analyse automatique de santé et ne supprime pas automatiquement les images. Les formats HEIC/HEIF demandent une conversion préalable en JPEG ou PNG. La consultation ne crée aucune table : la table n’est créée qu’au premier import explicitement confirmé. L’installation ne charge aucune photo personnelle.

La démo utilise des images entièrement fictives générées en mémoire. Pillow est déclaré dans requirements.txt. Il figurait dans les dépendances de la candidate du 24/10 ; les prochaines candidates doivent le conserver. Une récupération des images, légendes et dates a été vérifiée dans une copie isolée, sans remplacer la base active.


## État et limites

Fonction installée localement en 0.1.8-dev, non publiée. Des fichiers réels peuvent être importés après confirmation ; ne pas déduire une date de prise de vue d’un nom de fichier ou d’un téléchargement. Aucun export vers le site ni diagnostic automatique des photos. Voir [la démo](../GUIDE_DEMO.md) et [l’état de version](ETAT_VERSION_0.1.8_DEV.md).
