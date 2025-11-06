import tkinter as tk
from tkinter import messagebox, scrolledtext, filedialog, Toplevel
import subprocess
import os
import threading
import configparser # Para guardar e ler o caminho do repositório

# --- Nome do Ficheiro de Configuração ---
CONFIG_FILE = "git_uploader_config.ini"


def run_git_command(command_list, working_directory=None):
    """
    Roda um comando Git. 
    Se 'working_directory' for None, apenas roda o comando (útil para 'git clone').
    Se 'working_directory' for um caminho, entra nesse diretório antes (útil para 'add', 'commit', 'push').
    """
    if working_directory and not os.path.isdir(working_directory):
        return {"success": False, "error": f"Erro: O diretório não existe.\nCaminho: {working_directory}"}
        
    try:
        # Prepara o ambiente para rodar o comando
        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0" # Desativa prompts de senha interativos
        
        startup_info = None
        if os.name == 'nt': # Se for Windows, esconde a janela do console
            startup_info = subprocess.STARTUPINFO()
            startup_info.wShowWindow = subprocess.SW_HIDE

        result = subprocess.run(
            command_list,
            cwd=working_directory,
            capture_output=True,
            text=True,
            check=True,
            encoding='utf-8',
            startupinfo=startup_info,
            env=env
        )
        return {"success": True, "output": result.stdout}
    except subprocess.CalledProcessError as e:
        # Erro do próprio comando Git
        error_message = e.stderr or e.stdout
        # Erro comum de autenticação
        if "Authentication failed" in error_message or "could not read Username" in error_message:
            error_message += "\n\nAVISO: Falha na autenticação.\nVerifique se o seu Token de Acesso Pessoal (PAT) está configurado corretamente no Git Credential Manager."
        return {"success": False, "error": error_message}
    except FileNotFoundError:
        # Erro: Git não instalado
        return {"success": False, "error": "Erro: O 'git' não foi encontrado. Ele está instalado e no PATH do sistema?"}
    except Exception as e:
        return {"success": False, "error": f"Um erro inesperado ocorreu: {str(e)}"}

# --- Funções de Configuração ---

def save_repo_path(path):
    """Salva o caminho do repositório no config.ini"""
    config = configparser.ConfigParser()
    config['DEFAULT'] = {'RepoPath': path}
    try:
        with open(CONFIG_FILE, 'w') as configfile:
            config.write(configfile)
    except IOError as e:
        messagebox.showerror("Erro ao Salvar", f"Não foi possível salvar a configuração: {e}")

def load_repo_path():
    """Lê o caminho do repositório do config.ini"""
    if not os.path.exists(CONFIG_FILE):
        return None
        
    config = configparser.ConfigParser()
    try:
        config.read(CONFIG_FILE)
        path = config['DEFAULT'].get('RepoPath')
        if path and os.path.isdir(path): # Verifica se o caminho guardado ainda existe
            return path
        else:
            return None # O caminho guardado não é mais válido
    except Exception:
        return None

# --- Janela Principal de Upload (A que já tínhamos) ---

