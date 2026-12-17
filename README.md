# EJ//DECK

O EJ//DECK é um deck de controle com Arduino Nano, com potenciômetros, botões e LEDs. Ele vem com um app em Python para Windows e Linux. Os pots controlam o volume de cada programa e funções de editores (zoom, scrub, pincel). Os botões disparam atalhos de teclado.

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

| `MODELO` | Placa | ID no protocolo | Pots | Botões (macros + MODE + SHIFT) | LEDs (bit 0 e bit 1 da camada, shift) |
|---|---|---|---|---|---|
| **1** | **LauraDeck** | `6P6B` | 6: A0–A5 | 6 macros: D2–D7 · MODE D8 · SHIFT D9 | D10, D11, D12 |
| **2** | **EJDeck** | `4P9B` | 4: A0, A1, A3, A5 (invertidos) | 9 macros: D11, D10, D8, D7, D9, D4, D6, D12, D5 · MODE D2 · SHIFT D3 | A4, A2 (a confirmar), D13 (ainda não soldados) |

- **Pinos do EJDeck:** seguem a placa como foi soldada, não o diagrama. Os pots 3 e 4 foram ressoldados em A3 e A5, e os quatro giram invertidos (o firmware corrige).
- **Nomes:** o EJDeck é a placa de 4 pots e 9 botões (`4P9B`, modelo 2); o LauraDeck é a de 6 pots e 6 botões (`6P6B`, modelo 1). Já estiveram trocados no código; o app corrige sozinho os perfis padrão criados com o nome antigo.
- **Número do modelo e ID:** o app identifica o deck pelo ID (`4P9B` ou `6P6B`), nunca pelo número do `MODELO`. Mudar a numeração não afeta decks já gravados.

## Estrutura do repositório

