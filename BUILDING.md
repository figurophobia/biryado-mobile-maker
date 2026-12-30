# Building Biryado Mobile Maker

## How it works

The prebuilt Unity Android base supplies the compiled game and assets. The maker checks the demo DLL for compatibility, streams `Master.bank` and `Master.strings.bank` into the signed build, then verifies the final SHA-256 before saving. Changing Android gameplay requires rebuilding the separate Unity project and regenerating the base with `scripts/pack_maker.py`.

An explicit `--bundle` takes precedence. Otherwise the maker checks its embedded data, `private/`, the executable directory, local `biryado-touch/Builds` directories (source only), then the cache and finally the configured release URL. Only use trusted local bundles. Downloads and cached files are checked against `BASE_SHA256`. Set `BIRYADO_BASE_URL` to an empty string for offline use. Override `BIRYADO_BASE_SHA256` for a different trusted download. An empty hash disables this check.

Cache locations use `%LOCALAPPDATA%` on Windows, `~/Library/Caches` on macOS and `$XDG_CACHE_HOME` or `~/.cache` on Linux, under `biryado-mobile-maker/`.

## Rebuild the Android base on Linux

With a trusted local `biryado-touch` source tree, its Linux toolchain, an active Unity license, PyInstaller or uv, and the matching Steam demo, run this from the maker directory.

```sh
python3 build_from_source.py ../biryado-touch
```

Add `--demo "/path/to/Biryado Demo"` for a custom Steam installation. This executes the specified project's build scripts. It checks the demo DLL and audio hashes, copies the Unity project into a temporary workspace, supplies both banks from Steam, and runs Unity and Android signature verification. It requires no existing APK or base. Each successful run writes a fresh `private/android-*/` directory with the standalone `BiryadoMaker`, `Biryado.apk`, the matching `biryado-mobile-maker` base and the Unity log. Use that base with `--bundle` for subsequent builds. The private Unity source and tools are separate from the Steam demo.

For a Linux isolation test with Bubblewrap, run the following from the maker directory, substituting the output folder. The test exposes only system libraries, the executable and the Steam data to a fresh user environment, disables networking, and compares the output byte for byte with the reference APK.

```sh
bash test_offline.sh private/android-EXAMPLE/BiryadoMaker private/android-EXAMPLE/Biryado.apk
```

## Build and test the desktop maker

The [desktop workflow](.github/workflows/build.yml) builds the self-contained maker for Linux, Windows, Apple Silicon macOS and Intel macOS. It downloads the Android base from the `base` release asset, embeds it with PyInstaller, tests the packaged executable, and uploads artifacts. Pushing a `v*` tag publishes a GitHub Release containing all four OS builds plus the base asset.

For a local build, place the base at `private/biryado-mobile-maker` (the scripts also look in `../biryado-touch/Builds/`), then run the commands for your system.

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
