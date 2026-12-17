# Design das telas do app

As telas do app novo ficam num arquivo do [FigCraft](https://github.com/storytold/figcraft), um editor de design open source. Elas são geradas por script, para que a mesma base sirva aos dois modelos de deck.

| | |
|---|---|
| Arquivo | `~/Documentos/FigCraft/EJ-DECK.figcraft` (página **App**) |
| Gerador | `design/gen_figcraft.py` |
| PNGs exportados | `~/Documentos/FigCraft/png/` |

O arquivo fica em Documentos porque o Flatpak do FigCraft só tem acesso a Documentos, Imagens e Downloads.

## Telas

| Frame | O que mostra |
|---|---|
| 01 · Deck | Tela principal com o EJDeck (modelo 2): 6 pots, 6 botões, MODE, SHIFT, LEDs e logo. Na lateral, o perfil, as 4 camadas e o status da conexão |
| 02 · Perfis | Lista de perfis com Usar, Renomear, Duplicar, Excluir e Novo perfil |
| 03 · Configurações | Tema (Escuro, Claro ou Sistema), cor de destaque, Iniciar com o PC, Fechar para a bandeja, Permitir notificações, Calibrar pots e Gravar firmware |
| 04 · Ação do botão | Gaveta com a grade de ações (ícone e nome), Nova ação, pop-up por botão e prévia do pop-up |
| 05 · Ação do pot | O mesmo para os pots, com abas Volume, Edição e Sistema. O pop-up mostra o valor |
| 06 · Nova ação | Criar ação: nome, ícone, tipo (atalho, programa ou texto) e pop-up |
| 07 · Deck LauraDeck | Tela principal com o LauraDeck (modelo 1): grade 3×3 de botões e 4 pots |
| 08 · Ação do botão LauraDeck | Gaveta de ações aberta no LauraDeck |

## Vocabulário da interface

| Termo | Significado |
|---|---|
| **Perfil** | Conjunto salvo com nome. Antes era chamado de "save" |
| **Camada** | Cada perfil tem 4: Volume, Volume · Shift, Edição, Edição · Shift. São as combinações de MODE (modo 0 ou 1) e SHIFT |
| **Ação** | O que um botão ou pot faz, com nome e ícone. Pode ser pronta ou criada pelo usuário |
| **Pop-up** | Notificação opcional, ligada por botão ou pot, que aparece quando a ação é usada |
| **Cor de destaque** | Substitui o roxo `#9D4EDD` em toda a interface. São 8 cores prontas mais uma personalizada em hex |

## Cores

| Token | Cor | Uso |
|---|---|---|
| `BG` | `#1E1E1E` | Fundo, a mesma cor do app atual |
| `SIDE` | `#17171A` | Barra lateral |
| `CARD` / `CARD2` | `#26262A` / `#2F2F34` | Cartões e controles |
| `LINE` | `#3A3A40` | Bordas |
| `PRI` | `#4B0082` | Botões principais, a mesma cor do app atual |
| `ACC` | `#9D4EDD` | Destaque padrão (anéis dos pots, seleção, toggles) |
| `TXT` / `TXT2` / `TXT3` | `#FFFFFF` / `#A3A3AD` / `#6E6E78` | Texto principal, secundário e terciário |
| `OK` | `#22C55E` | Deck conectado |

As cores de destaque oferecidas estão na lista `ACCENTS` do gerador.

## Gerar de novo

O script recria o arquivo do zero. **Edições feitas à mão no FigCraft são perdidas.** Para mudar algo de forma permanente, edite o script.

```bash
python3 design/gen_figcraft.py ~/Documentos/FigCraft/ejdeck-screens.json
```

```bash
flatpak run --command=figcraft-cli ai.storyteller.figcraft run ~/Documentos/FigCraft/ejdeck-screens.json --out ~/Documentos/FigCraft/EJ-DECK.figcraft --automation-read-root ~/Documentos/FigCraft --automation-write-root ~/Documentos/FigCraft
```

Exportar os PNGs:

```bash
flatpak run --command=figcraft-cli ai.storyteller.figcraft export ~/Documentos/FigCraft/EJ-DECK.figcraft -o ~/Documentos/FigCraft/png --format png
```

## Como o gerador é organizado

| Parte | Funções |
|---|---|
| Primitivas | `node`, `box` (frame com fundo, borda e filhos), `text`, `ellipse` |
| Ícones | `ICONS`: caminhos SVG numa grade 24×24, escalados por `icon()`. São desenhados à mão porque a biblioteca de ícones do FigCraft (Phosphor e Bootstrap) vem desligada |
| Componentes | `button`, `chip`, `toggle`, `sidebar`, `knob`, `pot`, `key`, `deck(model=1\|2)`, `drawer`, `toast` |
| Dados | `POTS`, `BTNS` (EJDeck), `POTS_LAURA`, `BTNS_LAURA` (LauraDeck), `BTN_ACTIONS`, `POT_ACTIONS`, `LAYERS`, `ACCENTS`, `MODELS` |
| Telas | `s_*()` devolvem os filhos de cada frame. A lista `SCREENS` define a ordem e os nomes |

Para criar uma tela nova, escreva uma função `s_nome()` e acrescente-a em `SCREENS`.

## Usar pelo Claude Code

O servidor MCP do FigCraft está configurado para este projeto (`claude mcp list` mostra `figcraft`), confinado a `~/Documentos/FigCraft`. Para o Claude editar a janela aberta e você ver ao vivo, ligue **Preferências › AI agents** no FigCraft.
