# Rice do Omarchy — design

Data: 2026-12-19. Contexto de produto: `~/.config/omarchy/PRODUCT.md`.

## Intenção

Um desktop só, coerente, sobre o papel de parede do tema. Ele deve ser usável como um Mac, com o mouse, e saber o que os agentes de código estão fazendo. O uso previsto é programar o dia todo, com comunicação e música abertas, em uma ou mais telas, alguma talvez em pé.

A fase 1 (vidro em tudo) falhou porque o papel de parede é cheio de detalhe. O blur dele vira uma mancha cinza, a barra transparente some, o dock fica solto e nada compartilha paleta. Este design substitui aquela fase.

## Objetivos

1. **Pacote de estilos:** cinco mundos visuais trocáveis, todos com o mesmo papel de parede.
2. **Uso de Mac:**
   - janelas flutuantes em todas as áreas;
   - controles de janela (fechar, minimizar, zoom);
   - visão geral das janelas, como o Mission Control;
   - cantos ativos.
3. **Ilha dinâmica no centro da barra, no estilo do Grok Bot:**
   - relógio, mídia e ajustes rápidos, com rotação de tela e troca de estilo;
   - agentes como avatares cujo movimento mostra o estado;
   - aprovação Permitir/Negar.
4. **Widgets na tela principal:** calendário, clima e tarefas.

## Fora de escopo

- Dock com fundo de vidro e lupa. Isso chega no Omarchy 4.6; não fazer fork do dock.
- Bloco de notas.
- Efeito gênio.
- Plugins C++ do Hyprland: o Hyprland do Omarchy não traz o `hyprpm`, então não há hyprbars nem hyprexpo.
- Agentes além de Claude Code, Antigravity (`agy`), Codex e OpenCode nesta rodada.

## Anti-objetivos

O resultado falhou, mesmo funcionando, se acontecer qualquer um destes:
- texto difícil de ler;
- algo chamativo, que distrai do trabalho;
- o PC fica pesado ou com atraso;
- algo quebra numa atualização do Omarchy.

## Restrições

- Omarchy 4.5, Hyprland 0.56 com configuração em Lua (`hl.*`) e Quickshell 0.3.2 empacotado pelo Omarchy.
- Nunca editar `/usr/share/omarchy/`. O código novo fica em:
  - `~/.config/omarchy/plugins/<id>/` (plugins);
  - `~/.config/omarchy/themes/<nome>/` (temas);
  - `~/.config/hypr/*.lua` (Hyprland).
- Seguir as regras de plugin do Omarchy:
  - texto vindo de fora com `Text.PlainText`;
  - durações via `Style.duration()`;
  - movimento com `Style.easeOut`, abaixo de 300 ms e com saída mais curta que a entrada;
  - textos em `i18n/` (`pt-BR.json` e `en.json`);
  - usar `KeyboardPanel`/`PopupCard` do `qs.Ui`, em vez de animar abertura por conta própria.
- O papel de parede é o do tema atual.
- As telas são gravadas pelo HyprMon em `~/.config/hypr/hyprmon.lua`, no formato `hl.monitor({ output=..., transform=N })`. A rotação precisa gravar nesse arquivo, no mesmo formato.
- Cada fase termina com um commit.
- Antes de editar arquivos fora deles, o builder salva uma cópia com data ao lado. Isso vale para `~/.claude/settings.json`, `~/.codex/hooks.json`, `~/.config/opencode/` e as alternâncias em `~/.local/state/omarchy/toggles`.

## Abordagens consideradas

