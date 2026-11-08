# Collecteur ESP32 expérimental

Prototype d'essai, non activé par Gruterra. Il n'est pas raccordé à la base de production et ne fait partie ni de l'installateur Raspberry ni de la collecte habituelle. Il ne doit pas être présenté comme une fonctionnalité prête pour tous les utilisateurs.

Le firmware lit un seul capteur Mi Flora / Flower Care, conserve les relevés en attente et les transmet par HTTPS à un récepteur de test isolé. Le récepteur valide le contenu et écrit dans une base SQLite séparée avant confirmation ; il refuse une base contenant d'autres tables applicatives. Un accusé répété n'ajoute pas de doublon. La réception d'une mesure ne prouve pas son exactitude. La mémoire historique du capteur, la batterie, l'OTA et l'import vers la base principale ne sont pas pris en charge ici.

Avant compilation, fournir explicitement la définition de chaîne `GRUTERRA_ESP32_SENSOR` avec l'adresse du capteur choisi : sans cette configuration le firmware refuse de compiler. Le récepteur exige la même adresse via `GRUTERRA_ESP32_TEST_SENSOR`, un identifiant collecteur et un jeton privé. Aucun capteur, réseau, certificat ou jeton réel n'est fourni avec le code. L'outil de configuration USB exige un port explicite.

Ne pas démarrer un essai en concurrence avec un autre collecteur : confirmer la suspension de la lecture de ce capteur, les horaires et la procédure de reprise. Le récepteur exige HTTPS ; les secrets configurés dans la carte ne sont pas chiffrés contre une lecture physique. Ne jamais publier les accès, certificats privés, bases, images flash ou configuration locale.

## Validation et limites

Dix tests Python utilisent des trames et une base fictives : validation des relevés, refus des sources inconnues, d'une configuration vide ou d'une base non dédiée, confirmation après écriture, reprises, zéro et erreur de stockage. La version dépersonnalisée compile pour le profil câble avec une adresse fictive ; elle n'a pas été installée ni testée sur carte. L'essai matériel de trois jours en cours utilise une autre installation, avec un seul capteur et une base de test distincte ; il ne valide pas encore un produit ni son utilisation automatique par Gruterra.

Avant intégration stable : bilan de l'essai, coupures réelles et reprise, horloge, confidentialité et stockage, identités multiples, procédure d'installation et de restauration Raspberry, import explicite sans double comptage, contrôle de concurrence entre collecteurs, et fonctionnement en démo isolée. Ne pas activer de service, de collecte ou de synchronisation réelle au titre de ce prototype.
