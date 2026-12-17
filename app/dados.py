"""Perfis, ações e configurações do app, gravados em um JSON (esquema no design/handoff/DESIGN.md §2).

Um perfil pertence a um modelo de deck e tem 4 camadas; cada camada guarda um vínculo
{acao, popup} (ou None) por pot e por botão.
"""
import datetime
import json
import os
import re

from deck import MODELOS, PROFILE_DIR

ARQ = os.path.join(PROFILE_DIR, "ejdeck.json")
N_CAMADAS = 4
LIMITES = {"4P9B": (4, 9), "6P6B": (6, 6)}  # (pots, botões de macro)

# Atalhos dos editores: (girar para a direita, girar para a esquerda). Vieram do app antigo.
EDITORES = {
    "Resolve": {
        "Scrub Frame": ("right", "left"), "Zoom": ("ctrl+=", "ctrl+-"), "Playback Speed": ("l", "shift+k"),
        "Slip Audio": ("alt+right", "alt+left"), "Move Clip": ("alt+up", "alt+down"), "Jump Clip": ("up", "down"),
        "Volume": ("alt+ctrl+=", "alt+ctrl+-"), "Swap Clip": ("alt+right", "alt+left")},
    "Premiere": {
        "Scrub Frame": ("right", "left"), "Zoom": ("=", "-"), "Playback Speed": ("l", "j"),
        "Slip Audio": ("alt+right", "alt+left"), "Move Clip": ("alt+up", "alt+down"), "Jump Clip": ("down", "up"),
        "Volume": ("[", "]"), "Swap Clip": ("ctrl+alt+right", "ctrl+alt+left"), "Trim Clip": ("ctrl+right", "ctrl+left"),
        "Nudge Fast": ("alt+shift+right", "alt+shift+left"), "Track Height": ("shift+=", "shift+-"),
        "Volume Fast": ("shift+]", "shift+[")},
    "Photoshop": {
        "Brush Size": ("]", "["), "Brush Hardness": ("shift+]", "shift+["), "Zoom": ("ctrl+=", "ctrl+-"),
        "Undo/Redo": ("ctrl+shift+z", "ctrl+z"), "Layer Select": ("alt+]", "alt+["), "Scroll V": ("up", "down"),
        "Scroll H": ("right", "left"), "Move Layer": ("ctrl+]", "ctrl+["), "Cycle Blend": ("shift+=", "shift+-"),
        "Change Brush": (".", ",")},
    "Browser": {
        "Scroll V": ("down", "up"), "Zoom": ("ctrl+=", "ctrl+-"), "Switch Tab": ("ctrl+tab", "ctrl+shift+tab"),
        "History": ("alt+right", "alt+left"), "Seek Video": ("right", "left"), "Text Cursor": ("right", "left")},
    "Windows": {
        "Virtual Desktop": ("ctrl+windows+right", "ctrl+windows+left"), "Window Snap": ("windows+right", "windows+left"),
        "Alt Tab": ("alt+tab", "shift+alt+tab"), "Scroll Fast": ("page down", "page up"),
        "Zoom OS": ("windows++", "windows+-"), "Undo/Redo": ("ctrl+y", "ctrl+z")},
}
ABA_EDITOR = {"Resolve": "Edição", "Premiere": "Edição", "Photoshop": "Edição", "Browser": "Sistema", "Windows": "Sistema"}


def _icone_editor(nome):
    for chave, ic in (("Zoom", "zoom"), ("Scroll", "scroll"), ("Brush", "brush"), ("Undo", "undo"),
                      ("Volume", "volume"), ("Tab", "globe"), ("Desktop", "monitor"), ("Snap", "monitor"),
                      ("Clip", "scissors"), ("Trim", "scissors"), ("Layer", "layers"), ("Seek", "play"),
                      ("Scrub", "play"), ("Playback", "play")):
        if chave in nome:
            return ic
    return "dial"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def acoes_prontas():
    a = [
        # botões
        {"id": "play-pause", "nome": "Play/Pause", "icone": "play", "tipo": "atalho", "valor": "play/pause media", "alvo": "botao"},
        {"id": "proxima-faixa", "nome": "Próxima faixa", "icone": "next", "tipo": "atalho", "valor": "next track", "alvo": "botao"},
        {"id": "mutar-som", "nome": "Mutar som", "icone": "volume", "tipo": "atalho", "valor": "volume mute", "alvo": "botao"},
        {"id": "mutar-mic", "nome": "Mutar mic", "icone": "micoff", "tipo": "sistema", "valor": "mutar-mic", "alvo": "botao"},
        {"id": "captura", "nome": "Captura de tela", "icone": "camera", "tipo": "atalho", "valor": "print screen", "alvo": "botao"},
        {"id": "bloquear", "nome": "Bloquear PC", "icone": "lock", "tipo": "atalho", "valor": "windows+l", "alvo": "botao"},
        {"id": "desfazer", "nome": "Desfazer", "icone": "undo", "tipo": "atalho", "valor": "ctrl+z", "alvo": "botao"},
        {"id": "copiar", "nome": "Copiar", "icone": "copy", "tipo": "atalho", "valor": "ctrl+c", "alvo": "botao"},
        {"id": "colar", "nome": "Colar", "icone": "copy", "tipo": "atalho", "valor": "ctrl+v", "alvo": "botao"},
        # teclas padrão do app antigo (F15–F23 e Shift+F15–F23), boas para atalhos globais do OBS e afins
        *({"id": f"tecla-{p}f{n}", "nome": f"{p.title()}F{n}", "icone": "keyboard", "tipo": "atalho",
           "valor": f"{p}f{n}", "alvo": "botao"} for p in ("", "shift+") for n in range(15, 24)),
        # pots: volume
        {"id": "vol-master", "nome": "Master", "icone": "volume", "tipo": "volume", "valor": "master", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-mic", "nome": "Microfone", "icone": "mic", "tipo": "volume", "valor": "mic", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-foco", "nome": "App em foco", "icone": "app", "tipo": "volume", "valor": "foco", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-spotify", "nome": "Spotify", "icone": "music", "tipo": "volume", "valor": "spotify", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-discord", "nome": "Discord", "icone": "chat", "tipo": "volume", "valor": "discord", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-chrome", "nome": "Chrome", "icone": "globe", "tipo": "volume", "valor": "chrome", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-firefox", "nome": "Firefox", "icone": "globe", "tipo": "volume", "valor": "firefox", "alvo": "pot", "aba": "Volume"},
    ]
    for app, mapa in EDITORES.items():
        for nome, (inc, dec) in mapa.items():
            a.append({"id": f"ed-{slug(app)}-{slug(nome)}", "nome": f"{app}: {nome}", "icone": _icone_editor(nome),
                      "tipo": "editor", "valor": [inc, dec], "alvo": "pot", "aba": ABA_EDITOR[app]})
    return a


