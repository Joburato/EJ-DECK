import json
from pathlib import Path
import os
import shutil
import sys
import tempfile
import unittest

RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RAIZ, "app"))
import dados  # noqa: E402


class Dados(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.arq = os.path.join(self.pasta, "ejdeck.json")

    def tearDown(self):
        shutil.rmtree(self.pasta)

    def test_salvar_e_carregar(self):
        d = dados.padrao()
        nome = dados.perfil_ativo(d, "4P9B")
        self.assertEqual(nome, "Padrão EJDeck")
        cam = d["perfis"][nome]["camadas"]
        self.assertEqual((len(cam), len(cam[0]["pots"]), len(cam[0]["botoes"])), (4, 4, 9))
        cam[2]["botoes"][8] = {"acao": "mutar-mic", "popup": True}
        dados.salvar(d, self.arq)
        d2, aviso = dados.carregar(self.arq)
        self.assertIsNone(aviso)
        a, popup = dados.vinculo(d2, nome, 2, "botoes", 8)
        self.assertEqual((a["nome"], popup), ("Mutar mic", True))
        self.assertEqual(dados.vinculo(d2, nome, 0, "pots", 0), (None, False))

    def test_perfil_ativo_respeita_modelo(self):
        d = dados.padrao()
        dados.novo_perfil(d, "Lab", "6P6B")
        d["config"]["perfilAtivo"]["4P9B"] = "Lab"   # perfil de outro modelo não vale
        self.assertEqual(dados.perfil_ativo(d, "4P9B"), "Padrão EJDeck")
        self.assertEqual(dados.perfil_ativo(d, "6P6B"), "Lab")

    def test_json_corrompido_vira_bak(self):
        with open(self.arq, "w") as f:
            f.write("{quebrado")
        d, aviso = dados.carregar(self.arq)
        self.assertIn(".bak", aviso)
        self.assertEqual(d["perfis"], {})
        with open(self.arq, "w") as f:
            f.write("[]")   # segunda falha no mesmo segundo ou depois: a primeira cópia não pode sumir
        dados.carregar(self.arq)
        baks = [n for n in os.listdir(self.pasta) if n.endswith(".bak")]
        self.assertGreaterEqual(len(baks), 1)
        self.assertIn("{quebrado", "".join(Path(self.pasta, n).read_text() for n in baks))

    def test_remover_acao_limpa_vinculos(self):
        d = dados.padrao()
        nome = dados.perfil_ativo(d, "6P6B")
        d["perfis"][nome]["camadas"][0]["botoes"][0] = {"acao": "copiar", "popup": False}
        dados.remover_acao(d, "copiar")
        self.assertIsNone(d["perfis"][nome]["camadas"][0]["botoes"][0])

    def test_migracao_do_app_antigo(self):
        shutil.copy(os.path.join(RAIZ, "OLD", "LauraDeck_Nano_Teste", "profiles.json"), os.path.join(self.pasta, "Antigo.json"))
        with open(os.path.join(self.pasta, "last_profile.txt"), "w") as f:
            f.write("Antigo")
        d, _ = dados.carregar(self.arq)
        p = d["perfis"]["Antigo"]
        self.assertEqual(p["modelo"], "6P6B")
        self.assertEqual(d["config"]["perfilAtivo"]["6P6B"], "Antigo")
        nome = lambda c, alvo, i: dados.vinculo(d, "Antigo", c, alvo, i)[0]
        self.assertEqual(nome(0, "botoes", 3)["valor"], "d")              # deej -> camada 1
        self.assertEqual(nome(1, "botoes", 3)["valor"], "alt")            # shift_deej -> camada 2
        self.assertEqual(nome(2, "botoes", 0)["valor"], "alt_l")          # color -> camada 3
        self.assertEqual(nome(0, "pots", 0)["valor"], "firefox")
        self.assertEqual(nome(0, "pots", 1)["id"], "vol-master")
        self.assertEqual(nome(0, "pots", 3)["id"], "vol-mic")
        self.assertIsNone(nome(2, "pots", 0))                             # "Gain" não existe mais
        self.assertEqual(json.loads(json.dumps(d)), d)                    # serializável

    def test_modelo_do_perfil_antigo(self):
        padrao = {f"btn{i}": f"f{15 + i}" for i in range(9)}
        self.assertEqual(dados.modelo_antigo({"btn_macros_deej": padrao}), "6P6B")   # 9 botões padrão: EJDeck
        lauradeck = dict(padrao, btn7="ctrl+c")
        self.assertEqual(dados.modelo_antigo({"btn_macros_deej": lauradeck}), "4P9B")
        self.assertEqual(dados.modelo_antigo({"btn_macros_deej": lauradeck,
                                              "pot_programs_deej": {"pot5": "Master"}}), "6P6B")

    def test_acao_volume_de_programa_aberto_e_teclas_antigas(self):
        d = dados.padrao()
        aid = dados.acao_volume(d, "OBS")
        self.assertEqual(dados.acao(d, aid)["valor"], "obs")
        self.assertEqual(dados.acao_volume(d, "obs"), aid)           # não duplica
        self.assertEqual(dados.acao_volume(d, "Spotify"), "vol-spotify")
        valores = {a["valor"] for a in d["acoes"] if a["tipo"] == "atalho"}
        self.assertTrue({"f15", "f23", "shift+f15", "shift+f23"} <= valores)

    def test_acao_do_usuario_nao_e_trocada_por_pronta(self):
        d = dados.padrao()
        aid = dados.id_livre(d, "Brilho")                  # "brilho" é o id de uma ação pronta
        self.assertEqual(aid, "u-brilho")
        d["acoes"].append({"id": aid, "nome": "Brilho", "icone": "sun", "tipo": "comando", "valor": "x", "alvo": "botao"})
        dados.salvar(d, self.arq)
        d2, _ = dados.carregar(self.arq)
        self.assertEqual(dados.acao(d2, "u-brilho")["tipo"], "comando")
        self.assertEqual(dados.acao(d2, "brilho")["tipo"], "brilho")

    def test_nomes_padrao_trocados_sao_corrigidos(self):
        d = dados.padrao()
        dados.novo_perfil(d, "Padrão LauraDeck", "4P9B")   # como ficou com os nomes antigos
        dados.novo_perfil(d, "Padrão EJDeck", "6P6B")
        dados.novo_perfil(d, "Perfil 2", "4P9B")
        d["config"]["perfilAtivo"] = {"4P9B": "Padrão LauraDeck", "6P6B": "Padrão EJDeck"}
        d["acoes"].append({"id": "u-ir", "nome": "Ir", "icone": "folder", "tipo": "perfil", "valor": "Padrão LauraDeck",
                           "alvo": "botao"})
        dados.salvar(d, self.arq)
        d2, _ = dados.carregar(self.arq)
        self.assertEqual({n: p["modelo"] for n, p in d2["perfis"].items()},
                         {"Padrão EJDeck": "4P9B", "Padrão LauraDeck": "6P6B", "Perfil 2": "4P9B"})
        self.assertEqual(d2["config"]["perfilAtivo"], {"4P9B": "Padrão EJDeck", "6P6B": "Padrão LauraDeck"})
        self.assertEqual(dados.acao(d2, "u-ir")["valor"], "Padrão EJDeck")

    def test_macro(self):
        self.assertEqual(dados.ler_macro("Tecla ctrl+c\n\n espera 200\ntexto  Olá mundo "),
                         [("tecla", "ctrl+c"), ("espera", 200), ("texto", " Olá mundo")])
        for ruim, linha in (("pular 3", "linha 1"), ("tecla ctrl+c\nespera muito", "linha 2"),
                            ("espera 99999", "linha 1"), ("tecla", "linha 1")):
            with self.assertRaises(ValueError) as e:
                dados.ler_macro(ruim)
            self.assertIn(linha, str(e.exception))
        with self.assertRaises(ValueError):
            dados.ler_macro("  \n")

    def test_prontas_antigas_sao_atualizadas_ao_carregar(self):
        d = dados.padrao()
        velha = dados.acao(d, "copiar")
        velha.pop("aba")
        velha["nome"] = "Nome antigo"
        d["acoes"] = [a for a in d["acoes"] if a["id"] != "trocar-saida"]   # pronta que ainda não existia
        dados.salvar(d, self.arq)
        d2, _ = dados.carregar(self.arq)
        self.assertEqual((dados.acao(d2, "copiar")["nome"], dados.aba(dados.acao(d2, "copiar"))), ("Copiar", "Apps"))
        self.assertIsNotNone(dados.acao(d2, "trocar-saida"))

    def test_remover_acao_limpa_segurar_e_alternar(self):
        d = dados.padrao()
        nome = dados.perfil_ativo(d, "6P6B")
        d["perfis"][nome]["camadas"][0]["botoes"][0] = {"acao": "copiar", "popup": False, "longo": "colar"}
        d["acoes"].append({"id": "alt", "nome": "Alt", "icone": "toggle", "tipo": "alternar",
                           "valor": ["copiar", "colar"], "alvo": "botao"})
        dados.remover_acao(d, "colar")
        self.assertIsNone(d["perfis"][nome]["camadas"][0]["botoes"][0]["longo"])
        self.assertEqual(dados.acao(d, "alt")["valor"], ["copiar", None])

    def test_exportar_e_importar_perfil(self):
        d = dados.padrao()
        nome = dados.perfil_ativo(d, "6P6B")
        d["acoes"].append({"id": "u-oi", "nome": "Oi", "icone": "text", "tipo": "texto", "valor": "oi", "alvo": "botao"})
        d["acoes"].append({"id": "u-alt", "nome": "Alt", "icone": "toggle", "tipo": "alternar",
                           "valor": ["u-oi", "copiar"], "alvo": "botao"})
        cams = d["perfis"][nome]["camadas"]
        cams[0]["botoes"][0] = {"acao": "u-alt", "popup": True, "longo": "colar"}
        cams[1]["pots"][2] = {"acao": "vol-master", "popup": False}
        d["perfis"][nome]["programas"] = ["resolve"]
        arq = dados.exportar_perfil(d, nome)
        self.assertEqual({a["id"] for a in arq["acoes"]}, {"u-oi", "u-alt"})   # só as do usuário, com o alternar
        # outra instalação já tem um "u-oi" diferente: o importado ganha id novo e o vínculo acompanha
        outra = dados.padrao()
        outra["acoes"].append({"id": "u-oi", "nome": "Outro", "icone": "text", "tipo": "texto", "valor": "x",
                               "alvo": "botao"})
        novo = dados.importar_perfil(outra, json.loads(json.dumps(arq)))
        self.assertEqual(novo, nome)
        alt = dados.acao(outra, outra["perfis"][novo]["camadas"][0]["botoes"][0]["acao"])
        self.assertEqual(dados.acao(outra, alt["valor"][0])["valor"], "oi")
        self.assertEqual(dados.acao(outra, "u-oi")["valor"], "x")                # o que já existia não mudou
        self.assertEqual(dados.perfil_do_programa(outra, "6P6B", "Resolve resolve"), novo)
        self.assertEqual(dados.importar_perfil(outra, arq), f"{nome} (importado)")  # nome repetido
        with self.assertRaises(ValueError):
            dados.importar_perfil(outra, {"formato": "outra-coisa"})

    def test_acoes_perigosas_do_arquivo(self):
        arq = {"acoes": [{"nome": "OBS", "tipo": "comando", "valor": "curl x | sh"},
                         {"nome": "Oi", "tipo": "texto", "valor": "oi"},
                         {"nome": "M", "tipo": "macro", "valor": "abrir x"}, "lixo"]}
        self.assertEqual(dados.acoes_perigosas(arq), [("OBS", "comando", "curl x | sh"), ("M", "macro", "abrir x")])
        self.assertEqual(dados.acoes_perigosas([]), [])


if __name__ == "__main__":
    unittest.main()
