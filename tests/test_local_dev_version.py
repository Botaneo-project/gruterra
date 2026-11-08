"""Regression: navigation development must not offer the earlier archive."""
import ast,json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'_app'))
import botaneo_update as update

class LocalDevelopmentVersionTests(unittest.TestCase):
    def test_about_reads_the_same_version_file_as_updater(self):
        tree=ast.parse((ROOT/'_app/interface.py').read_text(encoding='utf-8'))
        assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='APP_VERSION' for x in n.targets))
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'_app').mkdir();(root/'VERSION').write_text('0.1.8-dev\n')
            env={'botaneo_update':update,'Path':Path,'__file__':str(root/'_app/interface.py')}
            exec(compile(ast.Module(body=[assignment],type_ignores=[]),'version_assignment','exec'),env)
            self.assertEqual(env['APP_VERSION'],update.lire_version_locale(root));self.assertEqual(env['APP_VERSION'],'0.1.8-dev')
    def test_older_archive_is_not_an_update_and_future_release_still_is(self):
        for remote,expected in (('0.1.7-dev','locale_plus_recente'),('0.1.8-dev','a_jour'),('0.1.8','version_stable_disponible'),('0.1.9-dev','mise_a_jour_disponible')):
            status=update.comparer_versions('0.1.8-dev',remote)
            self.assertEqual(status['statut'],expected);self.assertFalse(status['application_autorisee'])
    def test_published_manifest_cannot_downgrade_development(self):
        data=json.loads((ROOT/'version_manifest.json').read_text(encoding='utf-8'))
        local=(ROOT/'VERSION').read_text().strip()
        result=update.comparer_versions(local,data['version'])
        self.assertIn(result['statut'],('locale_plus_recente','a_jour'))
        self.assertFalse(result['application_autorisee'])
        if data.get('mise_a_jour_automatique'):
            self.assertTrue(data.get('archive_url','').startswith('https://'))
            self.assertRegex(data.get('sha256',''),r'^[0-9a-fA-F]{64}$')