def hoje():
    return datetime.date.today().isoformat()


def camadas_vazias(modelo):
    n_pots, n_btns = LIMITES.get(modelo, (6, 9))
    return [{"pots": [None] * n_pots, "botoes": [None] * n_btns} for _ in range(N_CAMADAS)]


def novo_perfil(dados, nome, modelo):
    dados["perfis"][nome] = {"modelo": modelo, "editado": hoje(), "camadas": camadas_vazias(modelo)}
    return dados["perfis"][nome]


def padrao():
    dados = {"config": {"tema": "escuro", "destaque": "#9D4EDD", "iniciarComPC": False, "fecharParaBandeja": True,
                        "permitirNotificacoes": True, "notificarCamada": False, "perfilAtivo": {}, "ultimoModelo": "6P6B"},
             "acoes": acoes_prontas(), "perfis": {}}
    return dados


def acao(dados, aid):
    return next((a for a in dados["acoes"] if a["id"] == aid), None)


def perfis_do_modelo(dados, modelo):
    return [n for n, p in dados["perfis"].items() if p["modelo"] == modelo]


def perfil_ativo(dados, modelo):
    """Nome do perfil ativo para o modelo; cria 'Padrão <Nome>' se ainda não houver nenhum."""
    nome = dados["config"]["perfilAtivo"].get(modelo)
    if nome not in dados["perfis"] or dados["perfis"][nome]["modelo"] != modelo:
        nomes = perfis_do_modelo(dados, modelo)
        nome = nomes[0] if nomes else f"Padrão {MODELOS.get(modelo, modelo)}"
        if nome not in dados["perfis"]:
            novo_perfil(dados, nome, modelo)
        dados["config"]["perfilAtivo"][modelo] = nome
    return nome


def vinculo(dados, perfil, camada, alvo, i):
    """alvo = 'pots' | 'botoes'. Devolve ({acao}, popup) ou (None, False)."""
    lista = dados["perfis"][perfil]["camadas"][camada][alvo]
    v = lista[i] if i < len(lista) else None
    a = v and acao(dados, v["acao"])
    return (a, v["popup"]) if a else (None, False)


def remover_acao(dados, aid):
    dados["acoes"] = [a for a in dados["acoes"] if a["id"] != aid]
    for p in dados["perfis"].values():
        for cam in p["camadas"]:
            for alvo in ("pots", "botoes"):
                cam[alvo] = [None if v and v["acao"] == aid else v for v in cam[alvo]]


def id_livre(dados, nome):
    base = slug(nome) or "acao"
    ids = {a["id"] for a in dados["acoes"]}
    i, aid = 2, base
    while aid in ids:
        aid, i = f"{base}-{i}", i + 1
    return aid


# ---------- arquivo ----------

def carregar(caminho=ARQ):
    """Devolve (dados, aviso). JSON corrompido vira .bak e o app começa do padrão, avisando."""
    if not os.path.exists(caminho):
        dados = padrao()
        migrar_antigos(dados, os.path.dirname(caminho))
        return dados, None
    try:
        with open(caminho, encoding="utf-8") as f:
            dados = json.load(f)
        if not isinstance(dados, dict) or not {"config", "acoes", "perfis"} <= dados.keys():
            raise ValueError("faltam chaves")
    except ValueError as e:  # OSError (ex.: sem permissão) sobe: não é arquivo quebrado e não pode virar .bak
        n = 1
        while os.path.exists(bak := f"{caminho}.{n}.bak"):  # nunca sobrescreve uma cópia anterior
            n += 1
        os.replace(caminho, bak)
        return padrao(), f"O arquivo de perfis estava corrompido ({e}). Ele foi guardado em {bak}."
    base = padrao()
    for k, v in base["config"].items():
        dados["config"].setdefault(k, v)
    ids = {a["id"] for a in dados["acoes"]}
    dados["acoes"] += [a for a in base["acoes"] if a["id"] not in ids]  # ações prontas novas de versões futuras
    return dados, None


