# EJ//DECK

O EJ//DECK é um deck de controle com Arduino Nano, com potenciômetros, botões e LEDs. Ele vem com um app em Python para Windows. Os pots controlam o volume de cada programa e funções de editores (zoom, scrub, pincel). Os botões disparam atalhos de teclado.

- [Modelos](#modelos)
- [Estrutura do repositório](#estrutura-do-repositório)
- [App do PC](#app-do-pc-app)
- [Firmware](#firmware-firmwareejdeck)
- [Protocolo serial](#protocolo-serial)
- [Design das telas](#design-das-telas-design)
- [Legado](#legado-old)
- [Pendências](#pendências)

## Modelos

Os dois decks usam o mesmo firmware. O modelo é escolhido na compilação com `-DMODELO=N`.

| `MODELO` | Placa | ID no protocolo | Pots | Botões (macros + MODE + SHIFT) | LEDs (modo 0, modo 1, shift) |
|---|---|---|---|---|---|
| **1** | **LauraDeck** | `4P9B` | 4: A0, A1, A3, A5 (invertidos) | 9 macros: D11, D10, D8, D7, D9, D4, D6, D12, D5 · MODE D2 · SHIFT D3 | A4, A2 (a confirmar), D13 (ainda não soldados) |
| **2** | **EJDeck** | `6P6B` | 6: A0–A5 | 6 macros: D2–D7 · MODE D8 · SHIFT D9 | D10, D11, D12 |

- **Pinos do LauraDeck:** seguem a placa como foi soldada, não o diagrama. Os pots 3 e 4 foram ressoldados em A3 e A5, e os quatro giram invertidos (o firmware corrige).
- **Número do modelo e ID:** o app identifica o deck pelo ID (`4P9B` ou `6P6B`), nunca pelo número do `MODELO`. Mudar a numeração não afeta decks já gravados.

## Estrutura do repositório

```
EJ-DECK/
├── app/                  App do PC (Python + Tkinter)
│   ├── ejdeck.py         Janela, perfis, macros, bandeja do sistema
│   └── icon.ico
├── firmware/
│   ├── EJDECK/EJDECK.ino Firmware v2: um sketch para os dois modelos
│   └── build/modeloN/    .hex compilados (não versionado)
├── design/
│   ├── gen_figcraft.py   Gera as telas do app no FigCraft
│   └── README.md         Como gerar e editar as telas
└── OLD/                  Firmware v1 e o app antigo do LauraDeck (só referência)
```

## App do PC (`app/`)

### Requisitos

Windows com Python 3. A troca de volume por programa usa `pycaw`, que só existe no Windows.

```bash
pip install pyserial keyboard comtypes pycaw pystray pillow
```

### Rodar

```bash
python app/ejdeck.py
```

> ⚠️ O `ejdeck.py` importa `deck.py` (`ArduinoInterface`, `PROFILE_DIR`, `get_resource_path`, `gravar_hex`), mas esse arquivo não está no repositório. Sem ele o app não abre. Ver [Pendências](#pendências).

### Como funciona

- **Modos e Shift:** o botão MODE alterna entre os modos **Volume** (modo 0, chamado `deej` no código) e **Edição** (modo 1, `color` no código). Segurar SHIFT abre a variante Shift de cada modo. São 4 combinações por perfil.
- **Pots:** no modo Volume, cada pot controla o volume geral, o microfone ou um programa. No modo Edição, cada pot faz uma ação de editor (Resolve, Premiere, Photoshop, navegador, Windows), girando para um lado ou para o outro.
- **Botões:** cada botão dispara um atalho de teclado, com um atalho diferente quando o SHIFT está segurado. Os padrões são F15 a F23 e Shift+F15 a Shift+F23.
- **Perfis:** guardam tudo isso em JSON (pasta `PROFILE_DIR`). O último perfil usado abre sozinho.
- **Bandeja:** o app fica na bandeja do sistema, com as opções Abrir, Perfis e Sair.
- **Calibrar pots:** grava o mínimo e o máximo de cada pot para aquele aparelho.
- **Gravar firmware:** grava um `.hex` no deck conectado usando o avrdude.

## Firmware (`firmware/EJDECK/`)

O firmware só lê o hardware e repassa ao PC. Modo, shift, calibração e LEDs são decididos pelo app.

### Compilar

O `.hex` sai em `firmware/build/modeloN/`.

```bash
arduino-cli compile -b arduino:avr:nano --build-property "compiler.cpp.extra_flags=-DMODELO=1" --output-dir firmware/build/modelo1 firmware/EJDECK
```

```bash
arduino-cli compile -b arduino:avr:nano --build-property "compiler.cpp.extra_flags=-DMODELO=2" --output-dir firmware/build/modelo2 firmware/EJDECK
```

Sem `-DMODELO`, o sketch compila o modelo 1 (LauraDeck).

### Gravar

Pelo app, use **Gravar firmware** e escolha `firmware/build/modeloN/EJDECK.ino.hex`. Sem o app:

```bash
arduino-cli upload -p COM3 -b arduino:avr:nano --input-dir firmware/build/modelo1
```

Nanos com bootloader antigo precisam de `-b arduino:avr:nano:cpu=atmega328old`.

### Adicionar um modelo

1. Crie um bloco `#elif MODELO == N` em `EJDECK.ino` com `NOME_MODELO`, `POTS`, `INVERTE_POT`, `BTNS` e `LEDS`.
2. Deixe MODE e SHIFT como os dois últimos itens de `BTNS`.
3. Use `NOME_MODELO` no formato `<pots>P<macros>B`.
4. Acrescente uma linha na [tabela de modelos](#modelos).

## Protocolo serial

### v2 (firmware atual)

115200 baud, uma mensagem por linha.

| Direção | Mensagem | Quando |
|---|---|---|
| Nano → PC | `ID:EJDECK;V:2;MODELO:4P9B;P:4;B:11;L:3` | Ao ligar e ao receber `?` |
| Nano → PC | `P:pot1,...;B:btn1,...` | A cada mudança |
| PC → Nano | `?` | Pede o ID e o estado |
| PC → Nano | `L:1,0,0` | Acende os LEDs (modo 0, modo 1, shift) |
| Nano → PC | `ERR:<comando>` | Comando desconhecido |

- **Pots:** valores crus de 0 a 1023, sem calibração (a calibração é feita no app).
- **Botões:** `1` = apertado, com debounce de 25 ms. Os 2 últimos são sempre MODE e SHIFT.

### v1 (placas antigas, `OLD/EJDECK.ino`)

`P:pot1,pot2,...;B:btn1,...;M:modo;S:shift`

O v1 nunca envia `ID:` e manda `M:` e `S:` na linha de estado. É assim que o app distingue as duas versões.

## Design das telas (`design/`)

As telas do app novo estão no FigCraft, em `~/Documentos/FigCraft/EJ-DECK.figcraft`. Elas são geradas por `design/gen_figcraft.py`. Detalhes em [design/README.md](design/README.md).

## Legado (`OLD/`)

Guardado só como referência. Não use em placas novas.

- `OLD/EJDECK.ino`: firmware v1 do EJDeck.
- `OLD/LauraDeck_Nano_Teste/`: o primeiro app (`LauraDeck OG.py`, `LauraDeck Arthur.py`), o firmware de teste do LauraDeck e os `.spec` do PyInstaller.

## Pendências

- `app/deck.py` não está no repositório. O `ejdeck.py` depende dele, e só existe o `.pyc` em `app/__pycache__/`.
- LEDs do LauraDeck: ainda não soldados. O pino A2 precisa ser confirmado.
- O app ainda tem o layout antigo em abas. As telas novas existem só no design.
