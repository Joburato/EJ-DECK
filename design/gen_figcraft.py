#!/usr/bin/env python3
"""Gera as telas do app EJ//DECK no FigCraft (EJDeck = modelo 2, LauraDeck = modelo 1).

Como rodar, lista de telas, cores e organização: design/README.md
"""
import json
import math
import sys

# ---- cores (as do app atual, #1e1e1e / #4b0082, mais um roxo claro para destaque) ----
BG, SIDE, CARD, CARD2, LINE = "#1E1E1E", "#17171A", "#26262A", "#2F2F34", "#3A3A40"
PRI, ACC, ACC_SOFT = "#4B0082", "#9D4EDD", "#2A1840"
TXT, TXT2, TXT3, OK = "#FFFFFF", "#A3A3AD", "#6E6E78", "#22C55E"
W, H = 1080, 680


# ---- primitivas ----
def node(type_, x, y, w=None, h=None, name=None, props=None, children=None, **kw):
    n = {"type": type_, "x": x, "y": y, "select": False}
    if w is not None:
        n["width"] = w
    if h is not None:
        n["height"] = h
    if name:
        n["name"] = name
    if props:
        n["props"] = props
    if children:
        n["children"] = children
    n.update(kw)
    return n


def box(x, y, w, h, fill=CARD, r=0, stroke=None, name=None, children=None, **props):
    p = {"fill": fill, "cornerRadius": r, **props}
    if stroke:
        p.update(stroke=stroke, strokeWeight=props.get("strokeWeight", 1), strokeAlign="inside")
    return node("frame", x, y, w, h, name or "box", p, children)


def text(x, y, s, size=13, color=TXT, weight=400, w=None, align="left", name=None):
    p = {"fontSize": size, "fill": color, "fontWeight": weight, "textAlign": align}
    n = node("text", x, y, w, None, name or s[:30], p, text=s)
    if w:
        n["props"]["textAutoResize"] = "height"
    return n


def ellipse(cx, cy, r, fill, name="ellipse", **props):
    return node("ellipse", cx - r, cy - r, 2 * r, 2 * r, name, {"fill": fill, **props})


# ---- ícones: desenhados numa grade 24×24 e escalados aqui (a biblioteca de ícones do FigCraft está desligada) ----
def c(cx, cy, r):
    k = 0.5523 * r
    return (f"M{cx+r} {cy} C{cx+r} {cy+k} {cx+k} {cy+r} {cx} {cy+r} C{cx-k} {cy+r} {cx-r} {cy+k} {cx-r} {cy} "
            f"C{cx-r} {cy-k} {cx-k} {cy-r} {cx} {cy-r} C{cx+k} {cy-r} {cx+r} {cy-k} {cx+r} {cy} Z")


def rr(x, y, w, h, r):
    return (f"M{x+r} {y} L{x+w-r} {y} C{x+w} {y} {x+w} {y} {x+w} {y+r} L{x+w} {y+h-r} C{x+w} {y+h} {x+w} {y+h} {x+w-r} {y+h} "
            f"L{x+r} {y+h} C{x} {y+h} {x} {y+h} {x} {y+h-r} L{x} {y+r} C{x} {y} {x} {y} {x+r} {y} Z")


def gear():
    ticks = []
    for i in range(8):
        a = i * math.pi / 4
        ticks.append(f"M{12+7.5*math.cos(a):.2f} {12+7.5*math.sin(a):.2f} L{12+10*math.cos(a):.2f} {12+10*math.sin(a):.2f}")
    return c(12, 12, 3) + " " + c(12, 12, 7.5) + " " + " ".join(ticks)


