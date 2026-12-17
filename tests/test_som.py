"""Soundboard: ação de som nos dados e o tocador de verdade (com um .wav em silêncio, para não fazer barulho)."""
import os
import shutil
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from PySide6.QtCore import QCoreApplication, QTimer  # noqa: E402
from PySide6.QtMultimedia import QMediaDevices, QMediaPlayer  # noqa: E402

import dados  # noqa: E402
import som  # noqa: E402

APP = QCoreApplication.instance() or QCoreApplication([])


def esperar(ms):
    QTimer.singleShot(ms, APP.quit)
    APP.exec()


class Dados(unittest.TestCase):
    def test_acao_som_cria_e_reaproveita(self):
        d = dados.padrao()
        aid = dados.acao_som(d, "/sons/Risada Alta.mp3")
        a = dados.acao(d, aid)
        self.assertEqual((a["nome"], a["tipo"], a["aba"], a["valor"]["modo"]), ("Risada Alta", "som", "Sons", "reiniciar"))
        self.assertTrue(aid.startswith("u-"))
        self.assertEqual(dados.acao_som(d, "/sons/Risada Alta.mp3"), aid)
        self.assertTrue(som.eh_audio("x.OGG") and not som.eh_audio("x.txt"))

    def test_varios_sons_enchem_os_botoes_livres(self):
        d = dados.padrao()
        nome = dados.perfil_ativo(d, "6P6B")                 # 6 botões
        botoes = d["perfis"][nome]["camadas"][0]["botoes"]
        botoes[3] = {"acao": "copiar", "popup": False}     # ocupado: é pulado
        arquivos = [f"/sons/s{k}.wav" for k in range(7)]
        usados, sobras = dados.distribuir_sons(d, nome, 0, 2, arquivos)
        self.assertEqual(usados, [2, 4, 5, 0, 1])           # o botão do arrasto, depois os livres seguintes
        self.assertEqual(len(sobras), 2)                    # 7 sons, 5 lugares: 2 ficam só na aba Sons
        self.assertEqual(botoes[3]["acao"], "copiar")
        self.assertEqual(dados.acao(d, botoes[4]["acao"])["valor"]["arquivo"], "/sons/s1.wav")


@unittest.skipUnless(QMediaDevices.audioOutputs(), "sem saída de áudio")
class Tocador(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.wav = os.path.join(self.pasta, "silencio.wav")
        with wave.open(self.wav, "wb") as w:  # 2 s de silêncio
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\0\0" * 16000)
        self.s = som.Sons()
        self.erros = []
        self.s.erro.connect(self.erros.append)

    def tearDown(self):
        self.s.parar_tudo()
        shutil.rmtree(self.pasta)

    def tocando(self, aid):
        return [p for p in self.s.tocando.get(aid, []) if p.playbackState() == QMediaPlayer.PlayingState]

    def test_modos(self):
        valor = {"arquivo": self.wav, "volume": 0, "modo": "parar"}
        self.assertTrue(self.s.tocar("a", valor))
        esperar(400)
        self.assertEqual(len(self.tocando("a")), 1)
        self.assertFalse(self.s.tocar("a", valor))          # "apertar de novo para"
        self.assertEqual(self.tocando("a"), [])
        self.s.tocar("b", dict(valor, modo="sobrepor"))
        self.s.tocar("b", dict(valor, modo="sobrepor"))
        esperar(400)
        self.assertEqual(len(self.tocando("b")), 2)         # por cima: dois ao mesmo tempo
        self.s.tocar("b", dict(valor, modo="reiniciar"))
        esperar(400)
        self.assertEqual(len(self.tocando("b")), 1)         # do início: os anteriores param
        self.s.parar_tudo()
        self.assertEqual(self.s.tocando, {})
        self.assertEqual(self.erros, [])

    def test_segunda_saida_que_sumiu_nao_dobra(self):
        padrao = som._id(QMediaDevices.defaultAudioOutput())
        for saida2 in ("nao-existe", padrao):               # sumiu, ou é a mesma da principal
            self.s.tocar(saida2, {"arquivo": self.wav, "volume": 0, "saida": "", "saida2": saida2})
            self.assertEqual(len(self.s.tocando[saida2]), 1)
        outra = [i for _, i in som.saidas() if i != padrao]
        if outra:                                           # segunda saída que existe: toca nas duas
            self.s.tocar("dupla", {"arquivo": self.wav, "volume": 0, "saida2": outra[0]})
            self.assertEqual(len(self.s.tocando["dupla"]), 2)

    def test_toque_duplo_rapido_no_modo_parar(self):
        valor = {"arquivo": self.wav, "volume": 0, "modo": "parar"}
        self.assertTrue(self.s.tocar("d", valor))
        self.assertFalse(self.s.tocar("d", valor))          # sem esperar carregar: ainda assim para
        self.assertEqual(self.s.tocando.get("d"), None)

    def test_arquivo_que_sumiu_avisa(self):
        self.assertFalse(self.s.tocar("c", {"arquivo": os.path.join(self.pasta, "nao-existe.mp3")}))
        self.assertEqual(len(self.erros), 1)


if __name__ == "__main__":
    unittest.main()