| Decisão | Escolhida | Rejeitadas e por quê |
|---|---|---|
| Barra | Manter a barra do Omarchy e trocar o relógio do centro pela ilha | Só a ilha, sem barra: obrigaria a refazer workspaces, bandeja e update, e perderia as atualizações do Omarchy |
| Pacote de estilos | Cinco **temas do Omarchy** com o mesmo papel de parede, cada um com `colors.toml`, `shell.toml` e `hyprland.lua` próprios. A troca usa o seletor de temas, e os plugins seguem `Commons.Color` sozinhos | Um seletor de "skins" próprio: seria um segundo sistema de temas, brigando com o do Omarchy |
| Controles de janela | As três bolinhas e o nome do app em foco à esquerda da barra, agindo na janela em foco, como a barra de menus do Mac | Barra de título por janela (hyprbars): não existe `hyprpm`. Faixa sobreposta no topo das janelas: roubaria cliques do conteúdo |
| Visão geral | Overlay do Quickshell com miniaturas ao vivo (`ScreencopyView`) agrupadas por área; clique foca a janela | hyprexpo: precisa de plugin |
| Cantos ativos | Janelas de gatilho de 2 px nos cantos (Quickshell), com espera de 250 ms | Nada nativo no Hyprland |
| Eventos dos agentes | Um protocolo comum (JSON por linha num socket Unix servido pela ilha) e um adaptador por agente usando os hooks ou plugins oficiais de cada um | Ler transcrições: frágil e atrasado |
| Aprovação | O hook do agente espera a resposta da ilha. Se a ilha não estiver rodando ou não responder no tempo, devolve "pergunte no terminal" | Aprovar só no terminal: perde o objetivo da ilha |

## Design

### 1. Pacote de estilos (temas `rice-*`)

Cada tema leva o papel de parede em `backgrounds/` e mais três arquivos:
- `colors.toml`, para terminal e apps;
- `shell.toml`, para barra, popups e controles, com as chaves do `default/themed/shell.toml.tpl`;
- `hyprland.lua`, para bordas, arredondamento, blur e opacidade.

Os mundos, com os tokens tirados dos esboços aprovados:

| Tema | Superfície | Texto | Destaque e estados | Raio | Gesto próprio |
|---|---|---|---|---|---|
| `rice-noren` (Noren e Hanko) | índigo `#1E2A3A`, ilha `#141C27`, 93–96% opaco | washi `#EDE6D6` | vermelho-carimbo `#D2452F`; rodando em menta `#9CC8B4` | 10 | Permitir é um selo redondo vermelho; a ilha pende da barra como cortina |
| `rice-bonde` (o bonde) | verde-floresta `#1F3A33` | `#F4F1EA` | menta `#B9DCC4`, sakura `#F2C6D2`, parar `#D9483B` | 12 | Faixa sakura sob a barra e no topo dos cartões; ilha como placa de destino |
| `rice-painel` (painel de embarque) | preto fosco `#121314`, moldura `#3A3F42` | `#EDEDE6` | âmbar `#F0A020` aguardando; vermelho `#B23A2E` | 4 | Só a palavra de status vira em plaquetas quando muda |
| `rice-grafite` (console) | `#15181B`, divisórias `#2F363B` | `#D7DCE0` | verde `#7EC699`, âmbar `#E6C07B`, vermelho `#E06C75` | 8 | Negar isolado, em contorno |
| `rice-vidro` (padrão) | vidro tingido `rgba(30,30,46,.6–.8)` com blur forte | `#CDD6F4` | lilás `#CBA6F7` | 14 | Barra flutuante descolada da borda |

O vidro da fase 1 é feito por alternâncias globais do Omarchy (`window-glassy`, `bar-glassy`) e por `"background": "glassy"` no `shell.json`. A fase 0 desliga tudo isso. O `rice-vidro` religa via um hook `theme-set` (`omarchy hook install theme-set ...`), que liga o vidro ao entrar nesse tema e desliga ao sair. As animações estilo Mac em `~/.config/hypr/looknfeel.lua` ficam.

Regras para todos os temas:
- As janelas ficam quase opacas (≥ 0,94). Isso conserta o "vidro sujo".
- O blur é forte e escurecido só onde há transparência.
- A transparência global volta ao padrão do Omarchy (`omarchy hyprland window transparency transparent`).
- Os plugins leem `Commons.Color`. O gesto próprio de cada mundo vem de um `rice.toml` no tema, com chave `signature` (seal, sign, flap, console ou glass) e `ui-font`.
- `rice-noren` é o tema ativo inicial.

