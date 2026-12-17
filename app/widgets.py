"""Tema, ícones e os widgets desenhados à mão do EJ//DECK (medidas em design/handoff/DESIGN.md)."""
import math

from PySide6.QtCore import (QByteArray, QEasingCurve, QMimeData, QPoint, QPointF, QPropertyAnimation, QRectF, QSize, Qt,
                            QTimer, Signal)
from PySide6.QtGui import (QBrush, QColor, QDrag, QFont, QGuiApplication, QLinearGradient, QPainter, QPen,
                           QPixmap)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QAbstractButton, QApplication, QFrame, QGraphicsDropShadowEffect, QLabel, QWidget)

from i18n import tr
from icones import ICONS
from som import EXTENSOES

# ---------------- tema ----------------
ESCURO = dict(bg="#1E1E1E", side="#17171A", card="#26262A", card2="#2F2F34", line="#3A3A40", text="#FFFFFF",
              text2="#A3A3AD", text3="#6E6E78", drawer="#202024", popup="#2A2A30")
CLARO = dict(bg="#F5F5F7", side="#EBEBF0", card="#FFFFFF", card2="#EDEDF2", line="#DADAE2", text="#1E1E1E",
             text2="#55555F", text3="#8A8A94", drawer="#FAFAFC", popup="#FFFFFF")
CORES_PRONTAS = [("Roxo", "#9D4EDD"), ("Azul", "#3B82F6"), ("Ciano", "#06B6D4"), ("Verde", "#22C55E"),
                 ("Âmbar", "#F59E0B"), ("Laranja", "#F97316"), ("Rosa", "#EC4899"), ("Vermelho", "#EF4444")]
T = {}
_com_icone = []  # (botão, ícone, token de cor, tamanho): recoloridos quando o tema muda


def misturar(a, b, t):
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() * t + cb.red() * (1 - t)), round(ca.green() * t + cb.green() * (1 - t)),
                  round(ca.blue() * t + cb.blue() * (1 - t))).name()


def sistema_escuro():
    return QGuiApplication.styleHints().colorScheme() != Qt.ColorScheme.Light


def aplicar_tema(cfg):
    escuro = cfg["tema"] == "escuro" or (cfg["tema"] == "sistema" and sistema_escuro())
    T.clear()
    T.update(ESCURO if escuro else CLARO, primary="#4B0082", accent=cfg["destaque"], ok="#22C55E")
    T["accentSoft"] = misturar(T["accent"], T["bg"], 0.15 if escuro else 0.12)
    app = QApplication.instance()
    app.setStyleSheet(qss())
    vivos = []
    for item in _com_icone:
        try:
            item[0].setIcon(icone(item[1], T[item[2]], item[3]))
            vivos.append(item)
        except RuntimeError:  # widget já destruído
            pass
    _com_icone[:] = vivos
    for w in app.allWidgets():
        w.update()


