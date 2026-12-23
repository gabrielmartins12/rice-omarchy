# Bots e orquestração na ilha

Data: 2026-12-19. Projeto 2 do rice (depois do rice base em `2026-12-19-rice-design.md`, que já está na branch `rice`).

Atualizado no mesmo dia com as respostas do usuário: arquitetura do código em camadas, maestro pelo celular (opção B), voz e arquivo no Obsidian.

## Intenção

Testar orquestração de agentes no uso diário: dividir um trabalho em partes e dar cada parte a um bot diferente (um agente faz uma coisa, outro outra, no mesmo trabalho), com os bots passando trabalho um para o outro. Os bots são personagens fixos com nome, com um balão dizendo o que cada um faz, e a conversa entre eles aparece no chat do agente que comanda (o maestro) e na ilha.

Um teste descartável (rodadas 1 e 2) provou que é viável: Claude Haiku escreveu, Gemini (agy) revisou, OpenCode inventou 8 casos de teste, em 21 s no total e centavos por passo. Ensinou três coisas que este desenho incorpora: a cadeia tem que parar quando um bot falha; as permissões de cada bot têm que bater com o jeito como ele roda comandos (um `python3 x.py; echo` composto foi negado por uma regra que só liberava `python3 x.py`); e a ilha encheu de avatares porque cada execução virou uma sessão nova.

## Metas

- Uma equipe de bots com nome, personagem e agente por trás. Equipe inicial:
  - **Claudio**: Claude Code. Personagem: flor laranja.
  - **Eugenio**: Gemini pelo `agy`. Personagem: robô branco com boné de hélice.
  - **Gepeto**: Codex. Personagem: gato de capuz preto.
  - **Otavio**: OpenCode. Personagem: robô de capuz com fones.
- **O papel de cada bot é o usuário quem define, em cada atividade** ("Claudio escreve, Eugenio revisa, Otavio testa"). O maestro executa a divisão que o usuário deu; pode sugerir, nunca decide sozinho.
- **O maestro é o CLI que o usuário escolher para aquele trabalho**: na prática, Claude Code ou Codex.
- **Um bot de cada vez por padrão.** Em paralelo só quando o usuário pedir, e aí cada bot trabalha na sua cópia da pasta (worktree do git), e o maestro junta no fim.
- **A conversa fica visível**: cada fala de um bot aparece no chat do maestro, citada ("Eugenio: …"), e no Palco da ilha, no balão dele.
- **Botão "+"** para criar um bot novo: nome, cor, imagem do rosto, estilo e posição dos olhos, agente/provedor/modelo, e login. Agentes previstos: Grok, DeepSeek, Perplexity, Kimi, Qwen e modelos locais.
- **Personagens 3D com olhos vivos em todos** (decisão do usuário: opção B). O estado aparece pelos olhos e pelo movimento, como nos avatares de hoje.
- **Guardar as conversas e recuperar contexto**. Toda conversa de um trabalho fica guardada, e um bot próprio, a **Caixa**, funciona como arquivo: o usuário ou o maestro pergunta "o que decidimos sobre X?" e a Caixa responde a partir das conversas anteriores.
- **Os bots se comportam como o CLI deles**: cada bot é o agente de verdade rodando, com as mesmas capacidades e limites, só que sem janela.
- **Código estruturado**: camadas com papel claro, um arquivo por responsabilidade, nada de um main enorme.
- **Arquivo no Obsidian** (decisão do usuário): as conversas viram notas ligadas por `[[links]]` no cofre do usuário, para aparecer no grafo. A Caixa é a porta de entrada desse cofre.
- **Maestro pelo celular** (decisão do usuário: opção B): com o maestro aberto no modo remoto, o usuário acompanha pelo app do Claude e aprova lá os pedidos de permissão dos bots.
- **Voz** (decisão do usuário): falar com o maestro pelo microfone e ouvir só o maestro, em voz natural em português, com um modelo local.

## Não metas

