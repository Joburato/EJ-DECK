"""Observador de foco contra o KWin de verdade (pulado fora do KDE). Usa nomes próprios de serviço e de script,
para não mexer no EJ//DECK que estiver aberto."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from PySide6.QtCore import QCoreApplication, QTimer  # noqa: E402

import foco  # noqa: E402

APP = QCoreApplication.instance() or QCoreApplication([])


def kwin_disponivel():
    if foco.WINDOWS:
        return False
    from PySide6.QtDBus import QDBusConnection
    bus = QDBusConnection.sessionBus()
    return bus.isConnected() and bus.interface().isServiceRegistered("org.kde.KWin").value()


@unittest.skipUnless(kwin_disponivel(), "precisa do KWin (KDE Plasma)")
class FocoKWin(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.antigo, foco.PROFILE_DIR = foco.PROFILE_DIR, self.pasta
        self.f = foco.Foco(servico="io.github.ejdeck.teste", script="ejdeck-foco-teste")

    def tearDown(self):
        self.f.desligar()
        foco.PROFILE_DIR = self.antigo
        shutil.rmtree(self.pasta)

    def carregado(self):
        return self.f._kwin().call("isScriptLoaded", "ejdeck-foco-teste").arguments()[0]

    def test_liga_desliga_e_liga_de_novo(self):
        nomes = []
        self.f.mudou.connect(nomes.append)
        self.f.ligar()
        self.assertTrue(self.carregado())
        QTimer.singleShot(1500, APP.quit)
        self.f.mudou.connect(lambda _: APP.quit())
        APP.exec()
        self.assertTrue(nomes, "o script do KWin deveria avisar a janela em foco ao carregar")
        self.f.desligar()
        self.assertFalse(self.carregado())
        self.f.ligar()                                       # liga de novo depois de desligar
        self.assertTrue(self.carregado())


if __name__ == "__main__":
    unittest.main()
