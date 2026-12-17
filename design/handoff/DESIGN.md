# EJ//DECK: especificação de design do app

> **Nota sobre os nomes:** o EJDeck é a placa `4P9B` (4 pots, 9 botões) e o LauraDeck a `6P6B`. Os textos dentro das imagens e do PDF ainda têm os nomes trocados (a página 1 diz "EJDeck" e desenha a de 6 pots); vale a tabela abaixo.
>
> **Nota (2026-12-17):** as telas em PNG/PDF ainda mostram as camadas antigas (Volume/Edição × Shift). Os textos deste documento já seguem o modelo novo de 4 camadas pelo MODE.
>
> **Para quem vai implementar:** este documento e o `EJ-DECK-telas.pdf` (8 páginas, uma por tela) são a fonte de verdade do visual. Siga as medidas, as cores e os textos daqui. Onde algo não estiver descrito, siga a imagem. Em caso de conflito entre os dois, este documento vale.

## 1. Contexto

O EJ//DECK é um deck físico (Arduino Nano) com potenciômetros, botões, MODE, SHIFT e 3 LEDs, ligado por USB. O app do PC (Windows e Linux) recebe o estado pela serial e executa ações:
- pots: volume por programa ou funções de editor;
- botões: atalhos, abrir programas, digitar texto.

Existem dois modelos de hardware. A tela principal desenha o deck conectado:

| Modelo | Nome | ID serial | Pots | Botões de macro | Layout físico na tela |
|---|---|---|---|---|---|
| 1 | LauraDeck | `6P6B` | 6 | 6 | Uma fileira de 6 pots em cima e 6 botões embaixo (página 1) |
| 2 | EJDeck | `4P9B` | 4 | 9 | Grade 3×3 de botões à esquerda e pots 2×2 à direita (página 7) |

Os dois modelos têm MODE, SHIFT e 3 LEDs (1, 2, SHIFT).

## 2. Conceitos (use estes nomes na interface)

| Termo | Definição |
|---|---|
| **Perfil** | Configuração salva com nome (ex.: "Streaming"). Só um fica ativo por vez. |
| **Camada** | Cada perfil tem exatamente 4: **Camada 1** a **Camada 4**. A camada ativa vem do hardware: MODE avança uma, SHIFT + MODE volta uma, e os LEDs 1 e 2 mostram a camada em binário (1 = ○○, 2 = ●○, 3 = ○●, 4 = ●●). SHIFT segurado trava os pots. |
| **Ação** | O que um botão ou pot faz. Tem nome, ícone e tipo. Há ações prontas e ações criadas pelo usuário. |
| **Pop-up** | Notificação opcional, ligada por botão ou pot. Aparece quando a ação é usada. Só aparece se "Permitir notificações" estiver ligado em Configurações. |

### Modelo de dados sugerido

```jsonc
{
  "config": {
    "tema": "escuro",            // escuro | claro | sistema
    "destaque": "#9D4EDD",       // uma das cores prontas ou qualquer hex
    "iniciarComPC": true,
    "fecharParaBandeja": true,
    "permitirNotificacoes": true,
    "perfilAtivo": "Streaming"
  },
  "acoes": [                     // prontas + criadas pelo usuário
    { "id": "mutar-mic", "nome": "Mutar mic", "icone": "mic-off", "tipo": "atalho", "valor": "ctrl+shift+m", "alvo": "botao" },
    { "id": "abrir-obs", "nome": "Abrir OBS", "icone": "camera", "tipo": "programa", "valor": "C:\\...\\obs64.exe", "alvo": "botao" },
    { "id": "vol-mic", "nome": "Microfone", "icone": "mic", "tipo": "volume", "valor": "mic", "alvo": "pot" }
  ],
  "perfis": {
    "Streaming": {
      "editado": "2026-12-17",
      "modelo": "6P6B",           // cada perfil pertence a um modelo de deck
      "camadas": [                // sempre 4; uma posição por pot e por botão (null = livre)
        { "pots": [{ "acao": "vol-mic", "popup": true }, null], "botoes": [{ "acao": "mutar-mic", "popup": true }, null] },
        { "pots": [], "botoes": [] },
        { "pots": [], "botoes": [] },
        { "pots": [], "botoes": [] }
      ]
    }
  }
}
```

