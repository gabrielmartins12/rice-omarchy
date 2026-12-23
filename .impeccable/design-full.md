---
name: Rice do Omarchy
description: Um desktop único e calmo em cinco mundos, cada um com seus papéis de parede e tons, com uma ilha que mostra o que os agentes de código estão fazendo.
colors:
  noren-island: "#141C27"
  noren-card: "#1E2A3A"
  noren-foreground: "#EDE6D6"
  noren-accent: "#D2452F"
  noren-muted: "#7D8796"
  bonde-island: "#1A1113"
  bonde-card: "#2B1A1D"
  bonde-foreground: "#F4EDE6"
  bonde-accent: "#F2B7C6"
  bonde-muted: "#9A8286"
  bonde-sakura: "#F2C6D2"
  painel-island: "#0B0C0C"
  painel-card: "#121314"
  painel-foreground: "#EDEDE6"
  painel-accent: "#F0A020"
  painel-muted: "#6B7175"
  grafite-island: "#0D0F11"
  grafite-card: "#15181B"
  grafite-foreground: "#D7DCE0"
  grafite-accent: "#7EC699"
  grafite-muted: "#5C6670"
  vidro-island: "#11111B"
  vidro-card: "#1E1E2E"
  vidro-foreground: "#CDD6F4"
  vidro-accent: "#CBA6F7"
  vidro-muted: "#6C7086"
  agent-claude: "#D97757"
  agent-codex: "#5FC49A"
  agent-opencode: "#E4E4E4"
  agent-antigravity: "#7DA7F5"
typography:
  numeral:
    fontFamily: "JetBrainsMono Nerd Font, monospace"
    fontSize: "12px"
    fontWeight: 600
    fontFeature: "tnum"
  command:
    fontFamily: "monospace"
    fontSize: "10px"
    lineHeight: 1.35
  title:
    fontSize: "13px"
    fontWeight: 600
  label:
    fontSize: "12px"
    fontWeight: 600
  secondary:
    fontSize: "11px"
    fontWeight: 400
  weather-display:
    fontFamily: "JetBrainsMono Nerd Font, monospace"
    fontSize: "26px"
    fontWeight: 600
    fontFeature: "tnum"
rounded:
  painel: "4px"
  grafite: "8px"
  noren: "10px"
  bonde: "12px"
  vidro: "14px"
  full: "9999px"
spacing:
  xs: "2px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  widget-column: "300px"
components:
  island-pill:
    backgroundColor: "{colors.noren-island}"
    textColor: "{colors.noren-foreground}"
    rounded: "{rounded.full}"
    height: "24px"
    padding: "0 12px"
  island-panel:
    backgroundColor: "{colors.noren-island}"
    textColor: "{colors.noren-foreground}"
    width: "900px"
    height: "600px"
  permission-card:
    backgroundColor: "{colors.noren-island}"
    textColor: "{colors.noren-foreground}"
    width: "420px"
  button-allow:
    backgroundColor: "{colors.noren-accent}"
    textColor: "#FFFFFF"
    rounded: "{rounded.noren}"
  button-deny:
    textColor: "{colors.noren-foreground}"
    rounded: "{rounded.noren}"
  desktop-card:
    backgroundColor: "{colors.noren-card}"
    textColor: "{colors.noren-foreground}"
    rounded: "{rounded.noren}"
    padding: "16px"
    width: "300px"
---

# Design System: Rice do Omarchy

Fonte da verdade: `rice/worlds.toml` → `rice/tools/make_themes.py` → `themes/rice-*/`. O frontmatter acima espelha esses valores; para mudar um mundo, edite `worlds.toml` e rode o gerador, nunca os arquivos gerados. Os plugins leem tudo por `Commons.Color` (`rice.*`, `popups.*`, `bar.*`) e `Style` do Omarchy; nenhum valor de mundo fica fixo no QML, salvo o sakura do bonde e as cores dos agentes.

## Overview

**Creative North Star: "Uma rua na chuva, cinco letreiros"**

