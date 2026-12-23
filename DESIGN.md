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

<!-- impeccable:design-map -->
Name: Rice do Omarchy
Colors: noren-island #141C27, noren-card #1E2A3A, noren-foreground #EDE6D6, noren-accent #D2452F, noren-muted #7D8796, bonde-island #1A1113, bonde-card #2B1A1D, bonde-foreground #F4EDE6, bonde-accent #F2B7C6, bonde-muted #9A8286 (+20 more in the frontmatter)
Fonts: JetBrainsMono Nerd Font (numeral, weather-display); monospace (command)
Spacing: xs 2px, sm 8px, md 12px, lg 16px, widget-column 300px
Radius: painel 4px, grafite 8px, noren 10px, bonde 12px, vidro 14px, full 9999px
North Star: "Uma rua na chuva, cinco letreiros"
Don't:
- Don't usar o destaque como fundo de superfície ou para mais de uma coisa por superfície.
- Don't pôr sombra, nem moldura colorida em painel ou cartão.
- Don't ligar blur fora do mundo vidro, nem baixar terminais abaixo de 0,95.
- Don't adicionar "sempre permitir" ou juntar Permitir e Negar.
- Don't usar três pontinhos, spinner ou texto fixo para estado de agente.
- Don't fixar hex de mundo no QML; o sakura do bonde e as cores dos agentes são as únicas exceções.
- Don't editar os arquivos em `themes/rice-*/` à mão; são gerados.
Do:
- Do mudar mundos só em `rice/worlds.toml` e regenerar com `make_themes.py`.
- Do ler cor, raio, fonte e alpha de `Commons.Color.pick("rice.<chave>", fallback)`.
- Do usar a cor `rice.island` com fio de 1 px para qualquer superfície nova que saia da ilha.
- Do manter texto secundário em `bodySmall` a 0,78 ou mais.
- Do pôr números em mono com `tnum` e rótulos na `rice.ui-font`.
- Do usar `Text.PlainText` em todo texto de agente ou externo.
- Do passar toda duração por `Style.duration()` e garantir que o estado se leia sem animação.
- Do mostrar estado de agente nos olhos do avatar e deixar o detalhe para o hover.
Map: rice/worlds.toml
Map: rice/tools/make_themes.py
Full: .impeccable/design-full.md (read a section when you need its detail)
