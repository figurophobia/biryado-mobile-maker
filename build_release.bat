@echo off
setlocal
cd /d "%~dp0"
if not defined MAKER_CODE_ONLY if not exist "private\biryado-mobile-maker" (
    if exist "..\biryado-touch\Builds\biryado-mobile-maker" (
        if not exist private mkdir private
        copy /Y "..\biryado-touch\Builds\biryado-mobile-maker" "private\biryado-mobile-maker" >nul
    ) else (
        echo Falta private\biryado-mobile-maker o ..\biryado-touch\Builds\biryado-mobile-maker.
        exit /b 1
    )
)
python -c "import PyInstaller" >nul 2>nul
if errorlevel 1 (
    where uv >nul 2>nul
    if errorlevel 1 (
        echo Instala PyInstaller: python -m pip install pyinstaller
        exit /b 1
    )
    uv run --with pyinstaller pyinstaller --noconfirm --clean BiryadoMaker.spec
) else (
    python -m PyInstaller --noconfirm --clean BiryadoMaker.spec
)
if errorlevel 1 exit /b 1
echo Ejecutable listo: dist\BiryadoMaker.exe
