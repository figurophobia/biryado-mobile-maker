"""CLI tests using only synthetic inputs."""
import hashlib
import json
from pathlib import Path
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
        manifest = dict(sources={k: sha(v) for k,v in inputs.items()},
                        parts=['first','sample','last'], apk=sha(self.expected))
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