- O maestro dividir o trabalho sozinho sem o usuário definir os papéis.
- Bots falando direto um com o outro sem passar pelo maestro.
- Voz dos bots (só o maestro fala); nuvem; maestro rodando com o PC desligado.
- O resto do pedido do usuário, que vira projetos separados depois deste:
  - **ilha e barra novas:** bolinhas de janela sozinhas no canto superior direito com os workspaces mantidos à esquerda; tudo do canto direito dentro da ilha; visual com mais botões e ações; player com animação, fonte e anterior, pausa e próxima; LocalSend;
  - **identidade visual:** um papel de parede por tema (anime, cultura asiática, tecnologia, futebol), ícones do dock e do menu de apps nos tons do tema, Nautilus no mesmo estilo, animações de Mac em tudo.

## Antimetas (falhou mesmo que funcione)

- Um bot aprovar permissão por outro, ou o maestro aprovar por um bot. Permissão continua sendo do usuário, no cartão da ilha (só Permitir/Negar), no terminal ou, no modo remoto, na pergunta do Claude no celular.
- Mensagem entre bots que o usuário não vê.
- A cadeia seguir depois de um bot falhar (erro de login, código de saída diferente de 0, tempo esgotado, resposta vazia).
- Claude digitar ou guardar chave de API ou senha. Login é sempre o usuário num terminal.
- Ilha pesada ou travando; texto difícil de ler; avatar novo a cada execução.
- Um agente ficar esperando para sempre.

## Restrições

- Omarchy 4.5; nunca editar `/usr/share/omarchy/` (só ler).
- Plugins Quickshell em `~/.config/omarchy/plugins/`. A ilha existente (`plugins/rice-island`) já tem o socket `$XDG_RUNTIME_DIR/rice-island.sock` (0600, uma linha JSON por evento), `Model.sanitize` (limites de tamanho; pedido de permissão que não cabe vira `ask`), texto sempre `PlainText`, o cartão de permissão e os hooks dos quatro agentes instalados por `rice/tools/install_hooks.py`.
- Sem dependência nova: Python só com a biblioteca padrão (o SDK `mcp` não está instalado; o servidor MCP fala o protocolo direto, só o necessário).
- Modos sem janela e retomada de conversa, conferidos nos `--help` das CLIs:
  - Claude: `claude -p … --resume <id> --output-format json --permission-mode … --allowedTools …`;
  - Codex: `codex exec … / codex exec resume <id> …`;
  - agy: `agy -p … --conversation <id> --output-format json --mode …`;
  - OpenCode: `opencode run -m provedor/modelo --session <id> --worktree …`.
- O Codex é construído sem teste de verdade: o Gepeto e o maestro Codex só têm testes de unidade.
- Registro do MCP: `claude mcp add` e `codex mcp add`.
- Voz:
  - falar: Superwhisper, com comando (`superwhisper record` liga e desliga a gravação);
  - ouvir: Piper, um modelo local de voz, do AUR, com uma voz pt-BR baixada do repositório oficial de vozes do Piper. **Instalar e baixar pede confirmação do usuário na hora**, com nome, origem e tamanho. O `espeak-ng` do repositório oficial fica de reserva.
- Obsidian 1.14.4, cofre em `~/Documents/Obsidian Vault`. **Nunca rodar o comando `obsidian`**: ele abre o app e trava.
- Modo remoto: só com o Claude (`claude --remote-control`). O computador precisa ficar ligado, sem suspender.

## Caminhos considerados

- **A. Só um comando `rice-bot`.** O menor caminho, e funciona com qualquer maestro que rode comandos. No Claude Code a saída aparece encolhida, e o maestro precisa de um arquivo de instruções para saber usar.
- **B. Só um servidor MCP.** O maestro descobre as ferramentas sozinho, e as chamadas aparecem organizadas no chat. Mas exige registro em cada maestro, e a ilha (caixa de instrução, botão "+") precisaria de outro caminho até os bots.
- **C. O comando como núcleo e um MCP fino por cima. Escolhido pelo usuário.** A ilha e o usuário usam o comando; o maestro usa o MCP em linguagem natural. Custa um pouco mais de código que A ou B sozinhos.

## O que foi decidido sobre o como

### Arquitetura do código

Cinco camadas. Uma camada chama qualquer uma abaixo dela, nunca acima, e cada arquivo faz uma coisa. Os módulos ficam em `rice/botlib/`; os três comandos em `rice/bin/` só leem argumentos e chamam o fluxo. Diagrama: artifact "Camadas do código dos bots".

