#!/usr/bin/env python3
"""EJ//DECK - app do PC (Windows e Linux). Dependências em requirements.txt; visual em design/handoff/DESIGN.md.

    python app/ejdeck.py            abre a janela
    python app/ejdeck.py --bandeja  começa escondido na bandeja (usado no início com o PC)
"""
import copy
import os
import sys
import threading

if sys.platform.startswith("linux") and os.environ.get("WAYLAND_DISPLAY") and "QT_QPA_PLATFORM" not in os.environ:
    os.environ["QT_QPA_PLATFORM"] = "xcb;wayland"  # o Wayland não deixa o app pôr o pop-up no canto da tela

from PySide6.QtCore import QEvent, QLockFile, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QActionGroup, QColor, QGuiApplication, QIcon, QKeySequence
from PySide6.QtWidgets import (QAbstractButton, QApplication, QButtonGroup, QFileDialog, QFrame, QGraphicsOpacityEffect,
                               QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu,
                               QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QStackedWidget, QSystemTrayIcon,
                               QVBoxLayout, QWidget)

import dados as D
import deck as dk
import sistema
import widgets as W
from widgets import T, com_icone, rotulo

ICONES_NOVA_ACAO = ["chat", "music", "game", "camera", "globe", "lock", "folder", "monitor", "mic", "play", "app", "keyboard"]
TIPOS = {"botao": [("atalho", "Atalho de teclado"), ("programa", "Abrir programa"), ("texto", "Digitar texto")],
         "pot": [("volume", "Volume de programa"), ("editor", "Atalho por giro")]}
SUBTITULO = ("Clique num pot ou botão para escolher a ação. MODE avança a camada, SHIFT + MODE volta, "
             "e SHIFT segurado trava os pots.")


def foto(d):
    """Cópia do estado do deck para atravessar da thread da serial para a da interface."""
    return {"info": dict(d.info) if d.info else None, "pots": list(d.pots), "btns": list(d.btns),
            "apertados": list(d.apertados), "camada": d.camadas.camada, "shift": d.camadas.shift}


def descricao(a):
    v = a["valor"]
    return {"atalho": lambda: f"Atalho · {v}", "programa": lambda: f"Programa · {os.path.basename(v)}",
            "texto": lambda: f"Texto · {v[:30]}", "volume": lambda: f"Volume · {v}",
            "editor": lambda: f"Giro · → {v[0]}   ← {v[1]}", "sistema": lambda: "Mutar/desmutar o microfone"}[a["tipo"]]()


def limpar(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            limpar(item.layout())


def caixa_icone(nome, ativo, lado=44, tam=22):
    l = QLabel()
    l.setFixedSize(lado, lado)
    l.setAlignment(Qt.AlignCenter)
    l.setPixmap(W.pixmap(nome, T["accent"] if ativo else T["text2"], tam))
    l.setStyleSheet(f"background: {T['accentSoft'] if ativo else T['card2']}; border-radius: {lado // 4}px;")
    return l


def botao(texto, primario=False, icone=None, cor="text"):
    b = QPushButton(texto)
    b.setCursor(Qt.PointingHandCursor)
    if primario:
        b.setProperty("k", "primario")
    if icone:
        com_icone(b, icone, cor)
    return b


def botao_icone(nome, dica, tam=18):
    b = com_icone(QPushButton(), nome, "text2", tam)
    b.setProperty("k", "icone")
    b.setToolTip(dica)
    b.setCursor(Qt.PointingHandCursor)
    return b


def cabecalho(titulo, sub, direita=None):
    h = QHBoxLayout()
    col = QVBoxLayout()
    col.setSpacing(6)
    t, s = rotulo(titulo, "titulo"), rotulo(sub, "sub")
    s.setWordWrap(True)
    col.addWidget(t)
    col.addWidget(s)
    h.addLayout(col, 1)
    if direita:
        h.addWidget(direita, 0, Qt.AlignTop)
    return h, t, s


def rolagem(conteudo):
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setWidget(conteudo)
    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return sc


class CapturaTeclas(QLineEdit):
    """Grava a combinação apertada no formato do pacote keyboard ('ctrl+shift+m'). Backspace sozinho limpa."""
    NOMES = {Qt.Key_Return: "enter", Qt.Key_Enter: "enter", Qt.Key_Escape: "esc", Qt.Key_Space: "space",
             Qt.Key_Tab: "tab", Qt.Key_Backtab: "tab", Qt.Key_Delete: "delete", Qt.Key_PageUp: "page up",
             Qt.Key_PageDown: "page down", Qt.Key_Up: "up", Qt.Key_Down: "down", Qt.Key_Left: "left",
             Qt.Key_Right: "right", Qt.Key_Home: "home", Qt.Key_End: "end", Qt.Key_Insert: "insert",
             Qt.Key_Print: "print screen", Qt.Key_MediaPlay: "play/pause media",
             Qt.Key_MediaTogglePlayPause: "play/pause media", Qt.Key_MediaNext: "next track",
             Qt.Key_MediaPrevious: "previous track", Qt.Key_VolumeMute: "volume mute", Qt.Key_Backspace: "backspace"}
    MODS = ((Qt.ControlModifier, "ctrl"), (Qt.ShiftModifier, "shift"), (Qt.AltModifier, "alt"), (Qt.MetaModifier, "windows"))

    def __init__(self, texto=""):
        super().__init__(texto)
        self.setReadOnly(True)
        self.setPlaceholderText("Clique aqui e aperte a combinação")

    def event(self, e):
        if e.type() == QEvent.KeyPress and e.key() in (Qt.Key_Tab, Qt.Key_Backtab):
            self.keyPressEvent(e)  # sem isto o Tab só troca o foco
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_AltGr, Qt.Key_Super_L, Qt.Key_Super_R):
            return
        mods = [n for f, n in self.MODS if e.modifiers() & f]
        if k == Qt.Key_Backspace and not mods:
            self.clear()
            return
        if Qt.Key_F1 <= k <= Qt.Key_F35:
            nome = f"f{k - Qt.Key_F1 + 1}"
        else:
            nome = self.NOMES.get(k) or QKeySequence(k).toString().lower()
        if nome and not dk.WINDOWS and e.nativeScanCode() > 8:
            try:
                if sistema._codigo(nome) is None:
                    nome = f"#{e.nativeScanCode() - 8}"  # no XWayland o scancode - 8 é o código evdev
            except ImportError:
                pass
        if nome:
            self.setText("+".join(mods + [nome]))


class BotaoIcone(QAbstractButton):
    """Escolha de ícone 32×32 no modal Nova ação."""

    def __init__(self, nome):
        super().__init__()
        self.nome = nome
        self.setCheckable(True)
        self.setFixedSize(32, 32)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QPainter, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sel = self.isChecked()
        p.setPen(QPen(QColor(T["accent"] if sel else T["line"]), 1.5 if sel else 1))
        p.setBrush(QColor(T["accentSoft"] if sel else T["card"]))
        p.drawRoundedRect(QRectF(0.75, 0.75, 30.5, 30.5), 8, 8)
        W.desenhar_icone(p, self.nome, T["accent"] if sel else T["text2"], 16, 16, 20)


def cartao_popup(titulo, desc, ligado):
    f = QFrame()
    f.setProperty("k", "cartao")
    h = QHBoxLayout(f)
    h.setContentsMargins(14, 12, 16, 12)
    sino = QLabel()
    sino.setPixmap(W.pixmap("bell", T["accent"], 22))
    h.addWidget(sino, 0, Qt.AlignTop)
    col = QVBoxLayout()
    col.setSpacing(2)
    col.addWidget(rotulo(titulo, "item"))
    col.addWidget(rotulo(desc, "sub2"))
    h.addLayout(col, 1)
    tg = W.Toggle(ligado)
    h.addWidget(tg)
    return f, tg


