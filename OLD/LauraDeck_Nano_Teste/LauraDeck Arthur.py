# EJDeck - V1.0
# Requisitos: pip install pyserial keyboard comtypes pycaw
import platform, threading, time, json, os, sys
import webbrowser
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
import serial, serial.tools.list_ports
import keyboard
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
import pystray
from PIL import Image, ImageDraw
import threading


# ---- Pycaw (Windows Only) ----
if platform.system() == "Windows":
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume, ISimpleAudioVolume
    from pycaw.utils import AudioUtilities as AudioUtils

PROFILE_DIR = "C:/EJDeck"
os.makedirs(PROFILE_DIR, exist_ok=True)

# Valor máximo esperado dos potenciômetros da nova placa
POT_MAX_VALUE = 700

DEFAULT_KEYS = ['f15','f16','f17','f18','f19','f20']
DEFAULT_SHIFT_KEYS = [f"shift+{k}" for k in DEFAULT_KEYS]

def get_resource_path(relative_path):
    """ Retorna o caminho absoluto do recurso, garantindo funcionamento no Python normal e no .exe gerado pelo PyInstaller. """
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)

def detect_arduino_port():
    ports = list(serial.tools.list_ports.comports())
    print("Portas detectadas:")
    for p in ports:
        print(f" - {p.device} | {p.description}")
    for p in ports:
        if any(tag in (p.description or "") for tag in ["Arduino", "CH340", "USB-SERIAL", "CP210", "USB Serial Port"]):
            return p.device
    for p in ports:
        if any(tag in (p.description or "") for tag in ["USB", "Serial", "COM"]):
            return p.device
    return None


# --------- Arduino Interface ---------
class ArduinoInterface:
    def __init__(self, baudrate=115200):
        port = detect_arduino_port()
        if port is None:
            raise Exception("Arduino not Found. try Again.")
        self.ser = serial.Serial(port, baudrate, timeout=0.1)
        self.pot_values = [0]*6
        self.btn_values = [0]*8
        self.mode = 0      # 0=Deej, 1=Color
        self.shift = 0     
        self.running = True
        self.callbacks = []
        self.last_mode = 0
        self.mode_changed = False
        threading.Thread(target=self._read_loop, daemon=True).start()

    def _read_loop(self):
        while self.running:
            try:
                line = self.ser.readline().decode(errors="ignore").strip()
                if line:
                    self._parse_line(line)
            except Exception:
                pass
            time.sleep(0.01)

    def _parse_line(self, line):
        try:
            parts = line.split(";")
            for part in parts:
                if part.startswith("P:"):
                    self.pot_values = list(map(int, part[2:].split(",")))
                elif part.startswith("B:"):
                    self.btn_values = list(map(int, part[2:].split(",")))
                elif part.startswith("M:"):
                    self.mode = int(part[2:])
                elif part.startswith("S:"):
                    self.shift = int(part[2:])
            self.mode_changed = (self.mode != self.last_mode)
            self.last_mode = self.mode
            for cb in self.callbacks:
                cb()
        except Exception:
            pass

    def add_callback(self, func): self.callbacks.append(func)
    def stop(self):
        self.running = False
        try: self.ser.close()
        except: pass

def perform_editor_action(action, direction, steps=1):
    
    # direction:  1 = Turn right (increase) | -1 = Turn Left (Decrease)
    
    keymap_resolve = {
        "Scrub Frame": ("right", "left"),
        "Zoom": ("ctrl+=", "ctrl+-"),
        "Playback Speed": ("l", "shift+k",),
        "Slip Audio": ("alt+right", "alt+left"),
        "Move Clip": ("alt+up", "alt+down"),
        "Jump Clip": ("up", "down"),
        "Volume": ("alt+ctrl+=", "alt+ctrl+-"),   
        "Swap Clip": ("alt+right", "alt+left")
    }

    keymap_premiere = {
        "Scrub Frame": ("right", "left"),
        "Zoom": ("=", "-"),
        "Playback Speed": ("l", "j"),
        "Slip Audio": ("alt+right", "alt+left"),
        "Move Clip": ("alt+up", "alt+down"),
        "Jump Clip": ("down", "up"),
        "Volume": ("[", "]"),
        "Swap Clip": ("ctrl+alt+right", "ctrl+alt+left"),
        "Trim Clip": ("ctrl+right", "ctrl+left"),
        "Nudge Fast": ("alt+shift+right", "alt+shift+left"),
        "Track Height": ("shift+=", "shift+-"),
        "Volume Fast": ("shift+]", "shift+[")
    }

    keymap_photoshop = {
        "Brush Size": ("]", "["),
        "Brush Hardness": ("shift+]", "shift+["),
        "Zoom": ("ctrl+=", "ctrl+-"),
        "Undo/Redo": ("ctrl+shift+z", "ctrl+z"),
        "Layer Select": ("alt+]", "alt+["),
        "Scroll V": ("up", "down"),
        "Scroll H": ("right", "left"),
        "Move Layer": ("ctrl+]", "ctrl+["),
        "Cycle Blend": ("shift+=", "shift+-"),
        "Change Brush": (".", ",")
    }

    keymap_browser = {
        "Scroll V": ("down", "up"),
        "Zoom": ("ctrl+=", "ctrl+-"),
        "Switch Tab": ("ctrl+tab", "ctrl+shift+tab"),
        "History": ("alt+right", "alt+left"),
        "Seek Video": ("right", "left"),
        "Text Cursor": ("right", "left")
    }

    keymap_windows = {
        "Virtual Desktop": ("ctrl+windows+right", "ctrl+windows+left"),
        "Window Snap": ("windows+right", "windows+left"),
        "Alt Tab": ("alt+tab", "shift+alt+tab"),
        "Scroll Fast": ("page down", "page up"),
        "Zoom OS": ("windows++", "windows+-"),
        "Undo/Redo": ("ctrl+y", "ctrl+z")
    }

    if action.startswith("Windows: "):
        action_name = action.replace("Windows: ", "")
        keymap = keymap_windows
    elif action.startswith("Browser: "):
        action_name = action.replace("Browser: ", "")
        keymap = keymap_browser
    elif action.startswith("Photoshop: "):
        action_name = action.replace("Photoshop: ", "")
        keymap = keymap_photoshop
    elif action.startswith("Premiere: "):
        action_name = action.replace("Premiere: ", "")
        keymap = keymap_premiere
    else:
        action_name = action.replace("Resolve: ", "") if action.startswith("Resolve: ") else action
        keymap = keymap_resolve

    inc, dec = keymap.get(action_name, (None, None))
    if not inc:
        return

    key = inc if direction > 0 else dec

    for _ in range(int(max(1, steps))):
        keyboard.press_and_release(key)
        time.sleep(0.002)