ICONS = {
    "volume": "M4 9 L8 9 L13 5 L13 19 L8 15 L4 15 Z M16.5 9 C17.8 10.5 17.8 13.5 16.5 15 M19 6.5 C21.7 9.5 21.7 14.5 19 17.5",
    "mic": rr(9, 3, 6, 11, 3) + " M5.5 11 C5.5 18.5 18.5 18.5 18.5 11 M12 17.5 L12 21 M8.5 21 L15.5 21",
    "music": "M9 18 L9 5 L20 3 L20 16 " + c(6.5, 18, 2.5) + " " + c(17.5, 16, 2.5),
    "chat": "M6 4 L18 4 C19.7 4 21 5.3 21 7 L21 14 C21 15.7 19.7 17 18 17 L12 17 L7 21 L8 17 L6 17 C4.3 17 3 15.7 3 14 L3 7 C3 5.3 4.3 4 6 4 Z",
    "globe": c(12, 12, 9) + " M3 12 L21 12 M12 3 C8 7.5 8 16.5 12 21 M12 3 C16 7.5 16 16.5 12 21",
    "game": rr(2, 7, 20, 11, 5) + " M7 10.5 L7 14.5 M5 12.5 L9 12.5 " + c(16, 11.5, 0.8) + " " + c(18, 13.8, 0.8),
    "play": "M7 5 L19 12 L7 19 Z",
    "next": "M5 5 L15 12 L5 19 Z M19 5 L19 19",
    "micoff": rr(9, 3, 6, 11, 3) + " M5.5 11 C5.5 18.5 18.5 18.5 18.5 11 M12 17.5 L12 21 M4 3 L20 21",
    "camera": rr(3, 7, 18, 13, 2) + " M8 7 L9.5 4.5 L14.5 4.5 L16 7 " + c(12, 13.5, 3.5),
    "lock": rr(5, 11, 14, 10, 2) + " M8 11 L8 8 C8 2.7 16 2.7 16 8 L16 11",
    "scissors": c(6, 7, 2.5) + " " + c(6, 17, 2.5) + " M8 8.5 L20 18 M8 15.5 L20 6",
    "undo": "M9 7 L4 12 L9 17 M4 12 L15 12 C18 12 20 14 20 17",
    "copy": rr(8, 8, 12, 12, 2) + " M16 8 L16 6 C16 4.9 15.1 4 14 4 L6 4 C4.9 4 4 4.9 4 6 L4 14 C4 15.1 4.9 16 6 16 L8 16",
    "plus": "M12 5 L12 19 M5 12 L19 12",
    "gear": gear(),
    "layers": "M12 3 L21 8 L12 13 L3 8 Z M3 12.5 L12 17.5 L21 12.5 M3 16.5 L12 21.5 L21 16.5",
    "keyboard": rr(2, 6, 20, 12, 2) + " M6 10 L6.5 10 M10 10 L10.5 10 M14 10 L14.5 10 M18 10 L18.5 10 M7 14.5 L17 14.5",
    "bell": "M6 16 L6 11 C6 7.7 8.7 5 12 5 C15.3 5 18 7.7 18 11 L18 16 L20 18 L4 18 Z M10 21 L14 21",
    "moon": "M20 14.5 C18.9 15 17.7 15.2 16.5 15.2 C12 15.2 8.5 11.6 8.5 7.2 C8.5 6 8.7 4.9 9.2 3.9 C5.6 5.1 3 8.5 3 12.5 C3 17.5 7 21.5 12 21.5 C15.7 21.5 18.8 19.3 20 14.5 Z",
    "power": "M12 3 L12 11 M7 6 C3.5 9 3.5 15 7 18 C10 20.7 14 20.7 17 18 C20.5 15 20.5 9 17 6",
    "tray": rr(3, 5, 18, 15, 2) + " M3 13 L7 13 L9 16 L15 16 L17 13 L21 13",
    "monitor": rr(3, 4, 18, 12, 2) + " M8 20 L16 20 M12 16 L12 20",
    "pencil": "M4 20 L4 16 L16 4 L20 8 L8 20 Z",
    "trash": "M4 7 L20 7 M9 7 L9 4 L15 4 L15 7 M6 7 L7 20 L17 20 L18 7",
    "dial": c(12, 13, 6.5) + " M12 13 L15 10 M2.5 13 L4 13 M20 13 L21.5 13 M12 3 L12 4.5 M5 6 L6 7 M19 6 L18 7",
    "zoom": c(11, 11, 6) + " M15.5 15.5 L20 20 M8.5 11 L13.5 11 M11 8.5 L11 13.5",
    "search": c(11, 11, 6) + " M15.5 15.5 L20 20",
    "check": "M5 12 L10 17 L19 7",
    "close": "M6 6 L18 18 M18 6 L6 18",
    "chevron": "M6 9 L12 15 L18 9",
    "brush": "M15 4 L20 9 L11 18 L6 13 Z M6 13 C3 13 3 17 3 20 C6 20 10 20 11 18",
    "sun": c(12, 12, 4) + " M12 2 L12 4 M12 20 L12 22 M2 12 L4 12 M20 12 L22 12 M4.9 4.9 L6.3 6.3 M17.7 17.7 L19.1 19.1 M4.9 19.1 L6.3 17.7 M17.7 6.3 L19.1 4.9",
    "scroll": rr(7, 3, 10, 18, 5) + " M12 7 L12 10",
    "folder": "M3 6 C3 5 4 4 5 4 L9 4 L11 7 L19 7 C20 7 21 8 21 9 L21 18 C21 19 20 20 19 20 L5 20 C4 20 3 19 3 18 Z",
    "deck": rr(2, 5, 20, 14, 3) + " " + c(7, 10, 2) + " " + c(12, 10, 2) + " " + c(17, 10, 2) + " M5.5 15 L8.5 15 M10.5 15 L13.5 15 M15.5 15 L18.5 15",
    "text": "M5 6 L5 4 L19 4 L19 6 M12 4 L12 20 M9 20 L15 20",
    "app": rr(3, 3, 18, 18, 4) + " M3 8 L21 8",
}


