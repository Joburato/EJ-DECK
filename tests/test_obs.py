"""Cliente do OBS contra um servidor falso que fala o obs-websocket 5 (Hello com senha, Identify, Request)."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from PySide6.QtCore import QCoreApplication, QTimer  # noqa: E402
from PySide6.QtNetwork import QHostAddress  # noqa: E402
from PySide6.QtWebSockets import QWebSocketServer  # noqa: E402

import obs  # noqa: E402

APP = QCoreApplication.instance() or QCoreApplication([])


class Autenticacao(unittest.TestCase):
    def test_exemplo_do_protocolo(self):  # exemplo da documentação do obs-websocket
        self.assertEqual(obs.autenticacao("supersecretpassword", "lM1GncleQOaCu9lT1yeUZhFYnqhsLLP1G5lAGo3ixaI=",
                                          "+IxH4CnCiqpX1rM9scsNynZzbOe4KhDeYcTNS3PDaeY="),
                         "1Ct943GAT+6YQUUX47Ia/ncufilbe6+oD6lY+5kaCu4=")

    def test_dados_da_acao(self):
        self.assertEqual(obs.dados_da_acao({"req": "SetCurrentProgramScene", "nome": "Jogo"}), {"sceneName": "Jogo"})
        self.assertIsNone(obs.dados_da_acao({"req": "ToggleRecord"}))


class ServidorFalso(unittest.TestCase):
    def rodar(self, senha_do_cliente, reconfigurar=False):
        srv = QWebSocketServer("obs-falso", QWebSocketServer.NonSecureMode)
        self.assertTrue(srv.listen(QHostAddress.LocalHost, 0))
        recebidos, erros = [], []
        salt, desafio, senha = "c2FsdA==", "ZGVzYWZpbw==", "segredo"

        def conectou():
            ws = srv.nextPendingConnection()
            srv.cliente = ws
            ws.sendTextMessage(json.dumps({"op": 0, "d": {"rpcVersion": 1,
                                                          "authentication": {"salt": salt, "challenge": desafio}}}))

            def chegou(texto):
                msg = json.loads(texto)
                recebidos.append(msg)
                if msg["op"] == 1:
                    if msg["d"].get("authentication") != obs.autenticacao(senha, salt, desafio):
                        ws.close()  # o OBS de verdade fecha com 4009
                        return
                    ws.sendTextMessage(json.dumps({"op": 2, "d": {"negotiatedRpcVersion": 1}}))
                elif msg["op"] == 6:
                    d = msg["d"]
                    ws.sendTextMessage(json.dumps({"op": 7, "d": {"requestType": d["requestType"],
                                                                  "requestId": d["requestId"],
                                                                  "requestStatus": {"result": True, "code": 100}}}))
            ws.textMessageReceived.connect(chegou)
        srv.newConnection.connect(conectou)

        cli = obs.OBS({"host": "127.0.0.1", "porta": srv.serverPort(), "senha": senha_do_cliente})
        cli.erro.connect(erros.append)
        respostas = []
        cli.respondeu.connect(lambda tipo, _: respostas.append(tipo))
        cli.enviar("SetCurrentProgramScene", {"sceneName": "Jogo"})
        cli.enviar("ToggleRecord")  # enfileirada antes de conectar: tem que sair depois do Identified
        fim = QTimer(singleShot=True, interval=3000, timeout=APP.quit)
        fim.start()
        def depois_de_dois(*_):
            if len(respostas) == 2 and reconfigurar:
                cli.desconectar()  # como o botão "Salvar e testar"
                cli.enviar("GetVersion")
            elif len(respostas) == (3 if reconfigurar else 2):
                APP.quit()
        cli.respondeu.connect(depois_de_dois)
        cli.erro.connect(lambda *_: APP.quit())
        APP.exec()
        srv.close()
        return recebidos, respostas, erros

    def test_senha_certa_e_fila(self):
        recebidos, respostas, erros = self.rodar("segredo")
        self.assertEqual([m["op"] for m in recebidos], [1, 6, 6])
        self.assertEqual(recebidos[1]["d"]["requestData"], {"sceneName": "Jogo"})
        self.assertEqual(respostas, ["SetCurrentProgramScene", "ToggleRecord"])
        self.assertEqual(erros, [])

    def test_reconfigurar_depois_de_conectado(self):
        recebidos, respostas, erros = self.rodar("segredo", reconfigurar=True)
        self.assertEqual(respostas[-1], "GetVersion")      # o teste do botão "Salvar e testar" chega
        self.assertEqual([m["op"] for m in recebidos].count(1), 2)  # logou de novo
        self.assertEqual(erros, [])

    def test_senha_errada_avisa(self):
        _, respostas, erros = self.rodar("errada")
        self.assertEqual(respostas, [])
        self.assertEqual(len(erros), 1)
        self.assertIn("senha", erros[0])


if __name__ == "__main__":
    unittest.main()
