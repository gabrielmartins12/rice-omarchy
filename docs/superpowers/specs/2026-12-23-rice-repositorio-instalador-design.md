# Rice no GitHub, com instalador

Data: 2026-12-23. Caminho escolhido: **A — um repositório só, genérico desde já, histórico novo**.

## Intenção

Levar tudo o que foi construído no rice do Omarchy (ilha, bots com Maestro, VPN, mundos/temas,
widgets da área de trabalho, cantos ativos, visão geral, bolinhas de janela, voz) para um
repositório no GitHub, com um instalador que deixa outra máquina com Omarchy igual a esta.

Deve servir a mais de uma máquina e à comunidade open source, **público desde o primeiro push**.

Por isso o repositório nasce genérico: nada pessoal dentro do git; o que é de cada um vive num
**perfil local** fora do git.

## Objetivos

- Um repositório com todo o código do rice, testes e documentação de quem contribui.
- `install.sh`: instala numa máquina com Omarchy, roda de novo sem estragar nada (idempotente),
  faz backup de todo arquivo que muda, e desinstala (`--uninstall`).
- Perfil local por máquina: bots, cofre do Obsidian, monitor principal. Os bots vão de uma máquina
  para outra copiando um arquivo, ou se criam outros pelo "+" da ilha; cada máquina pode ter seu cofre.
- A instalação de origem passa a rodar do repositório novo também.

## Não-objetivos

- Pacote do AUR/pacman (fica para depois, se a comunidade pedir).
- Suporte a distribuições sem Omarchy.
- Instalar os agentes (Claude, Codex, etc.) ou fazer login neles: o instalador só liga o rice
  aos que já existem.

## Anti-objetivos (falhou mesmo funcionando, se…)

- Publicar dado pessoal: nome de usuário, caminhos `/home/<user>`, SSIDs, nomes e IPs de VPN,
  e-mail, ícones fixados do dock, conteúdo do cofre, tokens.
- O instalador sobrescrever configuração do usuário sem backup, ou deixar o Hyprland com erro.
- Instalar pacote sem o sim do usuário.
- Mexer em `/usr/share/omarchy` (regra do Omarchy).

## Como é hoje (o que o construtor precisa saber)

- Código em `~/.config/omarchy` (quase todo o peso é papel de parede em `rice/wallpapers/`). Essa
  pasta também guarda o que não é do rice (`shell.json`, `extensions/`, `hooks/`, `branding/`, `defaults/`, `language`, `shell.toml`).
- Partes do rice: `rice/` (motor dos bots, VPN, voz, telas; `bin/`, `botlib/`, `adapters/`,
  `tools/`, `tests/`, `worlds.toml`, `bots.toml`, `bots/<id>/face.png`, `wallpapers/`),
  `plugins/rice-*` (island, desktop, hotcorners, overview, windowcontrols), `themes/rice-*`
  (gerados por `rice/tools/make_themes.py`), `DESIGN.md`,
  `PRODUCT.md`, `.impeccable/design*.{md,json}`, `docs/superpowers/`.
- Fora do repositório, o rice já tocou em:
  - `~/.config/hypr/bindings.lua` (atalhos `SUPER + GRAVE` e `SUPER + ALT + M`) e
    `~/.config/hypr/looknfeel.lua` (curvas e animações "mac*").
  - `~/.config/omarchy/shell.json`: `bar.layout.center` (a ilha), `bar.layout.right`
    (`rice.windowcontrols`), `plugins` (`rice.hotcorners`, `rice.overview`, `rice.desktop`).
  - Hooks dos agentes por `rice/tools/install_hooks.py` (Claude, Codex, agy) e o plugin do
    OpenCode (symlink em `~/.config/opencode/plugins/rice-island.js`).
  - MCP `rice-bots` no Claude (`~/.claude.json`, escopo user) e no Codex
    (`~/.codex/config.toml`, com `notify` para `rice-maestro dizer --codex-json`).
- Caminhos fixos no código: `~/.config/omarchy/rice/...` (ilha, binds, configs de agente) e
  `~/Documents/Obsidian Vault` (`botlib/pastas.py`, trocável só por `RICE_BOTS_COFRE`).
- Monitores fixos: `DP-1` em `rice-desktop/Desktop.qml`, cantos em
  `rice-hotcorners/Service.qml` (`DP-1`, `HDMI-A-1`).
- O motor escreve dados do usuário dentro de `rice/`: `bots.toml`, `bots/<id>/face.png`.

## Abordagens consideradas

- **A. Um repositório genérico, histórico novo (escolhida).** Mais trabalho agora; uma fonte só depois.
- B. Dois repositórios (privado do dono + público limpo): rápido agora, mas cada melhoria vai para os
  dois e eles se separam com o tempo.
- C. Subir como está, privado, limpar na hora de abrir: adia a limpeza para quando duas máquinas
  já usam a estrutura antiga.

## O desenho

### Repositório

