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
from unittest.mock import patch

import maker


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

    def invoke(self, success, *args):
        repo = Path(__file__).resolve().parent
        command = [sys.executable, repo / 'maker.py']
        if os.getenv('TEST_PACKAGED') == '1':
            command = [repo / 'dist' / ('BiryadoMaker.exe' if os.name == 'nt' else 'BiryadoMaker')]
        result = subprocess.run([*command, self.root, '--bundle', self.bundle, '-o', self.target, *args],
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
        with patch.object(Path, 'home', return_value=self.root), patch.dict(
                os.environ, LOCALAPPDATA=str(self.root), XDG_CACHE_HOME=str(self.root / '.cache')):
            self.cache = maker.cache_path()
        env = dict(os.environ, LOCALAPPDATA=str(self.root), HOME=str(self.root), USERPROFILE=str(self.root),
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
        cache = self.cache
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
        self.assertFalse(self.cache.exists())

    def test_embedded_bundle_is_used(self):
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
        with patch.object(sys, 'argv', ['maker.py', '--gui', '--bundle', str(self.bundle)]), \
                patch.dict(os.environ, {'BIRYADO_PROJECT': ''}), \
                patch.object(maker, 'pick_demo', return_value=''), \
                patch.object(maker, 'assemble') as assemble:
            maker.main()
            assemble.assert_not_called()

    def test_check(self):
        self.invoke(True, '--check')
        (self.data / 'sample').write_bytes(b'wrong')
        self.invoke(False, '--check')
        self.assertFalse(self.target.parent.exists())

    def test_steam_library(self):
        library = self.root / 'Steam Games'
        data = library / 'steamapps/common/Biryado Demo/Biryado_Data'
        (data / 'Managed').mkdir(parents=True)
        (data / 'Managed/Assembly-CSharp.dll').touch()
        steam = self.root / 'steamapps'
        steam.mkdir()
        (steam / 'libraryfolders.vdf').write_text(
            '"path" ' + json.dumps(str(library), ensure_ascii=False), encoding='utf-8')
        with patch.object(maker, 'steam_roots', return_value=[self.root]):
            self.assertEqual(maker.locate(None), data)

    def test_mac_steam(self):
        with patch.object(sys, 'platform', 'darwin'):
            self.assertEqual(next(maker.steam_roots()), Path.home() / 'Library/Application Support/Steam')
            with patch.object(maker, 'tk_dialog', return_value='') as dialog:
                self.assertEqual(maker.pick_demo(self.root), '')
                dialog.assert_called_once()

    def test_adb_install(self):
        with patch.object(shutil, 'which', return_value='adb'), patch.object(subprocess, 'run') as run:
            maker.install_apk(self.target, 'device')
            run.assert_called_once_with(
                ['adb', '-s', 'device', 'install', '-r', str(self.target.resolve())], check=True)

    def test_install_requires_verified_apk(self):
        (self.data / 'sample').write_bytes(b'wrong')
        with patch.object(sys, 'argv', ['maker', str(self.root), '--bundle', str(self.bundle),
                                        '-o', str(self.target), '--install']), \
                patch.object(maker, 'install_apk') as install, self.assertRaises(SystemExit):
            maker.main()
        install.assert_not_called()

    def test_portable_offline_folder(self):
        repo = self.root / 'repo'
        repo.mkdir()
        shutil.copyfile(self.bundle, repo / 'biryado-mobile-maker')
        result = self.standalone(self.data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((repo / 'Biryado.apk').read_bytes(), self.expected)
        self.assertFalse(self.cache.exists())

    @unittest.skipUnless(sys.platform == 'linux', 'Linux Unity toolchain')
    def test_isolated_unity_inputs(self):
        import build_from_source as build
        project = self.root / 'trusted'
        work = self.root / 'work'
        work.mkdir()
        (project / 'scripts').mkdir(parents=True)
        for script in ('build.sh', 'verify.py', 'pack_maker.py', 'maker.py'):
            (project / 'scripts' / script).touch()
        for folder in ('Assets', 'Packages', 'ProjectSettings', 'Library'):
            (project / build.UNITY / folder).mkdir(parents=True)
        (project / 'Builds').mkdir()
        (project / 'Builds/BiryadoTouch.apk').write_bytes(b'old')
        (self.data / 'Managed').mkdir()
        (self.data / 'Managed/Assembly-CSharp.dll').write_bytes(b'dll')
        (self.data / 'StreamingAssets').mkdir()
        bank = self.data / 'StreamingAssets/Master.bank'
        bank.write_bytes(b'bad')
        with patch.object(build, 'DLL_SHA256', sha(b'dll')), \
                patch.object(build, 'BANKS', {'Master.bank': sha(b'audio')}):
            with self.assertRaises(ValueError):
                build.prepare(project, work, self.data)
            bank.write_bytes(b'audio')
            build.prepare(project, work, self.data)
        self.assertEqual((work / build.UNITY / 'Assets/StreamingAssets/Master.bank').read_bytes(), b'audio')
        self.assertFalse((work / 'Builds').exists())
        self.assertFalse((work / build.UNITY / 'Library').exists())

    def test_native_mac_layout(self):
        library = self.root / 'Steam Library'
        demo = library / 'steamapps/common/Biryado Demo'
        app = demo / 'Biryado.app'
        data = app / 'Contents/Resources/Data'
        data.parent.mkdir(parents=True)
        self.data.rename(data)
        (data / 'Managed').mkdir()
        (data / 'Managed/Assembly-CSharp.dll').touch()
        with patch.object(maker, 'steam_roots', return_value=[library]):
            for location in (None, library, demo, app, data):
                with self.subTest(location=location):
                    self.assertEqual(maker.locate(location), data)
            with patch.object(sys, 'argv', ['maker', '--gui']), \
                    patch.object(maker, 'pick_demo', return_value='') as picker:
                maker.main()
                picker.assert_called_once_with(demo)
        with zipfile.ZipFile(self.bundle) as bundle:
            maker.assemble(bundle, maker.locate(demo), self.root / 'mac.apk')
        self.assertEqual((self.root / 'mac.apk').read_bytes(), self.expected)

    def test_double_click_secondary_mac_library(self):
        library = self.root / 'Steam Games'
        config = self.root / 'config'
        config.mkdir()
        (config / 'libraryfolders.vdf').write_text(
            '"path" ' + json.dumps(str(library), ensure_ascii=False), encoding='utf-8')
        apps = library / 'steamapps'
        data = apps / 'common/Custom Demo' / maker.MAC_DATA
        data.parent.mkdir(parents=True)
        self.data.rename(data)
        (apps / 'appmanifest_5018420.acf').write_text('"installdir" "Custom Demo"')
        stale = self.root / 'steamapps/common/Biryado Demo/Biryado_Data'
        for folder in (stale, data):
            (folder / 'Managed').mkdir(parents=True)
            (folder / 'Managed/Assembly-CSharp.dll').touch()
        (stale / 'version').write_bytes(b'wrong')
        self.assertEqual(maker.locate(library), data)
        with patch.object(maker, 'steam_roots', return_value=[self.root]), \
                patch.object(sys, 'frozen', True, create=True), \
                patch.object(sys, 'argv', ['maker']), patch.object(Path, 'home', return_value=self.root), \
                patch.object(maker, 'resolve_bundle', return_value=self.bundle), \
                patch.object(maker, 'pick_demo') as picker, patch.object(maker, 'notify') as notify:
            maker.main()
            picker.assert_not_called()
            notify.assert_called_once()
        self.assertEqual((self.root / 'Downloads/Biryado.apk').read_bytes(), self.expected)

    def test_double_click_manual_fallback(self):
        with patch.object(maker, 'steam_roots', return_value=[]), \
                patch.object(sys, 'frozen', True, create=True), \
                patch.object(sys, 'argv', ['maker']), patch.object(Path, 'home', return_value=self.root), \
                patch.object(maker, 'resolve_bundle', return_value=self.bundle), \
                patch.object(maker, 'pick_demo', return_value=str(self.data)) as picker, \
                patch.object(maker, 'notify'):
            maker.main()
            picker.assert_called_once_with(self.root)
        self.assertEqual((self.root / 'Downloads/Biryado.apk').read_bytes(), self.expected)

    def test_incompatible_auto_demo(self):
        (self.data / 'sample').write_bytes(b'incompatible')
        with zipfile.ZipFile(self.bundle) as bundle, self.assertRaisesRegex(ValueError, 'sample'):
            maker.compatible_demo([self.data], bundle)

    def test_only_known_validation_dlls_are_interchangeable(self):
        dll = self.data / maker.DEMO_DLL
        dll.parent.mkdir()
        dll.write_bytes(b'mac')
        with patch.object(maker, 'DEMO_DLL_HASHES', {sha(b'linux'), sha(b'mac')}):
            maker.check_source(self.data, maker.DEMO_DLL, sha(b'linux'))
            with self.assertRaises(ValueError):
                maker.check_source(self.data, maker.DEMO_DLL, sha(b'unrelated'))
            with self.assertRaises(ValueError):
                with tempfile.TemporaryFile() as output:
                    maker.check_source(self.data, maker.DEMO_DLL, sha(b'linux'), output, hashlib.sha256())
            dll.write_bytes(b'unknown')
            with self.assertRaises(ValueError):
                maker.check_source(self.data, maker.DEMO_DLL, sha(b'linux'))
