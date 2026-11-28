"""
SuporteApp - Um aplicativo de suporte com interface gráfica para copiar textos, editar configurações e iniciar um jogo Snake.
Contém funcionalidades para atualização automática, gerenciamento de configurações e notas.
"""

import os
import sys
import ttkbootstrap as ttk

import tkinter as tk
from tkinter import (
    simpledialog,
    scrolledtext,
    filedialog,
    messagebox,
    colorchooser,
)
import json
import hashlib
import subprocess
import time
import shutil
import traceback
import urllib.request
import webbrowser
import winsound
import re
import threading
from typing import Optional, Dict, List, Tuple, Any

from snake_game import SnakeGame

try:
    import keyboard
except ImportError:
    keyboard = None


APP_VERSION = "3.6.1"
VERSION_URL = "https://raw.githubusercontent.com/DreamerJP/SuporteApp/main/version.json"

# Constantes para cores e caminhos de arquivo
DEFAULT_BG_COLOR = "#FFFFFF"  # Cor de fundo padrão
DEFAULT_WINDOW_SIZE = "800x600+100+100"
DEFAULT_BG_IMAGE_PATH = "background.png"
CONFIG_FILE = "config.txt"
TEXTS_FILE = "texts.json"
NOTEPAD_FILE = "notepad.json"
SCORES_FILE = "scoresnake.dat"


