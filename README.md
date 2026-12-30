# Biryado Mobile Maker

Build a signed Android APK locally from a compatible **Biryado Demo** Steam installation. The maker runs on Windows, Linux and macOS. Android is the only output. This is an unofficial fan project.

**Players only need the matching Steam demo.** Download the self-contained release executable for your operating system: it embeds the Android base, so you need no Unity installation, license, Java or Android SDK. Release executables contain compiled game assets; keep the repository, base and builds private.

## Inicio rápido en español

Descarga la [última versión](https://github.com/figurophobia/biryado-mobile-maker/releases/latest) para tu sistema (Windows, Linux, macOS ARM64 o macOS Intel). El ejecutable ya incluye la base Android: no necesitas instalar Unity ni una licencia. Solo necesitas la demo compatible de Steam.

Abre el ejecutable sin argumentos. Busca una demo compatible en todas las bibliotecas de Steam y solo pide la carpeta si no la encuentra. Desde la v0.1.1 se admiten las demos nativas de Windows, Linux y macOS. Encontrarás `Biryado.apk` en la carpeta `Downloads` de tu usuario. Copia el APK al dispositivo Android para instalarlo. Desde la terminal, usa `--check` para comprobar la demo, `-o` para elegir el destino o `--install` para instalar mediante ADB. Mantén en privado la base, el APK y los ejecutables que incluyan recursos del juego.

## Quick start

1. Install the Steam demo (app ID `5018420`). The reference installation is the Linux demo v0.62.2, Steam build `27441672`.
2. Download the release for your OS from [GitHub Releases](https://github.com/figurophobia/biryado-mobile-maker/releases/latest) and extract it. The executable embeds the Android base; no separate precompiled file is needed.
3. Open the packaged maker with no arguments. The maker checks Steam libraries automatically and prompts only when no compatible installation is found. Version 0.1.1 supports native Windows, Linux and macOS demo files. The maker saves `Biryado.apk` in your home folder under `Downloads`.
4. Copy the APK to your Android device and open it to install. The reference build targets Android 8.0+ (API 26), ARM64 or x86_64. The package ID is `com.fanport.biryado`.

To run from source without a release executable, Python 3.9+ needs the base via `--bundle PATH`, a local `private/biryado-mobile-maker`, or the configured release URL. Source mode can also download the base from a release asset. No Unity, Java or Android SDK is needed to assemble the APK. The reference APK uses a debug signature. Keep the APK, Android base and executables containing game assets private.

## Desktop commands

| Host | Check the demo | Build using Steam detection |
| --- | --- | --- |
| Windows PowerShell | `.\BiryadoMaker.exe --check` | `.\BiryadoMaker.exe -o .\Biryado.apk` |
| Linux or macOS | `./BiryadoMaker --check` | `./BiryadoMaker -o ./Biryado.apk` |
| Python | `python3 maker.py --check` | `python3 maker.py -o ./Biryado.apk` |

On Windows, use `py -3 maker.py` for the Python examples. Extract the archive first. On Linux and macOS run `chmod +x BiryadoMaker` if needed. macOS builds are command-line executables, without Apple notarization.

```sh
# Check a specific installation before building
python3 maker.py "/path/to/Biryado Demo" --check --bundle "/path/to/biryado-mobile-maker"

# Use the folder picker and choose the output path
python3 maker.py --gui -o "./Biryado.apk"
```

The maker accepts a Steam library, `steamapps`, `common`, the demo directory, `Biryado_Data`, `Biryado.exe` or `Biryado.x86_64`. It reads extra libraries from Steam's `libraryfolders.vdf`. On macOS it checks `~/Library/Application Support/Steam`. You can copy a compatible demo folder from another computer. The maker also detects `Biryado.app/Contents/Resources/Data`. The maker recognizes the three verified platform DLLs for this demo. Both audio banks and the final signed APK must still match the exact expected hashes.

## Optional USB installation

Install [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools), put `adb` on your PATH, enable USB debugging and authorize your computer on the device.

```sh
adb devices
python3 maker.py --install
# For multiple connected devices, use the serial from adb devices
python3 maker.py --install --serial SERIAL
```

Only `--install` runs `adb install -r`, after APK verification. An installation failure leaves the APK available for manual installation. No save transfer or iOS build is included.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| Steam detection fails | Pass the demo folder in quotes. Check for `Biryado_Data/Managed/Assembly-CSharp.dll`. |
| Incompatible version | Run `--check` with the matching base. It checks the DLL and both FMOD banks without writing an APK. Steam updates or different platform builds can change these files. |
| Missing base or download error | Use the self-contained release executable, or supply a local base with `--bundle`. |
| Picker fails | Use the CLI. Windows and macOS use Tk. Linux prefers Zenity and falls back to Tk. |
| Output already exists | Identical APKs are verified and reused. For a different file choose a fresh path with `-o`. |

Without `-o`, terminal builds write beside the script or executable. The packaged executable uses Steam detection on launch. Pass `--gui` to force the picker. It reads `steamapps/appmanifest_5018420.acf` in each library and checks the demo files before selecting a copy. Running `maker.py` without arguments uses automatic detection.

## How it works

The private Unity Android build supplies the compiled game and assets. The maker checks the demo DLL for compatibility, streams `Master.bank` and `Master.strings.bank` into the signed build, then verifies the final SHA-256 before saving. Changing Android gameplay requires rebuilding the separate Unity project and regenerating the base with `scripts/pack_maker.py`.

An explicit `--bundle` takes precedence. Otherwise the maker checks its embedded data, `private/`, the executable directory, local `biryado-touch/Builds` directories (source only), then the cache and finally the configured release URL. Only use trusted local bundles. Downloads and cached files are checked against `BASE_SHA256`. Set `BIRYADO_BASE_URL` to an empty string for offline use. Override `BIRYADO_BASE_SHA256` for a different trusted download. An empty hash disables this check.

Cache locations use `%LOCALAPPDATA%` on Windows, `~/Library/Caches` on macOS and `$XDG_CACHE_HOME` or `~/.cache` on Linux, under `biryado-mobile-maker/`.

## Developers only — build the self-contained Linux maker

With a trusted local `biryado-touch` source tree, its Linux toolchain, an active Unity license, PyInstaller or uv, and the matching Steam demo, run this from the maker directory.

```sh
python3 build_from_source.py ../biryado-touch
```

Add `--demo "/path/to/Biryado Demo"` for a custom Steam installation. This executes the specified project's build scripts. It checks the demo DLL and audio hashes, copies the Unity project into a temporary workspace, supplies both banks from Steam, and runs Unity and Android signature verification. It requires no existing APK or base. Each successful run writes a fresh `private/android-*/` directory with the standalone `BiryadoMaker`, `Biryado.apk`, the matching `biryado-mobile-maker` base and the Unity log. Use that base with `--bundle` for subsequent builds. The private Unity source and tools are separate from the Steam demo.

For a Linux isolation test with Bubblewrap, run the following from the maker directory, substituting the output folder. The test exposes only system libraries, the executable and the Steam data to a fresh user environment, disables networking, and compares the output byte for byte with the reference APK.

```sh
bash test_offline.sh private/android-EXAMPLE/BiryadoMaker private/android-EXAMPLE/Biryado.apk
```

## Build and test

The [desktop workflow](.github/workflows/build.yml) builds the self-contained maker for Linux, Windows, Apple Silicon macOS and Intel macOS. It downloads the private Android base from the `base` release asset, embeds it with PyInstaller, tests the packaged executable, and uploads artifacts. Pushing a `v*` tag publishes a GitHub Release containing all four OS builds plus the base asset.

For a local build, place the base at `private/biryado-mobile-maker` (the scripts also look in `../biryado-touch/Builds/`), then run:

```powershell
# Windows PowerShell
python -m pip install "pyinstaller>=6.10,<7"
.\build_release.bat
```

```sh
# Linux or macOS
python3 -m pip install "pyinstaller>=6.10,<7"
bash build_release.sh
```

Set `MAKER_CODE_ONLY=1` to build without embedding the base. Output goes to `dist/`.

Run `python3 -m unittest -v` for synthetic tests. The workflow also runs the packaged maker on Windows, Linux, Apple Silicon and Intel macOS. These tests cover assembly with synthetic data. Verify the actual demo and test on Android separately.

## Credits

The [Balatro Mobile Maker](https://github.com/blake502/balatro-mobile-maker) quick start and optional USB installation inspired this workflow. Biryado belongs to its creators.
