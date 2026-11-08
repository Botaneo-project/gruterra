"""Notification d’échec ; à lancer uniquement par le service de surveillance."""
import json
import os
from pathlib import Path
import smtplib
import ssl
import subprocess
from email.message import EmailMessage


def notify(config, password, factory=smtplib.SMTP_SSL):
    host=config['host'];sender=config['sender'];recipient=config['recipient'];user=config['user']
    if not all(isinstance(v,str) and v.strip() for v in (host,sender,recipient,user,password)):
        raise ValueError('incomplete configuration')
    message=EmailMessage();message['From']=sender;message['To']=recipient;message['Subject']='[Gruterra] Échec de sauvegarde Raspberry'
    message.set_content('La sauvegarde automatique du Raspberry a échoué. Vérifie l’état du service et les sauvegardes disponibles. Aucun fichier de sauvegarde n’est joint.')
    with factory(host,465,timeout=20,context=ssl.create_default_context()) as client:
        client.login(user,password)
        refused=client.send_message(message)
        if refused:raise smtplib.SMTPRecipientsRefused(refused)


def main():
    try:
        config=json.loads(Path(os.environ['GRUTERRA_BACKUP_MAIL_CONFIG']).read_text(encoding='utf-8'))
        secret=subprocess.run(['/usr/bin/systemd-creds','--user','--name=smtp-password','decrypt',os.environ['GRUTERRA_SMTP_CREDENTIAL'],'-'],capture_output=True,check=True,timeout=15).stdout.decode('utf-8')
        notify(config,secret)
        print('Notification acceptée par le serveur SMTP ; livraison non garantie.')
    except (OSError,KeyError,ValueError,TypeError,smtplib.SMTPException,subprocess.SubprocessError,UnicodeError):
        print('Notification impossible ; consulter la configuration sans afficher le mot de passe.')
        return 1
    return 0

if __name__=='__main__':raise SystemExit(main())
