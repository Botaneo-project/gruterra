import asyncio,json,os,sys,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from sensor_discovery import ble_candidates,discover_ble,discover_ha

class DiscoveryTests(unittest.TestCase):
    def test_ble_candidates_deduplicate_and_do_not_infer_support_from_service(self):
        def ad(name,address):return NS(name=name,address=address),NS(local_name=name,service_uuids=['fe95'])
        rows=ble_candidates({'a':ad('Flower care','AA:BB:CC:00:00:01'),'b':ad('Flower care','AA:BB:CC:00:00:01'),'c':ad('Other','AA:BB:CC:00:00:02')},['AA:BB:CC:00:00:01'])
        self.assertEqual(len(rows),2);self.assertTrue(rows[0]['occupied']);self.assertFalse(rows[1]['supported'])
    def test_demo_ble_and_ha_never_contact_devices(self):
        with patch.dict(os.environ,{'BOTANEO_DEMO':'1'}),patch('bleak.BleakScanner.discover') as scan:
            self.assertEqual(len(asyncio.run(discover_ble())),1)
            request=Mock();self.assertTrue(discover_ha({},request)['ok']);scan.assert_not_called();request.assert_not_called()
    def response(self,payload,status=200):
        response=Mock(status_code=status);response.iter_content.return_value=[json.dumps(payload).encode()];return response
    def config(self):return {'base_url':'http://192.168.1.2:8123','access_token':'fictional-discovery-fixture'}
    def test_ha_discovery_filters_units_and_keeps_soil_separate(self):
        response=self.response([{'entity_id':'sensor.air','attributes':{'device_class':'humidity','unit_of_measurement':'%'}},{'entity_id':'sensor.soil','attributes':{'device_class':'moisture','unit_of_measurement':'%'}},{'entity_id':'sensor.light','attributes':{'device_class':'illuminance','unit_of_measurement':'lx'}},{'entity_id':'sensor.unsupported','attributes':{'device_class':'temperature','unit_of_measurement':'other'}}])
        with patch.dict(os.environ,{'BOTANEO_DEMO':'0'}):
            request=Mock(return_value=response);result=discover_ha(self.config(),request)
        self.assertEqual([r['metric'] for r in result['rows']],['air_humidity','soil_moisture','illuminance'])
        self.assertFalse(request.call_args.kwargs['allow_redirects']);response.close.assert_called_once()
        self.assertNotIn('fictional-discovery-fixture',repr(result))
    def test_ha_failure_codes_exclude_exception_details(self):
        with patch.dict(os.environ,{'BOTANEO_DEMO':'0'}):
            result=discover_ha(self.config(),Mock(side_effect=RuntimeError('private-content')))
        self.assertFalse(result['ok']);self.assertNotIn('private-content',repr(result))
    def test_ha_rejects_oversized_response(self):
        response=self.response([]);response.iter_content.return_value=[b'x'*(2*1024*1024+1)]
        with patch.dict(os.environ,{'BOTANEO_DEMO':'0'}):result=discover_ha(self.config(),Mock(return_value=response))
        self.assertFalse(result['ok']);response.close.assert_called_once()
    def test_ha_refuses_public_plain_http_without_network(self):
        request=Mock()
        with patch.dict(os.environ,{'BOTANEO_DEMO':'0'}):result=discover_ha({**self.config(),'base_url':'http://example.com'},request)
        self.assertFalse(result['ok']);request.assert_not_called()
    def test_ha_unauthorized_is_not_empty_success(self):
        response=self.response([],401)
        with patch.dict(os.environ,{'BOTANEO_DEMO':'0'}):result=discover_ha(self.config(),Mock(return_value=response))
        self.assertFalse(result['ok']);self.assertEqual(result['status'],401)
