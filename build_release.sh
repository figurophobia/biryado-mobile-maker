#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ -z "${MAKER_CODE_ONLY:-}" && ! -f private/biryado-mobile-maker ]]; then
    src="../biryado-touch/Builds/biryado-mobile-maker"
    if [[ ! -f "$src" ]]; then
        echo "Falta private/biryado-mobile-maker (o $src)." >&2
        exit 1
    fi
    mkdir -p private
    cp "$src" private/biryado-mobile-maker
fi
if python3 -c 'import PyInstaller' 2>/dev/null; then
    python3 -m PyInstaller --noconfirm --clean BiryadoMaker.spec
else
    uv run --with pyinstaller pyinstaller --noconfirm --clean BiryadoMaker.spec
fi
echo "Ejecutable listo: dist/BiryadoMaker"
