@echo off
echo ==================================================
echo     ECOMONITOR - GERADOR DO EXECUTAVEL (.EXE)
echo ==================================================
echo.

cd /d "%~dp0"

:: 1. Verificando o Python
python --version >nul 2>&1
if errorlevel 1 goto error_python

:: 2. Criando o ambiente virtual venv (se nao existir)
if exist "venv\" goto venv_exists
echo [+] Criando ambiente virtual (venv)...
python -m venv venv
if errorlevel 1 goto error_venv
echo [+] Ambiente virtual criado com sucesso!
goto venv_done

:venv_exists
echo [+] Ambiente virtual (venv) ja existe.

:venv_done

:: 3. Instalando/Atualizando dependencias do projeto + PyInstaller
echo [+] Instalando dependencias do requirements.txt + PyInstaller...
venv\Scripts\pip.exe install -r requirements.txt
if errorlevel 1 goto error_pip

venv\Scripts\pip.exe install pyinstaller
if errorlevel 1 goto error_pyinstaller
echo [+] Dependencias verificadas/instaladas com sucesso!

:: 4. Compilando o launcher.py para EcoMonitor.exe
echo [+] Compilando o executavel com PyInstaller (isso pode levar alguns minutos)...
if not exist "launcher.py" goto error_launcher

venv\Scripts\pyinstaller.exe --onefile --name EcoMonitor launcher.py
if errorlevel 1 goto error_compile

:: 5. Movendo o executavel e limpando arquivos temporarios
echo [+] Movendo o executavel para a raiz do projeto e limpando arquivos temporarios...
if exist "dist\EcoMonitor.exe" move /y "dist\EcoMonitor.exe" "."
if exist "build\" rd /s /q "build"
if exist "dist\" rd /s /q "dist"
if exist "EcoMonitor.spec" del /q "EcoMonitor.spec"

echo.
echo ==================================================
echo   Sucesso! Executavel 'EcoMonitor.exe' gerado!
echo ==================================================
echo.
pause
exit /b 0

:error_python
echo [ERRO] Python nao encontrado no sistema!
echo Por favor, instale o Python e adicione-o ao PATH do Windows.
echo.
pause
exit /b 1

:error_venv
echo [ERRO] Falha ao criar ambiente virtual!
echo.
pause
exit /b 1

:error_pip
echo [ERRO] Falha ao instalar as dependencias do requirements.txt!
echo.
pause
exit /b 1

:error_pyinstaller
echo [ERRO] Falha ao instalar o PyInstaller!
echo.
pause
exit /b 1

:error_launcher
echo [ERRO] Arquivo launcher.py nao encontrado!
echo.
pause
exit /b 1

:error_compile
echo [ERRO] Falha ao compilar o executavel!
echo.
pause
exit /b 1