```
EJ-DECK/
├── app/                  App do PC (Python + PySide6, Windows e Linux)
│   ├── ejdeck.py         Janela, páginas, gaveta de ação, bandeja e execução das ações
│   ├── widgets.py        Tema, pots e botões desenhados, pop-up
│   ├── deck.py           Serial, protocolo v1/v2, calibração, camadas, avrdude
│   ├── dados.py          Perfis, ações e configurações em JSON (e migração do app antigo)
│   ├── sistema.py        Volume, teclas, programas e início com o PC por sistema
│   ├── icones.py         Ícones (os mesmos das telas do design)
│   ├── i18n.py           Traduções (português -> inglês)
│   └── icon.ico, icon.png  Ícone do app
├── tests/                Testes do núcleo (python -m unittest discover tests)
├── packaging/linux/      Regra udev para a porta e o /dev/uinput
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

Python 3.10+ no Windows ou no Linux (testado no Fedora KDE). A interface é PySide6.

```bash
pip install -r requirements.txt
```

- **Windows:** volume com `pycaw` e teclas com `keyboard`.
- **Linux:** volume com `pulsectl` (PipeWire/PulseAudio) e teclas com `evdev` pelo `/dev/uinput`, que funciona no Wayland. Para abrir a porta do deck e o teclado virtual sem sudo, use **Configurações > Instalar permissões**: o app instala `packaging/linux/60-ejdeck.rules` com `pkexec`.
- **Gravar firmware:** usa `avrdude/avrdude` (ou `avrdude.exe` + `avrdude.conf`) ao lado do app e, se não achar, o `avrdude` do sistema (`sudo dnf install avrdude`).

### Rodar

```bash
python app/ejdeck.py
```

`--bandeja` abre escondido na bandeja (é o que o "Iniciar com o PC" usa). No Linux com Wayland o app roda pelo XWayland, porque o Wayland não deixa o app pôr o pop-up no canto da tela.

### Testes

```bash
python -m unittest discover tests
```

### Como funciona

- **Camadas:** cada perfil tem 4. O MODE avança uma camada e SHIFT + MODE volta uma. Os LEDs 1 e 2 mostram a camada em binário (camada 1 = os dois apagados, 2 = LED 1, 3 = LED 2, 4 = os dois). O LED SHIFT acende enquanto o SHIFT está segurado. No firmware v1 a camada aparece só na tela, porque os LEDs dele são do firmware.
- **SHIFT segurado:** trava os pots, para reposicionar um sem mudar nada. Com **Configurações > SHIFT faz ajuste fino** ligado, em vez de travar o pot anda 1/5 do giro (volume, brilho…) ou um passo por vez (atalhos, rolagem).
- **Ações:** cada pot e botão de cada camada aponta para uma ação (nome, ícone e tipo).
  - Botões, em três abas (Geral, Apps, Teclas):
    - atalho de teclado, abrir programa, digitar texto (pela área de transferência, para os acentos saírem certos) e abrir site;
    - mídia (play/pause, próxima, anterior, volume ±, mutar), mutar o microfone, trocar a saída de áudio e o microfone (no Linux; o Windows não tem API pública para isso);
    - comando no shell, com a 1ª linha da saída no pop-up;
    - macro: um passo por linha (`tecla ctrl+c`, `texto Olá`, `espera 200`, `abrir obs`, `site github.com`);
    - alternar: cada aperto roda uma de duas ações; o botão desenhado mostra 1 ou 2;
    - próximo/anterior perfil, ir para um perfil e ir direto para uma camada;
    - OBS pelo obs-websocket 5 (gravar, live, pausar, replay, trocar cena, mutar fonte), sem depender da janela em foco. Endereço, porta e senha em **Configurações > OBS**;
    - Discord: mutar e ensurdecer (Ctrl+Shift+M / D; marque-os como atalhos globais no Discord).
  - **Som (soundboard):** toca um arquivo de áudio (mp3, wav, ogg, flac, m4a, opus), com volume próprio e o que fazer ao apertar de novo (começar do início, parar ou tocar por cima). Toca na saída escolhida e, se quiser, numa segunda saída ao mesmo tempo (ex.: um cabo virtual, para quem está na chamada ouvir). Arrastar um arquivo de áudio do gerenciador de arquivos para um botão desenhado já cria o som nele. "Parar sons" para tudo. Os sons ficam na aba **Sons**.
  - **Ao segurar:** cada botão pode ter uma segunda ação, que roda se ele ficar apertado por mais de meio segundo. Sem ela, o botão age na hora em que é apertado.
  - Pots, em três abas (Volume, Edição, Sistema):
    - volume da saída em uso (acompanha fone ou caixa), do microfone, de um programa, de vários de uma vez (`discord, teamspeak`) ou, no Windows, do app em foco;
    - balanço esquerda/direita, com trava no meio (o volume geral mantém o balanço);
    - atalhos de editor, um para cada sentido de giro, e zoom da tela;
    - rolagem vertical e horizontal com a roda do mouse de verdade;
    - brilho dos monitores por DDC/CI (`ddcutil` no Linux, `dxva2` no Windows; o comando lento não trava o pot, só o último valor é aplicado);
    - velocidade do mouse, com trava no meio (Linux: só no KDE, vale até reiniciar a sessão; Windows: a velocidade do ponteiro).
  - Há ações prontas e o usuário cria as suas.
- **Pop-up:** cada vínculo pode mostrar uma notificação no canto da tela, se "Permitir notificações" estiver ligado.
- **Perfil pelo programa:** cada perfil pode ter uma lista de programas (ícone de janela no cartão do perfil). Quando um deles entra em foco o perfil é ativado, e quando sai volta o perfil escolhido à mão. No Windows o app lê o programa da janela da frente; no KDE um script do KWin avisa o app por D-Bus (carregado só se algum perfil tiver programas e removido ao sair). Outros ambientes Linux não são suportados.
- **Retomar o pot sem pulo:** ao voltar para uma camada, o pot que está longe do valor que tinha nela só volta a agir quando passa por esse valor (pode desligar em Configurações).
- **LED SHIFT:** pisca enquanto o microfone está mudo (firmware v2; pode desligar em Configurações).
- **Modo teste** (botão na tela Deck): mostra o valor bruto de cada pot (0–1023) e os botões apertados, sem executar nada. Bom para achar solda ruim.
- **Arrastar:** arraste um botão (ou pot) desenhado sobre outro para trocar as ações deles. **Desfazer** (botão ou Ctrl+Z) volta a última mudança de ação.
- **Exportar/Importar:** cada perfil vira um `.json` com as ações que você criou e que ele usa. Ao importar, nada do que já existe é trocado.
- **Bandeja:** mostra o perfil e a camada atuais, troca de camada e de perfil.
- **Perfis:** cada perfil pertence a um modelo de deck. Ficam em `ejdeck.json` na pasta `C:/EJDeck` (Windows) ou `~/.ejdeck` (Linux). Na primeira vez, o app importa os perfis do app antigo dessa pasta sem apagá-los.
- **Modelo:** vem do ID do firmware v2 ou, no v1, da contagem de pots e botões. A tela desenha o deck conectado.
- **Calibrar pots:** grava o mínimo e o máximo de cada pot para aquele aparelho (pelo número de série do USB). Um pot que não se move fica na faixa padrão e é avisado, sem bloquear a calibração dos outros.
- **v1:** o app faz o debounce dos botões (25 ms) e a zona morta das pontas, que o firmware v1 não faz.
- **Gravar firmware:** pergunta qual é o deck físico (já vem marcado o modelo que ele informa) e grava o `.hex` dele (`firmware/build/modeloN/`). Pergunta porque um deck com o firmware do outro modelo se identifica errado. Tenta o bootloader novo (115200) e depois o antigo (57600).
- **Atualização automática:** ao abrir (e a cada 6 horas) o app procura uma Release mais nova no GitHub. No instalador do Windows e no AppImage ele baixa o pacote novo, confere o SHA-256 que o GitHub publica (sem ele não instala) e se reinstala: o Windows roda o instalador em silêncio, o AppImage troca o próprio arquivo. Por padrão pergunta antes; com "Atualizar sozinho" em Configurações ele baixa sozinho ao abrir e, se a janela estiver aberta quando terminar, pergunta se reinicia agora ou ao sair (nunca fecha no meio do uso). O zip portátil só avisa, com o link. Rodando do código-fonte (`app/versao.py` = "dev") ele não procura nada; o CI escreve a versão do tag nesse arquivo ao empacotar.
- **Idioma:** português ou inglês, em Configurações > Aparência (o app reinicia para trocar). Na primeira vez segue o idioma do sistema. As traduções ficam em `app/i18n.py`: o texto em português é a chave.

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

Sem `-DMODELO`, o sketch compila o modelo 2 (EJDeck).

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
| PC → Nano | `L:1,0,0` | Acende os LEDs (bit 0 da camada, bit 1 da camada, shift) |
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

- `OLD/EJDECK.ino`: firmware v1 da placa de 6 pots e 6 botões (hoje chamada de LauraDeck).
- `OLD/LauraDeck_Nano_Teste/`: o primeiro app (`LauraDeck OG.py`, `LauraDeck Arthur.py`), o firmware de teste do LauraDeck e os `.spec` do PyInstaller.

## Pendências

- Empacotamento: falta o PyInstaller (`.exe` no Windows, AppImage no Linux) com o avrdude e os `.hex` dentro.
- LEDs do EJDeck: ainda não soldados. O pino A2 precisa ser confirmado.