Cada mundo tem seus papéis de parede (`rice/wallpapers/<mundo>/`, de 2 a 4) e uma paleta tirada deles: noren é cultura asiática (marinho e vermelhão), bonde é anime (vinho e sakura), painel é esporte (preto e âmbar), grafite é video game (grafite e verde), vidro é cultura pop (roxo e neon). Muda papel de parede, paleta, fonte de rótulo, raio e um único gesto próprio, mas a estrutura é a mesma. Tudo é escuro, quase opaco e calmo: texto legível depois de horas de código vale mais que efeito, e cor e movimento só aparecem quando carregam informação.

Um só material: a ilha (pílula na barra), o painel que ela abre e o cartão de permissão são o mesmo objeto na cor `island` do mundo, com fio de cabelo em vez de moldura colorida. Os widgets da área de trabalho usam o `card`, um tom acima. A barra usa o `background`.

**Key Characteristics:**
- Escuro, opaco, sem sombra; profundidade por tom e por fio de 1 px.
- Destaque raro: ação principal, item atual e foco.
- Mono para números e comandos; fonte do mundo para rótulos.
- Avatares de agente dizem quem pela forma e cor, e o que pelos olhos.
- Todo movimento passa por `Style.duration()` e some com `reduceMotion`.

## Colors

Cinco paletas escuras de Omarchy (`colors.toml` completo por mundo); o sistema só usa um punhado de papéis delas.

### Primary
- **Destaque do mundo** (`<mundo>-accent`): botão Permitir, dia de hoje no calendário, tarefa marcada, anel do avatar "esperando você", contorno de foco na visão geral, ícone do clima e o link "Uso e limites". Nunca em superfície grande.

### Neutral
- **Ilha** (`<mundo>-island`, o `darker_background`): pílula, painel da ilha, cartão de permissão, scrim da visão geral (0,88) e o escurecimento da barra durante um pedido (0,62).
- **Cartão** (`<mundo>-card`, o `background`): widgets da área de trabalho, com `card-alpha`; também a barra e as etiquetas da visão geral.
- **Tinta** (`<mundo>-foreground`): todo texto. Hierarquia por opacidade, não por cor nova.
- **Fio** (tinta a 0,08 nos cartões, 0,14 nos popups, 0,25 na pílula aberta, 0,22 nos cartões do painel).
- **Preenchimento sutil** (tinta a 0,07 no bloco de comando, 0,08 na capa vazia, 0,10 no hover das setas).

### Tertiary
- **Semáforo** (`rice.close/minimize/zoom` = `red`, `yellow`, `green` do mundo): só nas três bolinhas da barra.
- **Agentes** (`agent-*`, `Model.js LOOKS`): cor fixa por agente, igual em todos os mundos, para reconhecer de canto de olho.
- **Vermelho de alerta** (`bar.active` = `red`): gravação, avisos, atualizações do Omarchy.

### Named Rules
**A Regra do Material Único.** Pílula, painel e cartão de permissão são `rice.island` com fio de 1 px a 0,14 da tinta (`shell.popups.toml`). Um painel novo da ilha herda isso; não ganha cor própria nem moldura no destaque.

**A Regra do Destaque Raro.** Por superfície, o destaque marca uma coisa: a ação principal, o item atual ou o foco. Botão secundário é contorno, não destaque.

### Tabela por mundo

| Mundo | Tema | Gesto (`signature`) | Fonte de rótulo (`ui-font`) | Raio | Ilha | Cartão · alpha | Destaque | Barra alpha | Popups alpha | Borda ativa da janela |
|---|---|---|---|---|---|---|---|---|---|---|
| Noren e Hanko | `rice-noren` | `seal` | Noto Sans CJK JP | 10 | `#141C27` | `#1E2A3A` · 0,93 | `#D2452F` | 1,0 | 1,0 | `EDE6D6` a 35% |
| O bonde | `rice-bonde` | `sign` | Adwaita Sans | 12 | `#1A1113` | `#2B1A1D` · 0,93 | `#F2B7C6` | 1,0 | 1,0 | `F2B7C6` a 45% |
| Painel de embarque | `rice-painel` | `flap` | JetBrainsMono Nerd Font | 4 | `#0B0C0C` | `#121314` · 0,95 | `#F0A020` | 1,0 | 1,0 | `F0A020` a 50% |
| Console grafite | `rice-grafite` | `console` | JetBrainsMono Nerd Font | 8 | `#0D0F11` | `#15181B` · 0,95 | `#7EC699` | 1,0 | 1,0 | `7EC699` a 50% |
| Vidro | `rice-vidro` | `glass` | Adwaita Sans | 14 | `#11111B` | `#1E1E2E` · 0,78 | `#CBA6F7` | 0,72 | 0,86 | `CBA6F7` a 50% |

