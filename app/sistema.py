"""O que muda entre Windows e Linux: volume, teclado virtual, abrir programas e iniciar com o PC.

Windows: pycaw (volume) + keyboard (SendInput).
Linux:   pulsectl (PipeWire/PulseAudio) + evdev/uinput (funciona no Wayland; precisa da regra udev
         de packaging/linux/60-ejdeck.rules).
Tudo aqui roda na thread da interface.
"""
import os
import shlex
import shutil
import subprocess
import sys
import time

from deck import WINDOWS

ERROS = []  # última falha de cada recurso, mostrada nas Configurações


def _falhou(msg):
    if msg not in ERROS:
        ERROS.append(msg)


def separar_combo(combo):
    """'ctrl+shift+m' -> ['ctrl','shift','m']; 'windows++' -> ['windows','+']."""
    combo = combo.strip().lower()
    if combo.endswith("++"):
        return [p for p in combo[:-2].split("+") if p] + ["+"]
    return [p.strip() for p in combo.split("+") if p.strip()] or (["+"] if combo == "+" else [])


# ---------------- teclado ----------------
if WINDOWS:
    def pressionar(combo):
        import keyboard
        try:
            keyboard.press_and_release(combo)
        except (ValueError, OSError) as e:
            _falhou(f"Atalho '{combo}': {e}")
else:
    _ui = None
    NOMES_EVDEV = {
        "ctrl": "LEFTCTRL", "control": "LEFTCTRL", "shift": "LEFTSHIFT", "alt": "LEFTALT", "alt gr": "RIGHTALT",
        "windows": "LEFTMETA", "win": "LEFTMETA", "meta": "LEFTMETA", "super": "LEFTMETA", "cmd": "LEFTMETA",
        "enter": "ENTER", "return": "ENTER", "esc": "ESC", "escape": "ESC", "space": "SPACE", "tab": "TAB",
        "backspace": "BACKSPACE", "delete": "DELETE", "del": "DELETE", "insert": "INSERT", "home": "HOME",
        "end": "END", "page up": "PAGEUP", "page down": "PAGEDOWN", "up": "UP", "down": "DOWN",
        "left": "LEFT", "right": "RIGHT", "caps lock": "CAPSLOCK", "print screen": "SYSRQ",
        "=": "EQUAL", "-": "MINUS", "+": "KPPLUS", "[": "LEFTBRACE", "]": "RIGHTBRACE", ",": "COMMA",
        ".": "DOT", "/": "SLASH", ";": "SEMICOLON", "'": "APOSTROPHE", "`": "GRAVE", "\\": "BACKSLASH",
        "play/pause media": "PLAYPAUSE", "next track": "NEXTSONG", "previous track": "PREVIOUSSONG",
        "volume mute": "MUTE", "volume up": "VOLUMEUP", "volume down": "VOLUMEDOWN",
    }

    def _codigo(nome):
        from evdev import ecodes
        if nome.startswith("#") and nome[1:].isdigit():
            return int(nome[1:])  # tecla gravada pelo código físico (ex.: ç no ABNT2)
        nome = nome.replace("_l", "").replace("_r", "") if nome.endswith(("_l", "_r")) else nome
        alvo = NOMES_EVDEV.get(nome) or nome.upper().replace(" ", "")
        return getattr(ecodes, "KEY_" + alvo, None)

    def pressionar(combo):
        global _ui
        try:
            from evdev import UInput, ecodes
            if _ui is None:
                _ui = UInput(name="EJDECK teclado virtual")  # todas as teclas
                time.sleep(0.3)  # o compositor precisa ver o teclado novo antes da 1ª tecla
            codigos = [_codigo(p) for p in separar_combo(combo)]
            if not codigos or None in codigos:
                _falhou(f"Tecla desconhecida em '{combo}'")
                return
            for c in codigos:
                _ui.write(ecodes.EV_KEY, c, 1)
            _ui.syn()
            for c in reversed(codigos):
                _ui.write(ecodes.EV_KEY, c, 0)
            _ui.syn()
        except ImportError:
            _falhou("Falta o pacote evdev (pip install evdev).")
        except OSError as e:
            _falhou(f"Sem acesso ao /dev/uinput ({e.strerror}). Instale a regra udev do EJ//DECK.")


# ---------------- volume ----------------
if WINDOWS:
    def _endpoint(dev):
        from ctypes import POINTER, cast
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import IAudioEndpointVolume
        if hasattr(dev, "EndpointVolume"):  # pycaw novo
            return dev.EndpointVolume
        return cast(dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume))

    def _pid_em_foco():
        import ctypes
        pid = ctypes.c_ulong()
        ctypes.windll.user32.GetWindowThreadProcessId(ctypes.windll.user32.GetForegroundWindow(), ctypes.byref(pid))
        return pid.value

    def definir_volume(alvo, v):
        try:
            from pycaw.pycaw import AudioUtilities, ISimpleAudioVolume
            if alvo == "master":
                _endpoint(AudioUtilities.GetSpeakers()).SetMasterVolumeLevelScalar(v, None)
            elif alvo == "mic":
                _endpoint(AudioUtilities.GetMicrophone()).SetMasterVolumeLevelScalar(v, None)
            else:
                pid = _pid_em_foco() if alvo == "foco" else None
                for s in AudioUtilities.GetAllSessions():
                    if s.Process and (s.Process.pid == pid if pid else alvo in s.Process.name().lower()):
                        s._ctl.QueryInterface(ISimpleAudioVolume).SetMasterVolume(v, None)
        except Exception as e:  # COM levanta tipos variados
            _falhou(f"Volume ({alvo}): {e}")

    def programas_com_audio():
        """Programas com sessão de áudio no Windows (inclui os que estão abertos mas em silêncio)."""
        try:
            from pycaw.pycaw import AudioUtilities
            return sorted({s.Process.name().lower().removesuffix(".exe") for s in AudioUtilities.GetAllSessions()
                           if s.Process})
        except Exception as e:
            _falhou(f"Listar programas: {e}")
            return []

    def alternar_mudo_mic():
        try:
            from pycaw.pycaw import AudioUtilities
            ep = _endpoint(AudioUtilities.GetMicrophone())
            mudo = not ep.GetMute()
            ep.SetMute(mudo, None)
            return mudo
        except Exception as e:
            _falhou(f"Mutar mic: {e}")
