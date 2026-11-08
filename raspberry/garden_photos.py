"""Private, bounded PNG photographs in the collector's backed-up SQLite database."""
import base64
import hashlib
import struct
import zlib
from datetime import datetime, timezone
from garden_store import connection, identifier, Conflict

MAX_BYTES = 4 * 1024 * 1024

def validate_png(data):
    if not 40 < len(data) <= MAX_BYTES or data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('image')
    offset = 8
    compressed = bytearray()
    dimensions = None
    ended = False
    while offset < len(data):
        if offset + 12 > len(data): raise ValueError('chunk')
        size = struct.unpack('>I', data[offset:offset+4])[0]
        tag = data[offset+4:offset+8]
        body = data[offset+8:offset+8+size]
        end = offset+12+size
        if end > len(data) or zlib.crc32(tag+body) != struct.unpack('>I', data[end-4:end])[0]: raise ValueError('crc')
        if tag == b'IHDR':
            if offset != 8 or size != 13: raise ValueError('header')
            width,height,depth,color,compression,filtering,interlace = struct.unpack('>IIBBBBB',body)
            if not (0 < width <= 1600 and 0 < height <= 1600 and depth == 8 and color in (2,6) and compression == filtering == interlace == 0): raise ValueError('dimensions')
            dimensions = (width,height,3 if color == 2 else 4)
        elif tag == b'IDAT': compressed.extend(body)
        elif tag == b'IEND':
            if size or end != len(data): raise ValueError('end')
            ended = True
        else: raise ValueError('metadata')
        offset = end
    if not dimensions or not ended: raise ValueError('incomplete')
    width,height,channels = dimensions
    expected = height*(width*channels+1)
    stream = zlib.decompressobj()
    pixels = stream.decompress(compressed,expected+1)
    if len(pixels) != expected or not stream.eof or stream.unused_data or stream.unconsumed_tail: raise ValueError('pixels')
    if any(pixels[i] > 4 for i in range(0,expected,width*channels+1)): raise ValueError('filter')

def table(db):
    db.execute('CREATE TABLE IF NOT EXISTS garden_photos(id TEXT PRIMARY KEY, plant_id TEXT NOT NULL REFERENCES garden_plants(id), at TEXT NOT NULL, digest TEXT NOT NULL, image BLOB NOT NULL)')

def save(path,request):
    photo_id = identifier(request['id']); plant = identifier(request['plant_id'])
    encoded = request['image']
    if not isinstance(encoded,str) or len(encoded) > (MAX_BYTES+2)//3*4: raise ValueError('size')
    image = base64.b64decode(encoded,validate=True)
    validate_png(image)
    digest = hashlib.sha256(image).hexdigest()
    with connection(path) as db, db:
        table(db)
        db.execute('BEGIN IMMEDIATE')
        existing = db.execute('SELECT plant_id,digest FROM garden_photos WHERE id=?',(photo_id,)).fetchone()
        if existing:
            if tuple(existing) != (plant,digest): raise Conflict('photo id')
            return
        if not db.execute('SELECT 1 FROM garden_plants WHERE id=?',(plant,)).fetchone(): raise ValueError('plant')
        db.execute('INSERT INTO garden_photos VALUES (?,?,?,?,?)',(photo_id,plant,datetime.now(timezone.utc).isoformat(),digest,image))

def listing(path):
    with connection(path) as db, db:
        table(db)
        return [dict(row) for row in db.execute('SELECT id,plant_id,at FROM garden_photos ORDER BY at DESC LIMIT 100')]

def read(path,photo_id):
    identifier(photo_id)
    with connection(path) as db, db:
        table(db)
        row = db.execute('SELECT image FROM garden_photos WHERE id=?',(photo_id,)).fetchone()
        return bytes(row[0]) if row else None
