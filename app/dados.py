"""Perfis, ações e configurações do app, gravados em um JSON (esquema no design/handoff/DESIGN.md §2).

Um perfil pertence a um modelo de deck e tem 4 camadas; cada camada guarda um vínculo
{acao, popup} (ou None) por pot e por botão.
"""
import copy
import datetime
import json
import os
import re

from deck import MODELOS, PROFILE_DIR
from i18n import tr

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


ABAS = {"botao": ["Geral", "Apps", "Sons", "Teclas"], "pot": ["Volume", "Edição", "Sistema"]}
OBS_REQUISICOES = {  # requestType do obs-websocket 5 -> (nome, ícone, precisa de nome de cena/fonte)
    "ToggleRecord": ("Gravar/parar", "record", False), "ToggleStream": ("Live on/off", "broadcast", False),
    "ToggleRecordPause": ("Pausar gravação", "pause", False), "SaveReplayBuffer": ("Salvar replay", "replay", False),
    "ToggleReplayBuffer": ("Replay on/off", "replay", False), "SetCurrentProgramScene": ("Trocar cena", "monitor", True),
    "ToggleInputMute": ("Mutar fonte", "micoff", True)}


def aba(a):
    return a.get("aba") or ABAS[a["alvo"]][0]


def _botao(aid, nome, icone, tipo, valor, aba_):
    return {"id": aid, "nome": nome, "icone": icone, "tipo": tipo, "valor": valor, "alvo": "botao", "aba": aba_}