else:
    _pa = None

    def _pulse():
        global _pa
        if _pa is None:
            import pulsectl
            _pa = pulsectl.Pulse("ejdeck")
        return _pa

    def _com_pulse(f, rotulo):
        global _pa
        try:
            return f(_pulse())
        except ImportError:
            _falhou("Falta o pacote pulsectl (pip install pulsectl).")
        except Exception as e:  # conexão caiu (PipeWire reiniciou): reconecta na próxima
            _pa = None
            _falhou(f"{rotulo}: {e}")

    def definir_volume(alvo, v):
        def f(pa):
            if alvo in ("master", "mic"):
                info = pa.server_info()
                if alvo == "master":
                    pa.volume_set_all_chans(pa.get_sink_by_name(info.default_sink_name), v)
                else:
                    pa.volume_set_all_chans(pa.get_source_by_name(info.default_source_name), v)
                return
            for si in pa.sink_input_list():  # "foco" não tem API genérica no Wayland: não faz nada
                p = si.proplist
                nome = f"{p.get('application.process.binary', '')} {p.get('application.name', '')}".lower()
                if alvo != "foco" and alvo in nome:
                    pa.volume_set_all_chans(si, v)
        _com_pulse(f, f"Volume ({alvo})")

    # serviços do sistema que se ligam ao PipeWire mas não são programas do usuário
    SISTEMA_AUDIO = ("pipewire", "wireplumber", "plasmashell", "kwin", "kded", "pulseaudio", "pavucontrol", "pactl",
                     "python", "xdg-desktop-portal", "polkit", "uresourced", "ksmserver", "org_kde_powerdevil")

    def programas_com_audio():
        """Programas ligados ao PipeWire: tocando agora (sink-inputs) ou só conectados (clientes, ex.: Discord parado)."""
        def f(pa):
            nomes = set()
            for x in pa.sink_input_list() + pa.client_list():
                b = x.proplist.get("application.process.binary", "").lower()
                if b and not b.startswith(SISTEMA_AUDIO):
                    nomes.add(b)
            return sorted(nomes)
        return _com_pulse(f, "Listar programas") or []

    def alternar_mudo_mic():
        def f(pa):
            src = pa.get_source_by_name(pa.server_info().default_source_name)
            pa.mute(src, not src.mute)
            return not src.mute
        return _com_pulse(f, "Mutar mic")


# ---------------- programas e início automático ----------------

def abrir(caminho):
    try:
        if WINDOWS:
            os.startfile(caminho)
        elif caminho.endswith(".desktop"):
            subprocess.Popen(["gtk-launch", os.path.basename(caminho)[:-8]], start_new_session=True)
        elif os.path.isfile(caminho) and os.access(caminho, os.X_OK):
            subprocess.Popen([caminho], start_new_session=True)
        elif shutil.which(shlex.split(caminho)[0] if caminho.strip() else ""):
            subprocess.Popen(shlex.split(caminho), start_new_session=True)  # comando com argumentos
        else:
            subprocess.Popen(["xdg-open", caminho], start_new_session=True)
    except OSError as e:
        _falhou(f"Abrir '{caminho}': {e}")


def comando_do_app():
    if os.environ.get("APPIMAGE"):
        return [os.environ["APPIMAGE"]]
    if getattr(sys, "frozen", False):
        return [sys.executable]
    py = sys.executable.replace("python.exe", "pythonw.exe") if WINDOWS else sys.executable
    return [py, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejdeck.py")]


AUTOSTART_LINUX = os.path.expanduser("~/.config/autostart/ejdeck.desktop")


def iniciar_com_pc(ligar):
    cmd = " ".join(f'"{c}"' for c in comando_do_app()) + " --bandeja"
    if WINDOWS:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                            winreg.KEY_SET_VALUE) as k:
            if ligar:
                winreg.SetValueEx(k, "EJDECK", 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(k, "EJDECK")
                except FileNotFoundError:
                    pass
    elif ligar:
        os.makedirs(os.path.dirname(AUTOSTART_LINUX), exist_ok=True)
        with open(AUTOSTART_LINUX, "w", encoding="utf-8") as f:
            f.write(f"[Desktop Entry]\nType=Application\nName=EJ//DECK\nExec={cmd}\nX-GNOME-Autostart-enabled=true\n")
    elif os.path.exists(AUTOSTART_LINUX):
        os.remove(AUTOSTART_LINUX)