Tipos de ação:
- botões: `atalho`, `programa`, `texto`;
- pots: `volume` (geral, microfone, programa ou app em foco) e `editor` (um atalho para cada sentido de giro).

O `popup` fica no vínculo (botão ou pot dentro da camada). O switch "Mostrar pop-up" na criação de uma ação só define o valor inicial dos novos vínculos.

## 3. Tokens visuais

### Cores (tema escuro, o padrão)

| Token | Hex | Uso |
|---|---|---|
| `bg` | `#1E1E1E` | Fundo da janela |
| `side` | `#17171A` | Barra lateral |
| `card` | `#26262A` | Cartões, campos |
| `card2` | `#2F2F34` | Chips, botões secundários, ícones em caixa |
| `line` | `#3A3A40` | Bordas de 1 px, divisores |
| `primary` | `#4B0082` | Fundo dos botões principais (Salvar, Novo perfil, Criar ação) e da marca "EJ" |
| `accent` | `#9D4EDD` | **Cor de destaque, configurável.** Anéis dos pots, seleção, toggles ligados, ícones ativos, bordas de item selecionado |
| `accentSoft` | `#2A1840` | Fundo de itens selecionados (camada ativa, card de ação marcado, perfil ativo) |
| `text` | `#FFFFFF` | Texto principal |
| `text2` | `#A3A3AD` | Texto secundário, ícones inativos |
| `text3` | `#6E6E78` | Rótulos de seção (PERFIL, CAMADAS, AÇÕES), texto terciário |
| `ok` | `#22C55E` | LED "conectado", badge "Ativo" (fundo `#13351F`) |
| `scrim` | `#000000` com 55% de opacidade | Escurece o fundo atrás de gavetas e modais |

**Ao trocar a cor de destaque:** `accent` recebe a cor escolhida e `accentSoft` vira essa cor a ~15% sobre `bg`. `primary` não muda.

**Cores prontas de destaque**, na ordem: Roxo `#9D4EDD` (padrão), Azul `#3B82F6`, Ciano `#06B6D4`, Verde `#22C55E`, Âmbar `#F59E0B`, Laranja `#F97316`, Rosa `#EC4899`, Vermelho `#EF4444`. Também há uma cor personalizada em hex.

**Tema claro:** não está desenhado. Inverta a escala de superfícies (`bg` `#F5F5F7`, `card` `#FFFFFF`, `line` `#DADAE2`, `text` `#1E1E1E`) e mantenha `accent`.

### Tipografia

Fonte sans-serif do sistema (Segoe UI no Windows; Inter se for possível embutir).

| Uso | Tamanho | Peso |
|---|---|---|
| Título da tela | 24 | 700 |
| Título de gaveta ou modal | 20 | 700 |
| Título de cartão | 15–16 | 700 |
| Texto de item, botão | 13–14 | 600 |
| Texto secundário | 12–13 | 400 |
| Rótulo de seção (MAIÚSCULO) | 11 | 700, cor `text3` |
| Marca "EJ//DECK" | 17 | 800 |

### Forma e espaçamento

- **Raios:** janela 0; cartões grandes 14; cards de ação, campos e itens de lista 10; botões 8; chips e toggles totalmente arredondados; corpo do deck 26; botões físicos do deck 16.
- **Bordas:** 1 px `line`. O item selecionado tem borda de 2 px `accent`.
- **Espaçamento:** grade de 4 px. Margem do conteúdo 30 px, a partir de x=250 (a lateral tem 220). Espaço entre cartões de 12 a 16. Padding interno dos cartões 20.
- **Sombras:** só em sobreposições. Gaveta: sombra preta a 50%, raio 40, deslocada −8 px no eixo x. Modal e pop-up: preta a 60%, raio 24–48, deslocada 8–16 px no eixo y.
- **Ícones:** traço (outline) de 1,75 px, pontas arredondadas, grade 24. O conjunto Phosphor (regular) ou Lucide serve como equivalente. Tamanhos: 20 na navegação, 26 a 28 nos cards e botões do deck, 14 a 18 inline.

## 4. Estrutura da janela

A janela tem 1080 × 680 e se divide em duas colunas.

```
┌──────────┬───────────────────────────────────────────────┐
│ Lateral  │ Conteúdo da tela                              │
│ 220 px   │ x=250 … 1050                                  │
└──────────┴───────────────────────────────────────────────┘
```

### Lateral (igual em todas as telas)

Ordem de cima para baixo:

1. **Logo:** quadrado de 36×36, raio 9, cor `primary`, com "EJ" em branco (14/800). Ao lado, "EJ//DECK" (17/800).
2. **PERFIL:** seletor de 180×44, com ícone de pasta em `accent`, o nome do perfil ativo e uma seta. Ao clicar, abre a lista de perfis.
3. **CAMADAS:** 4 linhas de 196×44, cada uma com ícone, nome e dica em 10/600 com os LEDs da camada (ex.: "LEDs ●○"). A camada ativa tem fundo `accentSoft` e ícone e dica em `accent`. A camada ativa acompanha o hardware em tempo real, e clicar numa camada mostra a configuração dela sem mudar o deck.
4. **Navegação:** Deck, Perfis, Ações, Configurações. Itens de 38 de altura, e o ativo tem fundo `card`.
5. **Status, no rodapé:** cartão com LED verde, "<Nome do modelo> conectado" e "Modelo N · firmware vX · COMx". Sem deck conectado, o LED fica cinza e o texto diz "Nenhum deck conectado".

## 5. Telas (a página do PDF está entre parênteses)

### 5.1 Deck (p. 1 = EJDeck, p. 7 = LauraDeck)

- **Cabeçalho:** "Camada <nome>" (24/700) e o subtítulo "Clique num pot ou botão para escolher a ação. MODE avança a camada, SHIFT + MODE volta, e SHIFT segurado trava os pots.". À direita, o botão secundário "Calibrar" com ícone de dial.
- **Corpo do deck:** cartão de 780×470 em x=250 e y=120, com gradiente vertical de `#2C2C32` para `#1F1F24`, borda de 1,5 px `#3A3A42`, raio 26 e 4 parafusos decorativos nos cantos. "EJ//DECK" aparece gravado no canto superior esquerdo (13/800, `text3`).
- **LEDs**, no canto superior direito: VOL, EDIT e SHIFT. Aceso = ponto `accent` com halo a 25%. Apagado = `#3E3E46`. Refletem o estado real.
- **Pot:**
  - anel de 76 px com trilho `#141417` de 270°, começando em 135°, e espessura de 16% do raio;
  - arco de valor em `accent`;
  - corpo de 54 px com gradiente `#4A4A54`→`#26262C`;
  - ponto indicador branco na posição do valor;
  - embaixo: ícone e nome da ação (12/600) e a porcentagem (11, `text3`);
  - o valor se move ao vivo quando o pot gira.
- **Botão:** 88×88 no EJDeck e 72×72 no LauraDeck, com borda `#45454E`, tampa interna `#2A2A30` e o ícone da ação no centro. Embaixo, o nome da ação. Quando o botão físico é apertado, ele fica aceso (borda e ícone em `accent`) enquanto estiver pressionado.
- **MODE e SHIFT:** pílulas de 128×40 no canto inferior direito. À esquerda, o resumo "<Modelo> · N pots · N botões · MODE · SHIFT".
- **Ao clicar** num pot ou botão, ele fica selecionado (anel ou borda de 2 px `accent`) e abre a gaveta de ação (5.4).

### 5.2 Perfis (p. 2)

- **Cabeçalho:** "Perfis" e o subtítulo "Cada perfil guarda 4 camadas, trocadas pelo MODE do deck.". À direita, o botão principal "+ Novo perfil".
- **Grade de cartões:** 2 colunas, cartões de 390×186.
- **Conteúdo do cartão:**
  - ícone de pasta em caixa de 44;
  - nome (16/700);
  - "Editado <quando>";
  - 4 chips de camada;
  - no rodapé, ícones de Renomear, Duplicar e Excluir.
- **Perfil ativo:** fundo `accentSoft`, borda `accent` e badge "Ativo" verde. Os outros perfis mostram o botão "Usar".
- **Renomear:** o nome vira um campo com borda `accent` e os botões Cancelar e Salvar.
- **Excluir:** pede confirmação. O perfil ativo não pode ser excluído.

### 5.3 Configurações (p. 3)

Três cartões empilhados com largura de 800.

1. **Aparência**
   - **Tema:** 3 cartões de prévia de 184×72 (Escuro, Claro, Sistema). O selecionado tem borda de 2 px `accent`.
   - **Cor de destaque:** 8 círculos de 30 px. O selecionado tem anel branco de 2 px e um ✓. Depois deles vem um círculo "+" tracejado (cor personalizada).
   - **Personalizada:** à direita, um campo hex com amostra e o botão "Aplicar".
   - A cor é aplicada ao vivo na janela inteira.
