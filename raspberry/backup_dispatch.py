"""Exécution explicite d’un envoi de sauvegarde chiffrée ; aucune tâche activée ici."""
import ftplib,io,json,os,smtplib,ssl,sys,uuid,subprocess
from datetime import datetime,timezone
from email.message import EmailMessage
from pathlib import Path
from archive_secure import create,verify_and_restore
import tempfile

MAX_ATTACHMENT=10*1024*1024

def run(base,kind,channel,credentials,config,ftp_factory=ftplib.FTP_TLS,smtp_factory=smtplib.SMTP_SSL):
    if kind not in ('data','program') or channel not in ('ftps','mail'):raise ValueError('Opération invalide')
    if not isinstance(config,dict):raise ValueError('Configuration invalide')
    settings=config.get(channel,{})
    if not isinstance(settings,dict):raise ValueError('Configuration invalide')
    required=('host','username') if channel=='ftps' else ('host','username','sender','recipient')
    if not all(isinstance(settings.get(k),str) and settings[k].strip() and not any(ord(c)<32 or ord(c)==127 for c in settings[k]) for k in required):raise ValueError('Configuration incomplète')
    phrase=credentials['archive-passphrase'];blob=create(base,kind,phrase,units_dir=Path.home()/'.config/systemd/user' if kind=='program' else None)
    with tempfile.TemporaryDirectory(prefix='gruterra-verify-') as d:
        manifest=verify_and_restore(blob,phrase,d)
        if manifest['kind']!=kind:raise ValueError('Vérification échouée')
    if len(blob)>MAX_ATTACHMENT:raise ValueError('Archive trop volumineuse')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ');name='gruterra-'+kind+'-'+stamp+'-'+uuid.uuid4().hex[:12]+'.gtrbackup'
    if channel=='ftps':
        client=ftp_factory(context=ssl.create_default_context(),timeout=30)
        try:
            client.connect(settings['host'],21);client.auth();client.login(settings['username'],credentials['ftps-password']);client.prot_p()
            partial='.'+name+'.partial'
            try:
                client.storbinary('STOR '+partial,io.BytesIO(blob))
                fetched=io.BytesIO();client.retrbinary('RETR '+partial,fetched.write)
                if fetched.getvalue()!=blob:raise ValueError('Vérification distante échouée')
                client.rename(partial,name)
            except BaseException:
                try:client.delete(partial)
                except (OSError,EOFError,ftplib.Error):pass
                raise
        finally:
            try:client.quit()
            except (OSError,EOFError,ftplib.Error):client.close()
        return 'Archive déposée et relue ; réception distante vérifiée.'
    message=EmailMessage();message['From']=settings['sender'];message['To']=settings['recipient'];message['Subject']='[Gruterra] Sauvegarde chiffrée — '+('données' if kind=='data' else 'programme')
    message.set_content('Archive chiffrée du Raspberry. La phrase de sauvegarde est nécessaire pour la restauration. La présence de ce message ne confirme pas une restauration complète.')
    message.add_attachment(blob,maintype='application',subtype='octet-stream',filename=name)
    with smtp_factory(settings['host'],465,timeout=30,context=ssl.create_default_context()) as client:
        client.login(settings['username'],credentials['smtp-password']);refused=client.send_message(message)
        if refused:raise smtplib.SMTPRecipientsRefused(refused)
    return 'Message accepté par le serveur SMTP ; livraison non garantie.'

def main():
    try:
        from installation_paths import installation_root
        if len(sys.argv)!=3:raise ValueError('Usage invalide')
        base=installation_root();credentials={}
        paths={'archive-passphrase':'backup-archive.cred','ftps-password':'backup-ftps.cred','smtp-password':'backup-smtp.cred'}
        keys=['archive-passphrase','ftps-password' if sys.argv[2]=='ftps' else 'smtp-password']
        for key in keys:
            secret=subprocess.run(['/usr/bin/systemd-creds','--user','--name='+key,'decrypt',str(base/'config'/paths[key]),'-'],capture_output=True,check=True,timeout=15)
            credentials[key]=secret.stdout.decode('utf-8')
        config=json.loads((base/'config'/'backup-dispatch.json').read_text(encoding='utf-8'))
        print(run(base,sys.argv[1],sys.argv[2],credentials,config))
        return 0
    except (OSError,EOFError,ValueError,KeyError,TypeError,ftplib.Error,smtplib.SMTPException,subprocess.SubprocessError,UnicodeError):
        print('Sauvegarde ou transfert non confirmé. Les sauvegardes précédentes restent disponibles.',file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
