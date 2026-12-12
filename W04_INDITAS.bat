@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo [W04] Helyi bemutato - MeetingNotesAPI, OmegaAI es a weboldal mintaadatokkal.
echo Elso alkalommal a Python es a .NET csomagok letoltesehez internet kell.
echo.
where dotnet >nul 2>nul
if errorlevel 1 goto :sdk
dotnet --list-sdks | findstr /B /C:"10." >nul
if errorlevel 1 goto :sdk
py -3.12 -c "import struct,sys; sys.exit(0 if struct.calcsize('P')==8 else 1)" >nul 2>nul
if errorlevel 1 goto :python
set "W04_VENV=%LOCALAPPDATA%\GDE_W04\py312"
if not exist "%W04_VENV%\Scripts\python.exe" (
  echo [1/4] Kulon Python kornyezet letrehozasa...
  py -3.12 -m venv "%W04_VENV%"
  if errorlevel 1 goto :failed
)
set "PYTHONUTF8=1"
echo [1/4] Az OmegaAI API fuggosegei, hangfeldolgozo modellek nelkul...
"%W04_VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -r "OmegaAI_Install_API\app\requirements-api.txt" "numpy>=1.26,<3"
if errorlevel 1 goto :failed
"%W04_VENV%\Scripts\python.exe" -B "Bemutato\helyi_inditas.py"
if errorlevel 1 goto :failed
exit /b 0
:sdk
echo A .NET 10 SDK szukseges. https://dotnet.microsoft.com/download/dotnet/10.0
goto :failed
:python
echo Python 3.12 x64 es a py parancs szukseges. https://www.python.org/downloads/windows/
:failed
echo Nezd meg a fenti uzenetet es a README.md leirast.
echo A W04_bemutato.html kulon is megnyithato, telepites nelkul.
pause
exit /b 1