def scale_path(path, s):
    out = []
    for tok in path.split():
        head = tok[0] if tok[0].isalpha() else ""
        num = tok[1:] if head else tok
        out.append(head + (f"{float(num) * s:.2f}" if num else ""))
    return " ".join(out)


def icon(name, x, y, size=24, color=TXT, weight=1.75):
    """Ícone dentro de um frame size×size (o frame segura o lugar; o vetor fica no mesmo sistema da grade)."""
    s = size / 24
    vec = node("vector", 0, 0, name=name, props={
        "fill": "none", "stroke": color, "strokeWeight": weight * max(s, 0.75),
        "strokeCap": "round", "strokeJoin": "round"}, path=scale_path(ICONS[name], s))
    return node("frame", x, y, size, size, f"icon/{name}", {"fill": "none", "clip": False}, [vec])


# ---- componentes ----
def toggle(x, y, on=True):
    return box(x, y, 40, 22, ACC if on else LINE, 11, name="toggle " + ("on" if on else "off"),
               children=[ellipse(29 if on else 11, 11, 8, TXT, "thumb")])


def button(x, y, label, primary=True, w=None, icon_name=None, h=36):
    w = w or (len(label) * 7.5 + (56 if icon_name else 32))
    kids = []
    tx = 16
    if icon_name:
        kids.append(icon(icon_name, 14, (h - 18) / 2, 18, TXT))
        tx = 38
    kids.append(text(tx, (h - 16) / 2, label, 13, TXT, 600) if icon_name else text(0, (h - 16) / 2, label, 13, TXT, 600, w, "center"))
    return box(x, y, w, h, PRI if primary else CARD2, 8, None if primary else LINE, f"btn/{label}", kids)


def chip(x, y, label, active=False, w=None):
    w = w or len(label) * 7 + 24
    return box(x, y, w, 26, ACC_SOFT if active else CARD2, 13, ACC if active else None, f"chip/{label}",
               [text(0, 5, label, 12, TXT if active else TXT2, 600, w, "center")])


# cores de destaque oferecidas em Configurações › Aparência (a primeira é a padrão)
ACCENTS = [("Roxo", ACC), ("Azul", "#3B82F6"), ("Ciano", "#06B6D4"), ("Verde", "#22C55E"),
           ("Âmbar", "#F59E0B"), ("Laranja", "#F97316"), ("Rosa", "#EC4899"), ("Vermelho", "#EF4444")]

LAYERS = [("Volume", "volume", "MODE 1"), ("Volume · Shift", "volume", "MODE 1 + SHIFT"),
          ("Edição", "scissors", "MODE 2"), ("Edição · Shift", "scissors", "MODE 2 + SHIFT")]


def logo(x, y):
    return node("frame", x, y, 180, 36, "logo", {"fill": "none"}, [
        box(0, 0, 36, 36, PRI, 9, name="mark", children=[text(0, 9, "EJ", 14, TXT, 800, 36, "center")]),
        text(46, 8, "EJ//DECK", 17, TXT, 800, name="wordmark"),
    ])


MODELS = {1: ("LauraDeck", "4 pots · 9 botões · MODE · SHIFT"), 2: ("EJDeck", "6 pots · 6 botões · MODE · SHIFT")}


def sidebar(active="Deck", layer=0, model=2):
    kids = [logo(20, 20)]
    kids.append(text(20, 80, "PERFIL", 11, TXT3, 700))
    kids.append(box(20, 100, 180, 44, CARD, 10, LINE, "seletor de perfil", [
        icon("folder", 12, 12, 20, ACC), text(40, 13, "Streaming", 14, TXT, 600), icon("chevron", 150, 13, 18, TXT2)]))
    kids.append(text(20, 162, "CAMADAS", 11, TXT3, 700))
    for i, (name, ic, hint) in enumerate(LAYERS):
        on = i == layer
        kids.append(box(12, 182 + i * 50, 196, 44, ACC_SOFT if on else SIDE, 10, None, f"camada/{name}", [
            icon(ic, 10, 11, 20, ACC if on else TXT2),
            text(40, 6, name, 13, TXT if on else TXT2, 600),
            text(40, 24, hint, 10, ACC if on else TXT3, 600),
        ]))
    nav = [("Deck", "deck"), ("Perfis", "layers"), ("Ações", "keyboard"), ("Configurações", "gear")]
    for i, (name, ic) in enumerate(nav):
        on = name == active
        kids.append(box(12, 404 + i * 42, 196, 38, CARD if on else SIDE, 8, None, f"nav/{name}", [
            icon(ic, 12, 9, 20, TXT if on else TXT2), text(42, 10, name, 13, TXT if on else TXT2, 600)]))
    kids.append(box(12, 600, 196, 64, CARD, 10, LINE, "status do deck", [
        ellipse(20, 22, 5, OK, "led conectado"),
        text(34, 13, f"{MODELS[model][0]} conectado", 13, TXT, 600),
        text(34, 33, f"Modelo {model} · firmware v2 · COM3", 10, TXT2, 500, 160),
    ]))
    return box(0, 0, 220, H, SIDE, 0, name="sidebar", children=kids)