- **Entradas** (recebem o pedido e devolvem a resposta; não decidem nada):
  - `rice/bin/rice-bot`: o comando;
  - `rice/bin/rice-maestro`: abre o maestro e cuida da voz dele;
  - `rice/bin/rice-bots-mcp`: liga o servidor MCP;
  - `mcp/protocolo.py`: JSON-RPC por stdio, sem saber o que é um bot;
  - `mcp/maestro.py`: as ferramentas do maestro;
  - `mcp/permissao.py`: a ferramenta que os bots Claude chamam para pedir permissão.
- **Fluxo** (as regras do trabalho):
  - `fluxo/passo.py`: um passo (roda o bot, lê a resposta, avisa a ilha e o cofre, corta no tempo);
  - `fluxo/cadeia.py`: um de cada vez, fila de mensagens, para na primeira falha;
  - `fluxo/paralelo.py`: worktrees e `aguardar`.
- **Peças** (cada uma sabe uma coisa e não fala com o mundo de fora):
  - `equipe.py`: `bots.toml` e perfis;
  - `agentes/base.py`, mais um arquivo por CLI (`claude.py`, `codex.py`, `agy.py`, `opencode.py`), todos no mesmo molde: montar o comando, ler a resposta, ver se falta login. Agente não roda nada; quem roda é o fluxo;
  - `trabalho/jobs.py`, `trabalho/trava.py`, `trabalho/fila.py`.
- **Saídas** (as únicas que falam com o mundo de fora):
  - `saidas/ilha.py`: eventos do Palco;
  - `saidas/permissoes.py`: leva o pedido à ilha ou, no modo remoto, ao maestro;
  - `saidas/cofre.py`: notas no Obsidian;
  - `saidas/voz.py`: fala o texto do maestro com o Piper.
- **Base** (já existe ou vem de fora): `rice-island-emit`, os CLIs, git, as pastas.
- Cada camada é testada com a de baixo trocada por uma falsa; o fluxo roda com um bot falso, sem gastar nada.
- Onde entra cada novidade: bot novo pelo OpenCode é uma linha no `bots.toml`; um CLI novo é um arquivo em `agentes/`; uma saída nova é um arquivo em `saidas/`.

### Equipe

- Arquivo `bots.toml` no perfil local (`~/.config/rice-omarchy/`), fora do código. Cada bot tem:
  - `id`, `name`, `color`;
  - `agent`: `claude` | `codex` | `agy` | `opencode`;
  - `model`: opcional; no OpenCode é `provedor/modelo`;
  - `face`: caminho da imagem;
  - `eyes`: estilo (`dots` | `arcs` | `pills`), posição dos dois olhos em fração da imagem, cor;
  - `permissions`: perfil, ver abaixo.
- Imagens dos rostos em `~/.config/omarchy/rice/bots/<id>/face.png`, com fundo transparente.
- Origem e preparo das imagens:
  - vêm de uma imagem de referência, recortadas;
  - o fundo `#141C27` é removido por preenchimento a partir dos cantos com tolerância de 1,2%, que preserva os capuzes escuros;
  - nos robôs (Eugenio e Otavio), os olhos originais são cobertos com a cor da viseira, e a ilha desenha os olhos vivos por cima;
  - Claudio e Gepeto precisam do rosto sem olhos. **Decisão do usuário: o construtor redesenha, sem perder as características** (a flor laranja de pétalas grossas, o rosto creme e as bochechas do Claudio; o capuz preto com orelhas de gato e o rosto creme do Gepeto). Apagar os olhos pintando por cima deixou manchas no teste. Caminhos que o construtor pode escolher:
    - uma "placa de rosto" desenhada em QML, com o mesmo creme e sombreado, por cima do rosto original;
    - ou reconstruir a área dos olhos borrando o entorno, em vez de pintar com uma cor só.
- Um personagem por bot, não por sessão. Execuções feitas pelo `rice-bot` aparecem na ilha como o bot dono delas, não como avatar novo.

### O núcleo: comando `rice-bot` (Python, `rice/bin/rice-bot`)