def qss():
    t = T
    return f"""
    QWidget {{ color: {t['text']}; font-size: 13px; }}
    QFrame#raiz, QFrame#pagina {{ background: {t['bg']}; }}
    QFrame#lateral {{ background: {t['side']}; }}
    QFrame#gaveta {{ background: {t['drawer']}; }}
    QFrame#modal {{ background: {t['drawer']}; border-radius: 16px; }}
    QFrame[k="cartao"] {{ background: {t['card']}; border: 1px solid {t['line']}; border-radius: 14px; }}
    QFrame[k="ativo"] {{ background: {t['accentSoft']}; border: 1px solid {t['accent']}; border-radius: 14px; }}
    QFrame[k="status"] {{ background: {t['card']}; border: 1px solid {t['line']}; border-radius: 10px; }}
    QLabel {{ background: transparent; border: none; }}
    QLabel[k="titulo"] {{ font-size: 24px; font-weight: 700; }}
    QLabel[k="titulo2"] {{ font-size: 20px; font-weight: 700; }}
    QLabel[k="tcartao"] {{ font-size: 16px; font-weight: 700; }}
    QLabel[k="item"] {{ font-size: 13px; font-weight: 600; }}
    QLabel[k="sub"] {{ color: {t['text2']}; font-size: 13px; }}
    QLabel[k="sub2"] {{ color: {t['text2']}; font-size: 12px; }}
    QLabel[k="secao"] {{ color: {t['text3']}; font-size: 11px; font-weight: 700; }}
    QLabel[k="marca"] {{ font-size: 17px; font-weight: 800; }}
    QLabel[k="logo"] {{ background: {t['primary']}; color: white; border-radius: 9px; font-size: 14px; font-weight: 800; }}
    QLabel[k="chip"] {{ background: {t['accentSoft']}; border: 1px solid {t['accent']}; border-radius: 8px;
                        padding: 3px 12px; font-size: 12px; font-weight: 600; }}
    QLabel[k="chipcinza"] {{ background: {t['card2']}; border-radius: 8px; padding: 3px 10px; font-size: 11px;
                             font-weight: 600; color: {t['text2']}; }}
    QLabel[k="badge"] {{ background: #13351F; color: {t['ok']}; border-radius: 8px; padding: 3px 10px;
                         font-size: 11px; font-weight: 700; }}
    QLabel[k="aviso"] {{ background: {t['card']}; border: 1px solid {t['accent']}; border-radius: 12px;
                         padding: 14px 22px; font-size: 16px; font-weight: 700; }}
    QPushButton {{ background: {t['card2']}; border: 1px solid {t['line']}; border-radius: 8px; padding: 0 16px;
                   min-height: 36px; font-size: 13px; font-weight: 600; }}
    QPushButton:hover {{ border-color: {t['accent']}; }}
    QPushButton:disabled {{ color: {t['text3']}; }}
    QPushButton:checked {{ background: {t['accentSoft']}; border: 1px solid {t['accent']}; }}
    QPushButton[k="primario"] {{ background: {t['primary']}; border: none; color: white; }}
    QPushButton[k="primario"]:hover {{ background: {misturar(t['primary'], '#FFFFFF', 0.85)}; }}
    QPushButton[k="icone"] {{ background: transparent; border: none; padding: 0; min-height: 28px; min-width: 28px; }}
    QPushButton[k="icone"]:hover {{ background: {t['card2']}; }}
    QPushButton[k="fechar"] {{ padding: 0; min-height: 32px; min-width: 32px; border: none; }}
    QPushButton[k="nav"] {{ background: transparent; border: none; text-align: left; padding-left: 14px;
                            min-height: 38px; color: {t['text2']}; font-size: 14px; }}
    QPushButton[k="nav"]:checked {{ background: {t['card']}; color: {t['text']}; }}
    QPushButton[k="seletor"] {{ background: {t['card']}; text-align: left; padding-left: 12px; min-height: 44px;
                                border-radius: 10px; font-size: 14px; }}
    QPushButton[k="chip"] {{ border-radius: 15px; min-height: 30px; padding: 0 14px; background: {t['card2']};
                             border: 1px solid {t['line']}; }}
    QPushButton[k="modo"] {{ border-radius: 10px; min-height: 44px; padding: 4px 12px; text-align: left;
                             background: {t['card']}; border: 1px solid {t['line']}; color: {t['text2']}; }}
    QPushButton[k="modo"]:checked {{ background: {t['accentSoft']}; border: 2px solid {t['accent']}; color: {t['text']}; }}
    QPushButton[k="chip"]:checked {{ background: {t['accentSoft']}; border: 1px solid {t['accent']}; }}
    QLineEdit, QPlainTextEdit {{ background: {t['card']}; border: 1px solid {t['line']}; border-radius: 10px;
                                 padding: 9px 12px; selection-background-color: {t['accent']}; }}
    QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {t['accent']}; }}
    QComboBox {{ background: {t['card']}; border: 1px solid {t['line']}; border-radius: 8px; padding: 7px 12px;
                 min-height: 20px; }}
    QComboBox:focus, QComboBox:hover {{ border-color: {t['accent']}; }}
    QComboBox QAbstractItemView {{ background: {t['card']}; border: 1px solid {t['line']};
                                   selection-background-color: {t['accentSoft']}; outline: none; }}
    QSlider::groove:horizontal {{ height: 4px; background: {t['line']}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {t['accent']}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ background: #FFFFFF; width: 14px; margin: -5px 0; border-radius: 7px; }}
    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; }}
    QScrollBar::handle:vertical {{ background: {t['line']}; border-radius: 4px; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}
    QMenu {{ background: {t['card']}; border: 1px solid {t['line']}; padding: 4px; }}
    QMenu::item {{ padding: 7px 22px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {t['accentSoft']}; }}
    QMessageBox, QInputDialog, QDialog {{ background: {t['bg']}; }}
    QToolTip {{ background: {t['card']}; color: {t['text']}; border: 1px solid {t['line']}; }}
    """


