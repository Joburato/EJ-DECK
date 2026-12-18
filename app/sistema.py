"""O que muda entre Windows e Linux: volume, teclado e mouse virtuais, brilho, abrir programas e iniciar com o PC.

Windows: pycaw (volume) + keyboard (SendInput).
Linux:   pulsectl (PipeWire/PulseAudio) + evdev/uinput (funciona no Wayland; precisa da regra udev
         de packaging/linux/60-ejdeck.rules).
Tudo aqui roda na thread da interface.
"""
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time

from deck import WINDOWS
from i18n import tr

ERROS = []  # última falha de cada recurso, mostrada nas Configurações


def _falhou(msg):
    if msg not in ERROS:
        ERROS.append(msg)


def nomes_do_grupo(alvo):
    """'discord, teamspeak' -> ['discord', 'teamspeak']: um pot pode cuidar do volume de vários programas."""
    return [n.strip().lower() for n in alvo.split(",") if n.strip()]


class Lento:
    """Roda f(valor) numa thread, sempre com o valor mais novo. Para comandos lentos (o ddcutil leva ~100 ms)
    não acumularem fila enquanto o pot gira: os valores do meio do caminho são pulados."""

    def __init__(self, f, rotulo):
        self.f, self.rotulo, self.valor = f, rotulo, None
        self.ev = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def pedir(self, valor):
        self.valor = valor
        self.ev.set()

    def _loop(self):
        while True:
            self.ev.wait()
            self.ev.clear()
            try:
                self.f(self.valor)
            except Exception as e:  # subprocess, ctypes e D-Bus levantam tipos variados
                _falhou(f"{tr(self.rotulo)}: {e}")


_lentos = {}


