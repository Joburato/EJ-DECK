"""Atualização automática: comparar versões, escolher o pacote, conferir o SHA-256 e trocar o AppImage."""
import hashlib
import os
import pathlib
import shutil
import ssl
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import atualizar  # noqa: E402

RELEASE = {"versao": "v2.1.0", "pagina": "https://exemplo/rel", "arquivos": {
    "EJDECK-2.1.0-linux-x86_64.AppImage": {"url": "u1", "sha256": "a" * 64},
    "EJDECK-2.1.0-windows-setup.exe": {"url": "u2", "sha256": "b" * 64},
    "EJDECK-2.1.0-windows-portable.zip": {"url": "u3", "sha256": "c" * 64}}}


class Versoes(unittest.TestCase):
    def test_comparar(self):
        self.assertEqual(atualizar.numero("v2.10.3"), (2, 10, 3))
        self.assertIsNone(atualizar.numero("dev"))
        self.assertTrue(atualizar.mais_nova("2.0.0", "v2.0.1"))
        self.assertTrue(atualizar.mais_nova("2.9.0", "v2.10.0"))     # 10 > 9, não comparação de texto
        self.assertFalse(atualizar.mais_nova("2.1.0", "v2.1.0"))
        self.assertFalse(atualizar.mais_nova("dev", "v9.9.9"))       # do código-fonte nunca atualiza

    def test_pacote_da_instalacao(self):
        self.assertEqual(atualizar.arquivo_para(RELEASE, "windows")[0], "EJDECK-2.1.0-windows-setup.exe")
        self.assertEqual(atualizar.arquivo_para(RELEASE, "appimage")[0], "EJDECK-2.1.0-linux-x86_64.AppImage")
        self.assertIsNone(atualizar.arquivo_para(RELEASE, "portatil"))
        with mock.patch.dict(os.environ, {"APPIMAGE": "/x/EJDECK.AppImage"}):
            self.assertEqual(atualizar.instalacao(), "appimage")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(atualizar.instalacao(), "fonte")


@unittest.skipIf(sys.platform == "win32", "no Windows o Python usa os certificados do sistema")
class Certificados(unittest.TestCase):
    def test_usa_o_arquivo_do_sistema_mesmo_com_openssl_de_outra_distro(self):
        pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, pasta)
        vazio = os.path.join(pasta, "vazio.pem")  # caminho de outra distro, que aqui não existe
        real = next(c for c in atualizar.CERTIFICADOS if os.path.isfile(c))
        ctx = atualizar.contexto_ssl((vazio, real))
        self.assertGreater(ctx.cert_store_stats()["x509_ca"], 50)  # carregou as autoridades do sistema
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)      # e continua conferindo o certificado


class Download(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.origem = pathlib.Path(self.pasta, "pacote.bin")
        self.origem.write_bytes(b"conteudo do pacote" * 1000)
        self.hash = hashlib.sha256(self.origem.read_bytes()).hexdigest()
        self.url = self.origem.as_uri()  # file:// faz o papel do GitHub
        self.destino = os.path.join(self.pasta, "baixado.bin")

    def tearDown(self):
        shutil.rmtree(self.pasta)

    def test_hash_certo_baixa(self):
        progresso = []
        atualizar.baixar(self.url, self.hash, self.destino, progresso.append)
        self.assertEqual(pathlib.Path(self.destino).read_bytes(), self.origem.read_bytes())
        self.assertEqual(progresso[-1], 1.0)

    def test_hash_errado_ou_ausente_nao_deixa_arquivo(self):
        for ruim in ("0" * 64, "", "sha256:nao-e-hex"):
            with self.assertRaises(ValueError):
                atualizar.baixar(self.url, ruim, self.destino)
            self.assertEqual([n for n in os.listdir(self.pasta) if n != "pacote.bin"], [])  # nem .parte sobra

    def test_troca_do_appimage(self):
        atual = pathlib.Path(self.pasta, "EJDECK.AppImage")
        atual.write_bytes(b"velho")
        novo = pathlib.Path(self.pasta, ".novo")
        novo.write_bytes(b"novo")
        with mock.patch.dict(os.environ, {"APPIMAGE": str(atual)}):
            self.assertTrue(atualizar.destino_do_download("appimage", "x").startswith(self.pasta))
            self.assertEqual(atualizar.trocar_appimage(str(novo)), str(atual))
        self.assertEqual(atual.read_bytes(), b"novo")
        self.assertTrue(os.access(atual, os.X_OK))


class FluxoNaJanela(unittest.TestCase):
    def setUp(self):
        import ejdeck
        self.ej = ejdeck
        mock.patch.object(ejdeck, "trava", create=True).start()
        mock.patch.object(ejdeck.QApplication, "quit").start()
        self.instalar = mock.patch.object(ejdeck.atualizar, "instalar").start()
        self.addCleanup(mock.patch.stopall)

    def janela(self, visivel):
        from types import SimpleNamespace
        j = SimpleNamespace(baixando=True, atualizacao_pronta=None, foco=mock.Mock(), deck=mock.Mock(),
                            tray=mock.Mock(), isVisible=lambda: visivel)
        j.sair = lambda: self.ej.Janela.sair(j)
        return j

    def test_janela_escondida_instala_ja(self):
        j = self.janela(False)
        self.ej.Janela._ao_baixar_atualizacao(j, True, "/tmp/novo", "appimage")
        self.instalar.assert_called_once_with("appimage", "/tmp/novo")
        self.assertEqual((j.baixando, j.atualizacao_pronta), (False, None))

    def test_ao_sair_instala_o_que_ficou_pronto(self):
        j = self.janela(True)
        j.atualizacao_pronta = ("windows", "C:/tmp/setup.exe")   # a pessoa escolheu "Ao sair"
        self.ej.Janela.sair(j)
        self.instalar.assert_called_once_with("windows", "C:/tmp/setup.exe")

    def test_um_download_por_vez(self):
        j = self.janela(True)
        with mock.patch.object(self.ej.QMessageBox, "information") as aviso, \
                mock.patch.object(self.ej.threading, "Thread") as thread:
            self.ej.Janela._baixar_atualizacao(j, {"versao": "v2.1.0"}, "appimage", ("x", {}))
        thread.assert_not_called()
        aviso.assert_called_once()


if __name__ == "__main__":
    unittest.main()