### 2. Uso de Mac

- **Janelas flutuantes:**
  - padrão das áreas: `omarchy hyprland workspace layout default floating`;
  - as áreas 2–5 também passam a flutuantes;
  - com isso o dock aparece em todas;
  - janelas novas abrem centralizadas.
- **Controles de janela** (`rice.windowcontrols`, widget de barra à esquerda, antes dos workspaces):
  - três bolinhas e o nome do app em foco;
  - os glifos × − ⤢ aparecem no hover;
  - ações: fechar, minimizar (`omarchy-hyprland-window-minimize`) e zoom (alternar maximizado);
  - some quando não há janela em foco.
- **Visão geral** (`rice.overview`):
  - tela cheia na tela do cursor, com miniaturas ao vivo agrupadas por área de trabalho;
  - clique foca a janela, Esc ou clique no vazio fecha;
  - abre pelo canto superior esquerdo e por um atalho; o builder escolhe uma tecla livre em `omarchy menu keybindings --print`.
- **Cantos ativos** (`rice.hotcorners`, serviço):
  - Só entram cantos reais, onde o cursor para. Uma borda encostada em outra tela não funciona como canto. Mapeamento (decisão do builder, ajustável):
    - tela principal, superior esquerdo: visão geral;
    - tela principal, inferior esquerdo: mostrar a área de trabalho, minimizando todas as janelas da área e restaurando no segundo acesso;
    - segunda tela, superior direito: ajustes rápidos da ilha;
    - os demais: nada.
  - O serviço recalcula os cantos reais quando o layout das telas muda.
  - Ficam desligados com janela em tela cheia ou durante arrasto.
  - São configuráveis no `shell.json`.

### 3. Ilha (`rice.island`, widget de barra em `center`)

- **Fechada:** pílula com a hora e os avatares dos agentes ativos. Uma mídia tocando aparece como um ícone pequeno.
- **Hover num avatar:** dica com o texto `Agente · projeto · ação atual · tempo`.
- **Clique:** expande um `KeyboardPanel` com abas.
  - **Agentes:** lista de sessões, com a ação atual e um botão que leva ao terminal da sessão; o indicador de consumo abre o painel `omarchy.agents`.
  - **Mídia:** capa, título e controles.
  - **Ajustes:** Wi-Fi, Bluetooth, brilho, volume, luz noturna, rotação (0/90/180/270 por tela) e estilo (os cinco temas).
- **Pedido de permissão:** a ilha expande sozinha num cartão.
  - Mostra o avatar, o agente, o projeto e o comando ou arquivo inteiro em mono, com até 6 linhas e rolagem depois disso.
  - Tem só dois botões, Permitir e Negar, sem "sempre permitir". Negar fica separado.
  - O resto da barra escurece enquanto o cartão está aberto.
  - Pedidos simultâneos entram numa fila, com contador.
- **Avatares no estilo Grok Bot:** cada agente tem uma forma simples, olhos e uma cor própria; a identidade se reconhece de canto de olho. Estados:
  - parado: pisca devagar;
  - pensando: os olhos vagueiam;
  - trabalhando: olhos à frente, num balanço leve;
  - esperando você: olha para baixo, com anel no destaque do tema;
  - erro ou travado: olhos retos e cor apagada;
  - concluído: `^ ^` por 3 s e depois parado.

  Com as animações desligadas, o estado aparece só pelo formato dos olhos. Nada de três pontinhos ou texto fixo: o detalhe fica no hover.
- **Rotação** (decisão do builder):
  - Aplica na hora via Hyprland.
  - Recalcula a posição de **todas** as telas para continuarem encostadas: na ordem atual da esquerda para a direita, com os centros verticais alinhados.
  - Regrava todas as linhas `hl.monitor` do `hyprmon.lua` no mesmo formato.
  - Se a aplicação falhar, volta para o arquivo anterior.

### 4. Protocolo de eventos dos agentes

