import json
import tempfile
import unittest
from pathlib import Path

import app
import live_status


HIDDEN = {'blender_render', 'threejs_preview', 'freecad_modeler', 'revit_bim'}


class SimplifiedWorkflowTests(unittest.TestCase):
    def test_active_roles_and_historical_profiles(self):
        self.assertTrue(HIDDEN.isdisjoint(app.all_roles()))
        self.assertTrue(HIDDEN <= set(app.load_roles()))
        self.assertIn('rendering_consultant', app.all_roles())
        self.assertTrue(HIDDEN.isdisjoint(c['agent'] for c in live_status.board()['cards']))

    def test_rendered_selector_omits_retired_roles(self):
        with app.app.app_context():
            html = app.render_template('index.html', token='test', roles=app.all_roles())
        for role in HIDDEN:
            self.assertNotIn("['" + role + "',", html)
        self.assertIn("['autocad_drafter',", html)

    def test_prompt_stops_after_cad(self):
        prompt = app.coordinator_prompt('Requests/test')
        self.assertIn('After G4 proceed directly to Nina release G5', prompt)
        self.assertNotIn('Stage 11 SketchUp Builder builds', prompt)
        for gate in ('G1', 'G2', 'GL', 'G3', 'G4', 'G5', 'spec_check'):
            self.assertIn(gate, prompt)

    def test_pipeline_keeps_cad_review_and_no_post_cad_model(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cad = root / 'Booth/03 CAD/v05'
            cad.mkdir(parents=True)
            (cad / 'test-booth-v05.dwg').touch()
            reviews = root / 'Booth/Reviews'
            reviews.mkdir()
            (reviews / 'cad-spec_check-r3.md').write_text('Verdict: REVISE')
            legacy = root / 'Booth/00 Preview/v01'
            legacy.mkdir(parents=True)
            (legacy / 'index.html').touch()
            stages = live_status.pipeline(root)['stages']
            self.assertEqual([s['stage'] for s in stages], ['direction', 'layout', 'concept', 'cad', 'release'])
            self.assertEqual(stages[3]['files'], 1)
            self.assertEqual(stages[3]['state'], 'in review')
            self.assertEqual(stages[3]['round'], 3)
            self.assertEqual(stages[4]['state'], 'not started')
            self.assertEqual(stages[3]['reviews'][0]['verdict'], 'REVISE')

    def test_technical_pass_is_not_release_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            reviews = Path(temp) / 'Booth/Reviews'
            reviews.mkdir(parents=True)
            (reviews / 'cad-spec_check-r1.md').write_text('Verdict: PASS')
            stages = live_status.pipeline(temp)['stages']
            self.assertEqual(stages[-1]['state'], 'waiting for Nina')
            self.assertIn('G4', stages[-1]['gate'])
            self.assertIn('G5', stages[-1]['gate'])


if __name__ == '__main__':
    unittest.main()
