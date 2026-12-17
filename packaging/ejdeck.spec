# PyInstaller do EJ//DECK (Windows e Linux). Gera dist/EJDECK/ com o app e tudo que ele usa:
#   python -m PyInstaller --noconfirm packaging/ejdeck.spec
# Antes, o CI compila os .hex em firmware/build/modeloN/ e põe o avrdude (binário + avrdude.conf) em
# packaging/avrdude/. Sem eles o app ainda funciona: grava firmware pedindo o .hex e usando o avrdude do sistema.
import glob
import os
import re
import sys

RAIZ = os.path.abspath(os.path.join(SPECPATH, ".."))


def em(*p):
    return os.path.join(RAIZ, *p)


# os caminhos de destino são os mesmos que o app procura com deck.get_resource_path()
datas = [(em("app", f), "app") for f in ("icon.ico", "icon.png", "logo.png")]
datas += [(h, os.path.relpath(os.path.dirname(h), RAIZ)) for h in glob.glob(em("firmware", "build", "modelo*", "EJDECK.ino.hex"))]
datas += [(em("packaging", "linux", "60-ejdeck.rules"), os.path.join("packaging", "linux"))]
if os.path.isdir(em("packaging", "avrdude")):
    datas += [(em("packaging", "avrdude"), "avrdude")]

a = Analysis([em("app", "ejdeck.py")], pathex=[em("app")], datas=datas,
             excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets"])
# Linux: as bibliotecas do próprio sistema do CI (X11, xkbcommon, D-Bus, glib, GTK, som...) ficam de fora e vêm do
# desktop de quem roda, como no PySide6 instalado pelo pip. As do Ubuntu do CI não batem com desktops mais novos: a
# libxkbcommon antiga derrubava o app ao bloquear a tela. Ficam só as que o Python usa (ssl, ffi, bz2...).
# shortcut: supõe o PySide6 do pip (o Qt dentro do site-packages, como no CI); com o PySide6 do pacote da distro
# o Qt está em /usr/lib e sairia junto, então empacote num venv com o PySide6 do pip.
DO_PYTHON = re.compile(r"lib(python3\.[0-9]+|ssl|crypto|ffi|bz2|lzma|z|expat|mpdec|sqlite3|uuid|readline|ncursesw?|tinfo)\.so")
if sys.platform.startswith("linux"):
    a.binaries = [b for b in a.binaries
                  if b[2] != "BINARY"  # módulos de extensão do Python (EXTENSION) ficam sempre
                  or not b[1].startswith(("/lib/", "/lib64/", "/usr/lib/", "/usr/lib64/"))
                  or DO_PYTHON.match(os.path.basename(b[0]))]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="EJDECK", console=False, icon=em("app", "icon.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="EJDECK")
