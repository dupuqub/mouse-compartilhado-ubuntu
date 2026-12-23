#!/usr/bin/env bash
# Roda os testes sem encostar na sessão de verdade: pastas, barramento, rede e programas próprios.
#
#   bash botao-mouse/testes/rodar.sh           os rápidos: os cinco primeiros da lista abaixo
#   bash botao-mouse/testes/rodar.sh tudo      também os que abrem Ubuntus simulados
#   bash botao-mouse/testes/rodar.sh NOME...   só os escolhidos, desta lista:
#     montagem botao ponta instalador deskflow
#     texto teclado imagem formatos retido lento antigo seguranca quedas fio junto dozero senha fotos
#   VER=1 bash botao-mouse/testes/rodar.sh NOME...   mostra cada conferência
#
# Precisa de um Ubuntu 26.04 com bubblewrap, python3-gi e gir1.2-gtk-3.0. Os Ubuntus
# simulados abrem um par por vez: dois pares juntos não aguentam com 1 GB de memória livre.
set -u
aqui=$(cd "$(dirname "$0")" && pwd); fonte=$(dirname "$aqui"); raiz=$(dirname "$fonte")
export BUSCONF="$aqui/bus.conf"
B=$(mktemp -d "${TMPDIR:-/tmp}/mouse-testes.XXXXXX")

fazer() { local n=$1; shift; "$@" > "$B/$n.txt" 2>&1; echo $? > "$B/$n.codigo"; }
isolado() {  # PASTA comando...: sem o barramento, a tela nem a casa de verdade
  local d=$1; shift; mkdir -p "$d/run" "$d/fora"; chmod 700 "$d/run"
  env -u WAYLAND_DISPLAY -u DISPLAY -u DBUS_SESSION_BUS_ADDRESS -u XAUTHORITY TMPDIR="$d" XDG_RUNTIME_DIR="$d/run" HOME="$d/fora" "$@"
}
simulado() { local n=$1; shift; fazer "$n" timeout 60 bash "$aqui/ensaio.sh" "$B/$n" python3 -Iu "$@"; }