def _pedir(nome, f, valor):
    if nome not in _lentos:
        _lentos[nome] = Lento(f, nome)
    _lentos[nome].pedir(valor)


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
            _falhou(tr("Atalho '{combo}': {erro}", combo=combo, erro=e))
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
                _falhou(tr("Tecla desconhecida em '{combo}'", combo=combo))
                return
            for c in codigos:
                _ui.write(ecodes.EV_KEY, c, 1)
            _ui.syn()
            for c in reversed(codigos):
                _ui.write(ecodes.EV_KEY, c, 0)
            _ui.syn()
        except ImportError:
            _falhou(tr("Falta o pacote evdev (pip install evdev)."))
        except OSError as e:
            _falhou(tr("Sem acesso ao /dev/uinput ({erro}). Instale a regra udev do EJ//DECK.", erro=e.strerror))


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
                nomes = nomes_do_grupo(alvo)
                for s in AudioUtilities.GetAllSessions():
                    if s.Process and (s.Process.pid == pid if pid else
                                      any(n in s.Process.name().lower() for n in nomes)):
                        s._ctl.QueryInterface(ISimpleAudioVolume).SetMasterVolume(v, None)
        except Exception as e:  # COM levanta tipos variados
            _falhou(f"{tr('Volume ({alvo})', alvo=alvo)}: {e}")

    def balanco(v):
        """0 = só esquerda, 0,5 = centro, 1 = só direita, sem mudar o volume geral."""
        try:
            from pycaw.pycaw import AudioUtilities
            ep = _endpoint(AudioUtilities.GetSpeakers())
            if ep.GetChannelCount() < 2:
                return
            base = ep.GetMasterVolumeLevelScalar()
            ep.SetChannelVolumeLevelScalar(0, base * min(1, 2 * (1 - v)), None)
            ep.SetChannelVolumeLevelScalar(1, base * min(1, 2 * v), None)
        except Exception as e:
            _falhou(f"{tr('Balanço')}: {e}")

    def trocar_dispositivo(saida):
        # shortcut: o Windows não tem API pública para mudar o dispositivo padrão (só a IPolicyConfig, não
        # documentada). Implementar com ela se alguém pedir.
        _falhou(tr("Trocar saída/microfone ainda não funciona no Windows."))

    def programas_com_audio():
        """Programas com sessão de áudio no Windows (inclui os que estão abertos mas em silêncio)."""
        try:
            from pycaw.pycaw import AudioUtilities
            return sorted({s.Process.name().lower().removesuffix(".exe") for s in AudioUtilities.GetAllSessions()
                           if s.Process})
        except Exception as e:
            _falhou(f"{tr('Listar programas')}: {e}")
            return []

    def mic_mudo():
        try:
            from pycaw.pycaw import AudioUtilities
            return bool(_endpoint(AudioUtilities.GetMicrophone()).GetMute())
        except Exception:
            return None

    def alternar_mudo_mic():
        try:
            from pycaw.pycaw import AudioUtilities
            ep = _endpoint(AudioUtilities.GetMicrophone())
            mudo = not ep.GetMute()
            ep.SetMute(mudo, None)
            return mudo
        except Exception as e:
            _falhou(f"{tr('Mutar mic')}: {e}")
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
            _falhou(tr("Falta o pacote pulsectl (pip install pulsectl)."))
        except Exception as e:  # conexão caiu (PipeWire reiniciou): reconecta na próxima
            _pa = None
            _falhou(f"{tr(rotulo)}: {e}")

    def definir_volume(alvo, v):
        def f(pa):
            if alvo in ("master", "mic"):
                info = pa.server_info()
                if alvo == "master":  # mantém a proporção entre os canais: não desfaz o balanço
                    sink = pa.get_sink_by_name(info.default_sink_name)
                    vals = sink.volume.values
                    topo = max(vals)
                    sink.volume.values = [x / topo * v for x in vals] if topo > 0 else [v] * len(vals)
                    pa.volume_set(sink, sink.volume)
                else:
                    pa.volume_set_all_chans(pa.get_source_by_name(info.default_source_name), v)
                return
            nomes = nomes_do_grupo(alvo)
            for si in pa.sink_input_list():  # "foco" não tem API genérica no Wayland: não faz nada
                p = si.proplist
                nome = f"{p.get('application.process.binary', '')} {p.get('application.name', '')}".lower()
                if alvo != "foco" and any(n in nome for n in nomes):
                    pa.volume_set_all_chans(si, v)
        _com_pulse(f, tr("Volume ({alvo})", alvo=alvo))

    def balanco(v):
        """0 = só esquerda, 0,5 = centro, 1 = só direita, sem mudar o volume geral."""
        def f(pa):
            sink = pa.get_sink_by_name(pa.server_info().default_sink_name)
            base = max(sink.volume.values)
            lado = {"left": base * min(1, 2 * (1 - v)), "right": base * min(1, 2 * v)}
            sink.volume.values = [next((x for k, x in lado.items() if k in canal), base) for canal in sink.channel_list]
            pa.volume_set(sink, sink.volume)
        _com_pulse(f, tr("Balanço"))

    def trocar_dispositivo(saida):
        """Passa para a próxima saída (saida=True) ou microfone e leva junto o que está tocando/gravando.
        Devolve o nome do dispositivo novo, para o pop-up."""
        def f(pa):
            info = pa.server_info()
            if saida:
                lista, atual = pa.sink_list(), info.default_sink_name
            else:
                lista, atual = [s for s in pa.source_list() if not s.name.endswith(".monitor")], info.default_source_name
            # sem nada plugado em nenhuma entrada (ex.: P2 da placa-mãe vazio) o sistema recusa virar padrão
            lista = [d for d in lista if not d.port_list or any(p.available != "no" for p in d.port_list)]
            if len(lista) < 2:
                return lista[0].description if lista else None
            nomes = [d.name for d in lista]
            novo = lista[(nomes.index(atual) + 1) % len(lista) if atual in nomes else 0]
            pa.default_set(novo)
            for x in (pa.sink_input_list() if saida else pa.source_output_list()):
                try:
                    (pa.sink_input_move if saida else pa.source_output_move)(x.index, novo.index)
                except Exception:  # stream que não pode mudar (ex.: fixo pelo programa): segue para o próximo
                    pass
            return novo.description
        return _com_pulse(f, tr("Trocar saída") if saida else tr("Trocar microfone"))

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
        return _com_pulse(f, tr("Listar programas")) or []

    def mic_mudo():
        return _com_pulse(lambda pa: bool(pa.get_source_by_name(pa.server_info().default_source_name).mute),
                          tr("Ler microfone"))

    def alternar_mudo_mic():
        def f(pa):
            src = pa.get_source_by_name(pa.server_info().default_source_name)
            pa.mute(src, not src.mute)
            return not src.mute
        return _com_pulse(f, tr("Mutar mic"))


