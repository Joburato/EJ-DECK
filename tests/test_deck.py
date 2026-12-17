import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import deck  # noqa: E402


class Protocolo(unittest.TestCase):
    def test_id_v2(self):
        m = deck.parse_linha("ID:EJDECK;V:2;MODELO:4P9B;P:4;B:11;L:3\r\n")
        self.assertEqual(m, {"tipo": "id", "versao": 2, "modelo": "4P9B", "n_pots": 4, "n_btns": 11})

    def test_estado_v2(self):
        m = deck.parse_linha("P:0,512,1023;B:0,1,0")
        self.assertEqual(m, {"tipo": "estado", "pots": [0, 512, 1023], "btns": [False, True, False], "v1": False})

    def test_estado_v1(self):
        m = deck.parse_linha("P:1,2,3,4,5,6;B:0,0,0,0,0,0,1,0;M:1;S:0")
        self.assertTrue(m["v1"])
        self.assertEqual(deck.modelo_v1(len(m["pots"]), len(m["btns"])), "6P6B")

    def test_erro_e_lixo(self):
        self.assertEqual(deck.parse_linha("ERR:XYZ"), {"tipo": "erro", "cmd": "XYZ"})
        for lixo in ("", "\x00\xff", "P:1,2;B:", "P:1,a;B:0", "ID:EJDECK;V:2", "Hello"):
            self.assertIsNone(deck.parse_linha(lixo), lixo)


class Normalizacao(unittest.TestCase):
    def test_zona_morta_alcanca_pontas(self):
        self.assertEqual(deck.normalizar(5), 0.0)
        self.assertEqual(deck.normalizar(1015), 1.0)
        self.assertAlmostEqual(deck.normalizar(512), 512 / 1023)

    def test_calibracao_por_aparelho(self):
        self.assertEqual(deck.normalizar(100, 100, 900), 0.0)
        self.assertEqual(deck.normalizar(900, 100, 900), 1.0)
        self.assertAlmostEqual(deck.normalizar(500, 100, 900), 0.5)
        self.assertEqual(deck.normalizar(50, 100, 900), 0.0)   # fora da faixa: corta

    def test_pot_parado_nao_bloqueia_calibracao(self):
        cal, parados = deck.resultado_calibracao([10, 1020, 0], [1000, 1023, 1023])
        self.assertEqual(parados, [1])
        self.assertEqual(cal, {"min": [10, 0, 0], "max": [1000, 1023, 1023]})


class CentroEFino(unittest.TestCase):
    def test_centro(self):
        self.assertEqual([deck.centro(x) for x in (0.0, 0.46, 0.5, 0.54, 1.0)], [0.0, 0.5, 0.5, 0.5, 1.0])
        valores = [deck.centro(x / 100) for x in range(101)]
        self.assertEqual(valores, sorted(valores))          # nunca volta para trás ao girar

    def test_fino(self):
        self.assertAlmostEqual(deck.fino(0.5, 0.25), 0.55)
        self.assertEqual((deck.fino(0.99, 0.5), deck.fino(0.01, -0.5)), (1.0, 0.0))


class DebounceV1(unittest.TestCase):
    def test_ignora_repique_e_solta_depois(self):
        d = deck.Debounce(1)
        self.assertEqual(d.filtrar([True], 0.000), [True])
        self.assertEqual(d.filtrar([False], 0.005), [True])   # repique < 25 ms
        self.assertEqual(d.filtrar([True], 0.010), [True])
        self.assertEqual(d.filtrar([False], 0.015), [True])   # último repique ignorado...
        self.assertEqual(d.filtrar([False], 0.040), [False])  # ...e a nova chamada solta o botão


class CicloDeCamadas(unittest.TestCase):
    def apertar(self, c, shift=False):
        c.atualizar(True, shift)
        c.atualizar(False, shift)
        return c.leds()

    def test_mode_avanca_e_volta_ao_inicio(self):
        c = deck.Camadas()
        self.assertEqual(c.leds(), "L:0,0,0")
        self.assertEqual([self.apertar(c) for _ in range(4)], ["L:1,0,0", "L:0,1,0", "L:1,1,0", "L:0,0,0"])
        self.assertEqual(c.camada, 0)

    def test_segurar_mode_conta_uma_vez(self):
        c = deck.Camadas()
        self.assertTrue(c.atualizar(True, False))
        self.assertFalse(c.atualizar(True, False))
        self.assertEqual(c.camada, 1)

    def test_shift_mode_volta_e_acende_led_shift(self):
        c = deck.Camadas()
        self.assertEqual(self.apertar(c, shift=True), "L:1,1,1")
        self.assertEqual(c.camada, 3)


class EstadoDoDeck(unittest.TestCase):
    def deck_falso(self):
        d = deck.Deck.__new__(deck.Deck)  # sem thread nem porta
        d.ser, d._debounce, d._cal_ativa, d.cal = None, None, None, None
        d.info = {"modelo": "6P6B", "versao": 2, "n_pots": 6, "n_macros": 6}
        d.camadas, d.raw, d.pots, d.btns, d.apertados = deck.Camadas(), [], [], [], []
        d.eventos = []
        d.ao_mudar = lambda ev, _: d.eventos.append(ev)
        return d

    def test_linha_cortada_e_ignorada(self):
        d = self.deck_falso()
        d._estado(deck.parse_linha("P:1,2,3,4,5,6;B:0,0,1"))
        self.assertEqual((d.eventos, d.camadas.camada), ([], 0))

    def test_aperto_de_macro_e_mode(self):
        d = self.deck_falso()
        d._estado(deck.parse_linha("P:0,0,0,0,0,1023;B:0,1,0,0,0,0,1,0"))
        self.assertEqual((d.apertados, d.camadas.camada, d.pots[5]), ([1], 1, 1.0))


class Firmware(unittest.TestCase):
    def test_recupera_nano_sem_firmware_pela_porta(self):
        import threading
        from unittest import mock
        d = deck.Deck.__new__(deck.Deck)  # sem thread nem porta, como um Nano que nunca se identificou
        d.ser, d.info, d._pausado = None, None, threading.Event()
        d._recusadas = {("/dev/ttyUSB0", "hw"), ("/dev/ttyUSB1", "hw")}
        with mock.patch.object(deck, "gravar_hex", return_value=(True, "ok")) as g:
            self.assertEqual(d.gravar_firmware("x.hex", "/dev/ttyUSB0"), (True, "ok"))
        g.assert_called_once_with("/dev/ttyUSB0", "x.hex")
        self.assertEqual(d._recusadas, {("/dev/ttyUSB1", "hw")})   # a porta gravada volta a ser testada
        self.assertFalse(d._pausado.is_set())
        self.assertEqual(deck.Deck.gravar_firmware(d, "x.hex"), (False, "Nenhuma porta escolhida."))

    def test_hex_por_modelo(self):
        for modelo, n in deck.NUM_MODELO.items():
            h = deck.hex_do_modelo(modelo)
            if h:  # firmware/build não é versionado
                self.assertIn(f"modelo{n}", h)
        self.assertIsNone(deck.hex_do_modelo("9P9B"))


if __name__ == "__main__":
    unittest.main()
