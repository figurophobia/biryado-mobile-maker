#!/usr/bin/env python3
"""Private offline APK assembly for a matching Biryado Steam installation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import subprocess
import shutil
import tempfile
import zipfile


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
        os.link(temp, target)
    print('APK generado y verificado:', target)


def main():
    parser = argparse.ArgumentParser(description='Biryado Mobile Maker · uso local')
    parser.add_argument('demo', nargs='?', help='Carpeta de la demo, ejecutable o biblioteca de Steam')
    parser.add_argument('-o', '--output', type=Path, help='Ruta del APK')
    parser.add_argument('--gui', action='store_true', help='Seleccionar destino con Zenity')
    parser.add_argument('--bundle', type=Path, help='Paquete local del Maker')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    candidates = [root / 'private/biryado-mobile-maker',
                  root.parent / 'biryado-touch/Builds/biryado-mobile-maker',
                  Path.home() / 'Projects/biryado-touch/Builds/biryado-mobile-maker']
    tool = args.bundle or next((path for path in candidates if path.is_file()), None)
    target = args.output or root / 'Biryado.apk'

    def dialog(*options):
        return subprocess.run(['zenity', '--title=Biryado Mobile Maker', *options],
                              text=True, stdout=subprocess.PIPE)

    if args.gui and not shutil.which('zenity'):
        sys.exit('Zenity no disponible. Ejecuta sin --gui para usar la terminal.')
    try:
        try:
            data = locate(args.demo)
        except ValueError:
            if not args.gui:
                raise
            selection = dialog('--file-selection', '--directory', '--title=Selecciona Biryado Demo')
            if selection.returncode:
                return
            data = locate(selection.stdout.rstrip('\n'))
        print('Demo:', data)
        if not tool or not tool.is_file():
            raise ValueError('Falta el paquete Android precompilado. La demo de PC no incluye '
                             'ese archivo. Ruta esperada: ' + str(args.bundle or candidates[0]))
        if args.gui:
            selection = dialog('--file-selection', '--save', '--filename=' + str(target))
            if selection.returncode:
                return
            target = Path(selection.stdout.rstrip('\n'))
        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(tool) as bundle:
            assemble(bundle, data, target)
        if args.gui:
            dialog('--info', '--no-markup', '--text=APK verificado\n' + str(target))
    except (ValueError, KeyError, OSError, zipfile.BadZipFile) as exc:
        if args.gui:
            dialog('--error', '--no-markup', '--text=' + str(exc))
        sys.exit(f'Error: {exc}')


if __name__ == '__main__':
    main()
