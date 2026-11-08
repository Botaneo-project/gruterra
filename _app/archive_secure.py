"""Archives chiffrées préparées hors installation, sans transmission automatique."""
import hashlib, io, json, os, sqlite3, stat, tempfile, zipfile
from pathlib import Path, PurePosixPath
from contextlib import closing
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC=b'GRUTERRA-BACKUP-1\n'
MAX_BYTES=20*1024*1024

def _key(password,salt):
    if not isinstance(password,str) or len(password)<12: raise ValueError('Passphrase trop courte')
    return Scrypt(salt=salt,length=32,n=2**15,r=8,p=1).derive(password.encode('utf-8'))

def _add(zipfile_, source, name):
    source=Path(source)
    if source.is_symlink() or not source.is_file():raise ValueError('Fichier absent ou lien interdit')
    if source.stat().st_size>MAX_BYTES:raise ValueError('Fichier trop volumineux')
    zipfile_.writestr(name,source.read_bytes())

def create(base, kind, password, units_dir=None):
    base=Path(base)
    if kind not in ('data','program'):raise ValueError('Type inconnu')
    buffer=io.BytesIO();entries=[]
    with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED) as out:
        if kind=='data':
            with tempfile.TemporaryDirectory() as temp:
                for filename in ('collector.sqlite3','weather.sqlite3'):
                    path=base/'data'/filename
                    if filename=='weather.sqlite3' and not path.exists():continue
                    if path.is_symlink() or not path.is_file():raise ValueError('Base manquante')
                    dst=Path(temp)/filename
                    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as source, closing(sqlite3.connect(dst)) as target:
                        source.backup(target)
                        if target.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Base non valide')
                    _add(out,dst,'data/'+filename);entries.append('data/'+filename)
        else:
            for sub in ('collector','config'):
                folder=base/sub
                if not folder.is_dir() or folder.is_symlink():raise ValueError('Dossier programme absent')
                for path in sorted(folder.rglob('*')):
                    if path.is_symlink():raise ValueError('Lien interdit')
                    if not path.is_file() or '__pycache__' in path.parts or path.suffix=='.pyc':continue
                    name=path.relative_to(base).as_posix();_add(out,path,name);entries.append(name)
            if not any(n.startswith('collector/') for n in entries):raise ValueError('Programme absent')
            if units_dir is not None:
                units_dir=Path(units_dir)
                required=('botaneo-backup.service','botaneo-backup.timer','botaneo-collect.service','botaneo-collect.timer','botaneo-web.service')
                optional=('botaneo-collector.service','botaneo-passive-test.service','gruterra-weather.service','gruterra-weather.timer','gruterra-backup-alert.service')+tuple('gruterra-backup-'+name+'.'+ext for name in ('data-ftps','program-ftps','data-mail','program-mail') for ext in ('service','timer'))
                for unit in required+optional:
                    path=units_dir/unit
                    if unit in optional and not path.exists():continue
                    name='systemd-user/'+unit;_add(out,path,name);entries.append(name)
                metadata=json.dumps({'original_installation':str(base),'note':'Les secrets systemd chiffrés dépendent du Raspberry ; les reconfigurer sur un nouveau système.'},ensure_ascii=False)
                out.writestr('restore-info.json',metadata);entries.append('restore-info.json')
        out.writestr('manifest.json',json.dumps({'format':1,'kind':kind,'files':entries},ensure_ascii=False))
    data=buffer.getvalue()
    if len(data)>MAX_BYTES:raise ValueError('Archive trop volumineuse')
    salt=os.urandom(16);nonce=os.urandom(12)
    return MAGIC+salt+nonce+AESGCM(_key(password,salt)).encrypt(nonce,data,MAGIC)

def verify_and_restore(blob,password,destination):
    if not blob.startswith(MAGIC) or len(blob)>MAX_BYTES+100:raise ValueError('Archive non valide')
    content=blob[len(MAGIC):];salt=content[:16];nonce=content[16:28]
    raw=AESGCM(_key(password,salt)).decrypt(nonce,content[28:],MAGIC)
    dest=Path(destination)
    if not dest.is_dir() or any(dest.iterdir()):raise ValueError('Le dossier de vérification doit être vide')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or 'manifest.json' not in names:raise ValueError('Manifeste invalide')
        manifest=json.loads(z.read('manifest.json')); entries=manifest.get('files')
        if not isinstance(entries,list) or set(names)!=set(entries)|{'manifest.json'}:raise ValueError('Contenu incohérent')
        if sum(x.file_size for x in z.infolist())>MAX_BYTES:raise ValueError('Archive décompressée trop volumineuse')
        for name in entries:
            part=PurePosixPath(name)
            if part.is_absolute() or '..' in part.parts or '\\' in name or ':' in name or not part.parts:raise ValueError('Chemin interdit')
            target=dest.joinpath(*part.parts);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(name))
            if name.startswith('data/'):
                with closing(sqlite3.connect(target.resolve().as_uri()+'?mode=ro',uri=True)) as db:
                    if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Base restaurée invalide')
    return manifest
