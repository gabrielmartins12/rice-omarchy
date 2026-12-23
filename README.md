# rice-omarchy

A desktop setup for [Omarchy](https://omarchy.org): a dynamic island in the bar that shows what your coding agents are doing and lets you allow or deny their requests, a team of agent bots led by a "Maestro", a VPN page, five visual themes, desktop widgets, hot corners, a window overview and window controls. The interface and docs are mainly in Portuguese.

## O que vem

- **Ilha** no centro da barra, no lugar do relógio: relógio, mídia e bots. Um clique abre o painel com Agora, Bots, Agentes, Mídia, Wi-Fi, Bluetooth, Som, Tela, Energia, Avisos, Clima e hora, LocalSend e Sistema, mais a página de VPN (WireGuard e OpenVPN pelo NetworkManager, e Tailscale). O OpenVPN precisa do pacote `networkmanager-openvpn`, que o instalador oferece.
- **Bots**: uma equipe de agentes com nome, rosto e nível de permissão. Você fala com cada um pela ilha ou deixa o Maestro distribuir o trabalho.
- **Cinco mundos** (temas do Omarchy): `rice-vidro`, `rice-bonde`, `rice-noren`, `rice-painel` e `rice-grafite`.
- **Widgets** na área de trabalho: calendário, clima e tarefas.
- **Cantos ativos**, no monitor principal: o superior esquerdo abre a visão geral, o inferior esquerdo mostra a área de trabalho.
- **Animações** de janelas e áreas de trabalho no estilo do macOS, no lugar das que você usa hoje.
- **Visão geral** de todas as janelas (`Super + D`).
- **Bolinhas** na barra para fechar, minimizar e ampliar a janela em foco.
- **Voz** (opcional): `Super + Alt + M` dita para o Maestro pelo Superwhisper.

## O que não vem

- Os agentes e os logins deles. Instale e entre em cada um por conta própria: Claude, Codex, Antigravity (`agy`), OpenCode e Copilot.
- Suporte a distribuições sem Omarchy.
- A voz que lê as respostas do Maestro: ela usa o `piper` e um modelo em `~/.local/share/rice/voz/voz.onnx`, que você instala à parte. Essa voz começa desligada: ligue na página Bots da ilha ou com `~/.config/omarchy/rice/bin/rice-maestro voz on`.

## Requisito

Omarchy 4.6 ou mais novo, com a configuração do Hyprland em Lua. A ilha precisa da barra em cima ou embaixo: com a barra na lateral, o instalador deixa o relógio no lugar e avisa.

A página Agentes da ilha é uma cópia adaptada do painel do Omarchy 4.6.2. Se ela parar de abrir depois de uma atualização do Omarchy, atualize o rice.

## Instalar

```bash
git clone https://github.com/gabrielmartins12/rice-omarchy ~/.local/share/rice-omarchy
~/.local/share/rice-omarchy/install.sh
```

Rode dentro da sessão do Omarchy, sem `sudo`. Sem o shell ou o Hyprland no ar, a parte deles fica pendente. Se o Hyprland já acusar erro na configuração, o instalador para antes de mudar algo.

Opções:

- `--yes`: aceita sem perguntar os pacotes, a ligação com os agentes e o Superwhisper. Não pergunta cofre nem monitor e nunca apaga nada. Na primeira vez, aplica `rice-vidro`. O Superwhisper é o último passo e abre a janela de ajustes dele.
- `--mundo <nome>`: o tema, com ou sem `rice-` (`vidro` ou `rice-vidro`).
- `--bots <arquivo>`: começa com a sua equipe, se ainda não houver uma.
- `--uninstall`: tira o rice.

O clone precisa continuar no lugar: o instalador cria links para ele.

## O que o instalador muda

| Onde | O quê |
|---|---|
| `~/.config/omarchy/rice`, `plugins/rice-*` | links para o clone. O que já existir ali vai para `~/.config/omarchy/<nome>.bak.<hora>` |
| `~/.config/rice-omarchy/` | seu perfil; o que já existe não é sobrescrito |
| `~/.config/omarchy/themes/rice-*` | os cinco temas, e o escolhido é aplicado. Um tema que for mudar é copiado antes para `~/.config/omarchy/rice-<mundo>.bak.<hora>` |
| `~/.config/omarchy/shell.json` | liga os plugins, ajusta monitor e cantos e tira o relógio do centro, se for o único e a barra não estiver na lateral. Ao rodar de novo, o plugin que você desligou continua desligado e o relógio que você pôs de volta fica |
| `~/.config/hypr/bindings.lua`, `looknfeel.lua` | um bloco entre `-- >>> rice-omarchy` e `-- <<< rice-omarchy`, com os atalhos e as animações. Se o Hyprland acusar erro, os arquivos voltam |
| Agentes instalados (pergunta antes) | hooks do Claude, Codex e agy, plugin do OpenCode, servidor MCP `rice-bots` no Claude e no Codex |
| Pacotes (pergunta antes) | os de [`pacotes.txt`](pacotes.txt) que faltarem; Superwhisper, se você quiser ditado |

Antes de mudar `shell.json`, os arquivos do Hyprland ou a configuração de um agente, fica uma cópia `.bak.<hora>` ao lado. No fim, o instalador lista as cópias feitas e o que ficou pendente.

No Codex, confirme os hooks uma vez em `/hooks`. Se o seu `config.toml` do Codex já tiver outro `notify`, ele fica como está e o Maestro no Codex não fala. Um servidor `rice-bots` de outro programa, no Claude ou no Codex, também não é trocado nem removido. Só a conta principal de cada agente é ligada: as contas extras do Omarchy ficam de fora.

## Atualizar

```bash
git -C ~/.local/share/rice-omarchy pull
~/.local/share/rice-omarchy/install.sh
```

Sem `--mundo`, o tema em uso fica. O perfil não muda.

Depois de instalar um agente (Claude, Codex, `agy` ou OpenCode), rode o `install.sh` de novo para ligá-lo à ilha.

## Desinstalar

```bash
~/.local/share/rice-omarchy/install.sh --uninstall
```

Desliga os agentes, tira o bloco do Hyprland, os plugins e os links, devolve o relógio à barra e, se um tema do rice estiver em uso, volta o tema anterior. Ele pergunta antes de restaurar o que estava no lugar dos links, de apagar os temas e de apagar o perfil. Com `--yes`, não restaura nem apaga. Se algo ficar pendente, o resumo diz o que fazer e se é preciso rodar de novo; depois de completo, o que ficou sai à mão.

Ficam: o clone, os pacotes, o Superwhisper, `~/.local/state/rice`, `~/.local/share/rice`, `~/Bots`, as cópias `.bak.*` e o que você não mandar apagar.

## Perfil

Fica em `~/.config/rice-omarchy/`, fora do git.

| Arquivo | O que vai nele |
|---|---|
| `perfil.toml` | `cofre` (pasta do cofre do Obsidian; vazio guarda as notas em `~/.local/state/rice/bots/notas`) e `monitor_principal` (nome da saída em `hyprctl monitors`; vazio é automático). Depois de trocar o monitor, rode o `install.sh` de novo: os widgets mudam de tela, e os cantos também, se você não os personalizou |
| `bots.toml` | a equipe. Modelo em [`bots.exemplo.toml`](bots.exemplo.toml) |
| `bots/<id>/face.png` | rostos dos bots que usam foto |
| `wallpapers/<mundo>/` | seus papéis de parede |

No `bots.toml`, `workdir = "@cofre"` quer dizer o cofre definido no `perfil.toml`, então a mesma equipe serve em máquinas com cofres diferentes. Um bot não roda com `workdir` na sua pasta pessoal inteira, no perfil ou no estado dos bots.

Para levar a equipe a outra máquina, copie `bots.toml` e a pasta `bots/`, ou rode `install.sh --bots <arquivo>`. O `--bots` copia só o arquivo (os rostos vão à mão) e não substitui um `bots.toml` que já exista.

## Dados

- **Conversas dos bots**: cada mensagem, resposta e falha fica inteira em notas na pasta `Bots/` do cofre ou, sem cofre, em `~/.local/state/rice/bots/notas`. Se o cofre sincroniza com outro lugar, elas vão junto.
- **Pedidos de permissão dos bots Claude**: o pedido e a resposta ficam em `~/.local/state/rice/bots/jobs`, só nesta máquina. O comando de um pedido negado também aparece na nota da conversa.
- **Clima**: a ilha e o widget usam o lugar salvo no clima do Omarchy. Se não houver um, perguntam ao `geo.omarchy.org`, que o estima pelo seu IP. As coordenadas vão ao `open-meteo.com`, que devolve a previsão.

## Papéis de parede próprios

Ponha imagens ou vídeos em `~/.config/rice-omarchy/wallpapers/<mundo>/`, com `<mundo>` igual a `vidro`, `bonde`, `noren`, `painel` ou `grafite`, e rode o `install.sh` de novo. Valem `jpg`, `jpeg`, `png`, `gif`, `bmp`, `webp`, `mp4`, `m4v`, `mov`, `webm`, `mkv` e `avi`. A pasta substitui todos os papéis de parede daquele mundo, mas só se tiver um desses arquivos direto nela: o que está apenas em `loops/` não conta. O rice não gera loops das suas imagens.

## Bots e permissões

O Maestro abre no terminal com `~/.config/omarchy/rice/bin/rice-maestro [claude|codex] [pasta]`. Com `--remoto` (só Claude) você o acompanha pelo celular, e os pedidos de permissão dos bots vão ao Maestro em vez da ilha: ele mostra o pedido e você aprova ou nega. Sem resposta em 10 minutos, é negado.

A equipe inicial, copiada do exemplo, tem o Maestro (Claude, `ler`), o Revisor (Codex, `ler`) e a Caixa (Claude, `editar`, no cofre).

Cada bot tem um teto em `permissions`; uma tarefa só pode baixar:

- `ler`: lê e responde.
- `editar`: também altera arquivos.
- `editar+comandos`: também roda comandos.

O que cada nível segura depende do agente:

- **Claude**: em `editar`, só na pasta de trabalho ele altera arquivos e roda comandos de arquivo (`mkdir`, `cp`, `mv`, `rm`, `sed`) sem perguntar. Alterar algo fora dali pede permissão na ilha, assim como os outros comandos que não sejam só de leitura. Em `editar+comandos`, ele roda no modo `auto`, libera os prefixos de `commands` e leva à ilha o que considerar arriscado.
- **Antigravity e Copilot**: não perguntam. A partir de `editar`, alteram arquivos em **qualquer lugar** que o seu usuário alcance. Outros comandos só rodam em `editar+comandos`, se estiverem em `commands`; o Copilot ainda pode rodar, nesse nível, os que considera só de leitura.
- **OpenCode**: abaixo de `editar+comandos`, comando é negado. Em `editar+comandos`, qualquer comando roda sem perguntar.
- **Codex**: não pergunta (`approval_policy="never"`, então nada é liberado para fora do sandbox), e `commands` não limita nada. O nível vira o sandbox do Codex, na conversa nova e ao continuar: em `ler`, somente leitura; em `editar`, ele altera arquivos e roda comandos presos no sandbox `workspace-write`; em `editar+comandos`, **não há sandbox** (`danger-full-access`): qualquer comando roda, com o acesso do seu usuário. Os servidores MCP que você configurou no Codex agem fora desse sandbox, mesmo em `ler`, e regras `allow` em `~/.codex/rules` podem fazer o mesmo (não testado).

A ilha só oferece **Permitir** e **Negar**, nunca "permitir sempre". O cartão mostra o pedido inteiro, com caracteres invisíveis trocados pelo código (`\u200B`); um pedido longo demais para ele vai ao terminal ou, se for de um bot, é negado com o motivo. Nos agentes que você usa no terminal (Claude, Codex e OpenCode), se a ilha não responder o agente pergunta no próprio terminal. O Antigravity só aparece na ilha, sem aprovação por ela. Um bot não tem terminal: sem resposta, o pedido de um bot Claude é negado.

## Créditos e licença

Imagens: veja [`rice/wallpapers/CREDITS.md`](rice/wallpapers/CREDITS.md); cada uma tem a própria licença. Código: [MIT](LICENSE), com partes do Omarchy e do Lucide: veja [`THIRD_PARTY.md`](THIRD_PARTY.md).