2. **Sistema:** 3 linhas, cada uma com ícone em caixa, título, descrição e um toggle de 40×22.
   - **Iniciar com o PC:** "Abre o EJ//DECK quando você entra no Windows".
   - **Fechar para a bandeja:** "O X esconde a janela e o deck continua funcionando".
   - **Permitir notificações:** "Liga os pop-ups das ações marcadas com notificação".
3. **Dispositivo:** modelo, firmware e porta, com os botões "Calibrar pots" e "Gravar firmware".

### 5.4 Gaveta de ação: botão (p. 4 e 8) e pot (p. 5)

A gaveta entra pela direita com largura de 400, fundo `#202024` e altura total. O resto da janela fica atrás do `scrim`.

- **Cabeçalho:** "Botão N" ou "Pot N" (20/700), um chip com a camada atual e o botão fechar (×).
- **Busca:** campo "Buscar ação…".
- **Abas (só nos pots):** Volume, Edição, Sistema. Filtram a grade.
- **AÇÕES:** grade de 3 colunas com cards de 112×84 (ícone de 26 e nome 11/600 centralizados).
  - O card selecionado tem fundo `accentSoft`, borda de 2 px `accent` e um ✓ em círculo no canto.
  - O último card é sempre **"+ Nova ação"**, com borda tracejada `accent`, e abre 5.5.
- **Pop-up:** cartão com ícone de sino, título e descrição, e um toggle à direita.
  - Botão: "Mostrar pop-up ao usar", com a descrição "Aparece no canto da tela a cada clique".
  - Pot: "Mostrar pop-up ao girar", com a descrição "Mostra o valor enquanto o pot se move".
- **Rodapé:** Cancelar (secundário) e Salvar (principal).

**Pop-up da ação**, a notificação de verdade fora da janela, no canto inferior direito da tela:
- cartão de 280×72 (76 com barra), fundo `#2A2A30`, raio 14 e sombra;
- ícone em caixa `accentSoft`, nome da ação (14/700) e "Botão N · Camada X";
- nos pots, uma barra de valor (180×6, `accent`) com a porcentagem no subtítulo;
- some sozinho depois de ~1,5 s. No pot, ele se renova enquanto o pot gira.

### 5.5 Nova ação (p. 6)

Modal de 520×560, centralizado, com fundo `#202024` e raio 16.

- **Nome:** campo de texto.
- **Ícone:** fileira de ícones de 32×32 para escolher. O escolhido tem fundo `accentSoft` e borda `accent`.
- **O que faz:** chips exclusivos "Atalho de teclado", "Abrir programa" e "Digitar texto". O campo seguinte muda conforme o tipo:
  - Atalho: campo que grava a combinação de teclas;
  - Programa: caminho do executável e o botão "Procurar";
  - Texto: área de texto.
- **Pop-up:** "Mostrar pop-up ao usar", desligado por padrão.
- **Rodapé:** Cancelar e "Criar ação". A ação criada já fica selecionada na gaveta.

## 6. Estados e comportamento

- **Sem deck conectado:** o deck desenhado fica a 40% de opacidade com um aviso "Conecte o EJ//DECK" no centro. O app continua permitindo editar os perfis.
- **Modelo:** o layout do deck vem do ID serial (`4P9B` = LauraDeck, `6P6B` = EJDeck). O app não pergunta o modelo ao usuário.
- **Salvar:** as mudanças na gaveta só valem depois de "Salvar". Perfis e configurações são gravados em JSON.
- **Bandeja:** o menu da bandeja tem Abrir, Perfis (lista com o ativo marcado) e Sair.
- **Animações:** curtas (150–200 ms, ease-out) na gaveta, no modal e na seleção. Os pots se movem sem animação extra, seguindo o valor real.

## 7. Arquivos deste pacote

| Arquivo | O que é |
|---|---|
| `DESIGN.md` | Esta especificação |
| `EJ-DECK-telas.pdf` | As 8 telas, uma por página |
| `telas/*.png` | As mesmas telas em PNG 2× (2160×1360) |
| `EJ-DECK.figcraft` | Arquivo-fonte do FigCraft, para quem for abrir no editor |
