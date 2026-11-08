"""Local plant photo journal. Only metadata live in the existing plant database."""
from pathlib import Path
from datetime import date,datetime,timezone
from contextlib import closing
import hashlib,io,os,re,uuid,warnings
import database
from botaneo_config import DATA_DIR

MAX_BYTES=50*1024*1024
FORMATS={'JPEG','PNG','WEBP'}


def _source(path):
    path=Path(path)
    if not path.is_file() or path.stat().st_size>MAX_BYTES:raise ValueError('photo_invalid')
    data=path.read_bytes()
    if len(data)>MAX_BYTES:raise ValueError('photo_invalid')
    return data


def _open(data):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS=50_000_000
    with warnings.catch_warnings():
        warnings.simplefilter('error',Image.DecompressionBombWarning)
        image=Image.open(io.BytesIO(data))
        if image.format not in FORMATS or getattr(image,'is_animated',False):
            image.close();raise ValueError('photo_format')
    return image


def inspect_photo(path):
    """A proposed EXIF date is never silently accepted as an observed date."""
    data=_source(path)
    with _open(data) as image:
        exif=image.getexif()
        try:stamp=exif.get_ifd(34665).get(36867) or exif.get(36867)
        except (ValueError,TypeError,KeyError):stamp=None
        try:proposed=datetime.strptime(str(stamp)[:19],'%Y:%m:%d %H:%M:%S').date().isoformat()
        except (ValueError,TypeError):proposed=''
        return {'date':proposed,'width':image.width,'height':image.height}


def _schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS plant_photos_v1 (
        id TEXT PRIMARY KEY,plant_id INTEGER NOT NULL REFERENCES plantes(id),
        source_sha256 TEXT NOT NULL,image_name TEXT NOT NULL,thumb_name TEXT NOT NULL,
        observed_date TEXT,date_basis TEXT NOT NULL,caption TEXT NOT NULL,
        created_at TEXT NOT NULL,bytes INTEGER NOT NULL,
        UNIQUE(plant_id,source_sha256))''')


def _date(value):
    if not value:return None
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):raise ValueError('photo_date_invalid')
    return date.fromisoformat(value).isoformat()


def list_photos(plant_id):
    # Opening a journal never creates tables or changes existing data.
    with closing(database.get_connection()) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='plant_photos_v1'").fetchone():return []
        db.row_factory=__import__('sqlite3').Row
        return [dict(row) for row in db.execute('SELECT * FROM plant_photos_v1 WHERE plant_id=? ORDER BY observed_date IS NULL,observed_date DESC,created_at DESC',(plant_id,))]


def import_photo(plant_id,path,*,observed_date=None,caption='',date_basis='user',data_dir=None):
    from PIL import Image,ImageOps
    observed_date=_date(observed_date)
    if not isinstance(caption,str) or len(caption)>2000:raise ValueError('photo_caption_invalid')
    if date_basis not in ('user','exif_confirmed','unknown'):raise ValueError('photo_date_invalid')
    if observed_date is None:date_basis='unknown'
    raw=_source(path);sha=hashlib.sha256(raw).hexdigest()
    # Decode and resize before acquiring the database writer lock.
    encoded={}
    with _open(raw) as original:
        original.draft('RGB',(2048,2048))
        image=ImageOps.exif_transpose(original)
        image.thumbnail((2048,2048),Image.Resampling.LANCZOS)
        if image.mode!='RGB':
            converted=Image.new('RGB',image.size,'white')
            if image.mode=='RGBA':converted.paste(image,mask=image.getchannel('A'))
            else:converted.paste(image.convert('RGB'))
            image=converted
        image.info.clear()
        for suffix,size in (('.jpg',2048),('_thumb.jpg',320)):
            copy=image.copy();copy.thumbnail((size,size),Image.Resampling.LANCZOS)
            buffer=io.BytesIO();copy.save(buffer,format='JPEG',quality=88,optimize=True,exif=b'')
            encoded[suffix]=buffer.getvalue()
    folder=Path(data_dir or DATA_DIR)/'plant_photos';identifier=uuid.uuid4().hex;files=[]
    with closing(database.get_connection()) as db:
        if not db.execute('SELECT 1 FROM plantes WHERE id=?',(plant_id,)).fetchone():raise ValueError('photo_plant_missing')
        try:
            db.execute('BEGIN IMMEDIATE');_schema(db)
            existing=db.execute('SELECT id FROM plant_photos_v1 WHERE plant_id=? AND source_sha256=?',(plant_id,sha)).fetchone()
            if existing:db.rollback();return {'id':existing[0],'duplicate':True}
            folder.mkdir(parents=True,exist_ok=True)
            for suffix,data in encoded.items():
                target=folder/(identifier+suffix);temporary=folder/(identifier+suffix+'.tmp')
                files.extend([temporary,target])
                with temporary.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
                os.replace(temporary,target)
            db.execute('INSERT INTO plant_photos_v1 VALUES (?,?,?,?,?,?,?,?,?,?)',
                       (identifier,plant_id,sha,identifier+'.jpg',identifier+'_thumb.jpg',observed_date,date_basis,caption.strip(),datetime.now(timezone.utc).isoformat(),sum(map(len,encoded.values()))))
            db.commit();return {'id':identifier,'duplicate':False}
        except Exception:
            db.rollback()
            for file in files:
                if file.is_file():file.unlink()
            raise


def image_path(record,*,thumbnail=False,data_dir=None):
    name=record['thumb_name' if thumbnail else 'image_name']
    if not re.fullmatch(r'[0-9a-f]{32}(?:_thumb)?\.jpg',name):raise ValueError('photo_invalid')
    folder=(Path(data_dir or DATA_DIR)/'plant_photos').resolve()
    path=(folder/name).resolve()
    if not path.is_relative_to(folder):raise ValueError('photo_invalid')
    return path


def edit_photo(plant_id,identifier,*,observed_date=None,caption=''):
    observed_date=_date(observed_date)
    if not isinstance(caption,str) or len(caption)>2000:raise ValueError('photo_caption_invalid')
    with closing(database.get_connection()) as db:
        with db:
            cursor=db.execute("UPDATE plant_photos_v1 SET observed_date=?,date_basis=?,caption=? WHERE id=? AND plant_id=?",(observed_date,'user' if observed_date else 'unknown',caption.strip(),identifier,plant_id))
            if cursor.rowcount!=1:raise ValueError('photo_plant_missing')
