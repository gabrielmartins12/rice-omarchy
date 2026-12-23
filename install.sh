#!/usr/bin/env bash
# Liga o rice deste clone a uma máquina com Omarchy. Pode rodar de novo quando quiser (ex.: depois de um git pull).
set -euo pipefail

uso() {
  cat <<'FIM'
Uso: ./install.sh [--yes] [--bots <arquivo>] [--mundo <nome>]
     ./install.sh --uninstall [--yes]

  --yes       aceita pacotes, agentes e voz sem perguntar; nunca apaga nada
  --bots      começa com a sua equipe em vez da de exemplo (só se ainda não houver uma)
  --mundo     tema a aplicar: rice-vidro, rice-bonde, rice-noren, rice-painel ou rice-grafite
  --uninstall tira o rice; perfil, temas e backups só saem se você disser sim
FIM
}

AQUI=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
CFG=${HOME:?}/.config/omarchy
HYPR=$HOME/.config/hypr
SHELL_JSON=$CFG/shell.json
PERFIL=${RICE_PERFIL:-$HOME/.config/rice-omarchy}
CODEX=${CODEX_HOME:-$HOME/.codex}
OPENCODE=$HOME/.config/opencode
ESTADO=$HOME/.local/state/rice/instalador # o que as próximas execuções precisam saber
INSTALAR=(python3 "$AQUI/rice/tools/instalar.py")
PLUGINS=(rice-island rice-windowcontrols rice-hotcorners rice-overview rice-desktop)
TS=$(date +%Y%m%d-%H%M%S)
export OMARCHY_SHELL_IPC_TIMEOUT=10s # o padrão são 2 s, pouco para uma máquina lenta

SIM=0 TIRAR=0 BOTS='' MUNDO=''
PASSO='' FEITOS=() PENDENTE=() FICOU=()
HYPR_DESFAZER=0 SHELL_VIVO=0 HYPR_VIVO=0 TERMINAL=0 SHELL_GUARDADO=0
declare -A TEMA_MUDOU=()

falha() { echo "install.sh: $*" >&2; exit 1; }
pendente() { PENDENTE+=("$*"); echo "  ! $*"; }

# --- perguntas ----------------------------------------------------------------

# Deixa a resposta em RESPOSTA; vazia = o padrão.
perguntar() {
  RESPOSTA=''
  if ((TERMINAL)); then read -r -p "  $1 " RESPOSTA </dev/tty || RESPOSTA=''; fi
}

confirma() { # pergunta; o padrão é não
  if ((!TERMINAL)); then echo "  $1 Sem terminal: fica 'não'."; return 1; fi
  perguntar "$1 [s/N]"
  [[ ${RESPOSTA,,} =~ ^(s|sim|y|yes)$ ]]
}

sim() { ((SIM)) || confirma "$1"; }          # pacotes, agentes e voz
sim_apagar() { ((!SIM)) && confirma "$1"; }  # o --yes nunca vale para isto

# --- arquivos -----------------------------------------------------------------

existe() { [[ -e $1 || -L $1 ]]; }

nome_livre() { # caminho: imprime um caminho.bak.<hora> que não existe
  local b=$1.bak.$TS
  while existe "$b"; do b+=-1; done
  printf '%s' "$b"
}

guardar() { [[ ! -e $1 ]] || cp -p -- "$1" "$(nome_livre "$1")"; }

guardar_shell() { ((SHELL_GUARDADO)) || guardar "$SHELL_JSON"; SHELL_GUARDADO=1; }

nosso() { # alvo destino: o destino já leva ao alvo (ou é o nosso link, quebrado)
  [[ $2 -ef $1 || (-L $2 && $(readlink -- "$2") == "$1") ]]
}

ligar() { # alvo destino caminho-do-backup
  if nosso "$1" "$2"; then return; fi
  mkdir -p -- "$(dirname -- "$2")"
  if existe "$2"; then
    local b
    b=$(nome_livre "$3")
    mv -T -- "$2" "$b"
    echo "  $2 já existia; guardei em $b"
  fi
  ln -s -T -- "$1" "$2"
}

desligar() { # alvo destino caminho-do-backup
  if [[ -L $2 ]] && nosso "$1" "$2"; then
    rm -- "${2:?}"
  elif existe "$2"; then
    FICOU+=("$2 (não é deste clone)")
  fi
  local baks=("$3".bak.*)
  existe "$2" || ! existe "${baks[-1]}" || ! sim_apagar "Voltar ${baks[-1]} para $2?" || mv -T -- "${baks[-1]}" "$2"
}