def app_dir():
    """Pasta dos arquivos do usuário: ao lado do executável, ou do código quando roda pelo fonte."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_resource_path(relative_path):
    """Caminho de um recurso embutido no executável (ou da pasta do código)."""
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def write_json_atomic(path, data, encoding=None, **dump_args):
    """Grava num arquivo temporário e só então substitui: uma queda no meio não corrompe o original."""
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding=encoding) as file:
        json.dump(data, file, **dump_args)
        file.flush()
        os.fsync(file.fileno())
    os.replace(tmp_path, path)


def parse_version(text):
    return tuple(int(n) for n in re.findall(r"\d+", text))


class Updater:
    """
    Gerencia a verificação e atualização do aplicativo.

    Atributos:
        current_version (str): Versão atual do aplicativo.
        version_url (str): URL para verificação de uma nova versão.
    """

    def __init__(self, current_version):
        self.current_version = current_version
        self.version_url = VERSION_URL

    def check_for_updates(self) -> Optional[Dict[str, Any]]:
        """Retorna as informações da versão publicada, se for mais nova que a atual."""
        try:
            with urllib.request.urlopen(self.version_url, timeout=10) as response:
                version_info = json.load(response)
            if parse_version(version_info["version"]) > parse_version(
                self.current_version
            ):
                return version_info
        except Exception as e:
            print(f"Erro ao verificar atualizações: {e}")
        return None

    @staticmethod
    def remove_leftovers():
        """
        Apaga a cópia antiga deixada pela última atualização. Ela só pode ser apagada
        depois que o programa antigo termina de fechar, por isso tenta por alguns segundos.
        """
        if not getattr(sys, "frozen", False):
            return
        exe_dir = os.path.dirname(sys.executable)

        def stale_extract_dirs():
            # Só para quem vem da 3.6: ela extraía em pastas _MEI ao lado do executável e as
            # deixava para trás quando o próprio atualizador a fechava à força. Esta versão
            # extrai na pasta temporária do Windows; se o executável estiver nessa pasta,
            # as _MEI dela são de programas em uso e não podem ser tocadas.
            # Pode ser removido numa versão posterior.
            if os.path.normcase(exe_dir) == os.path.normcase(
                os.path.dirname(sys._MEIPASS)
            ):
                return []
            return [
                os.path.join(exe_dir, name)
                for name in os.listdir(exe_dir)
                if name.startswith("_MEI") and os.path.isdir(os.path.join(exe_dir, name))
            ]

        def remove():
            for _ in range(15):
                pending = False
                for suffix in (".old", ".new"):
                    path = sys.executable + suffix
                    try:
                        if os.path.exists(path):
                            os.remove(path)
                    except OSError:
                        pending = True
                for path in stale_extract_dirs():
                    shutil.rmtree(path, ignore_errors=True)
                    if os.path.exists(path):
                        pending = True
                if not pending:
                    return
                time.sleep(1)

        threading.Thread(target=remove, daemon=True).start()

    def download(self, version_info: Dict[str, Any]) -> str:
        """Baixa o novo executável ao lado do atual e confere se ele está íntegro."""
        new_path = sys.executable + ".new"
        with urllib.request.urlopen(
            version_info["download_url"], timeout=60
        ) as response, open(new_path, "wb") as file:
            shutil.copyfileobj(response, file)

        with open(new_path, "rb") as file:
            content = file.read()
        expected_hash = version_info.get("sha256")
        if not content.startswith(b"MZ") or (
            expected_hash
            and hashlib.sha256(content).hexdigest() != expected_hash.lower()
        ):
            os.remove(new_path)
            raise ValueError("O arquivo baixado não é o executável esperado.")
        return new_path

    @staticmethod
    def install_and_restart(new_path: str) -> None:
        """
        Troca o executável por renomeação: o Windows permite renomear um executável
        em uso, mas não sobrescrevê-lo. Em caso de falha, o original volta ao lugar.
        """
        current = sys.executable
        old_path = current + ".old"
        if os.path.exists(old_path):
            os.remove(old_path)
        os.replace(current, old_path)
        try:
            os.replace(new_path, current)
        except OSError:
            os.replace(old_path, current)
            raise
        # Sem isto, o executável novo herda a pasta temporária do atual e o
        # fechamento do atual falha ao apagá-la (aviso "Failed to remove temporary directory").
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        subprocess.Popen([current], cwd=os.path.dirname(current), env=env)


class ConfigManager:
    """
    Gerencia o carregamento e salvamento das configurações do aplicativo.

    As configurações incluem caminhos de arquivos, temas e tamanhos de janelas.
    """

    def __init__(self):
        self.config_path = os.path.join(app_dir(), CONFIG_FILE)
        self.default_config = {
            "bg_image_path": DEFAULT_BG_IMAGE_PATH,
            "sound_enabled": True,
            "bg_color": DEFAULT_BG_COLOR,
            "show_edit_buttons": True,
            "window_size_normal": DEFAULT_WINDOW_SIZE,
            "window_size_notepad": "800x800+100+100",
            "notepad_expanded": True,
            "last_bg_image_path": DEFAULT_BG_IMAGE_PATH,
            "last_bg_color": DEFAULT_BG_COLOR,
            "ip_opener_enabled": True,
            "ip_opener_hotkey": "page down",
            "ip_opener_ports": ["8081"],
        }
        self.config: Dict[str, Any] = self.load_config()

    def load_config(self):
        """
        Carrega as configurações a partir do arquivo de configuração ou retorna as configurações padrão.

        Retorna:
            dict: Configurações carregadas.
        """
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r") as file:
                    config = json.load(file)
                    for key in self.default_config:
                        if key not in config:
                            config[key] = self.default_config[key]
                    return config
            except (json.JSONDecodeError, FileNotFoundError):
                return self.default_config
        return self.default_config

    def save_config(self):
        """Salva as configurações atuais no arquivo de configuração."""
        write_json_atomic(self.config_path, self.config)


class TextManager:
    """
    Gerencia o carregamento e salvamento dos textos que serão copiados pelos botões.
    """

    def __init__(self):
        self.texts_path = os.path.join(app_dir(), TEXTS_FILE)
        self.texts = self.load_texts()
        # Dicionário para armazenar as categorias
        self.categories = self.extract_categories()

    def load_texts(self) -> List[Tuple[str, str, str]]:
        """
        Carrega os textos do arquivo ou retorna uma lista padrão.

        Retorna:
            list: Lista de tuplas (texto, rótulo do botão, categoria).
        """
        if os.path.exists(self.texts_path):
            try:
                with open(self.texts_path, "r", encoding="utf-8") as file:
                    data = json.load(file)
                    # Se for uma lista simples de tuplas [texto, rótulo]
                    if isinstance(data, list) and len(data) > 0:
                        # Verifica o formato dos dados
                        if isinstance(data[0], list):
                            # Se já tiver 3 elementos, mantém como está
                            if len(data[0]) == 3:
                                return data
                            # Se tiver 2 elementos, adiciona a categoria "Geral"
                            elif len(data[0]) == 2:
                                return [(text, label, "Geral") for text, label in data]
            except (json.JSONDecodeError, FileNotFoundError):
                pass
        return [("EXEMPLO", "BOTÃO", "Geral")]

    def save_texts(self):
        """Salva os textos atuais no arquivo de configuração, mantendo a formatação UTF-8."""
        write_json_atomic(
            self.texts_path, self.texts, encoding="utf-8", ensure_ascii=False, indent=4
        )

    def extract_categories(self):
        """Extrai as categorias únicas dos textos carregados."""
        categories = set()
        for item in self.texts:
            # Se o item tiver categoria, usa ela; senão, usa 'Geral'
            if len(item) >= 3:
                categories.add(item[2])
            else:
                categories.add("Geral")

        # Garante que 'Geral' sempre exista
        categories.add("Geral")
        return sorted(list(categories))

    def add_category(self, category_name):
        """Adiciona uma nova categoria se ela não existir."""
        if category_name and category_name not in self.categories:
            self.categories.append(category_name)
            self.categories.sort()
            return True
        return False

    def rename_category(self, old_name, new_name):
        """Renomeia uma categoria e atualiza todos os textos associados."""
        if old_name in self.categories and new_name and new_name not in self.categories:
            # Atualiza todos os textos com a categoria antiga
            for i, item in enumerate(self.texts):
                if len(item) >= 3 and item[2] == old_name:
                    self.texts[i] = (item[0], item[1], new_name)

            # Atualiza a lista de categorias
            self.categories.remove(old_name)
            self.categories.append(new_name)
            self.categories.sort()
            self.save_texts()
            return True
        return False

    def delete_category(self, category_name):
        """Deleta uma categoria e move seus textos para 'Geral'."""
        if category_name in self.categories and category_name != "Geral":
            # Move todos os textos para a categoria 'Geral'
            for i, item in enumerate(self.texts):
                if len(item) >= 3 and item[2] == category_name:
                    self.texts[i] = (item[0], item[1], "Geral")

            # Remove a categoria
            self.categories.remove(category_name)
            self.save_texts()
            return True
        return False


class NotepadManager:
    """
    Gerencia o conteúdo do bloco de notas, permitindo salvar e carregar textos e suas formatações.
    """

    def __init__(self):
        self.notepad_path = os.path.join(app_dir(), NOTEPAD_FILE)

    def load_notepad(self):
        """
        Carrega o conteúdo do bloco de notas, retornando o texto e as formatações (tags).

        Retorna:
            tuple: (texto, lista de tags) ou ("", []) se não for possível carregar.
        """
        if os.path.exists(self.notepad_path):
            try:
                with open(self.notepad_path, "r", encoding="utf-8") as file:
                    data = json.load(file)
                    return data["text"], data["tags"]
            except (FileNotFoundError, json.JSONDecodeError):
                return "", []
        return "", []

    def save_notepad(self, content: str, tags: List[Any]) -> None:
        """
        Salva o conteúdo e as tags (formatações) no arquivo referente ao bloco de notas.

        Parâmetros:
            content (str): Conteúdo do bloco de notas.
            tags (list): Lista de tags aplicadas ao texto.
        """
        data = {"text": content, "tags": tags}
        write_json_atomic(
            self.notepad_path, data, encoding="utf-8", ensure_ascii=False, indent=4
        )


class Tooltip:
    """
    Exibe pequenos textos de apoio (tooltips) para widgets, com um delay configurável.
    """

    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip_window = None
        self.id = None
        self.x = self.y = 0
        self.widget.bind("<Enter>", self.showtip)
        self.widget.bind("<Leave>", self.hidetip)

    def showtip(self, event=None):
        """Agenda a exibição do tooltip com um pequeno delay."""
        self.id = self.widget.after(100, self.display_tip)

    def display_tip(self):
        """Cria e exibe a janela do tooltip próximo ao widget."""
        if self.tip_window or not self.text:
            return
        x, y, _, _ = self.widget.bbox("insert")
        x += self.widget.winfo_rootx() + 25
        y += self.widget.winfo_rooty() + 25

        self.tip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")

        label = tk.Label(
            tw,
            text=self.text,
            justify=tk.LEFT,
            background="#ffffe0",
            relief=tk.SOLID,
            borderwidth=1,
            font=("tahoma", 8, "normal"),
        )
        label.pack()

    def hidetip(self, event=None):
        """Remove o tooltip da tela e limpa o timer."""
        if self.tip_window:
            self.tip_window.destroy()
        self.tip_window = None
        if self.id:
            self.widget.after_cancel(self.id)
            self.id = None


class SupportApp:
    """
    Gerencia a interface principal do SuporteApp, incluindo a criação de botões, menus, bloco de notas e integração com o jogo Snake.
    """

    def __init__(self, root):
        self.root = root
        self.root.title("SuporteApp")

        try:
            self.root.iconbitmap(get_resource_path("ico.ico"))
        except Exception as e:
            print(f"Icone não carregado: {e}")

        self.current_version = APP_VERSION
        self.updater = Updater(self.current_version)
        self.updating = False
        self.check_updates()

        # Inicializa os gerenciadores
        self.config_manager = ConfigManager()
        self.text_manager = TextManager()
        self.notepad_manager = NotepadManager()

        # Carrega as configurações
        self.config = self.config_manager.config
        self.texts = self.text_manager.texts

        self.initialize_audio()

        # Variável para armazenar a categoria atual
        self.current_category = "Todas"

        # Define a geometria inicial
        initial_size = self.config.get(
            (
                "window_size_notepad"
                if self.config["notepad_expanded"]
                else "window_size_normal"
            ),
            DEFAULT_WINDOW_SIZE,
        )
        self.root.geometry(initial_size)
        self.root.update_idletasks()  # Força atualização do layout

        # Initialize button_windows
        self.button_windows = []
        # Drag-and-drop mode for reordering buttons
        self.drag_mode = False
        self._drag_data = {"widget": None, "start_idx": None, "drag_window": None}

        # Inicializa o IP Opener (Hotkey)
        self.ip_opener_var = tk.BooleanVar(
            value=self.config.get("ip_opener_enabled", True)
        )
        self.setup_ip_opener()

        self.window_size_job = None
        self.setup_ui()

        self.undo_stack = []
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def on_close(self):
        """Ao fechar a janela, grava as notas e o tamanho pendente antes de sair."""
        self.save_notepad()
        if self.window_size_job:
            self.root.after_cancel(self.window_size_job)
            self.store_window_size()
        if keyboard:
            try:
                keyboard.unhook_all()
            except Exception:
                pass
        self.root.destroy()

    def initialize_audio(self):
        self.click_sound = get_resource_path("click.wav")
        self.audio_available = os.path.exists(self.click_sound)

    def play_click(self):
        if self.config["sound_enabled"] and self.audio_available:
            winsound.PlaySound(
                self.click_sound,
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
            )

    def check_updates(self) -> None:
        """
        Verifica e notifica sobre atualizações disponíveis em uma thread separada.
        """
        threading.Thread(target=self._run_update_check, daemon=True).start()

    def _run_update_check(self) -> None:
        """Executa a verificação de atualização em background."""
        try:
            version_info = self.updater.check_for_updates()
            if version_info:
                # Retorna para a thread principal para exibir a UI
                self.root.after(0, self._prompt_update, version_info)
        except Exception as e:
            print(f"Erro na verificação de atualização (thread): {e}")

    def _prompt_update(self, version_info: Dict[str, Any]) -> None:
        """Exibe o prompt de atualização na thread principal."""
        if self.updating:
            return
        if not getattr(sys, "frozen", False):
            messagebox.showinfo(
                "Atualização Disponível",
                f"Uma nova versão ({version_info['version']}) está disponível em:\n{version_info['download_url']}",
            )
            return
        if messagebox.askyesno(
            "Atualização Disponível",
            f"Uma nova versão ({version_info['version']}) está disponível. Deseja atualizar agora?",
        ):
            self.updating = True
            self.root.title("SuporteApp - baixando atualização...")
            threading.Thread(
                target=self._run_download, args=(version_info,), daemon=True
            ).start()

    def _run_download(self, version_info: Dict[str, Any]) -> None:
        try:
            new_path = self.updater.download(version_info)
            self.root.after(0, self._finish_update, new_path)
        except Exception as e:
            error_msg = str(e)
            self.root.after(0, self._update_failed, error_msg)

    def _finish_update(self, new_path: str) -> None:
        self.save_notepad()
        try:
            self.updater.install_and_restart(new_path)
        except Exception as e:
            self._update_failed(str(e))
            return
        self.on_close()

    def _update_failed(self, error_msg: str) -> None:
        self.updating = False
        self.root.title("SuporteApp")
        messagebox.showerror("Erro de Atualização", f"Detalhes: {error_msg}")

    def check_for_updates_manual(self) -> None:
        """Verifica atualizações manualmente (com feedback visual)."""
        threading.Thread(target=self._run_manual_update_check, daemon=True).start()

    def _run_manual_update_check(self) -> None:
        """Executa a verificação manual em background."""
        try:
            version_info = self.updater.check_for_updates()
            self.root.after(0, self._handle_manual_update_result, version_info)
        except Exception as e:
            print(f"Erro na verificação manual: {e}")
            error_msg = str(e)
            self.root.after(
                0,
                lambda: messagebox.showerror(
                    "Erro", f"Erro ao verificar atualizações: {error_msg}"
                ),
            )

    def _handle_manual_update_result(
        self, version_info: Optional[Dict[str, Any]]
    ) -> None:
        """Lida com o resultado da verificação manual na thread principal."""
        if version_info:
            self._prompt_update(version_info)
        else:
            messagebox.showinfo(
                "SuporteApp",
                f"Você já está usando a versão mais recente ({self.current_version}).",
            )

    def setup_ui(self):
        """Configura a interface gráfica (UI), criando canvas, botões, menus e blocos de notas."""
        self.root.configure(bg=self.config["bg_color"])

        # Criar container principal para abas
        self.main_container = ttk.Frame(self.root)
        self.main_container.pack(fill="both", expand=True)

        # Criar sistema de abas
        self.create_tabs()

        # Criar canvas, carregar imagem e criar botões
        self.create_canvas()
        self.load_bg_image()
        self.create_buttons()

        # Criar menu e bloco de notas
        self.create_menu()
        self.create_notepad_widget()
        self.root.bind("<Configure>", self.save_window_size)
        self.style = ttk.Style()
        self.update_button_styles()

    def save_window_size(self, event):
        """Agenda a gravação para quando a janela parar de mudar (arrastar gera dezenas de eventos)."""
        if event.widget == self.root:
            if self.window_size_job:
                self.root.after_cancel(self.window_size_job)
            self.window_size_job = self.root.after(500, self.store_window_size)

    def store_window_size(self):
        """Salva o tamanho atual da janela, incluindo a posição."""
        self.window_size_job = None
        current_geometry = self.root.wm_geometry()
        if not current_geometry:
            return
        if "+" not in current_geometry:
            x = self.root.winfo_x()
            y = self.root.winfo_y()
            current_geometry += f"+{x}+{y}"
        key = (
            "window_size_notepad"
            if self.config["notepad_expanded"]
            else "window_size_normal"
        )
        if self.config.get(key) != current_geometry:
            self.config[key] = current_geometry
            self.config_manager.save_config()

    def create_tabs(self):
        """Cria o sistema de abas para navegação entre categorias."""
        self.notebook = ttk.Notebook(self.main_container)
        self.notebook.pack(fill="x", padx=5, pady=5)

        # Criar aba "Todas"
        self.create_single_tab("Todas")

        # Criar aba para cada categoria
        for category in self.text_manager.categories:
            self.create_single_tab(category)

        tab_names = ["Todas"] + self.text_manager.categories
        if self.current_category in tab_names:
            self.notebook.select(tab_names.index(self.current_category))

        # Bind para detectar mudança de aba
        self.notebook.bind("<<NotebookTabChanged>>", self.on_tab_changed)

    def create_single_tab(self, name):
        """Cria uma aba individual (sem widgets, só placeholder)."""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text=f"  {name}  ")

    def on_tab_changed(self, event=None):
        """Detecta mudança de aba e filtra botões."""
        selected_tab = self.notebook.tab(self.notebook.index("current"), "text").strip()
        self.current_category = selected_tab
        # Apenas recria botões, não toda a GUI
        self.create_buttons()

    def rebuild_tabs(self):
        """Reconstrói todas as abas após mudanças nas categorias."""
        # Destroi o notebook existente
        if hasattr(self, "notebook"):
            self.notebook.destroy()

        # Recriar as abas, de volta acima dos botões
        self.create_tabs()
        self.notebook.pack_configure(before=self.canvas)

    def create_canvas(self):
        self.canvas = tk.Canvas(self.main_container, bg=self.config["bg_color"])
        self.canvas.pack(fill="both", expand=True)

        # Sobreposta ao canvas para que aparecer/sumir não mude o tamanho dele
        self.h_scrollbar = ttk.Scrollbar(
            self.main_container, orient="horizontal", command=self.canvas.xview
        )
        self.canvas.configure(xscrollcommand=self.update_h_scrollbar)
        self.root.bind_all("<MouseWheel>", self.on_mousewheel)

    def update_h_scrollbar(self, first, last):
        self.h_scrollbar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            self.h_scrollbar.place_forget()
        else:
            self.h_scrollbar.place(relx=0, rely=1, relwidth=1, anchor="sw")

    def on_mousewheel(self, event):
        widget = event.widget
        if widget is self.canvas or getattr(widget, "master", None) is self.canvas:
            self.canvas.xview_scroll(-1 if event.delta > 0 else 1, "units")

    def load_bg_image(self):
        """Carrega a imagem configurada; se ela não existir, usa a imagem padrão embutida."""
        self.bg_image = None
        image_path = self.config["bg_image_path"]
        if not os.path.isabs(image_path):
            image_path = os.path.join(app_dir(), image_path)

        for path in (image_path, get_resource_path(DEFAULT_BG_IMAGE_PATH)):
            try:
                self.bg_image = tk.PhotoImage(file=path)
                break
            except tk.TclError as e:
                print(f"Erro ao carregar imagem: {e}")

        if self.bg_image:
            self.canvas.create_image(0, 0, image=self.bg_image, anchor="nw")

    def create_buttons(self):
        # Limpar botões existentes
        for btn in self.button_windows:
            self.canvas.delete(btn)
        self.button_windows = []
        # Configurações de posicionamento
        start_x, start_y = 10, 10
        button_width = 150
        button_height = 30
        padding = 5
        bots_por_coluna = 10
        # Filtra textos por categoria, guardando a posição de cada um na lista completa
        entries = list(enumerate(self.texts))
        if self.current_category != "Todas":
            entries = [
                (i, text)
                for i, text in entries
                if len(text) >= 3 and text[2] == self.current_category
            ]
        filtered_indices = [i for i, _ in entries]
        for idx, (orig_idx, text_item) in enumerate(entries):
            # Garante que text_item sempre tenha 3 elementos
            if len(text_item) == 2:
                text, resumo = text_item
                category = "Geral"
            else:
                text, resumo, category = text_item
            col = idx // bots_por_coluna
            linha = idx % bots_por_coluna
            x = start_x + (col * 185)
            y = start_y + (linha * (button_height + padding))
            btn = ttk.Button(
                self.canvas,
                text=resumo,
                command=lambda t=text: self.copy_to_clipboard(t),
            )
            btn_window = self.canvas.create_window(
                x, y, anchor="nw", window=btn, width=button_width, height=button_height
            )
            self.button_windows.append(btn_window)
            Tooltip(btn, f"Categoria: {category}")
            # --- Drag-and-drop bindings ---
            if self.drag_mode:
                # Only allow drag for main buttons (not edit buttons)
                btn.bind(
                    "<ButtonPress-1>",
                    lambda e, i=idx: self._on_drag_start(e, i, filtered_indices),
                )
                btn.bind("<B1-Motion>", self._on_drag_motion)
                btn.bind(
                    "<ButtonRelease-1>",
                    lambda e, i=idx: self._on_drag_release(e, i, filtered_indices),
                )
            # Botão de edição
            if self.config["show_edit_buttons"]:
                edit_btn = ttk.Button(
                    self.canvas,
                    text="✏️",
                    width=2,
                    command=lambda i=orig_idx: self.open_edit_window(i),
                )
                edit_window = self.canvas.create_window(
                    x + button_width + 5,
                    y,
                    anchor="nw",
                    window=edit_btn,
                    width=25,
                    height=button_height,
                )
                self.button_windows.append(edit_window)
        total_colunas = (len(entries) - 1) // bots_por_coluna + 1
        total_width = start_x + (total_colunas * 185)
        total_height = start_y + (bots_por_coluna * (button_height + padding))
        self.canvas.config(scrollregion=(0, 0, total_width, total_height))

    # --- Drag-and-drop handlers ---
    def _on_drag_start(self, event, idx, filtered_indices):
        widget = event.widget
        self._drag_data["widget"] = widget
        self._drag_data["start_idx"] = idx
        self._drag_data["filtered_indices"] = filtered_indices
        # Visual feedback: lift the button
        widget.lift()

    def _on_drag_motion(self, event):
        widget = self._drag_data["widget"]
        if widget:
            # Optionally, show a floating label or highlight
            pass  # Visual feedback can be added here

    def _on_drag_release(self, event, idx, filtered_indices):
        widget = self._drag_data["widget"]
        start_idx = self._drag_data["start_idx"]
        if widget is None or start_idx is None:
            return
        # Posição do mouse nas coordenadas dos botões (considera abas acima e rolagem)
        x = self.canvas.canvasx(event.x_root - self.canvas.winfo_rootx())
        y = self.canvas.canvasy(event.y_root - self.canvas.winfo_rooty())
        start_x, start_y = 10, 10

        button_height = 30
        padding = 5
        bots_por_coluna = 10
        col = max(0, (x - start_x) // 185)
        linha = max(
            0, min((y - start_y) // (button_height + padding), bots_por_coluna - 1)
        )
        new_idx = int(col * bots_por_coluna + linha)
        filtered_len = len(filtered_indices)
        if new_idx >= filtered_len:
            new_idx = filtered_len - 1
        # Only reorder if position changed
        if new_idx != start_idx:
            orig_idx = filtered_indices[start_idx]
            # Remove and insert in self.texts
            item = self.texts.pop(orig_idx)
            # If moving down, adjust for pop
            if new_idx > start_idx:
                insert_at = filtered_indices[new_idx]
            else:
                insert_at = filtered_indices[new_idx]
            self.texts.insert(insert_at, item)
            self.text_manager.save_texts()
        self.refresh_gui()
        self._drag_data = {"widget": None, "start_idx": None, "drag_window": None}

    def copy_to_clipboard(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.play_click()

    def open_edit_window(self, idx):
        edit_window = tk.Toplevel(self.root)
        edit_window.title("Editar Texto e Nome do Botão")

        # Campo para editar o nome do botão
        tk.Label(edit_window, text="Nome do Botão:").pack(padx=10, pady=(10, 0))
        name_entry = tk.Entry(edit_window, width=50)
        name_entry.pack(padx=10, pady=(0, 10))
        name_entry.insert(tk.END, self.texts[idx][1])

        # Campo para editar o texto do botão
        tk.Label(edit_window, text="Texto do Botão:").pack(padx=10, pady=(10, 0))
        text_box = scrolledtext.ScrolledText(
            edit_window, wrap=tk.WORD, width=50, height=15
        )
        text_box.pack(padx=10, pady=(0, 10))
        text_box.insert(tk.END, self.texts[idx][0])

        # Campo para selecionar a categoria
        tk.Label(edit_window, text="Categoria:").pack(padx=10, pady=(10, 0))
        category_var = tk.StringVar(edit_window)

        # Obtém a categoria atual do botão ou usa 'Geral' como padrão
        current_category = self.texts[idx][2] if len(self.texts[idx]) >= 3 else "Geral"
        category_var.set(current_category)

        category_dropdown = ttk.Combobox(
            edit_window, textvariable=category_var, values=self.text_manager.categories
        )
        category_dropdown.pack(padx=10, pady=(0, 10))

        # Botão para criar nova categoria
        def add_new_category():
            new_category = simpledialog.askstring(
                "Nova Categoria", "Digite o nome da nova categoria:"
            )
            if new_category and new_category.strip():
                if self.text_manager.add_category(new_category.strip()):
                    # Atualiza o dropdown
                    category_dropdown["values"] = self.text_manager.categories
                    category_var.set(new_category.strip())
                else:
                    messagebox.showinfo("Info", "Esta categoria já existe.")

        ttk.Button(edit_window, text="+ Nova Categoria", command=add_new_category).pack(
            pady=5
        )

        # Frame para os botões de ação
        button_frame = tk.Frame(edit_window)
        button_frame.pack(pady=10)

        def save_text():
            new_text = text_box.get("1.0", tk.END).strip()
            new_name = name_entry.get()
            if new_name and new_text:
                self.texts[idx] = (new_text, new_name, category_var.get())
                self.text_manager.add_category(category_var.get())
                self.text_manager.save_texts()
                self.update_category_menu()
                self.refresh_gui()
                edit_window.destroy()

        # Botão Salvar
        ttk.Button(button_frame, text="Salvar", command=save_text).pack(
            side=tk.LEFT, padx=5
        )

        # Botão Deletar
        def delete_button():
            if messagebox.askyesno(
                "Confirmar", "Tem certeza que deseja deletar este botão?"
            ):
                del self.texts[idx]
                self.text_manager.save_texts()
                self.refresh_gui()
                edit_window.destroy()

        ttk.Button(button_frame, text="Deletar Botão", command=delete_button).pack(
            side=tk.LEFT, padx=5
        )

    def add_new_button(self):
        """Abre janela para adicionar novo botão com campos ampliados"""
        add_window = tk.Toplevel(self.root)
        add_window.title("Adicionar Novo Botão")
        add_window.geometry("500x550")

        # Nome do Botão (Label + Entry)
        tk.Label(add_window, text="Nome do Botão:", font=("Arial", 10, "bold")).pack(
            padx=10, pady=(10, 0)
        )
        name_entry = tk.Entry(add_window, width=50)
        name_entry.pack(padx=10, pady=(0, 10))

        # Texto do Botão (Label + ScrolledText)
        tk.Label(
            add_window, text="Texto para Copiar:", font=("Arial", 10, "bold")
        ).pack(padx=10, pady=(10, 0))
        text_box = scrolledtext.ScrolledText(
            add_window, wrap=tk.WORD, width=50, height=15, font=("Arial", 10)
        )
        text_box.pack(padx=10, pady=(0, 10))

        # Seleção de Categoria
        tk.Label(add_window, text="Categoria:", font=("Arial", 10, "bold")).pack(
            padx=10, pady=(10, 0)
        )
        category_var = tk.StringVar(add_window)
        category_var.set("Geral")  # Valor padrão

        category_dropdown = ttk.Combobox(
            add_window, textvariable=category_var, values=self.text_manager.categories
        )
        category_dropdown.pack(padx=10, pady=(0, 10))

        # Botão para criar nova categoria
        def add_new_category():
            new_category = simpledialog.askstring(
                "Nova Categoria", "Digite o nome da nova categoria:"
            )
            if new_category and new_category.strip():
                if self.text_manager.add_category(new_category.strip()):
                    # Atualiza o dropdown
                    category_dropdown["values"] = self.text_manager.categories
                    category_var.set(new_category.strip())
                else:
                    messagebox.showinfo("Info", "Esta categoria já existe.")

        ttk.Button(add_window, text="+ Nova Categoria", command=add_new_category).pack(
            pady=5
        )

        # Botão de Confirmação
        def confirm_add():
            new_name = name_entry.get().strip()
            new_text = text_box.get("1.0", tk.END).strip()

            if not new_name or not new_text:
                messagebox.showerror("Erro", "Ambos os campos são obrigatórios!")
                return

            # Adiciona o texto com a categoria selecionada
            self.texts.append((new_text, new_name, category_var.get()))
            self.text_manager.add_category(category_var.get())
            self.text_manager.save_texts()
            self.update_category_menu()
            self.refresh_gui()
            add_window.destroy()

        ttk.Button(add_window, text="Adicionar", command=confirm_add).pack(pady=10)

    def create_menu(self):
        menu_bar = tk.Menu(self.root)
        self.root.config(menu=menu_bar)

        # Menu "Visual"
        self.view_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="Visual", menu=self.view_menu)

        # Outras opções do menu "Visual"
        self.view_menu.add_command(
            label="Alterar Plano de Fundo", command=self.change_bg_image
        )
        self.view_menu.add_command(
            label="Editar esquema de cores", command=self.edit_colors
        )
        self.view_menu.add_command(
            label=(
                "Ocultar Botões de Edição"
                if self.config["show_edit_buttons"]
                else "Exibir Botões de Edição"
            ),
            command=self.toggle_edit_buttons,
        )
        self.view_menu.add_command(
            label=(
                "Ocultar Bloco de Notas"
                if self.config["notepad_expanded"]
                else "Exibir Bloco de Notas"
            ),
            command=self.toggle_notepad,
        )
        # --- Drag mode toggle ---
        self.view_menu.add_command(
            label=(
                "Ativar arrastar botões"
                if not self.drag_mode
                else "Desativar arrastar botões"
            ),
            command=self.toggle_drag_mode,
        )
        self.view_menu.add_separator()
        # Movendo "Novo Botão" para o menu Visual
        self.view_menu.add_command(label="➕ Novo Botão", command=self.add_new_button)

        # Menu "Som"
        self.sound_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="Som", menu=self.sound_menu)
        self.sound_menu.add_command(
            label=(
                "Desativar Som de Clique"
                if self.config["sound_enabled"]
                else "Ativar Som de Clique"
            ),
            command=self.toggle_sound,
        )

        # Menu "Categorias"
        self.category_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="Categorias", menu=self.category_menu)
        self.category_menu.add_command(
            label="Adicionar Categoria", command=self.add_category
        )
        self.category_menu.add_command(
            label="Gerenciar Categorias", command=self.manage_categories
        )
        self.category_menu.add_separator()

        # Sub-menu para selecionar categorias
        self.update_category_menu()

        # Menu "Ferramentas"
        self.tools_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="Ferramentas", menu=self.tools_menu)
        self.tools_menu.add_checkbutton(
            label="Ativar Abertura de IP (Hotkey)",
            variable=self.ip_opener_var,
            command=self.toggle_ip_opener,
        )
        self.tools_menu.add_command(
            label="Configurar Tecla de Atalho", command=self.configure_ip_hotkey
        )
        self.tools_menu.add_command(
            label="Configurar Portas Extras", command=self.configure_ip_ports
        )

        # Menu "Ajuda" - Movido para o final
        help_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="Ajuda", menu=help_menu)
        help_menu.add_command(
            label="Verificar Atualizações", command=self.check_for_updates_manual
        )
        help_menu.add_command(label="Sobre", command=self.show_about)

    def update_category_menu(self):
        """Atualiza o menu de categorias com as categorias disponíveis."""
        # Remove itens existentes após o separador
        items = self.category_menu.index("end")
        if items > 2:  # Se tiver itens além do separador
            for i in range(items, 2, -1):
                self.category_menu.delete(i)

        # Adiciona todas as categorias
        self.category_menu.add_radiobutton(
            label="Todas",
            variable=tk.StringVar(value=self.current_category),
            value="Todas",
            command=lambda: self.filter_by_category("Todas"),
        )

        # Adiciona cada categoria como radiobutton
        for category in self.text_manager.categories:
            self.category_menu.add_radiobutton(
                label=category,
                variable=tk.StringVar(value=self.current_category),
                value=category,
                command=lambda c=category: self.filter_by_category(c),
            )

    def filter_by_category(self, category):
        """Filtra os botões pela categoria selecionada."""
        self.current_category = category
        self.refresh_gui()

    def add_category(self):
        """Abre uma janela para adicionar nova categoria."""
        new_category = simpledialog.askstring(
            "Nova Categoria", "Digite o nome da nova categoria:"
        )
        if new_category and new_category.strip():
            if self.text_manager.add_category(new_category.strip()):
                # Reconstruir as abas com a nova categoria
                self.rebuild_tabs()
                self.update_category_menu()
                messagebox.showinfo(
                    "Sucesso", f"Categoria '{new_category}' adicionada com sucesso!"
                )
            else:
                messagebox.showinfo("Info", "Esta categoria já existe.")

    def manage_categories(self):
        """Abre uma janela para gerenciar categorias existentes."""
        manage_window = tk.Toplevel(self.root)
        manage_window.title("Gerenciar Categorias")
        manage_window.geometry("400x300")
        manage_window.transient(self.root)
        manage_window.focus_set()

        # Frame para a lista de categorias
        frame = tk.Frame(manage_window)
        frame.pack(fill="both", expand=True, padx=10, pady=10)

        # Listbox com as categorias
        tk.Label(frame, text="Categorias:").pack(anchor="w")
        categories_listbox = tk.Listbox(frame, height=10)
        categories_listbox.pack(fill="both", expand=True)

        # Adiciona as categorias à listbox
        for category in self.text_manager.categories:
            categories_listbox.insert(tk.END, category)

        # Frame para os botões
        button_frame = tk.Frame(frame)
        button_frame.pack(fill="x", pady=10)

        # Função para renomear categoria
        def rename_category():
            selected_idx = categories_listbox.curselection()
            if selected_idx:
                old_name = categories_listbox.get(selected_idx)
                if old_name == "Geral":
                    messagebox.showinfo(
                        "Info", "Não é possível renomear a categoria 'Geral'."
                    )
                    return

                new_name = simpledialog.askstring(
                    "Renomear Categoria", f"Novo nome para '{old_name}':"
                )
                if new_name and new_name.strip():
                    if self.text_manager.rename_category(old_name, new_name.strip()):
                        # Atualiza a listbox
                        categories_listbox.delete(0, tk.END)
                        for category in self.text_manager.categories:
                            categories_listbox.insert(tk.END, category)

                        # Reconstrói as abas
                        self.rebuild_tabs()

                        # Atualiza o menu de categorias
                        self.update_category_menu()
                        messagebox.showinfo(
                            "Sucesso", f"Categoria renomeada para '{new_name}'!"
                        )
                    else:
                        messagebox.showerror(
                            "Erro", "Não foi possível renomear a categoria."
                        )

        # Função para excluir categoria
        def delete_category():
            selected_idx = categories_listbox.curselection()
            if selected_idx:
                name = categories_listbox.get(selected_idx)
                if name == "Geral":
                    messagebox.showinfo(
                        "Info", "Não é possível excluir a categoria 'Geral'."
                    )
                    return

                if messagebox.askyesno(
                    "Confirmar Exclusão",
                    f"Excluir a categoria '{name}'?\nTodos os textos serão movidos para 'Geral'.",
                ):
                    if self.text_manager.delete_category(name):
                        # Atualiza a listbox
                        categories_listbox.delete(0, tk.END)
                        for category in self.text_manager.categories:
                            categories_listbox.insert(tk.END, category)

                        # Reconstrói as abas
                        self.rebuild_tabs()

                        # Atualiza o menu de categorias
                        self.update_category_menu()

                        # Se a categoria atual for a excluída, muda para 'Todas'
                        if self.current_category == name:
                            self.current_category = "Todas"
                            self.refresh_gui()

                        messagebox.showinfo("Sucesso", f"Categoria '{name}' excluída!")
                    else:
                        messagebox.showerror(
                            "Erro", "Não foi possível excluir a categoria."
                        )

        # Adiciona os botões
        ttk.Button(button_frame, text="Renomear", command=rename_category).pack(
            side=tk.LEFT, padx=5
        )
        ttk.Button(button_frame, text="Excluir", command=delete_category).pack(
            side=tk.LEFT, padx=5
        )
        ttk.Button(button_frame, text="Fechar", command=manage_window.destroy).pack(
            side=tk.RIGHT, padx=5
        )

    # --- Funcionalidades do IP Opener ---

    def setup_ip_opener(self):
        """Configura o listener de hotkey para abertura de IPs."""
        if not keyboard:
            print("[IP OPENER] Biblioteca 'keyboard' não encontrada.")
            return

        # Remove hooks anteriores para evitar duplicação em recarregamentos
        try:
            keyboard.unhook_all()
        except Exception:
            pass

        if self.config.get("ip_opener_enabled", True):
            hotkey = self.config.get("ip_opener_hotkey", "page down")
            try:
                keyboard.add_hotkey(hotkey, self.schedule_ip_check)
                print(f"[IP OPENER] Hotkey ativado: {hotkey}")
            except Exception as e:
                print(f"[IP OPENER] Erro ao registrar hotkey '{hotkey}': {e}")
                messagebox.showerror(
                    "Erro no Atalho",
                    f"Não foi possível registrar a tecla '{hotkey}'.\nVerifique se é válida.",
                )

    def schedule_ip_check(self):
        """Agenda a verificação do clipboard na thread principal."""
        self.root.after(0, self.check_and_open_ip)

    def check_and_open_ip(self):
        """Verifica o clipboard e abre os links se for um IP válido."""
        try:
            try:
                content = self.root.clipboard_get().strip()
            except tk.TclError:
                # Clipboard vazio ou inacessível no momento
                return

            # Verifica padrão de IP (IPv4 simples)
            ip_pattern = r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$"
            if re.match(ip_pattern, content):
                # Abre padrão HTTP/HTTPS
                webbrowser.open(f"http://{content}")
                webbrowser.open(f"https://{content}")

                # Abre portas extras configuradas
                extra_ports = self.config.get("ip_opener_ports", ["8081"])
                for port in extra_ports:
                    if str(port).strip():
                        webbrowser.open(f"http://{content}:{port}")
                        webbrowser.open(f"https://{content}:{port}")

                print(f"[IP OPENER] IP detectado e aberto: {content}")

                self.play_click()
        except Exception as e:
            print(f"[IP OPENER] Erro durante verificação: {e}")

    def toggle_ip_opener(self):
        """Alterna o estado ativado/desativado do IP Opener."""
        is_enabled = self.ip_opener_var.get()
        self.config["ip_opener_enabled"] = is_enabled
        self.config_manager.save_config()
        self.setup_ip_opener()

    def configure_ip_hotkey(self):
        """Abre janela para detectar a tecla de atalho pressionada."""
        if not keyboard:
            messagebox.showerror("Erro", "Biblioteca 'keyboard' não disponível.")
            return

        current = self.config.get("ip_opener_hotkey", "page down")

        # Janela de configuração
        hotkey_window = tk.Toplevel(self.root)
        hotkey_window.title("Configurar Atalho")
        hotkey_window.geometry("350x200")
        hotkey_window.resizable(False, False)
        hotkey_window.grab_set()

        # Labels
        ttk.Label(hotkey_window, text=f"Atalho Atual: {current}").pack(pady=(15, 5))

        status_label = ttk.Label(
            hotkey_window,
            text="Pressione a nova tecla...",
            font=("Helvetica", 12, "bold"),
            foreground="#0078D4",
        )
        status_label.pack(pady=10)

        # Variável para armazenar o hotkey detectado
        detected_hotkey = tk.StringVar(value="")

        # Frame de botões
        btn_frame = ttk.Frame(hotkey_window)
        btn_frame.pack(side="bottom", pady=15)

        save_btn = ttk.Button(btn_frame, text="Salvar", state="disabled")
        save_btn.pack(side="left", padx=5)

        cancel_btn = ttk.Button(
            btn_frame, text="Cancelar", command=hotkey_window.destroy
        )
        cancel_btn.pack(side="left", padx=5)

        # Flag para controlar a thread de escuta
        self._listening_hotkey = True

        def listen_for_hotkey():
            """Função executada em thread para capturar o hotkey"""
            try:
                # Pequeno delay para evitar capturar o Enter/Click anterior
                time.sleep(0.5)

                while self._listening_hotkey:
                    # Lê o hotkey (bloqueante)
                    key = keyboard.read_hotkey(suppress=False)
                    if key and self._listening_hotkey:
                        # Atualiza UI na thread principal
                        self.root.after(0, lambda k=key: update_ui(k))
                        break
            except Exception as e:
                print(f"Erro na captura de teclas: {e}")

        def update_ui(key):
            """Atualiza a interface com a tecla detectada"""
            if not hotkey_window.winfo_exists():
                return

            detected_hotkey.set(key)
            status_label.configure(text=f"Detectado: {key}", foreground="green")
            save_btn.configure(state="normal", command=lambda: save_hotkey(key))

        def save_hotkey(key):
            self.config["ip_opener_hotkey"] = key
            self.config_manager.save_config()
            self.setup_ip_opener()
            self._listening_hotkey = False
            hotkey_window.destroy()
            messagebox.showinfo("Sucesso", f"Atalho atualizado para: {key}")

        def on_close():
            self._listening_hotkey = False
            hotkey_window.destroy()

        hotkey_window.protocol("WM_DELETE_WINDOW", on_close)

        # Inicia a thread
        threading.Thread(target=listen_for_hotkey, daemon=True).start()

    def configure_ip_ports(self):
        """Abre janela para gerenciar portas extras do IP Opener."""
        ports_window = tk.Toplevel(self.root)
        ports_window.title("Configurar Portas")
        ports_window.geometry("300x400")

        tk.Label(ports_window, text="Portas Adicionais (HTTP/HTTPS):").pack(pady=10)

        listbox = tk.Listbox(ports_window)
        listbox.pack(fill="both", expand=True, padx=10, pady=5)

        current_ports = self.config.get("ip_opener_ports", ["8081"])
        for port in current_ports:
            listbox.insert(tk.END, port)

        def add_port():
            port = simpledialog.askstring(
                "Adicionar Porta", "Digite o número da porta (ex: 8080):"
            )
            if port and port.strip().isdigit():
                listbox.insert(tk.END, port.strip())
                save_ports()
            elif port:
                messagebox.showerror("Erro", "Porta inválida, use apenas números.")

        def remove_port():
            selection = listbox.curselection()
            if selection:
                listbox.delete(selection)
                save_ports()
            else:
                messagebox.showinfo("Info", "Selecione uma porta para remover.")

        def save_ports():
            ports = list(listbox.get(0, tk.END))
            self.config["ip_opener_ports"] = ports
            self.config_manager.save_config()

        btn_frame = tk.Frame(ports_window)
        btn_frame.pack(pady=10)

        ttk.Button(btn_frame, text="Adicionar", command=add_port).pack(
            side=tk.LEFT, padx=5
        )
        ttk.Button(btn_frame, text="Remover", command=remove_port).pack(
            side=tk.LEFT, padx=5
        )

    def toggle_sound(self):
        self.config["sound_enabled"] = not self.config["sound_enabled"]
        self.config_manager.save_config()

        self.sound_menu.entryconfig(
            0,
            label=(
                "Desativar Som de Clique"
                if self.config["sound_enabled"]
                else "Ativar Som de Clique"
            ),
        )

    def toggle_edit_buttons(self):
        self.config["show_edit_buttons"] = not self.config["show_edit_buttons"]
        self.view_menu.entryconfig(
            2,
            label=(
                "Ocultar Botões de Edição"
                if self.config["show_edit_buttons"]
                else "Exibir Botões de Edição"
            ),
        )
        self.config_manager.save_config()
        self.refresh_gui()

    def toggle_notepad(self, no_save=False):
        """
        Alterna a visibilidade do bloco de notas e ajusta a geometria da janela.

        Parâmetros:
            no_save (bool): Se True, não salva o estado atual nas configurações.
        """

        # Alterna estado
        self.config["notepad_expanded"] = not self.config["notepad_expanded"]

        # Ajusta interface
        if self.config["notepad_expanded"]:
            self.notepad_frame.pack(fill="both", expand=True)
        else:
            self.notepad_frame.pack_forget()

        # Aplica geometria salva
        new_geometry = self.config[
            (
                "window_size_notepad"
                if self.config["notepad_expanded"]
                else "window_size_normal"
            )
        ]
        self.root.geometry(new_geometry)

        # Atualiza menu
        self.view_menu.entryconfig(
            3,
            label=(
                "Ocultar Bloco de Notas"
                if self.config["notepad_expanded"]
                else "Exibir Bloco de Notas"
            ),
        )

        if not no_save:
            self.config_manager.save_config()

    def show_about(self):
        """
        Exibe uma janela com informações sobre o aplicativo, incluindo detalhes do desenvolvedor e licença.
        """
        about_window = tk.Toplevel(self.root)
        about_window.title("Sobre o SuporteApp")
        about_window.geometry("400x320")  # Altura reduzida já que removemos uma seção
        about_window.resizable(False, False)
        about_window.configure(bg="#f5f5f7")  # Fundo claro e moderno
        about_window.grab_set()  # Torna o diálogo modal

        # Frame principal com área de conteúdo
        main_frame = tk.Frame(about_window, bg="#f5f5f7", padx=25, pady=20)
        main_frame.pack(fill="both", expand=True)

        # Cabeçalho com título e versão
        header_frame = tk.Frame(main_frame, bg="#f5f5f7")
        header_frame.pack(fill="x", pady=(0, 15))

        tk.Label(
            header_frame,
            text="SuporteApp",
            font=("Helvetica", 18, "bold"),
            fg="#2C3E50",
            bg="#f5f5f7",
        ).pack(side="left")

        tk.Label(
            header_frame,
            text=f"v{self.current_version}",
            font=("Helvetica", 12),
            fg="#7F8C8D",
            bg="#f5f5f7",
        ).pack(side="right", padx=(10, 0), pady=(5, 0))

        # Linha separadora
        separator = tk.Frame(main_frame, height=1, bg="#e0e0e0")
        separator.pack(fill="x", pady=10)

        # Container para informações do desenvolvedor
        dev_container = tk.Frame(main_frame, bg="#f5f5f7")
        dev_container.pack(fill="x", pady=10)

        # Cria uma grade para informações do desenvolvedor
        info_data = [
            ("Desenvolvedor:", "Paulo Gama", "black", None),
            (
                "E-mail:",
                "DreamerJPMG@gmail.com",
                "#0078D4",
                "mailto:DreamerJPMG@gmail.com",
            ),
            (
                "GitHub:",
                "github.com/DreamerJP",
                "#0078D4",
                "https://github.com/DreamerJP",
            ),
        ]

        for row, (label, value, color, link) in enumerate(info_data):
            tk.Label(
                dev_container,
                text=label,
                font=("Helvetica", 10, "bold"),
                bg="#f5f5f7",
                anchor="e",
                width=13,
            ).grid(row=row, column=0, sticky="e", padx=(0, 10), pady=6)

            # Para links, cria um label com sublinhado e cursor especial
            if link:
                lbl = tk.Label(
                    dev_container,
                    text=value,
                    font=("Helvetica", 10, "underline"),
                    fg=color,
                    bg="#f5f5f7",
                    cursor="hand2",
                )
                lbl.grid(row=row, column=1, sticky="w", pady=6)
                lbl.bind("<Button-1>", lambda e, url=link: webbrowser.open_new(url))
            else:
                tk.Label(
                    dev_container,
                    text=value,
                    font=("Helvetica", 10),
                    fg=color,
                    bg="#f5f5f7",
                ).grid(row=row, column=1, sticky="w", pady=6)

        # Segunda linha separadora
        separator2 = tk.Frame(main_frame, height=1, bg="#e0e0e0")
        separator2.pack(fill="x", pady=10)

        # Seção de licença
        license_frame = tk.Frame(main_frame, bg="#f5f5f7")
        license_frame.pack(fill="x", pady=5)

        tk.Label(
            license_frame,
            text="Distribuído sob Licença Apache-2.0",
            font=("Helvetica", 9),
            fg="#555555",
            bg="#f5f5f7",
        ).pack(anchor="w")

        tk.Label(
            license_frame,
            text="© 2025 Todos os direitos reservados",
            font=("Helvetica", 9),
            fg="#555555",
            bg="#f5f5f7",
        ).pack(anchor="w")

        # Easter Egg - Emoji de cobra (canto inferior direito)
        snake_label = tk.Label(
            about_window,
            text="🐍",
            font=("Segoe UI Emoji", 16),
            bg="#f5f5f7",
            fg="#2a702a",
            cursor="hand2",
        )
        snake_label.place(relx=0.95, rely=0.95, anchor="se")
        snake_label.bind("<Button-1>", lambda e: self.start_snake_game(about_window))

    def start_snake_game(self, about_window):
        about_window.destroy()  # Fecha a janela "Sobre"
        try:
            snake_game = tk.Toplevel(self.root)  # Cria uma nova janela para o jogo
            SnakeGame(snake_game, os.path.join(app_dir(), SCORES_FILE))
        except Exception as e:
            messagebox.showerror("Erro ao Iniciar o Jogo", f"Ocorreu um erro: {str(e)}")
            print(f"Erro detalhado: {traceback.format_exc()}")

    def change_bg_image(self):
        file_path = filedialog.askopenfilename(filetypes=[("Image files", "*.png")])
        if file_path:
            self.config["bg_image_path"] = file_path
            self.config_manager.save_config()
            self.refresh_gui()

    def edit_colors(self):
        edit_window = tk.Toplevel(self.root)
        edit_window.title("Editar Cores")

        # Frame principal para organização
        main_frame = ttk.Frame(edit_window)
        main_frame.pack(padx=20, pady=20)

        # Frame para a cor de fundo
        bg_frame = ttk.LabelFrame(main_frame, text="Cor de Fundo")
        bg_frame.grid(row=0, column=0, padx=10, pady=10, sticky="w")

        # Label explicativa
        ttk.Label(bg_frame, text="Digite o código hexadecimal ou use o seletor:").grid(
            row=0, column=0, columnspan=3, pady=5
        )

        # Entrada para o código hexadecimal
        bg_color_entry = ttk.Entry(bg_frame, width=10)
        bg_color_entry.grid(row=1, column=0, padx=5, pady=5)
        bg_color_entry.insert(0, self.config["bg_color"])

        # Botão de seleção de cor
        def choose_color():
            # Abre o seletor de cores e pega a cor selecionada
            color = colorchooser.askcolor(
                title="Selecione uma cor", parent=edit_window
            )[1]
            if color:
                # Atualiza o campo de entrada com a cor selecionada
                bg_color_entry.delete(0, tk.END)
                bg_color_entry.insert(0, color)
                update_preview()  # Atualiza o preview após selecionar a cor

        ttk.Button(bg_frame, text="🎨 Seletor", command=choose_color).grid(
            row=1, column=1, padx=5, pady=5
        )

        # Botão de visualização
        preview_canvas = tk.Canvas(
            bg_frame, width=30, height=20, bg=self.config["bg_color"]
        )
        preview_canvas.grid(row=1, column=2, padx=5, pady=5)

        def update_preview():
            color = bg_color_entry.get()
            if self.is_valid_color(color):
                preview_canvas.config(bg=color)

        bg_color_entry.bind("<KeyRelease>", lambda e: update_preview())

        # Botões de ação
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=1, column=0, pady=10)

        def save_colors():
            new_bg_color = bg_color_entry.get()
            if new_bg_color and not new_bg_color.startswith("#"):
                new_bg_color = "#" + new_bg_color

            if self.is_valid_color(new_bg_color):
                self.config["bg_color"] = new_bg_color
                self.config_manager.save_config()
                self.update_button_styles()  # Adicione esta linha
                self.refresh_gui()
                edit_window.destroy()
            else:
                tk.messagebox.showerror(
                    "Erro",
                    "Cor inválida. Por favor, insira um código hexadecimal válido.",
                )

        ttk.Button(button_frame, text="Salvar", command=save_colors).pack(
            side=tk.LEFT, padx=5
        )

    def is_valid_color(self, color):
        try:
            # Tenta criar um widget temporário com a cor fornecida
            temp_widget = tk.Label(self.root, bg=color)
            temp_widget.update_idletasks()  # Atualiza o widget para aplicar a cor
            return True
        except tk.TclError:
            return False

    def get_contrast_color(self, hex_color):
        """Determina a cor do texto com base no brilho da cor de fundo"""
        if hex_color.startswith("#"):
            hex_color = hex_color.lstrip("#")
        else:
            return "black"  # Fallback para cores inválidas

        try:
            r, g, b = tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))
            luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
            return "white" if luminance < 0.5 else "black"
        except Exception:
            return "black"

    def adjust_color(self, hex_color, delta):
        """Ajusta o brilho da cor para efeitos de hover/pressed"""
        hex_color = hex_color.lstrip("#")
        r = max(0, min(255, int(hex_color[0:2], 16) + delta))
        g = max(0, min(255, int(hex_color[2:4], 16) + delta))
        b = max(0, min(255, int(hex_color[4:6], 16) + delta))
        return f"#{r:02x}{g:02x}{b:02x}"

    def create_notepad_widget(self):
        self.notepad_frame = tk.Frame(self.root, bg=self.config["bg_color"])
        self.notepad_frame.pack(fill="both", expand=True)

        # Usa cores dinâmicas do tema
        notepad_bg_color = self.config["bg_color"]
        notepad_fg_color = self.get_contrast_color(notepad_bg_color)

        default_font = ("Segoe UI Emoji", 10)
        self.notepad_text = scrolledtext.ScrolledText(
            self.notepad_frame,
            width=50,
            height=10,
            wrap=tk.WORD,
            font=default_font,
            bg=notepad_bg_color,
            fg=notepad_fg_color,
            insertbackground=notepad_fg_color,  # Cor do cursor
        )
        self.notepad_text.pack(padx=10, pady=10, fill="both", expand=True)

        self.notepad_toolbar = tk.Frame(self.notepad_frame, bg=self.config["bg_color"])
        self.notepad_toolbar.pack(fill="x", side="top")

        # Botões com toggle de formatação
        bold_btn = ttk.Button(
            self.notepad_toolbar,
            text="𝙉",
            width=3,
            command=lambda: self.toggle_tag("bold"),
        )
        bold_btn.pack(side="left", padx=2)
        Tooltip(bold_btn, "Negrito - Clique para aplicar/remover todas as formatações")

        italic_btn = ttk.Button(
            self.notepad_toolbar,
            text="𝙄",
            width=3,
            command=lambda: self.toggle_tag("italic"),
        )
        italic_btn.pack(side="left", padx=2)
        Tooltip(
            italic_btn, "Itálico - Clique para aplicar/remover todas as formatações"
        )

        underline_btn = ttk.Button(
            self.notepad_toolbar,
            text="S͟",
            width=3,
            command=lambda: self.toggle_tag("underline"),
        )
        underline_btn.pack(side="left", padx=2)
        Tooltip(
            underline_btn,
            "Sublinhado - Clique para aplicar/remover todas as formatações",
        )

        separator_btn = ttk.Button(
            self.notepad_toolbar, text="Separação", command=self.add_separator
        )
        separator_btn.pack(side="left", padx=2)
        Tooltip(separator_btn, "Inserir Linha Divisória")

        save_btn = ttk.Button(
            self.notepad_toolbar, text="Salvar", width=10, command=self.save_notepad
        )
        save_btn.pack(side="left", padx=2)
        Tooltip(save_btn, "Salvar Conteúdo (Ctrl+S)")

        # Configuração das tags
        self.notepad_text.tag_config(
            "bold", font=(default_font[0], default_font[1], "bold")
        )
        self.notepad_text.tag_config(
            "italic", font=(default_font[0], default_font[1], "italic")
        )
        self.notepad_text.tag_config(
            "underline", font=(default_font[0], default_font[1], "underline")
        )

        # Carrega o conteúdo do bloco de notas
        if not hasattr(self, "notepad_initialized"):
            text, tags = self.notepad_manager.load_notepad()
            self.notepad_text.insert(tk.END, text)
            for tag in tags:
                self.notepad_text.tag_add(tag["tag"], tag["start"], tag["end"])
            self.notepad_initialized = True

        if not self.config["notepad_expanded"]:
            self.notepad_frame.pack_forget()

        # Vincula eventos de teclado
        self.notepad_text.bind("<Control-z>", self.undo)
        self.notepad_text.bind("<Control-Z>", self.undo)
        self.notepad_text.bind("<Control-s>", lambda e: self.save_notepad())
        self.notepad_text.bind("<Control-S>", lambda e: self.save_notepad())

        # Salva o estado após uma pausa na digitação
        self.save_timer = None
        self.notepad_text.bind("<KeyRelease>", self._schedule_save_state)

    def toggle_tag(self, tag_name):
        """Alterna a formatação da tag na seleção atual, removendo todas as tags se necessário"""
        try:
            sel_start = self.notepad_text.index("sel.first")
            sel_end = self.notepad_text.index("sel.last")

            # Verifica se a tag específica está presente em toda a seleção
            tag_present = all(
                tag_name in self.notepad_text.tag_names(f"{index}.0")
                for index in range(
                    int(sel_start.split(".")[0]), int(sel_end.split(".")[0]) + 1
                )
            )

            if tag_present:
                # Se a tag já está presente, remove todas as tags da seleção
                for tag in ["bold", "italic", "underline"]:
                    self.notepad_text.tag_remove(tag, sel_start, sel_end)
            else:
                # Se a tag não está presente, remove todas as tags primeiro
                for tag in ["bold", "italic", "underline"]:
                    self.notepad_text.tag_remove(tag, sel_start, sel_end)
                # Depois aplica a nova tag
                self.notepad_text.tag_add(tag_name, sel_start, sel_end)

        except tk.TclError:
            # Não há texto selecionado, não faz nada
            pass

    def _schedule_save_state(self, event=None):
        """Agenda o salvamento do estado após uma pausa na digitação."""
        if self.save_timer:
            self.root.after_cancel(self.save_timer)
        self.save_timer = self.root.after(
            1000, self.save_state
        )  # Salva após 1 segundo de inatividade

    def save_state(self):
        """Salva o estado atual do bloco de notas no histórico."""
        if not self.notepad_text:
            return  # Evita erros se o bloco de notas não estiver inicializado

        # Captura o texto e as tags
        text = self.notepad_text.get("1.0", "end-1c")
        tags = self._capture_tags()

        # Adiciona o estado à pilha de undo
        if self.undo_stack and self.undo_stack[-1] == (text, tags):
            return  # Evita salvar estados duplicados
        self.undo_stack.append((text, tags))

    def _capture_tags(self):
        """Captura todas as tags aplicadas no texto."""
        tags = []
        for tag in self.notepad_text.tag_names():
            if tag != "sel":
                ranges = self.notepad_text.tag_ranges(tag)
                for i in range(0, len(ranges), 2):
                    start = ranges[i]
                    end = ranges[i + 1]
                    tags.append(
                        {
                            "tag": tag,
                            "start": self.notepad_text.index(start),
                            "end": self.notepad_text.index(end),
                        }
                    )
        return tags

    def undo(self, event=None):
        """Desfaz a última ação."""
        # O topo da pilha costuma ser o próprio estado atual; pula até achar um diferente
        current = (self.notepad_text.get("1.0", "end-1c"), self._capture_tags())
        while self.undo_stack and self.undo_stack[-1] == current:
            self.undo_stack.pop()
        if not self.undo_stack:
            return "break"

        text, tags = self.undo_stack.pop()
        self._restore_state(text, tags)
        return "break"

    def _restore_state(self, text, tags):
        """Restaura o texto e as tags no bloco de notas."""
        self.notepad_text.delete("1.0", tk.END)  # Limpa o conteúdo atual
        self.notepad_text.insert(tk.END, text)  # Insere o conteúdo salvo

        # Remove todas as tags existentes
        for tag in self.notepad_text.tag_names():
            if tag != "sel":
                self.notepad_text.tag_remove(tag, "1.0", tk.END)

        # Aplica as tags
        for tag in tags:
            self.notepad_text.tag_add(tag["tag"], tag["start"], tag["end"])

    def _restore_notepad_content(self, text, tags):
        """Restaura o conteúdo e as tags do bloco de notas (usado no refresh_gui)."""
        if not hasattr(self, "notepad_text"):
            return
        self.notepad_text.delete("1.0", tk.END)
        self.notepad_text.insert(tk.END, text)
        # Remove todas as tags existentes
        for tag in self.notepad_text.tag_names():
            if tag != "sel":
                self.notepad_text.tag_remove(tag, "1.0", tk.END)
        # Aplica as tags recebidas
        for tag in tags:
            self.notepad_text.tag_add(tag["tag"], tag["start"], tag["end"])

    def add_separator(self):
        self.notepad_text.insert(tk.END, "\n______________________\n")

    def save_notepad(self):
        content = self.notepad_text.get("1.0", "end-1c")
        self.notepad_manager.save_notepad(content, self._capture_tags())

    def refresh_gui(self):
        """Atualiza toda a interface com as novas configurações"""
        # Captura estado atual
        current_geometry = self.root.wm_geometry()
        notepad_expanded = self.config["notepad_expanded"]
        notepad_content = (
            self.notepad_text.get("1.0", "end-1c")
            if hasattr(self, "notepad_text")
            else ""
        )
        notepad_tags = self._capture_tags() if hasattr(self, "notepad_text") else []

        # Destrói todos os widgets
        for widget in self.root.winfo_children():
            widget.destroy()

        # Recria interface
        self.setup_ui()

        # Restaura estado
        self.root.after(
            100,
            lambda: [
                self.root.wm_geometry(current_geometry),
                self.config.update({"notepad_expanded": notepad_expanded}),
                (
                    self.toggle_notepad(no_save=True)
                    if notepad_expanded != self.config["notepad_expanded"]
                    else None
                ),
                self._restore_notepad_content(notepad_content, notepad_tags),
                self.update_notepad_colors(),  # NOVO: Atualizar cores do bloco de notas
            ],
        )

    def update_notepad_colors(self):
        """Atualiza dinamicamente as cores do bloco de notas"""
        if hasattr(self, "notepad_text"):
            bg_color = self.config["bg_color"]
            fg_color = self.get_contrast_color(bg_color)

            # Aplica novas cores
            self.notepad_text.configure(
                bg=bg_color, fg=fg_color, insertbackground=fg_color
            )
            self.notepad_frame.configure(bg=bg_color)
            self.notepad_toolbar.configure(bg=bg_color)

    def update_button_styles(self):
        """Atualiza o estilo dos botões com base na cor de fundo"""
        bg_color = self.config["bg_color"]
        fg_color = self.get_contrast_color(bg_color)

        # Aplica o novo estilo
        self.style.configure(
            "TButton",
            background=bg_color,
            foreground=fg_color,
            font=("Segoe UI Emoji", 9),
            padding=3,
        )

        # Atualiza o mapeamento de estados
        self.style.map(
            "TButton",
            background=[
                ("pressed", self.adjust_color(bg_color, -30)),
                ("active", self.adjust_color(bg_color, -20)),
            ],
            foreground=[("pressed", fg_color), ("active", fg_color)],
        )

        # Reaplica o estilo a todos os botões
        for widget in self.root.winfo_children():
            if isinstance(widget, ttk.Button):
                widget.configure(style="TButton")

        # Atualiza cor do cursor do bloco de notas
        if hasattr(self, "notepad_text"):
            fg_color = self.get_contrast_color(self.config["bg_color"])
            self.notepad_text.configure(insertbackground=fg_color)

    def toggle_drag_mode(self):
        self.drag_mode = not self.drag_mode
        # Atualiza o label do menu
        idx = 4  # Posição do item no menu Visual
        self.view_menu.entryconfig(
            idx,
            label=(
                "Ativar arrastar botões"
                if not self.drag_mode
                else "Desativar arrastar botões"
            ),
        )
        self.refresh_gui()


if __name__ == "__main__":
    Updater.remove_leftovers()
    root = ttk.Window(themename="flatly")
    app = SupportApp(root)
    root.mainloop()