def acoes_prontas():
    g = "Geral"
    a = [
        # botões: mídia e sistema
        _botao("play-pause", "Play/Pause", "play", "atalho", "play/pause media", g),
        _botao("proxima-faixa", "Próxima faixa", "next", "atalho", "next track", g),
        _botao("faixa-anterior", "Faixa anterior", "prev", "atalho", "previous track", g),
        _botao("volume-mais", "Volume +", "volup", "atalho", "volume up", g),
        _botao("volume-menos", "Volume −", "voldown", "atalho", "volume down", g),
        _botao("mutar-som", "Mutar som", "volume", "atalho", "volume mute", g),
        _botao("mutar-mic", "Mutar mic", "micoff", "sistema", "mutar-mic", g),
        _botao("trocar-saida", "Trocar saída de áudio", "headphones", "sistema", "proxima-saida", g),
        _botao("trocar-mic", "Trocar microfone", "mic", "sistema", "proximo-mic", g),
        _botao("captura", "Captura de tela", "camera", "atalho", "print screen", g),
        _botao("bloquear", "Bloquear PC", "lock", "atalho", "windows+l", g),
        # botões: perfis e camadas do próprio deck
        _botao("perfil-proximo", "Próximo perfil", "folder", "perfil", "+1", g),
        _botao("perfil-anterior", "Perfil anterior", "folder", "perfil", "-1", g),
        *(_botao(f"camada-{c + 1}", f"Ir para a camada {c + 1}", "layers", "camada", c, g) for c in range(4)),
        # botões: programas
        _botao("desfazer", "Desfazer", "undo", "atalho", "ctrl+z", "Apps"),
        _botao("copiar", "Copiar", "copy", "atalho", "ctrl+c", "Apps"),
        _botao("colar", "Colar", "copy", "atalho", "ctrl+v", "Apps"),
        # Discord não tem API simples: são os atalhos padrão; no Discord, marque-os como atalhos globais
        _botao("discord-mutar", "Discord: mutar", "micoff", "atalho", "ctrl+shift+m", "Apps"),
        _botao("discord-ensurdecer", "Discord: ensurdecer", "headphones", "atalho", "ctrl+shift+d", "Apps"),
        # soundboard: os sons são criados pelo usuário (ou arrastando um arquivo para um botão)
        _botao("parar-sons", "Parar sons", "pause", "sistema", "parar-sons", "Sons"),
        *(_botao(f"obs-{slug(req)}", f"OBS: {nome}", ic, "obs", {"req": req}, "Apps")
          for req, (nome, ic, precisa) in OBS_REQUISICOES.items() if not precisa),
        # teclas padrão do app antigo (F15–F23 e Shift+F15–F23), boas para atalhos globais do OBS e afins
        *(_botao(f"tecla-{p}f{n}", f"{p.title()}F{n}", "keyboard", "atalho", f"{p}f{n}", "Teclas")
          for p in ("", "shift+") for n in range(15, 24)),
        # pots: volume
        {"id": "vol-master", "nome": "Master", "icone": "volume", "tipo": "volume", "valor": "master", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-mic", "nome": "Microfone", "icone": "mic", "tipo": "volume", "valor": "mic", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-foco", "nome": "App em foco", "icone": "app", "tipo": "volume", "valor": "foco", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-spotify", "nome": "Spotify", "icone": "music", "tipo": "volume", "valor": "spotify", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-discord", "nome": "Discord", "icone": "chat", "tipo": "volume", "valor": "discord", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-chrome", "nome": "Chrome", "icone": "globe", "tipo": "volume", "valor": "chrome", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-firefox", "nome": "Firefox", "icone": "globe", "tipo": "volume", "valor": "firefox", "alvo": "pot", "aba": "Volume"},
        {"id": "vol-chat-voz", "nome": "Chat de voz", "icone": "headphones", "tipo": "volume", "alvo": "pot",
         "valor": "discord, teamspeak, ts3client, mumble", "aba": "Volume"},
        {"id": "balanco", "nome": "Balanço esq./dir.", "icone": "headphones", "tipo": "balanco", "valor": "master",
         "alvo": "pot", "aba": "Volume", "centro": True},
        # pots: tela e mouse
        {"id": "brilho", "nome": "Brilho da tela", "icone": "sun", "tipo": "brilho", "valor": "", "alvo": "pot", "aba": "Sistema"},
        {"id": "rolagem-v", "nome": "Rolagem vertical", "icone": "scroll", "tipo": "rolagem", "valor": "v", "alvo": "pot", "aba": "Sistema"},
        {"id": "rolagem-h", "nome": "Rolagem horizontal", "icone": "scroll", "tipo": "rolagem", "valor": "h", "alvo": "pot", "aba": "Sistema"},
        {"id": "zoom-tela", "nome": "Zoom da tela", "icone": "zoom", "tipo": "editor", "valor": ["windows+=", "windows+-"],
         "alvo": "pot", "aba": "Sistema"},
        {"id": "velocidade-mouse", "nome": "Velocidade do mouse", "icone": "dial", "tipo": "mouse", "valor": "",
         "alvo": "pot", "aba": "Sistema", "centro": True},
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
    dados = {"config": {"tema": "escuro", "destaque": "#9D4EDD", "iniciarComPC": False, "menuApp": True, "fecharParaBandeja": True,
                        "permitirNotificacoes": True, "notificarCamada": False, "shiftFino": False,
                        "retomarPot": True, "ledMicMudo": True, "idioma": "",
                        "buscarAtualizacoes": True, "atualizarSozinho": False,
                        "obs": {"host": "localhost", "porta": 4455, "senha": ""}, "perfilAtivo": {}, "ultimoModelo": "6P6B"},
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
    v = vinculo_cru(dados, perfil, camada, alvo, i)
    a = v and acao(dados, v["acao"])
    return (a, v["popup"]) if a else (None, False)


def vinculo_cru(dados, perfil, camada, alvo, i):
    """O dict do vínculo ({acao, popup, longo?}) ou None."""
    lista = dados["perfis"][perfil]["camadas"][camada][alvo]
    return lista[i] if i < len(lista) else None


def perfil_do_programa(dados, modelo, janela):
    """Perfil do modelo cujos programas aparecem no nome da janela em foco (ex.: 'resolve' em 'resolve Resolve')."""
    janela = janela.lower()
    for nome in perfis_do_modelo(dados, modelo):
        if any(p in janela for p in dados["perfis"][nome].get("programas", [])):
            return nome
    return None


# ---------- exportar e importar perfil (.json para compartilhar ou guardar) ----------

def _ids_usados(dados, perfil):
    ids = {aid for cam in perfil["camadas"] for alvo in ("pots", "botoes") for v in cam[alvo] if v
           for aid in (v.get("acao"), v.get("longo")) if aid}
    for aid in list(ids):  # as duas metades de um "alternar" vão junto
        a = acao(dados, aid)
        if a and a["tipo"] == "alternar":
            ids.update(x for x in a["valor"] if x)
    return ids


def exportar_perfil(dados, nome):
    """O perfil e as ações do usuário que ele usa (as prontas já existem em qualquer instalação)."""
    p = dados["perfis"][nome]
    prontas = {a["id"] for a in acoes_prontas()}
    usadas = [copy.deepcopy(a) for a in dados["acoes"] if a["id"] in _ids_usados(dados, p) - prontas]
    return {"formato": "ejdeck-perfil", "versao": 1, "nome": nome, "perfil": copy.deepcopy(p), "acoes": usadas}


PERIGOSAS = ("comando", "programa", "macro")  # rodam coisas no computador; "som" só toca um arquivo local


def acoes_perigosas(obj):
    """Ações de um arquivo importado que rodam comandos ou abrem programas: [(nome, tipo, valor)]."""
    acoes = obj.get("acoes", []) if isinstance(obj, dict) else []
    return [(a.get("nome", "?"), a["tipo"], str(a.get("valor", ""))) for a in acoes
            if isinstance(a, dict) and a.get("tipo") in PERIGOSAS]


def importar_perfil(dados, obj):
    """Adiciona um perfil exportado. Ação com id já usado por outra coisa ganha id novo; nada existente muda.
    Devolve o nome com que o perfil entrou. ValueError se o arquivo não for um perfil do EJ//DECK."""
    try:
        if obj.get("formato") != "ejdeck-perfil":
            raise ValueError
        p = copy.deepcopy(obj["perfil"])
        if p["modelo"] not in LIMITES or len(p["camadas"]) != N_CAMADAS:
            raise ValueError
        n_pots, n_btns = LIMITES[p["modelo"]]
        for cam in p["camadas"]:
            cam["pots"] = (list(cam["pots"]) + [None] * n_pots)[:n_pots]
            cam["botoes"] = (list(cam["botoes"]) + [None] * n_btns)[:n_btns]
        novas = [dict(a) for a in obj.get("acoes", []) if {"id", "nome", "tipo", "valor", "alvo"} <= a.keys()]
    except (AttributeError, KeyError, TypeError, ValueError):
        raise ValueError(tr("este arquivo não é um perfil exportado pelo EJ//DECK")) from None
    troca = {}
    for a in novas:
        atual = acao(dados, a["id"])
        if atual == a:
            continue
        if atual or a["id"] in {x["id"] for x in acoes_prontas()}:
            troca[a["id"]] = a["id"] = id_livre(dados, a["nome"])
        dados["acoes"].append(a)
    for a in novas:
        if a["tipo"] == "alternar":
            a["valor"] = [troca.get(x, x) for x in a["valor"]]
    conhecidas = {a["id"] for a in dados["acoes"]}
    for cam in p["camadas"]:
        for alvo in ("pots", "botoes"):
            for k, v in enumerate(cam[alvo]):
                if not isinstance(v, dict):
                    cam[alvo][k] = None
                    continue
                for campo in ("acao", "longo"):
                    if v.get(campo):
                        v[campo] = troca.get(v[campo], v[campo]) if troca.get(v[campo], v[campo]) in conhecidas else None
    nome, n = obj.get("nome") or "Importado", 2
    base = nome
    while nome in dados["perfis"]:
        nome, n = f"{base} (importado{'' if n == 2 else f' {n - 1}'})", n + 1
    p["editado"] = hoje()
    dados["perfis"][nome] = p
    return nome


def remover_acao(dados, aid):
    dados["acoes"] = [a for a in dados["acoes"] if a["id"] != aid]
    for p in dados["perfis"].values():
        for cam in p["camadas"]:
            for alvo in ("pots", "botoes"):
                cam[alvo] = [None if v and v["acao"] == aid else v for v in cam[alvo]]
                for v in cam[alvo]:
                    if v and v.get("longo") == aid:
                        v["longo"] = None
    for a in dados["acoes"]:  # alternar que apontava para ela perde essa metade
        if a["tipo"] == "alternar" and aid in a["valor"]:
            a["valor"] = [None if x == aid else x for x in a["valor"]]


def id_livre(dados, nome):
    """Ações do usuário começam com 'u-': uma ação pronta nova nunca terá o mesmo id e não a substitui ao carregar."""
    base = "u-" + (slug(nome) or "acao")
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
            raise ValueError(tr("faltam chaves"))
    except ValueError as e:  # OSError (ex.: sem permissão) sobe: não é arquivo quebrado e não pode virar .bak
        n = 1
        while os.path.exists(bak := f"{caminho}.{n}.bak"):  # nunca sobrescreve uma cópia anterior
            n += 1
        os.replace(caminho, bak)
        return padrao(), tr("O arquivo de perfis estava corrompido ({erro}). Ele foi guardado em {bak}.", erro=e, bak=bak)
    corrigir_nomes_padrao(dados)
    base = padrao()
    for k, v in base["config"].items():
        dados["config"].setdefault(k, v)
    # prontas não são editáveis: sempre a versão e a ordem atuais, e as do usuário depois delas
    prontas = {a["id"] for a in base["acoes"]}
    dados["acoes"] = base["acoes"] + [a for a in dados["acoes"] if a["id"] not in prontas]
    return dados, None


def corrigir_nomes_padrao(dados):
    """Os nomes dos modelos já estiveram trocados (4P9B chamado de LauraDeck). Os perfis padrão criados com o nome
    errado ("Padrão LauraDeck" num perfil 4P9B) passam a ter o nome certo, e tudo que aponta para eles acompanha.
    Perfis com nome dado pela pessoa não mudam."""
    padroes = {f"Padrão {n}" for n in MODELOS.values()}
    troca = {n: f"Padrão {MODELOS[p['modelo']]}" for n, p in dados["perfis"].items()
             if n in padroes and p["modelo"] in MODELOS and n != f"Padrão {MODELOS[p['modelo']]}"}
    novos = set(troca.values())
    if not troca or any(alvo in dados["perfis"] and alvo not in troca for alvo in novos) or len(novos) != len(troca):
        return  # nada a fazer, ou o nome certo já é usado por outro perfil: não arrisca sobrescrever
    dados["perfis"] = {troca.get(n, n): p for n, p in dados["perfis"].items()}
    ativo = dados["config"]["perfilAtivo"]
    for m, n in list(ativo.items()):
        ativo[m] = troca.get(n, n)
    for a in dados["acoes"]:
        if a["tipo"] == "perfil" and a["valor"] in troca:
            a["valor"] = troca[a["valor"]]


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


MACRO_PASSOS = ("tecla", "texto", "espera", "abrir", "site")


def ler_macro(texto):
    """Uma linha por passo: 'tecla ctrl+c', 'texto Olá', 'espera 200', 'abrir obs', 'site github.com'.
    Devolve [(passo, valor)]; ValueError com o número da linha se algo estiver errado."""
    passos = []
    for n, linha in enumerate(texto.splitlines(), 1):
        if not linha.strip():
            continue
        passo, _, valor = linha.strip().partition(" ")
        passo = passo.lower()
        if passo not in MACRO_PASSOS or not valor.strip():
            raise ValueError(tr("linha {n}: use {passos} seguido do valor", n=n, passos=", ".join(MACRO_PASSOS)))
        if passo == "espera":
            if not valor.strip().isdigit() or int(valor) > 10000:
                raise ValueError(tr("linha {n}: a espera é em milissegundos, até 10000", n=n))
            valor = int(valor)
        passos.append((passo, valor if passo in ("texto", "espera") else valor.strip()))
    if not passos:
        raise ValueError(tr("a macro está vazia"))
    return passos


def acao_som(dados, arquivo):
    """Ação 'som' para um arquivo (reaproveita se já existir uma para ele). Devolve o id."""
    for a in dados["acoes"]:
        if a["tipo"] == "som" and a["valor"].get("arquivo") == arquivo:
            return a["id"]
    nome = os.path.splitext(os.path.basename(arquivo))[0][:40] or "Som"
    a = {"id": id_livre(dados, nome), "nome": nome, "icone": "music", "tipo": "som", "alvo": "botao", "aba": "Sons",
         "valor": {"arquivo": arquivo, "volume": 100, "modo": "reiniciar", "saida": "", "saida2": ""}}
    dados["acoes"].append(a)
    return a["id"]


def distribuir_sons(dados, perfil, camada, i, arquivos):
    """Vários arquivos soltos sobre o botão i: o 1º vai no botão i e os outros nos próximos botões livres da
    camada (depois do i e, se faltar, antes dele). Devolve (botões usados, ids que ficaram só na aba Sons)."""
    botoes = dados["perfis"][perfil]["camadas"][camada]["botoes"]
    livres = [k for k in list(range(i + 1, len(botoes))) + list(range(i)) if botoes[k] is None]
    destinos, usados, sobras = [i] + livres, [], []
    for arquivo in arquivos:
        aid = acao_som(dados, arquivo)
        if destinos:
            k = destinos.pop(0)
            botoes[k] = {"acao": aid, "popup": False}
            usados.append(k)
        else:
            sobras.append(aid)
    return usados, sobras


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
    """Pot 5/6 configurado = 6P6B (LauraDeck); botão 7+ com tecla fora do padrão (F15–F23) = 4P9B (EJDeck);
    senão 6P6B, a placa de 6 pots do app antigo.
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
