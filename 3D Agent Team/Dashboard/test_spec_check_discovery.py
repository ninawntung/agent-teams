import json
import tempfile
import unittest
from pathlib import Path

from spec_check import discover_dxf


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cad = self.root / 'Booth' / '03 CAD'
        self.cad.mkdir(parents=True)

    def file(self, name):
        p = self.cad / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.touch()
        return p

    def index(self, path):
        p = self.root / 'AI Agent Info' / 'project-index.json'
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({'CAD master': {'path': str(path)}}))

    def test_authoritative_nested_beats_newer_file(self):
        dwg = self.file('v04/demo-booth-v04.dwg')
        dxf = self.file('v04/demo-booth-v04.dxf')
        self.file('v10/demo-booth-v10.dxf')
        self.index(dwg)
        self.assertEqual(discover_dxf(self.root, {'drawing': str(dwg.relative_to(self.root))}), dxf)

    def test_asdrawn_only(self):
        dwg = self.file('v02/demo-booth-v02.dwg')
        dxf = self.file('v02/demo-booth-v02.dxf')
        self.assertEqual(discover_dxf(self.root, {'drawing': str(dwg)}), dxf)

    def test_numeric_latest_and_ignore_archives(self):
        self.file('v09/demo-booth-v09.dxf')
        dxf = self.file('v10/demo-booth-v10.dxf')
        self.file('v11/_archive/demo-booth-v11.dxf')
        self.file('v99/demo-booth-v99-failed.dxf')
        self.file('_archive/demo-booth-v99.dxf')
        self.assertEqual(discover_dxf(self.root, {}), dxf)

    def test_legacy_numeric_order(self):
        self.file('demo-booth-v9.dxf')
        dxf = self.file('demo-booth-v10.dxf')
        self.assertEqual(discover_dxf(self.root, {}), dxf)

    def test_missing_current_does_not_fall_back(self):
        self.file('demo-booth-v01.dxf')
        self.index(self.cad / 'v04/demo-booth-v04.dwg')
        with self.assertRaisesRegex(ValueError, 'Missing current'):
            discover_dxf(self.root, {})

    def test_missing_sibling_does_not_fall_back(self):
        dwg = self.file('v04/demo-booth-v04.dwg')
        self.file('demo-booth-v01.dxf')
        with self.assertRaisesRegex(ValueError, 'Missing current'):
            discover_dxf(self.root, {'drawing': str(dwg)})

    def test_archive_declaration_is_rejected(self):
        dwg = self.file('v04/_archive/demo-booth-v04.dwg')
        self.file('v04/_archive/demo-booth-v04.dxf')
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            discover_dxf(self.root, {'drawing': str(dwg)})

    def test_conflicting_declarations(self):
        for v in ('v01', 'v02'):
            self.file(f'{v}/demo-booth-{v}.dwg')
            self.file(f'{v}/demo-booth-{v}.dxf')
        self.index(self.cad / 'v01/demo-booth-v01.dwg')
        with self.assertRaisesRegex(ValueError, 'disagree'):
            discover_dxf(self.root, {'drawing': str(self.cad / 'v02/demo-booth-v02.dwg')})


if __name__ == '__main__':
    unittest.main()
