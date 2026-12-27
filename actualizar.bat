@echo off
rem Compila LightSeeAI, la copia a la carpeta de la app y refresca los iconos.
rem Doble clic en este archivo. Tarda un par de minutos.
rem Ojo: reinicia explorer.exe, asi que se cierran las ventanas del Explorador.
setlocal
cd /d "%~dp0"

set "DESTINO=C:\Users\Franc\LightSeeAI"
set "LOG=%TEMP%\lightseeai_actualizar.log"

echo.
echo  LightSeeAI - actualizar todo
echo  -------------------------------------------
echo  Carpeta: %CD%
echo  Destino: %DESTINO%
echo.

python --version >nul 2>&1
if errorlevel 1 goto sin_python

echo  [1/6] Pruebas fijas
python pruebas.py
if errorlevel 1 goto pruebas_mal

echo  [2/6] Cerrar la app
taskkill /f /im LightSeeAI.exe >nul 2>&1
ping -n 3 127.0.0.1 >nul

echo  [3/6] Compilar LightSeeAI.exe  (tarda un poco)
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "LightSeeAI" --icon icono.ico ^
  --add-data "icono.ico;." --add-data "logo.png;." ^
  --add-data "assets/local_ai;assets/local_ai" ^
  --add-data "assets/musica;assets/musica" ^
  --hidden-import caption_window --hidden-import captionai ^
  --collect-all tkinterdnd2 --collect-all pillow_heif --collect-all pystray ^
  publicar_instagram.py > "%LOG%" 2>&1
if errorlevel 1 goto fallo
copy /y "dist\LightSeeAI.exe" "LightSeeAI.exe" >nul
if errorlevel 1 goto fallo

echo  [4/6] Compilar LightSeeAI Setup.exe
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "LightSeeAI Setup" --icon icono.ico ^
  --add-data "LightSeeAI.exe;." --add-data "icono.ico;." ^
  --add-data "logo.png;." ^
  --add-data "README.txt;." ^
  instalador.py >> "%LOG%" 2>&1
if errorlevel 1 goto fallo
copy /y "dist\LightSeeAI Setup.exe" "LightSeeAI Setup.exe" >nul
if errorlevel 1 goto fallo

echo  [5/6] Copiar los programas y el icono
if not exist "%DESTINO%" mkdir "%DESTINO%"
if not exist "%DESTINO%\datos" mkdir "%DESTINO%\datos"
copy /y "LightSeeAI.exe" "%DESTINO%\LightSeeAI.exe" >nul
if errorlevel 1 goto copia_mal
copy /y "LightSeeAI Setup.exe" "%DESTINO%\LightSeeAI Setup.exe" >nul
if errorlevel 1 goto copia_mal
copy /y "icono.ico" "%DESTINO%\datos\icono.ico" >nul
if errorlevel 1 goto copia_mal
fc /b "LightSeeAI.exe" "%DESTINO%\LightSeeAI.exe" >nul 2>&1
if errorlevel 1 goto copia_mal
fc /b "icono.ico" "%DESTINO%\datos\icono.ico" >nul 2>&1
if errorlevel 1 goto copia_mal

echo  [6/6] Refrescar la cache de iconos
taskkill /f /im explorer.exe >nul 2>&1
ping -n 3 127.0.0.1 >nul
del /a /f "%LocalAppData%\IconCache.db" >nul 2>&1
del /a /f "%LocalAppData%\Microsoft\Windows\Explorer\iconcache*" >nul 2>&1
ie4uinit.exe -show >nul 2>&1
ping -n 2 127.0.0.1 >nul
start "" explorer.exe

echo.
echo  Listo. Programas e icono actualizados.
dir /b "%DESTINO%\LightSeeAI.exe" "%DESTINO%\LightSeeAI Setup.exe" "%DESTINO%\datos\icono.ico"
echo.
echo  Si el escritorio sigue con el icono viejo, aprieta F5.
pause
exit /b 0

:copia_mal
echo.
echo  La copia fallo: los archivos no coinciden o estan en uso.
echo  Cierra LightSeeAI y vuelve a correr este archivo.
pause
exit /b 1

:sin_python
echo  No encuentro python. Instala Python 3 y marcalo en el PATH.
pause
exit /b 1

:pruebas_mal
echo.
echo  Las pruebas fijas fallaron. No se compilo nada.
pause
exit /b 1

:fallo
echo.
echo  La compilacion fallo. Ultimas lineas del registro:
echo  -------------------------------------------
powershell -NoProfile -Command "Get-Content -Tail 25 '%LOG%'"
echo  -------------------------------------------
echo  Registro completo: %LOG%
pause
exit /b 1
