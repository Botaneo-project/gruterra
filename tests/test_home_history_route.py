import ast
import unittest
from pathlib import Path
from unittest.mock import Mock

SOURCE = Path(__file__).resolve().parents[1] / '_app' / 'interface.py'


class HomeHistoryRouteTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'historique_depuis_accueil')
        self.env = {name: Mock() for name in ('ouvrir_vue_plantes', 'consulter_plante_integree',
                    'plante_a_historique_mesures', 'ouvrir_historique', 'afficher_raccourcis_historique')}
        self.env.update(root=object(), synchroniser=object())
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(SOURCE), 'exec'), self.env)

    def test_integrated_history_opens_for_selected_plant(self):
        self.env['consulter_plante_integree'].return_value = True
        self.env['historique_depuis_accueil'](7)
        self.env['ouvrir_vue_plantes'].assert_called_once_with()
        self.env['consulter_plante_integree'].assert_called_once_with(7, 'history')
        self.env['ouvrir_historique'].assert_not_called()

    def test_filtered_plant_keeps_history_fallback(self):
        self.env['consulter_plante_integree'].return_value = False
        self.env['plante_a_historique_mesures'].return_value = True
        self.env['historique_depuis_accueil'](7)
        self.env['ouvrir_historique'].assert_called_once_with(self.env['root'], 7, self.env['synchroniser'])

    def test_filtered_plant_without_data_shows_alternatives(self):
        self.env['consulter_plante_integree'].return_value = False
        self.env['plante_a_historique_mesures'].return_value = False
        self.env['historique_depuis_accueil'](7)
        self.env['afficher_raccourcis_historique'].assert_called_once_with(7)
