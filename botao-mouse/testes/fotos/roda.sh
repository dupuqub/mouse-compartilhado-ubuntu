#!/usr/bin/env bash
# Chamado pelo rodar.sh, ja isolado. Abre um Ubuntu sem tela, com a barra e o botao, e fotografa o menu.
export DBUS_SYSTEM_BUS_ADDRESS="$DBUS_SESSION_BUS_ADDRESS"
gnome-shell --headless --no-x11 --virtual-monitor 1280x720 --wayland-display teste-0 --mode=ubuntu > "$D/shell.log" 2>&1 & g=$!
for _ in $(seq 1 80); do gdbus call --session --dest org.freedesktop.DBus --object-path / --method org.freedesktop.DBus.NameHasOwner teste.Foto 2>/dev/null | grep -q true && break; sleep 0.25; done
sleep 1; python3 -I testes/fotos/fotos.py "$D"; r=$?
kill $g; sleep 0.5; kill -9 $g 2>/dev/null; exit $r