def fonte(px, peso=400):
    f = QFont(QApplication.font())
    f.setPixelSize(px)
    f.setWeight(QFont.Weight(peso))
    return f


# ---------------- ícones ----------------
_cache = {}


def pixmap(nome, cor, tam, peso=1.75):
    chave = (nome, cor, tam, peso)
    if chave not in _cache:
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{ICONS.get(nome, ICONS["app"])}" '
               f'fill="none" stroke="{cor}" stroke-width="{peso}" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        dpr = QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1
        pm = QPixmap(round(tam * dpr), round(tam * dpr))
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        QSvgRenderer(QByteArray(svg.encode())).render(p)
        p.end()
        pm.setDevicePixelRatio(dpr)
        _cache[chave] = pm
    return _cache[chave]


def icone(nome, cor, tam=18):
    from PySide6.QtGui import QIcon
    return QIcon(pixmap(nome, cor, tam))


def com_icone(botao, nome, token="text", tam=18):
    botao.setIcon(icone(nome, T[token], tam))
    botao.setIconSize(QSize(tam, tam))
    _com_icone.append((botao, nome, token, tam))
    return botao


def desenhar_icone(p, nome, cor, cx, cy, tam, peso=1.75):
    p.drawPixmap(QPointF(cx - tam / 2, cy - tam / 2), pixmap(nome, cor, tam, peso))


def rotulo(texto, k=None, **kw):
    l = QLabel(texto, **kw)
    if k:
        l.setProperty("k", k)
    return l


def elidir(p, texto, largura):
    return p.fontMetrics().elidedText(texto, Qt.ElideRight, int(largura))


# ---------------- widgets ----------------
class Toggle(QAbstractButton):
    """Interruptor de 40×22."""

    def __init__(self, ligado=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(ligado)
        self.setFixedSize(40, 22)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(T["accent"] if self.isChecked() else T["line"]))
        p.drawRoundedRect(QRectF(0, 0, 40, 22), 11, 11)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(21 if self.isChecked() else 3, 3, 16, 16))


class LinhaCamada(QAbstractButton):
    """Linha da lateral: ícone, 'Camada N' e os LEDs que a representam."""

    def __init__(self, indice, parent=None):
        super().__init__(parent)
        self.indice = indice
        self.setCheckable(True)
        self.setFixedSize(196, 44)
        self.setCursor(Qt.PointingHandCursor)
        self.ativa_no_deck = False

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sel = self.isChecked()
        if sel:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(T["accentSoft"]))
            p.drawRoundedRect(QRectF(self.rect()), 10, 10)
        cor_ic = T["accent"] if sel else T["text2"]
        desenhar_icone(p, "layers", cor_ic, 22, 22, 20)
        p.setPen(QColor(T["text"] if sel else T["text2"]))
        p.setFont(fonte(14, 600))
        p.drawText(QRectF(42, 4, 150, 20), Qt.AlignVCenter, tr("Camada {n}", n=self.indice + 1))
        p.setFont(fonte(10, 600))
        p.setPen(QColor(cor_ic))
        p.drawText(QRectF(42, 23, 40, 16), Qt.AlignVCenter, "LEDs")
        for b in range(2):  # bit 0 = LED 1, bit 1 = LED 2
            aceso = (self.indice >> b) & 1
            p.setPen(QPen(QColor(cor_ic), 1.2))
            p.setBrush(QColor(cor_ic) if aceso else Qt.NoBrush)
            p.drawEllipse(QPointF(74 + b * 11, 31), 3.5, 3.5)
        if self.ativa_no_deck:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(T["ok"]))
            p.drawEllipse(QPointF(184, 22), 3.5, 3.5)


MIME = "application/x-ejdeck"