class MainUploaderWindow:
    def __init__(self, root, repo_path):
        self.root = root
        self.repo_path = repo_path
        
        self.root.title(f"Simples Uploader Git - [{os.path.basename(repo_path)}]")
        self.root.geometry("600x400")
        
        # Frame principal
        frame = tk.Frame(root, padx=10, pady=10)
        frame.pack(fill=tk.BOTH, expand=True)

        # Campo de Mensagem de Commit
        lbl_commit = tk.Label(frame, text="Mensagem de Commit:")
        lbl_commit.pack(anchor="w")

        self.entry_commit_message = tk.Entry(frame, width=70)
        self.entry_commit_message.pack(fill=tk.X, pady=5)

        # Botão de Envio
        self.btn_send = tk.Button(frame, text="Salvar e Enviar", command=self.start_git_thread, 
                             font=("Arial", 10, "bold"), bg="#2a9d8f", fg="white", height=2)
        self.btn_send.pack(pady=10, fill=tk.X)

        # Painel de Log
        lbl_log = tk.Label(frame, text="Log de Saída:")
        lbl_log.pack(anchor="w", pady=(10, 0))

        self.text_log = scrolledtext.ScrolledText(frame, height=15, state="disabled", 
                                             wrap=tk.WORD, bg="#f0f0f0")
        self.text_log.pack(fill=tk.BOTH, expand=True)
        
        # Botão para mudar de repositório
        btn_change_repo = tk.Button(frame, text="Mudar Repositório", command=self.change_repository)
        btn_change_repo.pack(side=tk.RIGHT, pady=(5,0))

    def log_message(self, message):
        """Adiciona uma mensagem ao painel de log."""
        self.text_log.config(state='normal')
        self.text_log.insert(tk.END, message + "\n")
        self.text_log.config(state='disabled')
        self.text_log.see(tk.END)

    def run_git_operations(self):
        """Função que roda os comandos Git em sequência."""
        commit_message = self.entry_commit_message.get()
        if not commit_message:
            messagebox.showwarning("Erro", "A mensagem de commit não pode estar vazia.")
            return

        self.text_log.config(state='normal')
        self.text_log.delete('1.0', tk.END)
        self.text_log.config(state='disabled')
        self.btn_send.config(text="Enviando...", state="disabled")

        self.log_message(f"Iniciando processo para: {self.repo_path}\n")

        # ETAPA 1: git add .
        self.log_message("PASSO 1: Adicionando todos os arquivos (git add .)...")
        add_result = run_git_command(["git", "add", "."], self.repo_path)
        
        if not add_result["success"]:
            self.log_message(f"FALHA no 'git add':\n{add_result['error']}")
            self.btn_send.config(text="Salvar e Enviar", state="normal")
            return
        self.log_message("Sucesso (add).\n")

        # ETAPA 2: git commit
        self.log_message(f"PASSO 2: Fazendo commit (git commit -m \"{commit_message}\")...")
        commit_result = run_git_command(["git", "commit", "-m", commit_message], self.repo_path)
        
        if not commit_result["success"]:
            if "nothing to commit" in commit_result["error"]:
                self.log_message("AVISO: Nada para commitar. Seus arquivos já estão atualizados.\n")
            else:
                self.log_message(f"FALHA no 'git commit':\n{commit_result['error']}\n")
        else:
            self.log_message("Sucesso (commit).\n")

        # ETAPA 3: git push
        self.log_message("PASSO 3: Enviando para o GitHub (git push)...")
        push_result = run_git_command(["git", "push"], self.repo_path)
        
        if not push_result["success"]:
            self.log_message(f"FALHA no 'git push':\n{push_result['error']}")
        else:
            self.log_message("Sucesso (push).\n")
            self.log_message("--- PROCESSO CONCLUÍDO ---")
            self.entry_commit_message.delete(0, tk.END)

        self.btn_send.config(text="Salvar e Enviar", state="normal")

    def start_git_thread(self):
        threading.Thread(target=self.run_git_operations, daemon=True).start()
        
    def change_repository(self):
        """Apaga o config e reinicia a app para mostrar a tela de setup"""
        if messagebox.askyesno("Mudar Repositório", "Isto irá limpar a configuração atual e reiniciar a aplicação. Deseja continuar?"):
            try:
                if os.path.exists(CONFIG_FILE):
                    os.remove(CONFIG_FILE)
                # Reinicia a aplicação (fechando a janela atual)
                self.root.destroy()
                main() # Chama a função principal de inicialização
            except OSError as e:
                messagebox.showerror("Erro", f"Não foi possível apagar o {CONFIG_FILE}: {e}")


# --- Janela de Configuração/Clone (A NOVA TELA) ---

