@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo Instalador de dependencias del proyecto
echo ============================================
echo Carpeta actual: %CD%
echo.

if not exist "requirements.txt" (
    echo ERROR: No se encontro requirements.txt en esta carpeta.
    pause
    exit /b 1
)

if not exist "instalar_dependencias_vm.py" (
    echo ERROR: No se encontro instalar_dependencias_vm.py en esta carpeta.
    pause
    exit /b 1
)

where py >nul 2>&1
if %errorlevel%==0 (
    py instalar_dependencias_vm.py
    goto fin
)

where python >nul 2>&1
if %errorlevel%==0 (
    python instalar_dependencias_vm.py
    goto fin
)

echo ERROR: No se encontro Python en el sistema.
echo Instala Python y asegurate de que el comando py o python funcione.
pause
exit /b 1

:fin
echo.
echo Proceso finalizado.
pause
