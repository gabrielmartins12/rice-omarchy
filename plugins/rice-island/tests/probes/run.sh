#!/bin/bash
# QML probes for behaviour node can't reach. Each runs a page offscreen with a
# throwaway HOME (fake rice-screen, saved weather place) and checks what it did.
# Needs quickshell and the Omarchy shell; uses the network for the weather probe.
set -u
here=$(cd "$(dirname "$0")" && pwd); plugin=$(cd "$here/../.." && pwd)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/home/.config/omarchy/rice/bin" "$tmp/home/.local/state/omarchy/settings"
cp "$here/fake-rice-screen" "$tmp/home/.config/omarchy/rice/bin/rice-screen"
# The Tela page restarts hyprsunset after writing a schedule: a fake that only logs.
mkdir -p "$tmp/bin"; printf '#!/bin/bash\necho "restart-hyprsunset $*" >> "$PROBE_LOG"\n' > "$tmp/bin/omarchy-restart-hyprsunset"; chmod +x "$tmp/bin/omarchy-restart-hyprsunset"
echo '{"name":"Cidade Salva","latitude":-23.55,"longitude":-46.63}' > "$tmp/home/.local/state/omarchy/settings/weather.json"
# The island's world clocks: one city in this machine's zone (left out) and Tokyo.
here_zone=$(timedatectl show -p Timezone --value)
printf '{"bar":{"layout":{"center":[{"id":"rice.island","cities":[{"name":"Aqui","zone":"%s"},{"name":"Tokyo","zone":"Asia/Tokyo"}]}]}}}\n' "$here_zone" > "$tmp/home/.config/omarchy/shell.json"
for p in tela clima; do
  mkdir -p "$tmp/$p"; cp "$here/$p/shell.qml" "$tmp/$p/"
  ln -s /usr/share/omarchy/shell/Commons "$tmp/$p/Commons"; ln -s /usr/share/omarchy/shell/Ui "$tmp/$p/Ui"
done
probe() { HOME="$tmp/home" PLUGIN="$plugin" QT_QPA_PLATFORM=offscreen timeout 30 quickshell -n -p "$tmp/$1" 2>&1 | sed 's/\x1b\[[0-9;]*m//g' | grep "PROBE" ; }
fail=0
check() { if [[ $2 == "$3" ]]; then echo "ok   $1"; else echo "FAIL $1: got [$2] want [$3]"; fail=1; fi; }

# The screen's own mode and the one the probe switches to: read, not assumed.
: > "$tmp/log"; out=$(PROBE=destroy PROBE_LOG="$tmp/log" PROBE_SLEEP=0.8 probe tela); sleep 1.5
from=$(sed -n 's/.* from \([^ ]*\) to .*/\1/p' <<<"$out" | head -1); to=$(sed -n 's/.* to \([^ ]*\)$/\1/p' <<<"$out" | head -1)
check "leaving Tela mid-countdown undoes the mode" "$(wc -l < "$tmp/log")" 2
: > "$tmp/log"; PROBE=undo-busy PROBE_LOG="$tmp/log" PROBE_SLEEP=0.8 probe tela >/dev/null
check "undo while the change still runs reverts" "$(tail -1 "$tmp/log" | grep -c -- "${from#*@}")" 1
: > "$tmp/log"; out=$(PROBE=undo-fail PROBE_FAIL="@${from#*@}" PROBE_LOG="$tmp/log" PROBE_SLEEP=0.3 probe tela)
check "a failed undo says the screen did not go back" "${out##*PROBE error: }" "tela.revertFailed"
: > "$tmp/log"; PROBE=one-call PROBE_LOG="$tmp/log" PROBE_SLEEP=0.2 probe tela >/dev/null
check "Aplicar sends mode and position in one rice-screen call" "$(head -1 "$tmp/log")" "DP-1 --mode $to --position 1x420"
out=$(PROBE=drag PROBE_TO=hover probe tela)
check "passing the pointer over a screen without pressing moves nothing" "${out##*PROBE hover: }" "still"
out=$(PROBE=drag PROBE_TO=right probe tela)
check "a screen dragged right stays under the pointer" "$(grep -o 'under pointer: .*' <<<"$out")" "under pointer: true"
check "a screen dragged straight right keeps its height and lands right of the other" "${out##*PROBE staged: }" "3000x420"
out=$(PROBE=drag PROBE_TO=up probe tela)
check "dropped on the top of the other screen, it lands above it" "${out##*PROBE staged: }" "1500x-1080"
: > "$tmp/log"; PROBE=sunset PROBE_BIN="$tmp/bin" PATH="$tmp/bin:$PATH" RICE_SUNSET_FILE="$tmp/sunset.conf" PROBE_LOG="$tmp/log" probe tela >/dev/null
check "a new schedule is written and hyprsunset restarted" "$(grep -c 'time = 21:30' "$tmp/sunset.conf") $(grep -c 'time = 06:30' "$tmp/sunset.conf") $(grep -c restart-hyprsunset "$tmp/log")" "1 1 1"
out=$(probe clima)
place=$(grep -o 'PROBE place: .*' <<<"$out"); clocks=$(grep -o 'PROBE clocks: .*' <<<"$out")
check "a saved weather place wins over the IP lookup" "${place#PROBE place: }" "Cidade Salva"
check "world clocks: the island's cities in pt-BR, the local zone left out" "${clocks#PROBE clocks: }" "Tóquio"
exit $fail
