"""Offline fixtures: these are GATT frames, not the Android callback layout."""
import ast
import asyncio
import importlib.util
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'_app'))
sys.path.insert(0, str(ROOT/'raspberry/collector'))
from capteurs import historique as pc
import history_protocol as pi
from importer_historique_miflora import preparer

# Extract pure decoder: importing the transport would require BLE on a test machine.
tree = ast.parse((ROOT/'_app/capteurs/miflora.py').read_text(encoding='utf-8'))
decoder = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'decoder_mesure_directe')
scope = {'_tr': lambda key:key, 'TRAME_INVALIDE': bytes.fromhex('aabbccddeeff99887766000000000000')}
exec(compile(ast.Module(body=[decoder],type_ignores=[]), '<live-decoder>', 'exec'),scope)
live = scope['decoder_mesure_directe']

def frame(seconds=9000, temp=205, light=17000, moisture=18, ec=52):
    return struct.pack('<IhBIBH2x',seconds,temp,0,light,moisture,ec)

def direct(temp=205,light=17000,moisture=18,ec=52):
    return struct.pack('<hBIBH6x',temp,0,light,moisture,ec)

class DecodeTests(unittest.TestCase):
    def test_confirmed_corrupt_frame_masks_all_metrics_but_keeps_source(self):
        from services.light_quality import mask_corrupted_soil
        raw=frame(light=136331264,moisture=0,ec=4).hex()
        row=(1,'2026-11-04T03:13:00',19.5,0,136331264,4,raw,1)
        masked,ids=mask_corrupted_soil([row])
        self.assertEqual(masked[0][2:6],(None,None,None,None))
        self.assertEqual(ids,[1]);self.assertEqual(row[2],19.5)

    def test_balcony_and_signed_temperature(self):
        for module in (pc, pi):
            row=module.decoder_entree_historique(frame(temp=-35))
            self.assertEqual((row['temperature'],row['luminosite']),(-3.5,17000))
        self.assertEqual(live(direct(temp=-35))[:4],(-3.5,18,17000,52))

    def test_boundary_and_zero_fields_are_not_automatically_faults(self):
        for module in (pc,pi):
            for light in (0,200000,300000):
                row=module.decoder_entree_historique(frame(light=light,moisture=0,ec=0))
                self.assertEqual(row['luminosite'],light)
        self.assertEqual(live(direct(light=0,moisture=0,ec=0))[1:4],(0,0,0))

    def test_invalid_whole_frames(self):
        invalid=[bytes(16),b'\xff'*16,b'bad',frame(light=136331264,moisture=0,ec=4),
                 frame(light=300001),frame(ec=5001),frame(moisture=101),frame(temp=601)]
        for module in (pc,pi):
            for raw in invalid:
                with self.subTest(module=module.__name__,raw=raw.hex()):
                    with self.assertRaises(ValueError): module.decoder_entree_historique(raw)

    def test_live_validation_matches_both_live_paths(self):
        for raw in (bytes(16),b'\xff'*16,direct(light=136331264),direct(ec=5001)):
            with self.assertRaises(ValueError):live(raw)
        source=(ROOT/'_app/capteurs/miflora.py').read_text(encoding='utf-8')
        self.assertEqual(source.count('mesure = decoder_mesure_directe(data)'),2)
        combined=source[source.index('async def lire_mesure_et_historique'):source.index('async def lire_mesure(')]
        self.assertLess(combined.index('historique = await lire_historique'),combined.index('await client.write_gatt_char'))

    def test_importer_cannot_bypass_decoder(self):
        clock={'pc_before_utc':'2026-11-25T12:00:00+00:00','pc_after_utc':'2026-11-25T12:00:01+00:00',
               'raw_hex':struct.pack('<I',10000).hex()}
        export={'status':'complete','clock_before':clock,'entries':[{'raw_hex':frame().hex()}]}
        self.assertEqual(preparer(export)[0][3],17000)
        export['entries'][0]['raw_hex']=frame(light=136331264,moisture=0,ec=4).hex()
        with self.assertRaises(ValueError):preparer(export)

class ProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_future_or_repeated_counter_stops_without_acknowledgement(self):
        from types import SimpleNamespace
        for module in (pc,pi):
            for values in ([10001], [9000,9000], [9001,9000]):
                commands=[]
                async def write(uuid,payload,response=True):commands.append(bytes(payload))
                async def read(uuid):
                    if uuid==module.TIME:return struct.pack('<I',10000)
                    command=commands[-1]
                    if command[0]==0xa0:return struct.pack('<H',len(values))
                    return frame(seconds=values[command[1]+256*command[2]])
                with patch.object(module.asyncio,'sleep',return_value=None):
                    result=await module.lire_historique(SimpleNamespace(read_gatt_char=read,write_gatt_char=write),'fictional')
                self.assertEqual(result['status'],'partial')
                self.assertEqual(len(result['entries']),len(values)-1)
                self.assertIsNotNone(result['errors'][0]['raw_hex'])

    async def test_invalid_raw_is_reported_and_no_delete_command_sent(self):
        from types import SimpleNamespace
        bad=frame(light=136331264,moisture=0,ec=4)
        for module in (pc,pi):
            commands=[]
            async def write(uuid,payload,response=True):commands.append(bytes(payload))
            async def read(uuid):
                if uuid==module.TIME:return struct.pack('<I',10000)
                return b'\x01\x00' if commands[-1][0]==0xa0 else bad
            client=SimpleNamespace(read_gatt_char=read,write_gatt_char=write)
            with patch.object(module.asyncio,'sleep',return_value=None):
                result=await module.lire_historique(client,'fictional')
            self.assertEqual(result['entries'],[])
            self.assertEqual(result['errors'][0]['raw_hex'],bad.hex())
            self.assertEqual(result['status'],'partial')
            self.assertTrue(all(cmd[0] in (0xa0,0xa1) for cmd in commands))

if __name__=='__main__':unittest.main()
