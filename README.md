# Biryado Mobile Maker

Build a **Biryado Android APK** from the [Biryado demo on Steam](https://store.steampowered.com/app/4211340/Biryado/) using Windows, Linux or macOS.

This unofficial fan project supports the Steam demo **v0.62.2**. The desktop maker includes the Android base and works offline once you have the demo. You don't need Unity, Python, Java or the Android SDK.

## Download

Choose **one file** for the computer that has the Steam demo installed.

| Computer | Download the latest release |
| --- | --- |
| Windows x64 | [BiryadoMaker-Windows-X64.exe](https://github.com/figurophobia/biryado-mobile-maker/releases/latest/download/BiryadoMaker-Windows-X64.exe) |
| Linux x64 | [BiryadoMaker-Linux-X64.tar.gz](https://github.com/figurophobia/biryado-mobile-maker/releases/latest/download/BiryadoMaker-Linux-X64.tar.gz) |
| macOS · Apple Silicon | [BiryadoMaker-macOS-ARM64.tar.gz](https://github.com/figurophobia/biryado-mobile-maker/releases/latest/download/BiryadoMaker-macOS-ARM64.tar.gz) |
| macOS · Intel | [BiryadoMaker-macOS-X64.tar.gz](https://github.com/figurophobia/biryado-mobile-maker/releases/latest/download/BiryadoMaker-macOS-X64.tar.gz) |

On a Mac, check **Apple menu → About This Mac**. Choose Apple Silicon for an Apple M-series chip. The separate `biryado-mobile-maker` file on the [Releases page](https://github.com/figurophobia/biryado-mobile-maker/releases/latest) is for source builds.

## Quick start

1. Install **Biryado Demo** in Steam on your computer.
2. Download the maker above. On Linux and macOS, extract the `.tar.gz` archive first.
3. Open the Windows `.exe` or run `./BiryadoMaker` from the extracted folder on Linux or macOS.
4. The maker searches your Steam libraries automatically. If a folder picker opens, select **Biryado Demo**. On macOS, select the folder containing `Biryado.app`.
5. When you see **APK listo** (APK ready), open **Downloads** on your computer. Copy **`Biryado.apk`** to your Android device and open it to install.

The APK supports **Android 8.0 or later** on ARM64 and x86_64. The maker produces Android builds only. It does not transfer Steam saves.

## Joker controls

- **Tap once** on a joker you own to see its description and sell value. The price stays visible until you tap elsewhere.
- **Double-tap the same joker** within 450 ms to sell it.
- **Drag** to reorder your jokers without selling them.

## Optional USB installation

If you already use [Android Debug Bridge](https://developer.android.com/tools/adb), connect your phone, enable USB debugging and authorize your computer. With `adb` on your PATH, run the command for your system from the maker folder.

| System | Build and install |
| --- | --- |
| Windows PowerShell | `.\BiryadoMaker-Windows-X64.exe --install` |
| Linux or macOS | `./BiryadoMaker --install` |

If several devices are connected, run `adb devices` and add `--serial SERIAL` to the install command. The maker verifies the APK before calling `adb install -r`.

## Troubleshooting

| Problem | What to try |
| --- | --- |
| The maker can't find the demo | In your Steam library, right-click **Biryado Demo** and choose **Manage → Browse local files**. Run the maker with `--gui` to select that folder. |
| The maker says **Versión incompatible** | Run the maker with `--check` to identify the file that differs. Steam updates can change the demo files. Check the [release notes](https://github.com/figurophobia/biryado-mobile-maker/releases) for a compatible version. |
| The terminal says **Permission denied** | On Linux or macOS, run `chmod +x BiryadoMaker` from the extracted folder. The macOS executable is not notarized. |
| The folder picker won't open | Pass the demo folder directly, for example `./BiryadoMaker "/path/to/Biryado Demo"`. |
| The output file already exists | The maker reuses an identical APK and leaves other files untouched. Use `-o Biryado-new.apk` to choose another name. |
| The APK isn't in Downloads | With command-line arguments, the default output is beside the executable unless you use `--gui` or specify `-o`. |

## How it works

The release includes a prebuilt Android runtime and compiled game assets. The maker checks the Steam demo's game assembly and two FMOD audio banks, inserts the banks into the Android base, then verifies the signed APK with SHA-256. The Android package is `com.fanport.biryado` and uses a debug signature.

See [Building Biryado Mobile Maker](BUILDING.md) for source builds, tests and details about the separate Unity project.

## Credits

[Biryado](https://store.steampowered.com/app/4211340/Biryado/) is developed by Les Gros Shlags. This fan project is independent of the developers. [Balatro Mobile Maker](https://github.com/blake502/balatro-mobile-maker) inspired the quick start and optional USB installation.
