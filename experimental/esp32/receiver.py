"""Récepteur d'essai isolé, pas un import dans la base des plantes."""
import argparse
from contextlib import closing
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import ssl
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

SENSOR = os.environ.get('GRUTERRA_ESP32_TEST_SENSOR', '').upper()
FIELDS = {'version', 'measurement_id', 'device_id', 'sensor_id', 'source',
          'boot_id', 'uptime_seconds', 'measured_at', 'time_quality',
          'temperature_c', 'moisture_percent', 'illuminance_lux',
          'conductivity_us_cm', 'raw_hex'}


class Conflict(ValueError):
    pass


def validate(body, device_id):
    if not isinstance(body, bytes) or not 0 < len(body) <= 2048:
        raise ValueError('size')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate field')
            result[key] = value
        return result
    doc = json.loads(body, object_pairs_hook=unique)
    if not isinstance(doc, dict) or set(doc) != FIELDS:
        raise ValueError('schema')
    if type(doc['version']) is not int or doc['version'] != 1:
        raise ValueError('version')
    for key in ('measurement_id', 'device_id', 'boot_id'):
        if not isinstance(doc[key], str) or not re.fullmatch('[0-9a-f]{32}', doc[key]):
            raise ValueError('identity')
    if (not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}', SENSOR)
            or doc['device_id'] != device_id or doc['sensor_id'] != SENSOR):
        raise ValueError('unregistered source')
    if doc['source'] != 'esp32_direct_test':
        raise ValueError('source')
    for key, lower, upper in [('temperature_c', -20, 60), ('moisture_percent', 0, 100),
                               ('illuminance_lux', 0, 4294967295), ('conductivity_us_cm', 0, 65535)]:
        value = doc[key]
        if type(value) not in (int, float) or not math.isfinite(value) or not lower <= value <= upper:
            raise ValueError('measurement')
        if key != 'temperature_c' and type(value) is not int:
            raise ValueError('integer measurement')
    if type(doc['uptime_seconds']) is not int or not 0 <= doc['uptime_seconds'] <= 2**53:
        raise ValueError('uptime')
    if doc['time_quality'] == 'unknown':
        if doc['measured_at'] is not None:
            raise ValueError('unknown time')
    elif doc['time_quality'] == 'network_unverified':
        at = doc['measured_at']
        if not isinstance(at, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', at):
            raise ValueError('UTC required')
        datetime.fromisoformat(at.replace('Z', '+00:00'))
    else:
        raise ValueError('time quality')
    raw = doc['raw_hex']
    if not isinstance(raw, str) or not re.fullmatch('[0-9a-f]{20,128}', raw) or len(raw) % 2:
        raise ValueError('raw')
    data = bytes.fromhex(raw)
    decoded = (int.from_bytes(data[:2], 'little', signed=True)/10,
               data[7], int.from_bytes(data[3:7], 'little'), int.from_bytes(data[8:10], 'little'))
    values = tuple(doc[key] for key in ('temperature_c', 'moisture_percent', 'illuminance_lux', 'conductivity_us_cm'))
    # Une température en dixièmes est représentée par un float32 sur l'ESP32.
    # Tolérer seulement son bruit binaire, très inférieur au pas de 0,1 °C.
    if not math.isclose(decoded[0], values[0], rel_tol=0, abs_tol=0.0001) or decoded[1:] != values[1:]:
        raise ValueError('raw mismatch')
    return doc


def store(path, body, device_id):
    doc = validate(body, device_id)
    digest = hashlib.sha256(body).hexdigest()
    # Commit terminé avant la construction de l'accusé envoyé sur le réseau.
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if tables - {'esp32_test_receipts'}:
            raise ValueError('dedicated_storage_required')
        db.execute('CREATE TABLE IF NOT EXISTS esp32_test_receipts '
                   '(device_id TEXT NOT NULL, measurement_id TEXT NOT NULL, sha256 TEXT NOT NULL, '
                   'body BLOB NOT NULL, received_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, '
                   'PRIMARY KEY(device_id,measurement_id))')
        existing = db.execute('SELECT sha256 FROM esp32_test_receipts WHERE device_id=? AND measurement_id=?',
                              (device_id, doc['measurement_id'])).fetchone()
        if existing and existing[0] != digest:
            raise Conflict('identity reused with different content')
        if not existing:
            db.execute('INSERT INTO esp32_test_receipts(device_id,measurement_id,sha256,body) VALUES(?,?,?,?)',
                       (device_id, doc['measurement_id'], digest, body))
    return {'stored': True, 'measurement_id': doc['measurement_id'], 'sha256': digest}


def serve(args, secret):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass  # Ni accès, ni jetons, ni données dans les journaux.

        def reply(self, status, doc):
            # Champs fermés de diagnostic ; aucun relevé ni accès privé.
            try:
                (args.database.parent/'last-reception.json').write_text(
                    json.dumps({'http_status':status,'error':doc.get('error')}),encoding='utf-8')
            except OSError:
                pass
            data = json.dumps(doc, separators=(',', ':')).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Connection', 'close')
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            self.connection.settimeout(5)
            if self.path != '/v1/test/measurements':
                return self.reply(404, {'error': 'not_found'})
            received = self.headers.get('Authorization', '')
            if not hmac.compare_digest(received.encode(), ('Bearer '+secret).encode()):
                return self.reply(401, {'error': 'unauthorized'})
            if (self.headers.get('Transfer-Encoding') is not None or
                    len(self.headers.get_all('Content-Length', [])) != 1):
                return self.reply(400, {'error': 'length_required'})
            try:
                length = int(self.headers['Content-Length'])
                if not 0 < length <= 2048:
                    return self.reply(413, {'error': 'too_large'})
                body = self.rfile.read(length)
                if len(body) != length:
                    raise ValueError('truncated')
                result = store(args.database, body, args.device_id)
            except Conflict:
                return self.reply(409, {'error': 'conflict'})
            except (ValueError, TypeError, UnicodeError) as exc:
                known={'size','duplicate field','schema','version','identity','unregistered source',
                       'source','measurement','integer measurement','uptime','unknown time',
                       'UTC required','time quality','raw','raw mismatch','truncated'}
                reason=str(exc) if str(exc) in known else 'invalid_record'
                return self.reply(400, {'error':reason})
            except sqlite3.Error:
                return self.reply(503, {'error': 'storage_unavailable'})
            self.reply(200, result)

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(args.certificate, args.private_key)
    server = HTTPServer((args.bind, args.port), Handler)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    print('Récepteur HTTPS de test actif ; base isolée, aucune collecte BLE.')
    server.serve_forever()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', type=Path, required=True)
    parser.add_argument('--device-id', required=True)
    parser.add_argument('--certificate', required=True)
    parser.add_argument('--private-key', required=True)
    parser.add_argument('--bind', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8766)
    args = parser.parse_args()
    secret = os.environ.get('GRUTERRA_ESP32_TEST_TOKEN', '')
    if len(secret) < 32 or not re.fullmatch('[0-9a-f]{32}', args.device_id) or not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}', SENSOR):
        parser.error('Identité collecteur et jeton privé de 32 caractères minimum requis.')
    if args.database.resolve() == Path('C:/Plantes/_app/plantes.db').resolve():
        parser.error('Base des plantes interdite ; utiliser une base de test neuve.')
    serve(args, secret)
