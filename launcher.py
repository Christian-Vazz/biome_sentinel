import os
import sys
import subprocess
import time
import webbrowser
import socket

def check_port_free(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex((host, port)) != 0

def main():
    print("==================================================")
    print("      SENTINELA BIOMAS - ECOMONITOR LAUNCHER      ")
    print("==================================================")
    
    # Path constants
    if getattr(sys, 'frozen', False):
        # Running as compiled executable
        base_dir = os.path.dirname(sys.executable)
    else:
        # Running as raw python script
        base_dir = os.path.dirname(os.path.abspath(__file__))
        
    os.chdir(base_dir)
    print(f"[+] Diretorio de trabalho definido: {base_dir}")
    
    venv_dir = os.path.join(base_dir, "venv")
    manage_file = os.path.join(base_dir, "manage.py")
    
    # 1. Verify environment
    if not os.path.isdir(venv_dir):
        print(f"[-] Erro: Ambiente virtual (venv) nao encontrado em: {venv_dir}")
        print("    Por favor, execute o script 'build.bat' primeiro para configurar o ambiente.")
        input("\nPressione Enter para sair...")
        sys.exit(1)
        
    if not os.path.isfile(manage_file):
        print(f"[-] Erro: Arquivo manage.py nao encontrado em: {manage_file}")
        input("\nPressione Enter para sair...")
        sys.exit(1)
        
    # Executable path inside venv
    if sys.platform == "win32":
        python_exe = os.path.join(venv_dir, "Scripts", "python.exe")
    else:
        python_exe = os.path.join(venv_dir, "bin", "python")

    # 2. Apply database migrations
    print("[+] Verificando e aplicando migracoes nos bancos de dados...")
    try:
        subprocess.run([python_exe, "manage.py", "migrate", "--noinput"], check=False)
        subprocess.run([python_exe, "manage.py", "migrate", "--database=fallback", "--noinput"], check=False)
    except Exception as e:
        print(f"[-] Aviso ao aplicar migracoes: {e}")

    # 3. Check port and start server
    bind_host = "0.0.0.0"
    check_host = "127.0.0.1"
    port = 8000
    
    # Try to find a free port if 8000 is occupied
    while not check_port_free(check_host, port):
        print(f"Porta {port} ocupada. Tentando proxima...")
        port += 1
        
    url = f"http://127.0.0.1:{port}/"
    print(f"\n[+] Iniciando o servidor Django na porta {port}...")
    
    # Launch django server in a separate process
    django_proc = subprocess.Popen([python_exe, "manage.py", "runserver", f"{bind_host}:{port}"])
    
    # 3. Wait for server and open browser
    print("[+] Aguardando inicializacao do servidor...")
    time.sleep(2.0) # Give it 2 seconds to start
    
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
