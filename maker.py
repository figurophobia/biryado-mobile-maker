#!/usr/bin/env python3
"""Biryado Mobile Maker: build an Android APK from a matching Steam demo."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

# Prebuilt Unity Android base (runtime and assets; the demo supplies the DLL and audio banks).
DEFAULT_BASE_URL = 'https://github.com/figurophobia/biryado-mobile-maker/releases/latest/download/biryado-mobile-maker'
BASE_SHA256 = '8949a2ee2803612cd19af9ce5577d32f1699934e0049d875943f1bb0309508c2'


# Steam demo 0.62.2. The DLL is checked for compatibility and never copied into the APK.
DEMO_DLL = 'Managed/Assembly-CSharp.dll'
DEMO_DLL_HASHES = frozenset({
    '74d27f3b92cfb2947aa0bc7cbbfae2ef30042bb5d06905125b3ebcf43077ab3a',  # Linux
    '90ace4f1e4694b9049c5e370c8a9cd3c04fec17be5315c47030ecf0ef2aba8a8',  # Windows
    '2bad1764bab05a197db00bff8d3151ef4ad58353daff8a81380943884695f187',  # macOS
})


def steam_roots():
    home = Path.home()
    if sys.platform == 'win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as key:
                yield Path(winreg.QueryValueEx(key, 'SteamPath')[0])
        except OSError:
            pass
        yield Path(os.getenv('ProgramFiles(x86)', 'C:/Program Files (x86)')) / 'Steam'
    elif sys.platform == 'darwin':
        yield home / 'Library/Application Support/Steam'
    else:
        yield Path(os.getenv('XDG_DATA_HOME') or home / '.local/share') / 'Steam'
        yield home / '.steam/steam'
        yield home / '.var/app/com.valvesoftware.Steam/.local/share/Steam'
        yield home / 'snap/steam/common/.local/share/Steam'


def steam_text(path):
    try:
        return path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''


def steam_libraries(root):
    yield root
    for folder in ('steamapps', 'config'):
        config = steam_text(root / folder / 'libraryfolders.vdf')
        for value in re.findall(r'"path"\s+"([^"]+)"', config, re.I):
            yield Path(value.replace('\\\\', '\\'))


def steam_installations(apps):
    manifest = steam_text(apps / 'appmanifest_5018420.acf')
    match = re.search(r'"installdir"\s+"([^"]+)"', manifest, re.I)
    if match:
        name = match.group(1)
        if name not in ('.', '..') and not re.search(r'[/\\:\x00]', name):
            yield apps / 'common' / name
    yield apps / 'common/Biryado Demo'


MAC_DATA = Path('Biryado.app/Contents/Resources/Data')


def demo_folders(root):
    if root.name == 'Biryado_Data' or root.parts[-4:] == MAC_DATA.parts:
        yield root
    if root.name == 'Biryado.app':
        yield root / 'Contents/Resources/Data'
    for demo in (root, root / 'Biryado Demo', *steam_installations(root),
                 *steam_installations(root / 'steamapps')):
        yield demo / 'Biryado_Data'
        yield demo / MAC_DATA


def steam_demos():
    seen = set()
    for root in steam_roots():
        for library in steam_libraries(root):
            for demo in steam_installations(library / 'steamapps'):
                if demo in seen:
                    continue
                seen.add(demo)
                for data in (demo / 'Biryado_Data', demo / MAC_DATA):
                    if (data / 'Managed/Assembly-CSharp.dll').is_file():
                        yield data


def locate(folder):
    if folder:
        root = Path(folder).expanduser()
        if root.is_file() and root.name.lower() in ('biryado.exe', 'biryado.x86_64'):
            root = root.parent
        for data in demo_folders(root):
            if data.is_dir():
                return data
        raise ValueError(f'No encuentro Biryado_Data ni Biryado.app en {root}. Comprueba la ruta de la demo.')
    detected = next(steam_demos(), None)
    if detected:
        return detected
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


def check_source(data, name, expected, output=None, total=None):
    with (data / name).open('rb') as source:
        actual = stream_digest(source, output, total)
    if (name == DEMO_DLL and output is None and expected in DEMO_DLL_HASHES
            and actual in DEMO_DLL_HASHES):
        return
    if actual != expected:
        raise ValueError(f'Versión incompatible de {name}. Usa la demo de Steam correspondiente a este maker.')


def compatible_demo(candidates, bundle):
    sources = json.loads(bundle.read('manifest.json'))['sources']
    errors = []
    for data in candidates:
        try:
            for name, expected in sources.items():
                check_source(data, name, expected)
            return data
        except (ValueError, OSError) as exc:
            errors.append(f'{data}: {exc}')
    raise ValueError('No se encontró una demo compatible.\n' + '\n'.join(errors))


def choose_demo(detected):
    initial = Path.home()
    if detected:
        initial = detected.parent if detected.name == 'Biryado_Data' else detected.parents[3]
    selection = pick_demo(initial)
    return locate(selection) if selection else None


def assemble(bundle, data, target, check_only=False):
    manifest = json.loads(bundle.read('manifest.json'))
    sources = manifest['sources']

    # Check validation-only inputs before writing. Hash embedded inputs as they pass.
    existing = not check_only and target.exists()
    for name in sources:
        if check_only or existing or name not in manifest['parts']:
            check_source(data, name, sources[name])
    if check_only:
        print('Demo compatible.')
        return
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
                    check_source(data, part, sources[part], out, checksum)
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
        return (isinstance(manifest, dict)
                and isinstance(manifest.get('parts'), list)
                and bool(manifest['parts'])
                and all(isinstance(part, str) for part in manifest['parts'])
                and isinstance(manifest.get('sources'), dict)
                and bool(manifest['sources'])
                and all(isinstance(value, str) for value in manifest['sources'].values())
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
        raise ValueError(f'No pude descargar el paquete base desde {url}: {exc}. Usa --bundle con una base local.') from exc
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


def tk_dialog(method, *args, **kwargs):
    try:
        from tkinter import TclError, filedialog, messagebox
    except ImportError as exc:
        raise ValueError('Falta Tk. Usa la terminal sin --gui.') from exc
    dialogs = {'folder': filedialog.askdirectory, 'error': messagebox.showerror,
               'info': messagebox.showinfo}
    try:
        return dialogs[method](*args, **kwargs)
    except TclError as exc:
        raise ValueError('No se pudo abrir la ventana. Usa la terminal sin --gui.') from exc


def pick_demo(initial):
    if sys.platform in ('win32', 'darwin') or not shutil.which('zenity'):
        return tk_dialog('folder', title='Selecciona Biryado Demo', initialdir=str(initial),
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
    elif sys.platform == 'darwin' or not shutil.which('zenity'):
        tk_dialog('error' if error else 'info', 'Biryado Mobile Maker', message)
    else:
        subprocess.run(['zenity', '--title=Biryado Mobile Maker', '--error' if error else '--info',
                        '--no-markup', '--text=' + message])


def install_apk(target, serial):
    adb = shutil.which('adb')
    if not adb:
        raise ValueError('APK listo. Instala Android SDK Platform-Tools y añade adb al PATH.')
    command = [adb]
    if serial:
        command.extend(['-s', serial])
    subprocess.run([*command, 'install', '-r', str(target.resolve())], check=True)


def main():
    parser = argparse.ArgumentParser(description='Biryado Mobile Maker · uso local')
    parser.add_argument('demo', nargs='?', help='Carpeta de la demo, ejecutable o biblioteca de Steam')
    parser.add_argument('-o', '--output', type=Path, help='Ruta del APK')
    parser.add_argument('--gui', action='store_true', help='Seleccionar la carpeta de la demo')
    parser.add_argument('--bundle', type=Path, help='Paquete base local (normalmente no hace falta)')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='Comprobar la demo sin crear el APK')
    mode.add_argument('--install', action='store_true', help='Instalar el APK verificado con adb')
    parser.add_argument('--serial', help='Dispositivo adb para --install')
    args = parser.parse_args()
    if args.serial and not args.install:
        parser.error('--serial requiere --install')
    frozen = getattr(sys, 'frozen', False)
    root = Path(sys.executable if frozen else __file__).resolve().parent
    gui = args.gui or (frozen and len(sys.argv) == 1)
    destination = Path.home() / 'Downloads' if gui else root
    target = (args.output or destination / 'Biryado.apk').expanduser()
    try:
        candidates = []
        if args.demo:
            data = locate(args.demo)
        else:
            candidates = list(steam_demos())
            if args.gui or (gui and not candidates):
                data = choose_demo(candidates[0] if candidates else None)
                if data is None:
                    return
                candidates = []
            elif not candidates:
                raise ValueError('No encuentro la demo de Steam. Indica su carpeta o usa --gui.')
        tool = resolve_bundle(root, args.bundle)
        if not tool:
            raise ValueError('Falta el paquete Android base en private/biryado-mobile-maker. '
                             'Indica la base con --bundle o define BIRYADO_BASE_URL.')
        with zipfile.ZipFile(tool) as bundle:
            if candidates:
                try:
                    data = compatible_demo(candidates, bundle)
                except ValueError as exc:
                    if not gui:
                        raise
                    notify(str(exc) + '\nSelecciona otra carpeta de la demo.', error=True)
                    data = choose_demo(candidates[0])
                    if data is None:
                        return
            print('Demo:', data)
            if not args.check:
                target.parent.mkdir(parents=True, exist_ok=True)
            assemble(bundle, data, target, args.check)
        message = 'Demo compatible.' if args.check else f'APK listo\n{target}'
        if args.install:
            install_apk(target, args.serial)
            message = f'APK instalado\n{target}'
        if gui:
            notify(message)
    except (ValueError, KeyError, OSError, ImportError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        if gui:
            try:
                notify(str(exc), error=True)
            except (OSError, ValueError):
                pass
        sys.exit(f'Error: {exc}')


if __name__ == '__main__':
    main()
