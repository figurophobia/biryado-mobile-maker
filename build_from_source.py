"""Build the private Linux Unity project in isolation, then verify the maker round trip."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

import maker


DLL_SHA256 = '74d27f3b92cfb2947aa0bc7cbbfae2ef30042bb5d06905125b3ebcf43077ab3a'
BANKS = {
    'Master.bank': '3bf0c69de09dd64abbafe9fc992adb31db00c058f99b26f95a2371e4533ed60c',
    'Master.strings.bank': 'c57f9e8b9e506c69121f0442ce8a30158d8233d8aad229e7471c06b2401efd07',
}
UNITY = Path('UnityProject/ExportedProject')


def prepare(project, work, data):
    if maker.file_digest(data / 'Managed/Assembly-CSharp.dll') != DLL_SHA256:
        raise ValueError('Versión incompatible de Assembly-CSharp.dll.')
    audio = Path('Assets/StreamingAssets')
    for bank, digest in BANKS.items():
        if maker.file_digest(data / 'StreamingAssets' / bank) != digest:
            raise ValueError(f'Versión incompatible de {bank}.')
    (work / 'scripts').mkdir()
    for name in ('build.sh', 'verify.py', 'pack_maker.py', 'maker.py'):
        shutil.copy2(project / 'scripts' / name, work / 'scripts' / name)
    (work / 'Tools').symlink_to(project / 'Tools', target_is_directory=True)
    for name in ('Assets', 'Packages', 'ProjectSettings'):
        shutil.copytree(project / UNITY / name, work / UNITY / name,
                        ignore=lambda path, names: list(BANKS) if Path(path) == project / UNITY / audio else [])
    (work / UNITY / audio).mkdir(exist_ok=True)
    for bank in BANKS:
        shutil.copyfile(data / 'StreamingAssets' / bank, work / UNITY / audio / bank)


def package(work, data, output):
    subprocess.run([sys.executable, 'scripts/pack_maker.py', data], cwd=work, check=True)
    builds = work / 'Builds'
    base = builds / 'biryado-mobile-maker'
    apk = builds / 'BiryadoTouch.apk'
    with zipfile.ZipFile(base) as bundle:
        maker.assemble(bundle, data, output / 'Biryado.apk')
    if maker.file_digest(apk) != maker.file_digest(output / 'Biryado.apk'):
        raise ValueError('El APK generado no coincide con la compilación de Unity.')
    base.rename(output / base.name)


def build_executable(work, output, data):
    source = Path(__file__).resolve().parent
    staging = work / 'desktop'
    (staging / 'private').mkdir(parents=True)
    for name in ('maker.py', 'BiryadoMaker.spec', 'build_release.sh'):
        shutil.copy2(source / name, staging / name)
    base = output / 'biryado-mobile-maker'
    shutil.copyfile(base, staging / 'private' / base.name)
    env = os.environ.copy()
    env.pop('MAKER_CODE_ONLY', None)
    subprocess.run(['bash', 'build_release.sh'], cwd=staging, env=env, check=True)
    binary = staging / 'dist/BiryadoMaker'
    test_apk = work / 'standalone.apk'
    env['BIRYADO_BASE_URL'] = ''
    env['XDG_CACHE_HOME'] = str(work / 'empty-cache')
    subprocess.run([binary, data, '-o', test_apk], cwd=work, env=env, check=True)
    if maker.file_digest(test_apk) != maker.file_digest(output / 'Biryado.apk'):
        raise ValueError('El ejecutable no generó el APK esperado.')
    binary.rename(output / binary.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path, help='Trusted biryado-touch project with Linux Unity tools')
    parser.add_argument('--demo', help='Steam demo folder (default: auto-detect)')
    args = parser.parse_args()
    data = maker.locate(args.demo).resolve()
    root = Path(__file__).resolve().parent / 'private'
    root.mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix='android-', dir=root))
    print('Output:', output, flush=True)
    with tempfile.TemporaryDirectory(prefix='unity-', dir=root) as tmp:
        work = Path(tmp)
        prepare(args.project.expanduser().resolve(), work, data)
        try:
            subprocess.run(['bash', 'scripts/build.sh'], cwd=work, check=True)
        finally:
            log = work / 'Builds/android.log'
            if log.exists():
                shutil.copyfile(log, output / log.name)
        package(work, data, output)
        build_executable(work, output, data)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        sys.exit(f'Error: {exc}')