class Arrastavel(QAbstractButton):
    """Pot e botão desenhados: clicar abre a gaveta; arrastar sobre outro do mesmo tipo chama
    ao_soltar(origem, destino), que troca as ações dos dois."""

    def __init__(self, tipo, parent=None):
        super().__init__(parent)
        self.tipo, self.indice, self.ao_soltar, self._inicio = tipo, None, None, None
        self.ao_soltar_arquivo = None  # botões: arquivo de áudio arrastado do gerenciador de arquivos
        self.setAcceptDrops(True)

    def mousePressEvent(self, e):
        self._inicio = e.position()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._inicio is not None and self.ao_soltar and (e.position() - self._inicio).manhattanLength() > 12:
            self._inicio = None
            self.setDown(False)  # virou arrasto: não é mais um clique
            mime = QMimeData()
            mime.setData(MIME, f"{self.tipo}:{self.indice}".encode())
            arrasto = QDrag(self)
            arrasto.setMimeData(mime)
            arrasto.setPixmap(self.grab())
            arrasto.setHotSpot(e.position().toPoint())
            arrasto.exec(Qt.MoveAction)
            return
        super().mouseMoveEvent(e)

    def _origem(self, e):
        if e.mimeData().hasFormat(MIME):
            tipo, i = bytes(e.mimeData().data(MIME)).decode().split(":")
            if tipo == self.tipo and int(i) != self.indice:
                return int(i)
        return None

    def _audio(self, e):
        """Todos os arquivos de áudio do arrasto (vários de uma vez enchem os próximos botões livres)."""
        if not (self.ao_soltar_arquivo and e.mimeData().hasUrls()):
            return []
        return [c for c in (u.toLocalFile() for u in e.mimeData().urls()) if c.lower().endswith(EXTENSOES)]

    def dragEnterEvent(self, e):
        if self._origem(e) is not None or self._audio(e):
            e.acceptProposedAction()

    def dropEvent(self, e):
        audio = self._audio(e)
        if audio:
            e.acceptProposedAction()
            self.ao_soltar_arquivo(audio)
            return
        origem = self._origem(e)
        if origem is not None:
            e.acceptProposedAction()
            self.ao_soltar(origem, self.indice)


class Pot(Arrastavel):
    """Pot desenhado: anel de 76 px (270° a partir de 135°), corpo de 54 px, ponto do valor, nome e %."""
    L, A = 116, 150

    def __init__(self, parent=None):
        super().__init__("pots", parent)
        self.setFixedSize(self.L, self.A)
        self.bruto = None  # modo teste: valor cru que chega do deck (0–1023)
        self.setCursor(Qt.PointingHandCursor)
        self.valor = 0.0
        self.nome, self.ic = tr("Livre"), None
        self.selecionado = False

    def definir(self, valor=None, nome=None, ic=None):
        if valor is not None:
            self.valor = valor
        if nome is not None:
            self.nome, self.ic = nome, ic
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx, cy, r = self.L / 2, 42, 38
        esp = 0.16 * r
        caixa = QRectF(cx - r + esp / 2, cy - r + esp / 2, 2 * r - esp, 2 * r - esp)
        p.setPen(QPen(QColor("#141417"), esp, Qt.SolidLine, Qt.FlatCap))
        p.drawArc(caixa, 225 * 16, -270 * 16)
        if self.valor > 0:
            p.setPen(QPen(QColor(T["accent"]), esp, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(caixa, 225 * 16, round(-270 * 16 * self.valor))
        if self.selecionado:
            p.setPen(QPen(QColor(T["accent"]), 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy), r + 5, r + 5)
        g = QLinearGradient(cx, cy - 27, cx, cy + 27)
        g.setColorAt(0, QColor("#4A4A54"))
        g.setColorAt(1, QColor("#26262C"))
        p.setPen(QPen(QColor("#1A1A1E"), 1))
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx, cy), 27, 27)
        ang = math.radians(225 - 270 * self.valor)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QPointF(cx + 18 * math.cos(ang), cy - 18 * math.sin(ang)), 3.5, 3.5)
        p.setFont(fonte(12, 600))
        texto = elidir(p, self.nome, self.L - 22)
        w = p.fontMetrics().horizontalAdvance(texto) + (18 if self.ic else 0)
        x0 = cx - w / 2
        if self.ic:
            desenhar_icone(p, self.ic, T["accent"] if self.selecionado else T["text2"], x0 + 7, 100, 14)
        p.setPen(QColor("#FFFFFF" if self.ic else "#8A8A94"))
        p.drawText(QRectF(x0 + (18 if self.ic else 0), 90, w, 20), Qt.AlignVCenter, texto)
        p.setFont(fonte(11))
        p.setPen(QColor("#8A8A94"))
        pct = f"{round(self.valor * 100)}%"
        p.drawText(QRectF(0, 114, self.L, 18), Qt.AlignCenter, pct if self.bruto is None else tr("bruto {bruto} · {pct}", bruto=self.bruto, pct=pct))