# ---- o deck: EJDeck (modelo 2) e LauraDeck (modelo 1) ----
POTS = [("Master", "volume", 0.72), ("Microfone", "mic", 0.55), ("Spotify", "music", 0.38),
        ("Discord", "chat", 0.8), ("Chrome", "globe", 0.25), ("Jogo", "game", 0.62)]
BTNS = [("Play/Pause", "play"), ("Próxima", "next"), ("Mutar mic", "micoff"),
        ("Captura", "camera"), ("Abrir Discord", "chat"), ("Bloquear PC", "lock")]
POTS_LAURA = POTS[:4]
BTNS_LAURA = BTNS + [("Desfazer", "undo"), ("Copiar", "copy"), ("Abrir pasta", "folder")]


def knob(cx, cy, v, selected=False):
    r = 38
    kids = [
        ellipse(cx, cy, r, "#141417", "trilho", arcStart=135, arcSweep=270, arcInner=0.84),
        ellipse(cx, cy, r, ACC, "valor", arcStart=135, arcSweep=270 * v, arcInner=0.84),
        ellipse(cx, cy, 27, "#3A3A42", "corpo", fills=[{"type": "linearGradient", "stops": ["#4A4A54", "#26262C"]}],
                stroke="#55555F", strokeWeight=1),
    ]
    a = math.radians(135 + 270 * v)
    kids.append(ellipse(cx + 19 * math.cos(a), cy + 19 * math.sin(a), 3.5, TXT, "indicador"))
    if selected:
        kids.insert(0, ellipse(cx, cy, r + 7, "none", "seleção", stroke=ACC, strokeWeight=2))
    return kids


def pot(kids, cx, cy, p, sel):
    name, ic, v = p
    kids += knob(cx, cy, v, sel)
    kids.append(icon(ic, cx - 38, cy + 52, 14, ACC if sel else TXT2))
    kids.append(text(cx - 20, cy + 50, name, 12, TXT, 600))
    kids.append(text(cx - 50, cy + 70, f"{round(v * 100)}%", 11, TXT3, 600, 100, "center"))


def key(kids, cx, y, b, i, sel, size=88):
    name, ic = b
    kids.append(box(cx - size / 2, y, size, size, "#323238", 16, ACC if sel else "#45454E", f"botão {i + 1}", [
        box(4, 4, size - 8, size - 8, "#2A2A30", 13, name="tampa",
            children=[icon(ic, (size - 8) / 2 - 14, (size - 8) / 2 - 14, 28, ACC if sel else TXT)]),
    ], strokeWeight=2 if sel else 1))
    kids.append(text(cx - 56, y + size + 10, name, 12, TXT if sel else TXT2, 600, 112, "center"))


