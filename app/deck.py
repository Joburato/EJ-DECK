"""Conversa com o deck: acha a porta, entende o protocolo v1/v2, calibra os pots,
cicla as 4 camadas pelo MODE e grava o firmware com o avrdude.

Protocolo completo no README. Resumo:
  v2  ID:EJDECK;V:2;MODELO:6P6B;P:6;B:8;L:3   e   P:...;B:...   (PC manda ? e L:a,b,c)
  v1  P:...;B:...;M:0;S:0                       (sem ID, sem debounce, LEDs no firmware)
"""
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time

import serial
import serial.tools.list_ports

from i18n import tr

WINDOWS = platform.system() == "Windows"
PROFILE_DIR = "C:/EJDeck" if WINDOWS else os.path.expanduser("~/.ejdeck")
CAL_FILE = os.path.join(PROFILE_DIR, "calibracao.cal")
DEBOUNCE_V1 = 0.025   # s; o v1 não tem debounce no firmware
ZONA_MORTA = 0.02     # fração nas pontas que vira 0 % ou 100 %
LIMIAR = 0.004        # variação mínima do pot normalizado para contar como giro
MIN_CURSO = 100       # pot que varia menos que isso na calibração é tratado como parado
BAUD = 115200

MODELOS = {"4P9B": "EJDeck", "6P6B": "LauraDeck"}
NUM_MODELO = {"4P9B": 2, "6P6B": 1}  # número do MODELO no firmware; o .hex fica em firmware/build/modeloN/


