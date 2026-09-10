@echo off
setlocal enabledelayedexpansion

echo ==================================================
echo     ECOMONITOR - SISTEMA SENTINELA DE BIOMAS
echo       Inicializacao e Execucao Automatica
echo ==================================================
echo.

cd /d "%~dp0"

:: 1. Verificando o Python
where python >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=python"
    goto python_found
)
where py >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=py"
    goto python_found
)
if exist "venv\Scripts\python.exe" (
    set "PYTHON_CMD=venv\Scripts\python.exe"
    goto python_found
)

goto error_python

:python_found
echo [+] Interpretador Python localizado: %PYTHON_CMD%

:: 2. Criando o ambiente virtual venv (se nao existir)
if exist "venv\Scripts\python.exe" goto venv_exists
echo [+] Criando ambiente virtual (venv)...
%PYTHON_CMD% -m venv venv
if errorlevel 1 goto error_venv
echo [+] Ambiente virtual criado com sucesso!
goto venv_done

:venv_exists
echo [+] Ambiente virtual (venv) verificado.

:venv_done

:: 3. Instalando/Atualizando dependencias do projeto
echo [+] Verificando dependencias (requirements.txt)...
venv\Scripts\pip.exe install -r requirements.txt
if errorlevel 1 goto error_pip

:: 4. Aplicando migracoes nos bancos de dados (MySQL e SQLite)
echo [+] Aplicando migracoes nos bancos de dados...
venv\Scripts\python.exe manage.py migrate --noinput
venv\Scripts\python.exe manage.py migrate --database=fallback --noinput
echo [+] Bancos de dados prontos e atualizados!

:: 5. Gerando ou atualizando o executavel com PyInstaller
if "%1"=="--build" goto do_compile
if "%1"=="-b" goto do_compile
if not exist "EcoMonitor.exe" goto do_compile

echo [+] 'EcoMonitor.exe' pronto para execucao.
echo     (Para forcar nova compilacao do .exe, use: build.bat --build)
goto launch_app

:do_compile
echo [+] Instalando/verificando PyInstaller no ambiente virtual...
venv\Scripts\pip.exe install pyinstaller
if errorlevel 1 goto error_pyinstaller

if not exist "launcher.py" goto error_launcher

echo [+] Compilando o executavel com PyInstaller (aguarde)...
venv\Scripts\pyinstaller.exe --onefile --name EcoMonitor launcher.py
if errorlevel 1 goto error_compile

echo [+] Organizando executavel e limpando arquivos temporarios...
if exist "dist\EcoMonitor.exe" move /y "dist\EcoMonitor.exe" "." >nul
if exist "build\" rd /s /q "build"
if exist "dist\" rd /s /q "dist"
if exist "EcoMonitor.spec" del /q "EcoMonitor.spec"
echo [+] Executavel 'EcoMonitor.exe' gerado com sucesso!

:launch_app
echo.
echo ==================================================
echo   Iniciando o EcoMonitor automaticamente...
echo ==================================================
echo.

if exist "EcoMonitor.exe" (
    EcoMonitor.exe
) else (
    venv\Scripts\python.exe launcher.py
)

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