t_montagem() {  # o instalar.sh veio mesmo deste código?
  mkdir -p "$B/m"; cp -r "$fonte" "$B/m/botao-mouse"
  fazer montagem bash -c 'python3 -I "$1/botao-mouse/montar.py" && cmp "$1/instalar.sh" "$2/instalar.sh" && bash -n "$2/instalar.sh" && echo "  ok - instalar.sh"' _ "$B/m" "$raiz"
}
t_botao() {
  local g n
  for g in '1 2' '3 4' '5 6' '7 8' 10; do n="botao-${g// /-}"
    fazer "$n" isolado "$B/$n" timeout 55 bwrap --dev-bind / / --unshare-pid --proc /proc --die-with-parent dbus-run-session --config-file="$BUSCONF" -- python3 -Iu "$aqui/teste_botao.py" $g &
  done; wait
}
t_ponta() { fazer ponta isolado "$B/ponta" timeout 50 bwrap --dev-bind / / --unshare-pid --proc /proc --die-with-parent dbus-run-session --config-file="$BUSCONF" -- python3 -Iu "$aqui/ponta_a_ponta.py" "$fonte/mouse_compartilhado.py"; }
t_instalador() {
  local p j
  for p in servidor cliente; do for j in deb flatpak; do
    fazer "instalador-$p-$j" timeout 58 python3 -I "$aqui/teste_instalador.py" "$B/i-$p-$j" "$raiz/instalar.sh" "$p" "$j" &
  done; done; wait
}
t_texto() { simulado texto testes/teste_copia.py texto; }
t_teclado() { simulado teclado testes/teste_copia.py teclado; }
t_imagem() { simulado imagem testes/teste_copia.py imagem; }
t_formatos() { simulado formatos testes/teste_copia.py formatos; }
t_retido() { simulado retido testes/teste_copia.py retido; }
t_lento() { simulado lento testes/teste_copia.py lento; }
t_antigo() { simulado antigo testes/teste_copia.py antigo; }
t_seguranca() { simulado seguranca testes/teste_copia.py seguranca; }
t_quedas() { simulado quedas testes/teste_copia.py quedas; }
t_fio() { simulado fio testes/teste_copia.py fio; }
t_junto() { simulado junto testes/tudo_junto.py; }
t_dozero() { fazer dozero timeout 100 bash "$aqui/ensaio.sh" "$B/dozero" python3 -Iu testes/do_zero.py; }
t_senha() {  # uma cópia isolada do serviço de senhas do Ubuntu, com o defeito que apareceu na instalação
  mkdir -p "$B/senha/tmp" "$B/senha/etc/rules.d"
  fazer senha env TMPDIR="$B/senha/tmp" timeout 45 bwrap --unshare-user --uid "$(id -u polkitd)" --gid "$(id -g polkitd)" --dev-bind / / --bind "$B/senha/etc" /etc/polkit-1 --unshare-pid --proc /proc --die-with-parent bash "$aqui/teste_polkit.sh" releia "$fonte"
  grep -q '  reconheceu .*releia' "$B/senha.txt" && { echo '  ok - depois do releia, o Ubuntu conhece o pedido de senha' >> "$B/senha.txt"; echo 0; } > "$B/senha.codigo" || echo 1 > "$B/senha.codigo"
}
t_deskflow() {  # o Deskflow de verdade, com uma configuração de exemplo, uma chave descartável, sem rede e sem ninguém para dar a permissão
  local c="$B/exemplo/.config/Deskflow"; mkdir -p "$c/tls"; cp "$aqui"/deskflow/*.conf "$c/"
  openssl req -x509 -nodes -newkey rsa:2048 -days 30 -subj /CN=Deskflow -keyout "$B/k.pem" -out "$B/c.pem" 2> /dev/null; cat "$B/c.pem" "$B/k.pem" > "$c/tls/deskflow.pem"
  fazer deskflow isolado "$B/deskflow" env CASA_REAL="$B/exemplo" QT_QPA_PLATFORM=offscreen timeout 45 bwrap --dev-bind / / --unshare-pid --unshare-net --proc /proc --die-with-parent dbus-run-session --config-file="$BUSCONF" -- python3 -Iu "$aqui/teste_botao.py" 9
}
t_fotos() {
  local D="$B/fotos"; mkdir -p "$D"/{run,casa,state,cache,config/glib-2.0/settings,data/gnome-shell/extensions}; chmod 700 "$D/run"
  cp -r "$aqui/fotos/foto@teste" "$D/data/gnome-shell/extensions/"; cp "$aqui/fotos/keyfile" "$D/config/glib-2.0/settings/keyfile"
  fazer fotos timeout 60 bash "$aqui/ensaio.sh" "$D" env D="$D" HOME="$D/casa" XDG_RUNTIME_DIR="$D/run" XDG_CONFIG_HOME="$D/config" XDG_DATA_HOME="$D/data" XDG_STATE_HOME="$D/state" XDG_CACHE_HOME="$D/cache" GSETTINGS_BACKEND=keyfile XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=ubuntu:GNOME dbus-run-session --config-file="$BUSCONF" -- bash testes/fotos/roda.sh
}

rapidos='montagem botao ponta instalador deskflow'
case "${*:-rapidos}" in rapidos) lista=$rapidos ;; tudo) lista="$rapidos texto teclado imagem formatos retido lento antigo seguranca quedas fio junto dozero senha fotos" ;; *) lista=$* ;; esac
for t in $lista; do
  declare -F "t_$t" > /dev/null || { echo "não conheço o teste '$t'"; exit 2; }
  "t_$t"
  for c in "$B/$t".codigo "$B/$t"-*.codigo; do
    [ -e "$c" ] || continue; n=$(basename "$c" .codigo)
    if [ "$(cat "$c")" = 0 ]; then echo "PASSOU  $n ($(grep -c -E '^ *ok ' "$B/$n.txt") conferências)"; grep -h "so copiou na tentativa" "$B/$n.txt"; [ -z "${VER:-}" ] || grep -h -E '^ *ok ' "$B/$n.txt"
    else echo "FALHOU  $n: veja $B/$n.txt"; tail -n 5 "$B/$n.txt" | cut -c1-200; touch "$B/falhou"; fi
  done
done
[ -e "$B/falhou" ] && exit 1
case " $lista " in *' fotos '*) echo "As fotos estão em $B/fotos" ;; *) rm -rf "$B" ;; esac
echo 'Tudo certo.'