class BotaoDeck(Arrastavel):
    """Botão físico desenhado: quadrado com tampa, ícone da ação e nome embaixo."""

    def __init__(self, lado, parent=None):
        super().__init__("botoes", parent)
        self.lado = lado
        self.setFixedSize(max(lado + 22, 104), lado + 30)
        self.setCursor(Qt.PointingHandCursor)
        self.nome, self.ic = tr("Livre"), None
        self.selecionado = self.apertado = False
        self.alt = None  # ação "alternar": 1 ou 2, a metade que roda no próximo aperto

    def definir(self, nome=None, ic=None, apertado=None):
        if nome is not None:
            self.nome, self.ic = nome, ic
        if apertado is not None:
            self.apertado = apertado
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        aceso = self.apertado or self.selecionado
        x = (self.width() - self.lado) / 2
        fora = QRectF(x + 1, 1, self.lado - 2, self.lado - 2)
        p.setPen(QPen(QColor(T["accent"] if aceso else "#45454E"), 2 if aceso else 1.5))
        p.setBrush(QColor(T["accentSoft"] if self.apertado else "#232328"))
        p.drawRoundedRect(fora, 16, 16)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2A2A30"))
        p.drawRoundedRect(fora.adjusted(6, 6, -6, -6), 12, 12)
        if self.ic:
            desenhar_icone(p, self.ic, T["accent"] if aceso else "#FFFFFF", x + self.lado / 2, self.lado / 2,
                           28 if self.lado > 80 else 26)
        else:
            desenhar_icone(p, "plus", "#55555F", x + self.lado / 2, self.lado / 2, 20)
        if self.alt:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(T["accent"]))
            p.drawEllipse(QPointF(x + self.lado - 6, 6), 9, 9)
            p.setPen(QColor("#FFFFFF"))
            p.setFont(fonte(11, 800))
            p.drawText(QRectF(x + self.lado - 15, -3, 18, 18), Qt.AlignCenter, str(self.alt))
        p.setFont(fonte(12 if self.lado < 80 else 13, 600))
        p.setPen(QColor("#FFFFFF" if self.ic or aceso else "#8A8A94"))  # o corpo do deck é escuro nos dois temas
        p.drawText(QRectF(0, self.lado + 6, self.width(), 22), Qt.AlignCenter, elidir(p, self.nome, self.width() - 4))


class Pilula(QLabel):
    """MODE e SHIFT (128×40), acesos enquanto apertados."""

    def __init__(self, texto, parent=None):
        super().__init__(texto, parent)
        self.setFixedSize(128, 40)
        self.setAlignment(Qt.AlignCenter)
        self.aceso = False

    def definir(self, aceso):
        if aceso != self.aceso:
            self.aceso = aceso
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(T["accent"] if self.aceso else "#45454E"), 1.5))
        p.setBrush(QColor(T["accentSoft"] if self.aceso else "#2A2A30"))
        p.drawRoundedRect(QRectF(1, 1, 126, 38), 19, 19)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(fonte(13, 700))
        p.drawText(self.rect(), Qt.AlignCenter, self.text())