class SetupWindow:
    def __init__(self, root):
        self.root = root
        self.root.title("Configuração Inicial - Clonar Repositório")
        self.root.geometry("600x350")
        
        frame = tk.Frame(root, padx=10, pady=10)
        frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(frame, text="Bem-vindo! Parece ser a primeira vez que usa este programa.").pack(anchor="w", pady=(0, 10))
        tk.Label(frame, text="URL do Repositório (HTTPS):").pack(anchor="w")
        self.entry_url = tk.Entry(frame)
        self.entry_url.pack(fill=tk.X, pady=5)
        
        tk.Label(frame, text="Onde salvar? (Escolha uma pasta-mãe. Ex: C:/MeusProjetos)").pack(anchor="w")
        
        frame_path = tk.Frame(frame)
        frame_path.pack(fill=tk.X)
        self.entry_path = tk.Entry(frame_path)
        self.entry_path.pack(side=tk.LEFT, fill=tk.X, expand=True)
        btn_browse = tk.Button(frame_path, text="Procurar...", command=self.browse_directory)
        btn_browse.pack(side=tk.RIGHT, padx=(5,0))

        self.btn_clone = tk.Button(frame, text="Clonar e Salvar", command=self.start_clone_thread,
                                   font=("Arial", 10, "bold"), bg="#007bff", fg="white", height=2)
        self.btn_clone.pack(pady=20, fill=tk.X)
        
        tk.Label(frame, text="Status:").pack(anchor="w")
        self.lbl_status = tk.Label(frame, text="Aguardando...", bg="#f0f0f0", anchor="w", justify=tk.LEFT, height=6)
        self.lbl_status.pack(fill=tk.BOTH, expand=True)

    def browse_directory(self):
        """Abre o seletor de pastas."""
        path = filedialog.askdirectory()
        if path:
            self.entry_path.delete(0, tk.END)
            self.entry_path.insert(0, path)

    def start_clone_thread(self):
        """Inicia o clone em uma thread para não travar a GUI."""
        self.btn_clone.config(text="Clonando...", state="disabled")
        self.lbl_status.config(text="Iniciando clone...")
        
        url = self.entry_url.get()
        parent_path = self.entry_path.get()
        
        threading.Thread(target=self.clone_repo, args=(url, parent_path), daemon=True).start()

    def clone_repo(self, url, parent_path):
        """Executa a lógica de 'git clone'."""
        if not url or not parent_path:
            self.lbl_status.config(text="Erro: O URL e a pasta-mãe são obrigatórios.")
            self.btn_clone.config(text="Clonar e Salvar", state="normal")
            return

        # Tenta extrair o nome do repositório do URL (ex: "meu-projeto.git" -> "meu-projeto")
        try:
            repo_name = url.split('/')[-1]
            if repo_name.endswith(".git"):
                repo_name = repo_name[:-4]
        except Exception:
            self.lbl_status.config(text="Erro: URL do repositório inválido.")
            self.btn_clone.config(text="Clonar e Salvar", state="normal")
            return
            
        # O caminho final onde o repositório ficará
        final_repo_path = os.path.join(parent_path, repo_name)

        if os.path.isdir(final_repo_path):
            # O diretório já existe. Assumimos que é o nosso repositório.
            self.lbl_status.config(text=f"A pasta '{final_repo_path}' já existe.\nAssumindo que é o repositório correto e guardando o caminho.")
            save_repo_path(final_repo_path)
            messagebox.showinfo("Sucesso", f"O caminho '{final_repo_path}' já existia e foi guardado com sucesso.")
            self.root.after(100, self.restart_app) # Reinicia a app
            return

        # Executa o 'git clone'
        self.lbl_status.config(text=f"Executando:\ngit clone {url}\nEm: {final_repo_path}")
        
        # O 'clone' não precisa de 'cwd', ele cria o diretório
        clone_result = run_git_command(["git", "clone", url, final_repo_path])
        
        if clone_result["success"]:
            self.lbl_status.config(text="Clone realizado com sucesso!")
            save_repo_path(final_repo_path) # Salva o caminho
            messagebox.showinfo("Sucesso", "Repositório clonado e guardado com sucesso!\nA aplicação será reiniciada com o novo repositório.")
            self.root.after(100, self.restart_app) # Reinicia a app
        else:
            self.lbl_status.config(text=f"FALHA no 'git clone':\n{clone_result['error']}")
            self.btn_clone.config(text="Clonar e Salvar", state="normal")
            
    def restart_app(self):
        """Fecha a janela atual e reinicia o processo 'main'."""
        self.root.destroy()
        main()

# --- Lógica Principal de Inicialização ---

def main():
    root = tk.Tk()
    
    # Tenta carregar o caminho do repositório
    repo_path = load_repo_path()
    
    if repo_path:
        # Se encontrou um caminho válido, abre a janela principal
        root.deiconify() # Mostra a janela (se estava escondida)
        app = MainUploaderWindow(root, repo_path)
    else:
        # Se não encontrou, esconde a janela 'root' e abre a de Setup
        root.withdraw()
        setup_root = Toplevel(root)
        setup_app = SetupWindow(setup_root)
        setup_root.protocol("WM_DELETE_WINDOW", root.destroy) # Fecha tudo se o user fechar o setup

    root.mainloop()

if __name__ == "__main__":
    main()