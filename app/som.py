"""Soundboard: toca arquivos de áudio nos botões, com volume, saída escolhida e uma segunda saída opcional
(ex.: um cabo virtual, para quem está na chamada também ouvir).

Valor da ação 'som': {"arquivo", "volume" 0–100, "modo", "saida", "saida2"}.
modo: "reiniciar" (apertar de novo começa do início), "parar" (apertar de novo para) ou "sobrepor" (toca por cima).
saida/saida2: id do dispositivo do Qt (no Linux o nome do sink do PipeWire); "" = saída padrão / nenhuma.
"""
import os

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer

from i18n import tr

EXTENSOES = (".mp3", ".wav", ".ogg", ".oga", ".flac", ".m4a", ".aac", ".opus")
FILTRO = "Áudio (" + " ".join("*" + e for e in EXTENSOES) + ")"
MODOS = [("reiniciar", "Apertar de novo: começa do início"), ("parar", "Apertar de novo: para"),
         ("sobrepor", "Apertar de novo: toca por cima")]


def eh_audio(caminho):
    return caminho.lower().endswith(EXTENSOES)


def _id(d):
    return bytes(d.id()).decode(errors="ignore")


def saidas():
    """[(nome, id)] das saídas de áudio do sistema agora."""
    return [(d.description(), _id(d)) for d in QMediaDevices.audioOutputs()]


def _dispositivo(saida):
    """Saída pelo id; se ela sumiu (fone desplugado), cai na padrão em vez de ficar mudo."""
    return next((d for d in QMediaDevices.audioOutputs() if _id(d) == saida), QMediaDevices.defaultAudioOutput())


class Sons(QObject):
    erro = Signal(str)

    def __init__(self):
        super().__init__()
        self.tocando = {}  # id da ação -> [QMediaPlayer] ainda tocando

    def tocar(self, aid, valor):
        """Devolve True se começou a tocar e False se o modo 'parar' parou o som que estava tocando."""
        ativos = self.tocando.get(aid)  # inclui o que ainda está carregando: toque duplo rápido também para
        modo = valor.get("modo", "reiniciar")
        if ativos and modo == "parar":
            self.parar(aid)
            return False
        if ativos and modo == "reiniciar":
            self.parar(aid)
        arquivo = valor.get("arquivo", "")
        if not os.path.isfile(arquivo):
            self.erro.emit(tr("Arquivo de som não encontrado: {arquivo}", arquivo=arquivo))
            return False
        principal = _dispositivo(valor.get("saida", ""))
        dispositivos = [principal]
        segunda = next((d for d in QMediaDevices.audioOutputs() if _id(d) == valor.get("saida2")), None)
        if segunda is not None and _id(segunda) != _id(principal):  # sumiu ou é a mesma: tocaria dobrado
            dispositivos.append(segunda)
        for dispositivo in dispositivos:
            p = QMediaPlayer(self)
            out = QAudioOutput(dispositivo, p)
            out.setVolume(max(0, min(100, valor.get("volume", 100))) / 100)
            p.setAudioOutput(out)
            p.mediaStatusChanged.connect(lambda st, p=p: st == QMediaPlayer.EndOfMedia and self._acabou(aid, p))
            p.errorOccurred.connect(lambda _e, texto, p=p: self._falhou(aid, p, texto))
            p.setSource(QUrl.fromLocalFile(arquivo))
            p.play()
            self.tocando.setdefault(aid, []).append(p)
        return True

    def _acabou(self, aid, p):
        lista = self.tocando.get(aid, [])
        if p in lista:
            lista.remove(p)
        p.deleteLater()

    def _falhou(self, aid, p, texto):
        self._acabou(aid, p)
        self.erro.emit(tr("Não deu para tocar o som: {erro}", erro=texto))

    def parar(self, aid):
        for p in self.tocando.pop(aid, []):
            p.stop()
            p.deleteLater()

    def parar_tudo(self):
        for aid in list(self.tocando):
            self.parar(aid)
