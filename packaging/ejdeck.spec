# PyInstaller do EJ//DECK (Windows e Linux). Gera dist/EJDECK/ com o app e tudo que ele usa:
#   python -m PyInstaller --noconfirm packaging/ejdeck.spec
# Antes, o CI compila os .hex em firmware/build/modeloN/ e põe o avrdude (binário + avrdude.conf) em
# packaging/avrdude/. Sem eles o app ainda funciona: grava firmware pedindo o .hex e usando o avrdude do sistema.
import glob
import os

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
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="EJDECK", console=False, icon=em("app", "icon.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="EJDECK")
