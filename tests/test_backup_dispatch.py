import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"raspberry"))
import tempfile,unittest
from pathlib import Path
from unittest.mock import MagicMock,patch
import backup_dispatch as b
class Tests(unittest.TestCase):
 def setUp(self):
  self.d=tempfile.TemporaryDirectory();self.base=Path(self.d.name);(self.base/'collector').mkdir();(self.base/'config').mkdir();(self.base/'collector'/'app.py').write_text('fictif');units=self.base/'.config/systemd/user';units.mkdir(parents=True);[(units/name).write_text('fictif') for name in ('botaneo-backup.service','botaneo-backup.timer','botaneo-collect.service','botaneo-collect.timer','botaneo-web.service')];self.home_patch=patch('backup_dispatch.Path.home',return_value=self.base);self.home_patch.start();self.config={'ftps':{'host':'ftp.example.invalid','username':'test-user'},'mail':{'host':'smtp.example.invalid','username':'test-user','sender':'sender@example.invalid','recipient':'recipient@example.invalid'}};self.creds={'archive-passphrase':'phrase-fictive-de-test','ftps-password':'fictional','smtp-password':'fictional'}
 def tearDown(self):self.home_patch.stop();self.d.cleanup()
 def test_missing_destination_fails_before_network(self):
  factory=MagicMock();self.config['ftps']['host']=''
  with self.assertRaises(ValueError):b.run(self.base,'program','ftps',self.creds,self.config,ftp_factory=factory)
  factory.assert_not_called()
 def test_ftps_stores_verified_ciphertext(self):
  factory=MagicMock();ftp=factory.return_value;saved={}
  def store(command,stream):saved['bytes']=stream.read()
  def read(command,writer):writer(saved['bytes'])
  ftp.storbinary.side_effect=store;ftp.retrbinary.side_effect=read
  self.assertIn('vérifiée',b.run(self.base,'program','ftps',self.creds,self.config,ftp_factory=factory));self.assertNotIn(b'fictif',saved['bytes']);ftp.prot_p.assert_called_once()
 def test_ftps_readback_mismatch_fails(self):
  factory=MagicMock();ftp=factory.return_value;ftp.retrbinary.side_effect=lambda command,writer:writer(b'wrong')
  with self.assertRaises(ValueError):b.run(self.base,'program','ftps',self.creds,self.config,ftp_factory=factory)
 def test_mail_ciphertext_and_refusal(self):
  factory=MagicMock();client=factory.return_value.__enter__.return_value;client.send_message.return_value={}
  self.assertIn('livraison non garantie',b.run(self.base,'program','mail',self.creds,self.config,smtp_factory=factory));msg=client.send_message.call_args.args[0];self.assertEqual(msg['To'],self.config['mail']['recipient'])
  self.assertNotIn(b'fictif',next(msg.iter_attachments()).get_payload(decode=True))
  client.send_message.return_value={self.config['mail']['recipient']:(550,b'no')}
  with self.assertRaises(b.smtplib.SMTPRecipientsRefused):b.run(self.base,'program','mail',self.creds,self.config,smtp_factory=factory)
if __name__=='__main__':unittest.main()