- Repositório: `https://github.com/gabrielmartins12/rice-omarchy`. Nasce **público**; a limpeza e a varredura vêm antes do primeiro push.
- **Histórico novo**: um commit inicial com a árvore já limpa. O histórico antigo não é publicado.
- Estrutura: a de hoje, sem o que é do Omarchy ou pessoal:
  `rice/`, `plugins/`, `themes/` (ou só o gerador — ver Temas),
  `docs/`, `DESIGN.md`, `PRODUCT.md`, `.impeccable/design*.{md,json}`, `install.sh`, `README.md`,
  `LICENSE`, `perfil.exemplo.toml`, `bots.exemplo.toml`.
- Fica de fora: `shell.json`, `shell.toml`, `extensions/`, `branding/`, `defaults/`, `language`,
  `hooks/`, `themed/`, `.impeccable/config.json`, caches do impeccable, `docs/superpowers/plans/`.
- Licença: MIT (proposta minha; pode mudar antes do primeiro push).

### Onde o código mora numa máquina

- `install.sh` roda de dentro de um clone (onde o usuário quiser; sugestão
  `~/.local/share/rice-omarchy`).
- O instalador cria **symlinks** para os lugares que o Omarchy lê:
  `~/.config/omarchy/rice → <clone>/rice`, `~/.config/omarchy/plugins/rice-* → <clone>/plugins/rice-*`.
  Com isso todos os caminhos `~/.config/omarchy/rice/...` de hoje seguem valendo, sem reescrever o código.
- Atualizar = `git pull` no clone e rodar `install.sh` de novo.

### Perfil local (fora do git)

Pasta `~/.config/rice-omarchy/` (proposta):
- `perfil.toml`: `cofre` (caminho do cofre do Obsidian, ou vazio = sem cofre) e `monitor_principal`
  (conector, ex. `DP-1`; vazio = o primeiro monitor).
- Cantos ativos **não** entram no perfil (decisão minha, pela revisão): `rice-hotcorners` já lê o mapa
  da entrada dele no `shell.json`, que é da máquina e fica fora do git; o mapa fixo no QML é só o
  padrão. O instalador grava um mapa genérico só se a entrada não tiver um, sem nome de
  saída: ele vale no monitor principal.
- `bots.toml` e `bots/<id>/face.png`: a equipe. O motor passa a ler e escrever aqui, não em `rice/`.
- Na primeira instalação o instalador copia `perfil.exemplo.toml` e `bots.exemplo.toml` e pergunta
  o caminho do cofre (Enter = sem cofre). Se o usuário apontar um `bots.toml` existente
  (`install.sh --bots <arquivo>`), copia esse.
- O código lê o perfil: `botlib/pastas.py` (cofre, pasta da equipe), `rice-desktop` (monitor). `RICE_BOTS_COFRE` continua valendo por cima (os testes usam).
- `bots.exemplo.toml`: um Maestro e um ou dois bots de demonstração, em agentes comuns, sem
  `workdir` pessoal, com a Caixa apontando para o cofre do perfil.

### Instalador (`install.sh`)

Bash, com ajudantes em Python onde já existem (`install_hooks.py`, `make_themes.py`). Passos, cada
um idempotente e com backup `arquivo.bak.<timestamp>` antes de mudar:

1. **Conferir**: Omarchy ≥ 4.6 (`omarchy version`), config Lua do Hyprland. Se não, para e diz por quê.
2. **Pacotes**: lista os que faltam (da lista do repositório), mostra e pergunta antes de
   `omarchy pkg add` (AUR por `omarchy pkg aur add`). Recusa = segue sem, avisando o que não vai funcionar.
3. **Ligar o código**: os symlinks acima. Se já existir uma pasta real no lugar (caso da instalação de origem),
   move para backup antes.
4. **Perfil**: cria `~/.config/rice-omarchy/` se não existir (nunca sobrescreve).
5. **Temas**: gera os 5 mundos (`make_themes.py`) em `~/.config/omarchy/themes/rice-*`.
6. **Barra e plugins**: acrescenta a ilha no centro, `rice.windowcontrols` à direita e os plugins
   em `shell.json` sem tocar no resto (ícones fixados do dock ficam como estão).
   Preferir comandos do Omarchy (`omarchy bar ...`) onde existirem; senão, mesclar o JSON.
7. **Hyprland**: um bloco marcado em `bindings.lua` e outro em `looknfeel.lua`
   (`-- >>> rice-omarchy` … `-- <<< rice-omarchy`), trocado inteiro a cada instalação. Depois
   `hyprctl reload` e `hyprctl configerrors`; com erro, volta o backup e para.
8. **Agentes** (cada um só se estiver instalado, e perguntando): hooks da ilha
   (`install_hooks.py`), plugin do OpenCode, MCP `rice-bots` no Claude e no Codex.
9. **Voz** (opcional, perguntando): Superwhisper pelo `omarchy install dictation superwhisper`.
10. **Reiniciar** o shell e dizer o que ficou pendente (login dos agentes, Tailscale etc.).

