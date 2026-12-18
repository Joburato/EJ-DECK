import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import sistema  # noqa: E402


class Combos(unittest.TestCase):
    def test_separar(self):
        self.assertEqual(sistema.separar_combo("Ctrl+Shift+M"), ["ctrl", "shift", "m"])
        self.assertEqual(sistema.separar_combo("windows++"), ["windows", "+"])
        self.assertEqual(sistema.separar_combo("page down"), ["page down"])
        self.assertEqual(sistema.separar_combo("+"), ["+"])

    def test_grupo_de_programas(self):
        self.assertEqual(sistema.nomes_do_grupo("Discord, TeamSpeak ,, "), ["discord", "teamspeak"])

    def test_lento_pula_valores_do_meio(self):
        import threading
        feitos, solta = [], threading.Event()

        def lento(v):
            solta.wait(2)
            feitos.append(v)
        l = sistema.Lento(lento, "teste")
        l.pedir(1)
        for v in (2, 3, 4):                                 # chegam enquanto o 1 ainda roda
            l.pedir(v)
        solta.set()
        for _ in range(100):
            if feitos[-1:] == [4]:
                break
            threading.Event().wait(0.02)
        self.assertEqual(feitos[-1], 4)
        self.assertLessEqual(len(feitos), 2)                # o 2 e o 3 foram pulados

    @unittest.skipIf(sistema.WINDOWS, "nomes do evdev só no Linux")
    def test_nomes_dos_editores_tem_tecla_no_linux(self):
        try:
            import evdev  # noqa: F401
        except ImportError:
            self.skipTest("evdev não instalado")
        import dados
        for a in dados.acoes_prontas():
            if a["tipo"] in ("atalho", "editor"):
                for combo in (a["valor"] if a["tipo"] == "editor" else [a["valor"]]):
                    self.assertNotIn(None, [sistema._codigo(p) for p in sistema.separar_combo(combo)], combo)


@unittest.skipIf(sys.platform == "win32", "atalho de menu é do AppImage")
class MenuDoAppImage(unittest.TestCase):
    def setUp(self):
        import shutil
        import tempfile
        from unittest import mock
        self.pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.pasta)
        self.menu = os.path.join(self.pasta, "applications", "ejdeck.desktop")
        self.icone = os.path.join(self.pasta, "icons", "ejdeck.png")
        self.logo = os.path.join(self.pasta, "logo.png")
        with open(self.logo, "wb") as f:
            f.write(b"\x89PNG logo")
        for alvo, valor in (("MENU_LINUX", self.menu), ("ICONE_LINUX", self.icone)):
            p = mock.patch.object(sistema, alvo, valor)
            p.start()
            self.addCleanup(p.stop)
        self.env = mock.patch.dict(os.environ, {"APPIMAGE": "/home/eu/Área de trabalho/EJ $DECK.AppImage"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_cria_corrige_e_remove(self):
        sistema.no_menu(True, self.logo)
        texto = open(self.menu, encoding="utf-8").read()
        self.assertIn('Exec="/home/eu/Área de trabalho/EJ \\\\$DECK.AppImage"\n', texto)  # $ com as duas camadas
        self.assertIn(f"Icon={self.icone}\n", texto)  # caminho completo, sem depender do cache de ícones
        self.assertEqual(open(self.icone, "rb").read(), b"\x89PNG logo")

        antes = os.stat(self.menu).st_mtime_ns
        sistema.no_menu(True, self.logo)  # nada mudou: não regrava (o KDE refaria o cache do menu)
        self.assertEqual(os.stat(self.menu).st_mtime_ns, antes)

        os.environ["APPIMAGE"] = "/opt/EJDECK.AppImage"  # o usuário moveu o arquivo
        sistema.no_menu(True, self.logo)
        self.assertIn('Exec="/opt/EJDECK.AppImage"\n', open(self.menu, encoding="utf-8").read())

        sistema.no_menu(False, self.logo)
        self.assertFalse(os.path.exists(self.menu) or os.path.exists(self.icone))

    def test_outra_copia_nao_toma_o_atalho(self):
        instalada, teste = (os.path.join(self.pasta, n) for n in ("EJDECK.AppImage", "teste.AppImage"))
        for c in (instalada, teste):
            open(c, "w").close()
        os.environ["APPIMAGE"] = instalada
        sistema.no_menu(True, self.logo)
        os.environ["APPIMAGE"] = teste  # abriu uma cópia baixada para testar
        self.assertFalse(sistema.atalho_e_meu(self.menu))  # a instalada ainda existe: não mexe
        os.remove(instalada)  # a instalada foi movida ou apagada
        self.assertTrue(sistema.atalho_e_meu(self.menu))
        self.assertTrue(sistema.atalho_e_meu(os.path.join(self.pasta, "nao-existe.desktop")))  # sem atalho: cria


class ExecDoDesktop(unittest.TestCase):
    def test_glib_le_de_volta_o_caminho_certo(self):
        try:
            from gi.repository import GLib
        except ImportError:
            self.skipTest("sem PyGObject")
        for caminho in ("/home/eu/Área de trabalho/EJ.AppImage", "/x/EJ $DECK.AppImage", '/x/a "b" `c`.AppImage',
                        "/x/barra\\nome.AppImage"):
            k = GLib.KeyFile()
            texto = f"[Desktop Entry]\nExec={sistema._exec_desktop([caminho, '--bandeja'])}\n"
            k.load_from_data(texto, len(texto.encode("utf-8")), GLib.KeyFileFlags.NONE)
            self.assertEqual(GLib.shell_parse_argv(k.get_string("Desktop Entry", "Exec"))[1],
                             [caminho, "--bandeja"], caminho)


if __name__ == "__main__":
    unittest.main()
