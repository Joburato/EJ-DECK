"""Janela.estado e a execução das ações: embreagem do SHIFT, calibração, passos do editor, troca de camada,
toque curto x segurar, alternar, perfil, camada e macro. A Janela real é um QMainWindow; aqui os métodos
dela rodam numa classe falsa, com o QTimer trocado por uma fila que o teste esvazia na mão."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import dados  # noqa: E402
import ejdeck  # noqa: E402

METODOS = ("estado", "girar", "apertar", "soltar", "_segurou", "_disparar", "executar", "_macro", "_colar",
           "_trocar_perfil_por_acao", "ir_para_camada", "trocar_perfil", "notificar", "_foco_mudou", "_aplicar_foco",
           "trocar_vinculos", "guardar_para_desfazer", "desfazer")


class JanelaFalsa:
    locals().update({m: getattr(ejdeck.Janela, m) for m in METODOS})

    def __init__(self):
        d = self.dados = dados.padrao()
        self.cfg, self.modelo = d["config"], "6P6B"
        self.perfil = dados.perfil_ativo(d, "6P6B")
        dados.novo_perfil(d, "Outro", "6P6B")
        self.camada_hw = self.vista = 0
        self.ultimos, self.btns_antes, self.segurando, self.alternancias = [], [], {}, {}
        self.aplicados, self.acumulado, self.memoria, self.travados, self.historico = {}, {}, {}, {}, []
        self.modo_teste, self.auto = False, False
        self.perfil_manual = self.perfil
        self.agendados, self.popups = [], []
        self.deck = mock.Mock(calibrando=False)
        self.pg_deck = mock.Mock()
        self.obs = mock.Mock()
        self.popup = mock.Mock()
        self.popup.mostrar.side_effect = lambda *a: self.popups.append(a)

    def _agendar(self, ms, f):
        self.agendados.append((ms, f))

    def rodar_agendados(self):
        while self.agendados:
            self.agendados.pop(0)[1]()

    def salvar(self):
        pass

    def isActiveWindow(self):
        return False

    def atualizar_tudo(self, paginas=None):
        pass

    def ligar(self, cam, alvo, i, aid, **extra):
        self.dados["perfis"][self.perfil]["camadas"][cam][alvo][i] = {"acao": aid, "popup": False, **extra}


def snap(pots, camada=0, shift=False, apertados=(), btns=None):
    return {"pots": pots, "btns": (btns or [False] * 6) + [False, False], "apertados": list(apertados),
            "camada": camada, "shift": shift}


class Base(unittest.TestCase):
    def setUp(self):
        self.vol = mock.patch.object(ejdeck.sistema, "definir_volume").start()
        self.tecla = mock.patch.object(ejdeck.sistema, "pressionar").start()
        self.addCleanup(mock.patch.stopall)
        self.j = JanelaFalsa()
        self.j.estado(snap([0.5] * 6))  # primeira leitura só guarda a posição

    def apertar(self, i, segurar=False):
        btns = [k == i for k in range(6)]
        self.j.estado(snap([0.5] * 6, camada=self.j.camada_hw, apertados=[i], btns=btns))
        if segurar:  # o tempo passou com o botão ainda apertado
            self.j.rodar_agendados()
        self.j.estado(snap([0.5] * 6, camada=self.j.camada_hw))
        self.j.rodar_agendados()


class Pots(Base):
    def setUp(self):
        super().setUp()
        self.j.ligar(0, "pots", 0, "vol-master")
        self.j.ligar(0, "pots", 1, "ed-resolve-zoom")
        self.j.ligar(1, "pots", 0, "vol-mic")

    def girar(self, **kw):
        self.j.estado(snap([0.8, 0.7, 0.5, 0.5, 0.5, 0.5], **kw))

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
        self.j.estado(snap([0.2] * 6))
        self.vol.assert_not_called()
        self.tecla.assert_not_called()

    def test_shift_fino_anda_um_quinto_e_um_passo(self):
        self.j.cfg["shiftFino"] = True
        self.girar(shift=True)                              # +0,3 no master e +0,2 no zoom
        self.assertAlmostEqual(self.vol.call_args.args[1], 0.56)   # 0,5 + 0,3 × 0,2
        self.assertEqual(self.tecla.call_count, 5)          # editor: 0,2 de giro / 0,04 = 5 passos (normal: 4 a cada 0,2 de uma vez)
        self.j.estado(snap([0.9, 0.7, 0.5, 0.5, 0.5, 0.5], shift=True))
        self.assertAlmostEqual(self.vol.call_args.args[1], 0.58)   # continua do valor fino, não do pot
        self.j.estado(snap([0.95, 0.7, 0.5, 0.5, 0.5, 0.5]))
        self.assertAlmostEqual(self.vol.call_args.args[1], 0.95)   # soltou o SHIFT: volta a seguir o pot

    def test_fino_no_editor_e_um_quinto_dos_passos_normais(self):
        self.j.cfg["shiftFino"] = True
        pos = 0.5
        for shift in (False, True):                          # 25 mensagens pequenas de 0,008, como o firmware manda
            self.tecla.reset_mock()
            for _ in range(25):
                pos += 0.008
                self.j.estado(snap([0.5, pos, 0.5, 0.5, 0.5, 0.5], shift=shift))
            normal_ou_fino = self.tecla.call_count
            if not shift:
                normal = normal_ou_fino
        self.assertEqual((normal, normal_ou_fino), (25, 5))  # normal: 1 por mensagem; fino: 1 a cada 0,04

    def test_novos_pots(self):
        cam = self.j.dados["perfis"][self.j.perfil]["camadas"][0]["pots"]
        for i, aid in enumerate(("rolagem-v", "balanco", "brilho", "velocidade-mouse")):
            cam[i] = {"acao": aid, "popup": False}
        with mock.patch.object(ejdeck.sistema, "rolar") as rolar, \
                mock.patch.object(ejdeck.sistema, "balanco") as bal, \
                mock.patch.object(ejdeck.sistema, "brilho") as bri, \
                mock.patch.object(ejdeck.sistema, "velocidade_mouse") as mou:
            self.j.estado(snap([0.4, 0.52, 0.8, 0.53, 0.5, 0.5]))
        rolar.assert_called_once_with("v", -2)              # girou 0,1 para a esquerda: 2 passos para cima
        bal.assert_called_once_with(0.5)                    # 0,52 cai na trava do meio
        bri.assert_called_once_with(0.8)
        mou.assert_called_once_with(0.5)

    def test_retomada_suave_so_age_depois_de_cruzar(self):
        self.girar()                                        # camada 1: master fica em 0,8
        self.j.estado(snap([0.3, 0.7, 0.5, 0.5, 0.5, 0.5], camada=1))   # vai para a camada 2 e mexe o pot lá
        self.j.estado(snap([0.3, 0.7, 0.5, 0.5, 0.5, 0.5], camada=0))   # volta: pot em 0,3, valor era 0,8
        self.vol.reset_mock()
        self.j.estado(snap([0.6, 0.7, 0.5, 0.5, 0.5, 0.5]))
        self.vol.assert_not_called()                        # ainda abaixo de 0,8: não pula o volume
        self.j.estado(snap([0.85, 0.7, 0.5, 0.5, 0.5, 0.5]))
        self.vol.assert_called_once_with("master", 0.85)    # cruzou 0,8: assumiu
        self.j.cfg["retomarPot"] = False
        self.j.estado(snap([0.2, 0.7, 0.5, 0.5, 0.5, 0.5], camada=1))
        self.j.estado(snap([0.2, 0.7, 0.5, 0.5, 0.5, 0.5], camada=0))
        self.j.estado(snap([0.3, 0.7, 0.5, 0.5, 0.5, 0.5]))
        self.vol.assert_called_with("master", 0.3)          # desligado: segue o pot na hora

    def test_modo_teste_nao_executa_nada(self):
        self.j.modo_teste = True
        self.j.ligar(0, "botoes", 0, "copiar")
        self.j.estado(snap([0.9] * 6, apertados=[0], btns=[True] + [False] * 5))
        self.vol.assert_not_called()
        self.tecla.assert_not_called()

    def test_troca_de_camada_nao_pula_o_volume(self):
        self.girar(camada=1)                                # pot já estava em outra posição na camada nova
        self.vol.assert_not_called()
        self.assertEqual((self.j.camada_hw, self.j.vista), (1, 1))
        self.j.estado(snap([0.9, 0.7, 0.5, 0.5, 0.5, 0.5], camada=1))
        self.vol.assert_called_once_with("mic", 0.9)


class Botoes(Base):
    def test_toque_dispara_na_hora(self):
        self.j.ligar(0, "botoes", 2, "copiar")
        self.j.estado(snap([0.5] * 6, apertados=[2], btns=[False, False, True, False, False, False]))
        self.tecla.assert_called_once_with("ctrl+c")       # sem ação ao segurar: não espera soltar

    def test_toque_curto_e_segurar(self):
        self.j.ligar(0, "botoes", 0, "copiar", longo="colar")
        self.apertar(0)
        self.tecla.assert_called_once_with("ctrl+c")
        self.tecla.reset_mock()
        self.apertar(0, segurar=True)
        self.tecla.assert_called_once_with("ctrl+v")       # segurou: só a ação longa, nada ao soltar

    def test_so_acao_de_segurar(self):
        self.j.ligar(0, "botoes", 3, None, longo="colar")
        self.apertar(3)
        self.tecla.assert_not_called()                     # toque curto num botão só com "ao segurar": nada
        self.apertar(3, segurar=True)
        self.tecla.assert_called_once_with("ctrl+v")

    def test_alternar(self):
        self.j.dados["acoes"].append({"id": "rec", "nome": "Rec", "icone": "record", "tipo": "alternar",
                                      "valor": ["copiar", "colar"], "alvo": "botao"})
        self.j.ligar(0, "botoes", 1, "rec")
        for _ in range(3):
            self.apertar(1)
        self.assertEqual([c.args[0] for c in self.tecla.call_args_list], ["ctrl+c", "ctrl+v", "ctrl+c"])

    def test_perfil_e_camada(self):
        self.j.ligar(0, "botoes", 0, "perfil-proximo")
        self.j.ligar(0, "botoes", 1, "camada-3")
        self.apertar(1)
        self.j.deck.ir_para_camada.assert_called_once_with(2)
        self.assertEqual(self.j.camada_hw, 2)
        perfil = self.j.perfil
        self.j.ligar(0, "botoes", 0, "perfil-proximo")
        self.j.camada_hw = 0
        self.apertar(0)
        self.assertNotEqual(self.j.perfil, perfil)
        self.assertEqual(self.j.cfg["perfilAtivo"]["6P6B"], self.j.perfil)

    def test_macro_em_ordem_com_esperas(self):
        self.j.dados["acoes"].append({"id": "m", "nome": "M", "icone": "list", "tipo": "macro", "alvo": "botao",
                                      "valor": "tecla ctrl+a\nespera 300\ntecla ctrl+c"})
        self.j.ligar(0, "botoes", 4, "m")
        self.j.estado(snap([0.5] * 6, apertados=[4], btns=[False] * 4 + [True, False]))
        self.assertEqual(self.tecla.call_args_list, [mock.call("ctrl+a")])
        self.assertEqual(self.j.agendados[0][0], 40)
        self.j.rodar_agendados()
        self.assertEqual([c.args[0] for c in self.tecla.call_args_list], ["ctrl+a", "ctrl+c"])

    def test_perfil_pelo_programa_e_volta(self):
        self.j.dados["perfis"]["Outro"]["programas"] = ["resolve"]
        inicial = self.j.perfil
        ativa = [True]
        self.j.isActiveWindow = lambda: ativa[0]
        self.j._foco_mudou("resolve Resolve")               # o KWin avisa enquanto a janela do app ainda parece ativa
        ativa[0] = False                                    # ...e ela só perde o foco logo depois
        self.j.rodar_agendados()
        self.assertEqual(self.j.perfil, "Outro")
        self.j._foco_mudou("firefox firefox")               # saiu do Resolve: volta ao perfil escolhido à mão
        self.j.rodar_agendados()
        self.assertEqual(self.j.perfil, inicial)

    def test_arrastar_troca_e_desfazer_volta(self):
        self.j.ligar(0, "botoes", 0, "copiar")
        self.j.ligar(0, "botoes", 1, "colar")
        self.j.trocar_vinculos("botoes", 0, 1)
        cam = self.j.dados["perfis"][self.j.perfil]["camadas"][0]["botoes"]
        self.assertEqual((cam[0]["acao"], cam[1]["acao"]), ("colar", "copiar"))
        self.j.desfazer()
        cam = self.j.dados["perfis"][self.j.perfil]["camadas"][0]["botoes"]
        self.assertEqual((cam[0]["acao"], cam[1]["acao"]), ("copiar", "colar"))
        self.assertEqual(self.j.historico, [])

    def test_som_e_parar_sons(self):
        self.j.sons = mock.Mock()
        aid = dados.acao_som(self.j.dados, "/sons/buzina.mp3")
        self.j.ligar(0, "botoes", 0, aid)
        self.j.ligar(0, "botoes", 1, "parar-sons")
        self.apertar(0)
        self.j.sons.tocar.assert_called_once_with(aid, dados.acao(self.j.dados, aid)["valor"])
        self.apertar(1)
        self.j.sons.parar_tudo.assert_called_once_with()

    def test_obs(self):
        self.j.ligar(0, "botoes", 0, "obs-togglerecord")
        self.apertar(0)
        self.j.obs.enviar.assert_called_once_with("ToggleRecord", None)


if __name__ == "__main__":
    unittest.main()