`--uninstall`: desfaz 3, 6, 7 e 8 (tira symlinks, blocos marcados, entradas na barra e nos agentes);
nunca apaga o perfil nem os temas gerados sem perguntar. `--yes`: aceita as perguntas (para quem
reinstala). Sem `--dry-run` por agora.

### Limpeza antes do primeiro commit

- Trocar `/home/<user>` e o usuário por caminhos genéricos (`~`, `/home/user`) em testes, fixtures e docs.
- Fixtures da VPN e do Wi-Fi com nomes, IPs e SSIDs inventados.
- `docs/superpowers/specs`: manter (servem a quem contribui), revisando dado pessoal; `plans/` sai.
- Varredura final antes do commit: grep por usuário, e-mail, IPs privados reais, SSIDs, tokens
  (padrões comuns de chave) — o commit só sai com a varredura limpa.

### Papéis de parede (só imagens livres)

- O repositório é público: só entra imagem com licença livre e autor registrado.
- Cada um dos 5 mundos (vidro, bonde, noren, painel, grafite) ganha 4 imagens de licença livre
  (Unsplash, Pexels ou Wikimedia com CC0/CC BY), no mesmo clima, ≥ 1920×1080. Cada uma é registrada em
  `rice/wallpapers/CREDITS.md` (autor, link, licença).
- Os 5 loops são refeitos com `rice/tools/make_loops.sh` a partir das imagens novas.
- As 20 imagens são aprovadas numa folha de contato antes do commit.
- Quem quiser usar as próprias imagens as põe no perfil, `~/.config/rice-omarchy/wallpapers/<mundo>/`
  (com `loops/`), e `make_themes.py` usa a pasta do perfil quando ela existe (o `build()` já aceita uma
  pasta de papéis de parede no lugar da padrão).
- Fontes de letra: só as que o Omarchy já instala ou pacotes do repositório oficial (nada embutido no git).

### Visual numa máquina nova 

- O instalador mostra os 5 mundos e aplica o escolhido (`omarchy theme set`); padrão: `rice-vidro`.
- A ilha substitui o relógio no centro da barra (ela já tem o relógio).
- Os relógios mundiais da ilha começam vazios e mostram as cidades que o usuário puser no widget elsewhen do Omarchy.

### Migração da instalação de origem

- O perfil (equipe, rostos, cofre, monitor e papéis de parede) é preparado à mão antes da primeira instalação.
- O instalador troca `~/.config/omarchy/rice` e os `plugins/rice-*` pelos symlinks (com backup).
- O repositório git antigo deixa de receber commits do rice, e `rice/` e `plugins/rice-*` entram no
  `.gitignore` dele, para nada pessoal ser commitado por engano lá.

### Pontos achados na revisão (decididos por mim)

- Atrás dos symlinks, `Path(__file__).resolve()` aponta para o clone: `make_themes.py` precisa gravar
  os temas em `~/.config/omarchy/themes/` (caminho explícito), não ao lado do código.
- Na instalação de origem, as linhas sem marcador já existentes (`SUPER + GRAVE`, `SUPER + ALT + M` em
  `bindings.lua`, animações "mac*" em `looknfeel.lua`) são retiradas na migração, com backup, antes
  de entrar o bloco marcado — senão duplicam.
- O Codex aceita um `notify` só. Se já existir um que não é o do rice, o instalador não troca:
  avisa e segue sem a voz do Maestro no Codex.
- Conferir no Omarchy 4.6 se o carregador de plugins segue pastas com symlink; se não seguir,
  `plugins/rice-*` são copiados (e atualizados a cada `install.sh`) em vez de ligados.

### Testes e CI

- Os testes existentes (Python e Node) passam no repositório novo.
- Novos testes para: leitura do perfil (cofre, monitor, equipe fora de `rice/`), blocos marcados do
  Hyprland (inserir, trocar, remover), mescla do `shell.json` (acrescenta sem duplicar, remove só o nosso).
- `install.sh` testado com `HOME` temporário (sem tocar a máquina) e de verdade numa máquina com Omarchy.
- GitHub Actions rodando os testes desde o início (proposta minha).

## Deixado para o construtor

- A lista exata de pacotes (tirar do código: o que cada `bin/` e plugin chama).
- Como cada plugin QML lê o perfil (arquivo TOML lido pelo motor e exposto à ilha, ou JSON gerado).
- O texto do README.
- A ordem das tarefas, desde que a limpeza e a varredura venham antes do primeiro push.

## Decisões

- 2026-12-23: repositório público desde o primeiro push; papéis de parede dos 5 mundos só com imagens
  livres e créditos; o instalador pergunta o mundo (padrão rice-vidro), a ilha fica no lugar do
  relógio e os relógios começam só com o local.
- 2026-12-23, na revisão final: a visão geral abre com `SUPER + D` (o `SUPER + GRAVE` falta em vários teclados
  e, no americano, é do Omarchy); o instalador não grava mais a cidade local nos relógios.
- 2026-12-23: caminho A; o sistema de bots vai inteiro para o repositório genérico, com bots e cofre
  por máquina.
