# Biryado Mobile Maker

Empaquetador local para Android. Usa Python 3.9 o posterior con su biblioteca estándar. Funciona sin conexión, Unity, Java ni Android SDK.

## Inicio rápido

En el equipo donde ya existe el paquete del Maker y la demo compatible de Steam, ejecuta desde este repositorio

```bash
python3 maker.py "/ruta/Biryado Demo"
```

También puedes pasar la carpeta `Biryado_Data`, el ejecutable de Windows o Linux o la raíz de la biblioteca de Steam. Sin argumentos busca la demo automáticamente.

El resultado se guarda en `Biryado.apk` junto al lanzador. Si ya existe, el programa comprueba su SHA-256 y evita sobrescribirlo.

## Otro ordenador

Necesitas la demo compatible y el archivo privado `biryado-mobile-maker` de la compilación original. El repositorio por sí solo no contiene los datos necesarios para crear la APK. Conserva una copia local del paquete.

Guarda el archivo en `private/biryado-mobile-maker` o usa `--bundle`. El lanzador también lo busca en `../biryado-touch/Builds/` y `~/Projects/biryado-touch/Builds/`. Usa únicamente paquetes locales de confianza.

```bash
python3 maker.py "/ruta/Biryado Demo" --bundle "/ruta/biryado-mobile-maker" -o salida/Biryado.apk
```

En Linux, `./maker.py --gui` permite elegir el destino con Zenity. Usa un sistema de archivos que admita enlaces duros.

## Alcance

El programa procesa bloques de 512 KiB, verifica las entradas y reconstruye una compilación Android ya firmada. Cambiar el juego requiere una nueva compilación de Unity y actualizar el paquete privado. No genera IPA.

## Pruebas

Ejecuta `python3 -m unittest -v`. Las pruebas usan datos sintéticos, sin Steam ni archivos del juego.
