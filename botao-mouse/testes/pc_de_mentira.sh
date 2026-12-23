#!/usr/bin/env bash
# Um Ubuntu simulado, com barra, Wayland e XWayland, preso a uma pasta. Uso: pc_de_mentira.sh PASTA NOME
D=$1; N=$2
export HOME="$D/casa" XDG_RUNTIME_DIR="$D/run" XDG_CONFIG_HOME="$D/config" XDG_DATA_HOME="$D/data" XDG_STATE_HOME="$D/state" XDG_CACHE_HOME="$D/cache" GSETTINGS_BACKEND=memory XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=ubuntu:GNOME
mkdir -p "$HOME" "$XDG_RUNTIME_DIR" "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_STATE_HOME" "$XDG_CACHE_HOME"; chmod 700 "$XDG_RUNTIME_DIR"
export DBUS_SYSTEM_BUS_ADDRESS="$DBUS_SESSION_BUS_ADDRESS"
echo "$DBUS_SESSION_BUS_ADDRESS" > "$D/bus"
exec gnome-shell --headless --unsafe-mode --virtual-monitor 1024x600 --wayland-display "$N" --mode=user > "$D/shell.log" 2>&1
