import os
import sys
import subprocess
import time
import webbrowser
import socket

def check_port_free(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex((host, port)) != 0

def run_command(cmd, shell=False):
    print(f"Executando: {' '.join(cmd) if isinstance(cmd, list) else cmd}")
    result = subprocess.run(cmd, shell=shell)
    if result.returncode != 0:
        print(f"Erro ao executar comando (codigo {result.returncode})")
        return False
    return True

def main():
    print("==================================================")
    print("      SENTINELA BIOMAS - ECOMONITOR LAUNCHER      ")
    print("==================================================")
    
    # Path constants
    base_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base_dir)
    
    venv_dir = os.path.join(base_dir, "venv")
    requirements_file = os.path.join(base_dir, "requirements.txt")
    manage_file = os.path.join(base_dir, "manage.py")
    
    # 1. Check/create venv
    if not os.path.isdir(venv_dir):
        print("\n[+] Criando ambiente virtual (venv)...")
        if not run_command([sys.executable, "-m", "venv", "venv"]):
            print("[-] Falha ao criar o venv.")
            input("\nPressione Enter para sair...")
            sys.exit(1)
        print("[+] Ambiente virtual criado com sucesso!")
    
    # Executable paths inside venv
    if sys.platform == "win32":
        python_exe = os.path.join(venv_dir, "Scripts", "python.exe")
        pip_exe = os.path.join(venv_dir, "Scripts", "pip.exe")
    else:
        python_exe = os.path.join(venv_dir, "bin", "python")
        pip_exe = os.path.join(venv_dir, "bin", "pip")

    # 2. Check if dependencies are installed
    print("\n[+] Verificando dependencias...")
    dependencies_ok = False
    try:
        # Check if django and rest_framework can be imported in the venv
        res = subprocess.run([python_exe, "-c", "import django, rest_framework, dotenv, requests"], 
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if res.returncode == 0:
            dependencies_ok = True
    except Exception:
        pass

    if not dependencies_ok:
        print("[+] Instalando dependencias do requirements.txt (isso pode levar alguns minutos)...")
        if os.path.isfile(requirements_file):
            if not run_command([pip_exe, "install", "-r", "requirements.txt"]):
                print("[-] Falha ao instalar dependencias.")
                input("\nPressione Enter para sair...")
                sys.exit(1)
            print("[+] Dependencias instaladas com sucesso!")
        else:
            print("[-] Aviso: arquivo requirements.txt nao encontrado.")
    else:
        print("[+] Dependencias ja estao instaladas!")

    # 3. Run database migrations
    print("\n[+] Aplicando migracoes do banco de dados...")
    if os.path.isfile(manage_file):
        run_command([python_exe, "manage.py", "migrate"])
    else:
        print("[-] Erro: manage.py nao encontrado na pasta do projeto.")
        input("\nPressione Enter para sair...")
        sys.exit(1)

    # 4. Check port and start server
    host = "127.0.0.1"
    port = 8000
    
    # Try to find a free port if 8000 is occupied
    while not check_port_free(host, port):
        print(f"Porta {port} ocupada. Tentando proxima...")
        port += 1
        
    url = f"http://{host}:{port}/"
    print(f"\n[+] Iniciando o servidor Django na porta {port}...")
    
    # Launch django server in a separate process
    django_proc = subprocess.Popen([python_exe, "manage.py", "runserver", f"{host}:{port}"])
    
    # 5. Wait for server and open browser
    print("[+] Aguardando inicializacao do servidor...")
    time.sleep(2.5) # Give it 2.5 seconds to start
    
    print(f"[+] Abrindo navegador padrao em: {url}")
    webbrowser.open(url)
    
    print("\n==================================================")
    print("      EcoMonitor esta rodando com sucesso!       ")
    print("==================================================")
    print("Para parar o servidor, feche esta janela ou pressione Ctrl+C.")
    
    try:
        # Keep launcher running until Django exits
        django_proc.wait()
    except KeyboardInterrupt:
        print("\n[+] Parando servidor Django...")
        django_proc.terminate()
        try:
            django_proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            django_proc.kill()
        print("[+] Servidor parado com sucesso.")

if __name__ == "__main__":
    main()