Terminais ficam em `0.97 0.95` em todos. Só o vidro liga blur (tamanho 8, 3 passes, brilho 0,6, `ignore_alpha` 0,3) e só nas camadas translúcidas: barra, menu, notificações, OSD, painel de teclado e `rice-desktop`.

**Gestos implementados:** `seal`: Permitir é uma pílula redonda vermelha. `sign`: faixa sakura de 3 px no topo de cada cartão de widget (recuada pelo raio). `flap`: fio dos cartões mais duro (0,22). `glass`: translucidez + blur acima.
**Não implementado (do spec):** noren "ilha pende da barra como cortina"; bonde "faixa sakura sob a barra" e "ilha como placa de destino"; painel "palavra de status vira em plaquetas"; grafite não tem gesto próprio (Negar em contorno vale para todos); vidro "barra flutuante descolada da borda".

## Typography

**Números e comandos:** `Style.font.family` (a fonte mono do Omarchy, hoje JetBrainsMono Nerd Font); comandos de agente em `monospace`.
**Rótulos:** `rice.ui-font` do mundo (tabela acima).

**Character:** a mono dá o tom de terminal e alinha números; a fonte do mundo dá a voz do letreiro. Em painel e grafite as duas coincidem, e o mundo inteiro vira mono.

### Hierarchy
Tamanhos são tokens do `Style` do Omarchy (escalam com a fonte do sistema); os px abaixo são os valores padrão.
- **Display do clima** (600, 26 px, `tnum`): só a temperatura atual.
- **Title** (600, `subtitle` 13 px, fonte do mundo): cabeçalho de widget (mês, "Tarefas").
- **Label** (600, `body` 12 px, fonte do mundo): nome do agente · projeto, nomes em listas.
- **Numeral** (600, `body` 12 px, mono, `tnum`): hora na pílula, dias do calendário.
- **Secondary** (400, `bodySmall` 11 px, opacidade 0,78): ferramenta, cidade, máx/mín, contador da fila, estado do agente.
- **Command** (400, `caption` 10 px, `monospace`, entrelinha 1,35): comando inteiro no cartão de permissão.

### Named Rules
**A Regra do Piso de 0,78.** Texto secundário nunca fica abaixo de opacidade 0,78 em `bodySmall`. Menos que isso só para o que não é para ler: dias fora do mês (0,3), tarefa feita (0,45).

**A Regra da Mono Numérica.** Todo número que muda (hora, dia, temperatura, contador) usa mono com `font.features: { "tnum": 1 }`.

**A Regra do Texto Cru.** Todo texto vindo de agente, comando ou dado externo usa `textFormat: Text.PlainText`. Sempre. Rich text de um agente é uma porta aberta.

## Layout

- **Barra:** 30 px. Esquerda: menu e áreas de trabalho. Centro: a ilha, o único lugar de Wi-Fi, som, clima, atualização e afins. Direita: só os controles de janela (3 bolinhas de 12 px, espaço 8), que somem na barra vertical.
- **Pílula:** altura = barra − 6 (24 px), largura = conteúdo + 24, espaço interno 10. Até 4 avatares, depois "+N".
- **Painel da ilha:** 900 × 600 px (encolhe em tela pequena). Lista lateral de 210 px à esquerda; a página fica a 22 px dela, rola sozinha e tem blocos com espaço 14.
- **Cartão de permissão:** 420 px, centrado na barra da tela em foco (nunca em duas telas), espaço 12.
- **Widgets:** só no monitor principal, camada `Bottom`, coluna de 300 px à esquerda, margem e espaço = `Style.gapsOut`. Ordem fixa: calendário, clima, tarefas. Cartão com 16 de recuo e 10 entre filhos.
- **Visão geral:** tela cheia na tela do cursor, scrim da ilha a 0,88.

