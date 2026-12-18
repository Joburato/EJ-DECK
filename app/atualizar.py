"""Atualização automática pelas Releases do GitHub (só biblioteca padrão, sem Qt: roda numa thread).

1. buscar() lê a Release mais nova do repositório.
2. O arquivo certo para esta instalação é baixado e conferido pelo SHA-256 que o GitHub publica (sem ele, não instala).
3. instalar(): no Windows roda o instalador em modo silencioso (ele fecha o app, troca os arquivos e abre de novo);
   no AppImage troca o arquivo do AppImage e abre a versão nova. Zip portátil e código-fonte só recebem o aviso.
"""
import hashlib
import json
import os
import re
import ssl
import subprocess
import sys
import tempfile
import urllib.request

from deck import WINDOWS

REPO = "Joburato/EJ-DECK"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
AGENTE = "EJDECK-atualizador"  # o GitHub exige um User-Agent; nome genérico, sem dados de quem usa
SUFIXO = {"windows": "-windows-setup.exe", "appimage": "-linux-x86_64.AppImage"}
# Onde cada distro guarda os certificados (Debian/Ubuntu/Arch/Fedora, Fedora/RHEL antigos, openSUSE, Alpine)
CERTIFICADOS = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt",
                "/etc/ssl/ca-bundle.pem", "/etc/ssl/cert.pem")


def contexto_ssl(candidatos=CERTIFICADOS):
    """No Linux, os certificados do sistema pelo caminho: o OpenSSL que vai no AppImage foi compilado no Ubuntu e
    procura em /usr/lib/ssl, que o Fedora não tem; sem isso todo HTTPS falha ("confira a internet")."""
    if not WINDOWS:
        arquivo = next((c for c in candidatos if os.path.isfile(c)), None)
        if arquivo:
            return ssl.create_default_context(cafile=arquivo)
    return ssl.create_default_context()


def numero(versao):
    """'v2.1.0' -> (2, 1, 0); 'dev' ou lixo -> None."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (versao or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def mais_nova(atual, outra):
    a, b = numero(atual), numero(outra)
    return bool(a and b and b > a)


def instalacao():
    """Como o app está rodando: 'windows' (instalador), 'appimage', 'portatil' (zip) ou 'fonte' (python)."""
    if os.environ.get("APPIMAGE"):
        return "appimage"
    if getattr(sys, "frozen", False) and WINDOWS:
        pasta = os.path.dirname(sys.executable)
        return "windows" if any(n.startswith("unins") and n.endswith(".exe") for n in os.listdir(pasta)) else "portatil"
    return "portatil" if getattr(sys, "frozen", False) else "fonte"


def buscar(timeout=8):
    """Release mais nova: {'versao', 'pagina', 'arquivos': {nome: {'url', 'sha256'}}}. Levanta OSError sem rede."""
    req = urllib.request.Request(API, headers={"User-Agent": AGENTE, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout, context=contexto_ssl()) as r:
        rel = json.load(r)
    arquivos = {a["name"]: {"url": a["browser_download_url"], "sha256": (a.get("digest") or "").removeprefix("sha256:")}
                for a in rel.get("assets", [])}
    return {"versao": rel.get("tag_name", ""), "pagina": rel.get("html_url", ""), "arquivos": arquivos}


def arquivo_para(release, tipo):
    """(nome, {'url', 'sha256'}) do pacote desta instalação, ou None."""
    sufixo = SUFIXO.get(tipo)
    return next(((n, a) for n, a in release["arquivos"].items() if sufixo and n.endswith(sufixo)), None)


def baixar(url, sha256, destino, progresso=None, timeout=30):
    """Baixa para destino (via .parte) e confere o SHA-256. Sem hash publicado ou com hash diferente: ValueError."""
    if not re.fullmatch(r"[0-9a-f]{64}", sha256 or ""):
        raise ValueError("a Release não publicou o SHA-256 deste arquivo")
    parte, h, feito = destino + ".parte", hashlib.sha256(), 0
    req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=contexto_ssl()) as r, open(parte, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            while bloco := r.read(1 << 16):
                f.write(bloco)
                h.update(bloco)
                feito += len(bloco)
                if progresso and total:
                    progresso(feito / total)
        if h.hexdigest() != sha256:
            raise ValueError("o arquivo baixado não confere com o SHA-256 da Release")
        os.replace(parte, destino)
    finally:
        if os.path.exists(parte):
            os.remove(parte)
    return destino


def destino_do_download(tipo, nome):
    """O AppImage novo fica ao lado do atual (a troca por rename precisa ser no mesmo disco); o resto, no temp."""
    if tipo == "appimage":
        return os.path.join(os.path.dirname(os.environ["APPIMAGE"]), "." + nome + ".novo")
    return os.path.join(tempfile.gettempdir(), nome)


def trocar_appimage(novo):
    """Põe o AppImage novo no lugar do atual (o que está rodando continua aberto até sair). Devolve o caminho."""
    atual = os.environ["APPIMAGE"]
    os.chmod(novo, 0o755)
    os.replace(novo, atual)
    return atual


def instalar(tipo, arquivo):
    """Dispara a instalação; quem chama precisa fechar o app logo depois."""
    if tipo == "windows":
        subprocess.Popen([arquivo, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                         creationflags=subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS)
    elif tipo == "appimage":  # 1 s para este processo sair e soltar a trava e o nome no D-Bus
        subprocess.Popen(["sh", "-c", 'sleep 1; exec "$0"', trocar_appimage(arquivo)], start_new_session=True)
    else:
        raise ValueError(tipo)
