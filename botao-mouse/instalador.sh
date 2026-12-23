#!/usr/bin/env bash
# Mouse compartilhado: um botão na barra do topo do Ubuntu 26.04 para o Deskflow 1.27.
# https://github.com/dupuqub/mouse-compartilhado-ubuntu
#
#   bash instalar.sh                   instala ou atualiza, e descobre sozinho qual é este PC
#   bash instalar.sh servidor          este é o PC do mouse: o mouse e o teclado estão nele
#   bash instalar.sh cliente [NOME]    este é o outro PC; NOME é o do PC do mouse na rede
#   bash instalar.sh remover           tira tudo o que este arquivo colocou
#
# Antes, os dois PCs já precisam se conectar pelo próprio Deskflow. Veja docs/deskflow.md.
#
# O que ele coloca no PC:
#   ~/.local/share/mouse-compartilhado/     o programa do botão e os ícones
#   ~/.config/systemd/user/$UNIDADE         abre o botão quando você entra na sessão
#   /etc/polkit-1/actions/$POLITICA         o texto da janela de senha (só isto usa sudo)
#
# Não instala acesso remoto e não desliga a criptografia do Deskflow. O copiar e colar
# usa a porta 24801 do PC do mouse, só na rede local, só com o botão ligado e só para o
# PC cuja impressão digital já foi confirmada no Deskflow.
# Rodar de novo atualiza, sem pedir a senha outra vez. No outro PC, a permissão do
# Deskflow é refeita uma única vez.
set -euo pipefail

UNIDADE='app-org.deskflow.deskflow@mouse.service'
POLITICA='local.mouse-compartilhado.policy'
PASTA="$HOME/.local/share/mouse-compartilhado"
SERVICOS="$HOME/.config/systemd/user"
ACOES='/etc/polkit-1/actions'
PACOTE='/usr/bin/deskflow-core'
FLATPAK='org.deskflow.deskflow'
AJUDA='https://github.com/dupuqub/mouse-compartilhado-ubuntu/blob/main/docs'

falhar() { printf '\nNão continuei: %s\n' "$1" >&2; exit 1; }
pausa() { read -r -p "$1" _ </dev/tty; }

papel=${1:-}
nome=${2:-}
case $papel in
  '' | servidor | cliente | remover) ;;
  *) falhar 'depois do nome do arquivo, use "servidor", "cliente", "remover" ou nada.' ;;
esac

[ "$(id -u)" -ne 0 ] || falhar 'rode sem sudo; a senha é pedida só na hora certa.'

if [ "$papel" = remover ]; then
  systemctl --user disable --now "$UNIDADE" 2>/dev/null || true
  rm -f "$SERVICOS/$UNIDADE"
  rm -rf "$PASTA"
  systemctl --user daemon-reload
  if [ -e "$ACOES/$POLITICA" ]; then
    pausa 'Falta tirar o texto da janela de senha. Aperte Enter e digite a senha do PC. '
    sudo rm -f "$ACOES/$POLITICA"
  fi
  echo 'Pronto, o botão foi removido. O Deskflow continua instalado.'
  exit 0
fi

# Conferências antes de mexer em qualquer coisa.
python3 -I -c 'import gi; gi.require_version("Gio", "2.0")' 2>/dev/null || falhar 'falta o pacote python3-gi.'
command -v pkcheck >/dev/null || falhar 'falta o programa pkcheck (pacote polkitd).'
[ "${XDG_SESSION_TYPE:-}" = wayland ] || falhar 'rode num terminal da própria área de trabalho, numa sessão Wayland.'
extensoes=$(gnome-extensions list --enabled 2>/dev/null || true)
case $extensoes in
  *appindicator*) ;;
  *) falhar 'os ícones de aplicativos na barra do topo estão desligados (extensão ubuntu-appindicators).' ;;
esac

# Qual Deskflow este PC usa: o pacote .deb ou o do Flathub?
if [ -x "$PACOTE" ] && [ -s "$HOME/.config/Deskflow/Deskflow.conf" ]; then
  ajustes="$HOME/.config/Deskflow"
  deskflow=("$PACOTE")
  opcoes=''
