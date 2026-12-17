import ast
import glob
import os
import string
import sys
import unittest

APP = os.path.join(os.path.dirname(__file__), "..", "app")
sys.path.insert(0, APP)
import i18n  # noqa: E402
from i18n import EN, tr  # noqa: E402


def campos(texto):
    return {nome for _, nome, _, _ in string.Formatter().parse(texto) if nome}


def chaves_no_codigo():
    """Cada tr("literal", ...) de app/*.py: (arquivo, linha, literal)."""
    for arq in sorted(glob.glob(os.path.join(APP, "*.py"))):
        with open(arq, encoding="utf-8") as f:
            arvore = ast.parse(f.read())
        for n in ast.walk(arvore):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tr" and n.args
                    and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                yield os.path.basename(arq), n.lineno, n.args[0].value


class Traducoes(unittest.TestCase):
    def test_todo_tr_tem_traducao(self):
        achados = list(chaves_no_codigo())
        self.assertGreater(len(achados), 100)
        faltando = [f"{a}:{l} {k!r}" for a, l, k in achados if k not in EN]
        self.assertEqual(faltando, [])

    def test_mesmos_campos(self):
        for pt, en in EN.items():
            self.assertEqual(campos(pt), campos(en), pt)

    def test_textos_montados_fora_do_tr(self):
        """Nomes guardados em constantes ou nos dados, traduzidos só na hora de mostrar."""
        import dados
        import widgets
        textos = [n for n, _ in widgets.CORES_PRONTAS] + dados.ABAS["botao"] + dados.ABAS["pot"]
        textos += [nome for nome, _, _ in dados.OBS_REQUISICOES.values()]
        mesmos = ("Master", "Spotify", "Discord", "Chrome", "Firefox")  # iguais em inglês
        textos += [a["nome"] for a in dados.acoes_prontas()
                   if not a["id"].startswith(("ed-", "tecla-")) and a["nome"] not in mesmos]
        with open(os.path.join(APP, "ejdeck.py"), encoding="utf-8") as f:
            arvore = ast.parse(f.read())
        for n in arvore.body:  # TIPOS, SUBTITULO e SISTEMA, sem importar o Qt
            if isinstance(n, ast.Assign) and n.targets[0].id in ("TIPOS", "SUBTITULO", "SISTEMA"):
                valor = ast.literal_eval(n.value)
                if n.targets[0].id == "TIPOS":
                    textos += [rot for lista in valor.values() for _, rot in lista]
                elif n.targets[0].id == "SISTEMA":
                    textos += list(valor.values())
                else:
                    textos.append(valor)
        self.assertEqual([t for t in textos if t not in EN], [])

    def test_tr(self):
        antes = i18n.IDIOMA
        try:
            i18n.definir("pt")
            self.assertEqual(tr("Camada {n}", n=2), "Camada 2")
            self.assertEqual(tr("Nome que o usuário criou"), "Nome que o usuário criou")
            i18n.definir("en")
            self.assertEqual(tr("Camada {n}", n=2), "Layer 2")
            self.assertEqual(tr("Desfazer"), "Undo")
            self.assertEqual(tr("Nome que o usuário criou"), "Nome que o usuário criou")
        finally:
            i18n.definir(antes)


if __name__ == "__main__":
    unittest.main()
