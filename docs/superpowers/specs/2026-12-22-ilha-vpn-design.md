# Ilha: aba de VPN

## Intenção

Uma aba dentro da ilha para adicionar, configurar, ligar e desligar VPNs,
e mexer na configuração de cada uma rápido. Tipos pedidos: WireGuard, OpenVPN e Tailscale.
Segue a regra da ilha: cada função é um monitor completo de configuração daquela coisa.

## Metas

- Ver todas as VPNs, qual está ligada, e ligar/desligar cada uma com um toque.
- Adicionar uma VPN a partir de um arquivo (`.conf` do WireGuard, `.ovpn` do OpenVPN), escolhido no
  seletor de arquivos do sistema ou colado da área de transferência.
- Mudar os campos comuns ali mesmo (servidor, endereço, DNS, rotas, ligar sozinha).
- "Editar como texto": a conf inteira num editor, para o que os campos não cobrem; ao salvar, vale.
- Tailscale: estado, ligar/desligar, aparelhos da rede, nó de saída, e "Entrar" que abre o login no navegador.
- Esquecer uma VPN (pede confirmação, como as outras ações irreversíveis da ilha).

## Fora do escopo

- Kill switch, túnel dividido por aplicativo, ligar sozinha ao entrar numa rede específica.
- Outros tipos (Cisco/AnyConnect, IPsec, ZeroTier, NetBird).
- Criar servidor de VPN ou gerar chaves novas.
- Indicador de VPN na pílula da ilha (a lista lateral mostra o estado; pílula fica para depois).

## O que não pode acontecer (antimetas)

- Chave privada, senha ou chave pré-compartilhada numa linha de comando (argv), num log, num texto
  da ilha, ou num arquivo legível por mais tempo que o necessário. Os bots leem a pasta pessoal.
- A ilha travar ou mentir o estado: ela mostra o que o NetworkManager e o `tailscale` dizem, não o
  que ela pediu.
- Precisar de senha de root no uso do dia a dia.

## Restrições

- Rede é do NetworkManager. Nessa plataforma, a sessão do usuário costuma poder mudar conexões sem
  senha (ver "Segredos e bots"). WireGuard e OpenVPN viram conexões do NM; tudo por `nmcli` em listas de argv.
- Tailscale não é do NM: o serviço `tailscaled` e o CLI `tailscale`.
- Instalar (com o sim do usuário): `openvpn` + `networkmanager-openvpn` (0,9 MB), `tailscale` (12,5 MB),
  todos do `extra` do Arch. Duas ações com sudo, que o usuário roda no terminal uma vez:
  `systemctl enable --now tailscaled` e `tailscale set --operator=$USER` (para a ilha controlar
  o Tailscale sem sudo). A aba explica isso quando o Tailscale não está pronto.
- Desenho segue `.impeccable/design-full.md` (modo Operate), com as peças que a ilha já tem:
  `Page`, `PageHeader`, `ListRow`, `SettingRow`, `SwitchRow`, `Switch`, `Ghost`, `AccentButton`, `Note`.
- Nunca editar `/usr/share/omarchy/`.

## Abordagens

1. **O arquivo é a VPN** — cada VPN é seu `.conf`/`.ovpn` numa pasta privada; "editar" abre o
   arquivo e a ilha reimporta ao salvar. Mais simples, mas a chave fica num arquivo da pasta pessoal,
   que os bots leem.
2. **O NetworkManager guarda; a ilha mostra os campos** (escolhida) — importa uma vez; os
   segredos ficam com o NM, fora de arquivos soltos na pasta pessoal (mas qualquer processo da sessão,
   bots inclusive, pode pedi-los ao NM; ver "Segredos e bots"); campos na aba; "editar como texto" monta a conf na
   hora e reimporta. Mais trabalho, mais seguro, e é o monitor completo que a ilha pede.

## Como funciona (decidido)

**Motor: `rice/bin/rice-vpn`** (Python, como `rice-bot`), saída JSON, testado em `rice/tests/`:
- `lista` → VPNs do NM (tipo wireguard ou vpn/openvpn) com nome, tipo, ligada, ligar sozinha, e o
  Tailscale (instalado, serviço ativo, operador ok, logado, ligado, nó de saída, aparelhos).
- `ligar NOME` / `desligar NOME`; `tailscale ligar|desligar|saida NO|entrar`.
- `importar ARQUIVO [--nome N]` → `nmcli connection import type wireguard|openvpn file …`.
- `campos NOME` → os campos editáveis em JSON, **sem segredos** (só "guardada: sim/não").
- `mudar NOME CAMPO VALOR` → `nmcli connection modify` só nos campos da lista branca.
- `texto NOME` / `aplicar NOME ARQUIVO` → o "editar como texto" (abaixo).
- `esquecer NOME`.

**Campos na aba:**
- WireGuard: servidor (endpoint do peer), endereço, DNS, rotas (AllowedIPs), chave pública do
  servidor, keepalive, MTU, ligar sozinha. Chave privada: nunca mostrada; "Trocar chave" é um
  campo de senha.
- OpenVPN: servidor (remote), usuário, DNS, ligar sozinha. Senha: campo de senha.
- Segredo digitado vai ao NM sem passar por argv (stdin do `nmcli --ask`, ou arquivo 0600 em
  `$XDG_RUNTIME_DIR` apagado logo em seguida — o construtor escolhe o que o `nmcli` aceitar).

**Editar como texto:** a ilha monta a conf num arquivo 0600 em `$XDG_RUNTIME_DIR`, com os segredos
trocados por `(guardada)`, e abre no editor de terminal do Omarchy. Quando o editor fecha, `aplicar`
reimporta com o mesmo nome; onde estiver `(guardada)`, o segredo antigo é mantido. O arquivo é
apagado depois. Se a conf não importar, nada muda e a aba mostra o erro do `nmcli`.

**Aba (`PageVpn.qml`):** entra no grupo de rede, depois do Wi-Fi. Valor na lista lateral: nome da
VPN ligada, ou "desligada". Topo: VPNs com o switch de cada uma; abaixo, "Adicionar" (arquivo /
colar); tocar numa VPN abre os campos dela, "Editar como texto" e "Esquecer". Bloco do Tailscale
separado, com o passo que falta quando não está pronto (instalar, ligar o serviço, entrar).
Atualiza o estado por `nmcli monitor`/polling curto enquanto a aba está aberta.

## Segredos e bots

Limitação da plataforma: um processo que roda como o usuário da sessão pode ler os segredos que o
NetworkManager guarda para ele (`nmcli -s connection show`) e os arquivos 0600 de `$XDG_RUNTIME_DIR`.
Os bots são processos assim. O import do `.ovpn` também separa chaves embutidas em arquivos na pasta
pessoal. Esconder os segredos dos bots exige rodá-los como outro usuário ou numa caixa de areia, o
que é outro projeto. Este desenho garante: nada em argv, log, texto da ilha ou arquivo temporário que
dure; não garante que um bot decidido não consiga a chave.

Ligar é um `nmcli connection up`, sem caixa de pergunta na ilha: VPNs que pedem código a cada
conexão ficam fora.

## Para o construtor decidir

- Como passar segredos ao `nmcli` sem argv (dentro da restrição acima).
- Intervalo de atualização e se usa `nmcli monitor`.
- Mapear `.ovpn` com certificados embutidos (o import do NM já separa os arquivos).
- Textos e ícones, dentro do sistema de desenho.
