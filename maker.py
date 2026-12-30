#!/usr/bin/env python3
"""Biryado Mobile Maker: build an Android APK from a matching Steam demo."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

# Prebuilt Unity Android base (runtime and assets; the demo supplies the DLL and audio banks).
DEFAULT_BASE_URL = 'https://github.com/figurophobia/biryado-mobile-maker/releases/latest/download/biryado-mobile-maker'
BASE_SHA256 = '8949a2ee2803612cd19af9ce5577d32f1699934e0049d875943f1bb0309508c2'


def locate(folder):
    if folder:
        root = Path(folder).expanduser()
        if root.is_file() and root.name.lower() in ('biryado.exe', 'biryado.x86_64'):
            root = root.parent
        for data in (root, root / 'Biryado_Data',
                     root / 'Biryado Demo/Biryado_Data',
                     root / 'common/Biryado Demo/Biryado_Data',
                     root / 'steamapps/common/Biryado Demo/Biryado_Data'):
            if data.name == 'Biryado_Data' and data.is_dir():
                return data
        raise ValueError(f'No encuentro Biryado_Data en {root}. Comprueba la ruta de la demo.')
    roots = [Path.home() / sub for sub in (
        '.local/share/Steam', '.steam/steam', '.var/app/com.valvesoftware.Steam/.local/share/Steam')]
    if os.name == 'nt':
        roots.append(Path(os.getenv('ProgramFiles(x86)', 'C:/Program Files (x86)')) / 'Steam')
    for root in roots.copy():
        vdf = root / 'steamapps/libraryfolders.vdf'
        if vdf.is_file():
            for value in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(errors='replace')):
                roots.append(Path(value.replace('\\\\', '\\')))
    for root in roots:
        data = root / 'steamapps/common/Biryado Demo/Biryado_Data'
        if (data / 'Managed/Assembly-CSharp.dll').is_file():
            return data
    raise ValueError('No encuentro la demo. Indica la carpeta de Biryado Demo como argumento.')


def stream_digest(source, output=None, total=None):
    checksum = hashlib.sha256()
    for block in iter(lambda: source.read(512 * 1024), b''):
        checksum.update(block)
        if output is not None:
            output.write(block)
            total.update(block)
    return checksum.hexdigest()


def file_digest(path):
    with Path(path).open('rb') as source:
        return stream_digest(source)


def assemble(bundle, data, target):
    manifest = json.loads(bundle.read('manifest.json'))
    sources = manifest['sources']

    def check(name, output=None, total=None):
        with (data / name).open('rb') as source:
            actual = stream_digest(source, output, total)
        if actual != sources[name]:
            raise ValueError(f'Versión incompatible de {name}. Usa la demo de Steam correspondiente a este maker.')

    # Check validation-only inputs before writing. Hash embedded inputs as they pass.
    existing = target.exists()
    for name in sources:
        if existing or name not in manifest['parts']:
            check(name)
    if existing:
        with target.open('rb') as current:
            actual = stream_digest(current)
        if actual == manifest['apk']:
            print('APK ya verificado:', target)
            return
        raise ValueError('Ya existe otro archivo. Elige otra ruta con -o.')
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        temp = Path(tmp) / 'new.apk'
        checksum = hashlib.sha256()
        with temp.open('wb') as out:
            for part in manifest['parts']:
                if part in sources:
                    check(part, out, checksum)
                else:
                    with bundle.open(part) as source:
                        for block in iter(lambda: source.read(512 * 1024), b''):
                            checksum.update(block)
                            out.write(block)
        if checksum.hexdigest() != manifest['apk']:
            raise ValueError('Falló la verificación del APK.')
        os.replace(temp, target)
    print('APK generado y verificado:', target)


def cache_path():
    if os.name == 'nt':
        base = Path(os.getenv('LOCALAPPDATA') or Path.home() / 'AppData/Local')
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library/Caches'
    else:
        base = Path(os.getenv('XDG_CACHE_HOME') or Path.home() / '.cache')
    return base / 'biryado-mobile-maker' / 'biryado-mobile-maker'


def valid_bundle(path):
    try:
        with zipfile.ZipFile(path) as bundle:
            manifest = json.loads(bundle.read('manifest.json'))
        return (isinstance(manifest.get('parts'), list)
                and isinstance(manifest.get('sources'), dict)
                and isinstance(manifest.get('apk'), str))
    except (KeyError, ValueError, OSError, zipfile.BadZipFile):
        return False


def expected_sha():
    return os.getenv('BIRYADO_BASE_SHA256', BASE_SHA256).strip().lower()


def matches_expected(path, expected):
    return not expected or file_digest(path) == expected


def download_bundle(url, target, expected):
    import urllib.request
    target.parent.mkdir(parents=True, exist_ok=True)
    print('Descargando base Android:', url)
    fd, name = tempfile.mkstemp(prefix='.download.', dir=target.parent)
    try:
        request = urllib.request.Request(url, headers={'User-Agent': 'Biryado-Mobile-Maker'})
        with os.fdopen(fd, 'wb') as out, urllib.request.urlopen(request, timeout=60) as response:
            while True:
                block = response.read(512 * 1024)
                if not block:
                    break
                out.write(block)
        temp = Path(name)
        if expected and file_digest(temp) != expected:
            raise ValueError('La base descargada no coincide con el SHA-256 esperado.')
        if not valid_bundle(temp):
            raise ValueError('La base descargada no es un paquete Android válido.')
        os.replace(temp, target)
        target.chmod(0o600)
        print(f'Base descargada ({target.stat().st_size / (1024 * 1024):.1f} MB):', target)
    except OSError as exc:
        Path(name).unlink(missing_ok=True)
        raise ValueError(f'No pude descargar el paquete base desde {url}: {exc}') from exc
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def resolve_bundle(root, explicit):
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise ValueError(f'No existe el paquete base: {path}')
        if not valid_bundle(path):
            raise ValueError(f'El paquete base no es válido: {path}')
        return path
    candidates = []
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        candidates.append(Path(meipass) / 'biryado-mobile-maker')
    candidates.extend([root / 'private/biryado-mobile-maker', root / 'biryado-mobile-maker'])
    if not getattr(sys, 'frozen', False):
        candidates.extend([root.parent / 'biryado-touch/Builds/biryado-mobile-maker',
                           Path.home() / 'Projects/biryado-touch/Builds/biryado-mobile-maker'])
    cache = cache_path()
    expected = expected_sha()
    for path in candidates:
        if path.is_file() and valid_bundle(path):
            return path
    if cache.is_file() and valid_bundle(cache) and matches_expected(cache, expected):
        return cache
    url = os.getenv('BIRYADO_BASE_URL', DEFAULT_BASE_URL).strip()
    if not url:
        return None
    download_bundle(url, cache, expected)
    return cache


def pick_demo(initial):
    if os.name == 'nt':
        from tkinter import filedialog
        return filedialog.askdirectory(title='Selecciona Biryado Demo', initialdir=str(initial),
                                       mustexist=True)
    result = subprocess.run(['zenity', '--file-selection', '--directory',
                             '--title=Selecciona Biryado Demo', '--filename=' + str(initial) + '/'],
                            stdout=subprocess.PIPE, text=True)
    if result.returncode == 1:
        return ''
    if result.returncode:
        raise ValueError('Zenity no pudo abrir el selector. Usa la terminal.')
    return result.stdout.rstrip('\n')


def notify(message, error=False):
    if os.name == 'nt':
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, 'Biryado Mobile Maker', 16 if error else 64)
    else:
        subprocess.run(['zenity', '--title=Biryado Mobile Maker', '--error' if error else '--info',
                        '--no-markup', '--text=' + message])


def main():
    parser = argparse.ArgumentParser(description='Biryado Mobile Maker · uso local')
    parser.add_argument('demo', nargs='?', help='Carpeta de la demo, ejecutable o biblioteca de Steam')
    parser.add_argument('-o', '--output', type=Path, help='Ruta del APK')
    parser.add_argument('--gui', action='store_true', help='Seleccionar la carpeta de la demo')
    parser.add_argument('--bundle', type=Path, help='Paquete base local (normalmente no hace falta)')
    args = parser.parse_args()
    frozen = getattr(sys, 'frozen', False)
    root = Path(sys.executable if frozen else __file__).resolve().parent
    gui = args.gui or (frozen and len(sys.argv) == 1)
    target = args.output or root / 'Biryado.apk'
    try:
        if gui and not args.demo:
            try:
                initial = locate(None).parent
            except (ValueError, OSError):
                initial = Path.home()
            args.demo = pick_demo(initial)
            if not args.demo:
                return
        data = locate(args.demo)
        print('Demo:', data)
        tool = resolve_bundle(root, args.bundle)
        if not tool:
            raise ValueError('Falta el paquete Android base en private/biryado-mobile-maker. '
                             'Usa el ejecutable de una release o define BIRYADO_BASE_URL.')
        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(tool) as bundle:
            assemble(bundle, data, target)
        if gui:
            notify('APK listo\n' + str(target))
    except (ValueError, KeyError, OSError, ImportError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        if gui:
            try:
                notify(str(exc), error=True)
            except OSError:
                pass
        sys.exit(f'Error: {exc}')


if __name__ == '__main__':
    main()
