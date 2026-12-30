"""Only disposable synthetic exports are used for Android update and recovery checks."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_export_restore import FILE, server

source = Path(__file__).resolve().parents[1] / 'android/app/src/main/python/desk_android.py'
spec = importlib.util.spec_from_file_location('updates_bridge', source)
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)


class UpdateBackup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / 'update-backups'
        prepared = patch.object(bridge, 'prepare', return_value=server)
        prepared.start()
        self.addCleanup(prepared.stop)
        server.import_export_file(FILE)

    def test_backup_survives_program_replacement_and_is_importable(self):
        before = server.export_portfolio()
        name = bridge.update_backup(self.root, 16, 17)
        path = self.folder / name
        saved = json.loads(path.read_bytes())
        self.assertEqual(saved['data'], before['data'])
        self.assertEqual(saved['preferences'], before['preferences'])
        self.assertEqual(saved['drawings'], before['drawings'])
        self.assertEqual(server.export_portfolio()['data'], before['data'])
        # Unpack the next program over a disposable previous installation.
        (self.root / 'desk').mkdir()
        (self.root / 'desk' / 'VERSION').write_text('previous')
        with bridge.zipfile.ZipFile(self.root / 'desk.zip', 'w') as archive:
            archive.writestr('VERSION', 'next')
        with patch.object(bridge, '__file__', str(self.root / 'desk_android.py')):
            self.assertEqual((bridge.unpack(self.root) / 'VERSION').read_text(), 'next')
        server.import_export_file({**FILE, 'data': {**FILE['data'], 'alerts': [], 'positions': []}})
        bridge.update_backup(self.root, 17, 18)
        self.assertEqual(len(list(self.folder.glob('*.json'))), 2)
        server.import_export_file(json.loads(path.read_bytes()))
        self.assertEqual(server.export_portfolio()['data']['positions'][0]['symbol'], 'AAA')
        self.assertEqual(server.export_portfolio()['data']['alerts'][0]['level'], 3)

    def test_downgrade_invalid_snapshot_and_storage_failure(self):
        name = bridge.update_backup(self.root, 16, 17)
        snapshot = (self.folder / name).read_bytes()
        with self.assertRaises(ValueError):
            bridge.update_backup(self.root, 16, 15)
        with patch.object(server, 'export_portfolio', return_value={}), self.assertRaises(server.HTTPException):
            bridge.update_backup(self.root, 16, 17)
        with patch.object(bridge.os, 'fsync', side_effect=OSError), self.assertRaises(OSError):
            bridge.update_backup(self.root, 16, 17)
        self.assertEqual([p.read_bytes() for p in self.folder.glob('*.json')], [snapshot])
        self.assertEqual(server.export_portfolio()['data']['positions'][0]['symbol'], 'AAA')
