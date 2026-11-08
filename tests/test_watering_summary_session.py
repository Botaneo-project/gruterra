import ast
import sys
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from i18n import traduire_courant as t,utiliser_langue
from database import construire_sessions_arrosage


class SummarySessionTest(unittest.TestCase):
    def test_copy_reports_session_total_and_starts_at_first_fraction(self):
        path=Path(__file__).resolve().parents[1]/'_app'/'interface.py'
        tree=ast.parse(path.read_text(encoding='utf-8'))
        names=('generer_texte_analyse_plante','formater_session_arrosage','date_debut_session_iso')
        code=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[])
        a=(1,1,'2026-10-20T22:07:53',30,'normal',None,None,None,None,None,0,None)
        b=(2,1,'2026-10-20T22:18:59',40,'normal',None,None,None,None,None,0,None)
        session=construire_sessions_arrosage([a,b])[0]
        db=SimpleNamespace(get_plante=lambda pid:(1,'Fixture','Species','Room','Zone'),
            get_mesures=lambda **kw:[],get_dernier_arrosage=lambda pid:b,
            get_arrosages_plante=lambda pid,limite:[b,a],
            get_sessions_arrosage_plante=lambda pid,limite:[session],
            get_journal_plante=lambda pid,limite:[])
        resumen=Mock(return_value={})
        env={'database':db,'t':t,'datetime':datetime,'timedelta':timedelta,
             'obtenir_capteur_plante':lambda pid:None,'formater_date':str,
             '_ajouter_contexte_lumiere_export':lambda *args:None,
             '_ajouter_resume_export':lambda *args:None,'_resume_mesures_export':resumen,
             '_date_locale_depuis_mesure':datetime.fromisoformat,
             'analyser_apres_arrosage':lambda pid:None,'texte_interface_utf8_sur':str}
        exec(compile(code,'fixture','exec'),env)
        with utiliser_langue('fr'):text=env['generer_texte_analyse_plante'](1)
        self.assertIn('70 ml',text);self.assertIn('30 ml',text);self.assertIn('40 ml',text)
        self.assertEqual(resumen.call_args_list[-1].args[1],datetime(2026,10,20,22,7,53))