def get_resource_path(rel):
    """Caminho de um arquivo do repositório, no Python normal e no .exe do PyInstaller."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, rel)


# ---------- protocolo (funções puras, testadas em tests/test_deck.py) ----------

def parse_linha(linha):
    """Devolve {'tipo': 'id'|'estado'|'erro', ...} ou None para lixo/linha cortada."""
    linha = linha.strip()
    if linha.startswith("ERR:"):
        return {"tipo": "erro", "cmd": linha[4:]}
    try:
        campos = dict(p.split(":", 1) for p in linha.split(";") if ":" in p)
        if campos.get("ID") == "EJDECK":
            return {"tipo": "id", "versao": int(campos["V"]), "modelo": campos["MODELO"],
                    "n_pots": int(campos["P"]), "n_btns": int(campos["B"])}
        if "P" in campos and "B" in campos:
            return {"tipo": "estado",
                    "pots": [int(v) for v in campos["P"].split(",")],
                    "btns": [bool(int(v)) for v in campos["B"].split(",")],  # int() recusa linha cortada
                    "v1": "M" in campos}
    except (KeyError, ValueError):
        pass
    return None


def modelo_v1(n_pots, n_btns):
    """O v1 não manda ID: o modelo sai da contagem (os 2 últimos botões são MODE e SHIFT)."""
    return f"{n_pots}P{n_btns - 2}B"


def normalizar(raw, mn=0, mx=1023):
    """Valor cru -> 0.0..1.0 com a calibração do aparelho e zona morta nas pontas."""
    v = (raw - mn) / (mx - mn) if mx != mn else 0.0
    v = min(1.0, max(0.0, v))
    if v < ZONA_MORTA:
        return 0.0
    if v > 1 - ZONA_MORTA:
        return 1.0
    return v


def centro(v, zona=0.05):
    """Trava no meio (para balanço e velocidade do mouse): perto de 50 % vira 50 % exato,
    e o resto do giro é esticado para ainda chegar a 0 e 100 %."""
    if abs(v - 0.5) <= zona:
        return 0.5
    if v < 0.5:
        return v / (0.5 - zona) * 0.5
    return 0.5 + (v - 0.5 - zona) / (0.5 - zona) * 0.5


FATOR_FINO = 0.2  # com SHIFT no modo fino, o pot anda 1/5 do que andaria
PASSO_FINO = 0.04  # no modo fino, um passo (tecla, rolagem) a cada 4 % de giro; o normal dá um por mensagem (~0,8 %)


def fino(aplicado, delta):
    """Ajuste fino: parte do último valor aplicado e anda só uma fração do giro."""
    return min(1.0, max(0.0, aplicado + delta * FATOR_FINO))


class Debounce:
    """Debounce por software para o v1: depois de uma troca aceita, ignora repiques por DEBOUNCE_V1.
    Deve ser chamado de novo mesmo sem linha nova, para soltar um botão cujo último repique foi ignorado."""

    def __init__(self, n):
        self.estado = [False] * n
        self.t = [-1.0] * n

    def filtrar(self, valores, agora):
        for i, v in enumerate(valores[:len(self.estado)]):
            if v != self.estado[i] and agora - self.t[i] >= DEBOUNCE_V1:
                self.estado[i] = v
                self.t[i] = agora
        return list(self.estado)


class Camadas:
    """MODE avança uma camada, SHIFT+MODE volta uma. LEDs: bit 0, bit 1, shift."""

    def __init__(self):
        self.camada = 0
        self.shift = False
        self._mode = False

    def atualizar(self, mode, shift):
        """Recebe MODE e SHIFT apertados agora; devolve True se a camada mudou."""
        mudou = mode and not self._mode
        if mudou:
            self.camada = (self.camada + (-1 if shift else 1)) % 4
        self._mode, self.shift = mode, shift
        return mudou

    def leds(self, led_shift=None):
        """led_shift força o 3º LED (o app pisca ele quando o microfone está mudo)."""
        c = self.camada
        return f"L:{c & 1},{(c >> 1) & 1},{int(self.shift if led_shift is None else led_shift)}"


# ---------- calibração por aparelho ----------

def carregar_calibracoes():
    try:
        with open(CAL_FILE, encoding="utf-8") as f:
            todas = json.load(f)
        return todas if isinstance(todas, dict) else {}
    except (OSError, ValueError):
        return {}


def salvar_calibracoes(todas):
    os.makedirs(PROFILE_DIR, exist_ok=True)
    tmp = CAL_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(todas, f, indent=2)
    os.replace(tmp, CAL_FILE)


def resultado_calibracao(mins, maxs):
    """Fecha uma calibração: pots com pouco curso ficam na faixa padrão e são devolvidos como parados."""
    cal = {"min": [], "max": []}
    parados = []
    for i, (mn, mx) in enumerate(zip(mins, maxs)):
        if mx - mn < MIN_CURSO:
            mn, mx = 0, 1023
            parados.append(i)
        cal["min"].append(mn)
        cal["max"].append(mx)
    return cal, parados


# ---------- porta serial ----------

VIDS_NANO = {0x0403, 0x1A86, 0x2341, 0x10C4}  # FTDI, CH340, Arduino, CP210 (os mesmos da regra udev)


def portas_candidatas():
    """Só portas USB-serial com chip de Nano. Abrir uma porta reseta a placa, então nada de testar qualquer porta."""
    return [p for p in serial.tools.list_ports.comports() if p.vid in VIDS_NANO]


class Deck:
    """Thread que mantém o deck conectado e chama `ao_mudar(evento, deck)` com
    evento = 'conectado' | 'estado' | 'desconectado'. Os callbacks rodam na thread da serial."""

    def __init__(self, ao_mudar):
        self.ao_mudar = ao_mudar
        self.ser = None
        self.info = None          # {'modelo','nome','versao','porta','chave','n_pots','n_macros'}
        self.camadas = Camadas()
        self.raw = []
        self.pots = []            # 0.0..1.0
        self.btns = []            # macros + MODE + SHIFT, já sem repique
        self.apertados = []       # índices de macros que acabaram de ser apertados
        self.cal = None
        self.erro = None          # última falha ao abrir uma porta (ex.: sem permissão no Linux)
        self.led_shift = None     # None = o LED SHIFT segue o botão; True/False = o app manda (pisca com mic mudo)
        self._cal_ativa = None    # [mins, maxs] durante a calibração
        self._recusadas = set()   # portas que não responderam como deck: só testa de novo se forem replugadas
        self._pausado = threading.Event()
        self._rodando = True
        self._lock = threading.Lock()
        threading.Thread(target=self._loop, daemon=True).start()

    # --- ciclo de vida ---
    def _loop(self):
        while self._rodando:
            if self._pausado.is_set():
                time.sleep(0.2)
                continue
            if not self.ser:
                if not self._conectar():
                    time.sleep(2)
                continue
            try:
                ser = self.ser
                linha = ser.readline().decode(errors="ignore") if ser else ""
                msg = parse_linha(linha) if linha else None
                if msg and msg["tipo"] == "estado":
                    self._estado(msg)
                elif self.info and self.info["versao"] == 1 and self.raw:
                    self._estado(None)  # reaplica o debounce para soltar botões presos no repique
            except (serial.SerialException, OSError):
                self._desconectar()
            except Exception as e:  # um erro inesperado não pode matar a thread e deixar o deck mudo
                self.erro = tr("Erro lendo o deck: {erro}", erro=repr(e))
                self._desconectar()

    def _conectar(self):
        portas = portas_candidatas()
        presentes = {(p.device, p.hwid) for p in portas}
        self._recusadas &= presentes
        for p in portas:
            if self._pausado.is_set():
                return False
            if (p.device, p.hwid) in self._recusadas:
                continue
            try:
                ser = serial.Serial(p.device, BAUD, timeout=0.05)
            except (serial.SerialException, OSError) as e:
                if "ermission" in str(e) or "Acesso negado" in str(e):
                    self.erro = tr("Sem permissão para abrir {porta}. Use Configurações > Instalar permissões.", porta=p.device)
                continue
            info = self._identificar(ser)
            if info:
                self.erro = None
                info.update(porta=p.device, chave=p.serial_number or p.location or p.device)
                with self._lock:
                    self.ser, self.info = ser, info
                    self.cal = carregar_calibracoes().get(info["chave"])
                    self.camadas = Camadas()
                    self._cal_ativa = None
                    self.raw, self.pots, self.btns, self.apertados = [], [], [], []
                    self._debounce = Debounce(info["n_macros"] + 2) if info["versao"] == 1 else None
                self.enviar_leds()
                self.ao_mudar("conectado", self)
                return True
            self._recusadas.add((p.device, p.hwid))
            ser.close()
        return False

    @staticmethod
    def _identificar(ser):
        """Abrir a porta reseta o Nano: espera até 3 s por um ID (v2) ou uma linha com M: (v1)."""
        fim = time.time() + 3
        perguntou = False
        while time.time() < fim:
            if not perguntou and time.time() > fim - 1.5:
                ser.write(b"?\n")  # o v2 responde mesmo se o boot já passou
                perguntou = True
            try:
                msg = parse_linha(ser.readline().decode(errors="ignore"))
            except (serial.SerialException, OSError):
                return None
            if not msg:
                continue
            if msg["tipo"] == "id":
                return {"modelo": msg["modelo"], "versao": msg["versao"],
                        "n_pots": msg["n_pots"], "n_macros": msg["n_btns"] - 2}
            if msg["tipo"] == "estado" and msg["v1"]:
                modelo = modelo_v1(len(msg["pots"]), len(msg["btns"]))
                return {"modelo": modelo, "versao": 1, "n_pots": len(msg["pots"]),
                        "n_macros": len(msg["btns"]) - 2}
        return None

    def _desconectar(self):
        with self._lock:
            if self.ser:
                try:
                    self.ser.close()
                except (serial.SerialException, OSError):
                    pass
            self.ser, self.info = None, None
        self.ao_mudar("desconectado", self)

    def parar(self):
        self._rodando = False
        self._pausado.set()
        self._desconectar()

    # --- estado ---
    def _estado(self, msg):
        info = self.info
        if not info:
            return
        if msg:
            if len(msg["pots"]) != info["n_pots"] or len(msg["btns"]) != info["n_macros"] + 2:
                return  # linha cortada no meio: um botão viraria MODE/SHIFT
            self.raw = msg["pots"]
            btns_raw = msg["btns"]
            self._btns_raw = btns_raw
        else:
            btns_raw = self._btns_raw
        btns = self._debounce.filtrar(btns_raw, time.monotonic()) if self._debounce else btns_raw
        if not msg and btns == self.btns:
            return
        anteriores = self.btns or [False] * len(btns)
        self.apertados = [i for i in range(info["n_macros"]) if btns[i] and not anteriores[i]]
        self.btns = btns
        cal_ativa = self._cal_ativa  # a UI pode zerar no meio do laço
        if cal_ativa:
            for i, r in enumerate(self.raw):
                cal_ativa[0][i] = min(cal_ativa[0][i], r)
                cal_ativa[1][i] = max(cal_ativa[1][i], r)
        mins, maxs = (self.cal or {}).get("min", []), (self.cal or {}).get("max", [])
        self.pots = [normalizar(r, mins[i], maxs[i]) if i < min(len(mins), len(maxs)) else normalizar(r)
                     for i, r in enumerate(self.raw)]
        shift_antes = self.camadas.shift
        mudou = self.camadas.atualizar(btns[-2], btns[-1])
        if mudou or shift_antes != self.camadas.shift:
            self.enviar_leds()
        self.ao_mudar("estado", self)

    def ir_para_camada(self, c):
        """Ação 'ir para a camada N': muda a camada sem o MODE e acende os LEDs dela."""
        self.camadas.camada = c % 4
        self.enviar_leds()

    def enviar_leds(self):
        """Só o v2 ouve o PC; no v1 os LEDs são do firmware."""
        if self.ser and self.info and self.info["versao"] >= 2:
            try:
                self.ser.write((self.camadas.leds(self.led_shift) + "\n").encode())
            except (serial.SerialException, OSError):
                pass

    # --- calibração ---
    @property
    def calibrando(self):
        return self._cal_ativa is not None

    def iniciar_calibracao(self):
        n = len(self.raw)
        self._cal_ativa = [list(self.raw) or [1023] * n, list(self.raw) or [0] * n]

    def concluir_calibracao(self):
        """Grava a calibração deste aparelho; devolve a lista de pots parados (índices)."""
        if not self._cal_ativa or not self.info:
            return None
        cal, parados = resultado_calibracao(*self._cal_ativa)
        self._cal_ativa = None
        todas = carregar_calibracoes()
        todas[self.info["chave"]] = cal
        salvar_calibracoes(todas)
        self.cal = cal
        return parados

    def cancelar_calibracao(self):
        self._cal_ativa = None

    # --- firmware ---
    def gravar_firmware(self, hex_path, porta=None):
        """Fecha a porta, grava e deixa a thread reconectar. Devolve (ok, saída).
        `porta` serve para recuperar um Nano sem firmware válido, que nunca se identifica como deck."""
        porta = porta or (self.info["porta"] if self.info else None)
        if not porta:
            return False, tr("Nenhuma porta escolhida.")
        self._pausado.set()
        if self.ser:
            self._desconectar()
        try:
            return gravar_hex(porta, hex_path)
        finally:
            self._recusadas = {r for r in self._recusadas if r[0] != porta}  # testa de novo com o firmware novo
            self._pausado.clear()


def hex_do_modelo(modelo):
    n = NUM_MODELO.get(modelo)
    caminho = n and get_resource_path(os.path.join("firmware", "build", f"modelo{n}", "EJDECK.ino.hex"))
    return caminho if caminho and os.path.exists(caminho) else None


def avrdude_cmd():
    """avrdude embutido (pasta avrdude/ ao lado do app) ou, se faltar, o do sistema."""
    exe = get_resource_path(os.path.join("avrdude", "avrdude.exe" if WINDOWS else "avrdude"))
    if os.path.exists(exe):
        conf = get_resource_path(os.path.join("avrdude", "avrdude.conf"))
        return [exe, "-C", conf] if os.path.exists(conf) else [exe]  # o avrdude 8 tem a configuração embutida
    achado = shutil.which("avrdude")
    return [achado] if achado else None


def gravar_hex(porta, hex_path):
    cmd = avrdude_cmd()
    if not cmd:
        dica = tr("coloque avrdude.exe e avrdude.conf na pasta avrdude/") if WINDOWS else tr("instale com: sudo dnf install avrdude")
        return False, tr("avrdude não encontrado ({dica}).", dica=dica)
    saida = ""
    for baud in (115200, 57600):  # bootloader novo e antigo (atmega328old) do Nano
        try:
            r = subprocess.run(cmd + ["-p", "atmega328p", "-c", "arduino", "-P", porta, "-b", str(baud), "-D",
                                      "-U", f"flash:w:{hex_path}:i"],
                               capture_output=True, text=True, timeout=90,
                               creationflags=subprocess.CREATE_NO_WINDOW if WINDOWS else 0)
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, saida + tr("avrdude falhou: {erro}", erro=e)
        if r.returncode == 0:
            return True, r.stderr
        saida += f"--- {baud} baud ---\n{r.stderr}\n"
    return False, saida