class CorpoDeck(QFrame):
    """Corpo do deck: gradiente, parafusos, 'EJ//DECK' gravado e os 3 LEDs (1, 2, SHIFT)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(780, 470)
        self.leds = [False, False, False]

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0.75, 0.75, self.width() - 1.5, self.height() - 1.5)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor("#2C2C32"))
        g.setColorAt(1, QColor("#1F1F24"))
        p.setPen(QPen(QColor("#3A3A42"), 1.5))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, 26, 26)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#3A3A42"))
        for x, y in ((16, 16), (self.width() - 16, 16), (16, self.height() - 16), (self.width() - 16, self.height() - 16)):
            p.drawEllipse(QPointF(x, y), 4, 4)
        p.setPen(QColor("#6E6E78"))
        p.setFont(fonte(13, 800))
        p.drawText(QRectF(36, 20, 200, 28), Qt.AlignVCenter, "EJ//DECK")
        p.setFont(fonte(11, 700))
        x = self.width() - 36
        for nome, aceso in reversed(list(zip(("1", "2", "SHIFT"), self.leds))):
            w = p.fontMetrics().horizontalAdvance(nome)
            x -= w
            p.setPen(QColor("#FFFFFF" if aceso else "#6E6E78"))
            p.drawText(QRectF(x, 20, w + 2, 28), Qt.AlignVCenter, nome)
            if aceso:
                halo = QColor(T["accent"])
                halo.setAlphaF(0.25)
                p.setPen(Qt.NoPen)
                p.setBrush(halo)
                p.drawEllipse(QPointF(x - 11, 34), 9, 9)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(T["accent"] if aceso else "#3E3E46"))
            p.drawEllipse(QPointF(x - 11, 34), 5, 5)
            x -= 40


class CardAcao(QAbstractButton):
    """Card 112×84 da grade de ações; o último ('Nova ação') tem borda tracejada."""

    def __init__(self, nome, ic, nova=False, parent=None):
        super().__init__(parent)
        self.nome, self.ic, self.nova = nome, ic, nova
        self.setCheckable(not nova)
        self.setFixedSize(112, 84)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(nome)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sel = self.isChecked()
        r = QRectF(1, 1, 110, 82)
        if self.nova:
            p.setPen(QPen(QColor(T["accent"]), 1.5, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
        else:
            p.setPen(QPen(QColor(T["accent"] if sel else T["line"]), 2 if sel else 1))
            p.setBrush(QColor(T["accentSoft"] if sel else (T["card2"] if self.underMouse() else T["card"])))
        p.drawRoundedRect(r, 10, 10)
        desenhar_icone(p, self.ic, T["accent"] if (sel or self.nova) else T["text"], 56, 28, 26)
        p.setFont(fonte(11, 600))
        p.setPen(QColor(T["accent"] if self.nova else T["text"]))
        p.drawText(QRectF(4, 50, 104, 30), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                   elidir(p, self.nome, 200))
        if sel:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(T["accent"]))
            p.drawEllipse(QPointF(96, 15), 9, 9)
            desenhar_icone(p, "check", "#FFFFFF", 96, 15, 12, 2.5)

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)


class BolinhaCor(QAbstractButton):
    """Círculo de 30 px de cor de destaque; o selecionado tem anel branco e ✓. Sem cor = '+' tracejado."""

    def __init__(self, cor=None, parent=None):
        super().__init__(parent)
        self.cor = cor
        self.setCheckable(True)
        self.setFixedSize(36, 36)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.cor is None:
            p.setPen(QPen(QColor(T["text2"]), 1.5, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(18, 18), 14, 14)
            desenhar_icone(p, "plus", T["text2"], 18, 18, 16)
            return
        if self.isChecked():
            p.setPen(QPen(QColor(T["text"]), 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(18, 18), 17, 17)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.cor))
        p.drawEllipse(QPointF(18, 18), 15, 15)
        if self.isChecked():
            desenhar_icone(p, "check", "#FFFFFF", 18, 18, 16, 2.5)


class CartaoTema(QAbstractButton):
    """Prévia de tema 184×72."""

    def __init__(self, nome, ic, cores, parent=None):
        super().__init__(parent)
        self.nome, self.ic, self.cores = nome, ic, cores
        self.setCheckable(True)
        self.setFixedSize(184, 72)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sel = self.isChecked()
        fundo, frente = self.cores
        p.setPen(QPen(QColor(T["accent"] if sel else T["line"]), 2 if sel else 1))
        p.setBrush(QColor(fundo))
        p.drawRoundedRect(QRectF(1, 1, 182, 70), 10, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(frente))
        p.drawRoundedRect(QRectF(110, 14, 58, 44), 6, 6)
        cor = T["accent"] if sel else ("#55555F" if fundo == "#F5F5F7" else "#A3A3AD")
        desenhar_icone(p, self.ic, cor, 26, 36, 20)
        p.setPen(QColor("#1E1E1E" if fundo == "#F5F5F7" else "#FFFFFF"))
        p.setFont(fonte(13, 600))
        p.drawText(QRectF(44, 0, 70, 72), Qt.AlignVCenter, self.nome)


class Sobreposicao(QWidget):
    """Escurece a janela (scrim 55%) e segura uma gaveta (direita, 400 px) ou um modal (centro)."""
    fechou = Signal()

    def __init__(self, janela, painel, gaveta=True):
        super().__init__(janela)
        self.painel, self.gaveta = painel, gaveta
        painel.setParent(self)
        sombra = QGraphicsDropShadowEffect(painel)
        sombra.setColor(QColor(0, 0, 0, 128 if gaveta else 153))
        sombra.setBlurRadius(40 if gaveta else 48)
        sombra.setOffset(-8 if gaveta else 0, 0 if gaveta else 12)
        painel.setGraphicsEffect(sombra)
        self.setGeometry(janela.rect())
        janela.installEventFilter(self)
        self._posicionar()
        self.show()
        self.raise_()
        if gaveta:
            self._anim = QPropertyAnimation(painel, b"pos", self)
            self._anim.setDuration(180)
            self._anim.setEasingCurve(QEasingCurve.OutCubic)
            self._anim.setStartValue(QPoint(self.width(), 0))
            self._anim.setEndValue(painel.pos())
            self._anim.start()

    def _posicionar(self):
        if self.gaveta:
            self.painel.setGeometry(self.width() - 400, 0, 400, self.height())
        else:
            self.painel.move((self.width() - self.painel.width()) // 2, (self.height() - self.painel.height()) // 2)

    def eventFilter(self, obj, e):
        if e.type() == e.Type.Resize:
            self.setGeometry(obj.rect())
            self._posicionar()
        return False

    def paintEvent(self, _):
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 140))

    def mousePressEvent(self, e):
        if not self.painel.geometry().contains(e.position().toPoint()):
            self.fechar()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.fechar()

    def fechar(self):
        self.parent().removeEventFilter(self)
        self.hide()
        self.deleteLater()
        self.fechou.emit()


class PopupAcao(QWidget):
    """Notificação fora da janela, no canto inferior direito: 280×72 (76 com barra), some em ~1,5 s."""

    def __init__(self):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(280 + 40, 76 + 40)  # margem para a sombra
        self.nome = self.sub = ""
        self.ic, self.valor = "app", None
        self._timer = QTimer(self, singleShot=True, interval=1500, timeout=self.hide)

    def mostrar(self, nome, ic, sub, valor=None):
        self.nome, self.ic, self.sub, self.valor = nome, ic, sub, valor
        tela = QGuiApplication.primaryScreen().availableGeometry()
        self.move(tela.right() - self.width() - 4, tela.bottom() - self.height() - 4)
        self.show()
        self.update()
        self._timer.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = 76 if self.valor is not None else 72
        r = QRectF(20, 20 + (76 - h), 280, h)
        for i in range(8):  # sombra suave
            c = QColor(0, 0, 0, 18 - i * 2)
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(r.adjusted(-i, -i + 6, i, i + 6), 14 + i, 14 + i)
        p.setBrush(QColor(T["popup"]))
        p.setPen(QPen(QColor(T["line"]), 1))
        p.drawRoundedRect(r, 14, 14)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(T["accentSoft"]))
        p.drawRoundedRect(QRectF(r.x() + 14, r.y() + (h - 44) / 2, 44, 44), 10, 10)
        desenhar_icone(p, self.ic, T["accent"], r.x() + 36, r.y() + h / 2, 22)
        p.setPen(QColor(T["text"]))
        p.setFont(fonte(14, 700))
        topo = r.y() + (12 if self.valor is not None else 16)
        p.drawText(QRectF(r.x() + 70, topo, 200, 20), Qt.AlignVCenter, elidir(p, self.nome, 200))
        p.setPen(QColor(T["text2"]))
        p.setFont(fonte(12))
        p.drawText(QRectF(r.x() + 70, topo + 20, 200, 18), Qt.AlignVCenter, elidir(p, self.sub, 200))
        if self.valor is not None:
            barra = QRectF(r.x() + 70, topo + 44, 180, 6)
            p.setBrush(QColor(T["line"]))
            p.drawRoundedRect(barra, 3, 3)
            p.setBrush(QColor(T["accent"]))
            p.drawRoundedRect(QRectF(barra.x(), barra.y(), 180 * self.valor, 6), 3, 3)