- **`rice-bot list`:** a equipe, com estado e tarefa atual.
- **`rice-bot give <bot> "<tarefa>" [--job <id>] [--parallel]`:**
  - roda o bot sem janela, no diretório do trabalho, espera e imprime a resposta;
  - o código de saída é diferente de 0 quando o bot falha.
- **`rice-bot say <bot> "<mensagem>" [--job <id>]`:** continua a conversa do mesmo bot naquele trabalho (retomada pelo id de sessão guardado).
- **`rice-bot status [--job <id>]`:** quem fez o quê, falas e mensagens pendentes do usuário.
- **Job (trabalho):**
  - um id, o diretório e, por bot, o id de sessão;
  - fica em `~/.local/state/rice/bots/jobs/<id>.json`.
- **Duração de um trabalho (decisão minha):**
  - um trabalho é uma conversa com o maestro: nasce quando o servidor MCP daquela conversa começa e fecha quando ele termina;
  - assim, os bots não carregam contexto de outro dia;
  - `give` abre uma sessão nova do bot no trabalho, e `say` continua a mesma;
  - na linha de comando, sem `--job`, vale o trabalho aberto naquele diretório, ou um novo se não houver;
  - a caixa de instrução da ilha manda para o trabalho ativo mais recente.
- **Um de cada vez:** uma trava por diretório de trabalho; um segundo `give` ou `say` espera o primeiro acabar.
- **Em paralelo (decisão minha):** só quando o usuário pedir.
  - `--parallel` cria uma worktree por bot (no OpenCode, o próprio `--worktree`; nos outros, `git worktree add`);
  - o comando volta na hora, sem esperar o bot;
  - as respostas são recolhidas com `rice-bot wait [<bot>…]`, que também acusa falhas;
  - juntar fica com o maestro, como um merge comum.
- **Falha para a cadeia:**
  - código de saída diferente de 0, tempo esgotado (padrão 15 min por passo), resposta vazia ou erro de login detectado na saída → `rice-bot` sai com código diferente de 0 e uma mensagem curta, sem passar nada adiante;
  - o maestro tem que parar e avisar o usuário.
- **Perfis de permissão** (traduzidos para as flags de cada agente):
  - `ler`: só leitura;
  - `editar`: edita arquivos no diretório do trabalho;
  - `editar+comandos`: idem e roda uma lista de comandos permitidos, escrita por bot, por exemplo `python3 -m pytest`, `npm test`.
- **Teto e redução por tarefa (decisão minha):**
  - o `bots.toml` dá o teto de cada bot; o inicial dos quatro é `editar+comandos`;
  - cada tarefa pode só baixar esse teto, nunca subir: o maestro passa o perfil conforme o papel que o usuário deu (revisor → `ler`), ou o usuário diz na instrução;
  - assim o maestro restringe, mas nunca libera nada.

  O que passa do perfil vira pedido de permissão. **Ninguém aprova por ninguém.**
- **Pedido de permissão de bot (decisão do usuário):**
  - vai **sempre** para o cartão da ilha, onde quer que o usuário esteja olhando. Os bots não têm terminal, e a regra "vai para onde eu olho" mandaria `ask`, que para um bot sem janela é uma negação silenciosa;
  - a regra antiga continua valendo para as sessões que o usuário abre à mão;
  - o `rice-bot` marca as execuções dele, por exemplo com uma variável de ambiente que os hooks repassam, e a ilha reconhece essa marca;
  - um pedido **negado, ou sem resposta em 10 min, conta como falha**: o `rice-bot` sai com código diferente de 0 e diz qual permissão foi negada, a cadeia para e o maestro avisa o usuário;
  - a negação é detectada em cada agente. O Claude devolve as negações no JSON; nos outros, o construtor confere.
- **Avisos para a ilha** pelo mesmo socket, com tipos novos:
  - `bot_state`: bot, estado, tarefa;
  - `bot_say`: bot, texto, para quem.

  O texto é limitado e tratado como não confiável, como hoje.

### Arquivo de conversas no Obsidian, e a Caixa

- **O arquivo é o cofre do Obsidian** (decisão do usuário), numa pasta `Bots/` no cofre do `perfil.toml` (sem cofre: `~/.local/state/rice/bots/notas`), criada 0700:
  - só o `rice-bot` escreve nela; os bots não;
  - nada sai da máquina. Se um dia o usuário sincronizar o cofre, as conversas vão junto.
