#!/usr/bin/env bash
# Sobe uma copia isolada do polkitd de verdade e repete o que aconteceu na instalacao.
# Uso (dentro do bwrap): teste_polkit.sh releia|toque|pasta|polkit-novo
set -u
v=$1; P=local.mouse-compartilhado.policy; A=/etc/polkit-1/actions; origem=$2
export DBUS_SYSTEM_BUS_ADDRESS="unix:path=$TMPDIR/bus"
cat > "$TMPDIR/bus.conf" <<FIM
<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>system</type><listen>unix:path=$TMPDIR/bus</listen><auth>EXTERNAL</auth>
<policy context="default"><allow user="*"/><allow own="*"/><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/></policy></busconfig>
FIM
dbus-daemon --config-file="$TMPDIR/bus.conf" --nofork --nopidfile 2>"$TMPDIR/bus.log" & sleep 0.5
/usr/lib/polkit-1/polkitd --no-debug --log-level=info > "$TMPDIR/polkitd.log" 2>&1 & pk=$!
for _ in $(seq 1 20); do pkaction --action-id org.freedesktop.policykit.exec >/dev/null 2>&1 && break; sleep 0.25; done
pkaction --action-id org.freedesktop.policykit.exec >/dev/null 2>&1 && echo "[$v] polkitd isolado no ar" || { echo "[$v] nao subiu"; cat "$TMPDIR/polkitd.log" "$TMPDIR/bus.log"; exit 1; }
conhece() { pkaction --action-id local.mouse-compartilhado.ligar >/dev/null 2>&1; }
espera() { local i; for i in $(seq 1 "$1"); do conhece && { echo "[$v]   reconheceu em ~$(( (i-1)*250 )) ms: $2"; return 0; }; sleep 0.25; done; echo "[$v]   NAO reconheceu em $(( $1/4 )) s: $2"; return 1; }
case $v in
  pasta) install -d -m 0755 "$A"; sleep 5; install -m 0644 "$origem/$P" "$A/$P"; espera 16 'pasta primeiro, 5 s, arquivo depois' ;;
  *) install -D -m 0644 "$origem/$P" "$A/$P"; espera 40 'como foi hoje (install -D)'
     case $v in
       releia) kill -HUP $pk; espera 16 'depois do releia (SIGHUP, o mesmo do systemctl reload)'; kill -0 $pk && echo "[$v]   polkitd segue de pe" ;;
       toque) install -m 0644 "$origem/$P" "$A/$P"; espera 16 'gravando o mesmo arquivo de novo' ;;
     esac ;;
esac
pkaction --action-id local.mouse-compartilhado.ligar --verbose 2>&1 | grep -E 'message|implicit' | sed "s/^/[$v]   /"
