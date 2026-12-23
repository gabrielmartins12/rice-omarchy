# Ilha completa: lista lateral e uma página por função

Data: 2026-12-20. Base: esboço aprovado "Ilha refinada" (C1 Agora, C2 Wi-Fi, C3 Som, C4 Tela, C5 Bots, C6 Pílula), mundo Painel. Os arquivos do esboço não estão no repositório.

## Por quê

Toda função da ilha é a configuração completa daquela coisa: clicar em Wi-Fi, Som ou Tela abre a configuração inteira daquilo, não só um interruptor. Hoje o painel tem 4 abas (Bots, Agentes, Mídia, Ajustes) e Ajustes é uma lista curta de controles. A aba Agentes já virou só o monitor de consumo das LLMs dos bots, como o usuário pediu.

## Metas

- Painel de 900 × 600 px que desce da pílula: lista lateral de 210 px à esquerda, página à direita.
- Ordem da lista: Agora | Bots, Agentes, Mídia | Wi-Fi, Bluetooth, Som, Tela, Energia | Avisos, Clima e hora, LocalSend, Sistema. Separadores entre os grupos.
- Cada item mostra à direita um valor curto quando ele sai de graça (sem rodar comando): SSID, aparelho Bluetooth, volume, número de telas, quantos avisos, quantos bots esperam, maior limite usado das LLMs, "tocando".
- Uma página completa por item, usando os mesmos serviços e comandos que os painéis do Omarchy usam.
- IPC `rice.island`: novo `page(id)`; `bots`, `agents`, `media`, `settings`, `toggle`, `newBot` continuam (settings abre Agora).

## Não-metas

- Não reimplementar o que o Omarchy já faz fora da ilha: OSD de volume e brilho continua o do Omarchy (a pílula não vira barra de volume).
- LocalSend não recebe pela pílula (o app não tem API local para aceitar ou recusar; o próprio app mostra o pedido).
- "Download concluído" na pílula fica de fora (não há fonte de dado).
- "Gravando a tela" na pílula fica de fora: o indicador do Omarchy na barra já mostra e para a gravação.
- Horário da luz noturna e relógios do mundo ficam de fora desta rodada (o Omarchy só liga e desliga; agenda exige perfis no `hyprsunset.conf`).
- Sem lista de sessões de agentes: a aba Agentes é só consumo (pedido do usuário). Os avatares na pílula continuam.

## Anti-metas (falharia mesmo funcionando)

- Uma página que só repete o interruptor que já existia.
- A ilha travar um agente ou roubar o teclado de quem está digitando.
- Senha de Wi-Fi aparecendo em log, argv visível ou texto da ilha.
- Mudança de tela que deixa o monitor preto sem volta.

## Restrições

- Nunca editar `/usr/share/omarchy/` (ler pode). Reaproveitar componentes `qs.Ui` (Toggle, PanelSlider, Dropdown, ButtonGroup, Button, TextField, ConfirmDialog) em vez de criar controles.
- DESIGN.md vale onde o esboço diverge: um material (`rice.island` + fio de 1 px), sem sombra, peso 600, piso de opacidade 0,78, número que muda em mono com `tnum`, todo texto externo `Text.PlainText`, movimento por `Style.duration()` e `Style.easeOut`, menos de 300 ms.
- Comandos sempre como lista de argumentos (nunca texto interpolado em shell).
- Ações que não voltam (reiniciar, desligar, sair, esquecer rede, esquecer aparelho) pedem confirmação com `ConfirmDialog`.

## Abordagens consideradas

1. **Encaixar os painéis prontos do Omarchy dentro da ilha.** Impossível sem copiar: cada um é um pop-up `KeyboardPanel` preso ao seu botão da barra.
2. **Cada item da lista abre o painel pronto do Omarchy.** Barato, mas não é o front aprovado: o painel abriria em outro lugar, com outra forma.
3. **Páginas próprias sobre os mesmos serviços e comandos (escolhida).** Segue o esboço, reaproveita a lógica testada do Omarchy (serviços do Quickshell e comandos `omarchy-*`), e cada página é um arquivo pequeno.

## Decisões de forma (onde esboço e DESIGN.md divergem)

- Tamanhos de letra pelos tokens do Omarchy: título da página `heading` (16), título de bloco `title` (14), texto `body` (12), secundário `bodySmall` (11). Peso 600, não 700–800.
- Destaque só na ação principal de cada página e no ponto de "bot esperando" da lista.
- Ladrilhos rápidos da Agora: o corpo abre a página, o interruptor liga e desliga.
- Tema, fonte, animações, versão e atualização ficam em Sistema. Girar tela vai para Tela.
- A página Bots é o Palco que já existe (`BotsTab.qml`, aprovado antes), só ajustado à largura nova.
- Teclado: Tab e Shift+Tab passam de página, Esc fecha, como hoje.

## Páginas

- **Agora:** data e clima no cabeçalho; mídia compacta (capa, título, anterior/tocar/próximo); 4 ladrilhos (Wi-Fi, Bluetooth, Luz noturna, Não perturbe); volume e brilho; faixa dos bots com quem espera e "Ver pedido".
- **Bots:** o Palco atual.
- **Agentes:** monitor de consumo (pronto).
- **Mídia:** capa grande, título, artista, progresso com busca, anterior/tocar/próximo, aleatório e repetir quando o player aceita, escolha do player, saída de áudio.
- **Wi-Fi:** interruptor geral; rede atual com sinal, faixa, IP e Desconectar; redes por perto (sinal, cadeado, faixa) com Procurar de novo; escolher rede com senha abre o campo de senha na própria linha (o usuário digita), Conectar e Cancelar; redes salvas com Esquecer.
- **Bluetooth:** interruptor geral; aparelhos conectados e pareados (nome, tipo, bateria) com Conectar, Desconectar, Esquecer; Procurar aparelhos e parear.
- **Som:** saída (lista com escolha e volume), entrada (lista, ganho, silenciar), volume por app com silenciar, Silenciar tudo.
- **Tela:** cada monitor (nome, modelo, resolução, taxa, escala, rotação), brilho por monitor; luz noturna liga e desliga e temperatura.
- **Energia:** perfil de energia; uso de CPU, memória e temperatura; bloquear ao ficar parado e suspender ligados ou não; bloquear, sair, reiniciar e desligar (os três últimos com confirmação). Bateria só se existir.
- **Avisos:** Não perturbe; histórico das últimas 24 h (app, título, texto, hora), só leitura, porque o Omarchy não expõe como apagar itens; "Fechar os da tela".
- **Clima e hora:** clima agora e próximos dias pela mesma fonte do Omarchy; calendário do mês; fuso atual com Mudar fuso.
- **LocalSend:** aberto ou fechado; Abrir LocalSend; Enviar arquivo, pasta ou área de transferência (`omarchy share`).
- **Sistema:** estilo (temas "Rice *"), fonte, animações liga e desliga, versão do Omarchy e atualização disponível com Atualizar (abre o terminal com `omarchy update`).

## Testes

- Lógica pura (lista lateral, valores dos itens, leitura das saídas dos comandos, ordenação de redes e aparelhos) em JS testado com `node --test`, como `Model.js`.
- Backend novo em Python, se houver, testado com `unittest`, sem tocar a configuração real.
- Cada página conferida por captura de tela com o painel aberto por IPC, devolvendo o foco depois.

## Fica para quem constrói

Nomes de arquivos, divisão em componentes pequenos e o texto exato dos rótulos (pt-BR e en), dentro das regras acima.
