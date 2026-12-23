#!/usr/bin/env bash
# Procura dado pessoal e segredo em tudo que o git publica: os arquivos, o índice, os links e, com
# --historico, tudo o que HEAD alcança. Imprime onde e o tipo, nunca o valor.
# Sai 0 limpo, 1 com achados, 2 se não conseguiu varrer tudo (nunca "limpo" pela metade).
# Palavras privadas extras, uma por linha: ~/.config/rice-omarchy/varredura.txt
set -u -o pipefail

falha() { echo "varredura: $*; nada foi dado como limpo" >&2; exit 2; }

historico=
case ${1-} in
  "") ;;
  --historico) historico=1 ;;
  *) falha "opção desconhecida" ;;
esac
cd "$(git rev-parse --show-toplevel)" || falha "isto não é um repositório git"
tmp=$(mktemp -d) || falha "sem pasta temporária"
trap 'rm -rf "$tmp"' EXIT

eu=${USER:-$(id -un)}
# O dono do repositório no GitHub é público e pode conter o nome de usuário.
dono=$(git remote get-url origin 2>/dev/null | sed -nE 's#.*github\.com[:/]([A-Za-z0-9-]+)/.*#\1#p')
# Só o endereço do GitHub, o e-mail noreply e o autor do commit; o nome solto continua valendo.
tira=
[[ -n $dono ]] && tira="s#github\.com[:/]$dono([^A-Za-z0-9-]|\$)#\1#gI
s#([0-9]+\+)?$dono@users\.noreply\.github\.com##gI
s#^(author|committer) $dono <#<#I"