## Elevation & Depth

Plano. Não há sombra em lugar nenhum. A profundidade vem de três tons (barra/cartão = `background`, ilha = `darker_background`, janela) e do fio de 1 px. A única exceção de "camada" é o escurecimento da barra (ilha a 0,62) enquanto um agente espera resposta: o resto da barra recua para o cartão ficar sozinho.

**A Regra do Vidro Só Onde é Vidro.** Blur só no mundo vidro e só atrás do que é translúcido. Janelas ficam quase opacas em todos os mundos.

## Shapes

- **Raio do mundo** (`rice.radius` = `decoration.rounding` do Hyprland = `Style.cornerRadius`): janelas, cartões, bloco de comando, botões. Um raio por mundo, de 4 (painel) a 14 (vidro).
- **Pílula completa:** a ilha, as etiquetas da visão geral e o Permitir no noren.
- **Círculos:** bolinhas do semáforo (12), dia de hoje e setas do calendário (26), caixa de tarefa (16).
- **Contorno de foco da visão geral:** 2 px no destaque, raio do mundo + 3.
- **Fio:** sempre 1 px; nada de bordas grossas.

## Components

### Ilha (pílula)
Objeto calmo: hora em mono, avatares, um sinal de mídia.
- **Forma:** pílula, cor `rice.island`; ganha fio de 1 px (tinta 0,25) só quando aberta.
- **Clique:** abre o painel. **Clique do meio:** play/pause.
- **Largura:** anima em 180 ms com `Style.easeOut`.
- **Hover em avatar:** dica `Agente · projeto · ação · tempo` (ação cortada em 80 caracteres).

### Avatar de agente
Identidade pela forma e cor; estado pelos olhos.
- **Formas (`LOOKS`):** Claude quadrado (raio 0,3), Codex círculo, OpenCode bloco (raio 0,14), Antigravity cápsula (1,4× de largura). Agente desconhecido: círculo em `muted`.
- **Olhos:** dois pontos na cor da ilha, 16% do tamanho.
- **Estados:** parado pisca a cada 3,6 s; pensando os olhos vagueiam; trabalhando olhos altos (1,7×) com balanço de 1 px; esperando olha para baixo com anel de 1,5 px no destaque; travado olhos em linha e corpo a 0,45; concluído `^ ^`.
- **Sem animação:** só a forma dos olhos muda (pensando fica deslocado para cima e para o lado).