# "alvo<TAB>destino<TAB>caminho-do-backup". O backup de um plugin não fica ao lado do destino: em plugins/ ele seria
# um segundo plugin com o mesmo id.
links() {
  local p
  printf '%s\t%s\t%s\n' "$AQUI/rice" "$CFG/rice" "$CFG/rice"
  for p in "${PLUGINS[@]}"; do printf '%s\t%s\t%s\n' "$AQUI/plugins/$p" "$CFG/plugins/$p" "$CFG/$p"; done
}

cada_link() { # ligar | desligar
  local lista linha alvo destino bak
  mapfile -t lista < <(links)
  for linha in "${lista[@]}"; do
    IFS=$'\t' read -r alvo destino bak <<<"$linha"
    "$1" "$alvo" "$destino" "$bak"
  done
}

backups() { # [opções do find]
  find -H "$CFG" "$HYPR" "$HOME/.claude" "$CODEX" "$HOME/.gemini/config" "$OPENCODE" "$HOME"/.claude.json.bak.* \
    -maxdepth 1 -name '*.bak.*' "$@" 2>/dev/null | sort -u || true
}

# --- passos, resumo e saída ---------------------------------------------------

passo() { # nome função
  PASSO=$1
  echo "== $1"
  "$2"
  FEITOS+=("$1")
}