# ======================= janela =======================

class Ponte(QObject):
    evento = Signal(str, object)
    firmware = Signal(bool, str)


class Janela(QMainWindow):
    def __init__(self, dados):
        super().__init__()
        self.dados, self.cfg = dados, dados["config"]
        self.modelo = self.cfg["ultimoModelo"]
        self.perfil = D.perfil_ativo(dados, self.modelo)
        self.info = None
        self.camada_hw = self.vista = 0
        self.ultimos = []
        self.selecao = None
        self.gravando = False
        self.popup = W.PopupAcao()
        self.setWindowTitle("EJ//DECK")
        self.setMinimumSize(1080, 680)
        self.resize(1080, 680)

        raiz = QFrame(objectName="raiz")
        h = QHBoxLayout(raiz)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._lateral())
        self.paginas = QStackedWidget()
        self.pg_deck, self.pg_perfis = PaginaDeck(self), PaginaPerfis(self)
        self.pg_acoes, self.pg_config = PaginaAcoes(self), PaginaConfig(self)
        for pg in (self.pg_deck, self.pg_perfis, self.pg_acoes, self.pg_config):
            self.paginas.addWidget(pg)
        h.addWidget(self.paginas, 1)
        self.setCentralWidget(raiz)

        self.ponte = Ponte()
        self.ponte.evento.connect(self.ao_evento)
        self.ponte.firmware.connect(self.fim_firmware)
        self._bandeja()
        QGuiApplication.styleHints().colorSchemeChanged.connect(
            lambda _: self.cfg["tema"] == "sistema" and self.aplicar_tema())
        QTimer(self, interval=2000, timeout=self.atualizar_status).start()  # mostra erro de permissão da porta
        self.atualizar_tudo()
        self.deck = dk.Deck(lambda ev, d: self.ponte.evento.emit(ev, foto(d)))

    # ---------- lateral ----------
    def _lateral(self):
        f = QFrame(objectName="lateral")
        f.setFixedWidth(220)
        v = QVBoxLayout(f)
        v.setContentsMargins(12, 20, 12, 16)
        v.setSpacing(0)
        logo = QHBoxLayout()
        logo.setContentsMargins(8, 0, 0, 0)
        ej = rotulo("EJ", "logo")
        ej.setFixedSize(36, 36)
        ej.setAlignment(Qt.AlignCenter)
        logo.addWidget(ej)
        logo.addSpacing(10)
        logo.addWidget(rotulo("EJ//DECK", "marca"))
        logo.addStretch()
        v.addLayout(logo)

        v.addSpacing(26)
        v.addWidget(self._secao("PERFIL"))
        self.bt_perfil = com_icone(QPushButton(), "folder", "accent", 20)
        self.bt_perfil.setProperty("k", "seletor")
        self.bt_perfil.setFixedWidth(180)
        self.bt_perfil.setCursor(Qt.PointingHandCursor)
        menu = QMenu(self.bt_perfil)
        menu.aboutToShow.connect(lambda: self._menu_perfis(menu))
        self.bt_perfil.setMenu(menu)
        v.addWidget(self.bt_perfil, 0, Qt.AlignHCenter)

        v.addSpacing(20)
        v.addWidget(self._secao("CAMADAS"))
        self.grupo_camadas = QButtonGroup(self)
        self.linhas_camada = []
        for i in range(D.N_CAMADAS):
            l = W.LinhaCamada(i)
            l.setToolTip("Clique para ver e editar esta camada (o deck não muda)")
            self.grupo_camadas.addButton(l, i)
            self.linhas_camada.append(l)
            v.addWidget(l, 0, Qt.AlignHCenter)
            v.addSpacing(4)
        self.grupo_camadas.idClicked.connect(self.ver_camada)

        v.addSpacing(18)
        self.grupo_nav = QButtonGroup(self)
        for i, (nome, ic) in enumerate((("Deck", "deck"), ("Perfis", "layers"), ("Ações", "keyboard"),
                                        ("Configurações", "gear"))):
            b = com_icone(QPushButton("  " + nome), ic, "text2", 20)
            b.setProperty("k", "nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.grupo_nav.addButton(b, i)
            v.addWidget(b)
            v.addSpacing(4)
        self.grupo_nav.button(0).setChecked(True)
        self.grupo_nav.idClicked.connect(self.ir_para)

        v.addStretch()
        st = QFrame()
        st.setProperty("k", "status")
        hs = QHBoxLayout(st)
        hs.setContentsMargins(14, 10, 10, 10)
        self.led_status = QLabel()
        self.led_status.setFixedSize(10, 10)
        hs.addWidget(self.led_status, 0, Qt.AlignTop | Qt.AlignLeft)
        hs.addSpacing(6)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.st_titulo, self.st_sub = rotulo("", "item"), rotulo("", "sub2")
        self.st_sub.setWordWrap(True)
        col.addWidget(self.st_titulo)
        col.addWidget(self.st_sub)
        hs.addLayout(col, 1)
        v.addWidget(st)
        return f

    def _secao(self, texto):
        l = rotulo(texto, "secao")
        l.setContentsMargins(8, 0, 0, 6)
        return l

    def _menu_perfis(self, menu):
        menu.clear()
        grupo = QActionGroup(menu)
        for nome in D.perfis_do_modelo(self.dados, self.modelo):
            a = menu.addAction(nome, lambda n=nome: self.trocar_perfil(n))
            a.setCheckable(True)
            a.setChecked(nome == self.perfil)
            grupo.addAction(a)
        menu.addSeparator()
        menu.addAction("Gerenciar perfis…", lambda: (self.mostrar(), self.ir_para(1)))  # vale também na bandeja

    # ---------- navegação e atualização ----------
    def ir_para(self, i):
        self.grupo_nav.button(i).setChecked(True)
        self.paginas.setCurrentIndex(i)
        self.paginas.currentWidget().atualizar()

    def ver_camada(self, i):
        self.vista = i
        self.atualizar_tudo([self.pg_deck])

    def aplicar_tema(self):
        W.aplicar_tema(self.cfg)
        self.atualizar_tudo()

    def atualizar_tudo(self, paginas=None):
        """Lateral + as páginas pedidas (todas por padrão). Trocar de camada só redesenha o Deck, para não
        recriar campos que a pessoa está digitando nas outras páginas."""
        self.bt_perfil.setText("  " + self.bt_perfil.fontMetrics().elidedText(self.perfil, Qt.ElideRight, 110))
        self.bt_perfil.setToolTip(self.perfil)
        for l in self.linhas_camada:
            l.setChecked(l.indice == self.vista)
            l.ativa_no_deck = self.info is not None and l.indice == self.camada_hw
            l.update()
        self.atualizar_status()
        for pg in paginas or (self.pg_deck, self.pg_perfis, self.pg_acoes, self.pg_config):
            pg.atualizar()

    def atualizar_status(self):
        i = self.info
        cor = T["ok"] if i else "#55555F"
        self.led_status.setStyleSheet(f"background: {cor}; border-radius: 5px;")
        if i:
            self.st_titulo.setText(f"{dk.MODELOS.get(i['modelo'], i['modelo'])} conectado")
            n = dk.NUM_MODELO.get(i["modelo"], "?")
            self.st_sub.setText(f"Modelo {n} · firmware v{i['versao']} · {os.path.basename(i['porta'])}")
        else:
            self.st_titulo.setText("Nenhum deck conectado")
            self.st_sub.setText(self.deck.erro if hasattr(self, "deck") and self.deck.erro else "Procurando…")

    def salvar(self):
        D.salvar(self.dados)

    def trocar_perfil(self, nome):
        self.cfg["perfilAtivo"][self.modelo] = nome
        self.perfil = nome
        self.ultimos = []
        self.salvar()
        self.atualizar_tudo()

    # ---------- deck ----------
    def ao_evento(self, ev, snap):
        if ev == "conectado":
            self.info = snap["info"]
            if self.info["modelo"] != self.modelo:
                self.modelo = self.cfg["ultimoModelo"] = self.info["modelo"]
            self.perfil = D.perfil_ativo(self.dados, self.modelo)
            self.salvar()
            self.camada_hw = self.vista = 0
            self.ultimos = []
            self.atualizar_tudo()
        elif ev == "desconectado":
            self.info = None
            self.atualizar_tudo([self.pg_deck, self.pg_config])
        elif self.info:
            self.estado(snap)

    def estado(self, s):
        cam = s["camada"]
        if cam != self.camada_hw:
            self.camada_hw = self.vista = cam
            self.ultimos = []
            self.atualizar_tudo([self.pg_deck])
            if self.cfg["permitirNotificacoes"] and self.cfg["notificarCamada"]:
                leds = "".join("●" if cam >> b & 1 else "○" for b in range(2))
                self.popup.mostrar(f"Camada {cam + 1}", "layers", f"{self.perfil} · LEDs {leds}")
        for i in s["apertados"]:
            a, pop = D.vinculo(self.dados, self.perfil, cam, "botoes", i)
            if a:
                self.executar(a)
                if pop:
                    self.notificar(a, f"Botão {i + 1} · Camada {cam + 1}")
        if len(self.ultimos) != len(s["pots"]):
            self.ultimos = list(s["pots"])  # primeira leitura da camada: só guarda a posição
        for i, v in enumerate(s["pots"]):
            antes = self.ultimos[i]
            if abs(v - antes) < dk.LIMIAR:
                continue
            self.ultimos[i] = v
            if s["shift"] or self.deck.calibrando:
                continue  # SHIFT segurado (embreagem) ou calibrando: o pot se move sem agir
            a, pop = D.vinculo(self.dados, self.perfil, cam, "pots", i)
            if not a:
                continue
            if a["tipo"] == "volume":
                sistema.definir_volume(a["valor"], v)
            elif a["tipo"] == "editor":
                tecla = a["valor"][0 if v > antes else 1]
                for _ in range(max(1, round(abs(v - antes) * 1000) // 50)):
                    sistema.pressionar(tecla)
            if pop:
                self.notificar(a, f"Pot {i + 1} · {round(v * 100)}%", v)
        self.pg_deck.ao_vivo(s)

    def executar(self, a):
        t, v = a["tipo"], a["valor"]
        if t == "atalho":
            sistema.pressionar(v)
        elif t == "programa":
            sistema.abrir(v)
        elif t == "texto":  # pela área de transferência: acentos e layout ABNT2 saem certos
            QGuiApplication.clipboard().setText(v)
            QTimer.singleShot(60, lambda: sistema.pressionar("ctrl+v"))
        elif t == "sistema" and v == "mutar-mic":
            sistema.alternar_mudo_mic()

    def notificar(self, a, sub, valor=None):
        if self.cfg["permitirNotificacoes"]:
            self.popup.mostrar(a["nome"], a["icone"], sub, valor)

    # ---------- gaveta e modal ----------
    def abrir_gaveta(self, alvo, i):
        self.selecao = (alvo, i)
        self.pg_deck.atualizar()
        self.gaveta = W.Sobreposicao(self.centralWidget(), GavetaAcao(self, alvo, i))
        self.gaveta.fechou.connect(self._gaveta_fechou)

    def _gaveta_fechou(self):
        self.selecao = None
        self.pg_deck.atualizar()

    def nova_acao(self, alvo=None, acao=None, ao_criar=None):
        W.Sobreposicao(self.centralWidget(), NovaAcao(self, alvo, acao, ao_criar), gaveta=False)

    # ---------- calibração e firmware ----------
    def calibrar(self):
        if not self.info:
            QMessageBox.information(self, "Calibrar pots", "Conecte o deck para calibrar.")
            return
        self.deck.iniciar_calibracao()
        m = QMessageBox(self)
        m.setWindowTitle("Calibrar pots")
        m.setText("Gire cada pot até o fim para um lado e depois para o outro.\nQuando terminar, clique em Concluir.")
        ok = m.addButton("Concluir", QMessageBox.AcceptRole)
        m.addButton("Cancelar", QMessageBox.RejectRole)
        m.exec()
        if m.clickedButton() is not ok:
            self.deck.cancelar_calibracao()
            return
        parados = self.deck.concluir_calibracao()
        if parados is None:
            QMessageBox.warning(self, "Calibrar pots", "O deck desconectou durante a calibração. Tente de novo.")
        elif parados:
            lista = ", ".join(str(i + 1) for i in parados)
            QMessageBox.warning(self, "Calibrar pots", f"Calibração salva, mas os pots {lista} quase não se moveram.\n"
                                "Eles ficam na faixa padrão. Confira a solda desses pots.")
        else:
            QMessageBox.information(self, "Calibrar pots", "Calibração salva para este aparelho.")

    def gravar_firmware(self):
        if self.info:
            porta, modelo = self.info["porta"], self.info["modelo"]
        else:  # deck sem firmware válido (gravação interrompida, Nano novo): escolhe porta e modelo à mão
            portas = {f"{p.device} — {p.description}": p.device for p in dk.portas_candidatas()}
            if not portas:
                QMessageBox.information(self, "Gravar firmware", "Nenhum Arduino Nano encontrado. Conecte o deck pelo USB.")
                return
            escolha, ok = QInputDialog.getItem(self, "Gravar firmware", "O deck não respondeu. Em qual porta ele está?",
                                               list(portas), 0, False)
            if not ok:
                return
            modelos = {f"{nome} (modelo {dk.NUM_MODELO[m]})": m for m, nome in dk.MODELOS.items()}
            qual, ok = QInputDialog.getItem(self, "Gravar firmware", "Qual é o modelo do deck?", list(modelos), 0, False)
            if not ok:
                return
            porta, modelo = portas[escolha], modelos[qual]
        hexp = dk.hex_do_modelo(modelo) or QFileDialog.getOpenFileName(
            self, "Escolha o firmware (.hex)", "", "Firmware (*.hex)")[0]
        if not hexp:
            return
        if QMessageBox.question(self, "Gravar firmware",
                                f"Gravar {os.path.basename(hexp)} no {dk.MODELOS.get(modelo, modelo)} em {porta}?\n"
                                "O deck fica desconectado por alguns segundos.") != QMessageBox.Yes:
            return
        self.gravando = True
        self.pg_config.atualizar()
        threading.Thread(target=lambda: self.ponte.firmware.emit(*self.deck.gravar_firmware(hexp, porta)),
                         daemon=True).start()

    def fim_firmware(self, ok, saida):
        self.gravando = False
        self.pg_config.atualizar()
        m = QMessageBox(QMessageBox.Information if ok else QMessageBox.Warning, "Gravar firmware",
                        "Firmware gravado. O deck vai reconectar sozinho." if ok else "A gravação falhou.", parent=self)
        m.setDetailedText(saida[-3000:])
        m.exec()

    # ---------- bandeja ----------
    def _bandeja(self):
        self.tray = QSystemTrayIcon(QApplication.windowIcon(), self)
        self.tray.setToolTip("EJ//DECK")
        menu = QMenu()
        menu.addAction("Abrir", self.mostrar)
        perfis = menu.addMenu("Perfis")
        perfis.aboutToShow.connect(lambda: self._menu_perfis(perfis))
        menu.addSeparator()
        menu.addAction("Sair", self.sair)
        self._menu_bandeja = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda r: r == QSystemTrayIcon.Trigger and self.mostrar())
        self.tray.show()

    def mostrar(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        if self.cfg["fecharParaBandeja"] and QSystemTrayIcon.isSystemTrayAvailable():
            e.ignore()
            self.hide()
        else:
            self.sair()

    def sair(self):
        self.deck.parar()
        self.tray.hide()
        QApplication.quit()


# ======================= páginas =======================

class Pagina(QFrame):
    def __init__(self, j):
        super().__init__(objectName="pagina")
        self.j = j
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(30, 28, 30, 20)
        self.v.setSpacing(0)


class PaginaDeck(Pagina):
    def __init__(self, j):
        super().__init__(j)
        cal = botao(" Calibrar", icone="dial")
        cal.clicked.connect(j.calibrar)
        h, self.titulo, self.sub = cabecalho("", "", cal)
        self.v.addLayout(h)
        self.v.addSpacing(22)
        self.area = QWidget()
        self.grade = QGridLayout(self.area)
        self.grade.setContentsMargins(0, 0, 0, 0)
        self.aviso = rotulo("Conecte o EJ//DECK", "aviso")
        self.v.addWidget(self.area, 0, Qt.AlignLeft | Qt.AlignTop)
        self.v.addStretch()
        self.modelo = self.corpo = None

    def montar(self, modelo):
        if self.corpo:
            self.corpo.deleteLater()
        self.modelo = modelo
        n_pots, n_btns = D.LIMITES.get(modelo, (6, 6))
        c = self.corpo = W.CorpoDeck()
        self.pots = [W.Pot() for _ in range(n_pots)]
        lauradeck = modelo == "4P9B"
        self.btns = [W.BotaoDeck(72 if lauradeck else 88) for _ in range(n_btns)]
        for i, p in enumerate(self.pots):
            p.clicked.connect(lambda _=False, i=i: self.j.abrir_gaveta("pots", i))
        for i, b in enumerate(self.btns):
            b.clicked.connect(lambda _=False, i=i: self.j.abrir_gaveta("botoes", i))
        v = QVBoxLayout(c)
        v.setContentsMargins(30, 66, 30, 24)
        if lauradeck:  # grade 3×3 de botões à esquerda, pots 2×2 à direita
            h = QHBoxLayout()
            gb, gp = QGridLayout(), QGridLayout()
            gb.setSpacing(4)
            for i, b in enumerate(self.btns):
                gb.addWidget(b, i // 3, i % 3)
            for i, p in enumerate(self.pots):
                gp.addWidget(p, i // 2, i % 2)
            h.addStretch()
            h.addLayout(gb)
            h.addStretch(2)
            h.addLayout(gp)
            h.addStretch()
            v.addLayout(h)
        else:  # fileira de pots em cima, botões embaixo
            for linha in (self.pots, self.btns):
                h = QHBoxLayout()
                for w in linha:
                    h.addWidget(w)
                v.addLayout(h)
                v.addSpacing(8)
        v.addStretch()
        rodape = QHBoxLayout()
        nome = dk.MODELOS.get(modelo, modelo)
        resumo = QLabel(f"{nome} · {n_pots} pots · {n_btns} botões · MODE · SHIFT")
        resumo.setStyleSheet("color: #6E6E78; font-size: 13px; font-weight: 600;")
        rodape.addWidget(resumo)
        rodape.addStretch()
        self.pilulas = [W.Pilula("MODE"), W.Pilula("SHIFT")]
        for p in self.pilulas:
            rodape.addWidget(p)
            rodape.addSpacing(6)
        v.addLayout(rodape)
        self.grade.addWidget(c, 0, 0)
        self.grade.addWidget(self.aviso, 0, 0, Qt.AlignCenter)
        self.aviso.raise_()

    def atualizar(self):
        j = self.j
        if self.modelo != j.modelo:
            self.montar(j.modelo)
        self.titulo.setText(f"Camada {j.vista + 1}")
        v1 = j.info and j.info["versao"] == 1
        self.sub.setText(SUBTITULO + (" Atualize o firmware para ver a camada nos LEDs." if v1 else ""))
        for alvo, lista in (("pots", self.pots), ("botoes", self.btns)):
            for i, w in enumerate(lista):
                a, _ = D.vinculo(j.dados, j.perfil, j.vista, alvo, i)
                w.selecionado = j.selecao == (alvo, i)
                w.definir(nome=a["nome"] if a else "Livre", ic=a["icone"] if a else None)
        efeito = None
        if not j.info:
            efeito = QGraphicsOpacityEffect(self.corpo)
            efeito.setOpacity(0.4)
        self.corpo.setGraphicsEffect(efeito)
        self.aviso.setVisible(not j.info)
        if not j.info:
            self.corpo.leds = [False] * 3
            for p in self.pilulas:
                p.definir(False)

    def ao_vivo(self, s):
        for p, v in zip(self.pots, s["pots"]):
            if abs(p.valor - v) > 0.002:
                p.definir(valor=v)
        macros = s["btns"][:-2]
        for b, ap in zip(self.btns, macros):
            if b.apertado != ap:
                b.definir(apertado=ap)
        if len(s["btns"]) >= 2:
            self.pilulas[0].definir(s["btns"][-2])
            self.pilulas[1].definir(s["btns"][-1])
        c = s["camada"]
        leds = [bool(c & 1), bool(c & 2), s["shift"]]
        if leds != self.corpo.leds:
            self.corpo.leds = leds
            self.corpo.update()


class PaginaPerfis(Pagina):
    def __init__(self, j):
        super().__init__(j)
        novo = botao("+ Novo perfil", primario=True)
        novo.clicked.connect(self.novo)
        h, *_ = cabecalho("Perfis", "Cada perfil guarda 4 camadas, trocadas pelo MODE do deck.", novo)
        self.v.addLayout(h)
        self.v.addSpacing(22)
        conteudo = QWidget()
        self.grade = QGridLayout(conteudo)
        self.grade.setContentsMargins(0, 0, 8, 0)
        self.grade.setSpacing(16)
        self.grade.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.v.addWidget(rolagem(conteudo), 1)
        self.renomeando = None

    def atualizar(self):
        limpar(self.grade)
        for k, nome in enumerate(D.perfis_do_modelo(self.j.dados, self.j.modelo)):
            self.grade.addWidget(self.cartao(nome), k // 2, k % 2)

    def cartao(self, nome):
        j, p = self.j, self.j.dados["perfis"][nome]
        ativo = nome == j.perfil
        f = QFrame()
        f.setProperty("k", "ativo" if ativo else "cartao")
        f.setFixedSize(390, 186)
        v = QVBoxLayout(f)
        v.setContentsMargins(20, 18, 16, 12)
        topo = QHBoxLayout()
        topo.addWidget(caixa_icone("folder", ativo))
        topo.addSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(2)
        if self.renomeando == nome:
            campo = QLineEdit(nome)
            campo.setStyleSheet(f"border: 1px solid {T['accent']};")
            campo.returnPressed.connect(lambda: self.renomear(nome, campo.text()))
            col.addWidget(campo)
            QTimer.singleShot(0, campo.setFocus)
        else:
            col.addWidget(rotulo(nome, "tcartao"))
            ed = p.get("editado", "")
            col.addWidget(rotulo("Editado hoje" if ed == D.hoje() else f"Editado {'/'.join(reversed(ed.split('-')))}", "sub2"))
        topo.addLayout(col, 1)
        if ativo:
            topo.addWidget(rotulo("Ativo", "badge"), 0, Qt.AlignTop)
        elif self.renomeando != nome:
            usar = botao("Usar")
            usar.clicked.connect(lambda: j.trocar_perfil(nome))
            topo.addWidget(usar, 0, Qt.AlignTop)
        v.addLayout(topo)
        v.addSpacing(12)
        chips = QHBoxLayout()
        chips.setSpacing(6)
        for c, cam in enumerate(p["camadas"]):
            n = sum(1 for x in cam["pots"] + cam["botoes"] if x)
            chip = rotulo(f"Camada {c + 1}", "chip" if n else "chipcinza")
            chip.setToolTip(f"{n} pots e botões configurados")
            chips.addWidget(chip)
        chips.addStretch()
        v.addLayout(chips)
        v.addStretch()
        rod = QHBoxLayout()
        rod.setSpacing(4)
        if self.renomeando == nome:
            rod.addStretch()
            canc, ok = botao("Cancelar"), botao("Salvar", primario=True)
            canc.clicked.connect(lambda: self._renomear_em(None))
            ok.clicked.connect(lambda: self.renomear(nome, campo.text()))
            rod.addWidget(canc)
            rod.addWidget(ok)
        else:
            for ic, dica, f_ in (("pencil", "Renomear", lambda: self._renomear_em(nome)),
                                 ("copy", "Duplicar", lambda: self.duplicar(nome)),
                                 ("trash", "Excluir" if not ativo else "O perfil ativo não pode ser excluído",
                                  lambda: self.excluir(nome))):
                b = botao_icone(ic, dica)
                b.clicked.connect(f_)
                b.setEnabled(not (ic == "trash" and ativo))
                rod.addWidget(b)
            rod.addStretch()
        v.addLayout(rod)
        return f

    def _renomear_em(self, nome):
        self.renomeando = nome
        self.atualizar()

    def _nome_valido(self, nome, atual=None):
        nome = nome.strip()
        if not nome:
            return None
        if nome != atual and nome in self.j.dados["perfis"]:
            QMessageBox.warning(self, "Perfis", f"Já existe um perfil chamado “{nome}”.")
            return None
        return nome

    def renomear(self, antigo, novo):
        novo = self._nome_valido(novo, antigo)
        if novo and novo != antigo:
            d = self.j.dados
            d["perfis"] = {(novo if k == antigo else k): v for k, v in d["perfis"].items()}
            for m, n in list(d["config"]["perfilAtivo"].items()):
                if n == antigo:
                    d["config"]["perfilAtivo"][m] = novo
            if self.j.perfil == antigo:
                self.j.perfil = novo
            self.j.salvar()
        self.renomeando = None
        self.j.atualizar_tudo()

    def novo(self):
        nome, ok = QInputDialog.getText(self, "Novo perfil", "Nome do perfil:")
        nome = ok and self._nome_valido(nome)
        if nome:
            D.novo_perfil(self.j.dados, nome, self.j.modelo)
            self.j.trocar_perfil(nome)

    def duplicar(self, nome):
        n, novo = 2, f"{nome} (cópia)"
        while novo in self.j.dados["perfis"]:
            novo, n = f"{nome} (cópia {n})", n + 1
        p = copy.deepcopy(self.j.dados["perfis"][nome])
        p["editado"] = D.hoje()
        self.j.dados["perfis"][novo] = p
        self.j.salvar()
        self.atualizar()

    def excluir(self, nome):
        if nome == self.j.perfil:
            return
        if QMessageBox.question(self, "Excluir perfil", f"Excluir o perfil “{nome}”? Isso não pode ser desfeito.") == QMessageBox.Yes:
            del self.j.dados["perfis"][nome]
            self.j.salvar()
            self.atualizar()


class PaginaAcoes(Pagina):
    def __init__(self, j):
        super().__init__(j)
        nova = botao("+ Nova ação", primario=True)
        nova.clicked.connect(lambda: j.nova_acao(ao_criar=lambda _: self.atualizar()))
        h, *_ = cabecalho("Ações", "As ações prontas e as que você criou. Escolha qual usar clicando num pot ou botão do Deck.", nova)
        self.v.addLayout(h)
        self.v.addSpacing(22)
        conteudo = QWidget()
        self.lista = QVBoxLayout(conteudo)
        self.lista.setContentsMargins(0, 0, 8, 0)
        self.lista.setSpacing(8)
        self.v.addWidget(rolagem(conteudo), 1)
        self.prontas = {a["id"] for a in D.acoes_prontas()}

    def atualizar(self):
        limpar(self.lista)
        acoes = sorted(self.j.dados["acoes"], key=lambda a: (a["id"] in self.prontas, a["alvo"], a["nome"].lower()))
        for a in acoes:
            f = QFrame()
            f.setProperty("k", "cartao")
            f.setFixedHeight(64)
            h = QHBoxLayout(f)
            h.setContentsMargins(12, 10, 12, 10)
            h.addWidget(caixa_icone(a["icone"], False, 40, 20))
            h.addSpacing(10)
            col = QVBoxLayout()
            col.setSpacing(1)
            col.addWidget(rotulo(a["nome"], "item"))
            col.addWidget(rotulo(descricao(a), "sub2"))
            h.addLayout(col, 1)
            h.addWidget(rotulo("Pot" if a["alvo"] == "pot" else "Botão", "chipcinza"))
            if a["id"] in self.prontas:
                h.addWidget(rotulo("Pronta", "chipcinza"))
            else:
                ed, ex = botao_icone("pencil", "Editar"), botao_icone("trash", "Excluir")
                ed.clicked.connect(lambda _=False, a=a: self.j.nova_acao(a["alvo"], a, lambda _: self.j.atualizar_tudo()))
                ex.clicked.connect(lambda _=False, a=a: self.excluir(a))
                h.addWidget(ed)
                h.addWidget(ex)
            self.lista.addWidget(f)
        self.lista.addStretch()

    def excluir(self, a):
        if QMessageBox.question(self, "Excluir ação", f"Excluir “{a['nome']}”? Os pots e botões que usam essa ação "
                                "ficam livres.") == QMessageBox.Yes:
            D.remover_acao(self.j.dados, a["id"])
            self.j.salvar()
            self.j.atualizar_tudo()


class PaginaConfig(Pagina):
    def __init__(self, j):
        super().__init__(j)
        h, *_ = cabecalho("Configurações", "Aparência, sistema e o deck conectado.")
        self.v.addLayout(h)
        self.v.addSpacing(20)
        conteudo = QWidget()
        self.col = QVBoxLayout(conteudo)
        self.col.setContentsMargins(0, 0, 8, 0)
        self.col.setSpacing(14)
        self.v.addWidget(rolagem(conteudo), 1)

    def cartao(self, titulo):
        f = QFrame()
        f.setProperty("k", "cartao")
        f.setMaximumWidth(800)
        v = QVBoxLayout(f)
        v.setContentsMargins(20, 18, 20, 20)
        v.setSpacing(10)
        v.addWidget(rotulo(titulo, "tcartao"))
        self.col.addWidget(f)
        return v

    def atualizar(self):
        limpar(self.col)
        j, cfg = self.j, self.j.cfg
        # --- aparência ---
        v = self.cartao("Aparência")
        v.addWidget(rotulo("TEMA", "secao"))
        temas = QHBoxLayout()
        for chave, nome, ic, cores in (("escuro", "Escuro", "moon", ("#1E1E1E", "#26262A")),
                                       ("claro", "Claro", "sun", ("#F5F5F7", "#FFFFFF")),
                                       ("sistema", "Sistema", "monitor", ("#1E1E1E", "#F5F5F7"))):
            c = W.CartaoTema(nome, ic, cores)
            c.setChecked(cfg["tema"] == chave)
            c.clicked.connect(lambda _=False, k=chave: self._mudar("tema", k))
            temas.addWidget(c)
        temas.addStretch()
        v.addLayout(temas)
        v.addSpacing(6)
        v.addWidget(rotulo("COR DE DESTAQUE", "secao"))
        cores = QHBoxLayout()
        cores.setSpacing(6)
        prontas = [c for _, c in W.CORES_PRONTAS]
        for nome, cor in W.CORES_PRONTAS:
            b = W.BolinhaCor(cor)
            b.setToolTip(nome)
            b.setChecked(cfg["destaque"].upper() == cor)
            b.clicked.connect(lambda _=False, c=cor: self._mudar("destaque", c))
            cores.addWidget(b)
        mais = W.BolinhaCor(None)
        mais.setToolTip("Cor personalizada")
        cores.addWidget(mais)
        cores.addStretch()
        amostra = QLabel()
        amostra.setFixedSize(22, 22)
        hexa = QLineEdit(cfg["destaque"] if cfg["destaque"].upper() not in prontas else "")
        hexa.setPlaceholderText("#RRGGBB")
        hexa.setFixedWidth(110)
        aplicar = botao("Aplicar")

        def pintar(t):
            ok = QColor.isValidColorName(t) and t.startswith("#") and len(t) == 7
            amostra.setStyleSheet(f"background: {t if ok else 'transparent'}; border: 1px solid {T['line']}; border-radius: 11px;")
            aplicar.setEnabled(ok)
        hexa.textChanged.connect(pintar)
        pintar(hexa.text())
        aplicar.clicked.connect(lambda: self._mudar("destaque", hexa.text().upper()))
        hexa.returnPressed.connect(aplicar.click)
        mais.clicked.connect(lambda: (mais.setChecked(False), hexa.setFocus()))
        cores.addWidget(amostra)
        cores.addWidget(hexa)
        cores.addWidget(aplicar)
        v.addLayout(cores)

        # --- sistema ---
        v = self.cartao("Sistema")
        for chave, ic, titulo, desc in (
                ("iniciarComPC", "power", "Iniciar com o PC", "Abre o EJ//DECK quando você entra no sistema"),
                ("fecharParaBandeja", "tray", "Fechar para a bandeja", "O X esconde a janela e o deck continua funcionando"),
                ("permitirNotificacoes", "bell", "Permitir notificações", "Liga os pop-ups das ações marcadas com notificação"),
                ("notificarCamada", "layers", "Avisar ao trocar de camada", "Mostra um pop-up com a camada nova quando você aperta MODE")):
            h = QHBoxLayout()
            h.addWidget(caixa_icone(ic, False, 40, 20))
            h.addSpacing(10)
            col = QVBoxLayout()
            col.setSpacing(1)
            col.addWidget(rotulo(titulo, "item"))
            col.addWidget(rotulo(desc, "sub2"))
            h.addLayout(col, 1)
            tg = W.Toggle(cfg[chave])
            tg.toggled.connect(lambda ligado, k=chave: self._mudar(k, ligado))
            h.addWidget(tg)
            v.addLayout(h)

        # --- dispositivo ---
        v = self.cartao("Dispositivo")
        i = j.info
        linhas = [("Modelo", f"{dk.MODELOS.get(i['modelo'], i['modelo'])} ({i['modelo']})" if i else "—"),
                  ("Firmware", f"v{i['versao']}" if i else "—"), ("Porta", i["porta"] if i else "—")]
        for rot, val in linhas:
            h = QHBoxLayout()
            r = rotulo(rot, "sub")
            r.setFixedWidth(90)
            h.addWidget(r)
            h.addWidget(rotulo(val, "item"), 1)
            v.addLayout(h)
        h = QHBoxLayout()
        cal = botao(" Calibrar pots", icone="dial")
        cal.clicked.connect(j.calibrar)
        fw = botao("Gravando…" if j.gravando else "Gravar firmware")
        fw.setEnabled(not j.gravando)
        fw.clicked.connect(j.gravar_firmware)
        h.addWidget(cal)
        h.addWidget(fw)
        if not dk.WINDOWS:
            perm = botao("Instalar permissões (Linux)")
            perm.setToolTip("Instala a regra udev que libera a porta do deck e o teclado virtual sem sudo")
            perm.clicked.connect(self.instalar_permissoes)
            h.addWidget(perm)
        h.addStretch()
        v.addLayout(h)
        if sistema.ERROS:
            v.addWidget(rotulo("PROBLEMAS", "secao"))
            for e in sistema.ERROS[-5:]:
                l = rotulo(e, "sub2")
                l.setWordWrap(True)
                v.addWidget(l)
        self.col.addStretch()

    def _mudar(self, chave, valor):
        cfg = self.j.cfg
        if chave == "iniciarComPC":
            try:
                sistema.iniciar_com_pc(valor)
            except OSError as e:
                QMessageBox.warning(self, "Iniciar com o PC", f"Não deu para mudar: {e}")
                valor = not valor
        cfg[chave] = valor
        self.j.salvar()
        if chave in ("tema", "destaque"):
            self.j.aplicar_tema()
        elif chave == "iniciarComPC":
            self.atualizar()

    def instalar_permissoes(self):
        regra = dk.get_resource_path(os.path.join("packaging", "linux", "60-ejdeck.rules"))
        import subprocess
        if QMessageBox.question(self, "Permissões", "Isto instala uma regra do sistema (pede sua senha) que libera a porta "
                                "do deck e o teclado virtual /dev/uinput para o seu usuário.\nCom o /dev/uinput, qualquer "
                                "programa seu pode simular teclado e mouse. Continuar?") != QMessageBox.Yes:
            return
        # o caminho vai como argumento ($1), nunca dentro do comando que roda como root
        r = subprocess.run(["pkexec", "sh", "-c", 'install -m0644 "$1" /etc/udev/rules.d/60-ejdeck.rules && '
                            "udevadm control --reload && udevadm trigger", "sh", regra], capture_output=True, text=True)
        if r.returncode == 0:
            QMessageBox.information(self, "Permissões", "Regra instalada. Desconecte e conecte o deck de novo.")
        else:
            QMessageBox.warning(self, "Permissões", f"Não instalou: {r.stderr.strip() or 'cancelado'}")


# ======================= gaveta de ação =======================

class GavetaAcao(QFrame):
    def __init__(self, j, alvo, i):
        super().__init__(objectName="gaveta")
        self.j, self.alvo, self.i = j, alvo, i
        self.tipo_alvo = "pot" if alvo == "pots" else "botao"
        self.perfil, self.vista = j.perfil, j.vista  # o MODE pode mudar a camada com a gaveta aberta
        self.abertos = sistema.programas_com_audio() if alvo == "pots" else []
        atual, popup = D.vinculo(j.dados, self.perfil, self.vista, alvo, i)
        self.sel = atual["id"] if atual else None
        self.aba = atual.get("aba", "Volume") if atual and alvo == "pots" else "Volume"
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 22)
        v.setSpacing(0)
        topo = QHBoxLayout()
        topo.addWidget(rotulo(f"{'Pot' if alvo == 'pots' else 'Botão'} {i + 1}", "titulo2"))
        topo.addStretch()
        fechar = com_icone(QPushButton(), "close", "text2", 18)
        fechar.setProperty("k", "fechar")
        fechar.clicked.connect(self.fechar)
        topo.addWidget(fechar)
        v.addLayout(topo)
        v.addSpacing(8)
        v.addWidget(rotulo(f"Camada {self.vista + 1}", "chip"), 0, Qt.AlignLeft)
        v.addSpacing(16)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar ação…")
        self.busca.addAction(W.icone("search", T["text3"], 18), QLineEdit.LeadingPosition)
        self.busca.textChanged.connect(self.montar)
        v.addWidget(self.busca)
        v.addSpacing(12)
        if alvo == "pots":
            abas = QHBoxLayout()
            abas.setSpacing(6)
            self.grupo_abas = QButtonGroup(self)
            for nome in ("Volume", "Edição", "Sistema"):
                b = QPushButton(nome)
                b.setProperty("k", "chip")
                b.setCheckable(True)
                b.setChecked(nome == self.aba)
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _=False, n=nome: self._aba(n))
                self.grupo_abas.addButton(b)
                abas.addWidget(b)
            abas.addStretch()
            v.addLayout(abas)
            v.addSpacing(12)
        v.addWidget(rotulo("AÇÕES", "secao"))
        v.addSpacing(8)
        conteudo = QWidget()
        self.grade = QGridLayout(conteudo)
        self.grade.setContentsMargins(0, 0, 4, 0)
        self.grade.setSpacing(8)
        self.grade.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        v.addWidget(rolagem(conteudo), 1)
        v.addSpacing(12)
        titulo = "Mostrar pop-up ao girar" if alvo == "pots" else "Mostrar pop-up ao usar"
        desc = "Mostra o valor enquanto o pot se move" if alvo == "pots" else "Aparece no canto da tela a cada clique"
        card, self.tg_popup = cartao_popup(titulo, desc, popup)
        v.addWidget(card)
        v.addSpacing(12)
        rod = QHBoxLayout()
        rod.addStretch()
        canc, salvar = botao("Cancelar"), botao("Salvar", primario=True)
        canc.setFixedWidth(110)
        salvar.setFixedWidth(110)
        canc.clicked.connect(self.fechar)
        salvar.clicked.connect(self.salvar)
        rod.addWidget(canc)
        rod.addWidget(salvar)
        v.addLayout(rod)
        self.montar()

    def _aba(self, nome):
        self.aba = nome
        self.montar()

    def visiveis(self):
        q = self.busca.text().strip().lower()
        for a in self.j.dados["acoes"]:
            if a["alvo"] != self.tipo_alvo or (a["id"] == "vol-foco" and not dk.WINDOWS):
                continue
            if q:
                if q in a["nome"].lower():
                    yield a
            elif self.alvo != "pots" or a.get("aba", "Volume") == self.aba:
                yield a
        if self.alvo == "pots" and (q or self.aba == "Volume"):  # programas abertos que ainda não têm ação
            ja = {a["valor"] for a in self.j.dados["acoes"] if a["tipo"] == "volume"}
            for nome in self.abertos:
                if nome not in ja and (not q or q in nome):
                    yield {"id": f"prog:{nome}", "nome": nome.capitalize(), "icone": "app", "popupPadrao": False}

    def montar(self):
        limpar(self.grade)
        for k, a in enumerate(self.visiveis()):
            c = W.CardAcao(a["nome"], a["icone"])
            c.setChecked(a["id"] == self.sel)
            c.clicked.connect(lambda _=False, a=a: self.escolher(a))
            self.grade.addWidget(c, k // 3, k % 3)
        k = self.grade.count()
        nova = W.CardAcao("Nova ação", "plus", nova=True)
        nova.clicked.connect(lambda: self.j.nova_acao(self.tipo_alvo, None, self.criada))
        self.grade.addWidget(nova, k // 3, k % 3)

    def escolher(self, a):
        novo = None if a["id"] == self.sel else a["id"]  # clicar de novo no marcado deixa livre
        if novo and not self.sel:
            self.tg_popup.setChecked(a.get("popupPadrao", False))
        self.sel = novo
        self.montar()

    def criada(self, aid):
        a = D.acao(self.j.dados, aid)
        self.sel = aid
        self.tg_popup.setChecked(a.get("popupPadrao", False))
        if self.alvo == "pots":
            self.aba = a.get("aba", "Volume")
            for b in self.grupo_abas.buttons():
                b.setChecked(b.text() == self.aba)
        self.busca.clear()
        self.montar()

    def salvar(self):
        j = self.j
        p = j.dados["perfis"].get(self.perfil)
        if not p or self.i >= len(p["camadas"][self.vista][self.alvo]):
            self.fechar()  # o perfil foi renomeado/trocado enquanto a gaveta estava aberta
            return
        if self.sel and self.sel.startswith("prog:"):  # programa aberto: vira uma ação de volume de verdade
            self.sel = D.acao_volume(j.dados, self.sel[5:])
        lista = p["camadas"][self.vista][self.alvo]
        lista[self.i] = {"acao": self.sel, "popup": self.tg_popup.isChecked()} if self.sel else None
        p["editado"] = D.hoje()
        j.salvar()
        self.fechar()
        j.atualizar_tudo()

    def fechar(self):
        self.parent().fechar()


# ======================= modal Nova ação =======================

class NovaAcao(QFrame):
    def __init__(self, j, alvo=None, acao=None, ao_criar=None):
        super().__init__(objectName="modal")
        self.j, self.acao, self.ao_criar = j, acao, ao_criar
        self.alvo = alvo or (acao and acao["alvo"]) or "botao"
        self.setFixedSize(520, 600)
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 24, 28, 24)
        v.setSpacing(0)
        topo = QHBoxLayout()
        topo.addWidget(rotulo("Editar ação" if acao else "Nova ação", "titulo2"))
        topo.addStretch()
        fechar = com_icone(QPushButton(), "close", "text2", 18)
        fechar.setProperty("k", "fechar")
        fechar.clicked.connect(self.fechar)
        topo.addWidget(fechar)
        v.addLayout(topo)
        v.addSpacing(14)
        if not alvo and not acao:
            v.addWidget(rotulo("PARA", "secao"))
            v.addSpacing(6)
            v.addLayout(self._chips([("botao", "Botão"), ("pot", "Pot")], self.alvo, self._mudar_alvo))
            v.addSpacing(12)
        v.addWidget(rotulo("NOME", "secao"))
        v.addSpacing(6)
        self.nome = QLineEdit(acao["nome"] if acao else "")
        self.nome.setPlaceholderText("Ex.: Mutar mic")
        v.addWidget(self.nome)
        v.addSpacing(14)
        v.addWidget(rotulo("ÍCONE", "secao"))
        v.addSpacing(6)
        icones = QHBoxLayout()
        icones.setSpacing(6)
        self.grupo_ic = QButtonGroup(self)
        escolhido = acao["icone"] if acao else ICONES_NOVA_ACAO[0]
        lista = ICONES_NOVA_ACAO + ([escolhido] if escolhido not in ICONES_NOVA_ACAO else [])
        for nome in lista[:13]:
            b = BotaoIcone(nome)
            b.setChecked(nome == escolhido)
            self.grupo_ic.addButton(b)
            icones.addWidget(b)
        icones.addStretch()
        v.addLayout(icones)
        v.addSpacing(14)
        v.addWidget(rotulo("O QUE FAZ", "secao"))
        v.addSpacing(6)
        self.area_tipo = QVBoxLayout()
        v.addLayout(self.area_tipo)
        v.addSpacing(10)
        self.campos = QStackedWidget()
        self.campos.setFixedHeight(110)
        v.addWidget(self.campos)
        v.addSpacing(6)
        self.erro = rotulo("", "sub2")
        self.erro.setStyleSheet("color: #EF4444;")
        v.addWidget(self.erro)
        v.addStretch()
        card, self.tg_popup = cartao_popup("Mostrar pop-up ao usar", "Valor inicial ao escolher esta ação",
                                           bool(acao and acao.get("popupPadrao")))
        v.addWidget(card)
        v.addSpacing(16)
        rod = QHBoxLayout()
        rod.addStretch()
        canc, ok = botao("Cancelar"), botao("Salvar" if acao else "Criar ação", primario=True)
        canc.clicked.connect(self.fechar)
        ok.clicked.connect(self.criar)
        rod.addWidget(canc)
        rod.addWidget(ok)
        v.addLayout(rod)
        self._montar_tipos(acao["tipo"] if acao else None)

    def _chips(self, opcoes, atual, ao_mudar):
        h = QHBoxLayout()
        h.setSpacing(6)
        grupo = QButtonGroup(self)
        for chave, nome in opcoes:
            b = QPushButton(nome)
            b.setProperty("k", "chip")
            b.setCheckable(True)
            b.setChecked(chave == atual)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, c=chave: ao_mudar(c))
            grupo.addButton(b)
            h.addWidget(b)
        h.addStretch()
        h.grupo = grupo  # mantém o grupo vivo
        return h

    def _mudar_alvo(self, alvo):
        self.alvo = alvo
        self._montar_tipos(None)

    def _montar_tipos(self, tipo):
        limpar(self.area_tipo)
        while self.campos.count():
            self.campos.removeWidget(w := self.campos.widget(0))
            w.deleteLater()
        tipos = TIPOS[self.alvo]
        self.tipo = tipo or tipos[0][0]
        self.area_tipo.addLayout(self._chips(tipos, self.tipo, self._mudar_tipo))
        self.widgets = {}
        for chave, _ in tipos:
            w = QWidget()
            lay = QVBoxLayout(w)
            lay.setContentsMargins(0, 0, 0, 0)
            v = self.acao["valor"] if self.acao and self.acao["tipo"] == chave else None
            if chave == "atalho":
                self.widgets[chave] = CapturaTeclas(v or "")
                lay.addWidget(self.widgets[chave])
            elif chave == "programa":
                h = QHBoxLayout()
                campo = QLineEdit(v or "")
                campo.setPlaceholderText("Caminho do programa ou comando")
                procurar = botao("Procurar")
                procurar.clicked.connect(lambda _=False, c=campo: self._procurar(c))
                h.addWidget(campo, 1)
                h.addWidget(procurar)
                lay.addLayout(h)
                self.widgets[chave] = campo
            elif chave == "texto":
                self.widgets[chave] = QPlainTextEdit(v or "")
                self.widgets[chave].setPlaceholderText("Texto que será digitado")
                lay.addWidget(self.widgets[chave])
            elif chave == "volume":
                campo = QLineEdit(v or "")
                campo.setPlaceholderText("Nome do programa (ex.: spotify, obs, vlc)")
                lay.addWidget(campo)
                lay.addWidget(rotulo("Vale qualquer programa cujo nome contenha esse texto.", "sub2"))
                self.widgets[chave] = campo
            elif chave == "editor":
                dir_, esq = CapturaTeclas(v[0] if v else ""), CapturaTeclas(v[1] if v else "")
                for rot, c in (("Girar para a direita", dir_), ("Girar para a esquerda", esq)):
                    h = QHBoxLayout()
                    r = rotulo(rot, "sub2")
                    r.setFixedWidth(140)
                    h.addWidget(r)
                    h.addWidget(c, 1)
                    lay.addLayout(h)
                self.widgets[chave] = (dir_, esq)
            lay.addStretch()
            self.campos.addWidget(w)
        self._mudar_tipo(self.tipo)

    def _mudar_tipo(self, tipo):
        self.tipo = tipo
        self.campos.setCurrentIndex([c for c, _ in TIPOS[self.alvo]].index(tipo))

    def _procurar(self, campo):
        filtro = "Programas (*.exe *.lnk *.bat);;Todos (*)" if dk.WINDOWS else "Todos (*)"
        caminho = QFileDialog.getOpenFileName(self, "Escolha o programa", "", filtro)[0]
        if caminho:
            campo.setText(caminho)

    def valor(self):
        w = self.widgets[self.tipo]
        if self.tipo == "editor":
            d, e = w[0].text().strip(), w[1].text().strip()
            return [d, e] if d and e else None
        if self.tipo == "texto":
            return w.toPlainText() or None
        t = w.text().strip()
        return (t.lower() if self.tipo == "volume" else t) or None

    def criar(self):
        nome, valor = self.nome.text().strip(), self.valor()
        if not nome:
            self.erro.setText("Dê um nome para a ação.")
            self.nome.setFocus()
            return
        if not valor:
            self.erro.setText("Preencha o que a ação faz.")
            return
        d = self.j.dados
        a = {"id": self.acao["id"] if self.acao else D.id_livre(d, nome), "nome": nome,
             "icone": self.grupo_ic.checkedButton().nome, "tipo": self.tipo, "valor": valor, "alvo": self.alvo,
             "popupPadrao": self.tg_popup.isChecked()}
        if self.alvo == "pot":
            a["aba"] = "Volume" if self.tipo == "volume" else "Edição"
        if self.acao:
            d["acoes"] = [a if x["id"] == a["id"] else x for x in d["acoes"]]
        else:
            d["acoes"].append(a)
        self.j.salvar()
        self.fechar()
        if self.ao_criar:
            self.ao_criar(a["id"])

    def fechar(self):
        self.parent().fechar()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # mesmo visual no Windows e no Linux, sem herdar o tema do sistema
    app.setApplicationName("EJ//DECK")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(dk.get_resource_path(os.path.join("app", "icon.ico"))))
    f = app.font()
    if dk.WINDOWS:
        f.setFamily("Segoe UI")
    f.setPixelSize(13)
    app.setFont(f)
    os.makedirs(dk.PROFILE_DIR, exist_ok=True)
    trava = QLockFile(os.path.join(dk.PROFILE_DIR, "ejdeck.lock"))
    if not trava.tryLock(100):
        QMessageBox.information(None, "EJ//DECK", "O EJ//DECK já está aberto. Procure o ícone na bandeja.")
        return 0
    dados, aviso = D.carregar()
    W.aplicar_tema(dados["config"])
    j = Janela(dados)
    D.salvar(dados)
    if "--bandeja" not in sys.argv or not QSystemTrayIcon.isSystemTrayAvailable():
        j.show()
    if aviso:
        QMessageBox.warning(j, "EJ//DECK", aviso)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