def salvar(dados, caminho=ARQ):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=2, ensure_ascii=False)
    os.replace(tmp, caminho)


# ---------- migração do app antigo ({nome}.json com btn_macros_deej etc.) ----------

CAMADA_ANTIGA = [("btn_macros_deej", "btn{}", "pot_programs_deej"),
                 ("btn_macros_shift_deej", "btn{}_shift", None),
                 ("btn_macros_color", "btn{}", "pot_programs_editor"),
                 ("btn_macros_shift_color", "btn{}_shift", None)]


def acao_volume(dados, programa):
    """Ação de volume para um programa (reaproveita se já existir). Devolve o id."""
    return _acao_de_valor(dados, "volume", programa.lower(), programa.capitalize(), "app", {"aba": "Volume"})


def _acao_de_valor(dados, tipo, valor, nome, icone, extra=None):
    for a in dados["acoes"]:
        if a["tipo"] == tipo and a["valor"] == valor:
            return a["id"]
    a = {"id": id_livre(dados, nome), "nome": nome, "icone": icone, "tipo": tipo, "valor": valor,
         "alvo": "pot" if tipo in ("volume", "editor") else "botao", **(extra or {})}
    dados["acoes"].append(a)
    return a["id"]


def modelo_antigo(antigo):
    """Pot 5/6 configurado = EJDeck; botão 7+ com tecla fora do padrão (F15–F23) = LauraDeck; senão EJDeck.
    O app antigo salvava os 9 botões com as teclas padrão em todo perfil, então só elas não decidem."""
    for chave in ("pot_programs_deej", "pot_programs_editor", "pot_programs_color"):
        if any(antigo.get(chave, {}).get(f"pot{i}") for i in (4, 5)):
            return "6P6B"
    for chave_btn, fmt, _ in CAMADA_ANTIGA:
        for i in range(6, 9):
            tecla = (antigo.get(chave_btn, {}).get(fmt.format(i)) or "").lower()
            if tecla and not re.fullmatch(r"(shift\+)?f(1[5-9]|2[0-3])", tecla):
                return "4P9B"
    return "6P6B"


def migrar_perfil_antigo(dados, nome, antigo):
    modelo = modelo_antigo(antigo)
    p = novo_perfil(dados, nome, modelo)
    for ci, (chave_btn, fmt, chave_pot) in enumerate(CAMADA_ANTIGA):
        cam = p["camadas"][ci]
        for i in range(len(cam["botoes"])):
            tecla = antigo.get(chave_btn, {}).get(fmt.format(i))
            if tecla:
                aid = _acao_de_valor(dados, "atalho", tecla.lower(), tecla, "keyboard")
                cam["botoes"][i] = {"acao": aid, "popup": False}
        if not chave_pot:
            continue
        pots = antigo.get(chave_pot) or (antigo.get("pot_programs_color", {}) if ci == 2 else {})
        for i in range(len(cam["pots"])):
            prog = pots.get(f"pot{i}")
            if not prog:
                continue
            if ci == 0:
                valor = {"master": "master", "master_mic": "mic"}.get(prog.lower(), prog.lower().removesuffix(".exe"))
                aid = _acao_de_valor(dados, "volume", valor, prog, "volume", {"aba": "Volume"})
            else:
                app, _, func = prog.partition(": ") if ": " in prog else ("Resolve", "", prog)
                if func not in EDITORES.get(app, {}):
                    continue
                aid = f"ed-{slug(app)}-{slug(func)}"
            cam["pots"][i] = {"acao": aid, "popup": False}
    return p


def migrar_antigos(dados, pasta):
    """Importa os perfis do app antigo (não apaga nada). O último perfil usado vira o ativo."""
    if not os.path.isdir(pasta):
        return
    for arq in sorted(os.listdir(pasta)):
        if not arq.endswith(".json") or arq == os.path.basename(ARQ):
            continue
        try:
            with open(os.path.join(pasta, arq), encoding="utf-8") as f:
                antigo = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(antigo, dict) and any(k[0] in antigo for k in CAMADA_ANTIGA):
            nome = arq[:-5]
            p = migrar_perfil_antigo(dados, nome, antigo)
            dados["config"]["perfilAtivo"].setdefault(p["modelo"], nome)
    try:
        with open(os.path.join(pasta, "last_profile.txt"), encoding="utf-8") as f:
            ultimo = f.read().strip()
        if ultimo in dados["perfis"]:
            dados["config"]["perfilAtivo"][dados["perfis"][ultimo]["modelo"]] = ultimo
    except OSError:
        pass