# ---------------- tela e mouse ----------------
# rolar(): passos > 0 é girar para a direita = rolar para baixo (vertical) ou para a direita (horizontal).
if WINDOWS:
    def rolar(eixo, passos):
        import ctypes
        vertical = eixo == "v"
        ctypes.windll.user32.mouse_event(0x0800 if vertical else 0x01000, 0, 0, (-passos if vertical else passos) * 120, 0)

    def _brilho(v):
        import ctypes
        from ctypes import wintypes

        class Fisico(ctypes.Structure):
            _fields_ = [("h", wintypes.HANDLE), ("desc", wintypes.WCHAR * 128)]
        u, dx = ctypes.windll.user32, ctypes.windll.dxva2
        monitores = []
        Callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                                      wintypes.LPARAM)
        cb = Callback(lambda h, *_: monitores.append(h) or True)
        u.EnumDisplayMonitors(None, None, cb, 0)
        ok = False
        for h in monitores:
            n = wintypes.DWORD()
            if not dx.GetNumberOfPhysicalMonitorsFromHMONITOR(h, ctypes.byref(n)) or not n.value:
                continue
            fisicos = (Fisico * n.value)()
            if dx.GetPhysicalMonitorsFromHMONITOR(h, n, fisicos):
                for m in fisicos:
                    ok |= bool(dx.SetMonitorBrightness(m.h, round(v * 100)))
                dx.DestroyPhysicalMonitors(n, fisicos)
        # shortcut: tela de notebook usa WMI (WmiMonitorBrightnessMethods), não DDC; adicionar se alguém pedir
        if not ok:
            raise RuntimeError(tr("nenhum monitor aceitou (ligue o DDC/CI no menu do monitor)"))

    def _mouse(v):
        import ctypes
        ctypes.windll.user32.SystemParametersInfoW(0x0071, 0, 1 + round(v * 19), 0x02)  # SPI_SETMOUSESPEED, 1–20
else:
    _ui_mouse = None

    def rolar(eixo, passos):
        global _ui_mouse
        try:
            from evdev import UInput, ecodes as e
            if _ui_mouse is None:  # um mouse virtual só com roda (e botões, para o libinput tratá-lo como mouse)
                _ui_mouse = UInput({e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL, e.REL_HWHEEL],
                                    e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE]}, name="EJDECK mouse virtual")
                time.sleep(0.3)
            if eixo == "v":
                _ui_mouse.write(e.EV_REL, e.REL_WHEEL, -passos)
            else:
                _ui_mouse.write(e.EV_REL, e.REL_HWHEEL, passos)
            _ui_mouse.syn()
        except ImportError:
            _falhou(tr("Falta o pacote evdev (pip install evdev)."))
        except OSError as e:
            _falhou(tr("Sem acesso ao /dev/uinput ({erro}). Instale a regra udev do EJ//DECK.", erro=e.strerror))

    _monitores = None

    def _brilho(v):
        global _monitores
        pct = str(round(v * 100))
        if shutil.which("ddcutil"):  # monitores externos pelo DDC/CI
            if _monitores is None:
                r = subprocess.run(["ddcutil", "detect", "--brief"], capture_output=True, text=True, timeout=30)
                _monitores = re.findall(r"^Display (\d+)", r.stdout, re.M)
            for d in _monitores:
                r = subprocess.run(["ddcutil", "--display", d, "--noverify", "setvcp", "10", pct],
                                   capture_output=True, text=True, timeout=10)
                if r.returncode:
                    raise RuntimeError(tr("monitor {d}: {erro}", d=d, erro=r.stderr.strip() or r.stdout.strip()))
            if _monitores:
                return
        if shutil.which("brightnessctl"):  # tela de notebook
            subprocess.run(["brightnessctl", "set", f"{pct}%"], capture_output=True, timeout=5, check=True)
            return
        raise RuntimeError(tr("instale o ddcutil (monitor externo) ou o brightnessctl (notebook)"))

    def _mouse(v):
        """Aceleração do ponteiro no KDE (-1 a 1) em todos os mouses e touchpads, pelo D-Bus do KWin."""
        base = ["busctl", "--user"]
        r = subprocess.run(base + ["call", "org.kde.KWin", "/org/kde/KWin/InputDevice",
                                   "org.kde.KWin.InputDeviceManager", "ListPointers"],
                           capture_output=True, text=True, timeout=5)
        if r.returncode:
            raise RuntimeError(tr("só funciona no KDE Plasma"))
        for dev in shlex.split(r.stdout)[2:]:  # saída: as 3 "event3" "event5" ...
            subprocess.run(base + ["set-property", "org.kde.KWin", f"/org/kde/KWin/InputDevice/{dev}",
                                   "org.kde.KWin.InputDevice", "pointerAcceleration", "d", f"{v * 2 - 1:.2f}"],
                           capture_output=True, timeout=5)


def brilho(v):
    _pedir(tr("Brilho"), _brilho, v)


def velocidade_mouse(v):
    _pedir(tr("Velocidade do mouse"), _mouse, v)


# ---------------- programas, comandos e início automático ----------------