### Painel da ilha
- **Lista lateral:** Agora | Bots, Agentes, Mídia | Wi-Fi, VPN, Bluetooth, Som, Tela, Energia | Avisos, Clima e hora, LocalSend, Sistema, com um separador entre grupos. Linha de 34 px: ícone 16, nome em `body` (seminegrito na atual), valor curto à direita em `bodySmall` a 0,78 com números tabulares (até 78 px). Fundo da atual: tinta 0,12; passar o mouse: 0,06. Tab/Shift+Tab troca de página, Esc fecha; clicar na pílula fechada abre a Agora.
- **VPN:** cabeçalho com "Escolher arquivo" e "Colar"; caixa "Suas VPNs" com uma linha por VPN (cadeado, nome, tipo, "Ajustar" e o switch, que só muda quando o NetworkManager confirma); "Ajustar" troca a caixa pelos campos da VPN (`SettingRow` + campo de texto, Enter grava; segredo é campo de senha que só diz "guardada"), "Ligar sozinha", "Editar como texto" e "Esquecer" (confirmação). Caixa "Tailscale" mostra o passo que falta, com o comando copiável, ou o switch, o nó de saída e os aparelhos.
- **Página:** título em `heading` seminegrito; blocos (`Box`) com linha fina de tinta 0,14, raio do mundo, recuo 14/12, título em `title`. Linhas de ajuste: rótulo de 110 px à esquerda, controle à direita, altura mínima 38.
- **Tipos:** `heading` × 1,25 (20) para títulos de página, `title` 14 para blocos, `body` 12 para texto, `bodySmall` 11 para valores e explicações a 0,78. Peso só 600.
- **Destaque:** só na ação principal de cada página (Conectar, Atualizar, Tocar/Pausar, Ver pedido) e no ponto de bot esperando na lista. O resto é botão com borda.
- **Agora:** data por extenso e clima (só se a página Clima já buscou); mídia com capa de 84 px; quatro ladrilhos de 52 px em 2 × 2 (o corpo abre a página, o interruptor só liga e desliga); volume e brilho; rostos dos bots de 34 px com o pedido em espera.
- **Bots (chat):** lista à esquerda (Todos + cada bot, 52 px, rosto de 34, última fala em `caption`), conversa à direita. Bot fala em bloco: rosto de 28, nome na cor do bot em `bodySmall` seminegrito, hora em `caption`, texto em `body` com entrelinha 1,25 dentro de uma caixa acesa na cor do bot (fundo 0,12, borda 0,6, brilho de 32 px); falas seguidas do mesmo bot não repetem rosto nem nome. Você fala em caixa à direita, acesa igual à dos bots mas no destaque do mundo (raio do mundo × 1,4). Campo de mensagem, aviso de decisão e ícone do "Todos" (três rostos da equipe juntos) usam o raio do mundo, nunca pílula; o botão de enviar fica com a mesma folga em cima, embaixo e à direita. Falha em superfície `urgent` 0,12. Fala nova entra subindo 10 px em 280 ms. Bot ocupado: linha no fim da conversa com o rosto animado no estado dele, o que faz com um brilho passando sobre o texto (1,6 s) e os segundos contando; nunca três pontinhos nem spinner. Com movimento reduzido, tudo parado e o texto a 0,78.
- **Campo do chat (como o do Claude):** caixa no raio do mundo com cartões de arquivo em cima (imagem em miniatura de 64, outro arquivo com ícone e nome), texto que cresce até 120 px (Enter envia, Shift+Enter quebra a linha) e barra embaixo: clipe, modo (só o ícone: olho, lápis, raio), modelo (ícone de chip e nome legível, "Opus 5.5") e esforço (só as barras de nível), cada um numa caixinha de 26 px no raio do mundo, tinta 0,07 (0,12 no hover), seta para baixo; o menu abre para cima, alinhado dentro do campo, com ícone, nome em `body` e uma linha em `caption` dizendo o que a opção faz, microfone e enviar, que vira parar enquanto o bot trabalha. Esc no campo para o bot; Ctrl+V e arrastar anexam. Rolou para cima: a conversa fica parada e aparece o botão de ir para a última mensagem.
- **Agentes:** só o consumo das LLMs ligadas aos bots (limites, tokens de hoje, quando volta).
- **Mídia:** capa de 160 px (tinta 0,07 sem capa), título em `heading`, barra de progresso clicável quando o player deixa.
- **Ações sem volta** (esquecer rede ou aparelho, sair, reiniciar, desligar) pedem confirmação num `ConfirmDialog` dentro do painel.

- **Força da tinta (`Tokens.js`):** texto secundário 0,78 · desabilitado 0,4 · divisor entre linhas 0,09 · contorno de bloco 0,14 · trilho 0,16 · fundo quieto 0,07 · hover 0,06 · escolhido 0,12. Nenhuma página escolhe outro número para esses papéis.
- **Peças compartilhadas:** `Box` (bloco), `PageHeader`, `SettingRow` (rótulo 110 + controle), `SwitchRow` (nome, explicação, interruptor), `Hairline` (divisor), `Note` (vazio/erro, `bodySmall`), `AccentButton` (a ação principal), `IconButton` (contornado com ícone), `Ghost` (quieto com rótulo), `GhostIcon` (só ícone, 32 px, com dica e nome acessível), `Radio`, `Icon` (16 px), `ListRow` (ícone, título, nota, segunda linha, valor, ações), `Level` (slider com número), `Meter` (progresso clicável), `Cover` (capa), `Switch` (interruptor com teclado), `FocusRing` e `Page` (base de toda página). Uma página nova usa essas peças antes de desenhar a sua.
- **Teclado:** Tab troca de página; ↓/↑ (ou j/k) andam pelos controles da página, com anel na cor de destaque; Enter/Espaço aciona, ←/→ ajusta um slider; Esc devolve as teclas ao painel e, de novo, fecha. Com um controle em foco, Tab anda pelos controles.
- **Erros:** aparecem logo abaixo do título da página, na cor urgente, e a página rola até eles.

