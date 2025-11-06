import tkinter as tk
from tkinter import messagebox, scrolledtext, filedialog, LabelFrame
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
        if "Authentication failed" in error_message or "could not read Username" in error_message:
            error_message += "\n\nAVISO: Falha na autenticação.\nVerifique o seu Token de Acesso (PAT)."
        return {"success": False, "error": error_message}
    except FileNotFoundError:
        return {"success": False, "error": "Erro: O 'git' não foi encontrado. Ele está instalado e no PATH do sistema?"}
    except Exception as e:
        return {"success": False, "error": f"Um erro inesperado ocorreu: {str(e)}"}

# --- Funções de Configuração ---

def save_repo_path(path):
    config = configparser.ConfigParser()
    config['DEFAULT'] = {'RepoPath': path}
    try:
        with open(CONFIG_FILE, 'w') as configfile:
            config.write(configfile)
    except IOError as e:
        messagebox.showerror("Erro ao Salvar", f"Não foi possível salvar a configuração: {e}")

def load_repo_path():
    if not os.path.exists(CONFIG_FILE):
        return None
    config = configparser.ConfigParser()
    try:
        config.read(CONFIG_FILE)
        path = config['DEFAULT'].get('RepoPath')
        if path and os.path.isdir(path):
            return path
        else:
            return None
    except Exception:
        return None

# --- Janela Principal (Tudo-em-Um) ---

class GitControlApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Estação de Controle Git")
        self.root.geometry("700x750") # Janela maior para caber tudo
        
        self.repo_path = load_repo_path()
        
        main_frame = tk.Frame(root, padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- Frame de Status Atual ---
        frame_status = LabelFrame(main_frame, text="Status do Repositório", padx=10, pady=10)
        frame_status.pack(fill=tk.X, pady=5)
        
        self.lbl_repo_status = tk.Label(frame_status, text="Repositório Atual: Nenhum", font=("Arial", 9, "italic"))
        self.lbl_repo_status.pack(anchor="w")
        
        self.btn_change_repo = tk.Button(frame_status, text="Esquecer/Mudar Repositório", command=self.change_repository,
                                         font=("Arial", 8))
        self.btn_change_repo.pack(anchor="w", pady=(5,0))

        # --- ETAPA 1: CLONAR (Configuração) ---
        self.frame_clone = LabelFrame(main_frame, text="Etapa 1: Conectar / Clonar (Só na 1ª vez)", padx=10, pady=10)
        self.frame_clone.pack(fill=tk.X, pady=5)
        
        tk.Label(self.frame_clone, text="URL do Repositório (HTTPS):").pack(anchor="w")
        self.entry_url = tk.Entry(self.frame_clone)
        self.entry_url.pack(fill=tk.X, pady=5)
        
        tk.Label(self.frame_clone, text="Onde salvar? (Pasta-Mãe):").pack(anchor="w")
        frame_path = tk.Frame(self.frame_clone)
        frame_path.pack(fill=tk.X)
        self.entry_path = tk.Entry(frame_path)
        self.entry_path.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.btn_browse = tk.Button(frame_path, text="Procurar...", command=self.browse_directory)
        self.btn_browse.pack(side=tk.RIGHT, padx=(5,0))

        self.btn_clone = tk.Button(self.frame_clone, text="Clonar e Configurar", 
                                   command=self.start_clone_thread, 
                                   font=("Arial", 10, "bold"), bg="#007bff", fg="white")
        self.btn_clone.pack(pady=10, fill=tk.X)

        # --- ETAPA 2: ATUALIZAR (Pull) ---
        self.frame_pull = LabelFrame(main_frame, text="Etapa 2: Atualizar (git pull)", padx=10, pady=10)
        self.frame_pull.pack(fill=tk.X, pady=5)
        
        self.btn_pull = tk.Button(self.frame_pull, text="1. Atualizar do GitHub (Pull)", 
                                  command=self.start_pull_thread, 
                                  font=("Arial", 10, "bold"), bg="#17a2b8", fg="white")
        self.btn_pull.pack(fill=tk.X)

        # --- ETAPA 3: ADICIONAR (Add) ---
        self.frame_add = LabelFrame(main_frame, text="Etapa 3: Adicionar Arquivos (git add)", padx=10, pady=10)
        self.frame_add.pack(fill=tk.X, pady=5)
        
        self.btn_add = tk.Button(self.frame_add, text="2. Adicionar TODOS os arquivos (git add .)", 
                                 command=self.start_add_thread, 
                                 font=("Arial", 10, "bold"), bg="#ffc107", fg="black")
        self.btn_add.pack(fill=tk.X)
        # (Nota: No futuro, podemos substituir este botão por um seletor de arquivos)

        # --- ETAPA 4: COMMIT ---
        self.frame_commit = LabelFrame(main_frame, text="Etapa 4: Salvar (git commit)", padx=10, pady=10)
        self.frame_commit.pack(fill=tk.X, pady=5)
        
        tk.Label(self.frame_commit, text="Mensagem de Commit (Obrigatória):").pack(anchor="w")
        self.entry_commit_message = tk.Entry(self.frame_commit)
        self.entry_commit_message.pack(fill=tk.X, pady=5)
        self.btn_commit = tk.Button(self.frame_commit, text="3. Fazer Commit", 
                                    command=self.start_commit_thread, 
                                    font=("Arial", 10, "bold"), bg="#2a9d8f", fg="white")
        self.btn_commit.pack(fill=tk.X)

        # --- ETAPA 5: ENVIAR (Push) ---
        self.frame_push = LabelFrame(main_frame, text="Etapa 5: Enviar (git push)", padx=10, pady=10)
        self.frame_push.pack(fill=tk.X, pady=5)
        
        self.btn_push = tk.Button(self.frame_push, text="4. Enviar para o GitHub (Push)", 
                                  command=self.start_push_thread, 
                                  font=("Arial", 10, "bold"), bg="#dc3545", fg="white")
        self.btn_push.pack(fill=tk.X)
        
        # --- LOG DE SAÍDA ---
        frame_log = LabelFrame(main_frame, text="Log de Saída", padx=10, pady=10)
        frame_log.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.text_log = scrolledtext.ScrolledText(frame_log, height=10, state="disabled", 
                                             wrap=tk.WORD, bg="#f0f0f0")
        self.text_log.pack(fill=tk.BOTH, expand=True)
        
        # --- Inicia o estado da UI ---
        self.update_ui_state()

    def log_message(self, message, clear=False):
        """Adiciona uma mensagem ao painel de log."""
        self.text_log.config(state='normal')
        if clear:
            self.text_log.delete('1.0', tk.END)
        self.text_log.insert(tk.END, f"{message}\n")
        self.text_log.config(state='disabled')
        self.text_log.see(tk.END)

    def update_ui_state(self):
        """Ativa/Desativa os campos com base na existência do repo_path."""
        if self.repo_path and os.path.isdir(self.repo_path):
            # Estado "CONFIGURADO"
            self.lbl_repo_status.config(text=f"Repositório Atual: {self.repo_path}", fg="green")
            
            # --- CORREÇÃO AQUI ---
            # Desativa Etapa 1 (Clonar) - Apenas widgets interativos
            self.entry_url.config(state="disabled")
            self.entry_path.config(state="disabled")
            self.btn_browse.config(state="disabled")
            self.btn_clone.config(state="disabled")
            # ---------------------
            
            # Ativa Etapas 2, 3, 4, 5
            self.btn_pull.config(state="normal")
            self.btn_add.config(state="normal")
            self.btn_commit.config(state="normal")
            self.entry_commit_message.config(state="normal")
            self.btn_push.config(state="normal")
            self.btn_change_repo.config(state="normal")
            
            self.log_message(f"Repositório '{os.path.basename(self.repo_path)}' carregado. Pronto para usar.", clear=True)

        else:
            # Estado "NÃO CONFIGURADO"
            self.lbl_repo_status.config(text="Repositório Atual: Nenhum. Use a Etapa 1.", fg="red")
            
            # --- CORREÇÃO AQUI ---
            # Ativa Etapa 1 (Clonar) - Apenas widgets interativos
            self.entry_url.config(state="normal")
            self.entry_path.config(state="normal")
            self.btn_browse.config(state="normal")
            self.btn_clone.config(state="normal")
            # ---------------------

            # Desativa Etapas 2, 3, 4, 5
            self.btn_pull.config(state="disabled")
            self.btn_add.config(state="disabled")
            self.btn_commit.config(state="disabled")
            self.entry_commit_message.config(state="disabled")
            self.btn_push.config(state="disabled")
            self.btn_change_repo.config(state="disabled")
            
            self.log_message("Bem-vindo. Por favor, clone um repositório para começar.", clear=True)
            
    def browse_directory(self):
        path = filedialog.askdirectory()
        if path:
            self.entry_path.delete(0, tk.END)
            self.entry_path.insert(0, path)

    # --- Funções de Thread ---

    def start_clone_thread(self):
        url = self.entry_url.get()
        parent_path = self.entry_path.get()
        if not url or not parent_path:
            messagebox.showwarning("Erro", "URL e Pasta-Mãe são obrigatórios.")
            return
            
        self.log_message(f"Iniciando clone de {url}...", clear=True)
        # Desativa todos os botões durante a operação
        self.disable_all_buttons()
        
        threading.Thread(target=self.clone_repo, args=(url, parent_path), daemon=True).start()

    def clone_repo(self, url, parent_path):
        try:
            repo_name = url.split('/')[-1]
            if repo_name.endswith(".git"):
                repo_name = repo_name[:-4]
        except Exception:
            self.log_message("Erro: URL do repositório inválido.")
            self.root.after(100, self.update_ui_state) # Re-ativa a UI de clone
            return
            
        final_repo_path = os.path.join(parent_path, repo_name)

        if os.path.isdir(final_repo_path):
            self.log_message(f"A pasta '{final_repo_path}' já existe. Assumindo como o repositório.")
            save_repo_path(final_repo_path)
            self.repo_path = final_repo_path
            self.root.after(100, self.update_ui_state) # Atualiza a UI para o modo "Configurado"
            return

        self.log_message(f"Executando 'git clone' em {final_repo_path}...")
        clone_result = run_git_command(["git", "clone", url, final_repo_path])
        
        if clone_result["success"]:
            self.log_message("Clone realizado com sucesso!")
            save_repo_path(final_repo_path)
            self.repo_path = final_repo_path
            self.root.after(100, self.update_ui_state) # Atualiza a UI para o modo "Configurado"
        else:
            self.log_message(f"FALHA no 'git clone':\n{clone_result['error']}")
            self.root.after(100, self.update_ui_state) # Re-ativa a UI de clone

    # --- Funções das Etapas 2-5 ---

    def start_pull_thread(self):
        self.log_message("--- Iniciando 'git pull' ---", clear=True)
        self.disable_all_buttons()
        threading.Thread(target=self.run_git_pull, daemon=True).start()

    def run_git_pull(self):
        pull_result = run_git_command(["git", "pull"], self.repo_path)
        if not pull_result["success"]:
            self.log_message(f"FALHA no 'git pull':\n{pull_result['error']}")
        else:
            self.log_message(f"Sucesso! Repositório atualizado.\n{pull_result['output']}")
        self.root.after(100, self.update_ui_state) # Re-ativa a UI

    def start_add_thread(self):
        self.log_message("--- Iniciando 'git add .' ---", clear=True)
        self.disable_all_buttons()
        threading.Thread(target=self.run_git_add, daemon=True).start()

    def run_git_add(self):
        add_result = run_git_command(["git", "add", "."], self.repo_path)
        if not add_result["success"]:
            self.log_message(f"FALHA no 'git add':\n{add_result['error']}")
        else:
            self.log_message(f"Sucesso ('git add .')\n{add_result['output']}")
            self.log_message("Próximo passo: Escreva a mensagem e clique em 'Commit'.")
        self.root.after(100, self.update_ui_state) # Re-ativa a UI

    def start_commit_thread(self):
        commit_message = self.entry_commit_message.get()
        if not commit_message:
            messagebox.showwarning("Erro", "A mensagem de commit não pode estar vazia.")
            return
            
        self.log_message(f"--- Iniciando 'git commit' ---", clear=True)
        self.disable_all_buttons()
        threading.Thread(target=self.run_git_commit, args=(commit_message,), daemon=True).start()

    def run_git_commit(self, message):
        commit_result = run_git_command(["git", "commit", "-m", message], self.repo_path)
        if not commit_result["success"]:
            if "nothing to commit" in commit_result["error"]:
                self.log_message("AVISO: Nada para commitar. (Você usou 'git add'?)")
            else:
                self.log_message(f"FALHA no 'git commit':\n{commit_result['error']}")
        else:
            self.log_message(f"Sucesso! Alterações salvas (commit).\n{commit_result['output']}")
            self.log_message("Próximo passo: Clique em 'Enviar (Push)'.")
            self.entry_commit_message.delete(0, tk.END) # Limpa a caixa de msg
        self.root.after(100, self.update_ui_state) # Re-ativa a UI

    def start_push_thread(self):
        self.log_message("--- Iniciando 'git push' ---", clear=True)
        self.disable_all_buttons()
        threading.Thread(target=self.run_git_push, daemon=True).start()

    def run_git_push(self):
        push_result = run_git_command(["git", "push"], self.repo_path)
        if not push_result["success"]:
            self.log_message(f"FALHA no 'git push':\n{push_result['error']}")
        else:
            self.log_message(f"Sucesso! Alterações enviadas para o GitHub.\n{push_result['output']}")
        self.root.after(100, self.update_ui_state) # Re-ativa a UI

    def change_repository(self):
        """Apaga o config e reinicia a app para mostrar a tela de setup"""
        if messagebox.askyesno("Mudar Repositório", "Isto irá 'esquecer' o repositório atual e reativar a Etapa 1 (Clonar). Deseja continuar?"):
            try:
                if os.path.exists(CONFIG_FILE):
                    os.remove(CONFIG_FILE)
                self.repo_path = None
                self.update_ui_state() # Atualiza a UI para o modo "Não Configurado"
            except OSError as e:
                messagebox.showerror("Erro", f"Não foi possível apagar o {CONFIG_FILE}: {e}")
                
    def disable_all_buttons(self):
        """Desativa botões durante uma operação em thread."""
        self.btn_clone.config(state="disabled")
        self.btn_pull.config(state="disabled")
        self.btn_add.config(state="disabled")
        self.btn_commit.config(state="disabled")
        self.btn_push.config(state="disabled")
        self.btn_change_repo.config(state="disabled")

# --- Lógica Principal de Inicialização ---

def main():
    root = tk.Tk()
    app = GitControlApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()