- **Socket:** `$XDG_RUNTIME_DIR/rice-island.sock`, servido pela ilha com o `SocketServer` do Quickshell.
- **Cliente:** uma única CLI `rice-island-emit` (Python, sem dependências), usada por todos os adaptadores.
- **Evento**, uma linha JSON:
  `{v:1, agent, session, cwd, pid, event, tool?, summary?, ts, request_id?}`
  - `event` assume um destes valores: `session_start`, `prompt`, `tool_start`, `tool_end`, `waiting`, `permission_request`, `stop`, `session_end`, `error`.
- **Resposta** a `permission_request`: `{request_id, decision: allow|deny|ask}`.
- **Onde o pedido aparece** (vai para onde o usuário está olhando):
  - Se a janela do terminal da sessão estiver em foco, a ilha responde `ask` na hora, e o pedido aparece no terminal.
  - Se não estiver, o cartão aparece na ilha e fica lá.
  - Se o usuário focar a janela daquela sessão enquanto o cartão está aberto, a ilha responde `ask` na hora, e o pedido passa para o terminal.
  - A janela da sessão é achada pelo `pid` do evento, subindo pelos processos pais até um `pid` de cliente do Hyprland.
- **Rede de segurança:** sem socket, ou com a ilha fora do ar, a decisão é `ask` imediata. Um teto de 10 min devolve `ask`. **Nunca travar o agente sem um lugar visível para responder.**
- **Segurança:**
  - o socket fica no diretório de runtime do usuário, com permissão 0600;
  - a ilha mostra o texto do comando como `PlainText`;
  - nenhum valor recebido é interpolado em shell.
- **Adaptadores:**
  - **Claude Code:** hooks em `~/.claude/settings.json` para `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `PostToolUse`, `PermissionRequest` (devolve allow/deny), `Notification`, `Stop` e `SessionEnd`. Os hooks de plugins que já existem ficam intocados.
  - **Codex** (0.179): `~/.codex/hooks.json` com `UserPromptSubmit`, `PreToolUse`, `PermissionRequest`, `PostToolUse` e `Stop`. O usuário precisa aprovar os hooks uma vez em `/hooks`.
  - **OpenCode** (2.6): plugin em `~/.config/opencode/plugin/`, com eventos `session.idle`, `tool.execute.before/after` e `permission.asked`, mais o hook de permissão. O builder confirma a API atual.
  - **Antigravity** (`agy` 1.6): o builder pesquisa se há hooks. Sem hooks, o fallback é detectar o processo: o avatar só mostra "ativo" ou "parado" e não há aprovação.

### 5. Widgets (`rice.desktop`, serviço)

- **Onde:** camada `Bottom` na tela principal, numa coluna à esquerda de 300 px. Usam os cartões e as cores do tema.
- **Calendário:** mês atual com o dia de hoje marcado. Setas trocam o mês.
- **Clima:** reaproveita os dados do `omarchy.weather`. O builder verifica se dá para ler o serviço dele em vez de chamar a rede de novo.
- **Tarefas:** arquivo `~/.local/share/rice/todo.json`. Dá para adicionar, marcar e apagar com o mouse. O teclado só recebe foco ao clicar no campo.

## O que fica com o builder

- Os nomes exatos de dispatch do Hyprland 0.56 em Lua: fechar, maximizar, foco e transform de monitor.
- Confirmar as APIs `SocketServer` e `ScreencopyView` no Quickshell 0.3.2.
- A API atual de plugins do OpenCode e a pesquisa de hooks do Antigravity.
- Os valores finais de `shell.toml` de cada tema, a partir dos esboços.
- O desenho exato dos avatares.
- As strings de i18n.
- A tecla de atalho da visão geral.

## Ordem

0. Desfazer o vidro sujo da fase 1.
1. Pacote de temas.
2. Uso de Mac.
3. Ilha: relógio, mídia, ajustes, rotação e estilo.
4. Protocolo e Claude, depois Codex, OpenCode e Antigravity.
5. Widgets.

Cada fase termina com um print de verificação e um commit.