### Cartão de permissão
Um agente pede antes de agir; só duas respostas.
- **Cabeçalho:** avatar em estado "esperando" (24) + `Agente · projeto` (rótulo) + ferramenta (secundário) + contador `1 de N` se houver fila.
- **Comando:** bloco no raio do mundo, tinta a 0,07, mono `caption`, quebra em qualquer ponto, até 6 linhas e depois rolagem com uma barrinha de 3 px.
- **Botões:** Negar à esquerda, em contorno, fonte do mundo. Permitir à direita, preenchido no destaque, hover clareia 12%; tinta da ilha sobre destaques claros, branco sobre escuros. Afastados nas pontas. Nunca "sempre permitir".
- **Teclado:** não captura o teclado; responde-se com o ponteiro.

### Cartão de widget (`Card.qml`)
- **Fundo:** `rice.card` com `card-alpha`; raio do mundo; fio de 1 px (0,08; 0,22 no painel); recuo 16.
- **Calendário:** cabeçalho do mês em título, setas em círculos de 26 com hover a 0,10, dias em mono `tnum`, hoje num círculo de destaque com texto em `background`.
- **Clima:** ícone do Omarchy no destaque (30 px), temperatura em display, cidade e máx/mín em secundário.
- **Tarefas:** caixa circular de 16 (contorno tinta 0,5; feita = destaque), texto riscado a 0,45 quando feita, apagar aparece no hover, campo "Nova tarefa" no fim. Teclado só ao clicar no campo.

### Controles de janela
- Três bolinhas de 12 px nas cores `rice.close/minimize/zoom`; os sinais × − + (preto a 0,6) aparecem juntos no hover do grupo. Fechar, minimizar, maximizar.

### Visão geral
- Scrim da ilha a 0,88 com fade de 180 ms; miniaturas entram com fade e escala em 180 ms; janela sob o cursor ganha contorno de 2 px no destaque; etiqueta de app numa pílula em `rice.card`.

### Movimento
- **Hyprland** (`~/.config/hypr/looknfeel.lua`): janelas entram por mola sem quique (massa 1, rigidez 320, amortecimento 34, popin 85%); fecham rápido em `bezier(0.4,0,1,1)`, velocidade 1,8; camadas entram em `bezier(0.32,0.72,0,1)` popin 95%; áreas deslizam de lado, a especial na vertical.
- **QML:** curva `Style.easeOut` `[0.23,1,0.32,1]`; 180 ms para tamanho e entrada, 160 ms para o escurecimento da barra. Tudo via `Style.duration(ms)`, que vira 0 com `omarchy toggle animations`.

## Do's and Don'ts

### Do:
- **Do** mudar mundos só em `rice/worlds.toml` e regenerar com `make_themes.py`.
- **Do** ler cor, raio, fonte e alpha de `Commons.Color.pick("rice.<chave>", fallback)`.
- **Do** usar a cor `rice.island` com fio de 1 px para qualquer superfície nova que saia da ilha.
- **Do** manter texto secundário em `bodySmall` a 0,78 ou mais.
- **Do** pôr números em mono com `tnum` e rótulos na `rice.ui-font`.
- **Do** usar `Text.PlainText` em todo texto de agente ou externo.
- **Do** passar toda duração por `Style.duration()` e garantir que o estado se leia sem animação.
- **Do** mostrar estado de agente nos olhos do avatar e deixar o detalhe para o hover.

### Don't:
- **Don't** usar o destaque como fundo de superfície ou para mais de uma coisa por superfície.
- **Don't** pôr sombra, nem moldura colorida em painel ou cartão.
- **Don't** ligar blur fora do mundo vidro, nem baixar terminais abaixo de 0,95.
- **Don't** adicionar "sempre permitir" ou juntar Permitir e Negar.
- **Don't** usar três pontinhos, spinner ou texto fixo para estado de agente.
- **Don't** fixar hex de mundo no QML; o sakura do bonde e as cores dos agentes são as únicas exceções.
- **Don't** editar os arquivos em `themes/rice-*/` à mão; são gerados.
