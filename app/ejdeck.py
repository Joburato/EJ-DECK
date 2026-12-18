#!/usr/bin/env python3
"""EJ//DECK - app do PC (Windows e Linux). Dependências em requirements.txt; visual em design/handoff/DESIGN.md.

    python app/ejdeck.py            abre a janela
    python app/ejdeck.py --bandeja  começa escondido na bandeja (usado no início com o PC)
"""
import copy
import math
import os
import sys
import threading

if sys.platform.startswith("linux") and os.environ.get("WAYLAND_DISPLAY") and "QT_QPA_PLATFORM" not in os.environ:
    os.environ["QT_QPA_PLATFORM"] = "xcb;wayland"  # o Wayland não deixa o app pôr o pop-up no canto da tela
if sys.platform.startswith("linux") and getattr(sys, "frozen", False):
    # o PyInstaller aponta o LD_LIBRARY_PATH para as libs do app (este processo já as carregou); os programas que o
    # app abre (kde-open, xdg-open, comandos) precisam das do sistema, senão pegam o Qt daqui e não abrem
    if "LD_LIBRARY_PATH_ORIG" in os.environ:
        os.environ["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH_ORIG"]
    else:
        os.environ.pop("LD_LIBRARY_PATH", None)

from PySide6.QtCore import QEvent, QLocale, QLockFile, QObject, QProcess, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QActionGroup, QColor, QDesktopServices, QGuiApplication, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QAbstractButton, QApplication, QButtonGroup, QComboBox, QFileDialog, QSlider, QFrame, QGraphicsOpacityEffect,
                               QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu,
                               QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QStackedWidget, QSystemTrayIcon,
                               QVBoxLayout, QWidget)

import dados as D
import deck as dk
import i18n
import sistema
import widgets as W
from foco import Foco
from i18n import tr
import atualizar
from obs import OBS, dados_da_acao
from versao import VERSAO
from som import Sons
import som
from widgets import T, com_icone, rotulo

ICONES_NOVA_ACAO = ["chat", "music", "game", "camera", "globe", "lock", "folder", "monitor", "mic", "play", "app", "keyboard",
                    "headphones", "terminal", "list", "toggle", "record", "broadcast", "link", "replay", "pause",
                    "layers", "text", "volume"]
TIPOS = {"botao": [("atalho", "Atalho"), ("programa", "Programa"), ("texto", "Texto"), ("site", "Site"),
                   ("comando", "Comando"), ("macro", "Macro"), ("alternar", "Alternar"), ("perfil", "Perfil"),
                   ("camada", "Camada"), ("obs", "OBS"), ("som", "Som")],
         "pot": [("volume", "Volume de programa"), ("editor", "Atalho por giro")]}
SUBTITULO = ("Clique num pot ou botão para escolher a ação. MODE avança a camada, SHIFT + MODE volta, "
             "e SHIFT segurado trava os pots.")


def foto(d):
    """Cópia do estado do deck para atravessar da thread da serial para a da interface."""
    return {"info": dict(d.info) if d.info else None, "pots": list(d.pots), "raw": list(d.raw), "btns": list(d.btns),
            "apertados": list(d.apertados), "camada": d.camadas.camada, "shift": d.camadas.shift}


SISTEMA = {"mutar-mic": "Mutar/desmutar o microfone", "proxima-saida": "Passa para a próxima saída de áudio",
           "proximo-mic": "Passa para o próximo microfone", "parar-sons": "Para todos os sons que estão tocando"}


def descricao(a):
    v = a["valor"]
    return {"atalho": lambda: tr("Atalho · {v}", v=v), "programa": lambda: tr("Programa · {v}", v=os.path.basename(v)),
            "texto": lambda: tr("Texto · {v}", v=v[:30]), "volume": lambda: f"Volume · {v}",
            "editor": lambda: tr("Giro · → {dir}   ← {esq}", dir=v[0], esq=v[1]), "sistema": lambda: tr(SISTEMA.get(v, v)),
            "balanco": lambda: tr("Esquerda ↔ direita, com trava no meio"), "brilho": lambda: tr("Brilho dos monitores (DDC/CI)"),
            "rolagem": lambda: tr("Roda do mouse vertical") if v == "v" else tr("Roda do mouse horizontal"),
            "mouse": lambda: tr("Velocidade do ponteiro, com trava no meio"),
            "site": lambda: f"Site · {v}", "comando": lambda: tr("Comando · {v}", v=v[:40]),
            "macro": lambda: tr("Macro · {n} passos", n=len([x for x in v.splitlines() if x.strip()])),
            "alternar": lambda: tr("Alterna entre duas ações a cada aperto"),
            "perfil": lambda: {"+1": tr("Vai para o próximo perfil"), "-1": tr("Volta para o perfil anterior")}.get(
                v, tr("Perfil · {v}", v=v)),
            "camada": lambda: tr("Vai para a camada {n}", n=v + 1),
            "obs": lambda: f"OBS · {tr(D.OBS_REQUISICOES[v['req']][0])}" + (f" · {v['nome']}" if v.get("nome") else ""),
            "som": lambda: tr("Som · {arquivo}", arquivo=os.path.basename(v.get("arquivo", "")))
            }[a["tipo"]]()


def combo(itens, atual=None):
    """QComboBox com (texto, dado); seleciona o item cujo dado é `atual`."""
    c = QComboBox()
    for texto, dado in itens:
        c.addItem(texto, dado)
    i = c.findData(atual)
    c.setCurrentIndex(max(i, 0))
    return c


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
        self.setPlaceholderText(tr("Clique aqui e aperte a combinação"))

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
    comando = Signal(object, bool, str, bool, str)  # ação, ok, saída, pop-up?, origem
    atualizacao = Signal(object, str)  # Release mais nova (ou None sem rede), motivo: "abrir" | "periodica" | "manual"
    baixado = Signal(bool, str, str)  # ok, arquivo ou erro, tipo de instalação


