"""Configuration locale du prototype ; n'affiche pas les accès saisis."""
import argparse
import getpass
import json
from pathlib import Path
import time
import sys
import serial

PHASE = 'input'


def main():
    global PHASE
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', required=True, help='Port série de la carte ESP32')
    parser.add_argument('--ca', type=Path)
    parser.add_argument('--payload-stdin', action='store_true')
    args = parser.parse_args()
    if args.payload_stdin:
        data=json.loads(sys.stdin.buffer.read(8192).decode('utf-8'))
        ssid,password,endpoint,token,ca=(data[key] for key in ('ssid','password','endpoint','token','ca'))
    else:
        if not args.ca:
            parser.error('--ca requis pour la saisie interactive')
        ssid = input('Nom du réseau Wi-Fi 2,4 GHz : ')
        password = getpass.getpass('Mot de passe Wi-Fi : ')
        endpoint = input('Adresse HTTPS du récepteur avec /v1/test/measurements : ')
        token = getpass.getpass('Jeton privé du récepteur : ')
        ca = args.ca.read_text(encoding='utf-8')
    if not endpoint.startswith('https://') or len(token) < 32 or 'BEGIN CERTIFICATE' not in ca:
        raise SystemExit('Configuration refusée : HTTPS, certificat et jeton requis.')
    command = ('config '+json.dumps(dict(ssid=ssid, password=password, endpoint=endpoint, token=token, ca=ca),
                                    separators=(',', ':'))+'\n').encode()
    if len(command) > 8192:
        raise SystemExit('Configuration trop longue.')
    PHASE = 'usb_open'
    port = serial.Serial()
    port.port = args.port
    port.baudrate = 115200
    port.timeout = .2
    port.dtr = False
    port.rts = False
    with port:
        PHASE = 'usb_send'
        port.reset_input_buffer()
        port.write(command)
        port.flush()
        PHASE = 'waiting_ack'
        end = time.monotonic()+10
        while time.monotonic() < end:
            line = port.readline().strip()
            if line == b'CONFIG_SAVED':
                PHASE = 'saved'
                print('Configuration enregistree sur la carte. Collecte non activee.')
                return
            if line == b'CONFIG_INVALID':
                PHASE = 'device_refused'
                raise SystemExit('Configuration refusée par la carte.')
            if line == b'CONFIG_STORAGE_ERROR':
                PHASE = 'device_storage_error'
                raise SystemExit('Enregistrement de la configuration non confirmé.')
    raise SystemExit('Aucune confirmation reçue ; configuration non confirmée.')


if __name__ == '__main__':
    error_type = None
    try:
        main()
    except BaseException as exc:
        error_type = type(exc).__name__
        raise
    finally:
        # Diagnostic à champs fermés : ni contenu reçu, ni message d'exception.
        folder = Path(__file__).resolve().parents[2]/'work'/'esp32-reception-privee'
        if folder.is_dir():
            (folder/'usb-diagnostic.json').write_text(json.dumps({'phase':PHASE,'error_type':error_type}),encoding='utf-8')
