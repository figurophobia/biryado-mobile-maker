# Biryado Mobile Maker

Crea una APK Android de Biryado a partir de la demo compatible de Steam. El usuario final solo indica la ruta de la demo: no necesita Unity, Android SDK, Java ni archivos precompilados aparte.

## Uso

```bash
./BiryadoMaker "/ruta/a/Biryado Demo"
# o desde el código:
python3 maker.py "/ruta/a/Biryado Demo"
```

El APK se guarda como `Biryado.apk` junto al ejecutable o script. Puedes pasar la carpeta `Biryado Demo`, la carpeta `Biryado_Data`, el ejecutable de Windows/Linux o la raíz de la biblioteca de Steam. Sin argumento se busca la demo instalada por Steam. `-o ruta.apk` cambia el destino. `--gui` abre el selector de carpeta con Zenity en Linux o Tk en Windows. Si ya existe un APK distinto en el destino no se sobrescribe.

El script comprueba la versión de la demo (`Assembly-CSharp.dll` y los bancos `Master.bank` / `Master.strings.bank`), inyecta esos archivos en la base Android ya firmada y verifica el SHA-256 del APK resultante.

## Base Android: incluida o descargada automáticamente

`./BiryadoMaker` (el ejecutable de release) lleva la base Android dentro, así que solo hay que distribuirlo a él. Al ejecutarse en modo código, `maker.py` busca la base en este orden:

1. `private/biryado-mobile-maker` (o `--bundle RUTA`).
2. `../biryado-touch/Builds/biryado-mobile-maker` y `~/Projects/biryado-touch/Builds/biryado-mobile-maker`.
3. Caché local `~/.cache/biryado-mobile-maker/biryado-mobile-maker`.
4. Descarga desde la release de GitHub configurada en `DEFAULT_BASE_URL` y comprueba su SHA-256.

Variables opcionales: `BIRYADO_BASE_URL` cambia la URL de descarga (vacía desactiva la descarga) y `BIRYADO_BASE_SHA256` cambia el hash esperado (vacía desactiva la comprobación). La caché usa `XDG_CACHE_HOME` si está definida.

## Crear el ejecutable de release

La base se copia a `private/biryado-mobile-maker` y PyInstaller genera un único ejecutable con ella incrustada. PyInstaller no compila para otra plataforma: el `.exe` de Windows se genera en Windows y el binario de Linux en Linux.

```bash
# Linux
bash build_release.sh
./dist/BiryadoMaker "/ruta/a/Biryado Demo"

# Windows (cmd o PowerShell)
build_release.bat
dist\BiryadoMaker.exe "C:\ruta\a\Biryado Demo"
```

En Windows, `maker.py` también funciona directamente con Python 3.9+ (`python maker.py "C:\ruta\a\Biryado Demo"`): usa la GUI Tk para elegir carpeta, los MessageBox nativos y la caché en `%LOCALAPPDATA%\biryado-mobile-maker`.

Publica `dist/BiryadoMaker` (Linux) y `dist\BiryadoMaker.exe` (Windows) como assets de la release de GitHub. Opcionalmente publica también `private/biryado-mobile-maker` con el nombre `biryado-mobile-maker` para que el modo código lo descargue solo. Si regeneras la base, actualiza `BASE_SHA256` en `maker.py` con `sha256sum private/biryado-mobile-maker` (o `certutil -hashfile` en Windows).

## Alcance

La base privada contiene el runtime y los recursos Unity ya compilados para Android del proyecto `biryado-touch`; la demo solo aporta el ensamblado gestionado y los bancos de audio. Cambiar el juego o el código Android requiere recompilar `biryado-touch` y regenerar la base con `python3 scripts/pack_maker.py`. No genera IPA.

## Pruebas

```bash
python3 -m unittest -v
```

Las pruebas usan datos sintéticos, sin Steam, red ni archivos del juego.
