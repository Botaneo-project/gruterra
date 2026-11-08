# Connexion au tableau de bord Raspberry


### Connexion web Raspberry — 27/10/2026
La fenêtre d’authentification du navigateur est remplacée par `/login` : champs nommés identifiant/mot de passe, attributs autocomplete username/current-password et formulaire POST classique pour les gestionnaires de mots de passe. Identifiants et empreinte existants conservés, aucune nouvelle clé ni mot de passe en clair enregistré. Bouton de déconnexion sur les trois pages ; sessions locales en mémoire, révocation à la déconnexion, expiration après 30 minutes sans requête authentifiée et durée absolue maximale de 8 heures. L’actualisation automatique compte comme activité réseau. Un redémarrage web ferme les sessions.

Contrôles : pages redirigées vers la connexion, API non authentifiées refusées sans popup Basic, anti-CSRF de connexion/déconnexion et des opérations existantes, cookie HttpOnly/SameSite=Strict (Secure sur TLS), limitation des tentatives, tailles bornées et redirections locales uniquement. Le réseau local et le transport HTTP/HTTPS existants ne sont pas modifiés : ce changement n’ajoute pas HTTPS. Les anciens clients utilisant uniquement l’authentification HTTP Basic doivent désormais utiliser le formulaire et sa session.

Démonstration : aperçu local fictif `outputs/pi-login/preview.py` (aucun secret, aucune collecte). 18 tests simulés, contrôles navigateur FR/EN et connexion/déconnexion. Styles adaptatifs et couleurs clair/sombre ; validation visuelle sur un téléphone physique et remplissage Dashlane réel à confirmer. Aucun envoi GitHub. Textes À propos relus : description des accès locaux inchangée.

## Retour arrière
Restaurer web_status.py depuis la sauvegarde de programme puis redémarrer uniquement botaneo-web.service. Ne pas restaurer une base ni modifier web-auth.json. Le retour arrière rétablit la fenêtre Basic précédente.