- **Notas e links (proposta minha)**, para o grafo mostrar quem fez o quê:
  - `Bots/Trabalhos/<AAAA-MM-DD> <assunto>.md`: uma por trabalho, com a conversa inteira (tarefas, falas, instruções pela ilha, pedidos de permissão e respostas, falhas, resultado). Liga para o projeto, para cada bot que falou e para as decisões;
  - `Bots/Projetos/<nome da pasta>.md`: uma por pasta de trabalho, para juntar os trabalhos do mesmo projeto;
  - `Bots/Equipe/<Nome>.md`: uma por bot, com agente e personagem; os trabalhos aparecem nela pelos links de volta do próprio Obsidian;
  - `Bots/Decisões/<frase curta>.md`: uma por decisão, criada quando o maestro chama `anotar_decisao`; liga para o trabalho e para os bots envolvidos.
- Texto de bot é tratado como não confiável: entra como citação, e o nome de cada nota é limpo dos caracteres de link e de caminho.
- **A Caixa é a porta de entrada do cofre**, e um bot como os outros, para não criar um mecanismo novo:
  - agente padrão: Claude Haiku, que é barato;
  - perfil `ler`;
  - pasta de trabalho: o cofre inteiro. Ela lê também as notas do próprio usuário, quando houver, e não escreve nada.

  O maestro chama a Caixa com `dar_tarefa("caixa", "o que decidimos sobre o parser?")`, e o usuário pode falar com ela pela caixa de instrução da ilha. A Caixa segue os `[[links]]` e responde com um resumo, citando as notas de onde tirou cada coisa, como `[[2026-12-19 parser]]`.
- **Personagem da Caixa (proposta minha):** uma caixa de arquivo no mesmo estilo 3D, com olhos vivos. O construtor desenha, ou o usuário gera sem olhos.

### A camada MCP (`rice/bin/rice-bots-mcp`, stdio, sem SDK)

- **Ferramentas:**
  - `listar_bots`;
  - `dar_tarefa(bot, tarefa, perfil?, paralelo=false)`;
  - `mandar_mensagem(bot, mensagem)`;
  - `aguardar(bots?)`;
  - `ver_trabalho()`;
  - `anotar_decisao(titulo, decisao, bots?)`: cria a nota da decisão no cofre;
  - só no modo remoto: `liberar_permissao(pedido, bot, ferramenta, comando)` e `negar_permissao(pedido)`.

  Cada uma chama o fluxo direto, no mesmo processo, e devolve a fala do bot. Falha volta como erro da ferramenta.
- **As instruções do servidor dizem ao maestro:**
  - citar cada fala de bot no chat, inteira, no formato "Nome: …";
  - seguir só a divisão de papéis que o usuário deu;
  - parar e perguntar quando uma ferramenta falhar;
  - nunca aprovar permissão por um bot;
  - anotar com `anotar_decisao` cada decisão que o usuário tomar;
  - no modo remoto, quando um bot pedir permissão, chamar `liberar_permissao` com os dados exatos do pedido; se o usuário recusar, chamar `negar_permissao`.
- **Registro:** `claude mcp add rice-bots …` e `codex mcp add rice-bots -- …`, no escopo do usuário.
- **Só o maestro recebe esse MCP.** Os bots rodam sem ele, para que um bot não comande outro.

### O maestro e o modo remoto (decisão do usuário: opção B)