def deck(x, y, sel_pot=None, sel_btn=None, w=780, h=470, model=2):
    kids = [ellipse(16, 16, 4, "#3E3E46", "parafuso"), ellipse(w - 16, 16, 4, "#3E3E46", "parafuso"),
            ellipse(16, h - 16, 4, "#3E3E46", "parafuso"), ellipse(w - 16, h - 16, 4, "#3E3E46", "parafuso"),
            text(36, 26, "EJ//DECK", 13, TXT3, 800, name="gravação")]
    # LEDs (modo 0, modo 1, shift)
    for i, (lab, on) in enumerate([("VOL", True), ("EDIT", False), ("SHIFT", False)]):
        lx = w - 210 + i * 64
        if on:
            kids.append(ellipse(lx, 34, 11, ACC, "brilho", opacity=0.25))
        kids.append(ellipse(lx, 34, 5, ACC if on else "#3E3E46", f"led/{lab}"))
        kids.append(text(lx + 10, 28, lab, 10, TXT2 if on else TXT3, 700))
    if model == 2:  # EJDeck: 6 pots em cima, 6 botões embaixo
        col = (w - 60) / 6
        for i, p in enumerate(POTS):
            pot(kids, 30 + col * i + col / 2, 120, p, sel_pot == i)
        for i, b in enumerate(BTNS):
            key(kids, 30 + col * i + col / 2, 236, b, i, sel_btn == i)
    else:  # LauraDeck: grade 3×3 de botões à esquerda, 4 pots em 2×2 à direita
        for i, b in enumerate(BTNS_LAURA):
            key(kids, 96 + (i % 3) * 118, 66 + (i // 3) * 112, b, i, sel_btn == i, 72)
        kids.append(node("rectangle", 440, 70, 1, 320, "divisor", {"fill": "#3A3A42"}))
        for i, p in enumerate(POTS_LAURA):
            pot(kids, 534 + (i % 2) * 150, 120 + (i // 2) * 160, p, sel_pot == i)
    # MODE / SHIFT
    kids.append(box(w - 300, h - 66, 128, 40, "#323238", 20, "#45454E", "MODE", [text(0, 11, "MODE", 13, TXT, 800, 128, "center")]))
    kids.append(box(w - 160, h - 66, 128, 40, "#323238", 20, "#45454E", "SHIFT", [text(0, 11, "SHIFT", 13, TXT, 800, 128, "center")]))
    kids.append(text(36, h - 56, f"{MODELS[model][0]} · {MODELS[model][1]}", 12, TXT3, 600))
    return box(x, y, w, h, "#26262B", 26, "#3A3A42", f"deck {MODELS[model][0]} (modelo {model})", kids,
               fills=[{"type": "linearGradient", "stops": ["#2C2C32", "#1F1F24"]}], strokeWeight=1.5)


def deck_screen(name, sel_pot=None, sel_btn=None, model=2):
    kids = [sidebar("Deck", 0, model),
            text(250, 28, "Camada Volume", 24, TXT, 700),
            text(250, 62, "Clique num pot ou botão para escolher a ação. MODE troca Volume/Edição, SHIFT segurado abre a camada Shift.",
                 13, TXT2, 400, 620),
            button(930, 30, "Calibrar", False, 120, "dial"),
            deck(250, 120, sel_pot, sel_btn, model=model)]
    return kids


# ---- gaveta de ações ----
BTN_ACTIONS = [("Play/Pause", "play"), ("Próxima faixa", "next"), ("Mutar mic", "micoff"), ("Captura de tela", "camera"),
               ("Abrir Discord", "chat"), ("Bloquear PC", "lock"), ("Desfazer", "undo"), ("Copiar", "copy"),
               ("Cortar clipe", "scissors"), ("Abrir pasta", "folder"), ("Digitar texto", "text")]
POT_ACTIONS = [("Volume geral", "volume"), ("Microfone", "mic"), ("Volume do app", "app"), ("App em foco", "monitor"),
               ("Zoom da timeline", "zoom"), ("Tamanho do pincel", "brush"), ("Rolagem", "scroll"), ("Brilho da tela", "sun")]


def drawer(title, subtitle, actions, selected, notif_label, notif_hint, tabs=None):
    w = 400
    kids = [text(24, 24, title, 20, TXT, 700), chip(24, 58, subtitle, True),
            box(w - 52, 22, 32, 32, CARD2, 8, name="fechar", children=[icon("close", 7, 7, 18, TXT2)]),
            box(24, 100, w - 48, 38, CARD, 8, LINE, "busca", [icon("search", 12, 10, 18, TXT3),
                                                              text(40, 11, "Buscar ação…", 13, TXT3)])]
    y = 152
    if tabs:
        x = 24
        for i, t in enumerate(tabs):
            kids.append(chip(x, y, t, i == 0))
            x += len(t) * 7 + 32
        y += 40
    kids.append(text(24, y, "AÇÕES", 11, TXT3, 700))
    y += 22
    cw, ch, gap = 112, 84, 8
    items = actions + [("Nova ação", "plus")]
    for i, (name, ic) in enumerate(items):
        cx, cy = 24 + (i % 3) * (cw + gap), y + (i // 3) * (ch + gap)
        sel = name == selected
        new = name == "Nova ação"
        k = [icon(ic, cw / 2 - 13, 16, 26, ACC if (sel or new) else TXT), text(4, 52, name, 11, TXT if not new else ACC, 600, cw - 8, "center")]
        if sel:
            k.append(box(cw - 24, 6, 18, 18, ACC, 9, name="marcado", children=[icon("check", 3, 3, 12, TXT, 2.5)]))
        kids.append(box(cx, cy, cw, ch, ACC_SOFT if sel else (BG if new else CARD), 10,
                        ACC if (sel or new) else LINE, f"ação/{name}", k,
                        dashes=[4, 4] if new else None) if new else
                    box(cx, cy, cw, ch, ACC_SOFT if sel else CARD, 10, ACC if sel else LINE, f"ação/{name}", k,
                        strokeWeight=2 if sel else 1))
    y += ((len(items) + 2) // 3) * (ch + gap) + 8
    kids.append(box(24, y, w - 48, 64, CARD, 10, LINE, "notificação", [
        icon("bell", 14, 20, 22, ACC), text(48, 14, notif_label, 13, TXT, 600), text(48, 34, notif_hint, 11, TXT2, 400, 220),
        toggle(w - 48 - 56, 21, True)]))
    kids.append(button(w - 24 - 220 - 10, H - 60, "Cancelar", False, 110))
    kids.append(button(w - 24 - 110, H - 60, "Salvar", True, 110))
    return box(W - w, 0, w, H, "#202024", 0, None, "gaveta", kids, effects=[{"type": "dropShadow", "color": "#00000080", "radius": 40, "offset": [-8, 0]}])


def toast(x, y, ic, title, sub, bar=None):
    k = [box(14, 14, 40, 40, ACC_SOFT, 10, name="ícone", children=[icon(ic, 9, 9, 22, ACC)]),
         text(66, 14, title, 14, TXT, 700), text(66, 34, sub, 11, TXT2, 500)]
    if bar is not None:
        k += [box(66, 56, 180, 6, LINE, 3, name="barra"), box(66, 56, 180 * bar, 6, ACC, 3, name="valor")]
    return node("frame", x, y, 280, 72 if bar is None else 76, "pop-up da ação",
                {"fill": "#2A2A30", "cornerRadius": 14, "stroke": LINE, "strokeWeight": 1, "strokeAlign": "inside",
                 "effects": [{"type": "dropShadow", "color": "#00000099", "radius": 24, "offset": [0, 8]}]}, k)


def scrim():
    return node("rectangle", 0, 0, W, H, "escurecer", {"fill": "#000000", "opacity": 0.55})


# ---- telas ----
def screen(i, name, kids):
    col, row = i % 3, i // 3
    return {"command": "node.create", "params": {
        "type": "frame", "x": col * (W + 120), "y": row * (H + 160), "width": W, "height": H,
        "name": name, "select": False, "props": {"fill": BG, "clip": True}, "children": kids}}


def s_deck():
    return deck_screen("01 · Deck")


def s_profiles():
    kids = [sidebar("Perfis", 0), text(250, 28, "Perfis", 24, TXT, 700),
            text(250, 62, "Cada perfil guarda 4 camadas: Volume e Edição, com e sem SHIFT.", 13, TXT2),
            button(910, 28, "Novo perfil", True, 140, "plus")]
    profs = [("Streaming", "Editado hoje", True), ("Edição de vídeo", "Editado ontem", False),
             ("Jogos", "Editado há 3 dias", False), ("Trabalho", "Editado há 2 semanas", False)]
    for i, (name, when, active) in enumerate(profs):
        x, y = 250 + (i % 2) * 410, 110 + (i // 2) * 200
        k = [box(20, 20, 44, 44, ACC_SOFT if active else CARD2, 12, name="ícone", children=[icon("folder", 11, 11, 22, ACC if active else TXT2)]),
             text(78, 20, name, 16, TXT, 700), text(78, 44, when, 12, TXT2)]
        if active:
            k.append(box(300, 22, 64, 24, "#13351F", 12, name="ativo", children=[text(0, 4, "Ativo", 12, OK, 700, 64, "center")]))
        for j, (ln, ic, _) in enumerate(LAYERS):
            k.append(box(20 + (j % 2) * 172, 82 + (j // 2) * 36, 164, 30, CARD2, 8, name=f"camada/{ln}",
                         children=[icon(ic, 8, 7, 16, TXT2), text(30, 7, ln, 12, TXT2, 600)]))
        acts = [("pencil", "Renomear"), ("copy", "Duplicar"), ("trash", "Excluir")]
        for j, (ic, lab) in enumerate(acts):
            k.append(box(20 + j * 34, 154 - 2, 28, 28, "none", 6, name=lab, children=[icon(ic, 5, 5, 18, TXT3)]))
        if not active:
            k.append(button(284, 20, "Usar", False, 86, h=30))
        kids.append(box(x, y, 390, 186, ACC_SOFT if active else CARD, 14, ACC if active else LINE, f"perfil/{name}", k))
    # o nome fica editável no próprio cartão; mostra a edição em andamento num deles
    kids.append(box(250, 520, 800, 120, BG, 14, LINE, "renomear (exemplo)", [
        text(20, 18, "Renomear perfil", 14, TXT, 700),
        box(20, 50, 560, 40, CARD, 8, ACC, "campo nome", [text(14, 11, "Edição de vídeo|", 14, TXT)], strokeWeight=1.5),
        button(596, 52, "Cancelar", False, 90), button(696, 52, "Salvar", True, 84)], dashes=[4, 4]))
    return kids


def s_button_action():
    return deck_screen("", sel_btn=2) + [scrim(),
        drawer("Botão 3", "Camada Volume", BTN_ACTIONS, "Mutar mic", "Mostrar pop-up ao usar",
               "Aparece no canto da tela a cada clique"),
        text(546, 626, "← prévia do pop-up", 12, TXT2, 600),
        toast(250, 598, "micoff", "Mutar mic", "Botão 3 · Camada Volume")]


def s_button_action_laura():
    return deck_screen("", sel_btn=4, model=1) + [scrim(),
        drawer("Botão 5", "Camada Volume", BTN_ACTIONS, "Abrir Discord", "Mostrar pop-up ao usar",
               "Aparece no canto da tela a cada clique"),
        text(546, 626, "← prévia do pop-up", 12, TXT2, 600),
        toast(250, 598, "chat", "Abrir Discord", "Botão 5 · Camada Volume")]


def s_pot_action():
    return deck_screen("", sel_pot=1) + [scrim(),
        drawer("Pot 2", "Camada Volume", POT_ACTIONS, "Microfone", "Mostrar pop-up ao girar",
               "Mostra o valor enquanto o pot se move", tabs=["Volume", "Edição", "Sistema"]),
        text(546, 626, "← prévia do pop-up", 12, TXT2, 600),
        toast(250, 598, "mic", "Microfone", "Pot 2 · 55%", 0.55)]


def s_new_action():
    mx, my, mw, mh = (W - 520) / 2, 60, 520, 560
    icons = ["chat", "music", "game", "camera", "globe", "lock", "folder", "monitor", "mic", "play", "app", "keyboard"]
    k = [text(28, 26, "Nova ação", 20, TXT, 700),
         box(mw - 56, 24, 32, 32, CARD2, 8, name="fechar", children=[icon("close", 7, 7, 18, TXT2)]),
         text(28, 76, "Nome", 12, TXT2, 600),
         box(28, 96, mw - 56, 42, CARD, 8, ACC, "campo nome", [text(14, 12, "Abrir OBS", 14, TXT)], strokeWeight=1.5),
         text(28, 156, "Ícone", 12, TXT2, 600)]
    for i, ic in enumerate(icons):
        sel = ic == "camera"
        k.append(box(28 + i * 38.5, 176, 32, 32, ACC_SOFT if sel else CARD, 8, ACC if sel else LINE, f"ícone/{ic}",
                     [icon(ic, 6, 6, 20, ACC if sel else TXT2)]))
    k.append(text(28, 228, "O que faz", 12, TXT2, 600))
    for i, t in enumerate(["Atalho de teclado", "Abrir programa", "Digitar texto"]):
        k.append(chip(28 + i * 156, 248, t, i == 1, 148))
    k += [text(28, 296, "Programa", 12, TXT2, 600),
          box(28, 316, mw - 56 - 110, 42, CARD, 8, LINE, "campo programa", [icon("folder", 12, 11, 20, TXT2), text(42, 12, "C:\\Program Files\\obs-studio\\obs64.exe", 13, TXT)]),
          button(mw - 28 - 100, 319, "Procurar", False, 100),
          box(28, 378, mw - 56, 64, CARD, 10, LINE, "notificação", [
              icon("bell", 14, 20, 22, ACC), text(48, 14, "Mostrar pop-up ao usar", 13, TXT, 600),
              text(48, 34, "Vale para todo botão que usar esta ação", 11, TXT2), toggle(mw - 56 - 56, 21, False)]),
          button(mw - 28 - 250, mh - 64, "Cancelar", False, 110), button(mw - 28 - 130, mh - 64, "Criar ação", True, 130)]
    return deck_screen("", sel_btn=2) + [scrim(), box(mx, my, mw, mh, "#202024", 16, LINE, "modal nova ação", k,
                                                    effects=[{"type": "dropShadow", "color": "#000000A0", "radius": 48, "offset": [0, 16]}])]


def s_settings():
    kids = [sidebar("Configurações", 0), text(250, 28, "Configurações", 24, TXT, 700),
            text(250, 62, "Valem para todos os perfis.", 13, TXT2)]
    y = 104
    # tema
    themes = [("Escuro", "moon", True), ("Claro", "sun", False), ("Sistema", "monitor", False)]
    tk = [text(20, 18, "Aparência", 15, TXT, 700), text(20, 42, "Tema do app", 12, TXT2)]
    for i, (n, ic, on) in enumerate(themes):
        tk.append(box(20 + i * 196, 66, 184, 72, "#141417" if n != "Claro" else "#ECECF1", 12, ACC if on else LINE, f"tema/{n}", [
            box(12, 12, 60, 8, "#3A3A42" if n != "Claro" else "#C9C9D2", 4, name="linha"),
            box(12, 26, 100, 8, "#2A2A30" if n != "Claro" else "#DADAE2", 4, name="linha"),
            icon(ic, 12, 42, 20, ACC if on else (TXT2 if n != "Claro" else "#55555F")),
            text(40, 44, n, 13, TXT if n != "Claro" else "#1E1E1E", 600)], strokeWeight=2 if on else 1))
    # cor de destaque: troca o roxo (ACC) do app inteiro
    tk.append(text(20, 156, "Cor de destaque", 12, TXT2))
    for i, (n, c_) in enumerate(ACCENTS):
        sx = 20 + i * 44
        if c_ == ACC:
            tk.append(ellipse(sx + 16, 192, 20, "none", "seleção", stroke=TXT, strokeWeight=2))
        tk.append(ellipse(sx + 16, 192, 15, c_, f"destaque/{n}"))
        if c_ == ACC:
            tk.append(icon("check", sx + 7, 183, 18, TXT, 2.5))
    tk.append(box(20 + len(ACCENTS) * 44, 176, 32, 32, CARD2, 16, LINE, "destaque/personalizada",
                  [icon("plus", 7, 7, 18, TXT2)], dashes=[3, 3]))
    tk += [text(500, 160, "Personalizada", 12, TXT2),
           box(500, 178, 150, 32, BG, 8, LINE, "campo hex", [ellipse(16, 16, 7, ACC, "amostra"), text(32, 8, ACC, 13, TXT, 600)]),
           button(660, 178, "Aplicar", False, 120, h=32)]
    kids.append(box(250, y, 800, 230, CARD, 14, LINE, "aparência", tk))
    y += 242
    rows = [("power", "Iniciar com o PC", "Abre o EJ//DECK quando você entra no Windows", True),
            ("tray", "Fechar para a bandeja", "O X esconde a janela e o deck continua funcionando", True),
            ("bell", "Permitir notificações", "Liga os pop-ups das ações marcadas com notificação", True)]
    rk = [text(20, 18, "Sistema", 15, TXT, 700)]
    for i, (ic, t, sub, on) in enumerate(rows):
        ry = 52 + i * 54
        if i:
            rk.append(node("rectangle", 20, ry - 6, 760, 1, "divisor", {"fill": LINE}))
        rk += [box(20, ry + 4, 40, 40, CARD2, 10, name="ícone", children=[icon(ic, 9, 9, 22, ACC)]),
               text(76, ry + 4, t, 14, TXT, 600), text(76, ry + 26, sub, 12, TXT2), toggle(740, ry + 13, on)]
    kids.append(box(250, y, 800, 210, CARD, 14, LINE, "sistema", rk))
    y += 222
    kids.append(box(250, y, 800, 84, CARD, 14, LINE, "dispositivo", [
        text(20, 18, "Dispositivo", 15, TXT, 700), text(20, 44, "EJDeck · modelo 2 · firmware v2 · COM3", 12, TXT2),
        button(500, 24, "Calibrar pots", False, 136, "dial"), button(646, 24, "Gravar firmware", False, 134)]))
    return kids


SCREENS = [("01 · Deck", s_deck), ("02 · Perfis", s_profiles), ("03 · Configurações", s_settings),
           ("04 · Ação do botão", s_button_action), ("05 · Ação do pot", s_pot_action), ("06 · Nova ação", s_new_action),
           ("07 · Deck LauraDeck", lambda: deck_screen("", model=1)), ("08 · Ação do botão LauraDeck", s_button_action_laura)]


def build():
    steps = [{"command": "page.rename", "params": {"name": "App"}}]
    steps += [screen(i, name, fn()) for i, (name, fn) in enumerate(SCREENS)]
    return steps


if __name__ == "__main__":
    steps = build()
    assert len(steps) == len(SCREENS) + 1 and all(ICONS[k] for k in ICONS)
    assert scale_path("M12 5 L12 19", 0.5) == "M6.00 2.50 L6.00 9.50"
    json.dump(steps, open(sys.argv[1], "w"), ensure_ascii=False)
