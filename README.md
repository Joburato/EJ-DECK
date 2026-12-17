# EJ//DECK

Deck de controle com Arduino Nano (potenciômetros, botões e LEDs) + app em Python que controla volume por programa e atalhos de edição.

- `LauraDeck Arthur.py` / `LauraDeck OG.py`: app do PC (`pip install pyserial keyboard comtypes pycaw`)
- `LauraDeck_Nano_Teste/`: firmware do Arduino Nano
- `*.spec`: build com PyInstaller (`pyinstaller LauraDeck.spec`)

Protocolo serial v1 (115200, `OLD/EJDECK.ino`, placas antigas): `P:pot1,pot2,...;B:btn1,...;M:modo;S:shift`

## Firmware v2 (`firmware/EJDECK/`)

Um sketch para os dois modelos. O firmware só lê o hardware; modo, shift, calibração e LEDs ficam no app do PC.

| `MODELO` | Placa | Pots | Botões (macros + MODE + SHIFT) | LEDs (modo 0, modo 1, shift) |
|---|---|---|---|---|
| 1 | EJDECK original | A0–A5 | D2–D7, MODE D8, SHIFT D9 | D10, D11, D12 |
| 2 | LauraDeck | A0, A1, A3, A5 (invertidos) | D11, D10, D8, D7, D9, D4, D6, D12, D5, MODE D2, SHIFT D3 | A4, A2 (a confirmar), D13 — LEDs ainda não soldados |

Compilar (o `.hex` sai em `firmware/build/modeloN/`):

```bash
arduino-cli compile -b arduino:avr:nano --build-property "compiler.cpp.extra_flags=-DMODELO=1" --output-dir firmware/build/modelo1 firmware/EJDECK
```

Protocolo serial v2 (115200, uma mensagem por linha):

- Nano → PC, ao ligar e ao receber `?`: `ID:EJDECK;V:2;MODELO:4P9B;P:4;B:11;L:3`
- Nano → PC, a cada mudança: `P:pot1,...;B:btn1,...`. Pots crus (0–1023, sem calibração). Botões `1` = apertado, com debounce de 25 ms. Os 2 últimos botões são sempre MODE e SHIFT.
- PC → Nano: `?` pede ID e estado; `L:1,0,0` acende os LEDs (modo 0, modo 1, shift). Comando desconhecido responde `ERR:<comando>`.

A linha `ID:` diferencia o v2 do v1: o v1 nunca envia `ID:` e manda `M:` e `S:` na linha de estado.