- **`rice-maestro [claude|codex] [--remoto] [pasta]`** abre o maestro no terminal com a marca `RICE_MAESTRO=1`, que os hooks e o servidor MCP herdam. É essa marca que diz "esta sessão é o maestro" para a voz e para o modo remoto. Abrir o `claude` à mão continua funcionando, só sem voz e sem modo remoto.
- **`--remoto`**, só com o Claude: abre com `claude --remote-control "Maestro"` e marca `RICE_REMOTO=1`. O usuário segue a conversa e responde pelo app do Claude no celular.
- **Pedido de permissão de bot no modo remoto:**
  1. o servidor MCP do maestro abre um socket só dele em `$XDG_RUNTIME_DIR` (0600) e passa o caminho aos bots por uma variável de ambiente; o `rice-island-emit` manda os pedidos de permissão para esse caminho quando a variável existe, no mesmo formato de linha da ilha;
  2. o bot fica esperando, e `dar_tarefa` (ou `aguardar`) volta ao maestro na hora com, por exemplo, "Eugenio quer rodar `npm test -- --watch` (pedido a1b2)";
  3. o maestro chama `liberar_permissao(pedido, bot, ferramenta, comando)`. Uma regra `ask` nas configurações do Claude obriga o Claude a perguntar ao usuário antes dessa ferramenta, em qualquer modo, e a pergunta chega ao celular mostrando o bot e o comando;
  4. se o usuário aprova, o servidor confere que bot, ferramenta e comando batem com o pedido real; se não batem, nada é liberado e a ferramenta dá erro;
  5. se o usuário recusa, o maestro chama `negar_permissao`. Sem resposta em 10 min, ou se o maestro fecha, conta como negado, e a cadeia para, como na ilha;
  6. depois da resposta, o maestro chama `aguardar(bot)` para receber o resto do passo.
- **Por que é seguro:** a regra `ask` vale mesmo nos modos automático e "pular permissões"; nem o "sempre permitir" nem o classificador passam por cima dela; no modo "não perguntar" a ferramenta é negada. O maestro nunca aprova sozinho: só a resposta do usuário à pergunta do Claude faz a ferramenta rodar.
- Fora do modo remoto, nada muda: o pedido vai para o cartão da ilha. No modo remoto, a ilha mostra o anel de "esperando você" no bot, sem cartão.
- **Pasta de trabalho proibida (decisão minha):** o `rice-bot` recusa trabalhar em `~` ou numa pasta que contenha a pasta de estado dos bots. Assim um bot com perfil `editar` nunca escreve onde ficam os trabalhos e os pedidos.

### Voz (decisão do usuário: falar, e ouvir só o maestro)

- **Falar:** um botão de microfone na ilha chama `rice-maestro falar`, que põe o foco na janela do maestro e liga ou desliga a gravação do Superwhisper. O texto cai no prompt do maestro, e o usuário confere e manda. O atalho do próprio Superwhisper continua valendo em qualquer janela; no celular, vale o ditado do teclado.
- **Ouvir:** quando o maestro termina uma resposta, o hook do Claude (evento `Stop`, só com a marca `RICE_MAESTRO`) passa o texto para `rice-maestro dizer`, que fala com o Piper sem prender o hook.
  - Lê só a prosa: pula blocos de código, tabelas e links, e troca caminho de arquivo por "um arquivo";
  - uma fala nova corta a anterior; um botão na ilha, ou `rice-maestro calar`, cala na hora;
  - liga e desliga por um botão na ilha, e a escolha fica guardada. Fica desligada no modo remoto, porque o usuário não está perto do PC (decisão minha);
  - no Codex, pelo `notify` dele, que entrega a última mensagem. Fica sem teste até o usuário ter acesso.
- Os bots não falam.

### Ilha

- **Pílula:** as cabecinhas dos bots ativos, com os olhos vivos.
- **Palco:** ao abrir, a ilha desce e mostra a equipe:
  - em grade de 2 colunas, cada personagem com o balão ao lado, no estilo da referência: borda e selo "BOT" na cor do bot, "Nome · BOT · papel" e a fala ou ação atual;
  - quando o bot está esperando o usuário, um anel aparece em volta dele;
  - quando o bot está livre, ele fica apagado.
- **Botões do maestro no topo do Palco:** microfone (falar) e voz (liga, desliga e, enquanto fala, cala).
- **Olhos vivos:** desenhados pela ilha por cima do rosto, nos estilos `dots`, `arcs` e `pills`. Estados: parado, pensando, trabalhando, falando, esperando você, travado e feliz no fim. Respeitam o "reduzir movimento".
- **Caixa "Mandar instrução para <bot>":**
  - chama `rice-bot say`;
  - se o bot estiver ocupado, a mensagem entra na fila e roda quando o passo atual acabar;
  - `ver_trabalho` mostra ao maestro o que o usuário mandou pela ilha.
