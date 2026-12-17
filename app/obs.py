"""Cliente do obs-websocket 5 (embutido no OBS 28+; ligue em Ferramentas > Configurações do servidor WebSocket).

Protocolo: o OBS manda Hello (op 0, com desafio se houver senha), o app responde Identify (op 1),
o OBS confirma com Identified (op 2) e daí em diante aceita Request (op 6).
"""
import base64
import hashlib
import json

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtWebSockets import QWebSocket

from i18n import tr


def autenticacao(senha, salt, desafio):
    """Fórmula do protocolo: base64(sha256(base64(sha256(senha + salt)) + desafio))."""
    segredo = base64.b64encode(hashlib.sha256((senha + salt).encode()).digest()).decode()
    return base64.b64encode(hashlib.sha256((segredo + desafio).encode()).digest()).decode()


def requisicao(tipo, n, dados=None):
    msg = {"op": 6, "d": {"requestType": tipo, "requestId": str(n)}}
    if dados:
        msg["d"]["requestData"] = dados
    return json.dumps(msg)


def dados_da_acao(valor):
    """{'req': 'SetCurrentProgramScene', 'nome': 'Jogo'} -> requestData do OBS."""
    nome = valor.get("nome")
    if valor["req"] == "SetCurrentProgramScene":
        return {"sceneName": nome}
    if valor["req"] == "ToggleInputMute":
        return {"inputName": nome}
    return None


class OBS(QObject):
    """Conecta sob demanda: a primeira ação abre a conexão e as requisições esperam o Identified."""
    erro = Signal(str)
    respondeu = Signal(str, object)  # requestType, responseData (só as que deram certo)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg  # dict vivo das configurações: {"host", "porta", "senha"}
        self.ws = None
        self._novo_socket()
        self.fila = []
        self.n = 0
        self._espera = QTimer(self, singleShot=True, interval=5000,
                              timeout=lambda: self._falha(tr("O OBS não respondeu. O servidor WebSocket está ligado?")))

    def enviar(self, tipo, dados=None):
        self.n += 1
        msg = requisicao(tipo, self.n, dados)
        if self.pronto:
            self.ws.sendTextMessage(msg)
            return
        self.fila.append(msg)
        if len(self.fila) == 1:  # só abre uma vez enquanto espera
            self.ws.open(QUrl(f"ws://{self.cfg['host']}:{self.cfg['porta']}"))
            self._espera.start()

    def _novo_socket(self):
        if self.ws:  # o socket velho sai sem avisar: o "disconnected" dele não pode cair na conexão nova
            self.ws.blockSignals(True)
            self.ws.abort()
            self.ws.deleteLater()
        self.ws = QWebSocket()
        self.ws.textMessageReceived.connect(self._mensagem)
        self.ws.disconnected.connect(self._caiu)
        self.ws.errorOccurred.connect(lambda _: self._falha(tr("Não conectou no OBS ({erro}).", erro=self.ws.errorString())))
        self.pronto = False

    def desconectar(self):
        """Chamado quando a configuração muda: a próxima ação reconecta com os dados novos."""
        self.fila.clear()
        self._espera.stop()
        self._novo_socket()

    def _mensagem(self, texto):
        try:
            msg = json.loads(texto)
            op, d = msg["op"], msg.get("d", {})
        except (ValueError, KeyError, TypeError):
            return
        if op == 0:  # Hello
            ident = {"rpcVersion": 1}
            auth = d.get("authentication")
            if auth:
                if not self.cfg.get("senha"):
                    self._falha(tr("O OBS pede senha. Preencha em Configurações > OBS."))
                    return
                ident["authentication"] = autenticacao(self.cfg["senha"], auth["salt"], auth["challenge"])
            self.ws.sendTextMessage(json.dumps({"op": 1, "d": ident}))
        elif op == 2:  # Identified
            self._espera.stop()
            self.pronto = True
            for m in self.fila:
                self.ws.sendTextMessage(m)
            self.fila.clear()
        elif op == 7:  # RequestResponse
            st = d.get("requestStatus", {})
            if st.get("result"):
                self.respondeu.emit(d.get("requestType", ""), d.get("responseData") or {})
            else:
                self.erro.emit(tr("OBS recusou {req}: {erro}", req=d.get("requestType"), erro=st.get("comment") or st.get("code")))

    def _caiu(self):
        if not self.pronto and self.fila:  # caiu antes do Identified: quase sempre é a senha (código 4009)
            self._falha(tr("O OBS recusou a conexão. Confira a senha em Configurações > OBS."))
        self.pronto = False

    def _falha(self, texto):
        self._espera.stop()
        if self.fila:
            self.fila.clear()
            self.erro.emit(texto)
        self.ws.abort()