# --------- Macro Controller ---------
class MacroController:

    def __init__(self, arduino):
        self.arduino = arduino
        # Buttons per mode
        self.btn_macros_deej = {}
        self.btn_macros_shift_deej = {}
        self.btn_macros_color = {}
        self.btn_macros_shift_color = {}
        # pots
        self.pot_programs_deej = {}
        self.pot_programs_color = {}
        # Last Values
        self.last_pot_values_deej = [None]*6
        self.last_pot_values_color = [None]*6
        # Button State
        self.last_btn_state = [0]*8
        # Resolve
        self.pot_programs_editor = {}
        self.last_pot_values_editor = [None] * 6
        # Load Deafult Profile
        self.load_profile("default")
        # callback arduino
        arduino.add_callback(self.check_arduino)

    # ----- Áudio -----
    def set_volume_app(self, app_name, value):
        try:
            sessions = AudioUtilities.GetAllSessions()
            for session in sessions:
                if session.Process and app_name.lower() in session.Process.name().lower():
                    volume = session._ctl.QueryInterface(ISimpleAudioVolume)
                    volume.SetMasterVolume(value/POT_MAX_VALUE, None)
        except Exception:
            pass

    def set_master_volume(self, value):
        try:
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            volume.SetMasterVolumeLevelScalar(value/POT_MAX_VALUE, None)
        except Exception:
            pass

    def set_mic_volume(self, value):
        try:
            devices = AudioUtils.GetAllDevices()
            mic = None
            for dev in devices:
                # DataFlow 1=capture; State 1=active
                if getattr(dev, "DataFlow", None) == 1 and getattr(dev, "State", None) == 1:
                    mic = dev
                    break
            if not mic: return
            interface = mic.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            volume.SetMasterVolumeLevelScalar(value/POT_MAX_VALUE, None)
        except Exception:
            pass

    def check_arduino(self):
        for i in range(6):
            val = self.arduino.btn_values[i]
            if val == 1 and self.last_btn_state[i] == 0:
                if self.arduino.mode == 0:
                    key = self.btn_macros_shift_deej.get(f'btn{i}_shift') if self.arduino.shift else self.btn_macros_deej.get(f'btn{i}')
                else:
                    key = self.btn_macros_shift_color.get(f'btn{i}_shift') if self.arduino.shift else self.btn_macros_color.get(f'btn{i}')
                if key:
                    try:
                        keyboard.press_and_release(key)
                    except Exception:
                        pass
            self.last_btn_state[i] = val

        if self.arduino.mode_changed:
            if self.arduino.mode == 0:
                self.last_pot_values_deej = [None]*6
            elif self.arduino.mode == 1:   # EDITOR
                self.last_pot_values_editor = [None]*6
            else:
                self.last_pot_values_color = [None]*6

        # POTs
        if self.arduino.mode == 0:  # Audio
            last_vals = self.last_pot_values_deej
            pot_programs = self.pot_programs_deej
        elif self.arduino.mode == 1:  # Color
            last_vals = self.last_pot_values_editor
            pot_programs = self.pot_programs_editor
        else:  # (If Other mode created)
            last_vals = self.last_pot_values_color
            pot_programs = self.pot_programs_color

        for i, raw in enumerate(self.arduino.pot_values):
            # thresholds for Pot Noise
            # A zona morta superior foi aumentada para garantir que o volume zere corretamente
            val = 0 if raw < 10 else (POT_MAX_VALUE if raw > (POT_MAX_VALUE - 25) else raw)

            
            if last_vals[i] is None:
                last_vals[i] = val
                continue
            if last_vals[i] == val:
                continue

            # Pause Color if Shift Activated
            if self.arduino.mode == 1 and self.arduino.shift:
                last_vals[i] = val
                continue

            delta = val - last_vals[i]
            # Inverte a direção por conta da polaridade invertida do potenciômetro
            direction = -1 if delta > 0 else 1
            steps = abs(delta) // 35 # Ajustado para manter a sensibilidade com a nova faixa do potenciômetro
            steps = max(1, steps)

            last_vals[i] = val

            program = pot_programs.get(f'pot{i}')
            if not program:
                continue

            if self.arduino.mode == 0:
                # Inverte o valor para o modo de áudio por conta da polaridade invertida
                inverted_val = POT_MAX_VALUE - val
                pl = program.lower()
                if pl == "master":
                    self.set_master_volume(inverted_val)
                elif pl == "master_mic":
                    self.set_mic_volume(inverted_val)
                else:
                    self.set_volume_app(program, inverted_val)
            else:
                perform_editor_action(program, direction, steps)

    # ----- Profiles -----
    def save_profile(self, name="default"):
        path = os.path.join(PROFILE_DIR, f"{name}.json")
        data = {
            "btn_macros_deej": self.btn_macros_deej,
            "btn_macros_shift_deej": self.btn_macros_shift_deej,
            "btn_macros_color": self.btn_macros_color,
            "btn_macros_shift_color": self.btn_macros_shift_color,
            "pot_programs_deej": self.pot_programs_deej,
            "pot_programs_color": self.pot_programs_color,
            "pot_programs_editor": self.pot_programs_editor,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    def load_profile(self, name="default"):
        path = os.path.join(PROFILE_DIR, f"{name}.json")
        if not os.path.exists(path):
            self.btn_macros_deej = {f'btn{i}': DEFAULT_KEYS[i] for i in range(6)}
            self.btn_macros_shift_deej = {f'btn{i}_shift': DEFAULT_SHIFT_KEYS[i] for i in range(6)}
            self.btn_macros_color = {f'btn{i}': DEFAULT_KEYS[i] for i in range(6)}
            self.btn_macros_shift_color = {f'btn{i}_shift': DEFAULT_SHIFT_KEYS[i] for i in range(6)}
            self.pot_programs_deej = {}
            self.pot_programs_color = {}
            self.pot_programs_editor = {}
            self.save_profile(name)
            return

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.btn_macros_deej = data.get("btn_macros_deej", {f'btn{i}': DEFAULT_KEYS[i] for i in range(6)})
        self.btn_macros_shift_deej = data.get("btn_macros_shift_deej", {f'btn{i}_shift': DEFAULT_SHIFT_KEYS[i] for i in range(6)})
        self.btn_macros_color = data.get("btn_macros_color", {f'btn{i}': DEFAULT_KEYS[i] for i in range(6)})
        self.btn_macros_shift_color = data.get("btn_macros_shift_color", {f'btn{i}_shift': DEFAULT_SHIFT_KEYS[i] for i in range(6)})
        self.pot_programs_deej = data.get("pot_programs_deej", {})
        self.pot_programs_color = data.get("pot_programs_color", {})
        self.pot_programs_editor = data.get("pot_programs_editor", {})


    def list_profiles(self):
        return [f[:-5] for f in os.listdir(PROFILE_DIR) if f.endswith(".json")]

    def list_audio_apps(self):
        if platform.system() != "Windows":
            return ["Master","Master_Mic"]
        apps = []
        try:
            sessions = AudioUtilities.GetAllSessions()
            for s in sessions:
                if s.Process:
                    apps.append(s.Process.name())
        except Exception:
            pass
        return ["Master","Master_Mic"] + sorted(list(set(apps)))

    def list_editor_params(self):
        return [
            "Scrub Frame",
            "Zoom",
            "Playback Speed",
            "Slip Audio",
            "Move Clip",
            "Jump Clip",
            "Volume",
            "Swap Clip"
        ]
        
    def list_premiere_params(self):
        return self.list_editor_params() + [
            "Trim Clip",
            "Nudge Fast",
            "Track Height",
            "Volume Fast"
        ]

    def list_photoshop_params(self):
        return [
            "Brush Size",
            "Brush Hardness",
            "Zoom",
            "Undo/Redo",
            "Layer Select",
            "Scroll V",
            "Scroll H",
            "Move Layer",
            "Cycle Blend",
            "Change Brush"
        ]

    def list_browser_params(self):
        return [
            "Scroll V",
            "Zoom",
            "Switch Tab",
            "History",
            "Seek Video",
            "Text Cursor"
        ]

    def list_windows_params(self):
        return [
            "Virtual Desktop",
            "Window Snap",
            "Alt Tab",
            "Scroll Fast",
            "Zoom OS",
            "Undo/Redo"
        ]
        
    def list_all_editor_params(self):
        base = self.list_editor_params()
        resolve = [f"Resolve: {p}" for p in base]
        premiere = [f"Premiere: {p}" for p in self.list_premiere_params()]
        photoshop = [f"Photoshop: {p}" for p in self.list_photoshop_params()]
        browser = [f"Browser: {p}" for p in self.list_browser_params()]
        windows = [f"Windows: {p}" for p in self.list_windows_params()]
        return base + resolve + premiere + photoshop + browser + windows

# --------- Tkinter Interface ---------
from tkinter import ttk, messagebox, simpledialog

class MacroApp:
    def __init__(self, controller):
        self.controller = controller
        self.root = tk.Tk()
        self.root.overrideredirect(True)

        # Personalized Bar
        self.title_bar = tk.Frame(self.root, bg="#4b0082", relief='raised', bd=0, height=30)
        self.title_bar.pack(fill='x')

        # Title
        self.title_label = tk.Label(self.title_bar, text="LauraDeck Controller", bg="#4b0082", fg="white")
        self.title_label.pack(side='left', padx=10)
        self.last_profile_file = os.path.join(PROFILE_DIR, "last_profile.txt")

        # X button
        self.btn_close = tk.Button(
            self.title_bar,
            text="X",
            bg="#4b0082",
            fg="white",
            bd=0,
            width=3,
            command=self.root.withdraw
        )
        self.btn_close.pack(side='right')

        # ? for Help
        self.btn_help = tk.Button(
            self.title_bar,
            text="?",
            bg="#4b0082",
            fg="white",
            bd=0,
            width=3,
            command=lambda: webbrowser.open("https://wa.me/5584999338808?text=Eduardo%2C%20ou%20me%20ajude%20ou%20mande%20o%20Link%20do%20Github!")
        )
        self.btn_help.pack(side='right', padx=(0,2))

        def start_move(event):
            self.x = event.x
            self.y = event.y

        def stop_move(event):
            self.x = None
            self.y = None

        def do_move(event):
            x = event.x_root - self.x
            y = event.y_root - self.y
            self.root.geometry(f"+{x}+{y}")

        self.title_bar.bind("<ButtonPress-1>", start_move)
        self.title_bar.bind("<ButtonRelease-1>", stop_move)
        self.title_bar.bind("<B1-Motion>", do_move)
        self.root.title("LauraDeck Controller")
        self.root.geometry("1080x680")
        self.root.configure(bg="#1e1e1e")
        self.style = ttk.Style(self.root)
        self.style.theme_use('clam')

        # Tabs
        self.style.configure("TNotebook", background="#1e1e1e", borderwidth=0)
        self.style.configure("TNotebook.Tab", background="#2b2b2b", foreground="white", padding=[12, 8])
        self.style.map("TNotebook.Tab",
                       background=[("selected", "#4b0082")],
                       foreground=[("selected", "white")])

        # Frames, Labels and Buttons
        self.style.configure("TFrame", background="#1e1e1e")
        self.style.configure("TLabel", background="#1e1e1e", foreground="white")
        self.style.configure("TButton",
                             background="#4b0082", foreground="white",
                             focusthickness=3, focuscolor="#7b1fa2", borderwidth=0)
        self.style.map("TButton",
                       background=[("active", "#7b1fa2")],
                       foreground=[("active", "white")])

        # Combobox
        self.style.configure("Dark.TCombobox",
                             fieldbackground="#2b2b2b",
                             background="#2b2b2b",
                             foreground="white")

        # ----------------- Tabs -----------------
        self.notebook = ttk.Notebook(self.root)
        self.deej_frame = ttk.Frame(self.notebook)
        self.color_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.deej_frame, text="Áudio")
        self.notebook.add(self.color_frame, text="Visual")
        self.notebook.pack(expand=True, fill='both', padx=10, pady=10)
        def on_tab_changed(event):
            event.widget.focus()

        self.notebook.bind("<<NotebookTabChanged>>", on_tab_changed)


        # ---------- Profile ----------
        self.profile_frame = tk.Frame(self.root, bg="#1e1e1e")
        self.profile_frame.pack(fill='x', pady=6)

        tk.Label(self.profile_frame, text="Perfil:", bg="#1e1e1e", fg="white").pack(side='left', padx=5)

        self.profile_var = tk.StringVar()
        self.profile_var.set("default")

        self.profile_menu = tk.OptionMenu(self.profile_frame, self.profile_var, "")
        self.profile_menu.config(bg="black", fg="white", highlightthickness=1, relief="flat")
        self.profile_menu["menu"].config(bg="black", fg="white", activebackground="#4b0082", activeforeground="white")
        self.profile_menu.pack(side='left', padx=2)

        self.refresh_profile_list(select=True)
        last_profile_file = os.path.join(PROFILE_DIR, "last_profile.txt")
        if os.path.exists(last_profile_file):
            try:
                with open(last_profile_file, "r", encoding="utf-8") as f:
                    last_profile = f.read().strip()
                if last_profile in self.controller.list_profiles():
                    self.profile_var.set(last_profile)
                    self.controller.load_profile(last_profile)
                    self.update_all_ui_from_controller()
            except Exception:
                pass
            
        self.root.update_idletasks()
        width = self.root.winfo_reqwidth()
        height = self.root.winfo_reqheight()
        self.root.geometry(f"{width}x{height}")


        # Profile Control Buttons
        tk.Button(self.profile_frame, text="Carregar", bg="#4b0082", fg="white",
                command=self.load_profile).pack(side='left', padx=5)
        tk.Button(self.profile_frame, text="Salvar", bg="#4b0082", fg="white",
                command=self.save_profile).pack(side='left', padx=5)
        tk.Button(self.profile_frame, text="Novo Perfil", bg="#4b0082", fg="white",
                command=self.new_profile).pack(side='left', padx=5)


        self.deej_pot_vars = []
        self.color_pot_vars = []
        self.deej_btn_vars = []
        self.deej_btn_shift_vars = []
        self.color_btn_vars = []
        self.color_btn_shift_vars = []
        self.editor_pot_vars = []


        # ----------------- Widgets Deej / Color -----------------
        self._create_knob_section(self.deej_frame, mode='deej')
        self._create_button_section(self.deej_frame, mode='deej')
        self._create_knob_section(self.color_frame, mode='color')
        self._create_button_section(self.color_frame, mode='color')

        self.update_all_ui_from_controller()
        self.root.update_idletasks()
        width = self.root.winfo_reqwidth()
        height = self.root.winfo_reqheight()
        self.root.geometry(f"{width}x{height}")
        self.root.resizable(True, True)
        self.root.focus()

    # ---------- Helpers Profiles/UI ----------
    def refresh_profile_list(self, select=False):
        profiles = self.controller.list_profiles()
        if not profiles:
            profiles = ["default"]

        menu = self.profile_menu["menu"]
        menu.delete(0, "end")
        for p in profiles:
            menu.add_command(label=p, command=lambda value=p: self.profile_var.set(value))

        if select:
            self.profile_var.set(profiles[0])

    def load_profile(self, silent=False):
        name = self.profile_var.get()
        if not name:
            if not silent:
                messagebox.showerror("Erro", "Selecione um perfil.")
            return
        self.controller.load_profile(name)
        self.update_all_ui_from_controller()
        if not silent:
            messagebox.showinfo("Perfil", f"Perfil '{name}' carregado.")
        with open(self.last_profile_file, "w", encoding="utf-8") as f:
            f.write(name)

    def save_profile(self):
        name = self.profile_var.get()
        if not name:
            messagebox.showerror("Erro", "Selecione um perfil.")
            return

        profile_path = os.path.join(PROFILE_DIR, f"{name}.json")
        
        if os.path.exists(profile_path):
            res = messagebox.askyesno("Confirmar", f"O perfil '{name}' já existe.\nDeseja sobrescrever?")
            if not res:
                return

        self.controller.save_profile(name)
        self.refresh_profile_list()
        
        with open(self.last_profile_file, "w", encoding="utf-8") as f:
            f.write(name)
        
        messagebox.showinfo("Perfil", f"Perfil '{name}' salvo.")


    def new_profile(self):
        name = simpledialog.askstring("Novo perfil", "Nome do novo perfil:")
        if not name:
            return
        self.controller.btn_macros_deej = {f'btn{i}': DEFAULT_KEYS[i] for i in range(6)}
        self.controller.btn_macros_shift_deej = {f'btn{i}_shift': DEFAULT_SHIFT_KEYS[i] for i in range(6)}
        self.controller.btn_macros_color = {f'btn{i}': DEFAULT_KEYS[i] for i in range(6)}
        self.controller.btn_macros_shift_color = {f'btn{i}_shift': DEFAULT_SHIFT_KEYS[i] for i in range(6)}
        self.controller.pot_programs_deej = {}
        self.controller.pot_programs_color = {}
        self.controller.save_profile(name)
        self.refresh_profile_list()
        self.profile_var.set(name)
        self.update_all_ui_from_controller()
        messagebox.showinfo("Perfil", f"Perfil '{name}' criado.")
        with open(self.last_profile_file, "w", encoding="utf-8") as f:
            f.write(name)


    def update_all_ui_from_controller(self):
        # Audio
        for i, var in enumerate(self.deej_pot_vars):
            var.set(self.controller.pot_programs_deej.get(
                f'pot{i}', (self.controller.list_audio_apps() or ["Master"])[0]
            ))

        # Editor
        for i, var in enumerate(self.editor_pot_vars):
            var.set(self.controller.pot_programs_editor.get(
                f'pot{i}', self.controller.list_editor_params()[0]
            ))

        # Buttons
        for i, var in enumerate(self.deej_btn_vars):
            var.set(self.controller.btn_macros_deej.get(f'btn{i}', DEFAULT_KEYS[i]))
        for i, var in enumerate(self.deej_btn_shift_vars):
            var.set(self.controller.btn_macros_shift_deej.get(f'btn{i}_shift', DEFAULT_SHIFT_KEYS[i]))
        for i, var in enumerate(self.color_btn_vars):
            var.set(self.controller.btn_macros_color.get(f'btn{i}', DEFAULT_KEYS[i]))
        for i, var in enumerate(self.color_btn_shift_vars):
            var.set(self.controller.btn_macros_shift_color.get(f'btn{i}_shift', DEFAULT_SHIFT_KEYS[i]))

    def _open_editor_selection_window(self, knob_index, var):
        selection_win = tk.Toplevel(self.root)
        selection_win.title(f"Selecionar Função - Pot {knob_index + 1}")
        selection_win.configure(bg="#1e1e1e")
        selection_win.resizable(False, False)
        selection_win.transient(self.root)
        
        # Centraliza a janela em relação à janela principal
        self.root.update_idletasks()
        root_x = self.root.winfo_x()
        root_y = self.root.winfo_y()
        root_w = self.root.winfo_width()
        root_h = self.root.winfo_height()
        win_w = 480
        win_h = 360
        x = root_x + (root_w // 2) - (win_w // 2)
        y = root_y + (root_h // 2) - (win_h // 2)
        selection_win.geometry(f'{win_w}x{win_h}+{x}+{y}')

        selection_win.grab_set()

        notebook = ttk.Notebook(selection_win)
        notebook.pack(expand=True, fill='both', padx=10, pady=10)

        # --- Aba Resolve ---
        resolve_frame = ttk.Frame(notebook, style="TFrame")
        notebook.add(resolve_frame, text="Resolve")
        resolve_params = self.controller.list_editor_params()

        # --- Aba Premiere ---
        premiere_frame = ttk.Frame(notebook, style="TFrame")
        notebook.add(premiere_frame, text="Premiere")
        premiere_params = self.controller.list_premiere_params()

        # --- Aba Photoshop ---
        photoshop_frame = ttk.Frame(notebook, style="TFrame")
        notebook.add(photoshop_frame, text="Photoshop")
        photoshop_params = self.controller.list_photoshop_params()

        # --- Aba Browser ---
        browser_frame = ttk.Frame(notebook, style="TFrame")
        notebook.add(browser_frame, text="Browser")
        browser_params = self.controller.list_browser_params()

        # --- Aba Windows ---
        windows_frame = ttk.Frame(notebook, style="TFrame")
        notebook.add(windows_frame, text="Windows")
        windows_params = self.controller.list_windows_params()

        cols = 4

        # Cria os botões em um grid (Resolve)
        for i, param in enumerate(resolve_params):
            row, col = divmod(i, cols)
            btn_command = lambda p=param: (var.set(f"Resolve: {p}"), self._set_pot_program(knob_index, f"Resolve: {p}", 'color'), selection_win.destroy())
            btn = tk.Button(resolve_frame, text=param, command=btn_command, bg="#2b2b2b", fg="white", relief="flat", activebackground="#4b0082", activeforeground="white", height=3, wraplength=100, justify='center')
            btn.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")

        for c in range(cols):
            resolve_frame.grid_columnconfigure(c, weight=1)
        for r in range((len(resolve_params) + cols - 1) // cols):
            resolve_frame.grid_rowconfigure(r, weight=1)

        # Cria os botões em um grid (Premiere)
        for i, param in enumerate(premiere_params):
            row, col = divmod(i, cols)
            btn_command = lambda p=param: (var.set(f"Premiere: {p}"), self._set_pot_program(knob_index, f"Premiere: {p}", 'color'), selection_win.destroy())
            btn = tk.Button(premiere_frame, text=param, command=btn_command, bg="#2b2b2b", fg="white", relief="flat", activebackground="#4b0082", activeforeground="white", height=3, wraplength=100, justify='center')
            btn.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")

        for c in range(cols):
            premiere_frame.grid_columnconfigure(c, weight=1)
        for r in range((len(premiere_params) + cols - 1) // cols):
            premiere_frame.grid_rowconfigure(r, weight=1)

        # Cria os botões em um grid (Photoshop)
        for i, param in enumerate(photoshop_params):
            row, col = divmod(i, cols)
            btn_command = lambda p=param: (var.set(f"Photoshop: {p}"), self._set_pot_program(knob_index, f"Photoshop: {p}", 'color'), selection_win.destroy())
            btn = tk.Button(photoshop_frame, text=param, command=btn_command, bg="#2b2b2b", fg="white", relief="flat", activebackground="#4b0082", activeforeground="white", height=3, wraplength=100, justify='center')
            btn.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")

        for c in range(cols):
            photoshop_frame.grid_columnconfigure(c, weight=1)
        for r in range((len(photoshop_params) + cols - 1) // cols):
            photoshop_frame.grid_rowconfigure(r, weight=1)

        # Cria os botões em um grid (Browser)
        for i, param in enumerate(browser_params):
            row, col = divmod(i, cols)
            btn_command = lambda p=param: (var.set(f"Browser: {p}"), self._set_pot_program(knob_index, f"Browser: {p}", 'color'), selection_win.destroy())
            btn = tk.Button(browser_frame, text=param, command=btn_command, bg="#2b2b2b", fg="white", relief="flat", activebackground="#4b0082", activeforeground="white", height=3, wraplength=100, justify='center')
            btn.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")

        for c in range(cols):
            browser_frame.grid_columnconfigure(c, weight=1)
        for r in range((len(browser_params) + cols - 1) // cols):
            browser_frame.grid_rowconfigure(r, weight=1)
            
        # Cria os botões em um grid (Windows)
        for i, param in enumerate(windows_params):
            row, col = divmod(i, cols)
            btn_command = lambda p=param: (var.set(f"Windows: {p}"), self._set_pot_program(knob_index, f"Windows: {p}", 'color'), selection_win.destroy())
            btn = tk.Button(windows_frame, text=param, command=btn_command, bg="#2b2b2b", fg="white", relief="flat", activebackground="#4b0082", activeforeground="white", height=3, wraplength=100, justify='center')
            btn.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")

        for c in range(cols):
            windows_frame.grid_columnconfigure(c, weight=1)
        for r in range((len(windows_params) + cols - 1) // cols):
            windows_frame.grid_rowconfigure(r, weight=1)

    # ---------- Seçctions ----------
    def _create_knob_section(self, parent, mode='deej'):
        box = tk.LabelFrame(parent, text=f"Potenciômetros ({'Áudio' if mode=='deej' else 'Visual'})",
                            bg="#1e1e1e", fg="white", bd=1, relief="solid")
        box.pack(fill='x', padx=10, pady=8)

        row = tk.Frame(box, bg="#1e1e1e")
        row.pack(fill='x', padx=6, pady=6)

        for i in range(6):
            cell = tk.Frame(row, bg="#1e1e1e")
            cell.pack(side='left', padx=5, expand=True, fill='x')
            tk.Label(cell, text=f"Pot {i+1}", bg="#1e1e1e", fg="white").pack()

            var = tk.StringVar()

            if mode == 'deej':
                options = self.controller.list_audio_apps()
                current = self.controller.pot_programs_deej.get(f'pot{i}', '')
                var.set(current if current in options else (options[0] if options else ''))

                option_menu = tk.OptionMenu(cell, var, *options, command=lambda value, idx=i: self._set_pot_program(idx, value, 'deej'))
                option_menu.config(bg="black", fg="white", highlightthickness=1, relief="flat", width=15)
                option_menu["menu"].config(bg="black", fg="white", activebackground="#4b0082", activeforeground="white")
                option_menu.pack(fill='x')
                self.deej_pot_vars.append(var)
            else: # mode == 'color'
                options = self.controller.list_all_editor_params()
                current = self.controller.pot_programs_editor.get(f'pot{i}', '')
                var.set(current if current in options else (self.controller.list_editor_params()[0] if options else ''))

                selection_btn = tk.Button(cell, textvariable=var, command=lambda idx=i, v=var: self._open_editor_selection_window(idx, v), bg="black", fg="white", relief="flat", width=15, wraplength=100, justify='center')
                selection_btn.pack(fill='x')
                self.editor_pot_vars.append(var)

    def _set_pot_program(self, idx, value, mode):
        if mode == 'deej':
            self.controller.pot_programs_deej[f'pot{idx}'] = value
        else:
            self.controller.pot_programs_editor[f'pot{idx}'] = value

    def _create_button_section(self, parent, mode='deej'):
        box = tk.LabelFrame(parent, text=f"Botões ({'Áudio' if mode=='deej' else 'Visual'})",
                            bg="#1e1e1e", fg="white", bd=1, relief="solid")
        box.pack(fill='x', padx=10, pady=8)

        grid = tk.Frame(box, bg="#1e1e1e")
        grid.pack(fill='x', padx=6, pady=6)

        def create_button(col, text, command):
            btn = tk.Button(col, text=text, bg="#4b0082", fg="white", relief="flat",
                            activebackground="#7b1fa2", activeforeground="white", command=command)
            btn.pack(pady=2, fill='x')
            return btn

        for i in range(6):
            col = tk.Frame(grid, bg="#1e1e1e")
            col.grid(row=0, column=i, padx=6)

            tk.Label(col, text=f"Botão {i+1}", bg="#1e1e1e", fg="white").pack()

            
            var_norm = tk.StringVar()
            ent_norm = tk.Entry(col, textvariable=var_norm, width=16, justify='center',
                                bg="black", fg="white", insertbackground="white", state="readonly")
            ent_norm.config(readonlybackground="black")
            ent_norm.pack(pady=(0,2))

            create_button(col, "Definir", lambda idx=i, v=var_norm, m=mode: self._capture_key(idx, v, m, shift=False))
            create_button(col, "Restaurar", lambda idx=i, v=var_norm, m=mode: self._restore_key(idx, v, m, shift=False))
            tk.Label(col, text=f"Botão {i+1} (Shift)", bg="#1e1e1e", fg="white").pack()
            
            var_shift = tk.StringVar()
            ent_shift = tk.Entry(col, textvariable=var_shift, width=16, justify='center',
                                bg="black", fg="white", insertbackground="white", state="readonly")
            ent_shift.config(readonlybackground="black")
            ent_shift.pack(pady=(0,2))

            create_button(col, "Definir", lambda idx=i, v=var_shift, m=mode: self._capture_key(idx, v, m, shift=True))
            create_button(col, "Restaurar", lambda idx=i, v=var_shift, m=mode: self._restore_key(idx, v, m, shift=True))

            if mode == 'deej':
                var_norm.set(self.controller.btn_macros_deej.get(f'btn{i}', DEFAULT_KEYS[i]))
                var_shift.set(self.controller.btn_macros_shift_deej.get(f'btn{i}_shift', DEFAULT_SHIFT_KEYS[i]))
                self.deej_btn_vars.append(var_norm)
                self.deej_btn_shift_vars.append(var_shift)
            else:
                var_norm.set(self.controller.btn_macros_color.get(f'btn{i}', DEFAULT_KEYS[i]))
                var_shift.set(self.controller.btn_macros_shift_color.get(f'btn{i}_shift', DEFAULT_SHIFT_KEYS[i]))
                self.color_btn_vars.append(var_norm)
                self.color_btn_shift_vars.append(var_shift)



    def _capture_key(self, idx, var, mode, shift=False):
        capture_win = tk.Toplevel(self.root)
        capture_win.title("Captura de Teclas")
        capture_win.geometry("350x120")
        capture_win.configure(bg="#1e1e1e")

        label = tk.Label(
            capture_win,
            text=f"Sequência atual: {var.get() or 'vazia'}",
            fg="white",
            bg="#1e1e1e"
        )
        label.pack(expand=True, fill='both', padx=10, pady=10)

        capture_win.attributes("-topmost", True)
        capture_win.focus_set()
        capture_win.grab_set()

        pressed = set()

        def key_press(event):
            pressed.add(event.keysym)
            combo = "+".join(sorted(pressed))
            var.set(combo)
            label.config(text=f"Selecionado: {combo}\nPressione outra combinação ou feche a janela")

            if shift:
                if mode == 'deej':
                    self.controller.btn_macros_shift_deej[f'btn{idx}_shift'] = combo
                else:
                    self.controller.btn_macros_shift_color[f'btn{idx}_shift'] = combo
            else:
                if mode == 'deej':
                    self.controller.btn_macros_deej[f'btn{idx}'] = combo
                else:
                    self.controller.btn_macros_color[f'btn{idx}'] = combo

        def key_release(event):
            if event.keysym in pressed:
                pressed.remove(event.keysym)

        capture_win.bind("<KeyPress>", key_press)
        capture_win.bind("<KeyRelease>", key_release)

    def _set_key(self, key, idx, var, shift):
        defaults = DEFAULT_SHIFT_KEYS if shift else DEFAULT_KEYS
        var.set(key)

        if shift:
            if 'deej' in var._name:
                self.controller.btn_macros_shift_deej[f'btn{idx}_shift'] = key
            else:
                self.controller.btn_macros_shift_color[f'btn{idx}_shift'] = key
        else:
            if 'deej' in var._name:
                self.controller.btn_macros_deej[f'btn{idx}'] = key
            else:
                self.controller.btn_macros_color[f'btn{idx}'] = key
        self.root.unbind("<Key>")

    def _restore_key(self, idx, var, mode, shift=False):
        defaults = DEFAULT_SHIFT_KEYS if shift else DEFAULT_KEYS
        var.set(defaults[idx])

    def run(self):
        self.root.mainloop()


# --------- Main ---------
class TrayIcon:
    def __init__(self, app):
        self.app = app
        self.root = app.root

        # create tray icon
        self.icon = pystray.Icon(
            "LauraDeck",
            self._create_icon(),
            "LauraDeck",
            pystray.Menu(
                pystray.MenuItem("Abrir", self.show_window),
                pystray.MenuItem("Perfis", pystray.Menu(self._get_profile_items)),
                pystray.MenuItem("Sair", self.exit_app)
            )
        )

        self.root.protocol("WM_DELETE_WINDOW", self.minimize_to_tray)

        threading.Thread(target=self.icon.run, daemon=True).start()

    def _get_profile_items(self):
        profiles = self.app.controller.list_profiles()
        if not profiles:
            profiles = ["default"]
        
        def make_action(name):
            return lambda icon, item: self.root.after(0, self._change_profile, name)
        
        def make_checked(name):
            return lambda item: self.app.profile_var.get() == name

        items = []
        for p in profiles:
            items.append(pystray.MenuItem(p, make_action(p), checked=make_checked(p), radio=True))
        return items

    def _change_profile(self, name):
        self.app.profile_var.set(name)
        self.app.load_profile(silent=True)

    def _create_icon(self):
        icon_path = get_resource_path("icon.ico")
        image = Image.open(icon_path)
        self.root.iconbitmap(icon_path)
        return image

    def minimize_to_tray(self):
        self.root.withdraw()

    def show_window(self, icon=None, item=None):
        self.root.deiconify()  
        self.root.lift()          
        self.root.focus_force()   

    def exit_app(self, icon=None, item=None):
        self.icon.stop()
        self.root.destroy()

if __name__ == "__main__":
    try:
        arduino = ArduinoInterface()
    except Exception as e:
        messagebox.showerror("Arduino", str(e))
        raise

    controller = MacroController(arduino)
    app = MacroApp(controller)
    try:
        tray = TrayIcon(app)
        app.run()

    finally:
        arduino.stop()