- **Botão "+":** um formulário com:
  - nome e cor;
  - imagem do rosto (escolher arquivo). Decisão minha: a imagem tem que vir sem olhos, como o usuário vai gerar. O formulário tem um botão "tirar fundo", que remove o fundo a partir dos cantos com o ImageMagick já instalado;
  - estilo dos olhos, e os olhos arrastados até o lugar na prévia, que já mostra os olhos vivos;
  - agente e, no OpenCode, provedor e modelo;
  - perfil de permissão;
  - botão **Entrar**, que abre um terminal com o login do provedor (por exemplo `opencode auth login`). O usuário digita a chave ou entra na conta; Claude nunca toca nela.

  Grava no `bots.toml`.
- **Bots novos (Grok, DeepSeek, Kimi, Qwen, Perplexity, modelo local)** entram pelo OpenCode, que fala com vários provedores e com modelos locais (Ollama, LM Studio). Um adaptador só. CLIs próprias (Qwen Code, Kimi) ficam para depois.

## O que fica para o construtor

- As flags exatas de cada perfil de permissão em cada agente. Conferir rodando de verdade, porque regras de comando composto pegaram no teste.
- Como o agy se comporta quando pede permissão no modo `-p`. No rice base ele não manda pedido à ilha.
- Quais provedores o OpenCode aceita, para preencher a lista do "+". Confirmar a Perplexity.
- Como ligar a sessão de uma execução ao bot na ilha: os hooks mandam agente e sessão, e o `rice-bot` conhece o id de sessão.
- O esquema exato dos eventos `bot_state` e `bot_say`, e o layout em QML do Palco e do formulário.
- O subconjunto do protocolo MCP (initialize, tools/list, tools/call), testado com um cliente falso e depois com o Claude e o Codex de verdade.
- O formato JSON de entrada e de resposta do `--permission-prompt-tool` do Claude. A documentação só mostra o do SDK; conferir rodando, no primeiro passo da construção.
- Conferir que nenhum plugin com ação própria (`tool.check`) aprova por cima da regra `ask`.
- Se `superwhisper record` cola o texto na janela em foco; se não, colar com o que já houver na máquina.
- Onde o hook `Stop` do Claude entrega o texto da última resposta: num campo próprio ou no arquivo da conversa.
- O comando exato do Piper e da saída de áudio, e qual voz pt-BR soa melhor. Se nenhuma soar bem, voltar ao usuário antes de trocar de modelo.
- O assunto no nome da nota do trabalho, tirado da primeira tarefa, curto e limpo.

## Como saber que deu certo

- Testes de unidade para:
  - ler o `bots.toml`;
  - montar o comando de cada agente por perfil;
  - detectar falha (incluindo o erro de login do agy visto no teste);
  - a trava de um de cada vez;
  - a fila de mensagens da ilha;
  - o protocolo MCP com um cliente falso;
  - a conferência do `liberar_permissao` (pedido trocado dá erro);
  - a limpeza do texto para a voz;
  - os nomes e os links das notas do cofre.
- Uma rodada de verdade com o maestro Claude: "Claudio escreve, Eugenio revisa, Otavio testa", com as falas citadas no chat e os balões na ilha.
- O maestro Codex e o Gepeto são construídos, mas **ficam sem teste de verdade com a CLI do Codex**. O comando que eles usam é coberto por testes de unidade.
- Um bot que falha (agy deslogado) para a cadeia, e o maestro avisa.
- Um pedido de permissão de bot aparece no cartão da ilha, mesmo com o foco no terminal do maestro. Negar para a cadeia.
- Um trabalho vira notas no cofre, e o grafo do Obsidian mostra trabalho, projeto, bots e decisões ligados. Num trabalho novo, a Caixa responde "o que fizemos no trabalho anterior?" citando as notas.
- Pelo celular: maestro aberto com `--remoto`, um bot pede permissão, a pergunta chega ao app com o bot e o comando; aprovar libera, recusar para a cadeia.
- Voz: o botão de microfone da ilha põe o texto no prompt do maestro; o maestro responde em voz natural, sem ler código, e o botão cala na hora.
- Um bot criado pelo "+" (por exemplo, um modelo local ou um provedor do OpenCode) aparece no Palco e responde a uma tarefa.