redes= uuids= vpn_ips= ips= macs= ssh= privado=
if command -v nmcli >/dev/null; then
  conexoes=$(nmcli -t -e no -f TYPE,NAME connection show 2>/dev/null) || falha "o nmcli falhou"
  while IFS=: read -r tipo nome; do
    [[ $nome != lo && ${#nome} -ge 4 ]] && redes+=$nome$'\n'
    if [[ $tipo == vpn || $tipo == wireguard ]]; then
      v=$(nmcli -t -f ipv4.addresses,ipv4.gateway connection show "$nome" 2>/dev/null) || falha "o nmcli falhou"
      vpn_ips+=$v$'\n'
    fi
  done <<<"$conexoes"
  uuids=$(nmcli -t -f UUID connection show 2>/dev/null) || falha "o nmcli falhou"
else
  echo "aviso: sem nmcli, redes, UUIDs e IPs de VPN não foram procurados" >&2
fi
enderecos=
if command -v ip >/dev/null; then
  enderecos=$(ip -4 -o addr) || falha "o ip falhou"
fi
ips=$({ awk '{print $4}' <<<"$enderecos"; printf '%s' "$vpn_ips"; } |
  awk '{ while (match($0, /([0-9]{1,3}\.){3}[0-9]{1,3}/)) {
           v = substr($0, RSTART, RLENGTH); $0 = substr($0, RSTART + RLENGTH)
           if (v !~ /^127\./ && v != "0.0.0.0") print v } }') || falha "não li os IPs"
for f in "${RICE_SYS_NET:-/sys/class/net}"/*/address; do
  [[ -e $f ]] || continue
  v=$(cat "$f") || falha "não li um endereço MAC"
  [[ $v =~ ^[0:]*$ ]] || macs+=$v$'\n'
done
if [[ -e $HOME/.ssh/config ]]; then
  ssh=$(awk '{ sub(/=/, " "); k = tolower($1) }
    k == "hostname" || k == "user" { v = $2; gsub(/"/, "", v)
      if (length(v) >= 4 && v !~ /[*?%]/ && v != "root" && v != "git" && v != "github.com") print v }' \
    "$HOME/.ssh/config") || falha "não li a configuração do ssh"
fi
email=$(git config --global user.email)
lista=${RICE_PERFIL:-$HOME/.config/rice-omarchy}/varredura.txt
if [[ -e $lista ]]; then
  # UTF-16 ou NUL: o grep não acharia nenhuma palavra e tudo passaria por limpo.
  bytes=$(od -An -v -tx1 -- "$lista" | tr -s ' \n' ' ') || falha "não li a lista privada"
  [[ $bytes != " ff fe"* && $bytes != " fe ff"* && $bytes != *" 00 "* ]] || falha "a lista privada precisa ser texto UTF-8"
  iconv -f utf-8 -t utf-8 -- "$lista" >/dev/null 2>&1 || falha "a lista privada precisa ser texto UTF-8"
  privado=$(sed -E '1s/^\xEF\xBB\xBF//; s/^[[:space:]]+//; s/[[:space:]]+$//; /^$/d' "$lista") || falha "não li a lista privada"
fi
[[ -n $email$privado ]] ||
  echo "aviso: sem e-mail global no git e sem varredura.txt, o seu e-mail só cai na regra genérica" >&2

: >"$tmp/achados"
anotar() { printf '%s\n' "$1" >>"$tmp/achados" || falha "não anotei um achado"; }

# Os valores entram por descritor (printf é do bash), nunca pela linha de comando.
# Deixa em $tmp/grep os pares "arquivo\0linha:trecho".
buscar() { # opções do grep, valores (um por linha), arquivos
  local opcoes=$1 valores st
  valores=$(sed '/^$/d' <<<"$2") || falha "não preparei a busca"
  shift 2
  : >"$tmp/grep"
  [[ -n $valores && $# -gt 0 ]] || return 0
  grep -aHnZ $opcoes -f <(printf '%s\n' "$valores") -- "$@" >"$tmp/grep" 2>/dev/null
  st=$?
  ((st < 2)) || falha "o grep não conseguiu ler tudo"
}

# Passa cada tipo de busca pelos arquivos dados e chama "achou arquivo linha tipo".
procurar() { # arquivos
  local tipo opcoes valores f n linha st
  while IFS= read -r -u 3 -d '' tipo; do
    IFS= read -r -u 3 -d '' opcoes
    IFS= read -r -u 3 -d '' valores
    case $tipo in
      email-texto) buscar "$opcoes" "$valores" "${textos[@]}" ;;
      email-binario) buscar "$opcoes" "$valores" "${trechos[@]}" ;;
      *) buscar "$opcoes" "$valores" "$@" ;;
    esac
    while IFS= read -r -d '' f && IFS=: read -r n linha; do
      case $tipo in
        usuario)
          [[ -z $tira ]] || linha=$(sed -E "$tira" <<<"$linha") || falha "não filtrei uma linha"
          grep -qiF -f <(printf '%s\n' "$eu") <<<"$linha"
          st=$?
          ((st < 2)) || falha "o grep não conseguiu filtrar uma linha"
          ((st == 0)) || continue ;;
        email-*)
          linha=${linha,,}
          linha=${linha%[^a-z]} # o separador que o padrão dos binários leva junto
          [[ $linha == *@users.noreply.github.com || $linha == noreply@anthropic.com || $linha == git@github.com ||
             ${linha#*@} =~ (^|\.)example\.|\.(test|exemplo|invalid)$|(^|\.)localhost$ ]] && continue ;;
      esac
      achou "$f" "$n" "${tipo/#email-*/email}"
    done <"$tmp/grep"
  done 3< <(
    # Nome de rede pode ser palavra comum: só a palavra inteira, com a mesma caixa.
    printf '%s\0' usuario -iF "$eu" home -F "$HOME" email -iF "$email" rede -wF "$redes" uuid -iF "$uuids" \
      mac -iF "$macs" ip -wF "$ips" ssh -iwF "$ssh" privado -iwF "$privado" \
      email-texto '-oE' '[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}' \
      email-binario '-oE' '[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+\.)*[A-Za-z0-9-]{3,}(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,24}([^A-Za-z-]|$)' \
      chave-privada -E '-----BEGIN [A-Z ]*PRIVATE KEY' \
      token -E 'gh[pousr]_[A-Za-z0-9]{20,}
github_pat_[A-Za-z0-9_]{20,}
(^|[^A-Za-z0-9_-])sk-[A-Za-z0-9_-]{20,}
AKIA[0-9A-Z]{16}
tskey-[A-Za-z0-9-]{10,}
xox[bp]-' \
      token -iE "(PrivateKey|PresharedKey|private[-_]?key|preshared[-_]?key)\\\\*[\"']?[[:blank:]]*[=:][[:blank:]]*\\\\*[\"']?[A-Za-z0-9+/]{43}=
psk\\\\*[\"']?[[:blank:]]*[=:][[:blank:]]*(\\\\+\"[^\"\$<{(\\\\][^\"\\\\]{7,}\\\\+\"|\"[^\"\$<{(][^\"]{7,}\"|'[^'\$<{(][^']{7,}'|[^[:space:]\"'\$<{(\\\\][^[:space:]]{7,})")
}

utf16() { # arquivo
  local h
  h=$(od -An -v -tx1 -N16 -- "$1" | tr -d ' \n') || falha "não li um arquivo"
  [[ $h =~ ^(fffe|feff|((0[1-9a-f]|[1-9a-f][0-9a-f])00){4}|(00(0[1-9a-f]|[1-9a-f][0-9a-f])){4}) ]]
}

declare -A rotulo=() nome_sensivel=()
alvos=() caminhos=() nomes=() rotulos_nome=()
n_temp=0

novo_temp() { n_temp=$((n_temp + 1)); temp=$tmp/c$n_temp; }
alvo() { # arquivo a varrer, caminho publicado, prefixo do rótulo (vazio ou "sha:")
  alvos+=("$1") caminhos+=("$2")
  rotulo[$1]=$3
}
blob() { # sha, caminho, prefixo
  novo_temp
  git cat-file blob "$1" >"$temp" || falha "não li um objeto do git"
  alvo "$temp" "$2" "$3"
}

# Uma pasta ilegível só gera um aviso no stderr, e o que está dentro dela sumiria da varredura.
listar() {
  git ls-files -z "$@" 2>"$tmp/erros" && [[ ! -s $tmp/erros ]] || falha "o git ls-files não listou tudo"
}

# Os arquivos da pasta. O número é a posição em "git ls-files -co --exclude-standard".
listar -co --exclude-standard >"$tmp/lista"
i=0
while IFS= read -r -d '' f; do
  i=$((i + 1))
  nomes+=("$f") rotulos_nome+=("arquivo nº $i de git ls-files")
  if [[ -L $f ]]; then
    novo_temp
    readlink -n -- "$f" >"$temp" || falha "não li um link"
    alvo "$temp" "$f" ""
  elif [[ -f $f ]]; then
    [[ -r $f ]] || falha "há um arquivo sem permissão de leitura (nº $i de git ls-files)"
    alvo "./$f" "$f" ""
  fi
done <"$tmp/lista"

# O índice, onde ele difere da pasta: é ele que vai para o commit.
listar -s >"$tmp/indice"
while IFS= read -r -d '' entrada; do
  read -r modo sha _ <<<"${entrada%%$'\t'*}"
  f=${entrada#*$'\t'}
  [[ $modo == 160000 ]] && continue
  if [[ $modo != 120000 && -f $f && ! -L $f ]]; then
    na_pasta=$(git hash-object --no-filters -- "$f") || falha "o git hash-object falhou"
    [[ $na_pasta == "$sha" ]] && continue
  fi
  blob "$sha" "$f" ""
done <"$tmp/indice"

if [[ -n $historico ]]; then
  raso=$(git rev-parse --is-shallow-repository) || falha "o git rev-parse falhou"
  [[ $raso == false ]] || falha "o clone é raso: o histórico não está todo aqui"
  git rev-list --reverse HEAD >"$tmp/commits" || falha "o git rev-list falhou"
  declare -A visto=() nome_visto=()
  while read -r c; do
    curto=$(git rev-parse --short "$c") || falha "o git rev-parse falhou"
    novo_temp
    git cat-file commit "$c" >"$temp" || falha "não li um commit"
    alvo "$temp" "(commit)" "$curto:"
    git ls-tree -r -z --name-only "$c" >"$tmp/arvore" || falha "o git ls-tree falhou"
    i=0
    while IFS= read -r -d '' f; do
      i=$((i + 1))
      [[ -n ${nome_visto[$f]-} ]] && continue
      nome_visto[$f]=1
      nomes+=("$f") rotulos_nome+=("$curto: arquivo nº $i de git ls-tree -r $curto")
    done <"$tmp/arvore"
    git diff-tree -r -z --root -m --no-renames --no-commit-id "$c" >"$tmp/mudou" || falha "o git diff-tree falhou"
    while IFS= read -r -d '' meta && IFS= read -r -d '' f; do
      read -r _ modo _ sha _ <<<"$meta"
      [[ $modo == 160000 || $sha =~ ^0+$ || -n ${visto[$sha:$f]-} ]] && continue
      visto[$sha:$f]=1
      blob "$sha" "$f" "$curto:"
    done <"$tmp/mudou"
  done <"$tmp/commits"
fi

# Os nomes primeiro: um caminho com dado pessoal não pode aparecer em nenhuma linha da saída.
: >"$tmp/nomes"
for f in "${nomes[@]}"; do
  printf '%s\n' "${f//$'\n'/ }" >>"$tmp/nomes" || falha "não anotei os nomes"
done
achou() { # arquivo, linha, tipo
  local r=${rotulos_nome[$2 - 1]} de=
  nome_sensivel[${nomes[$2 - 1]}]=$r
  [[ $r == *": "* ]] && de=${r%%: *}": " r=${r#*: }
  anotar "${de}nome-de-arquivo: $3 ($r)"
}
textos=("$tmp/nomes") trechos=()
[[ ${#nomes[@]} -eq 0 ]] || procurar "$tmp/nomes"

onde() { # índice do alvo
  local f=${caminhos[$1]} r
  r=${nome_sensivel[$f]-}
  [[ -z $r ]] || f=${r#*: }
  printf '%s\n' "${rotulo[${alvos[$1]}]}${f//[[:cntrl:]]/?}" # um nome não forja linha nem pinta o terminal
}
# Em binário, bytes comprimidos imitam um e-mail: a regra genérica só olha os trechos legíveis (metadados).
# shortcut: e-mail com menos de 12 caracteres legíveis seguidos, comprimido (zTXt do PNG) ou em UTF-16 (EXIF XP*)
# passa por esta regra; a lista privada e o seu e-mail continuam valendo em todos os bytes.
declare -A indice=()
textos=() trechos=()
for i in "${!alvos[@]}"; do
  f=${alvos[$i]}
  indice[$f]=$i
  if utf16 "$f"; then anotar "$(onde "$i"): utf-16"; fi
  LC_ALL=C grep -qI '' -- "$f"
  st=$?
  ((st < 2)) || falha "o grep não conseguiu ler tudo"
  if ((st == 0)); then
    textos+=("$f")
  else
    novo_temp
    LC_ALL=C grep -aoE '[ -~]{12,}' -- "$f" >"$temp"
    (($? < 2)) || falha "o grep não conseguiu ler tudo"
    trechos+=("$temp")
    indice[$temp]=$i
  fi
done
achou() { anotar "$(onde "${indice[$1]}"):$2: $3"; }
[[ ${#alvos[@]} -eq 0 ]] || procurar "${alvos[@]}"

awk '!v[$0]++' "$tmp/achados" || falha "não mostrei os achados"
[[ ! -s $tmp/achados ]]
