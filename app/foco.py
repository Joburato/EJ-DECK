"""Avisa qual programa está em foco, para trocar de perfil sozinho.

Windows: lê o .exe da janela da frente a cada segundo.
KDE (Wayland ou X11): o Wayland não conta para um app qual janela está ativa, então um script do KWin
avisa o app por D-Bus a cada troca de janela. O script é carregado ao ligar e descarregado ao sair.
Outros ambientes Linux: não suportado (fica registrado em sistema.ERROS).
"""
import os

from PySide6.QtCore import ClassInfo, QObject, QTimer, Signal, Slot

import sistema
from i18n import tr
from deck import PROFILE_DIR, WINDOWS

SERVICO, INTERFACE, SCRIPT = "io.github.ejdeck", "io.github.ejdeck", "ejdeck-foco"
JS = '''function avisar(w) {{
    if (w) callDBus("{servico}", "/", "{interface}", "foco", String(w.resourceClass) + " " + String(w.resourceName));
}}
(workspace.windowActivated || workspace.clientActivated).connect(avisar);  // Plasma 6 || Plasma 5
avisar(workspace.activeWindow || workspace.activeClient);
'''


@ClassInfo({"D-Bus Interface": INTERFACE})
class _Receptor(QObject):
    """Objeto exportado no D-Bus: o script do KWin chama foco(nome)."""
    recebeu = Signal(str)

    @Slot(str)
    def foco(self, nome):
        self.recebeu.emit(nome)


class Foco(QObject):
    mudou = Signal(str)  # texto com o nome do programa/janela; o app procura nele os programas de cada perfil

    def __init__(self, servico=SERVICO, script=SCRIPT):  # nomes trocáveis só para o teste não mexer no app aberto
        super().__init__()
        self.servico, self.script = servico, script
        self.ligado = False
        self._ultimo = None
        self._registrado = False

    def ligar(self):
        if self.ligado:
            return
        self.ligado = True
        if WINDOWS:
            self._timer = QTimer(self, interval=1000, timeout=self._ler_windows)
            self._timer.start()
        else:
            self._ligar_kwin()

    def desligar(self):
        if not self.ligado:
            return
        self.ligado = False
        if WINDOWS:
            self._timer.stop()
        else:
            self._kwin().call("unloadScript", self.script)
        self._ultimo = None

    def _avisar(self, nome):
        if nome != self._ultimo:
            self._ultimo = nome
            self.mudou.emit(nome)

    # --- Windows ---
    def _ler_windows(self):
        import ctypes
        from ctypes import wintypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
        h = k.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return
        try:
            buf, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
            if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                self._avisar(os.path.basename(buf.value).lower().removesuffix(".exe"))
        finally:
            k.CloseHandle(h)

    # --- KDE ---
    def _kwin(self):
        from PySide6.QtDBus import QDBusConnection, QDBusInterface
        return QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", QDBusConnection.sessionBus())

    def _ligar_kwin(self):
        from PySide6.QtDBus import QDBusConnection, QDBusInterface
        bus = QDBusConnection.sessionBus()
        if not self._registrado:  # uma vez só: o caminho "/" continua registrado depois de desligar
            self._receptor = _Receptor()
            self._receptor.recebeu.connect(self._avisar)
            if not (bus.registerService(self.servico)
                    and bus.registerObject("/", self._receptor, QDBusConnection.ExportAllSlots)):
                sistema._falhou(tr("Perfil por programa: não deu para registrar o serviço no D-Bus."))
                return
            self._registrado = True
        os.makedirs(PROFILE_DIR, exist_ok=True)
        caminho = os.path.join(PROFILE_DIR, f"{self.script}.js")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(JS.format(servico=self.servico, interface=INTERFACE))
        kwin = self._kwin()
        kwin.call("unloadScript", self.script)  # sobra de uma execução que caiu
        r = kwin.call("loadScript", caminho, self.script)
        if r.errorMessage() or not r.arguments():
            sistema._falhou(tr("Perfil por programa só funciona no KDE Plasma (KWin) no Linux."))
            return
        script = QDBusInterface("org.kde.KWin", f"/Scripting/Script{r.arguments()[0]}", "org.kde.kwin.Script", bus)
        script.call("run")