elif flatpak info "$FLATPAK" >/dev/null 2>&1 && [ -s "$HOME/.var/app/$FLATPAK/config/Deskflow/Deskflow.conf" ]; then
  ajustes="$HOME/.var/app/$FLATPAK/config/Deskflow"
  deskflow=(flatpak run --command=deskflow-core "$FLATPAK")
  opcoes=' --flatpak'
else
  falhar "o Deskflow ainda não foi instalado e aberto neste PC. Veja como em $AJUDA/deskflow.md"
fi
ajuste() { sed -n "s/^$1=//p" "$ajustes/Deskflow.conf" | head -n 1; }

versao=$("${deskflow[@]}" --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+(\.[0-9]+)?' | head -n 1 || true)
case $versao in
  1.27 | 1.27.*) ;;
  *) echo "Aviso: este botão foi feito para o Deskflow 1.27, e o deste PC é o ${versao:-de versão desconhecida}." ;;
esac

if [ -z "$papel" ]; then
  case $(ajuste coreMode) in
    1) papel=cliente ;;
    2) papel=servidor ;;
    *) falhar "o Deskflow deste PC ainda não sabe se o mouse está neste ou no outro. Veja como em $AJUDA/deskflow.md" ;;
  esac
fi

# O botão não confirma códigos: isso é feito uma vez, por você, nas janelas do Deskflow.
if [ "$(ajuste tlsEnabled)" = false ] || [ "$(ajuste checkPeerFingerprints)" = false ]; then
  falhar "a criptografia ou a confirmação dos códigos está desligada no Deskflow. Ligue as duas: $AJUDA/deskflow.md"
fi
if [ "$papel" = servidor ]; then aceitos=trusted-clients; else aceitos=trusted-servers; fi
if [ ! -s "$ajustes/tls/deskflow.pem" ] || [ ! -s "$ajustes/tls/$aceitos" ]; then
  falhar "os dois PCs ainda não se conectaram pelo Deskflow. Faça isso uma vez e rode de novo: $AJUDA/deskflow.md"
fi

nome_na_rede() {  # o nome que o PC deste endereço usa na rede local, como fulano.local
  timeout 8 gdbus call --system --timeout 6 --dest org.freedesktop.Avahi --object-path / \
    --method org.freedesktop.Avahi.Server.ResolveAddress -- -1 -1 "$1" 0 2>/dev/null \
    | grep -oE '[A-Za-z0-9-]+\.local' | head -n 1 || true
}

if [ "$papel" = servidor ]; then
  echo 'Este é o PC do mouse: o mouse e o teclado ligados nele controlam os dois.'
else
  # O endereço do PC do mouse pode mudar. Com o nome dele, o botão o encontra de novo.
  endereco=$(ajuste remoteHost)
  if [ -z "$nome" ]; then
    case $endereco in
      *[!0-9.]*) nome=$endereco ;;
      ?*) nome=$(nome_na_rede "$endereco") ;;
    esac
  fi
  case $nome in '' | *.*) ;; *) nome=$nome.local ;; esac
  case $nome in *[!A-Za-z0-9.-]* | -*) falhar "o nome do PC do mouse tem letras que não podem: $nome" ;; esac
  if [ -n "$nome" ]; then
    opcoes+=" --endereco $nome"
    echo "Este é o outro PC: ele usa o mouse e o teclado de $nome."
  elif [ -n "$endereco" ]; then
    echo "Este é o outro PC: ele usa o mouse e o teclado de $endereco."
    echo 'Aviso: não descobri o nome daquele PC. Se o endereço dele mudar, rode de novo com o nome:'
    echo '  bash instalar.sh cliente NOME'
  else
    falhar 'não sei qual é o PC do mouse. Rode de novo com o nome dele: bash instalar.sh cliente NOME'
  fi
fi
echo 'Se for o contrário, rode de novo com a palavra "servidor" (PC do mouse) ou "cliente" (o outro) no fim.'

extrair() { sed -n "/^#>>> $1\$/,/^#<<< $1\$/{//!p}" "$0" | sed 's/^#|//'; }

temporaria=$(mktemp -d)
trap 'rm -rf "$temporaria"' EXIT
extrair "$POLITICA" > "$temporaria/$POLITICA"

conhecido() { pkaction --action-id local.mouse-compartilhado.ligar >/dev/null 2>&1; }

