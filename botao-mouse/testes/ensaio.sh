#!/usr/bin/env bash
# Roda um teste com dois Ubuntus simulados, sem enxergar a sessao de verdade: rede, /tmp, /run/user e processos proprios.
# Uso: ensaio.sh PASTA_TEMPORARIA comando...   (o rodar.sh ja faz isso)
T=$1; shift; mkdir -p "$T"; aqui=$(cd "$(dirname "$0")/.." && pwd); u=$(id -u); BUSCONF=${BUSCONF:-$aqui/testes/bus.conf}
exec env -i PATH=/usr/bin:/bin LANG=C.UTF-8 USER="${USER:-$(id -un)}" ENSAIO="$T" BUSCONF="$BUSCONF" bwrap --dev-bind / / --tmpfs /tmp --ro-bind "$aqui" "$aqui" --bind "$T" "$T" --ro-bind "$BUSCONF" "$BUSCONF" --tmpfs "/run/user/$u" --unshare-pid --unshare-net --unshare-ipc --proc /proc --die-with-parent --chdir "$aqui" "$@"