LONGO_MS = 500  # segurar o botão por mais que isso dispara a ação "ao segurar"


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
        self.btns_antes = []
        self.segurando = {}     # botão -> {"cam", "feito"} enquanto está apertado e tem ação ao segurar
        self.alternancias = {}  # (perfil, camada, botão) -> 0/1: qual metade do "alternar" vem agora
        self.aplicados = {}     # pot -> último valor mandado ao sistema (o modo fino parte dele)
        self.acumulado = {}     # pot -> giro ainda não convertido em passo, no modo fino
        self.memoria = {}       # (perfil, camada, pot) -> último valor aplicado, para retomar o pot sem pulo
        self.travados = {}      # pot -> valor que ele precisa cruzar para voltar a agir (retomada suave)
        self.historico = []     # (perfil, camadas) antes de cada mudança de vínculo, para o Desfazer
        self.modo_teste = False
        self.perfil_manual, self.auto = self.perfil, False  # perfil escolhido à mão e se o atual veio do foco
        self.fase_led = False
        self.popup = W.PopupAcao()
        self.sons = Sons()
        self.sons.erro.connect(self._erro)
        self.obs = OBS(self.cfg["obs"])
        self.obs.erro.connect(self._erro)
        self.obs.respondeu.connect(lambda tipo, d: tipo == "GetVersion" and QMessageBox.information(
            self, "OBS", tr("Conectado ao OBS {versao}.", versao=d.get("obsVersion", ""))))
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
        self.ponte.comando.connect(self._fim_comando)
        self._bandeja()
        QGuiApplication.styleHints().colorSchemeChanged.connect(
            lambda _: self.cfg["tema"] == "sistema" and self.aplicar_tema())
        QTimer(self, interval=2000, timeout=self.atualizar_status).start()  # mostra erro de permissão da porta
        QTimer(self, interval=600, timeout=self._led_mic).start()
        QShortcut(QKeySequence.Undo, self, activated=self.desfazer)
        self.foco = Foco()
        self.foco.mudou.connect(self._foco_mudou)
        QApplication.instance().aboutToQuit.connect(self.foco.desligar)  # qualquer saída tira o script do KWin
        self.atualizar_tudo()
        self.deck = dk.Deck(lambda ev, d: self.ponte.evento.emit(ev, foto(d)))
        self.atualizar_foco()
        self.ponte.atualizacao.connect(self._ao_buscar_atualizacao)
        self.ponte.baixado.connect(self._ao_baixar_atualizacao)
        self.recusadas = set()  # versões que a pessoa mandou deixar para depois, nesta sessão
        self.baixando = False
        self.atualizacao_pronta = None  # (tipo, arquivo) baixado e conferido, instalado quando o app sair
        QTimer.singleShot(4000, lambda: self.buscar_atualizacao("abrir"))
        QTimer(self, interval=6 * 3600 * 1000, timeout=lambda: self.buscar_atualizacao("periodica")).start()

    # ---------- lateral ----------
    def _lateral(self):
        f = QFrame(objectName="lateral")
        f.setFixedWidth(220)
        v = QVBoxLayout(f)
        v.setContentsMargins(12, 20, 12, 16)
        v.setSpacing(0)
        logo = QHBoxLayout()
        logo.setContentsMargins(8, 0, 0, 0)
        ej = QLabel()  # o "EJ//" do ícone do app; o texto ao lado completa o nome
        pm = QPixmap(dk.get_resource_path(os.path.join("app", "logo.png")))
        dpr = self.devicePixelRatioF()
        pm = pm.scaledToHeight(round(30 * dpr), Qt.SmoothTransformation)
        pm.setDevicePixelRatio(dpr)
        ej.setPixmap(pm)
        logo.addWidget(ej)
        logo.addSpacing(4)
        logo.addWidget(rotulo("DECK", "marca"))
        logo.addStretch()
        v.addLayout(logo)

        v.addSpacing(26)
        v.addWidget(self._secao(tr("PERFIL")))
        self.bt_perfil = com_icone(QPushButton(), "folder", "accent", 20)
        self.bt_perfil.setProperty("k", "seletor")
        self.bt_perfil.setFixedWidth(180)
        self.bt_perfil.setCursor(Qt.PointingHandCursor)
        menu = QMenu(self.bt_perfil)
        menu.aboutToShow.connect(lambda: self._menu_perfis(menu))
        self.bt_perfil.setMenu(menu)
        v.addWidget(self.bt_perfil, 0, Qt.AlignHCenter)

        v.addSpacing(20)
        v.addWidget(self._secao(tr("CAMADAS")))
        self.grupo_camadas = QButtonGroup(self)
        self.linhas_camada = []
        for i in range(D.N_CAMADAS):
            l = W.LinhaCamada(i)
            l.setToolTip(tr("Clique para ver e editar esta camada (o deck não muda)"))
            self.grupo_camadas.addButton(l, i)
            self.linhas_camada.append(l)
            v.addWidget(l, 0, Qt.AlignHCenter)
            v.addSpacing(4)
        self.grupo_camadas.idClicked.connect(self.ver_camada)

        v.addSpacing(18)
        self.grupo_nav = QButtonGroup(self)
        for i, (nome, ic) in enumerate(((tr("Deck"), "deck"), (tr("Perfis"), "layers"), (tr("Ações"), "keyboard"),
                                        (tr("Configurações"), "gear"))):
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
        menu.addAction(tr("Gerenciar perfis…"), lambda: (self.mostrar(), self.ir_para(1)))  # vale também na bandeja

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
            self.st_titulo.setText(tr("{modelo} conectado", modelo=dk.MODELOS.get(i["modelo"], i["modelo"])))
            n = dk.NUM_MODELO.get(i["modelo"], "?")
            self.st_sub.setText(tr("Modelo {n} · firmware v{versao} · {porta}", n=n, versao=i["versao"],
                                   porta=os.path.basename(i["porta"])))
        else:
            self.st_titulo.setText(tr("Nenhum deck conectado"))
            self.st_sub.setText(self.deck.erro if hasattr(self, "deck") and self.deck.erro else tr("Procurando…"))

    def salvar(self):
        D.salvar(self.dados)

    def trocar_perfil(self, nome, manual=True):
        if manual:  # escolha da pessoa: é para onde o app volta quando o programa do perfil automático sai de foco
            self.perfil_manual, self.auto = nome, False
        self.cfg["perfilAtivo"][self.modelo] = nome
        self.perfil = nome
        self.ultimos, self.aplicados, self.acumulado = [], {}, {}
        self.salvar()
        self.atualizar_tudo()

    # ---------- perfil pelo programa em foco ----------
    def atualizar_foco(self):
        """Só observa o foco (e só carrega o script do KWin) se algum perfil tiver programas."""
        if any(p.get("programas") for p in self.dados["perfis"].values()):
            self.foco.ligar()
            if getattr(self, "janela_em_foco", None):  # programas mudaram: vale já para o programa em foco
                self._aplicar_foco()
        else:
            self.foco.desligar()

    def _foco_mudou(self, janela):
        # o KWin avisa antes de a janela do EJ//DECK (XWayland) saber que perdeu o foco: decide um pouco depois
        self.janela_em_foco = janela
        self._agendar(300, self._aplicar_foco)

    def _aplicar_foco(self):
        if self.isActiveWindow():  # a própria janela do EJ//DECK: editar não pode trocar o perfil
            return
        alvo = D.perfil_do_programa(self.dados, self.modelo, self.janela_em_foco)
        if alvo and alvo != self.perfil:
            if not self.auto:
                self.perfil_manual = self.perfil
            self.trocar_perfil(alvo, manual=False)
            self.auto = True
            self.notificar({"nome": tr("Perfil {nome}", nome=alvo), "icone": "folder"}, tr("Pelo programa em foco"))
        elif not alvo and self.auto and self.perfil_manual in self.dados["perfis"]:
            self.trocar_perfil(self.perfil_manual)

    # ---------- desfazer e arrastar ----------
    def guardar_para_desfazer(self):
        self.historico = (self.historico + [(self.perfil, copy.deepcopy(self.dados["perfis"][self.perfil]["camadas"]))])[-30:]

    def desfazer(self):
        while self.historico:
            perfil, camadas = self.historico.pop()
            if perfil in self.dados["perfis"]:
                self.dados["perfis"][perfil]["camadas"] = camadas
                self.salvar()
                if perfil != self.perfil:
                    self.trocar_perfil(perfil)
                self.atualizar_tudo()
                self.notificar({"nome": tr("Desfeito"), "icone": "undo"}, tr("Última mudança em {perfil}", perfil=perfil))
                return

    def som_arrastado(self, i, caminhos):
        """Arquivos de áudio soltos sobre um botão desenhado: o 1º nele, os outros nos próximos botões livres."""
        self.guardar_para_desfazer()  # um Ctrl+Z desfaz o arrasto inteiro
        usados, sobras = D.distribuir_sons(self.dados, self.perfil, self.vista, i, caminhos)
        p = self.dados["perfis"][self.perfil]
        p["editado"] = D.hoje()
        self.salvar()
        self.atualizar_tudo()
        if len(caminhos) == 1:
            nome = D.acao(self.dados, p["camadas"][self.vista]["botoes"][i]["acao"])["nome"]
            self.notificar({"nome": nome, "icone": "music"}, tr("Botão {n} · Camada {c}", n=i + 1, c=self.vista + 1))
        else:
            sub = tr("{n} em botões da camada {c}", n=len(usados), c=self.vista + 1)
            if sobras:
                sub += tr(" · {n} só na aba Sons (faltaram botões livres)", n=len(sobras))
            self.notificar({"nome": tr("{n} sons adicionados", n=len(caminhos)), "icone": "music"}, sub)

    def adicionar_sons(self, pai):
        """Escolhe vários arquivos de uma vez e cria uma ação de som para cada. Devolve os ids criados."""
        caminhos = QFileDialog.getOpenFileNames(pai, tr("Adicionar sons"), "", tr(som.FILTRO) + ";;" + tr("Todos (*)"))[0]
        ids = [D.acao_som(self.dados, c) for c in caminhos if som.eh_audio(c)]
        if ids:
            self.salvar()
        return ids

    def trocar_vinculos(self, alvo, a, b):
        """Arrastar um botão (ou pot) desenhado sobre outro troca as ações deles na camada vista."""
        if a == b:
            return
        self.guardar_para_desfazer()
        p = self.dados["perfis"][self.perfil]
        lista = p["camadas"][self.vista][alvo]
        lista[a], lista[b] = lista[b], lista[a]
        p["editado"] = D.hoje()
        self.salvar()
        self.atualizar_tudo([self.pg_deck])

    # ---------- LED SHIFT piscando com o microfone mudo ----------
    def _led_mic(self):
        if not (self.info and self.info["versao"] >= 2):
            return
        led = None
        if self.cfg["ledMicMudo"] and sistema.mic_mudo():
            self.fase_led = not self.fase_led
            led = self.fase_led
        if led != self.deck.led_shift:
            self.deck.led_shift = led
            self.deck.enviar_leds()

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
            self.segurando.clear()  # sem deck não chega o "soltou": a ação de segurar não pode disparar sozinha
            self.atualizar_tudo([self.pg_deck, self.pg_config])
        elif self.info:
            self.estado(snap)

    def estado(self, s):
        cam = s["camada"]
        if self.modo_teste:  # mostra tudo, não executa nada
            self.camada_hw = self.vista = cam
            self.btns_antes, self.ultimos = s["btns"][:-2], list(s["pots"])
            self.pg_deck.ao_vivo(s)
            return
        if cam != self.camada_hw:
            self.camada_hw = self.vista = cam
            self.ultimos, self.aplicados, self.acumulado = [], {}, {}
            self.atualizar_tudo([self.pg_deck])
            if self.cfg["permitirNotificacoes"] and self.cfg["notificarCamada"]:
                leds = "".join("●" if cam >> b & 1 else "○" for b in range(2))
                self.popup.mostrar(tr("Camada {n}", n=cam + 1), "layers", f"{self.perfil} · LEDs {leds}")
        agora = s["btns"][:-2]
        antes = self.btns_antes if len(self.btns_antes) == len(agora) else [False] * len(agora)
        self.btns_antes = agora
        for i in s["apertados"]:
            self.apertar(i, cam)
        for i in [i for i, (a, b) in enumerate(zip(antes, agora)) if a and not b]:
            self.soltar(i)
        if len(self.ultimos) != len(s["pots"]):
            self.ultimos = list(s["pots"])  # primeira leitura da camada: só guarda a posição
            # retomada suave: o pot que está longe do valor que tinha nesta camada só volta a agir ao passar por ele
            self.travados = {i: m for i, v in enumerate(self.ultimos)
                             if self.cfg["retomarPot"] and (m := self.memoria.get((self.perfil, cam, i))) is not None
                             and abs(v - m) > 0.03}
        for i, v in enumerate(s["pots"]):
            antes = self.ultimos[i]
            if abs(v - antes) < dk.LIMIAR:
                continue
            self.ultimos[i] = v
            fino = s["shift"] and self.cfg["shiftFino"]
            if (s["shift"] and not fino) or self.deck.calibrando:
                continue  # SHIFT segurado (embreagem) ou calibrando: o pot se move sem agir
            a, pop = D.vinculo(self.dados, self.perfil, cam, "pots", i)
            if a:
                self.girar(i, a, pop, v, antes, fino)
        self.pg_deck.ao_vivo(s)

    # ---------- botões: toque curto, segurar e execução ----------
    def _agendar(self, ms, f):
        QTimer.singleShot(ms, f)

    def apertar(self, i, cam):
        """Sem ação ao segurar, dispara já. Com ela, espera LONGO_MS para saber se é toque ou segurada."""
        v = D.vinculo_cru(self.dados, self.perfil, cam, "botoes", i)
        if v and v.get("longo") and D.acao(self.dados, v["longo"]):
            info = self.segurando[i] = {"cam": cam, "feito": False}
            self._agendar(LONGO_MS, lambda: self._segurou(i, info))
        elif v:
            self._disparar(v["acao"], v["popup"], i, cam)

    def _segurou(self, i, info):
        if self.segurando.get(i) is info and not info["feito"]:  # ainda é o mesmo aperto
            info["feito"] = True
            v = D.vinculo_cru(self.dados, self.perfil, info["cam"], "botoes", i)
            if v:
                self._disparar(v.get("longo"), v["popup"], i, info["cam"], tr(" · segurando"))

    def soltar(self, i):
        info = self.segurando.pop(i, None)
        if info and not info["feito"]:  # soltou antes do tempo: era um toque curto
            v = D.vinculo_cru(self.dados, self.perfil, info["cam"], "botoes", i)
            if v:
                self._disparar(v["acao"], v["popup"], i, info["cam"])

    def _disparar(self, aid, pop, i, cam, extra=""):
        a = D.acao(self.dados, aid)
        if a:
            self.executar(a, tr("Botão {b} · Camada {c}", b=i + 1, c=cam + 1) + extra, pop, (self.perfil, cam, i))

    def girar(self, i, a, pop, v, antes, fino):
        """Pot com valor absoluto (volume, brilho…) recebe a posição; os de passo (atalho, rolagem) recebem
        quantos passos girou. No modo fino o absoluto anda 1/5 e o de passo dá 1 passo por vez."""
        t = a["tipo"]
        if t in ("editor", "rolagem"):
            if fino:  # soma o giro e só dá um passo a cada PASSO_FINO: ~1/5 da velocidade normal
                acc = self.acumulado.get(i, 0.0) + (v - antes)
                passos = int(abs(acc) / dk.PASSO_FINO + 1e-9)  # 0,2 / 0,04 dá 4,999… em ponto flutuante
                self.acumulado[i] = acc - math.copysign(passos * dk.PASSO_FINO, acc)
                direita = acc > 0
            else:
                self.acumulado[i] = 0.0
                passos = max(1, round(abs(v - antes) * 1000) // 50)
                direita = v > antes
            if t == "rolagem" and passos:
                sistema.rolar(a["valor"], passos if direita else -passos)
            elif t == "editor":
                for _ in range(passos):
                    sistema.pressionar(a["valor"][0 if direita else 1])
            valor = v
        else:
            if i in self.travados:
                alvo = self.travados[i]
                if (antes - alvo) * (v - alvo) > 0 and abs(v - alvo) > 0.02:  # ainda não cruzou
                    if pop:
                        self.notificar(a, tr("Pot {n} · gire até {pct}% para assumir", n=i + 1, pct=round(alvo * 100)), alvo)
                    return
                del self.travados[i]
            valor = dk.fino(self.aplicados.get(i, antes), v - antes) if fino else v
            self.aplicados[i] = self.memoria[(self.perfil, self.camada_hw, i)] = valor
            if a.get("centro"):
                valor = dk.centro(valor)
            {"volume": lambda: sistema.definir_volume(a["valor"], valor), "balanco": lambda: sistema.balanco(valor),
             "brilho": lambda: sistema.brilho(valor), "mouse": lambda: sistema.velocidade_mouse(valor)}[t]()
        if pop:
            self.notificar(a, f"Pot {i + 1} · {round(valor * 100)}%" + (tr(" · fino") if fino else ""), valor)

    def executar(self, a, origem="", pop=False, chave=None):
        """Roda a ação; o texto do pop-up é a origem ou, quando a ação devolve algo útil, esse algo."""
        t, v = a["tipo"], a["valor"]
        texto = None
        if t == "atalho":
            sistema.pressionar(v)
        elif t == "programa":
            sistema.abrir(v)
        elif t == "texto":
            self._colar(v)
        elif t == "site":
            QDesktopServices.openUrl(QUrl.fromUserInput(v))
        elif t == "sistema" and v != "parar-sons":
            if v == "mutar-mic":
                mudo = sistema.alternar_mudo_mic()
                texto = None if mudo is None else (tr("Microfone mudo") if mudo else tr("Microfone ligado"))
            else:
                texto = sistema.trocar_dispositivo(v == "proxima-saida")
        elif t == "comando":  # em thread: um comando lento não pode travar o deck
            threading.Thread(target=lambda: self.ponte.comando.emit(a, *sistema.rodar_comando(v), pop, origem),
                             daemon=True).start()
            return
        elif t == "macro":
            try:
                self._macro(D.ler_macro(v))
            except ValueError as e:
                self._erro(tr("Macro “{nome}”: {erro}", nome=tr(a["nome"]), erro=e))
        elif t == "perfil":
            texto = self._trocar_perfil_por_acao(v)
        elif t == "camada":
            self.ir_para_camada(v)
            texto = tr("Camada {n}", n=v + 1)
        elif t == "som":
            if not self.sons.tocar(a["id"], v):
                return  # o modo "apertar de novo para" parou o som, ou o arquivo sumiu (o erro já avisou)
        elif t == "sistema" and v == "parar-sons":
            self.sons.parar_tudo()
        elif t == "obs":
            self.obs.enviar(v["req"], dados_da_acao(v))
        elif t == "alternar":
            idx = self.alternancias.get(chave, 0)
            self.alternancias[chave] = 1 - idx
            self.pg_deck.atualizar()
            sub = D.acao(self.dados, v[idx])
            if sub and sub["tipo"] != "alternar":
                self.executar(sub, origem, pop, chave)
            return
        if pop:
            self.notificar(a, texto or origem)

    def _colar(self, texto):  # pela área de transferência: acentos e layout ABNT2 saem certos
        QGuiApplication.clipboard().setText(texto)
        self._agendar(60, lambda: sistema.pressionar("ctrl+v"))

    def _macro(self, passos):
        if not passos:
            return
        passo, valor = passos[0]
        pausa = 40  # entre um passo e outro, para o programa de destino acompanhar
        if passo == "tecla":
            sistema.pressionar(valor)
        elif passo == "texto":
            self._colar(valor)
            pausa = 150
        elif passo == "espera":
            pausa = valor
        elif passo == "abrir":
            sistema.abrir(valor)
        elif passo == "site":
            QDesktopServices.openUrl(QUrl.fromUserInput(valor))
        self._agendar(pausa, lambda: self._macro(passos[1:]))

    def _fim_comando(self, a, ok, saida, pop, origem):
        if not ok:
            sistema._falhou(tr("Comando “{nome}”: {erro}", nome=tr(a["nome"]), erro=saida))
        if pop:
            self.notificar(a, saida or origem)

    def _trocar_perfil_por_acao(self, alvo):
        nomes = D.perfis_do_modelo(self.dados, self.modelo)
        if alvo in ("+1", "-1"):
            i = nomes.index(self.perfil) if self.perfil in nomes else 0
            alvo = nomes[(i + int(alvo)) % len(nomes)]
        if alvo in nomes and alvo != self.perfil:
            self.trocar_perfil(alvo)
        return tr("Perfil {nome}", nome=self.perfil)

    def ir_para_camada(self, c):
        self.deck.ir_para_camada(c)
        self.camada_hw = self.vista = c
        self.ultimos = []
        self.atualizar_tudo([self.pg_deck])

    def _erro(self, texto):
        sistema._falhou(texto)
        if self.cfg["permitirNotificacoes"]:
            self.popup.mostrar(tr("Não deu certo"), "close", texto)

    def notificar(self, a, sub, valor=None):
        if self.cfg["permitirNotificacoes"]:
            self.popup.mostrar(tr(a["nome"]), a["icone"], sub, valor)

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
            QMessageBox.information(self, tr("Calibrar pots"), tr("Conecte o deck para calibrar."))
            return
        self.deck.iniciar_calibracao()
        m = QMessageBox(self)
        m.setWindowTitle(tr("Calibrar pots"))
        m.setText(tr("Gire cada pot até o fim para um lado e depois para o outro.\nQuando terminar, clique em Concluir."))
        ok = m.addButton(tr("Concluir"), QMessageBox.AcceptRole)
        m.addButton(tr("Cancelar"), QMessageBox.RejectRole)
        m.exec()
        if m.clickedButton() is not ok:
            self.deck.cancelar_calibracao()
            return
        parados = self.deck.concluir_calibracao()
        if parados is None:
            QMessageBox.warning(self, tr("Calibrar pots"), tr("O deck desconectou durante a calibração. Tente de novo."))
        elif parados:
            lista = ", ".join(str(i + 1) for i in parados)
            QMessageBox.warning(self, tr("Calibrar pots"), tr("Calibração salva, mas os pots {lista} quase não se moveram.\n"
                                                   "Eles ficam na faixa padrão. Confira a solda desses pots.", lista=lista))
        else:
            QMessageBox.information(self, tr("Calibrar pots"), tr("Calibração salva para este aparelho."))

    def gravar_firmware(self):
        if self.info:
            porta = self.info["porta"]
        else:  # deck sem firmware válido (gravação interrompida, Nano novo): escolhe a porta à mão
            portas = {f"{p.device} — {p.description}": p.device for p in dk.portas_candidatas()}
            if not portas:
                QMessageBox.information(self, tr("Gravar firmware"), tr("Nenhum Arduino Nano encontrado. Conecte o deck pelo USB."))
                return
            escolha, ok = QInputDialog.getItem(self, tr("Gravar firmware"), tr("O deck não respondeu. Em qual porta ele está?"),
                                               list(portas), 0, False)
            if not ok:
                return
            porta = portas[escolha]
        # sempre pergunta o modelo: um deck com o firmware do outro modelo se identifica errado
        modelos = {tr("{nome} (modelo {n})", nome=nome, n=dk.NUM_MODELO[m]): m for m, nome in dk.MODELOS.items()}
        atual = next((k for k, m in modelos.items() if self.info and m == self.info["modelo"]), list(modelos)[0])
        qual, ok = QInputDialog.getItem(self, tr("Gravar firmware"), tr("Qual é o deck físico? (o firmware tem que ser o dele)"),
                                        list(modelos), list(modelos).index(atual), False)
        if not ok:
            return
        modelo = modelos[qual]
        hexp = dk.hex_do_modelo(modelo) or QFileDialog.getOpenFileName(
            self, tr("Escolha o firmware (.hex)"), "", "Firmware (*.hex)")[0]
        if not hexp:
            return
        if QMessageBox.question(self, tr("Gravar firmware"),
                                tr("Gravar {arquivo} no {modelo} em {porta}?\n"
                                   "O deck fica desconectado por alguns segundos.", arquivo=os.path.basename(hexp),
                                   modelo=dk.MODELOS.get(modelo, modelo), porta=porta)) != QMessageBox.Yes:
            return
        self.gravando = True
        self.pg_config.atualizar()
        threading.Thread(target=lambda: self.ponte.firmware.emit(*self.deck.gravar_firmware(hexp, porta)),
                         daemon=True).start()

    def fim_firmware(self, ok, saida):
        self.gravando = False
        self.pg_config.atualizar()
        m = QMessageBox(QMessageBox.Information if ok else QMessageBox.Warning, tr("Gravar firmware"),
                        tr("Firmware gravado. O deck vai reconectar sozinho.") if ok else tr("A gravação falhou."),
                        parent=self)
        m.setDetailedText(saida[-3000:])
        m.exec()

    # ---------- bandeja ----------
    def _bandeja(self):
        self.tray = QSystemTrayIcon(QApplication.windowIcon(), self)
        self.tray.setToolTip("EJ//DECK")
        menu = QMenu()
        self._tray_estado = menu.addAction("")
        self._tray_estado.setEnabled(False)
        camadas = menu.addMenu(tr("Ir para a camada"))
        for c in range(D.N_CAMADAS):
            camadas.addAction(tr("Camada {n}", n=c + 1), lambda c=c: self.info and self.ir_para_camada(c))
        menu.aboutToShow.connect(lambda: self._tray_estado.setText(
            tr("{perfil} · Camada {n}", perfil=self.perfil, n=self.camada_hw + 1) + ("" if self.info else tr(" · sem deck"))))
        menu.addSeparator()
        menu.addAction(tr("Abrir"), self.mostrar)
        perfis = menu.addMenu(tr("Perfis"))
        perfis.aboutToShow.connect(lambda: self._menu_perfis(perfis))
        menu.addSeparator()
        menu.addAction(tr("Sair"), self.sair)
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
        self.foco.desligar()  # tira o script do KWin
        self.deck.parar()
        self.tray.hide()
        pronta, self.atualizacao_pronta = getattr(self, "atualizacao_pronta", None), None
        if pronta:  # o instalador (ou o AppImage novo) já abre o app de novo
            trava.unlock()
            try:
                atualizar.instalar(*pronta)
            except OSError as e:
                sistema._falhou(tr("A atualização não foi instalada: {erro}", erro=str(e)))
        QApplication.quit()

    # ---------- atualização automática ----------
    def buscar_atualizacao(self, motivo):
        if motivo != "manual" and (VERSAO == "dev" or not self.cfg["buscarAtualizacoes"]):
            return  # do código-fonte nunca se atualiza sozinho

        def buscar():
            try:
                release = atualizar.buscar()
            except (OSError, ValueError):  # sem internet, GitHub fora, resposta estranha
                release = None
            self.ponte.atualizacao.emit(release, motivo)
        threading.Thread(target=buscar, daemon=True).start()

    def _ao_buscar_atualizacao(self, r, motivo):
        manual = motivo == "manual"
        if r is None:
            if manual:
                QMessageBox.warning(self, tr("Atualização"), tr("Não deu para verificar. Confira a internet."))
            return
        if VERSAO == "dev":  # só chega aqui pelo botão: do código-fonte não se instala nada
            QMessageBox.information(self, tr("Atualização"), tr(
                "Rodando do código-fonte. A versão mais nova publicada é a {v}: {pagina}",
                v=r["versao"].lstrip("v"), pagina=r["pagina"]))
            return
        if not atualizar.mais_nova(VERSAO, r["versao"]):
            if manual:
                QMessageBox.information(self, tr("Atualização"), tr("Você já tem a versão mais nova ({v}).", v=VERSAO))
            return
        if r["versao"] in self.recusadas and not manual:
            return
        tipo = atualizar.instalacao()
        arquivo = atualizar.arquivo_para(r, tipo)
        if arquivo and motivo == "abrir" and self.cfg["atualizarSozinho"]:
            self._baixar_atualizacao(r, tipo, arquivo)  # sozinho só ao abrir: nunca reinicia no meio do uso
            return
        m = QMessageBox(QMessageBox.Information, tr("Atualização"),
                        tr("A versão {nova} do EJ//DECK está disponível (você tem a {atual}).",
                           nova=r["versao"].lstrip("v"), atual=VERSAO), parent=self)
        sim = m.addButton(tr("Atualizar agora") if arquivo else tr("Abrir a página"), QMessageBox.AcceptRole)
        m.addButton(tr("Depois"), QMessageBox.RejectRole)
        if not arquivo:
            m.setInformativeText(tr("Esta instalação não se atualiza sozinha: baixe a versão nova na página."))
        m.exec()
        if m.clickedButton() is not sim:
            self.recusadas.add(r["versao"])
        elif arquivo:
            self._baixar_atualizacao(r, tipo, arquivo)
        else:
            QDesktopServices.openUrl(QUrl(r["pagina"]))

    def _baixar_atualizacao(self, r, tipo, arquivo):
        if self.baixando or self.atualizacao_pronta:
            QMessageBox.information(self, tr("Atualização"), tr("A atualização já está sendo baixada ou está pronta."))
            return
        self.baixando = True
        nome, info = arquivo
        self.notificar({"nome": tr("Baixando a versão {v}…", v=r["versao"].lstrip("v")), "icone": "import"},
                       tr("O EJ//DECK reinicia sozinho quando terminar"))

        def baixar():
            try:
                destino = atualizar.baixar(info["url"], info["sha256"], atualizar.destino_do_download(tipo, nome))
                self.ponte.baixado.emit(True, destino, tipo)
            except (OSError, ValueError) as e:
                self.ponte.baixado.emit(False, str(e), tipo)
        threading.Thread(target=baixar, daemon=True).start()

    def _ao_baixar_atualizacao(self, ok, info, tipo):
        self.baixando = False
        if not ok:
            QMessageBox.warning(self, tr("Atualização"), tr("A atualização não foi instalada: {erro}", erro=info))
            return
        self.atualizacao_pronta = (tipo, info)
        if not self.isVisible():  # só na bandeja: ninguém está mexendo, pode reiniciar já
            self.sair()
            return
        m = QMessageBox(QMessageBox.Information, tr("Atualização"),
                        tr("A versão nova foi baixada. Reiniciar o EJ//DECK para instalar?"), parent=self)
        agora = m.addButton(tr("Reiniciar agora"), QMessageBox.AcceptRole)
        m.addButton(tr("Ao sair"), QMessageBox.RejectRole)
        m.exec()
        if m.clickedButton() is agora:
            self.sair()
        else:
            self.notificar({"nome": tr("Atualização pronta"), "icone": "import"},
                           tr("É instalada quando você sair do EJ//DECK"))

    def reiniciar(self):
        """Fecha e abre de novo (para trocar o idioma): a trava de instância única é solta antes."""
        if getattr(self, "atualizacao_pronta", None):
            self.sair()  # a atualização pronta já reabre o app; abrir de novo daria duas instâncias
            return
        self.sair()  # quit() só sai depois que a função volta ao laço de eventos
        trava.unlock()
        cmd = sistema.comando_do_app()  # também cobre o AppImage, que some quando este processo sai
        QProcess.startDetached(cmd[0], cmd[1:])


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
        botoes = QWidget()
        hb = QHBoxLayout(botoes)
        hb.setContentsMargins(0, 0, 0, 0)
        self.bt_desfazer = botao(" " + tr("Desfazer"), icone="undo")
        self.bt_desfazer.setToolTip(tr("Desfaz a última mudança de ação (Ctrl+Z)"))
        self.bt_desfazer.clicked.connect(j.desfazer)
        self.bt_teste = botao(" " + tr("Modo teste"), icone="dial")
        self.bt_teste.setCheckable(True)
        self.bt_teste.setToolTip(tr("Mostra o valor bruto dos pots e os botões apertados, sem executar nada"))
        self.bt_teste.toggled.connect(self._teste)
        cal = botao(" " + tr("Calibrar"), icone="dial")
        cal.clicked.connect(j.calibrar)
        for b in (self.bt_desfazer, self.bt_teste, cal):
            hb.addWidget(b)
        h, self.titulo, self.sub = cabecalho("", "", botoes)
        self.v.addLayout(h)
        self.v.addSpacing(22)
        self.area = QWidget()
        self.grade = QGridLayout(self.area)
        self.grade.setContentsMargins(0, 0, 0, 0)
        self.aviso = rotulo(tr("Conecte o EJ//DECK"), "aviso")
        self.v.addWidget(self.area, 0, Qt.AlignLeft | Qt.AlignTop)
        self.v.addStretch()
        self.modelo = self.corpo = None

    def _teste(self, ligado):
        self.j.modo_teste = ligado
        self.j.ultimos = []  # ao sair do teste, a posição atual vira o ponto de partida: nada pula
        self.atualizar()

    def montar(self, modelo):
        if self.corpo:
            self.corpo.deleteLater()
        self.modelo = modelo
        n_pots, n_btns = D.LIMITES.get(modelo, (6, 6))
        c = self.corpo = W.CorpoDeck()
        self.pots = [W.Pot() for _ in range(n_pots)]
        lauradeck = modelo == "4P9B"
        self.btns = [W.BotaoDeck(72 if lauradeck else 88) for _ in range(n_btns)]
        for alvo, lista in (("pots", self.pots), ("botoes", self.btns)):
            for i, w in enumerate(lista):
                w.indice = i
                w.clicked.connect(lambda _=False, alvo=alvo, i=i: self.j.abrir_gaveta(alvo, i))
                w.ao_soltar = lambda a, b, alvo=alvo: self.j.trocar_vinculos(alvo, a, b)
                if alvo == "botoes":
                    w.ao_soltar_arquivo = lambda caminho, i=i: self.j.som_arrastado(i, caminho)
                w.setToolTip(tr("Clique para escolher a ação; arraste sobre outro para trocar as ações dos dois"))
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
        resumo = QLabel(tr("{nome} · {pots} pots · {botoes} botões · MODE · SHIFT", nome=nome, pots=n_pots, botoes=n_btns))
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
        self.titulo.setText(tr("Camada {n}", n=j.vista + 1) + (tr(" · modo teste") if j.modo_teste else ""))
        v1 = j.info and j.info["versao"] == 1
        self.sub.setText(tr("Modo teste: mostra o valor bruto de cada pot (0–1023) e os botões apertados. Nenhuma ação "
                            "é executada.") if j.modo_teste else
                         tr(SUBTITULO) + (tr(" Atualize o firmware para ver a camada nos LEDs.") if v1 else ""))
        self.bt_desfazer.setEnabled(bool(j.historico))
        for p in self.pots:
            p.bruto = None
        for alvo, lista in (("pots", self.pots), ("botoes", self.btns)):
            for i, w in enumerate(lista):
                a, _ = D.vinculo(j.dados, j.perfil, j.vista, alvo, i)
                w.selecionado = j.selecao == (alvo, i)
                if alvo == "botoes":
                    alt = a and a["tipo"] == "alternar"
                    w.alt = j.alternancias.get((j.perfil, j.vista, i), 0) + 1 if alt else None
                    longo = D.acao(j.dados, (D.vinculo_cru(j.dados, j.perfil, j.vista, alvo, i) or {}).get("longo"))
                    w.setToolTip(tr("Ao segurar: {nome}", nome=tr(longo["nome"])) if longo else "")
                w.definir(nome=tr(a["nome"]) if a else tr("Livre"), ic=a["icone"] if a else None)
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
        for p, v, raw in zip(self.pots, s["pots"], s.get("raw") or [None] * len(s["pots"])):
            bruto = raw if self.j.modo_teste else None
            if abs(p.valor - v) > 0.002 or p.bruto != bruto:
                p.bruto = bruto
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
        botoes = QWidget()
        hb = QHBoxLayout(botoes)
        hb.setContentsMargins(0, 0, 0, 0)
        importar = botao(" " + tr("Importar"), icone="import")
        importar.clicked.connect(self.importar)
        novo = botao(tr("+ Novo perfil"), primario=True)
        novo.clicked.connect(self.novo)
        hb.addWidget(importar)
        hb.addWidget(novo)
        h, *_ = cabecalho(tr("Perfis"), tr("Cada perfil guarda 4 camadas, trocadas pelo MODE do deck."), botoes)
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
            col.addWidget(rotulo(tr("Editado hoje") if ed == D.hoje() else
                                 tr("Editado {data}", data="/".join(reversed(ed.split("-")))), "sub2"))
            if p.get("programas"):
                col.addWidget(rotulo(tr("Ativa com: {programas}", programas=", ".join(p["programas"])), "sub2"))
        topo.addLayout(col, 1)
        if ativo:
            topo.addWidget(rotulo(tr("Ativo"), "badge"), 0, Qt.AlignTop)
        elif self.renomeando != nome:
            usar = botao(tr("Usar"))
            usar.clicked.connect(lambda: j.trocar_perfil(nome))
            topo.addWidget(usar, 0, Qt.AlignTop)
        v.addLayout(topo)
        v.addSpacing(12)
        chips = QHBoxLayout()
        chips.setSpacing(6)
        for c, cam in enumerate(p["camadas"]):
            n = sum(1 for x in cam["pots"] + cam["botoes"] if x)
            chip = rotulo(tr("Camada {n}", n=c + 1), "chip" if n else "chipcinza")
            chip.setToolTip(tr("{n} pots e botões configurados", n=n))
            chips.addWidget(chip)
        chips.addStretch()
        v.addLayout(chips)
        v.addStretch()
        rod = QHBoxLayout()
        rod.setSpacing(4)
        if self.renomeando == nome:
            rod.addStretch()
            canc, ok = botao(tr("Cancelar")), botao(tr("Salvar"), primario=True)
            canc.clicked.connect(lambda: self._renomear_em(None))
            ok.clicked.connect(lambda: self.renomear(nome, campo.text()))
            rod.addWidget(canc)
            rod.addWidget(ok)
        else:
            for ic, dica, f_ in (("pencil", tr("Renomear"), lambda: self._renomear_em(nome)),
                                 ("copy", tr("Duplicar"), lambda: self.duplicar(nome)),
                                 ("app", tr("Programas que ativam este perfil sozinho"), lambda: self.programas(nome)),
                                 ("export", tr("Exportar para um arquivo .json"), lambda: self.exportar(nome)),
                                 ("trash", tr("Excluir") if not ativo else tr("O perfil ativo não pode ser excluído"),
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
            QMessageBox.warning(self, tr("Perfis"), tr("Já existe um perfil chamado “{nome}”.", nome=nome))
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
            for a in d["acoes"]:  # "ir para o perfil X" segue o nome novo
                if a["tipo"] == "perfil" and a["valor"] == antigo:
                    a["valor"] = novo
            if self.j.perfil == antigo:
                self.j.perfil = novo
            self.j.salvar()
        self.renomeando = None
        self.j.atualizar_tudo()

    def novo(self):
        nome, ok = QInputDialog.getText(self, tr("Novo perfil"), tr("Nome do perfil:"))
        nome = ok and self._nome_valido(nome)
        if nome:
            D.novo_perfil(self.j.dados, nome, self.j.modelo)
            self.j.trocar_perfil(nome)

    def programas(self, nome):
        p = self.j.dados["perfis"][nome]
        texto, ok = QInputDialog.getText(
            self, tr("Perfil por programa"), tr("Quando um destes programas estiver em foco, este perfil é ativado.\n"
                                         "Separe com vírgula (ex.: resolve, premiere). Vazio desliga."), text=", ".join(p.get("programas", [])))
        if ok:
            p["programas"] = [x.strip().lower() for x in texto.split(",") if x.strip()]
            self.j.salvar()
            self.j.atualizar_foco()
            self.atualizar()

    def exportar(self, nome):
        caminho = QFileDialog.getSaveFileName(self, tr("Exportar perfil"), f"{nome}.ejdeck.json",
                                              tr("Perfil do EJ//DECK (*.json)"))[0]
        if caminho:
            import json
            with open(caminho, "w", encoding="utf-8") as f:
                json.dump(D.exportar_perfil(self.j.dados, nome), f, indent=2, ensure_ascii=False)
            QMessageBox.information(self, tr("Exportar perfil"), tr("Perfil “{nome}” salvo em {caminho}.", nome=nome,
                                                                     caminho=caminho))

    def importar(self):
        caminho = QFileDialog.getOpenFileName(self, tr("Importar perfil"), "", tr("Perfil do EJ//DECK (*.json)"))[0]
        if not caminho:
            return
        import json
        try:
            with open(caminho, encoding="utf-8") as f:
                obj = json.load(f)
            perigosas = D.acoes_perigosas(obj)
            if perigosas:  # perfil de outra pessoa pode rodar qualquer coisa no seu computador
                lista = "\n".join(f"• {n} ({t}): {v[:80]}" for n, t, v in perigosas)
                if QMessageBox.warning(self, tr("Importar perfil"), tr("Este perfil tem ações que rodam comandos ou abrem "
                                       "programas no seu computador:\n\n{lista}\n\nSó importe se confia em quem mandou. "
                                       "Importar?", lista=lista), QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                    return
            nome = D.importar_perfil(self.j.dados, obj)
        except (OSError, ValueError) as e:  # json.JSONDecodeError é ValueError
            QMessageBox.warning(self, tr("Importar perfil"), tr("Não deu para importar: {erro}", erro=e))
            return
        self.j.salvar()
        self.j.atualizar_foco()
        modelo = self.j.dados["perfis"][nome]["modelo"]
        outro = "" if modelo == self.j.modelo else tr("\nEle é do {modelo} e aparece quando esse deck for conectado.",
                                                      modelo=dk.MODELOS.get(modelo, modelo))
        QMessageBox.information(self, tr("Importar perfil"), tr("Perfil “{nome}” importado.", nome=nome) + outro)
        self.j.atualizar_tudo()

    def duplicar(self, nome):
        n, novo = 2, tr("{nome} (cópia)", nome=nome)
        while novo in self.j.dados["perfis"]:
            novo, n = tr("{nome} (cópia {n})", nome=nome, n=n), n + 1
        p = copy.deepcopy(self.j.dados["perfis"][nome])
        p["editado"] = D.hoje()
        self.j.dados["perfis"][novo] = p
        self.j.salvar()
        self.atualizar()

    def excluir(self, nome):
        if nome == self.j.perfil:
            return
        if QMessageBox.question(self, tr("Excluir perfil"), tr("Excluir o perfil “{nome}”? Isso não pode ser desfeito.",
                                                                nome=nome)) == QMessageBox.Yes:
            del self.j.dados["perfis"][nome]
            self.j.salvar()
            self.atualizar()


class PaginaAcoes(Pagina):
    def __init__(self, j):
        super().__init__(j)
        botoes = QWidget()
        hb = QHBoxLayout(botoes)
        hb.setContentsMargins(0, 0, 0, 0)
        sons = botao(tr(" Adicionar sons"), icone="music")
        sons.setToolTip(tr("Escolha vários arquivos de áudio de uma vez; cada um vira uma ação na aba Sons"))
        sons.clicked.connect(lambda: j.adicionar_sons(self) and self.atualizar())
        nova = botao(tr("+ Nova ação"), primario=True)
        nova.clicked.connect(lambda: j.nova_acao(ao_criar=lambda _: self.atualizar()))
        hb.addWidget(sons)
        hb.addWidget(nova)
        h, *_ = cabecalho(tr("Ações"), tr("As ações prontas e as que você criou. Escolha qual usar clicando num pot ou botão "
                                         "do Deck."), botoes)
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
        acoes = sorted(self.j.dados["acoes"], key=lambda a: (a["id"] in self.prontas, a["alvo"], tr(a["nome"]).lower()))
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
            col.addWidget(rotulo(tr(a["nome"]), "item"))
            col.addWidget(rotulo(descricao(a), "sub2"))
            h.addLayout(col, 1)
            h.addWidget(rotulo("Pot" if a["alvo"] == "pot" else tr("Botão"), "chipcinza"))
            if a["id"] in self.prontas:
                h.addWidget(rotulo(tr("Pronta"), "chipcinza"))
            else:
                ed, ex = botao_icone("pencil", tr("Editar")), botao_icone("trash", tr("Excluir"))
                ed.clicked.connect(lambda _=False, a=a: self.j.nova_acao(a["alvo"], a, lambda _: self.j.atualizar_tudo()))
                ex.clicked.connect(lambda _=False, a=a: self.excluir(a))
                h.addWidget(ed)
                h.addWidget(ex)
            self.lista.addWidget(f)
        self.lista.addStretch()

    def excluir(self, a):
        if QMessageBox.question(self, tr("Excluir ação"), tr("Excluir “{nome}”? Os pots e botões que usam essa ação "
                                                            "ficam livres.", nome=a["nome"])) == QMessageBox.Yes:
            D.remover_acao(self.j.dados, a["id"])
            self.j.salvar()
            self.j.atualizar_tudo()


class PaginaConfig(Pagina):
    def __init__(self, j):
        super().__init__(j)
        h, *_ = cabecalho(tr("Configurações"), tr("Aparência, sistema e o deck conectado."))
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
        v = self.cartao(tr("Aparência"))
        v.addWidget(rotulo(tr("TEMA"), "secao"))
        temas = QHBoxLayout()
        for chave, nome, ic, cores in (("escuro", tr("Escuro"), "moon", ("#1E1E1E", "#26262A")),
                                       ("claro", tr("Claro"), "sun", ("#F5F5F7", "#FFFFFF")),
                                       ("sistema", tr("Sistema"), "monitor", ("#1E1E1E", "#F5F5F7"))):
            c = W.CartaoTema(nome, ic, cores)
            c.setChecked(cfg["tema"] == chave)
            c.clicked.connect(lambda _=False, k=chave: self._mudar("tema", k))
            temas.addWidget(c)
        temas.addStretch()
        v.addLayout(temas)
        v.addSpacing(6)
        v.addWidget(rotulo(tr("COR DE DESTAQUE"), "secao"))
        cores = QHBoxLayout()
        cores.setSpacing(6)
        prontas = [c for _, c in W.CORES_PRONTAS]
        for nome, cor in W.CORES_PRONTAS:
            b = W.BolinhaCor(cor)
            b.setToolTip(tr(nome))
            b.setChecked(cfg["destaque"].upper() == cor)
            b.clicked.connect(lambda _=False, c=cor: self._mudar("destaque", c))
            cores.addWidget(b)
        mais = W.BolinhaCor(None)
        mais.setToolTip(tr("Cor personalizada"))
        cores.addWidget(mais)
        cores.addStretch()
        amostra = QLabel()
        amostra.setFixedSize(22, 22)
        hexa = QLineEdit(cfg["destaque"] if cfg["destaque"].upper() not in prontas else "")
        hexa.setPlaceholderText("#RRGGBB")
        hexa.setFixedWidth(110)
        aplicar = botao(tr("Aplicar"))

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
        v.addSpacing(6)
        v.addWidget(rotulo(tr("IDIOMA"), "secao"))
        idioma = combo([("Português", "pt"), ("English", "en")], i18n.IDIOMA)
        idioma.currentIndexChanged.connect(lambda _: self._idioma(idioma.currentData()))
        v.addWidget(idioma, 0, Qt.AlignLeft)

        # --- sistema ---
        v = self.cartao(tr("Sistema"))
        opcoes = [
                ("iniciarComPC", "power", tr("Iniciar com o PC"), tr("Abre o EJ//DECK quando você entra no sistema")),
                ("fecharParaBandeja", "tray", tr("Fechar para a bandeja"),
                 tr("O X esconde a janela e o deck continua funcionando")),
                ("permitirNotificacoes", "bell", tr("Permitir notificações"),
                 tr("Liga os pop-ups das ações marcadas com notificação")),
                ("notificarCamada", "layers", tr("Avisar ao trocar de camada"),
                 tr("Mostra um pop-up com a camada nova quando você aperta MODE")),
                ("shiftFino", "dial", tr("SHIFT faz ajuste fino"), tr("Segurando SHIFT, o pot anda devagar em vez de travar")),
                ("retomarPot", "volume", tr("Retomar o pot sem pulo"),
                 tr("Ao trocar de camada, o pot só volta a agir quando passa pelo valor que tinha")),
                ("ledMicMudo", "micoff", tr("LED SHIFT pisca com o microfone mudo"), tr("Só no firmware v2")),
                ("buscarAtualizacoes", "replay", tr("Buscar atualizações"),
                 tr("Ao abrir e a cada 6 horas, procura uma versão nova no GitHub")),
                ("atualizarSozinho", "import", tr("Atualizar sozinho"),
                 tr("Ao abrir, instala a versão nova sem perguntar (instalador do Windows e AppImage)"))]
        if atualizar.instalacao() == "appimage":  # o instalador do Windows já põe no Menu Iniciar
            opcoes.insert(1, ("menuApp", "app", tr("Mostrar no menu de aplicativos"),
                              tr("Atalho com a logo no menu iniciar, apontando para este AppImage")))
        for chave, ic, titulo, desc in opcoes:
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

        # --- OBS ---
        v = self.cartao("OBS")
        v.addWidget(rotulo(tr("Para as ações de OBS. No OBS, ligue Ferramentas > Configurações do servidor WebSocket."),
                           "sub2"))
        o = cfg["obs"]
        campos = {}
        h = QHBoxLayout()
        for chave, rot, larg in (("host", tr("Endereço"), 160), ("porta", tr("Porta"), 80), ("senha", tr("Senha"), 180)):
            col = QVBoxLayout()
            col.setSpacing(4)
            col.addWidget(rotulo(rot.upper(), "secao"))
            campos[chave] = QLineEdit(str(o[chave]))
            campos[chave].setFixedWidth(larg)
            col.addWidget(campos[chave])
            h.addLayout(col)
        campos["senha"].setEchoMode(QLineEdit.Password)
        testar = botao(tr("Salvar e testar"))
        testar.clicked.connect(lambda: self._salvar_obs(campos))
        h.addWidget(testar, 0, Qt.AlignBottom)
        h.addStretch()
        v.addLayout(h)

        # --- dispositivo ---
        v = self.cartao(tr("Dispositivo"))
        i = j.info
        linhas = [(tr("App"), VERSAO if VERSAO == "dev" else f"v{VERSAO}"),
                  (tr("Modelo"), f"{dk.MODELOS.get(i['modelo'], i['modelo'])} ({i['modelo']})" if i else "—"),
                  ("Firmware", f"v{i['versao']}" if i else "—"), (tr("Porta"), i["porta"] if i else "—")]
        for rot, val in linhas:
            h = QHBoxLayout()
            r = rotulo(rot, "sub")
            r.setFixedWidth(90)
            h.addWidget(r)
            h.addWidget(rotulo(val, "item"), 1)
            v.addLayout(h)
        h = QHBoxLayout()
        cal = botao(" " + tr("Calibrar pots"), icone="dial")
        cal.clicked.connect(j.calibrar)
        fw = botao(tr("Gravando…") if j.gravando else tr("Gravar firmware"))
        fw.setEnabled(not j.gravando)
        fw.clicked.connect(j.gravar_firmware)
        att = botao(tr("Buscar atualização"))
        att.clicked.connect(lambda: j.buscar_atualizacao("manual"))
        h.addWidget(cal)
        h.addWidget(fw)
        h.addWidget(att)
        if not dk.WINDOWS:
            perm = botao(tr("Instalar permissões (Linux)"))
            perm.setToolTip(tr("Instala a regra udev que libera a porta do deck e o teclado virtual sem sudo"))
            perm.clicked.connect(self.instalar_permissoes)
            h.addWidget(perm)
        h.addStretch()
        v.addLayout(h)
        if sistema.ERROS:
            v.addWidget(rotulo(tr("PROBLEMAS"), "secao"))
            for e in sistema.ERROS[-5:]:
                l = rotulo(e, "sub2")
                l.setWordWrap(True)
                v.addWidget(l)
        self.col.addStretch()

    def _mudar(self, chave, valor):
        cfg = self.j.cfg
        if chave in ("iniciarComPC", "menuApp"):
            try:
                if chave == "iniciarComPC":
                    sistema.iniciar_com_pc(valor)
                else:
                    sistema.no_menu(valor, ICONE_PNG)
            except OSError as e:
                QMessageBox.warning(self, tr("Sistema"), tr("Não deu para mudar: {erro}", erro=e))
                valor = not valor
        cfg[chave] = valor
        self.j.salvar()
        if chave in ("tema", "destaque"):
            self.j.aplicar_tema()
        elif chave in ("iniciarComPC", "menuApp"):
            self.atualizar()

    def _idioma(self, idioma):
        if idioma == i18n.IDIOMA:
            return
        self.j.cfg["idioma"] = idioma
        self.j.salvar()
        i18n.definir(idioma)  # o aviso já sai no idioma novo
        QMessageBox.information(self, tr("Idioma"), tr("O EJ//DECK vai reiniciar para trocar o idioma."))
        self.j.reiniciar()

    def _salvar_obs(self, campos):
        porta = campos["porta"].text().strip()
        if not porta.isdigit():
            QMessageBox.warning(self, "OBS", tr("A porta é um número (o padrão do OBS é 4455)."))
            return
        # update no mesmo dict: o cliente do OBS guarda a referência
        self.j.cfg["obs"].update(host=campos["host"].text().strip() or "localhost", porta=int(porta),
                                 senha=campos["senha"].text())
        self.j.salvar()
        self.j.obs.desconectar()
        self.j.obs.enviar("GetVersion")

    def instalar_permissoes(self):
        regra = dk.get_resource_path(os.path.join("packaging", "linux", "60-ejdeck.rules"))
        import subprocess
        if QMessageBox.question(self, tr("Permissões"), tr(
                "Isto instala uma regra do sistema (pede sua senha) que libera a porta "
                "do deck e o teclado virtual /dev/uinput para o seu usuário.\nCom o /dev/uinput, qualquer "
                "programa seu pode simular teclado e mouse. Continuar?")) != QMessageBox.Yes:
            return
        # o texto da regra vai pela entrada padrão: no AppImage o arquivo está num ponto FUSE que só o usuário lê,
        # e o root do pkexec levava "acesso negado" ao tentar copiar dali
        with open(regra, encoding="utf-8") as f:
            texto = f.read()
        r = subprocess.run(["pkexec", "sh", "-c", "umask 022 && cat > /etc/udev/rules.d/60-ejdeck.rules && "
                            "udevadm control --reload && udevadm trigger"], input=texto, capture_output=True, text=True)
        if r.returncode == 0:
            QMessageBox.information(self, tr("Permissões"), tr("Regra instalada. Desconecte e conecte o deck de novo."))
        else:
            QMessageBox.warning(self, tr("Permissões"), tr("Não instalou: {erro}", erro=r.stderr.strip() or tr("cancelado")))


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
        self.longo = (D.vinculo_cru(j.dados, self.perfil, self.vista, alvo, i) or {}).get("longo")
        self.modo = "toque"  # nos botões a grade escolhe a ação do toque ou a de segurar
        self.aba = D.aba(atual) if atual else D.ABAS[self.tipo_alvo][0]
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 22)
        v.setSpacing(0)
        topo = QHBoxLayout()
        topo.addWidget(rotulo(f"Pot {i + 1}" if alvo == "pots" else tr("Botão {n}", n=i + 1), "titulo2"))
        topo.addStretch()
        fechar = com_icone(QPushButton(), "close", "text2", 18)
        fechar.setProperty("k", "fechar")
        fechar.clicked.connect(self.fechar)
        topo.addWidget(fechar)
        v.addLayout(topo)
        v.addSpacing(8)
        v.addWidget(rotulo(tr("Camada {n}", n=self.vista + 1), "chip"), 0, Qt.AlignLeft)
        v.addSpacing(16)
        if alvo == "botoes":
            modos = QHBoxLayout()
            modos.setSpacing(6)
            grupo = QButtonGroup(self)
            self.bt_modo = {}
            for modo, dica in (("toque", tr("Roda assim que o botão é apertado")),
                               ("segurar", tr("Roda quando o botão fica apertado por mais de meio segundo"))):
                b = QPushButton()
                b.setProperty("k", "modo")
                b.setCheckable(True)
                b.setChecked(modo == self.modo)
                b.setToolTip(dica)
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _=False, m=modo: self._modo(m))
                grupo.addButton(b)
                modos.addWidget(b, 1)
                self.bt_modo[modo] = b
            v.addLayout(modos)
            v.addSpacing(12)
            self._rotular_modos()
        self.busca = QLineEdit()
        self.busca.setPlaceholderText(tr("Buscar ação…"))
        self.busca.addAction(W.icone("search", T["text3"], 18), QLineEdit.LeadingPosition)
        self.busca.textChanged.connect(self.montar)
        v.addWidget(self.busca)
        v.addSpacing(12)
        # abas: Volume/Edição/Sistema nos pots, Geral/Apps/Teclas nos botões
        abas = QHBoxLayout()
        abas.setSpacing(6)
        self.grupo_abas = QButtonGroup(self)
        for nome in D.ABAS[self.tipo_alvo]:
            b = QPushButton(tr(nome))
            b.setProperty("k", "chip")
            b.setProperty("aba", nome)
            b.setCheckable(True)
            b.setChecked(nome == self.aba)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, n=nome: self._aba(n))
            self.grupo_abas.addButton(b)
            abas.addWidget(b)
        abas.addStretch()
        v.addLayout(abas)
        v.addSpacing(12)
        v.addWidget(rotulo(tr("AÇÕES"), "secao"))
        v.addSpacing(8)
        conteudo = QWidget()
        self.grade = QGridLayout(conteudo)
        self.grade.setContentsMargins(0, 0, 4, 0)
        self.grade.setSpacing(8)
        self.grade.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        v.addWidget(rolagem(conteudo), 1)
        v.addSpacing(12)
        titulo = tr("Mostrar pop-up ao girar") if alvo == "pots" else tr("Mostrar pop-up ao usar")
        desc = tr("Mostra o valor enquanto o pot se move") if alvo == "pots" else tr("Aparece no canto da tela a cada clique")
        card, self.tg_popup = cartao_popup(titulo, desc, popup)
        v.addWidget(card)
        v.addSpacing(12)
        rod = QHBoxLayout()
        rod.addStretch()
        canc, salvar = botao(tr("Cancelar")), botao(tr("Salvar"), primario=True)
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

    def _modo(self, modo):
        self.modo = modo
        self.montar()

    def _rotular_modos(self):
        for modo, rot, aid in (("toque", tr("Ao tocar"), self.sel), ("segurar", tr("Ao segurar"), self.longo)):
            a = D.acao(self.j.dados, aid)
            b = self.bt_modo[modo]
            nome = b.fontMetrics().elidedText(tr(a["nome"]) if a else tr("Nada"), Qt.ElideRight, 150)
            b.setText(f"{rot.upper()}\n{nome}")

    def _marcada(self):
        return self.longo if self.modo == "segurar" else self.sel

    def visiveis(self):
        q = self.busca.text().strip().lower()
        for a in self.j.dados["acoes"]:
            if a["alvo"] != self.tipo_alvo or (a["id"] == "vol-foco" and not dk.WINDOWS):
                continue
            if self.modo == "segurar" and a["tipo"] == "alternar":
                continue  # o alternar guarda estado por botão; no toque e no segurar ao mesmo tempo se confundiria
            if q:
                if q in tr(a["nome"]).lower():
                    yield a
            elif D.aba(a) == self.aba:
                yield a
        if self.alvo == "pots" and (q or self.aba == "Volume"):  # programas abertos que ainda não têm ação
            ja = {a["valor"] for a in self.j.dados["acoes"] if a["tipo"] == "volume"}
            for nome in self.abertos:
                if nome not in ja and (not q or q in nome):
                    yield {"id": f"prog:{nome}", "nome": nome.capitalize(), "icone": "app", "popupPadrao": False}

    def montar(self):
        limpar(self.grade)
        for k, a in enumerate(self.visiveis()):
            c = W.CardAcao(tr(a["nome"]), a["icone"])
            c.setChecked(a["id"] == self._marcada())
            c.clicked.connect(lambda _=False, a=a: self.escolher(a))
            self.grade.addWidget(c, k // 3, k % 3)
        k = self.grade.count()
        nova = W.CardAcao(tr("Nova ação"), "plus", nova=True)
        nova.clicked.connect(lambda: self.j.nova_acao(self.tipo_alvo, None, self.criada))
        self.grade.addWidget(nova, k // 3, k % 3)
        if self.alvo == "botoes" and self.aba == "Sons":  # vários arquivos de uma vez
            varios = W.CardAcao(tr("Adicionar sons"), "music", nova=True)
            varios.clicked.connect(self._adicionar_sons)
            self.grade.addWidget(varios, (k + 1) // 3, (k + 1) % 3)

    def _adicionar_sons(self):
        ids = self.j.adicionar_sons(self)
        if len(ids) == 1:
            self.criada(ids[0])  # um só: já fica escolhido
        else:
            self.montar()

    def escolher(self, a):
        novo = None if a["id"] == self._marcada() else a["id"]  # clicar de novo no marcado deixa livre
        self._definir(novo, a)
        self.montar()

    def _definir(self, aid, a):
        if self.modo == "segurar":
            self.longo = aid
        else:
            if aid and not self.sel:
                self.tg_popup.setChecked(a.get("popupPadrao", False))
            self.sel = aid
        if self.alvo == "botoes":
            self._rotular_modos()

    def criada(self, aid):
        a = D.acao(self.j.dados, aid)
        self._definir(aid, a)
        self.aba = D.aba(a)
        for b in self.grupo_abas.buttons():
            b.setChecked(b.property("aba") == self.aba)
        self.busca.clear()
        self.montar()

    def salvar(self):
        j = self.j
        p = j.dados["perfis"].get(self.perfil)
        if not p or self.i >= len(p["camadas"][self.vista][self.alvo]):
            self.fechar()  # o perfil foi renomeado/trocado enquanto a gaveta estava aberta
            return
        j.guardar_para_desfazer()
        if self.sel and self.sel.startswith("prog:"):  # programa aberto: vira uma ação de volume de verdade
            self.sel = D.acao_volume(j.dados, self.sel[5:])
        lista = p["camadas"][self.vista][self.alvo]
        lista[self.i] = {"acao": self.sel, "popup": self.tg_popup.isChecked()} if self.sel or self.longo else None
        if self.longo:
            lista[self.i]["longo"] = self.longo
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
        self.setFixedSize(520, 664)
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 24, 28, 24)
        v.setSpacing(0)
        topo = QHBoxLayout()
        topo.addWidget(rotulo(tr("Editar ação") if acao else tr("Nova ação"), "titulo2"))
        topo.addStretch()
        fechar = com_icone(QPushButton(), "close", "text2", 18)
        fechar.setProperty("k", "fechar")
        fechar.clicked.connect(self.fechar)
        topo.addWidget(fechar)
        v.addLayout(topo)
        v.addSpacing(14)
        if not alvo and not acao:
            v.addWidget(rotulo(tr("PARA"), "secao"))
            v.addSpacing(6)
            v.addLayout(self._chips([("botao", tr("Botão")), ("pot", "Pot")], self.alvo, self._mudar_alvo))
            v.addSpacing(12)
        v.addWidget(rotulo(tr("NOME"), "secao"))
        v.addSpacing(6)
        self.nome = QLineEdit(acao["nome"] if acao else "")
        self.nome.setPlaceholderText(tr("Ex.: Mutar mic"))
        v.addWidget(self.nome)
        v.addSpacing(14)
        v.addWidget(rotulo(tr("ÍCONE"), "secao"))
        v.addSpacing(6)
        icones = QGridLayout()
        icones.setSpacing(6)
        self.grupo_ic = QButtonGroup(self)
        escolhido = acao["icone"] if acao else ICONES_NOVA_ACAO[0]
        lista = ([escolhido] if escolhido not in ICONES_NOVA_ACAO else []) + ICONES_NOVA_ACAO
        for k, nome in enumerate(lista[:24]):
            b = BotaoIcone(nome)
            b.setChecked(nome == escolhido)
            self.grupo_ic.addButton(b)
            icones.addWidget(b, k // 12, k % 12)
        icones.setColumnStretch(12, 1)
        v.addLayout(icones)
        v.addSpacing(14)
        v.addWidget(rotulo(tr("O QUE FAZ"), "secao"))
        v.addSpacing(6)
        self.area_tipo = QVBoxLayout()
        v.addLayout(self.area_tipo)
        v.addSpacing(10)
        self.campos = QStackedWidget()
        self.campos.setFixedHeight(128)
        v.addWidget(self.campos)
        v.addSpacing(6)
        self.erro = rotulo("", "sub2")
        self.erro.setStyleSheet("color: #EF4444;")
        v.addWidget(self.erro)
        v.addStretch()
        card, self.tg_popup = cartao_popup(tr("Mostrar pop-up ao usar"), tr("Valor inicial ao escolher esta ação"),
                                           bool(acao and acao.get("popupPadrao")))
        v.addWidget(card)
        v.addSpacing(16)
        rod = QHBoxLayout()
        rod.addStretch()
        canc, ok = botao(tr("Cancelar")), botao(tr("Salvar") if acao else tr("Criar ação"), primario=True)
        canc.clicked.connect(self.fechar)
        ok.clicked.connect(self.criar)
        rod.addWidget(canc)
        rod.addWidget(ok)
        v.addLayout(rod)
        self._montar_tipos(acao["tipo"] if acao else None)

    def _chips(self, opcoes, atual, ao_mudar):
        h = QGridLayout()  # 5 por linha: os 10 tipos de botão ocupam duas
        h.setSpacing(6)
        grupo = QButtonGroup(self)
        for k, (chave, nome) in enumerate(opcoes):
            b = QPushButton(nome)
            b.setProperty("k", "chip")
            b.setCheckable(True)
            b.setChecked(chave == atual)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, c=chave: ao_mudar(c))
            grupo.addButton(b)
            h.addWidget(b, k // 5, k % 5)
        h.setColumnStretch(5, 1)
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
        self.area_tipo.addLayout(self._chips([(c, tr(n)) for c, n in tipos], self.tipo, self._mudar_tipo))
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
                campo.setPlaceholderText(tr("Caminho do programa ou comando"))
                procurar = botao(tr("Procurar"))
                procurar.clicked.connect(lambda _=False, c=campo: self._procurar(c))
                h.addWidget(campo, 1)
                h.addWidget(procurar)
                lay.addLayout(h)
                self.widgets[chave] = campo
            elif chave == "texto":
                self.widgets[chave] = QPlainTextEdit(v or "")
                self.widgets[chave].setPlaceholderText(tr("Texto que será digitado"))
                lay.addWidget(self.widgets[chave])
            elif chave == "volume":
                campo = QLineEdit(v or "")
                campo.setPlaceholderText(tr("Ex.: spotify   ou   discord, teamspeak"))
                lay.addWidget(campo)
                lay.addWidget(rotulo(tr("Vale todo programa cujo nome contenha o texto. Separe vários com vírgula."), "sub2"))
                self.widgets[chave] = campo
            elif chave in ("site", "comando"):
                campo = QLineEdit(v or "")
                campo.setPlaceholderText(tr("Ex.: youtube.com/@canal") if chave == "site" else tr("Ex.: notify-send \"Oi\""))
                lay.addWidget(campo)
                lay.addWidget(rotulo(tr("Abre no navegador padrão.") if chave == "site" else
                                     tr("Roda no shell do sistema; a 1ª linha da saída vai para o pop-up."), "sub2"))
                self.widgets[chave] = campo
            elif chave == "macro":
                self.widgets[chave] = QPlainTextEdit(v or "")
                self.widgets[chave].setPlaceholderText(tr("Um passo por linha:\ntecla ctrl+c\nespera 200\ntexto Olá\n"
                                                          "abrir obs\nsite github.com"))
                lay.addWidget(self.widgets[chave])
            elif chave == "alternar":
                botoes = [(tr(a["nome"]), a["id"]) for a in self.j.dados["acoes"] if a["alvo"] == "botao"
                          and a["tipo"] != "alternar" and not (self.acao and a["id"] == self.acao["id"])]
                pares = [combo(botoes, v[k] if v else None) for k in range(2)]
                for rot, c in zip((tr("1º aperto"), tr("2º aperto")), pares):
                    h = QHBoxLayout()
                    r = rotulo(rot, "sub2")
                    r.setFixedWidth(80)
                    h.addWidget(r)
                    h.addWidget(c, 1)
                    lay.addLayout(h)
                lay.addWidget(rotulo(tr("O botão no deck desenhado mostra 1 ou 2: qual vem no próximo aperto."), "sub2"))
                self.widgets[chave] = pares
            elif chave == "perfil":
                nomes = D.perfis_do_modelo(self.j.dados, self.j.modelo)
                self.widgets[chave] = combo([(tr("Próximo perfil"), "+1"), (tr("Perfil anterior"), "-1")] +
                                            [(n, n) for n in nomes], v)
                lay.addWidget(self.widgets[chave])
            elif chave == "camada":
                self.widgets[chave] = combo([(tr("Camada {n}", n=c + 1), c) for c in range(4)], v)
                lay.addWidget(self.widgets[chave])
                lay.addWidget(rotulo(tr("Pula direto para a camada, sem passar pelo MODE."), "sub2"))
            elif chave == "obs":
                req = combo([(tr(nome), r) for r, (nome, _, _) in D.OBS_REQUISICOES.items()], v and v["req"])
                nome = QLineEdit((v or {}).get("nome", ""))
                nome.setPlaceholderText(tr("Nome da cena ou da fonte, igual ao do OBS"))
                req.currentIndexChanged.connect(
                    lambda _=0, r=req, n=nome: n.setEnabled(D.OBS_REQUISICOES[r.currentData()][2]))
                nome.setEnabled(D.OBS_REQUISICOES[req.currentData()][2])
                lay.addWidget(req)
                lay.addWidget(nome)
                self.widgets[chave] = (req, nome)
            elif chave == "som":
                v = v or {}
                h = QHBoxLayout()
                arq = QLineEdit(v.get("arquivo", ""))
                arq.setPlaceholderText(tr("Arquivo de áudio (mp3, wav, ogg, flac…)"))
                procurar, ouvir = botao(tr("Procurar")), botao("", icone="play")
                ouvir.setToolTip(tr("Ouvir"))
                procurar.clicked.connect(lambda _=False, c=arq: self._procurar_som(c))
                h.addWidget(arq, 1)
                h.addWidget(procurar)
                h.addWidget(ouvir)
                lay.addLayout(h)
                h2 = QHBoxLayout()
                vol = QSlider(Qt.Horizontal)
                vol.setRange(0, 100)
                vol.setValue(v.get("volume", 100))
                rot_vol = rotulo("", "sub2")
                rot_vol.setFixedWidth(40)
                vol.valueChanged.connect(lambda x, rv=rot_vol: rv.setText(f"{x}%"))
                rot_vol.setText(f"{vol.value()}%")
                modo = combo([(tr(t), k) for k, t in som.MODOS], v.get("modo", "reiniciar"))
                h2.addWidget(rotulo(tr("Volume"), "sub2"))
                h2.addWidget(vol, 1)
                h2.addWidget(rot_vol)
                h2.addWidget(modo, 1)
                lay.addLayout(h2)
                h3 = QHBoxLayout()
                lista = som.saidas()
                saida = combo([(tr("Saída padrão"), "")] + lista, v.get("saida", ""))
                saida2 = combo([(tr("Também tocar em: nada"), "")] + [(tr("Também em: {nome}", nome=n), i) for n, i in lista],
                               v.get("saida2", ""))
                saida2.setToolTip(tr("Uma segunda saída, por exemplo um cabo virtual para quem está na chamada ouvir"))
                h3.addWidget(saida, 1)
                h3.addWidget(saida2, 1)
                lay.addLayout(h3)
                self.widgets[chave] = (arq, vol, modo, saida, saida2)
                ouvir.clicked.connect(lambda: self._ouvir())
            elif chave == "editor":
                dir_, esq = CapturaTeclas(v[0] if v else ""), CapturaTeclas(v[1] if v else "")
                for rot, c in ((tr("Girar para a direita"), dir_), (tr("Girar para a esquerda"), esq)):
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

    def _procurar_som(self, campo):
        caminho = QFileDialog.getOpenFileName(self, tr("Escolha o som"), "", tr(som.FILTRO) + ";;" + tr("Todos (*)"))[0]
        if caminho:
            campo.setText(caminho)
            if not self.nome.text().strip():  # sugere o nome do arquivo
                self.nome.setText(os.path.splitext(os.path.basename(caminho))[0][:40])

    def _ouvir(self):
        try:
            valor = self.valor()
        except ValueError as e:
            self.erro.setText(str(e))
            return
        if valor:
            self.j.sons.parar("previa")
            self.j.sons.tocar("previa", dict(valor, modo="reiniciar"))

    def _procurar(self, campo):
        filtro = tr("Programas (*.exe *.lnk *.bat);;Todos (*)") if dk.WINDOWS else tr("Todos (*)")
        caminho = QFileDialog.getOpenFileName(self, tr("Escolha o programa"), "", filtro)[0]
        if caminho:
            campo.setText(caminho)

    def valor(self):
        """Valor da ação no formato do JSON, ou None se faltar algo. ValueError com a explicação se estiver errado."""
        w = self.widgets[self.tipo]
        if self.tipo in ("perfil", "camada"):
            return w.currentData()
        if self.tipo == "alternar":
            par = [c.currentData() for c in w]
            if par[0] == par[1]:
                raise ValueError(tr("Escolha duas ações diferentes."))
            return par if all(par) else None
        if self.tipo == "obs":
            req, nome = w[0].currentData(), w[1].text().strip()
            if D.OBS_REQUISICOES[req][2] and not nome:
                raise ValueError(tr("Escreva o nome da cena ou da fonte, igual ao do OBS."))
            return {"req": req, **({"nome": nome} if D.OBS_REQUISICOES[req][2] else {})}
        if self.tipo == "som":
            arq = w[0].text().strip()
            if not arq:
                return None
            if not (os.path.isfile(arq) and som.eh_audio(arq)):
                raise ValueError(tr("Escolha um arquivo de áudio que exista (mp3, wav, ogg, flac, m4a ou opus)."))
            return {"arquivo": arq, "volume": w[1].value(), "modo": w[2].currentData(), "saida": w[3].currentData(),
                    "saida2": w[4].currentData()}
        if self.tipo == "macro":
            texto = w.toPlainText()
            D.ler_macro(texto)  # valida já, para o erro aparecer aqui e não no deck
            return texto
        if self.tipo == "editor":
            d, e = w[0].text().strip(), w[1].text().strip()
            return [d, e] if d and e else None
        if self.tipo == "texto":
            return w.toPlainText() or None
        t = w.text().strip()
        return (t.lower() if self.tipo == "volume" else t) or None

    def criar(self):
        nome = self.nome.text().strip()
        try:
            valor = self.valor()
        except ValueError as e:
            self.erro.setText(str(e))
            return
        if not nome:
            self.erro.setText(tr("Dê um nome para a ação."))
            self.nome.setFocus()
            return
        if valor is None or valor == "":
            self.erro.setText(tr("Preencha o que a ação faz."))
            return
        d = self.j.dados
        a = {"id": self.acao["id"] if self.acao else D.id_livre(d, nome), "nome": nome,
             "icone": self.grupo_ic.checkedButton().nome, "tipo": self.tipo, "valor": valor, "alvo": self.alvo,
             "popupPadrao": self.tg_popup.isChecked()}
        a["aba"] = ({"volume": "Volume"}.get(self.tipo, "Edição") if self.alvo == "pot"
                    else {"obs": "Apps", "som": "Sons"}.get(self.tipo, "Geral"))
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


trava = None  # trava de instância única; reiniciar() a solta
ICONE_PNG = dk.get_resource_path(os.path.join("app", "icon.png"))


def integrar_appimage(cfg):
    """AppImage: põe (ou corrige, se o arquivo foi movido) o atalho do menu e o do início com o PC."""
    if atualizar.instalacao() != "appimage":
        return
    try:
        if cfg["menuApp"] and sistema.atalho_e_meu(sistema.MENU_LINUX):
            sistema.no_menu(True, ICONE_PNG)
        if cfg["iniciarComPC"] and sistema.atalho_e_meu(sistema.AUTOSTART_LINUX):
            sistema.iniciar_com_pc(True)
    except OSError as e:
        sistema._falhou(tr("Atalho do menu: {erro}", erro=str(e)))


def main():
    global trava
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # mesmo visual no Windows e no Linux, sem herdar o tema do sistema
    app.setApplicationName("EJ//DECK")
    app.setDesktopFileName("ejdeck")  # o KDE liga a janela ao ejdeck.desktop: logo certa na barra de tarefas
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(dk.get_resource_path(os.path.join("app", "icon.ico"))))
    f = app.font()
    if dk.WINDOWS:
        f.setFamily("Segoe UI")
    f.setPixelSize(13)
    app.setFont(f)
    automatico = "pt" if QLocale.system().name().startswith("pt") else "en"
    i18n.definir(automatico)  # para o aviso de "já está aberto", antes de ler a configuração
    os.makedirs(dk.PROFILE_DIR, exist_ok=True)
    trava = QLockFile(os.path.join(dk.PROFILE_DIR, "ejdeck.lock"))
    if not trava.tryLock(100):
        QMessageBox.information(None, "EJ//DECK", tr("O EJ//DECK já está aberto. Procure o ícone na bandeja."))
        return 0
    dados, aviso = D.carregar()
    i18n.definir(dados["config"]["idioma"] or automatico)
    W.aplicar_tema(dados["config"])
    j = Janela(dados)
    integrar_appimage(dados["config"])
    D.salvar(dados)
    if "--bandeja" not in sys.argv or not QSystemTrayIcon.isSystemTrayAvailable():
        j.show()
    if aviso:
        QMessageBox.warning(j, "EJ//DECK", aviso)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