if ! cmp -s "$temporaria/$POLITICA" "$ACOES/$POLITICA" || ! conhecido; then
  if [ -e "$ACOES/$POLITICA" ]; then
    echo 'Falta só o Ubuntu reler o pedido de senha do botão.'
  else
    echo 'O botão pede a senha do PC para ligar. Para o Ubuntu conhecer esse pedido,'
    echo 'preciso gravar um arquivo de texto do sistema, uma única vez.'
  fi
  echo
  pausa 'Aperte Enter e digite a senha do PC (ela não aparece enquanto você digita). '
  sudo install -D -m 0644 "$temporaria/$POLITICA" "$ACOES/$POLITICA" || falhar 'a senha não foi aceita.'
  # O Ubuntu só vigia as pastas que já existiam quando ele ligou. Se esta é nova, precisa reler.
  sleep 1
  conhecido || sudo systemctl reload polkit.service || true
fi

# O copiar e colar é um extra: se faltar algo para ele, o mouse é instalado do mesmo jeito.
python3 -I -c 'import gi; [gi.require_version(*x) for x in (("Gtk", "3.0"), ("Gdk", "3.0"), ("GioUnix", "2.0"))]' 2>/dev/null \
  || echo 'Aviso: falta o pacote gir1.2-gtk-3.0; sem ele, o copiar e colar não funciona.'
if [ "$papel" = servidor ] && grep -qs '^ENABLED=yes' /etc/ufw/ufw.conf; then
  echo "Aviso: o firewall está ligado. Para copiar e colar, libere a porta 24801. Veja como em $AJUDA/problemas.md"
fi

primeira_vez=1
[ -e "$PASTA/mouse_compartilhado.py" ] && primeira_vez=0

mkdir -p "$PASTA/icones" "$SERVICOS"
extrair mouse_compartilhado.py > "$PASTA/mouse_compartilhado.py"
extrair copiar_colar.py > "$PASTA/copiar_colar.py"
for icone in desligado espera ligado; do
  extrair "$icone.svg" > "$PASTA/icones/mouse-compartilhado-$icone-symbolic.svg"
done

cat > "$SERVICOS/$UNIDADE" <<FIM
[Unit]
Description=Botão do mouse compartilhado (Deskflow)
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=/usr/bin/python3 -I %h/.local/share/mouse-compartilhado/mouse_compartilhado.py $papel$opcoes
Restart=on-failure
RestartSec=2
TimeoutStopSec=6

[Install]
WantedBy=graphical-session.target
FIM

if [ "$papel" = cliente ] && [ ! -e "$PASTA/permissao-refeita" ]; then
  # A permissão antiga deixava o Deskflow ler o copiar e colar deste PC, e ele perdia a
  # conexão ao mandar um print. O nosso copiar e colar não usa essa permissão.
  echo 'Fechando o Deskflow para refazer a permissão sem copiar e colar...'
  systemctl --user stop "$UNIDADE" 2>/dev/null || true
  pkill -u "$(id -u)" -x deskflow || true
  pkill -u "$(id -u)" -x deskflow-core || true
  sleep 2
  # shellcheck disable=SC2086  # as opções não têm espaços nem caracteres especiais
  python3 -I "$PASTA/mouse_compartilhado.py" cliente $opcoes --refazer-permissao
  touch "$PASTA/permissao-refeita"
fi

systemctl --user daemon-reload
systemctl --user enable "$UNIDADE" 2>/dev/null || falhar 'o Ubuntu não aceitou abrir o botão no login.'
systemctl --user restart "$UNIDADE" || falhar 'o botão não abriu.'

for _ in $(seq 1 20); do
  conhecido && break
  sleep 0.5
done
conhecido || falhar 'o Ubuntu ainda não reconheceu o pedido de senha. Reinicie o PC e o botão funciona.'
systemctl --user is-active --quiet "$UNIDADE" || falhar 'o botão não abriu. Veja: journalctl --user -u '"$UNIDADE"

echo
if [ "$primeira_vez" = 1 ]; then
  echo 'Pronto. O ícone de mouse está na barra do topo. Clique nele e depois em Ligar.'
else
  echo 'Pronto, o botão foi atualizado e ficou desligado. Clique nele e depois em Ligar.'
fi
exit 0

# Daqui para baixo estão os arquivos que o instalador grava, do jeito que são.
