"""CLI tests using only synthetic inputs."""
import hashlib
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


class MakerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bundle = self.root / 'bundle'
        self.target = self.root / 'out/test.apk'
        self.data = self.root / 'Biryado_Data'
        self.data.mkdir()
        inputs = {'version': b'1', 'sample': b'x' * 600000}
        for name, value in inputs.items():
            (self.data / name).write_bytes(value)
        self.expected = b'A' + inputs['sample'] + b'B'
        manifest = dict(sources={k: sha(v) for k, v in inputs.items()},
                        parts=['first', 'sample', 'last'], apk=sha(self.expected))
        with zipfile.ZipFile(self.bundle, 'w') as bundle:
            bundle.writestr('manifest.json', json.dumps(manifest))
            bundle.writestr('first', b'A')
            bundle.writestr('last', b'B')

    def invoke(self, success):
        result = subprocess.run([sys.executable, Path(__file__).with_name('maker.py'),
                                 self.root, '--bundle', self.bundle, '-o', self.target],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)

    def test_roundtrip(self):
        self.invoke(True)
        self.assertEqual(self.target.read_bytes(), self.expected)
        modified = self.target.stat().st_mtime_ns
        self.invoke(True)
        self.assertEqual(self.target.stat().st_mtime_ns, modified)

    def test_refuse_overwrite(self):
        self.target.parent.mkdir()
        self.target.write_bytes(b'keep')
        self.invoke(False)
        self.assertEqual(self.target.read_bytes(), b'keep')

    def test_wrong_input(self):
        (self.data / 'sample').write_bytes(b'wrong')
        self.invoke(False)
        self.assertFalse(self.target.exists())

    def test_missing_bundle(self):
        self.bundle.unlink()
        self.invoke(False)
        self.assertFalse(self.target.exists())

    def test_invalid_bundle(self):
        self.bundle.write_bytes(b'not a zip')
        self.invoke(False)
        self.assertFalse(self.target.exists())

    def standalone(self, arg, env_extra=None):
        script = self.root / 'repo/maker.py'
        script.parent.mkdir(exist_ok=True)
        shutil.copyfile(Path(__file__).with_name('maker.py'), script)
        output = script.parent / 'Biryado.apk'
        env = dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root),
                   XDG_CACHE_HOME=str(self.root / '.cache'), BIRYADO_BASE_URL='')
        if env_extra:
            env.update(env_extra)
        return subprocess.run([sys.executable, script, arg], cwd=self.root, env=env,
                              capture_output=True, text=True)

    def test_one_argument(self):
        private = self.root / 'repo/private'
        private.mkdir(parents=True)
        self.bundle.rename(private / 'biryado-mobile-maker')
        demo = self.root / 'Steam Library/steamapps/common/Biryado Demo'
        demo.mkdir(parents=True)
        self.data.rename(demo / 'Biryado_Data')
        for exe in ('Biryado.exe', 'Biryado.x86_64'):
            (demo / exe).touch()
        for arg in (demo, demo / 'Biryado_Data', demo / 'Biryado.exe',
                    demo / 'Biryado.x86_64', demo.parents[2]):
            with self.subTest(arg=arg):
                result = self.standalone(arg)
                self.assertEqual(result.returncode, 0, result.stderr)
                output = private.parent / 'Biryado.apk'
                self.assertEqual(output.read_bytes(), self.expected)
                output.unlink()

    def test_clean_checkout(self):
        result = self.standalone(self.data)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Falta el paquete Android', result.stderr)
        self.assertFalse((self.root / 'repo/Biryado.apk').exists())

    def test_bad_path(self):
        result = self.standalone(self.root / 'missing')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('No encuentro Biryado_Data', result.stderr)

    def test_download_base_and_cache_reuse(self):
        url = self.bundle.as_uri()
        env = {'BIRYADO_BASE_URL': url, 'BIRYADO_BASE_SHA256': sha(self.bundle.read_bytes())}
        result = self.standalone(self.data, env)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = self.root / 'repo/Biryado.apk'
        self.assertEqual(output.read_bytes(), self.expected)
        cache = self.root / '.cache/biryado-mobile-maker/biryado-mobile-maker'
        self.assertEqual(cache.read_bytes(), self.bundle.read_bytes())
        output.unlink()
        self.bundle.unlink()
        result = self.standalone(self.data, {'BIRYADO_BASE_URL': '', 'BIRYADO_BASE_SHA256': ''})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(output.read_bytes(), self.expected)

    def test_download_hash_mismatch(self):
        env = {'BIRYADO_BASE_URL': self.bundle.as_uri(), 'BIRYADO_BASE_SHA256': '0' * 64}
        result = self.standalone(self.data, env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('SHA-256', result.stderr)
        self.assertFalse((self.root / 'repo/Biryado.apk').exists())
        self.assertFalse((self.root / '.cache/biryado-mobile-maker/biryado-mobile-maker').exists())

    def test_embedded_bundle_is_used(self):
        import maker
        from unittest.mock import patch
        embedded_dir = self.root / 'bundle-dir'
        embedded_dir.mkdir()
        embedded = embedded_dir / 'biryado-mobile-maker'
        shutil.copyfile(self.bundle, embedded)
        exe_root = self.root / 'exe'
        exe_root.mkdir()
        env = {'HOME': str(self.root), 'XDG_CACHE_HOME': str(self.root / '.cache'),
               'BIRYADO_BASE_URL': '', 'BIRYADO_BASE_SHA256': ''}
        with patch.object(sys, '_MEIPASS', str(embedded_dir), create=True), \
                patch.dict(os.environ, env):
            self.assertEqual(maker.resolve_bundle(exe_root, None), embedded)

    def test_picker_cancel(self):
        import maker
        from unittest.mock import patch
        with patch.object(sys, 'argv', ['maker.py', '--gui', '--bundle', str(self.bundle)]), \
                patch.dict(os.environ, {'BIRYADO_PROJECT': ''}), \
                patch.object(maker, 'pick_demo', return_value=''), \
                patch.object(maker, 'assemble') as assemble:
            maker.main()
            assemble.assert_not_called()
