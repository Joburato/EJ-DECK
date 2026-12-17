"""Janela.estado: o que o deck faz virar ação (embreagem do SHIFT, calibração, passos do editor, troca de camada)."""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import dados  # noqa: E402
import ejdeck  # noqa: E402


def janela_falsa():
    d = dados.padrao()
    perfil = dados.perfil_ativo(d, "6P6B")
    cams = d["perfis"][perfil]["camadas"]
    cams[0]["pots"][0] = {"acao": "vol-master", "popup": False}
    cams[0]["pots"][1] = {"acao": "ed-resolve-zoom", "popup": False}
    cams[1]["pots"][0] = {"acao": "vol-mic", "popup": False}
    cams[0]["botoes"][2] = {"acao": "copiar", "popup": False}
    j = SimpleNamespace(dados=d, perfil=perfil, cfg=d["config"], camada_hw=0, vista=0, ultimos=[],
                        deck=SimpleNamespace(calibrando=False), pg_deck=SimpleNamespace(ao_vivo=lambda s: None),
                        executados=[], notificar=lambda *a: None, popup=SimpleNamespace(mostrar=lambda *a: None))
    j.atualizar_tudo = lambda paginas=None: None
    j.executar = j.executados.append
    return j


def snap(pots, camada=0, shift=False, apertados=()):
    return {"pots": pots, "btns": [False] * 8, "apertados": list(apertados), "camada": camada, "shift": shift}


class Estado(unittest.TestCase):
    def setUp(self):
        self.vol = mock.patch.object(ejdeck.sistema, "definir_volume").start()
        self.tecla = mock.patch.object(ejdeck.sistema, "pressionar").start()
        self.addCleanup(mock.patch.stopall)
        self.j = janela_falsa()
        ejdeck.Janela.estado(self.j, snap([0.5] * 6))  # primeira leitura só guarda a posição

    def girar(self, **kw):
        ejdeck.Janela.estado(self.j, snap([0.8, 0.7, 0.5, 0.5, 0.5, 0.5], **kw))

    def test_primeira_leitura_nao_age(self):
        self.vol.assert_not_called()
        self.tecla.assert_not_called()

    def test_volume_e_passos_do_editor(self):
        self.girar()
        self.vol.assert_called_once_with("master", 0.8)
        self.assertEqual(self.tecla.call_count, 4)          # 0,2 de giro = 200 // 50
        self.tecla.assert_called_with("ctrl+=")             # para a direita = primeiro atalho

    def test_shift_segurado_e_calibracao_travam_os_pots(self):
        self.girar(shift=True)
        self.j.deck.calibrando = True
        ejdeck.Janela.estado(self.j, snap([0.2] * 6))
        self.vol.assert_not_called()
        self.tecla.assert_not_called()

    def test_troca_de_camada_nao_pula_o_volume(self):
        self.girar(camada=1)                                # pot já estava em outra posição na camada nova
        self.vol.assert_not_called()
        self.assertEqual((self.j.camada_hw, self.j.vista), (1, 1))
        ejdeck.Janela.estado(self.j, snap([0.9, 0.7, 0.5, 0.5, 0.5, 0.5], camada=1))
        self.vol.assert_called_once_with("mic", 0.9)

    def test_botao_dispara_a_acao_da_camada(self):
        ejdeck.Janela.estado(self.j, snap([0.5] * 6, apertados=[2]))
        self.assertEqual([a["id"] for a in self.j.executados], ["copiar"])


if __name__ == "__main__":
    unittest.main()