def rodar_comando(cmd):
    """Roda um comando do usuário no shell (até 30 s). Devolve (ok, primeira linha da saída). Chame fora da UI."""
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30,
                           creationflags=subprocess.CREATE_NO_WINDOW if WINDOWS else 0)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
    saida = (r.stdout.strip() or r.stderr.strip()).splitlines()
    return r.returncode == 0, saida[0] if saida else ("ok" if r.returncode == 0 else tr("saiu com código {codigo}", codigo=r.returncode))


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
        _falhou(tr("Abrir '{caminho}': {erro}", caminho=caminho, erro=e))


def comando_do_app():
    if os.environ.get("APPIMAGE"):
        return [os.environ["APPIMAGE"]]
    if getattr(sys, "frozen", False):
        return [sys.executable]
    py = sys.executable.replace("python.exe", "pythonw.exe") if WINDOWS else sys.executable
    return [py, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejdeck.py")]


AUTOSTART_LINUX = os.path.expanduser("~/.config/autostart/ejdeck.desktop")
MENU_LINUX = os.path.expanduser("~/.local/share/applications/ejdeck.desktop")
ICONE_LINUX = os.path.expanduser("~/.local/share/icons/hicolor/512x512/apps/ejdeck.png")


CHAVE_CAMINHO = "X-EJDECK-Caminho="  # o AppImage para o qual o atalho foi escrito


def _exec_desktop(args):
    """Linha Exec de um .desktop: cada argumento entre aspas com " ` $ \\ escapados e, por cima, as barras dobradas
    (o .desktop tira uma camada de escape antes de ler as aspas). Caminho com espaço, $ ou \\ funciona."""
    return " ".join('"' + "".join("\\" + c if c in '"`$\\' else c for c in a) + '"' for a in args).replace("\\", "\\\\")


def _escrever_se_mudou(caminho, conteudo):
    """Só grava se mudou (texto ou bytes): reescrever o .desktop a cada abertura faria o KDE refazer o cache do menu."""
    dados = conteudo.encode("utf-8") if isinstance(conteudo, str) else conteudo
    try:
        with open(caminho, "rb") as f:
            if f.read() == dados:
                return
    except OSError:
        pass
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "wb") as f:
        f.write(dados)


def _linha_caminho():
    return CHAVE_CAMINHO + comando_do_app()[0].replace("\\", "\\\\") + "\n"


def atalho_e_meu(arquivo):
    """Ao abrir, o app só reescreve um atalho que é dele ou que aponta para um AppImage que sumiu (foi movido).
    Abrir outra cópia (uma baixada para testar, por exemplo) não toma o menu nem o início com o PC dela."""
    try:
        with open(arquivo, encoding="utf-8") as f:
            linha = next((l for l in f if l.startswith(CHAVE_CAMINHO)), None)
    except OSError:
        return True
    if linha is None:  # atalho de uma versão antiga, sem o caminho: atualiza
        return True
    alvo = linha[len(CHAVE_CAMINHO):].rstrip("\n").replace("\\\\", "\\")
    return alvo == comando_do_app()[0] or not os.path.exists(alvo)


def no_menu(ligar, icone):
    """AppImage: entrada no menu de aplicativos com a logo, apontando para o próprio arquivo. A atualização troca o
    AppImage no mesmo caminho, então a entrada continua valendo; se ele for movido, o app corrige ao abrir."""
    if not ligar:
        for c in (MENU_LINUX, ICONE_LINUX):
            if os.path.exists(c):
                os.remove(c)
        return
    with open(icone, "rb") as f:
        _escrever_se_mudou(ICONE_LINUX, f.read())
    _escrever_se_mudou(MENU_LINUX, "[Desktop Entry]\nType=Application\nName=EJ//DECK\n"
                       f"Comment={tr('Deck de controle: volume, atalhos, sons e mais')}\n"
                       # Icon com o caminho completo: o menu do Plasma guarda em cache que um ícone "ejdeck" recém-criado não existe
                       f"Exec={_exec_desktop(comando_do_app())}\nIcon={ICONE_LINUX}\n"
                       "Terminal=false\nStartupNotify=true\n"
                       "StartupWMClass=EJ//DECK\nCategories=Utility;\n" + _linha_caminho())


def iniciar_com_pc(ligar):
    if WINDOWS:  # no registro, aspas simples; o escape de .desktop dobraria as barras do caminho
        cmd = " ".join(f'"{c}"' for c in comando_do_app()) + " --bandeja"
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
        _escrever_se_mudou(AUTOSTART_LINUX, "[Desktop Entry]\nType=Application\nName=EJ//DECK\n"
                           f"Exec={_exec_desktop(comando_do_app())} --bandeja\nIcon=ejdeck\n"
                           "X-GNOME-Autostart-enabled=true\n" + _linha_caminho())
    elif os.path.exists(AUTOSTART_LINUX):
        os.remove(AUTOSTART_LINUX)
