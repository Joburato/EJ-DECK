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


if __name__ == "__main__":
    unittest.main()