lista() { # título itens...
  (($# > 1)) || return 0
  echo "$1"
  shift
  printf '  - %s\n' "$@"
}

resumo() {
  local novos
  mapfile -t novos < <(backups -cnewer "$TMP/inicio")
  lista "Backups desta vez:" "${novos[@]}"
  lista "Ficou no lugar:" "${FICOU[@]}"
  lista "Ficou pendente:" "${PENDENTE[@]}"
}

desfazer_hypr() {
  local f
  HYPR_DESFAZER=0
  for f in bindings looknfeel; do
    if [[ ! -e $TMP/hypr/$f.lua ]]; then
      rm -f -- "${HYPR:?}/${f:?}.lua"
    elif ! cmp -s -- "$TMP/hypr/$f.lua" "$HYPR/$f.lua"; then
      cat -- "$TMP/hypr/$f.lua" >"$HYPR/$f.lua" # cat: se for um link, continua link
    fi
  done
  hyprctl reload >/dev/null 2>&1 || true
  echo "  bindings.lua e looknfeel.lua voltaram a ser como eram." >&2
}

ao_sair() {
  local codigo=$?
  trap '' INT TERM HUP # um segundo Ctrl+C não pode cortar a volta dos arquivos
  set +e
  ((!HYPR_DESFAZER)) || desfazer_hypr
  if ((codigo)) && [[ -n $PASSO ]]; then
    {
      echo "Parou em: $PASSO"
      lista "Já feito:" "${FEITOS[@]}"
      resumo
      echo "Pode rodar de novo: o que já foi feito não se repete."
    } >&2
  fi
  rm -rf -- "${TMP:?}"
}

# --- shell do Omarchy ---------------------------------------------------------
# O shell guarda o shell.json na memória e o regrava inteiro, um pouco depois de responder. Por isso cada
# mudança espera aparecer no arquivo antes da seguinte; é o arquivo que diz se deu certo, porque a resposta
# do shell pode passar do prazo com o pedido já feito.

esperar() { # comando...: até uns 5 s
  local i
  for ((i = 0; i < 50; i++)); do
    if "$@"; then return 0; fi
    sleep 0.1
  done
  return 1
}

tem_shell_json() { grep -q '[^[:space:]]' "$SHELL_JSON" 2>/dev/null; } # vazio, para o Omarchy, é como não haver
entrada() { # id: imprime a entrada; 3 = não há; outro erro = não deu para ler
  tem_shell_json || return 3
  "${INSTALAR[@]}" entry-get "$SHELL_JSON" "$1"
}
presente() { entrada "$1" >/dev/null 2>&1; }
ausente() {
  local codigo=0
  entrada "$1" >/dev/null 2>&1 || codigo=$?
  ((codigo == 3))
}
tem_chave() { entrada "$1" 2>/dev/null | jq -e --arg k "$2" 'type == "object" and has($k)' >/dev/null; }

shell_pronto() { # diz o que falta fazer e devolve 1 se não dá para mexer na barra agora
  local erro codigo=0
  if ((!SHELL_VIVO)); then
    pendente "O shell do Omarchy não está rodando: a barra e os plugins ficaram como estavam. Entre na sessão e rode de novo."
    return 1
  fi
  erro=$(entrada rice.island 2>&1 >/dev/null) || codigo=$?
  if ((codigo == 0 || codigo == 3)); then
    if ! tem_shell_json || jq -e '.version == 1' "$SHELL_JSON" >/dev/null; then return 0; fi
    erro="$SHELL_JSON não tem \"version\": 1, e sem isso o Omarchy o ignora"
  fi
  pendente "$erro. Arrume o arquivo e rode de novo; a barra ficou como estava."
  return 1
}

conhecidos() {
  omarchy-shell shell listPlugins 2>/dev/null |
    jq -e '$ARGS.positional - [.[].id] == []' --args "${PLUGINS[@]/-/.}" >/dev/null 2>&1
}

ligar_plugin() { # id [seção]
  if presente "$1"; then return; fi
  guardar_shell
  omarchy plugin enable "$@" >/dev/null || true
  esperar presente "$1" || falha "o Omarchy não ligou o plugin $1"
}

desligar_plugin() { # id
  if ausente "$1"; then return; fi
  guardar_shell
  omarchy plugin disable "$1" >/dev/null || true
  esperar ausente "$1" || falha "o Omarchy não desligou o plugin $1"
}

na_memoria() { # id: a entrada de plugins[] como o shell a tem
  omarchy-shell shell listShellConfig 2>/dev/null |
    jq -cS --arg id "$1" '.plugins[]? | select(type == "object" and .id == $id)'
}

# O "omarchy bar set" só alcança widgets da barra; a entrada de um serviço é gravada no arquivo e o shell relê.
# Se uma regravação do shell passar por cima, grava de novo.
gravar_chave() { # id chave json
  local i erro='' quero
  for ((i = 0; i < 10; i++)); do
    if erro=$("${INSTALAR[@]}" entry-set "$SHELL_JSON" "$@" 2>&1); then
      quero=$(entrada "$1" | jq -cS .)
      omarchy-shell -q shell reloadConfig >/dev/null
      sleep 0.2
      if [[ $(na_memoria "$1") == "$quero" && $(entrada "$1" | jq -cS .) == "$quero" ]]; then return 0; fi
    fi
    sleep 0.2
  done
  pendente "Não consegui gravar \"$2\": $3 na entrada $1 de $SHELL_JSON. ${erro:-O shell passou por cima.} Ponha à mão."
}

# --- 1. conferir --------------------------------------------------------------

erros_hypr() {
  local e
  e=$(hyprctl configerrors)
  [[ ${e//[[:space:]]/} == noerrors ]] || printf '%s' "$e"
}

conferir() {
  local c v destino
  for c in omarchy omarchy-shell hyprctl pacman jq python3; do
    command -v "$c" >/dev/null || falha "falta o comando $c; isto é uma máquina com Omarchy?"
  done
  v=$(omarchy version) || falha "não consegui ler a versão do Omarchy"
  if [[ $v =~ ^([0-9]+)\.([0-9]+) ]]; then
    ((BASH_REMATCH[1] > 4 || (BASH_REMATCH[1] == 4 && BASH_REMATCH[2] >= 6))) ||
      falha "preciso do Omarchy 4.6 ou mais novo; aqui é o $v"
  elif [[ $v != dev* ]]; then
    falha "não entendi a versão do Omarchy: $v"
  fi
  [[ -e $HYPR/hyprland.lua ]] || falha "não achei $HYPR/hyprland.lua (a configuração do Hyprland em Lua)"
  while IFS=$'\t' read -r _ destino _; do
    [[ $AQUI/ != "$(readlink -m -- "$destino")"/* ]] ||
      falha "este clone está em $destino, que vai virar um link; mova-o para outra pasta (ex.: ~/.local/share/rice-omarchy)"
  done < <(links)
  if ((HYPR_VIVO)); then
    v=$(erros_hypr)
    [[ -z $v ]] || falha "o Hyprland já acusa erro na configuração; arrume antes de instalar (se for do rice, rode com --uninstall):
$v"
  fi
}

# --- 2. pacotes ---------------------------------------------------------------

pacotes() {
  local p faltam=()
  while IFS= read -r p; do
    [[ -z $p || $p == \#* ]] || pacman -Q -- "$p" >/dev/null 2>&1 || faltam+=("$p")
  done <"$AQUI/pacotes.txt"
  ((${#faltam[@]})) || return 0
  echo "  Faltam: ${faltam[*]}"
  if ! sim "Instalar com 'omarchy pkg add'?" || ! omarchy pkg add "${faltam[@]}"; then
    pendente "Sem estes pacotes, parte da ilha não funciona: omarchy pkg add ${faltam[*]}"
  elif [[ " ${faltam[*]} " == *" tailscale "* ]]; then
    pendente "Para usar o Tailscale: sudo systemctl enable --now tailscaled, e entre pela ilha."
  fi
}

# --- 3 e 4. perfil e links ----------------------------------------------------

monitores() { ((!HYPR_VIVO)) || hyprctl monitors -j | jq -r '.[].name'; }

cofre_existe() { # como o motor lê: ~ e caminho relativo partem do HOME
  local p=${1/#\~\//"$HOME/"}
  [[ $p == /* ]] || p=$HOME/$p
  [[ -d $p ]]
}

perfil() {
  local cofre='' monitor=''
  [[ -d $PERFIL ]] || mkdir -p -m 700 -- "$PERFIL"
  if [[ ! -e $PERFIL/bots.toml ]]; then
    cp -- "${BOTS:-$AQUI/bots.exemplo.toml}" "$PERFIL/.bots.novo"
    mv -- "$PERFIL/.bots.novo" "$PERFIL/bots.toml"
  elif [[ -n $BOTS ]]; then
    pendente "Já há uma equipe em $PERFIL/bots.toml; o arquivo do --bots não foi usado."
  fi
  if [[ -e $PERFIL/perfil.toml ]]; then return; fi
  if ((!SIM && !TERMINAL)); then
    echo "  Sem terminal: sem cofre e monitor automático; mude em $PERFIL/perfil.toml."
  elif ((!SIM)); then
    perguntar "Pasta do cofre do Obsidian (Enter = sem cofre):"
    cofre=$RESPOSTA
    if [[ -n $cofre ]] && ! cofre_existe "$cofre"; then
      perguntar "A pasta $cofre não existe. Escreva de novo (Enter = usar esta mesmo assim):"
      cofre=${RESPOSTA:-$cofre}
      cofre_existe "$cofre" ||
        pendente "A pasta do cofre não existe: $cofre. Os bots vão criá-la; se o caminho está errado, mude em $PERFIL/perfil.toml."
    fi
    echo "  Monitores: $(monitores | tr '\n' ' ')"
    perguntar "Monitor principal (Enter = automático):"
    monitor=$RESPOSTA
  fi
  python3 -I - "$AQUI/perfil.exemplo.toml" "$PERFIL/perfil.toml" "$cofre" "$monitor" <<'PY'
import json, os, sys, tomllib
exemplo, destino, *valores = sys.argv[1:]
texto = open(exemplo, encoding="utf-8").read()
novo = dict(zip(("cofre", "monitor_principal"), valores))
for chave, valor in novo.items():
    texto = texto.replace(f'{chave} = ""', f"{chave} = {json.dumps(valor, ensure_ascii=False)}", 1)
if tomllib.loads(texto) != novo:
    sys.exit("não consegui montar o perfil.toml com essas respostas")
with open(destino + ".novo", "w", encoding="utf-8") as f:
    f.write(texto)
os.replace(destino + ".novo", destino)
PY
}

ligar_codigo() { cada_link ligar; }

# --- 5. temas -----------------------------------------------------------------

mundos() {
  python3 -I -c 'import sys, tomllib
for m in tomllib.load(open(sys.argv[1], "rb")).values(): print(m["name"])' "$AQUI/rice/worlds.toml"
}

tema_atual() { cat -- "$HOME/.local/state/omarchy/current/theme.name" 2>/dev/null || true; }

gerar_temas() {
  local m dir bak erro=0
  declare -A copia=()
  # O gerador refaz a pasta inteira: o que alguém pôs lá (um papel de parede) não pode sumir.
  for m in "${MUNDOS[@]}"; do
    dir=$CFG/themes/$m
    [[ -d $dir ]] || continue
    bak=$(nome_livre "$CFG/$m")
    cp -a --reflink=auto -- "$dir/." "$bak"
    copia[$m]=$bak
  done
  python3 "$AQUI/rice/tools/make_themes.py" >/dev/null || erro=1
  for m in "${!copia[@]}"; do
    if diff -rq -- "${copia[$m]}" "$CFG/themes/$m" >/dev/null; then rm -rf -- "${copia[$m]:?}"; else TEMA_MUDOU[$m]=1; fi
  done
  ((!erro)) || falha "os temas não foram gerados"
}

escolher_tema() {
  local atual i padrao=rice-vidro
  atual=$(tema_atual)
  mkdir -p -- "$ESTADO"
  [[ -z $atual || $atual == rice-* ]] || printf '%s\n' "$atual" >"$ESTADO/tema-anterior"
  [[ ! -e $ESTADO/mundo ]] || padrao='' # já instalado: o padrão é não trocar
  if [[ -n $MUNDO ]]; then
    :
  elif ((SIM)); then
    MUNDO=$padrao
  elif ((!TERMINAL)); then
    echo "  Sem terminal: o tema fica o de agora."
  else
    for i in "${!MUNDOS[@]}"; do echo "  $((i + 1)). ${MUNDOS[i]}"; done
    perguntar "Tema (número; Enter = ${padrao:-deixar o de agora}):"
    MUNDO=$padrao
    if [[ $RESPOSTA =~ ^[1-9]$ && -n ${MUNDOS[RESPOSTA - 1]-} ]]; then MUNDO=${MUNDOS[RESPOSTA - 1]}; fi
  fi
  # Um tema em uso que acabou de mudar precisa ser aplicado de novo.
  if [[ -z $MUNDO && -n $atual && -n ${TEMA_MUDOU[$atual]-} ]]; then MUNDO=$atual; fi
  [[ -n $MUNDO ]] || return 0
  if [[ $MUNDO != "$atual" || -n ${TEMA_MUDOU[$MUNDO]-} ]] && ! omarchy theme set "$MUNDO"; then
    pendente "O tema não foi aplicado: omarchy theme set $MUNDO"
  else
    : >"$ESTADO/mundo"
  fi
}

temas() { gerar_temas; escolher_tema; }

# --- 6. barra e plugins -------------------------------------------------------

tirar_relogio() { # anota lugar e opções, para o --uninstall devolver igual
  local relogio
  case $(jq -r '.bar.position // "top"' "$SHELL_JSON") in left | right)
    pendente "O relógio ficou: a ilha precisa da barra em cima ou embaixo, e a sua está na lateral. Depois de mudar a barra, tire o relógio: omarchy plugin disable omarchy.clock"
    return ;;
  esac
  relogio=$(jq -c '[.bar.layout | to_entries[] | .key as $s | .value | to_entries[]
      | {secao: $s, lugar: .key, e: (.value | if type == "object" then . else {id: .} end)}
      | select(.e.id == "omarchy.clock")] | if length > 1 then "varios" else .[] | select(.secao == "center")
      | {lugar, opcoes: (.e | del(.id))} end' "$SHELL_JSON")
  if [[ $relogio == '"varios"' ]]; then
    pendente "Há mais de um relógio na barra; ficaram todos. A ilha já tem o dela: omarchy plugin disable omarchy.clock tira um."
  elif [[ -n $relogio ]]; then
    guardar_shell
    # devolvido pela metade por um --uninstall interrompido: a anotação que vale é a de antes
    [[ -e $ESTADO/relogio.voltando ]] || printf '%s\n' "$relogio" >"$ESTADO/relogio.json"
    desligar_plugin omarchy.clock
  fi
  rm -f -- "${ESTADO:?}/relogio.voltando"
}

devolver_relogio() {
  local ops i
  [[ -e $ESTADO/relogio.json ]] || return 0
  if ausente omarchy.clock; then
    : >"$ESTADO/relogio.voltando"
    ligar_plugin omarchy.clock center --index "$(jq .lugar "$ESTADO/relogio.json")"
  fi
  if [[ -e $ESTADO/relogio.voltando ]]; then # sem isto, o relógio que há é o do usuário
    mapfile -t ops < <(jq -r '.opcoes | to_entries[] | .key, (.value | tojson)' "$ESTADO/relogio.json")
    for ((i = 0; i < ${#ops[@]}; i += 2)); do
      if tem_chave omarchy.clock "${ops[i]}"; then continue; fi
      omarchy bar set omarchy.clock "${ops[i]}" "${ops[i + 1]}" --json >/dev/null || true
      esperar tem_chave omarchy.clock "${ops[i]}" || falha "não devolvi a opção ${ops[i]} do relógio"
    done
  fi
  rm -f -- "${ESTADO:?}/relogio.voltando" "${ESTADO:?}/relogio.json"
}

monitor_e_cantos() {
  local monitor cantos
  monitor=$(python3 -I -c 'import sys
sys.path.insert(0, sys.argv[1])
from botlib.pastas import perfil
print(perfil().get("monitor_principal") or "")' "$AQUI/rice")
  ! presente rice.desktop || gravar_chave rice.desktop monitor "$(jq -cn --arg m "$monitor" '$m')"
  # sem nome de saída: o plugin usa o monitor principal, e o primeiro se ele não estiver ligado
  cantos='{"top-left": "overview", "bottom-left": "desktop"}'
  # só se não houver cantos, ou se forem o padrão antigo, com o nome de uma saída
  if entrada rice.hotcorners 2>/dev/null | jq -e 'if type == "object" and has("corners") then .corners
      | type == "object" and ((keys[0] // "" | rtrimstr("bottom-left")) as $m
        | $m != "" and . == {($m + "top-left"): "overview", ($m + "bottom-left"): "desktop"}) else true end' >/dev/null; then
    gravar_chave rice.hotcorners corners "$cantos"
  fi
}

# $ESTADO/ligados tem os plugins que já liguei uma vez: se um deles saiu depois, foi o usuário quem tirou.
barra() {
  local p id lugar
  shell_pronto || return 0
  omarchy-shell shell rescanPlugins >/dev/null || true
  esperar conhecidos || falha "o shell não achou os plugins do rice em $CFG/plugins"
  for p in "${PLUGINS[@]}"; do
    id=${p/-/.} lugar=()
    case $id in
      rice.island) lugar=(center) ;;
      rice.windowcontrols) lugar=(right) ;;
    esac
    if ! grep -qxF "$id" "$ESTADO/ligados" 2>/dev/null; then
      ligar_plugin "$id" "${lugar[@]}"
    elif ! presente "$id"; then
      echo "  Você desligou o $id; para voltar: omarchy plugin enable $id ${lugar[*]}"
    fi
  done
  [[ -e $ESTADO/ligados ]] || tirar_relogio # depois da primeira vez, o relógio que houver é do usuário
  monitor_e_cantos
  printf '%s\n' "${PLUGINS[@]/-/.}" >"$ESTADO/ligados"
}

# --- 7. Hyprland --------------------------------------------------------------

hyprland() {
  local f msg
  if ((!HYPR_VIVO)); then
    pendente "O Hyprland não está rodando: atalhos e animações ficaram de fora. Entre na sessão e rode de novo."
    return
  fi
  mkdir -- "$TMP/hypr"
  for f in bindings looknfeel; do [[ ! -e $HYPR/$f.lua ]] || cp -- "$HYPR/$f.lua" "$TMP/hypr/"; done
  HYPR_DESFAZER=1 # daqui até o fim da função, qualquer saída devolve os dois arquivos
  for f in bindings looknfeel; do
    # o bloco antes das linhas antigas: se ele for recusado, nada saiu do arquivo
    if msg=$("${INSTALAR[@]}" hypr-put "$HYPR/$f.lua" "$AQUI/hypr/$f.lua" 2>&1); then
      "${INSTALAR[@]}" hypr-legacy "$HYPR/$f.lua"
    else
      pendente "$msg. Se quiser, copie à mão o conteúdo de $AQUI/hypr/$f.lua."
    fi
  done
  hyprctl reload >/dev/null || falha "o Hyprland não recarregou"
  sleep 0.5
  msg=$(erros_hypr)
  [[ -z $msg ]] || falha "o Hyprland acusou erro com o bloco do rice:
$msg"
  HYPR_DESFAZER=0
}

# --- 8. agentes ---------------------------------------------------------------

# Pelo link e não pelo clone: o comando do gancho não leva aspas, e o clone pode ter espaço ou mudar de lugar.
ganchos() { # agente [--remove]
  python3 -I - "$AQUI/rice/tools" "$CFG/rice/adapters" "$@" <<'PY'
import sys
tools, adapters, agente, *tirar = sys.argv[1:]
sys.path.insert(0, tools)
import install_hooks as h
h.AGENTS[agente]["command"] = f"python3 {adapters}/{agente}/hook.py"
h.main(agente, remove=bool(tirar))
PY
}

# shortcut: só a conta principal (~/.claude.json); as outras contas de agente do Omarchy usam outra pasta, até alguém pedir.
# O pino vazio é a conta principal: sem ele, o "claude" do Omarchy põe de volta a pasta da conta em uso.
mcp_claude() { env -u CLAUDE_CONFIG_DIR OMARCHY_AGENT_CLAUDE_HOME= claude mcp "$@" </dev/null >/dev/null 2>&1; }
claude_tem() { jq -r '.mcpServers["rice-bots"] // empty | .command // .url // "?"' "$HOME/.claude.json" 2>/dev/null || true; }

ligar_agente() { # claude | codex | agy
  local msg tem mcp=$CFG/rice/bin/rice-bots-mcp
  ganchos "$1" || { pendente "Os ganchos da ilha não entraram no $1 (veja o erro acima)."; return; }
  if [[ $1 == claude ]]; then
    tem=$(claude_tem)
    case $tem in
      "$mcp") ;;
      "" | */rice/bin/rice-bots-mcp) # falta, ou é o nosso de outro lugar
        msg=$(nome_livre "$HOME/.claude.json")
        guardar "$HOME/.claude.json"
        if [[ -n $tem ]]; then
          echo "  Refiz o rice-bots do Claude no lugar novo, sem env nem argumentos que ele tivesse; o antigo está em $msg"
          mcp_claude remove -s user rice-bots || true
        fi
        mcp_claude add -s user rice-bots -- "$mcp" ||
          pendente "Os bots não entraram no Claude: claude mcp add -s user rice-bots -- $mcp" ;;
      *) pendente "O rice-bots do Claude é de outro programa ($tem); ficou como estava. Para usar o do rice: claude mcp remove -s user rice-bots, e instale de novo." ;;
    esac
  elif [[ $1 == codex ]]; then
    msg=$("${INSTALAR[@]}" codex-add "$CODEX/config.toml" "$mcp" "$CFG/rice/bin/rice-maestro" dizer --codex-json 2>&1) ||
      msg+=". À mão: [mcp_servers.rice-bots] com command = \"$mcp\" e tool_timeout_sec = 960."
    while IFS= read -r tem; do [[ -z $tem ]] || pendente "$tem"; done <<<"$msg"
    pendente "No Codex, abra /hooks uma vez e confie nos ganchos da ilha."
  fi
}

js_opencode() { # ligar | desligar
  "$1" "$CFG/rice/adapters/opencode/rice-island.js" "$OPENCODE/plugins/rice-island.js" "$OPENCODE/rice-island.js"
}

agentes() {
  local a faltam=() recusados=()
  for a in claude codex agy opencode; do
    if ! command -v "$a" >/dev/null; then
      faltam+=("$a")
    elif ! sim "Ligar a ilha e os bots ao $a?"; then
      recusados+=("$a")
    elif [[ $a == opencode ]]; then
      js_opencode ligar
    else
      ligar_agente "$a"
    fi
  done
  ((!${#faltam[@]})) || pendente "Agentes que não achei: ${faltam[*]}. Depois de instalar um, rode o install.sh de novo para ligá-lo à ilha."
  ((!${#recusados[@]})) || pendente "Agentes que não liguei agora: ${recusados[*]}. Se mudar de ideia, rode o install.sh de novo."
}

# --- 9 e 10. voz e fim --------------------------------------------------------

voz() {
  if command -v superwhisper >/dev/null || ! sim "Instalar o Superwhisper? Ele vira o ditado do Omarchy, troca atalhos de voz e abre a janela de ajustes."; then return; fi
  omarchy install dictation superwhisper || pendente "A voz não foi instalada: omarchy install dictation superwhisper"
}

reiniciar() {
  ((SHELL_VIVO)) || return 0
  omarchy restart shell || pendente "O shell não reiniciou: omarchy restart shell"
}

# --- desinstalar --------------------------------------------------------------

conferir_dono() { # devolve 1 se este rice nunca foi instalado: os ganchos e o MCP podem ser de um feito à mão
  [[ ! -L $CFG/rice ]] || nosso "$AQUI/rice" "$CFG/rice" ||
    falha "o rice daqui está ligado a $(readlink -- "$CFG/rice"); rode o --uninstall desse clone, ou instale deste antes"
  # um rice que já voltou ao lugar é do usuário, mesmo com anotações nossas sobrando
  nosso "$AQUI/rice" "$CFG/rice" || { [[ -d $ESTADO ]] && ! existe "$CFG/rice"; }
}

tirar_agentes() {
  local a msg tem
  for a in claude codex agy; do
    ganchos "$a" --remove || pendente "Os ganchos da ilha não saíram do $a (veja o erro acima)."
  done
  tem=$(claude_tem)
  if [[ $tem == */rice/bin/rice-bots-mcp ]]; then
    guardar "$HOME/.claude.json"
    mcp_claude remove -s user rice-bots || pendente "Falta: claude mcp remove -s user rice-bots"
  elif [[ -n $tem ]]; then
    FICOU+=("o rice-bots do Claude, que é de outro programa ($tem)")
  fi
  if msg=$("${INSTALAR[@]}" codex-remove "$CODEX/config.toml" 2>&1); then
    [[ -z $msg ]] || FICOU+=("$msg")
  else
    pendente "$msg. Tire à mão o rice-bots e o notify do rice."
  fi
  js_opencode desligar
}

tirar_hypr() {
  local f msg
  for f in bindings looknfeel; do
    msg=$("${INSTALAR[@]}" hypr-drop "$HYPR/$f.lua" 2>&1) || pendente "$msg. Tire o bloco do rice à mão."
  done
  ((!HYPR_VIVO)) || hyprctl reload >/dev/null || pendente "O Hyprland não recarregou: hyprctl reload"
}

voltar_tema() {
  local antes
  rm -f -- "${ESTADO:?}/mundo"
  [[ $(tema_atual) == rice-* ]] || return 0
  antes=$(cat -- "$ESTADO/tema-anterior" 2>/dev/null) || antes=''
  [[ -z $antes ]] || omarchy theme set "$antes" || echo "  ! não consegui voltar ao tema $antes" # o resumo diz o que fazer
}

# Antes de tirar os links: o shell ainda conhece os plugins e os descarrega direito.
tirar_barra() {
  local p
  shell_pronto || return 0
  rm -f -- "${ESTADO:?}/ligados" # antes: interrompido aqui, o que já saiu não passa por escolha do usuário
  for p in "${PLUGINS[@]}"; do
    if existe "$CFG/plugins/$p" && ! nosso "$AQUI/plugins/$p" "$CFG/plugins/$p"; then continue; fi
    desligar_plugin "${p/-/.}"
  done
  if ausente rice.island; then devolver_relogio; fi
}

tirar_links() {
  cada_link desligar
  ((!SHELL_VIVO)) || omarchy-shell -q shell rescanPlugins >/dev/null
}

apagar_ou_deixar() {
  local m p achados=() baks
  for m in "${MUNDOS[@]}"; do [[ ! -d $CFG/themes/$m ]] || achados+=("$m"); done
  if ((${#achados[@]})) && [[ $(tema_atual) != rice-* ]] && sim_apagar "Apagar os temas ${achados[*]}?"; then
    for m in "${achados[@]}"; do rm -rf -- "${CFG:?}/themes/${m:?}"; done
  else
    for m in "${achados[@]}"; do FICOU+=("$CFG/themes/$m"); done
  fi
  if [[ -e $PERFIL/perfil.toml ]] && sim_apagar "Apagar o perfil $PERFIL (bots, cofre, papéis de parede)?"; then
    rm -rf -- "${PERFIL:?}"
  elif [[ -d $PERFIL ]]; then
    FICOU+=("$PERFIL")
  fi
  # Só as anotações do instalador; o resto de ~/.local/state/rice é do usuário. Com algo pendente elas ficam:
  # é por elas que o próximo --uninstall sabe que ainda há o que tirar.
  if ((!${#PENDENTE[@]})); then
    rm -f -- "${ESTADO:?}/tema-anterior"
    rmdir -- "$ESTADO" 2>/dev/null || true
  elif ! existe "$CFG/rice"; then
    pendente "Resolva o que está acima e rode o --uninstall de novo."
  fi
  # depois das anotações: rodar de novo não escolhe um tema
  [[ $(tema_atual) != rice-* ]] ||
    pendente "O tema ainda é o $(tema_atual). Escolha outro: omarchy theme list, e omarchy theme set <nome>."
  for p in "$HOME/.local/state/rice" "$HOME/.local/share/rice" "$HOME/Bots"; do [[ ! -e $p ]] || FICOU+=("$p"); done
  mapfile -t baks < <(backups)
  FICOU+=("${baks[@]}" "pacotes, se instalados: $(grep -v '^#' "$AQUI/pacotes.txt" | tr '\n' ' ')e o Superwhisper")
}

# --- começo -------------------------------------------------------------------

while (($#)); do
  case $1 in
    --yes) SIM=1 ;;
    --uninstall) TIRAR=1 ;;
    --bots | --mundo)
      [[ -n ${2-} ]] || falha "falta o valor de $1"
      if [[ $1 == --bots ]]; then BOTS=$2; else MUNDO=rice-${2#rice-}; fi
      shift ;;
    -h | --help) uso; exit 0 ;;
    *) uso >&2; falha "opção desconhecida: $1" ;;
  esac
  shift
done
((EUID != 0)) || falha "não rode como root; o Omarchy pede a senha quando precisa"
[[ -z $BOTS || -f $BOTS ]] || falha "não achei o arquivo de bots: $BOTS"
lidos=$(mundos) || falha "não consegui ler $AQUI/rice/worlds.toml"
mapfile -t MUNDOS <<<"$lidos"
[[ -z $MUNDO || " ${MUNDOS[*]} " == *" $MUNDO "* ]] || falha "não conheço o mundo $MUNDO; há: ${MUNDOS[*]}"

if { : </dev/tty; } 2>/dev/null; then TERMINAL=1; fi
TMP=$(mktemp -d)
trap ao_sair EXIT
trap 'exit 130' INT TERM HUP
: >"$TMP/inicio"
[[ $(omarchy-shell shell ping 2>/dev/null) != ok ]] || SHELL_VIVO=1
if hyprctl configerrors >/dev/null 2>&1; then HYPR_VIVO=1; fi

if ((TIRAR)); then
  conferir_dono || { echo "Não há o que desinstalar: este clone não está instalado."; exit 0; }
  passo "Agentes" tirar_agentes
  passo "Hyprland" tirar_hypr
  passo "Tema" voltar_tema
  passo "Barra e plugins" tirar_barra
  passo "Links" tirar_links
  passo "O que é seu" apagar_ou_deixar
  resumo
  echo "Pronto: o rice saiu."
else
  passo "Conferir" conferir
  passo "Pacotes" pacotes
  passo "Perfil" perfil # antes dos links: o --bots pode estar na pasta que vai para o backup
  passo "Ligar o código" ligar_codigo
  passo "Temas" temas
  passo "Barra e plugins" barra
  passo "Hyprland" hyprland
  passo "Agentes" agentes
  passo "Reiniciar o shell" reiniciar
  resumo
  echo "Pronto. Para os bots, entre na conta de cada agente que for usar."
  passo "Voz" voz # por último: abre uma janela, e pode ficar esperando por ela
fi
