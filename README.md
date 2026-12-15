# EJ//DECK

Deck de controle com Arduino Nano (potenciômetros, botões e LEDs) + app em Python que controla volume por programa e atalhos de edição.

- `LauraDeck Arthur.py` / `LauraDeck OG.py`: app do PC (`pip install pyserial keyboard comtypes pycaw`)
- `LauraDeck_Nano_Teste/`: firmware do Arduino Nano
- `*.spec`: build com PyInstaller (`pyinstaller LauraDeck.spec`)

Protocolo serial (115200): `P:pot1,pot2,...;B:btn1,...;M:modo;S:shift`
