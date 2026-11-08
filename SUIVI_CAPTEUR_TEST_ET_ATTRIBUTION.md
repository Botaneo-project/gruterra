# Suivi de capteur en test


### Capteur en test et date d’attribution — 27/10/2026
Dans Ajouter un capteur, ouvrir « Capteurs en attente d’attribution », sélectionner le capteur puis « Suivre le capteur sélectionné (test) ». Les reçus déjà synchronisés sont copiés dans une base privée distincte, sans collecte, arrosage ni association. Fermer puis rouvrir le suivi après une synchronisation pour actualiser. La démo utilise un capteur et des relevés fictifs, sans matériel ni données réelles.

Pour toute nouvelle attribution ou déplacement, une date UTC est enregistrée atomiquement avec l’association. Les relevés Raspberry antérieurs sont conservés dans les reçus sans attribution ; les relevés directs PC antérieurs sont conservés à part. Les dates estimées de l’historique dans les deux minutes suivant la transition restent aussi à part. Cette marge ne garantit pas la précision d’une horloge défectueuse. Les associations antérieures sans date connue ne sont pas antidatées ni modifiées. Pour un capteur déjà utilisé, conserver l’historique via le déplacement. Les anciennes archives de test ne sont ni supprimées ni réattribuées automatiquement.

Les reçus restent dans la base principale. La copie de test se trouve sous DATA_DIR/sensor_tests, nommée par empreinte du capteur ; elle ne participe ni aux alertes des plantes ni aux contributions. Les archives restent disponibles après attribution, sans suppression automatique. L’ancien raccourci local et sa base restent indépendants.
