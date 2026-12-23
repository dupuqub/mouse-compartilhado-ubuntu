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

#>>> local.mouse-compartilhado.policy
#|<?xml version="1.0" encoding="UTF-8"?>
#|<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD polkit Policy Configuration 1.0//EN" "http://www.freedesktop.org/software/polkit/policyconfig-1.dtd">
#|<policyconfig>
#|  <vendor>Mouse compartilhado</vendor>
#|  <!-- Só confere a senha de quem está usando o PC. Não dá permissão de administrador a nada. -->
#|  <action id="local.mouse-compartilhado.ligar">
#|    <description>Ligar o mouse e o teclado compartilhados</description>
#|    <message>Digite a senha deste PC para ligar o mouse e o teclado compartilhados</message>
#|    <icon_name>input-mouse</icon_name>
#|    <defaults>
#|      <allow_any>no</allow_any>
#|      <allow_inactive>no</allow_inactive>
#|      <allow_active>auth_self</allow_active>
#|    </defaults>
#|  </action>
#|</policyconfig>
#<<< local.mouse-compartilhado.policy

#>>> mouse_compartilhado.py
#|#!/usr/bin/python3 -I
#|"""Mouse compartilhado: um botão na barra do topo do Ubuntu para o Deskflow.
#|
#|"Ligar" pede a senha do PC (na janela do próprio Ubuntu; este programa nunca vê
#|a senha), inicia o Deskflow e o mantém funcionando: se ele fechar, religa; se a
#|tela for bloqueada, espera o desbloqueio. "Desligar" encerra tudo.
#|
#|Uso: mouse_compartilhado.py servidor|cliente [--flatpak] [--endereco NOME.local]
#|
#|"servidor" é o PC do mouse, onde o mouse e o teclado estão ligados; "cliente" é o
#|outro. São os nomes que o Deskflow dá.
#|
#|Este programa não abre porta nem dá acesso remoto. Quem conversa com o outro PC
#|é o Deskflow, com a criptografia e a impressão digital que já foram confirmadas.
#|O que é copiado passa por um programa à parte, o copiar_colar.py, que usa as
#|mesmas chaves e pode ser desligado no menu do botão.
#|"""
#|
#|import argparse
#|import gettext
#|import logging
#|import os
#|import re
#|import shutil
#|import signal
#|import sys
#|from logging.handlers import RotatingFileHandler
#|from pathlib import Path
#|
#|import gi
#|
#|gi.require_version("Gio", "2.0")
#|from gi.repository import Gio, GLib  # noqa: E402
#|
#|ACAO_SENHA = "local.mouse-compartilhado.ligar"
#|PASTA = Path(__file__).resolve().parent
#|REGISTRO = Path.home() / ".local/state/mouse-compartilhado/deskflow.log"
#|FLATPAK = "org.deskflow.deskflow"
#|CATALOGOS = ["/usr/share/locale-langpack", "/usr/share/locale"]  # as traduções do Ubuntu
#|
#|# Situações do botão.
#|DESLIGADO = "desligado"
#|SENHA = "senha"
#|LIGANDO = "ligando"
#|PERMISSAO = "permissao"
#|PROCURANDO = "procurando"
#|CONECTADO = "conectado"
#|RELIGANDO = "religando"
#|BLOQUEADO = "bloqueado"
#|
#|LINHA = re.compile(r"^(?:\[[^\]]*\]\s*)?(?:[A-Z]+:\s*)?(?P<texto>.*)$")
#|CLIENTE = re.compile(r'^client "(?P<nome>.+)" has (?P<oque>connected|disconnected)$')
#|# A permissão guardada do Ubuntu aparece no registro do Deskflow; não vai para o arquivo.
#|SEGREDO = re.compile(r"(restore token )\S+")
#|
#|
#|def ajustar_ini(caminho, secao, valores):
#|    """Troca só as chaves pedidas (None apaga) e deixa o resto do arquivo como está."""
#|    linhas = caminho.read_text(encoding="utf-8").splitlines() if caminho.exists() else []
#|    faltam = dict(valores)
#|    saida = []
#|
#|    def completar():
#|        fim = len(saida)
#|        while fim and not saida[fim - 1].strip():
#|            fim -= 1
#|        saida[fim:fim] = [f"{c}={v}" for c, v in faltam.items() if v is not None]
#|        faltam.clear()
#|
#|    dentro = False
#|    for linha in linhas:
#|        cabecalho = re.fullmatch(r"\s*\[(.+)\]\s*", linha)
#|        if cabecalho:
#|            if dentro:
#|                completar()
#|            dentro = cabecalho.group(1) == secao
#|        elif dentro and "=" in linha:
#|            chave = linha.split("=", 1)[0].strip()
#|            if chave in faltam:
#|                valor = faltam.pop(chave)
#|                if valor is None:
#|                    continue
#|                linha = f"{chave}={valor}"
#|        saida.append(linha)
#|    if dentro:
#|        completar()
#|    elif any(v is not None for v in faltam.values()):
#|        saida += ([""] if saida else []) + [f"[{secao}]"]
#|        completar()
#|
#|    if saida == linhas:
#|        return False
#|    caminho.parent.mkdir(parents=True, exist_ok=True)
#|    novo = caminho.with_name(caminho.name + ".novo")
#|    novo.write_text("\n".join(saida) + "\n", encoding="utf-8")
#|    if caminho.exists():
#|        shutil.copymode(caminho, novo)
#|    os.replace(novo, caminho)
#|    return True
#|
#|
#|def ler_ini(caminho, secao, chave):
#|    dentro = False
#|    for linha in caminho.read_text(encoding="utf-8").splitlines():
#|        cabecalho = re.fullmatch(r"\s*\[(.+)\]\s*", linha)
#|        if cabecalho:
#|            dentro = cabecalho.group(1) == secao
#|        elif dentro and linha.partition("=")[0].strip() == chave:
#|            return linha.partition("=")[2].strip()
#|    return None
#|
#|
#|def acompanhar(fluxo, ao_ler, ao_acabar, resto=b""):
#|    """Entrega cada linha que outro programa escreve, sem travar o botão."""
#|
#|    def leu(fluxo, resultado):
#|        try:
#|            pedaco = fluxo.read_bytes_finish(resultado).get_data()
#|        except GLib.Error:
#|            pedaco = None
#|        if not pedaco:  # o programa fechou
#|            ao_acabar()
#|            return
#|        *linhas, sobra = (resto + pedaco).split(b"\n")
#|        for linha in linhas:
#|            ao_ler(linha.decode("utf-8", "replace"))
#|        acompanhar(fluxo, ao_ler, ao_acabar, sobra)
#|
#|    fluxo.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, None, leu)
#|
#|
#|def processos(nomes):
#|    """PIDs deste usuário com esses nomes, inclusive o que roda dentro do Flatpak."""
#|    achados = []
#|    for pasta in Path("/proc").iterdir():
#|        if not pasta.name.isdigit():
#|            continue
#|        try:
#|            if pasta.stat().st_uid == os.getuid() and (pasta / "comm").read_text().strip() in nomes:
#|                achados.append(int(pasta.name))
#|        except OSError:
#|            continue
#|    return achados
#|
#|
#|def no_idioma_do_ubuntu(texto):
#|    """Um nome das janelas de permissão do Ubuntu, como ele aparece nesta sessão."""
#|    for pasta in CATALOGOS:
#|        traduzido = gettext.translation("xdg-desktop-portal-gnome", pasta, fallback=True).gettext(texto)
#|        if traduzido != texto:
#|            return traduzido.replace("_", "")
#|    return texto.replace("_", "")
#|
#|
#|class Papel:
#|    """O que muda entre os dois PCs, e onde fica o Deskflow de cada um."""
#|
#|    ajustes = {"log": {"level": "Debug", "toFile": "false"}}  # o botão acompanha o que o Deskflow escreve
#|
#|    def __init__(self, flatpak=False):
#|        casa, pasta, self.comando = Path.home(), ".config", ["/usr/bin/deskflow-core", self.modo]
#|        if flatpak:
#|            casa, pasta = casa / ".var/app" / FLATPAK, "config"
#|            self.comando = ["flatpak", "run", "--die-with-parent", "--command=deskflow-core", FLATPAK, self.modo]
#|        self.conf = casa / pasta / "Deskflow/Deskflow.conf"
#|        self.guardados = casa / ".local/state/Deskflow.state"
#|        self.janela, self.aceitar = no_idioma_do_ubuntu(self.janela), no_idioma_do_ubuntu("_Share")
#|
#|
#|class Servidor(Papel):
#|    """O PC do mouse: onde o mouse e o teclado estão ligados."""
#|
#|    nome, modo, janela = "servidor", "server", "Capture Input"
#|    # O copiar e colar do Deskflow fica desligado, porque o nosso faz esse trabalho.
#|    ajustes = Papel.ajustes | {"server": {"enableClipboard": "false"}}
#|    procurando = "Esperando o outro PC"
#|    pronto = "Para usar o outro PC, leve a seta até a borda da tela do lado dele."
#|    falhas_seguidas = 3  # cada nova tentativa abre a janela de permissão outra vez
#|
#|    def passos(self):
#|        return f"ligue a chave e clique em {self.aceitar}."
#|
#|
#|class Cliente(Papel):
#|    """O outro PC: o que recebe o mouse e o teclado."""
#|
#|    nome, modo, janela = "cliente", "client", "Remote Desktop"
#|    procurando = "Procurando o outro PC"
#|    pronto = "O mouse e o teclado do outro PC já funcionam aqui. A volta é pela borda por onde a seta entrou."
#|    falhas_seguidas = 5
#|
#|    def passos(self):
#|        ligar, desligado, marcar = map(
#|            no_idioma_do_ubuntu, ("Allow Remote _Interaction", "Allow _Clipboard Access", "_Remember This Selection")
#|        )
#|        return f"ligue {ligar}, deixe {desligado} desligado, marque {marcar} e clique em {self.aceitar}."
#|
#|    def refazer_permissao(self):
#|        """Esquece a permissão guardada, para o Ubuntu perguntar de novo sem copiar e colar.
#|
#|        A segunda chave diz ao Deskflow para aceitar "sem copiar e colar" já na
#|        primeira janela, em vez de insistir com outra.
#|        """
#|        ajustar_ini(self.guardados, "client", {"xdpRestoreToken": None, "xdpClipboardRetried": "true"})
#|
#|
#|XML_ITEM = """
#|<node><interface name="org.kde.StatusNotifierItem">
#|  <property name="Category" type="s" access="read"/>
#|  <property name="Id" type="s" access="read"/>
#|  <property name="Title" type="s" access="read"/>
#|  <property name="Status" type="s" access="read"/>
#|  <property name="IconName" type="s" access="read"/>
#|  <property name="IconThemePath" type="s" access="read"/>
#|  <property name="IconAccessibleDesc" type="s" access="read"/>
#|  <property name="ItemIsMenu" type="b" access="read"/>
#|  <property name="Menu" type="o" access="read"/>
#|  <signal name="NewIcon"/>
#|  <signal name="NewAccessibleDesc"/>
#|</interface></node>"""
#|
#|XML_MENU = """
#|<node><interface name="com.canonical.dbusmenu">
#|  <property name="Version" type="u" access="read"/>
#|  <property name="TextDirection" type="s" access="read"/>
#|  <property name="Status" type="s" access="read"/>
#|  <property name="IconThemePath" type="as" access="read"/>
#|  <method name="GetLayout">
#|    <arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="as" direction="in"/>
#|    <arg type="u" direction="out"/><arg type="(ia{sv}av)" direction="out"/>
#|  </method>
#|  <method name="GetGroupProperties">
#|    <arg type="ai" direction="in"/><arg type="as" direction="in"/><arg type="a(ia{sv})" direction="out"/>
#|  </method>
#|  <method name="GetProperty">
#|    <arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/>
#|  </method>
#|  <method name="Event">
#|    <arg type="i" direction="in"/><arg type="s" direction="in"/>
#|    <arg type="v" direction="in"/><arg type="u" direction="in"/>
#|  </method>
#|  <method name="EventGroup">
#|    <arg type="a(isvu)" direction="in"/><arg type="ai" direction="out"/>
#|  </method>
#|  <method name="AboutToShow">
#|    <arg type="i" direction="in"/><arg type="b" direction="out"/>
#|  </method>
#|  <method name="AboutToShowGroup">
#|    <arg type="ai" direction="in"/><arg type="ai" direction="out"/><arg type="ai" direction="out"/>
#|  </method>
#|  <signal name="LayoutUpdated"><arg type="u"/><arg type="i"/></signal>
#|</interface></node>"""
#|
#|
#|class Barra:
#|    """Ícone e menu na barra do topo, pelo indicador de aplicativos do Ubuntu."""
#|
#|    ITEM, MENU = "/StatusNotifierItem", "/MenuBar"
#|    BOTAO, DIVISA, SITUACAO, COPIA = 1, 2, 3, 4
#|
#|    def __init__(self, con, ao_clicar, ao_marcar_copia):
#|        self.con, self.cliques = con, {self.BOTAO: ao_clicar, self.COPIA: ao_marcar_copia}
#|        self.icone, self.acao, self.situacao = "desligado", "Ligar", ""
#|        self.copia, self.copia_marcada = "", False
#|        self.revisao = 1
#|        item = Gio.DBusNodeInfo.new_for_xml(XML_ITEM).interfaces[0]
#|        menu = Gio.DBusNodeInfo.new_for_xml(XML_MENU).interfaces[0]
#|        con.register_object_with_closures2(self.ITEM, item, None, self._ler_item, None)
#|        con.register_object_with_closures2(self.MENU, menu, self._chamada, self._ler_menu, None)
#|        # O indicador some e volta quando a barra reinicia; é preciso se registrar de novo.
#|        Gio.bus_watch_name_on_connection(
#|            con, "org.kde.StatusNotifierWatcher", Gio.BusNameWatcherFlags.NONE, self._registrar, None
#|        )
#|
#|    def _registrar(self, con, _nome, dono):
#|        con.call(
#|            dono, "/StatusNotifierWatcher", "org.kde.StatusNotifierWatcher",
#|            "RegisterStatusNotifierItem", GLib.Variant("(s)", (self.ITEM,)),
#|            None, Gio.DBusCallFlags.NONE, -1, None, None,
#|        )
#|
#|    def mostrar(self, *novo):
#|        if novo == (self.icone, self.acao, self.situacao, self.copia, self.copia_marcada):
#|            return
#|        self.icone, self.acao, self.situacao, self.copia, self.copia_marcada = novo
#|        self.revisao += 1
#|        for sinal in ("NewIcon", "NewAccessibleDesc"):
#|            self.con.emit_signal(None, self.ITEM, "org.kde.StatusNotifierItem", sinal, None)
#|        self.con.emit_signal(
#|            None, self.MENU, "com.canonical.dbusmenu", "LayoutUpdated", GLib.Variant("(ui)", (self.revisao, 0))
#|        )
#|
#|    def _ler_item(self, _con, _quem, _caminho, _interface, nome):
#|        return {
#|            "Category": GLib.Variant("s", "Hardware"),
#|            "Id": GLib.Variant("s", "mouse-compartilhado"),
#|            "Title": GLib.Variant("s", "Mouse compartilhado"),
#|            "Status": GLib.Variant("s", "Active"),
#|            "IconName": GLib.Variant("s", f"mouse-compartilhado-{self.icone}-symbolic"),
#|            "IconThemePath": GLib.Variant("s", str(PASTA / "icones")),
#|            "IconAccessibleDesc": GLib.Variant("s", f"Mouse compartilhado: {self.situacao}"),
#|            "ItemIsMenu": GLib.Variant("b", True),
#|            "Menu": GLib.Variant("o", self.MENU),
#|        }[nome]
#|
#|    def _ler_menu(self, _con, _quem, _caminho, _interface, nome):
#|        return {
#|            "Version": GLib.Variant("u", 3),
#|            "TextDirection": GLib.Variant("s", "ltr"),
#|            "Status": GLib.Variant("s", "normal"),
#|            "IconThemePath": GLib.Variant("as", []),
#|        }[nome]
#|
#|    def _itens(self):
#|        return {
#|            self.BOTAO: {"label": GLib.Variant("s", self.acao)},
#|            self.COPIA: {
#|                "label": GLib.Variant("s", self.copia),
#|                "toggle-type": GLib.Variant("s", "checkmark"),
#|                "toggle-state": GLib.Variant("i", int(self.copia_marcada)),
#|            },
#|            self.DIVISA: {"type": GLib.Variant("s", "separator")},
#|            self.SITUACAO: {"label": GLib.Variant("s", self.situacao), "enabled": GLib.Variant("b", False)},
#|        }
#|
#|    def _chamada(self, _con, _quem, _caminho, _interface, metodo, dados, resposta):
#|        dados = dados.unpack()
#|        itens = self._itens()
#|        if metodo == "GetLayout":
#|            if dados[0] == 0:
#|                filhos = [GLib.Variant("(ia{sv}av)", (i, p, [])) for i, p in itens.items()]
#|                raiz = (0, {"children-display": GLib.Variant("s", "submenu")}, filhos)
#|            else:
#|                raiz = (dados[0], itens.get(dados[0], {}), [])
#|            resposta.return_value(GLib.Variant("(u(ia{sv}av))", (self.revisao, raiz)))
#|        elif metodo == "GetGroupProperties":
#|            pedidos = dados[0] or list(itens)
#|            resposta.return_value(GLib.Variant("(a(ia{sv}))", ([(i, itens[i]) for i in pedidos if i in itens],)))
#|        elif metodo == "GetProperty":
#|            valor = itens.get(dados[0], {}).get(dados[1])
#|            if valor is None:
#|                resposta.return_dbus_error("com.canonical.dbusmenu.Error", "propriedade desconhecida")
#|            else:
#|                resposta.return_value(GLib.Variant("(v)", (valor,)))
#|        elif metodo == "Event":
#|            resposta.return_value(None)
#|            self._evento(dados[0], dados[1])
#|        elif metodo == "EventGroup":
#|            resposta.return_value(GLib.Variant("(ai)", ([],)))
#|            for evento in dados[0]:
#|                self._evento(evento[0], evento[1])
#|        elif metodo == "AboutToShow":
#|            resposta.return_value(GLib.Variant("(b)", (False,)))
#|        elif metodo == "AboutToShowGroup":
#|            resposta.return_value(GLib.Variant("(aiai)", ([], [])))
#|
#|    def _evento(self, item, tipo):
#|        if tipo == "clicked" and item in self.cliques:
#|            self.cliques[item]()
#|
#|
#|class Avisos:
#|    """Um balão de aviso por vez; o novo substitui o anterior."""
#|
#|    def __init__(self, con):
#|        self.con, self.numero = con, 0
#|
#|    def mostrar(self, titulo, texto, passageiro=False):
#|        dicas = {"transient": GLib.Variant("b", passageiro), "urgency": GLib.Variant("y", 1)}
#|        self.con.call(
#|            "org.freedesktop.Notifications", "/org/freedesktop/Notifications",
#|            "org.freedesktop.Notifications", "Notify",
#|            GLib.Variant(
#|                "(susssasa{sv}i)",
#|                ("Mouse compartilhado", self.numero, "input-mouse", titulo, texto, [], dicas, -1),
#|            ),
#|            GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, -1, None, self._guardar,
#|        )
#|
#|    def _guardar(self, con, resultado):
#|        try:
#|            self.numero = con.call_finish(resultado).unpack()[0]
#|        except GLib.Error:
#|            self.numero = 0
#|
#|
#|class Tela:
#|    """Sabe se a tela está bloqueada e avisa quando isso muda."""
#|
#|    NOME, CAMINHO = "org.gnome.ScreenSaver", "/org/gnome/ScreenSaver"
#|
#|    def __init__(self, con, ao_mudar):
#|        self.con = con
#|        con.signal_subscribe(
#|            self.NOME, self.NOME, "ActiveChanged", self.CAMINHO, None, Gio.DBusSignalFlags.NONE,
#|            lambda *sinal: ao_mudar(sinal[5].unpack()[0]),
#|        )
#|
#|    def bloqueada(self):
#|        try:
#|            return self.con.call_sync(
#|                self.NOME, self.CAMINHO, self.NOME, "GetActive", None,
#|                GLib.VariantType("(b)"), Gio.DBusCallFlags.NO_AUTO_START, 2000, None,
#|            ).unpack()[0]
#|        except GLib.Error:
#|            return False
#|
#|
#|class Copia:
#|    """O copiar e colar: um programa à parte, aberto só com os dois PCs conectados.
#|
#|    Se ele falhar, o mouse e o teclado continuam funcionando.
#|    """
#|
#|    PROGRAMA = PASTA / "copiar_colar.py"
#|    DESMARCADA = REGISTRO.with_name("copiar-e-colar-desligado")
#|    PAUSA = 3000  # ms antes de abrir de novo
#|    FOLGA = 30000  # ms: numa queda curta do Deskflow, continua aberto
#|    VIDA_CURTA, FALHAS_SEGUIDAS = 20, 3
#|
#|    def __init__(self, papel, ao_mudar, anotar):
#|        self.papel, self.ao_mudar, self.anotar = papel, ao_mudar, anotar
#|        self.marcada = not self.DESMARCADA.exists()
#|        self.conectado = self.junto = False
#|        self.processo, self.falhas, self.relogio, self.adeus = None, 0, 0, 0
#|
#|    def situacao(self):
#|        """O que aparece no menu: o texto e se fica marcado."""
#|        texto = "Copiar e colar"
#|        if self.marcada and self.conectado:
#|            if self.falhas >= self.FALHAS_SEGUIDAS:
#|                texto += " (não abriu)"
#|            elif not self.junto:
#|                texto += " (esperando o outro PC)"
#|        return texto, self.marcada
#|
#|    def alternar(self):
#|        self.marcada = not self.marcada
#|        self.anotar(f"copiar e colar {'ligado' if self.marcada else 'desligado'} no menu")
#|        if self.marcada:
#|            self.DESMARCADA.unlink(missing_ok=True)
#|        else:
#|            self.DESMARCADA.touch()
#|        self._refazer()
#|
#|    def acompanhar(self, conectado, folga=False):
#|        if self.adeus:
#|            GLib.source_remove(self.adeus)
#|            self.adeus = 0
#|        if conectado == self.conectado:
#|            return
#|        if folga and not conectado:
#|            self.adeus = GLib.timeout_add(self.FOLGA, self._acabou_a_folga)
#|            return
#|        self.conectado = conectado
#|        self._refazer()
#|
#|    def _acabou_a_folga(self):
#|        self.adeus, self.conectado = 0, False
#|        self._refazer()
#|        return GLib.SOURCE_REMOVE
#|
#|    def _refazer(self):
#|        self._fechar()
#|        self.falhas = 0
#|        if self.marcada and self.conectado:
#|            self._abrir()
#|        self.ao_mudar()
#|
#|    def _abrir(self):
#|        self.relogio = 0
#|        comando = [
#|            sys.executable, "-I", str(self.PROGRAMA), self.papel.nome, "--tls", str(self.papel.conf.parent / "tls")
#|        ]
#|        try:
#|            if self.papel.nome == "cliente":
#|                comando += ["--endereco", ler_ini(self.papel.conf, "client", "remoteHost") or ""]
#|            processo = Gio.Subprocess.new(
#|                comando,
#|                Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE,
#|            )
#|        except (OSError, GLib.Error) as erro:
#|            self.anotar(f"copiar e colar: não abriu: {erro}")
#|            self.falhas = self.FALHAS_SEGUIDAS
#|            return GLib.SOURCE_REMOVE
#|        self.processo, inicio = processo, GLib.get_monotonic_time()
#|        acompanhar(
#|            processo.get_stdout_pipe(),
#|            lambda linha: self._ouvir(processo, linha),
#|            lambda: processo.wait_async(None, lambda p, r: self._fechou(p, r, inicio)),
#|        )
#|        return GLib.SOURCE_REMOVE
#|
#|    def _ouvir(self, processo, linha):
#|        if processo is not self.processo:
#|            return
#|        self.anotar(f"copiar e colar: {linha}")
#|        palavra = linha.partition(" ")[0]
#|        if palavra in ("conectado", "desconectado"):
#|            self.junto = palavra == "conectado"
#|            self.ao_mudar()
#|
#|    def _fechou(self, processo, resultado, inicio):
#|        processo.wait_finish(resultado)
#|        if processo is not self.processo:
#|            return
#|        vida = (GLib.get_monotonic_time() - inicio) / 1e6
#|        self.anotar(f"copiar e colar: fechou sozinho depois de {vida:.0f} s")
#|        self.processo, self.junto = None, False
#|        self.falhas = self.falhas + 1 if vida < self.VIDA_CURTA else 1
#|        if self.falhas < self.FALHAS_SEGUIDAS:
#|            self.relogio = GLib.timeout_add(self.PAUSA, self._abrir)
#|        self.ao_mudar()
#|
#|    def _fechar(self):
#|        if self.relogio:
#|            GLib.source_remove(self.relogio)
#|            self.relogio = 0
#|        processo, self.processo, self.junto = self.processo, None, False
#|        if processo:
#|            processo.send_signal(signal.SIGTERM)
#|            GLib.timeout_add(2000, lambda: processo.force_exit() or GLib.SOURCE_REMOVE)
#|
#|
#|class Tentativas:
#|    """Junta numa linha do registro as tentativas seguidas de achar o PC do mouse.
#|
#|    Com aquele PC desligado, o Deskflow tenta sem parar e escreve 6 linhas por vez. Sem isto,
#|    uma hora de espera apagava do registro tudo o que tinha acontecido antes.
#|    """
#|
#|    INTEIRAS = 3  # as primeiras vão por extenso
#|    LINHAS = (
#|        "connecting to '", "opening new socket", "openssl version", "closing socket",
#|        "failed to connect to server", "retry in ",
#|    )
#|
#|    def __init__(self, escrever):
#|        self.escrever = escrever
#|        self._zerar()
#|
#|    def _zerar(self):
#|        self.vezes = 0
#|        self.motivos = set()
#|        self.desde = None
#|
#|    def guardar(self, texto):
#|        """Diz se esta linha do Deskflow vai para o registro."""
#|        if not texto.startswith(self.LINHAS):
#|            self.fechar()
#|            return True
#|        if texto.startswith("connecting to '"):
#|            self.vezes += 1
#|            self.desde = self.desde or GLib.DateTime.new_now_local()
#|        novidade = texto.startswith("failed to connect to server") and texto not in self.motivos
#|        if novidade:
#|            self.motivos.add(texto)
#|        return novidade or self.vezes <= self.INTEIRAS
#|
#|    def fechar(self):
#|        """Aconteceu outra coisa: escreve quantas foram."""
#|        vezes, desde = self.vezes, self.desde
#|        self._zerar()
#|        if vezes > self.INTEIRAS:
#|            self.escrever(f"procurei o outro PC {vezes} vezes seguidas, desde {desde.format('%d/%m %H:%M:%S')}")
#|
#|
#|class Compartilhador:
#|    """Liga, desliga e mantém o Deskflow funcionando."""
#|
#|    ESPERA_PERMISSAO = 1500  # ms: com a permissão lembrada, nenhuma janela aparece
#|    ESPERA_OUTRO_PC = 25000
#|    ESPERA_BLOQUEIO = 1500  # ao bloquear, o Deskflow fecha um instante antes da tela
#|    TENTATIVAS = [500, 1000, 3000, 8000, 15000]
#|    VIDA_CURTA = 20  # segundos: fechou antes disso, conta como falha seguida
#|
#|    def __init__(self, papel, endereco, con, registro):
#|        self.papel, self.endereco, self.registro = papel, endereco, registro
#|        self.tentativas = Tentativas(self._escrever)
#|        self.copia = Copia(papel, self._mostrar, self._anotar)
#|        self.barra = Barra(con, self.clicar, self.copia.alternar)
#|        self.avisos = Avisos(con)
#|        self.tela = Tela(con, self._tela_mudou)
#|        self.estado = DESLIGADO
#|        self.ligado = False
#|        self.senha = None
#|        self.nucleo = None
#|        self.rodada = 0  # muda a cada início ou parada; respostas de rodadas antigas são ignoradas
#|        self.relogios = {}
#|        self._zerar()
#|        self._mudar(DESLIGADO)
#|
#|    def _zerar(self):
#|        self.falhas = 0
#|        self.avisou_conexao = self.avisou_procura = False
#|        self._zerar_rodada()
#|
#|    def _zerar_rodada(self):
#|        self.permitido = self.recusado = False
#|        self.conectados = set()
#|        self.inicio = GLib.get_monotonic_time()
#|
#|    # Botão
#|
#|    def clicar(self):
#|        if self.estado == SENHA:
#|            self.senha.force_exit()
#|        elif self.ligado:
#|            self.desligar("pedido no botão")
#|        else:
#|            self._pedir_senha()
#|
#|    def _pedir_senha(self):
#|        # O próprio Ubuntu mostra a janela e confere a senha; aqui só chega "sim" ou "não".
#|        inicio = Path("/proc/self/stat").read_text().rpartition(")")[2].split()[19]
#|        quem = f"{os.getpid()},{inicio},{os.getuid()}"
#|        try:
#|            self.senha = Gio.Subprocess.new(
#|                ["pkcheck", "--action-id", ACAO_SENHA, "--process", quem, "--allow-user-interaction"],
#|                Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE,
#|            )
#|        except GLib.Error as erro:
#|            self._anotar(f"não consegui pedir a senha: {erro.message}")
#|            self.avisos.mostrar("Não liguei", "O Ubuntu não conseguiu abrir a janela de senha.")
#|            return
#|        self._mudar(SENHA)
#|        self.senha.wait_async(None, self._senha_respondida)
#|
#|    def _senha_respondida(self, processo, resultado):
#|        processo.wait_finish(resultado)
#|        self.senha = None
#|        codigo = processo.get_exit_status() if processo.get_if_exited() else 3
#|        if codigo == 0:
#|            self._ligar()
#|            return
#|        self._mudar(DESLIGADO)
#|        if codigo != 3:  # 3 = a pessoa fechou a janela
#|            self._anotar(f"senha não confirmada (pkcheck saiu com {codigo})")
#|            self.avisos.mostrar("Não liguei", "A senha não foi confirmada.")
#|
#|    def _ligar(self):
#|        self._anotar("ligado no botão")
#|        self.ligado = True
#|        self._zerar()
#|        self._mudar(LIGANDO)
#|        # A janela do Deskflow, se estiver aberta, impediria este de iniciar.
#|        self._encerrar({"deskflow", "deskflow-core"}, self._preparar)
#|
#|    def desligar(self, motivo):
#|        self._anotar(f"desligado: {motivo}")
#|        self.ligado = False
#|        self.rodada += 1
#|        self.nucleo = None
#|        self._parar_relogios()
#|        self._mudar(DESLIGADO)
#|        self._encerrar({"deskflow-core"}, lambda: None)
#|
#|    # Deskflow
#|
#|    def _encerrar(self, nomes, depois):
#|        rodada = self.rodada
#|        prazo = GLib.get_monotonic_time() + 3_000_000
#|        alvos = processos(nomes)
#|        self._sinalizar(alvos, signal.SIGTERM)
#|
#|        def conferir():
#|            vivos = [pid for pid in alvos if pid in processos(nomes)]
#|            if vivos and GLib.get_monotonic_time() < prazo:
#|                return GLib.SOURCE_CONTINUE
#|            self._sinalizar(vivos, signal.SIGKILL)
#|            if rodada == self.rodada:
#|                depois()
#|            return GLib.SOURCE_REMOVE
#|
#|        if alvos:
#|            GLib.timeout_add(100, conferir)
#|        else:
#|            conferir()
#|
#|    @staticmethod
#|    def _sinalizar(pids, sinal):
#|        for pid in pids:
#|            try:
#|                os.kill(pid, sinal)
#|            except ProcessLookupError:
#|                pass
#|
#|    def _preparar(self):
#|        """Confere o endereço do outro PC (ele pode mudar) e os ajustes do Deskflow."""
#|        try:
#|            for secao, valores in self.papel.ajustes.items():
#|                ajustar_ini(self.papel.conf, secao, valores)
#|        except OSError as erro:
#|            self._anotar(f"não consegui ajustar {self.papel.conf}: {erro}")
#|        if not self.endereco:
#|            self._iniciar()
#|            return
#|        rodada = self.rodada
#|        busca = Gio.Subprocess.new(
#|            ["timeout", "4", "getent", "ahostsv4", self.endereco],
#|            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE,
#|        )
#|
#|        def achou(processo, resultado):
#|            texto = processo.communicate_utf8_finish(resultado)[1] or ""
#|            if rodada != self.rodada or not self.ligado:
#|                return
#|            numero = texto.split()[0] if texto.split() else None
#|            if numero and ajustar_ini(self.papel.conf, "client", {"remoteHost": numero}):
#|                self._anotar(f"o outro PC agora está em {numero}")
#|            self._iniciar()
#|
#|        busca.communicate_utf8_async(None, None, achou)
#|
#|    def _iniciar(self):
#|        if not self.ligado:
#|            return
#|        self.rodada += 1
#|        self._zerar_rodada()
#|        self._mudar(LIGANDO)
#|        try:
#|            self.nucleo = Gio.Subprocess.new(
#|                self.papel.comando, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE
#|            )
#|        except GLib.Error as erro:
#|            self.desligar(f"o Deskflow não abriu: {erro.message}")
#|            self.avisos.mostrar("Não liguei", "Não encontrei o Deskflow neste PC.")
#|            return
#|        nucleo, rodada = self.nucleo, self.rodada
#|
#|        def linha_nova(linha):
#|            texto = LINHA.match(linha)["texto"]
#|            if self.tentativas.guardar(texto):
#|                self.registro.info(SEGREDO.sub(r"\1(oculto)", linha))
#|            if rodada == self.rodada:
#|                self._entender(texto)
#|
#|        acompanhar(
#|            nucleo.get_stdout_pipe(), linha_nova,
#|            lambda: nucleo.wait_async(None, lambda p, r: self._fechou(p, r, rodada)),
#|        )
#|
#|    def _entender(self, texto):
#|        """Acompanha a conexão pelas mensagens do Deskflow 1.27."""
#|        if texto.startswith(("setting up input capture session", "setting up remote desktop session")):
#|            self.permitido = self.recusado = False
#|            self._relogio("permissao", self.ESPERA_PERMISSAO, self._cobrar_permissao)
#|        elif texto == "connected to eis":
#|            self.permitido, self.recusado = True, False
#|        elif "session was closed" in texto:
#|            self.permitido = False
#|        elif texto.startswith((
#|            "failed to initialize input capture session", "failed to start input capture session",
#|            "failed to initialize remote desktop session", "failed to start portal remote desktop session",
#|        )):
#|            self.recusado = True
#|        elif texto == "connected to server":
#|            self.conectados.add("servidor")
#|        elif texto == "disconnected from server":
#|            self.conectados.discard("servidor")
#|        elif achado := CLIENTE.match(texto):
#|            if achado["oque"] == "connected":
#|                self.conectados.add(achado["nome"])
#|            else:
#|                self.conectados.discard(achado["nome"])
#|        else:
#|            return
#|        self._avaliar()
#|
#|    def _avaliar(self):
#|        if not self.permitido:
#|            # Enquanto o Deskflow daqui segue vivo, ele mesmo pede a permissão de novo.
#|            if self.estado in (PROCURANDO, CONECTADO):
#|                self._mudar(BLOQUEADO if self.tela.bloqueada() else RELIGANDO)
#|        elif self.conectados:
#|            self._mudar(CONECTADO)
#|            if not self.avisou_conexao:
#|                self.avisou_conexao = self.avisou_procura = True
#|                self.avisos.mostrar("Conectado", self.papel.pronto, passageiro=True)
#|        else:
#|            self._mudar(PROCURANDO)
#|            if not self.avisou_procura:
#|                self._relogio("procura", self.ESPERA_OUTRO_PC, self._cobrar_outro_pc)
#|
#|    def _cobrar_permissao(self):
#|        if self.permitido or not self.nucleo:
#|            return
#|        if self.tela.bloqueada():
#|            self._mudar(BLOQUEADO)
#|            return
#|        self._mudar(PERMISSAO)
#|        self.avisos.mostrar("Falta um passo", f"Na janela {self.papel.janela}, {self.papel.passos()}")
#|
#|    def _cobrar_outro_pc(self):
#|        if self.estado == PROCURANDO and not self.avisou_procura:
#|            self.avisou_procura = True
#|            self.avisos.mostrar(
#|                "Ainda não achei o outro PC",
#|                "Veja se o botão de lá está ligado e se os dois PCs estão na mesma rede.",
#|            )
#|
#|    def _fechou(self, processo, resultado, rodada):
#|        processo.wait_finish(resultado)
#|        if rodada != self.rodada or not self.ligado:
#|            return
#|        self.nucleo = None
#|        vida = (GLib.get_monotonic_time() - self.inicio) / 1e6
#|        como = f"código {processo.get_exit_status()}" if processo.get_if_exited() else "travamento"
#|        self._anotar(f"o Deskflow fechou sozinho depois de {vida:.0f} s ({como})")
#|        self._mudar(RELIGANDO)
#|        self._relogio("decidir", self.ESPERA_BLOQUEIO, lambda: self._decidir(vida))
#|
#|    def _decidir(self, vida):
#|        if self.tela.bloqueada():
#|            self._mudar(BLOQUEADO)  # continua em _tela_mudou
#|            return
#|        if self.recusado:
#|            self.desligar("a permissão não foi dada")
#|            self.avisos.mostrar(
#|                "Não liguei", f"A janela {self.papel.janela} foi fechada. Clique em Ligar para tentar de novo."
#|            )
#|            return
#|        self.falhas = self.falhas + 1 if vida < self.VIDA_CURTA else 0
#|        if self.falhas >= self.papel.falhas_seguidas:
#|            self.desligar("o Deskflow fechou várias vezes seguidas")
#|            self.avisos.mostrar("Desliguei", f"O Deskflow fechou várias vezes seguidas. O registro está em {REGISTRO}")
#|            return
#|        self._relogio("religar", self.TENTATIVAS[self.falhas], self._preparar)
#|
#|    def _tela_mudou(self, bloqueada):
#|        if bloqueada or not self.ligado or self.estado != BLOQUEADO:
#|            return
#|        if self.nucleo:
#|            self._relogio("permissao", self.ESPERA_PERMISSAO, self._cobrar_permissao)
#|        else:
#|            self._relogio("religar", 1000, self._preparar)
#|
#|    # Apoio
#|
#|    def _mudar(self, estado):
#|        self.estado = estado
#|        self.copia.acompanhar(estado == CONECTADO, folga=estado in (LIGANDO, PROCURANDO, RELIGANDO))
#|        self._mostrar()
#|
#|    def _mostrar(self):
#|        icone = {DESLIGADO: "desligado", CONECTADO: "ligado"}.get(self.estado, "espera")
#|        acao = {DESLIGADO: "Ligar", SENHA: "Cancelar"}.get(self.estado, "Desligar")
#|        situacao = {
#|            DESLIGADO: "Mouse compartilhado desligado",
#|            SENHA: "Esperando a senha deste PC",
#|            LIGANDO: "Ligando…",
#|            PERMISSAO: f"Clique em {self.papel.aceitar} na janela {self.papel.janela}",
#|            PROCURANDO: self.papel.procurando,
#|            CONECTADO: "Conectado ao outro PC",
#|            RELIGANDO: "Caiu, religando…",
#|            BLOQUEADO: "Pausado: tela bloqueada",
#|        }[self.estado]
#|        self.barra.mostrar(icone, acao, situacao, *self.copia.situacao())
#|
#|    def _relogio(self, nome, espera, funcao):
#|        self._parar_relogio(nome)
#|
#|        def tocar():
#|            self.relogios.pop(nome, None)
#|            funcao()
#|            return GLib.SOURCE_REMOVE
#|
#|        self.relogios[nome] = GLib.timeout_add(espera, tocar)
#|
#|    def _parar_relogio(self, nome):
#|        if nome in self.relogios:
#|            GLib.source_remove(self.relogios.pop(nome))
#|
#|    def _parar_relogios(self):
#|        for nome in list(self.relogios):
#|            self._parar_relogio(nome)
#|
#|    def _anotar(self, texto):
#|        self.tentativas.fechar()
#|        self._escrever(texto)
#|
#|    def _escrever(self, texto):
#|        self.registro.info(f"[{GLib.DateTime.new_now_local().format('%Y-%m-%dT%H:%M:%S')}] BOTAO: {texto}")
#|
#|
#|def abrir_registro():
#|    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
#|    arquivo = RotatingFileHandler(REGISTRO, maxBytes=2_000_000, backupCount=1, encoding="utf-8")
#|    arquivo.setFormatter(logging.Formatter("%(message)s"))
#|    registro = logging.getLogger("mouse-compartilhado")
#|    registro.setLevel(logging.INFO)
#|    registro.propagate = False
#|    registro.addHandler(arquivo)
#|    return registro
#|
#|
#|def main():
#|    opcoes = argparse.ArgumentParser(description="Botão do mouse compartilhado (Deskflow)")
#|    opcoes.add_argument("papel", choices=["servidor", "cliente"])
#|    opcoes.add_argument("--flatpak", action="store_true", help="o Deskflow deste PC veio do Flathub")
#|    opcoes.add_argument("--endereco", help="nome do PC do mouse na rede, como fulano.local (só no cliente)")
#|    opcoes.add_argument("--refazer-permissao", action="store_true", help="só no cliente: pergunta tudo de novo e sai")
#|    escolha = opcoes.parse_args()
#|    papel = (Servidor if escolha.papel == "servidor" else Cliente)(escolha.flatpak)
#|    if escolha.refazer_permissao:
#|        if escolha.papel != "cliente":
#|            opcoes.error("--refazer-permissao só existe no cliente")
#|        papel.refazer_permissao()
#|        return 0
#|
#|    os.umask(0o077)
#|    con = Gio.bus_get_sync(Gio.BusType.SESSION, None)
#|    laco = GLib.MainLoop()
#|    compartilhador = Compartilhador(papel, escolha.endereco, con, abrir_registro())
#|
#|    def sair(*_):
#|        if compartilhador.ligado:
#|            compartilhador.desligar("fim da sessão")
#|        GLib.timeout_add(300, laco.quit)
#|
#|    signal.signal(signal.SIGTERM, sair)
#|    signal.signal(signal.SIGINT, sair)
#|    laco.run()
#|    return 0
#|
#|
#|if __name__ == "__main__":
#|    sys.exit(main())
#<<< mouse_compartilhado.py

#>>> copiar_colar.py
#|#!/usr/bin/python3 -I
#|"""Copiar e colar textos e imagens entre os dois PCs, para o botão do mouse compartilhado.
#|
#|O botão abre este programa quando os dois PCs estão conectados e o fecha quando
#|desliga. Se ele falhar, o mouse e o teclado continuam funcionando.
#|
#|O que passa: texto de até 1 MB e imagem de até 20 MB, como um print. Arquivo e o
#|que um gerenciador de senhas marca como senha ficam no PC onde foram copiados.
#|Nada do que passa é escrito em arquivo, e o registro só diz se foi texto ou imagem.
#|
#|Segurança: a conversa usa TLS com as chaves do próprio Deskflow, e cada lado só
#|aceita a impressão digital que já foi confirmada nele. Quem escuta é o PC onde o
#|mouse está ligado, na porta 24801, só para endereços da rede local e só enquanto
#|o botão está conectado.
#|
#|Uso: copiar_colar.py servidor --tls PASTA
#|     copiar_colar.py cliente --tls PASTA --endereco IP
#|"""
#|
#|import argparse
#|import ctypes
#|import hashlib
#|import ipaddress
#|import os
#|import re
#|import signal
#|import struct
#|import sys
#|from collections import deque
#|from pathlib import Path
#|
#|# No Wayland, o Ubuntu só mostra a área de transferência a quem está na frente da
#|# tela. Pelo XWayland, que ele mantém em sincronia, dá para acompanhar de fundo.
#|os.environ["GDK_BACKEND"] = "x11"
#|os.environ["NO_AT_BRIDGE"] = "1"
#|
#|import gi  # noqa: E402
#|
#|gi.require_version("Gdk", "3.0")
#|gi.require_version("GioUnix", "2.0")
#|gi.require_version("Gtk", "3.0")
#|from gi.repository import Gdk, Gio, GioUnix, GLib, Gtk  # noqa: E402
#|
#|PORTA = 24801
#|OLA, TEXTO, IMAGEM, VIVO, TCHAU = b"O", b"T", b"I", b"V", b"F"
#|SAUDACAO, VERSAO = b"mouse-compartilhado", 2  # a versão 1 da conversa só levava texto
#|CABECALHO = struct.Struct(">cI")
#|IDADE = struct.Struct(">I")  # vai antes do que foi copiado: há quantos ms isso aconteceu
#|LIMITE = {TEXTO: 1024 * 1024, IMAGEM: 20 * 1024 * 1024}  # bytes
#|MAIOR = {OLA: 100, VIVO: 0, TCHAU: 0} | {tipo: IDADE.size + limite for tipo, limite in LIMITE.items()}
#|
#|SENHA = "x-kde-passwordManagerHint"
#|ARQUIVOS = {"text/uri-list", "x-special/gnome-copied-files", "application/vnd.portal.files"}
#|# Na ordem em que o GTK os oferece: há programas que pegam o primeiro que conhecem.
#|TEXTOS = ("UTF8_STRING", "COMPOUND_TEXT", "TEXT", "STRING", "text/plain;charset=utf-8", "text/plain")
#|PNG, HTML = "image/png", "text/html"
#|# Quando o programa que copiou fecha, o Ubuntu oferece de novo o texto (ou a imagem, se não
#|# havia texto) só num destes jeitos, sem dizer que era uma senha ou um arquivo. O terminal
#|# e o print copiam do mesmo jeito, e por isso o conteúdo também é comparado.
#|SOBRAS = ({"UTF8_STRING", "text/plain;charset=utf-8"}, {"STRING", "text/plain"}, {PNG})
#|QUALQUER = b"?"  # no lugar da marca, enquanto não se sabe qual é o texto
#|# Planilhas copiam texto e imagem juntos, e aí vale o texto. O navegador também faz isso
#|# em "Copiar imagem", mas ali o texto é só o endereço dela, e o HTML é a imagem e mais nada.
#|SO_IMAGEM = re.compile(rb"\s*(?:<meta[^>]*>\s*)*<img\b[^>]*>\s*", re.IGNORECASE)
#|
#|
#|def formato(nome):
#|    return Gdk.Atom.intern(nome, False)
#|
#|
#|def formatos_de(dados):
#|    """Os formatos em que algo foi copiado; nenhum, se não há nada copiado."""
#|    atomos = dados.get_targets()[1] if dados.get_length() > 0 else []
#|    return {atomo.name() for atomo in atomos} - {"TARGETS", "TIMESTAMP"}
#|
#|
#|def contar(texto):
#|    """O botão grava estas linhas no registro; aqui nunca entra o que foi copiado."""
#|    print(texto, flush=True)
#|
#|
#|def da_rede_local(endereco):
#|    ip = ipaddress.ip_address(endereco.partition("%")[0])
#|    ip = getattr(ip, "ipv4_mapped", None) or ip
#|    return ip.is_private or ip.is_link_local or ip.is_loopback
#|
#|
#|class Chaves:
#|    """A chave deste PC e as impressões digitais que ele já aceitou no Deskflow."""
#|
#|    def __init__(self, pasta, papel):
#|        self.minha = Gio.TlsCertificate.new_from_file(str(pasta / "deskflow.pem"))
#|        self.aceitas = pasta / ("trusted-clients" if papel == "servidor" else "trusted-servers")
#|
#|    def confere(self, certificado):
#|        if certificado is None:
#|            return False
#|        digital = hashlib.sha256(bytes(certificado.get_property("certificate"))).hexdigest()
#|        try:
#|            linhas = self.aceitas.read_text(encoding="utf-8").splitlines()
#|        except OSError:
#|            return False
#|        return any(
#|            linha.strip().lower().rpartition("sha256:")[2].replace(":", "") == digital
#|            for linha in linhas if "sha256:" in linha.lower()
#|        )
#|
#|
#|class Copiado:
#|    """Algo copiado num dos PCs: um texto em UTF-8 ou uma imagem em PNG."""
#|
#|    def __init__(self, tipo, corpo):
#|        self.tipo, self.corpo = tipo, corpo
#|        self.marca = hashlib.sha256(tipo + corpo).digest()  # para reconhecer o que já passou
#|
#|    def inteiro(self):
#|        if self.tipo == IMAGEM:
#|            return self.corpo.startswith(b"\x89PNG\r\n\x1a\n")
#|        try:
#|            return bool(self.corpo.decode("utf-8"))
#|        except UnicodeDecodeError:
#|            return False
#|
#|
#|class Area:
#|    """A área de transferência deste PC."""
#|
#|    def __init__(self, ao_copiar):
#|        self.ao_copiar = ao_copiar
#|        self.ultimo = None  # a marca do último que passou, para não devolver o que chegou
#|        self.retido = QUALQUER  # a marca do que está copiado aqui e não é para passar
#|        self.copiado_em = 0
#|        self.vez = 0
#|        self.area = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
#|        self.area.connect("owner-change", self._mudou)
#|        # O que chega é entregue aos outros programas por esta janela, que nunca aparece. O GTK
#|        # só sabe pôr uma imagem depois de abri-la e refazê-la; daqui o PNG sai como chegou. E
#|        # texto e imagem saem da mesma janela: com duas, quem lesse na hora da troca de uma
#|        # para a outra ficava esperando para sempre.
#|        self.exposto, self.vitrine = None, Gtk.Invisible()
#|        self.vitrine.connect("selection-get", self._entregar)
#|        self.vitrine.connect("selection-clear-event", self._outro_copiou)
#|        self.area.request_contents(formato("TARGETS"), self._ja_tinha, None)
#|
#|    def colocar(self, coisa):
#|        self.vez += 1  # o que estava sendo lido aqui já ficou velho
#|        self.ultimo, self.retido, self.exposto = coisa.marca, None, coisa
#|        Gtk.selection_clear_targets(self.vitrine, Gdk.SELECTION_CLIPBOARD)
#|        for nome in TEXTOS if coisa.tipo == TEXTO else (PNG,):
#|            Gtk.selection_add_target(self.vitrine, Gdk.SELECTION_CLIPBOARD, formato(nome), 0)
#|        Gtk.selection_owner_set(self.vitrine, Gdk.SELECTION_CLIPBOARD, Gdk.CURRENT_TIME)
#|
#|    def _entregar(self, _vitrine, dados, _numero, _hora):
#|        if self.exposto and self.exposto.tipo == TEXTO:
#|            dados.set_text(self.exposto.corpo.decode("utf-8"), -1)
#|        elif self.exposto:
#|            dados.set(dados.get_target(), 8, self.exposto.corpo)
#|
#|    def _outro_copiou(self, _vitrine, _evento):
#|        self.exposto = None
#|        return False
#|
#|    def _ja_tinha(self, _area, dados, _nada):
#|        # O que foi copiado antes de este programa abrir também não é para passar.
#|        if not self.vez:
#|            self._reter(formatos_de(dados), (0, 0, None))
#|
#|    def _mudou(self, area, evento):
#|        if evento.reason != Gdk.OwnerChange.NEW_OWNER:
#|            return
#|        self.vez += 1
#|        area.request_contents(formato("TARGETS"), self._formatos, (self.vez, GLib.get_monotonic_time()))
#|
#|    def _formatos(self, area, dados, pedido):
#|        formatos = formatos_de(dados)
#|        if pedido[0] != self.vez or not formatos:
#|            return
#|        pedido += (self.retido if formatos in SOBRAS else None,)
#|        self.retido = None
#|        if SENHA in formatos or formatos & ARQUIVOS:
#|            contar("ignorado senha" if SENHA in formatos else "ignorado arquivo")
#|            self._reter(formatos, pedido)
#|        elif formatos.intersection(TEXTOS) and {PNG, HTML} <= formatos:
#|            area.request_contents(formato(HTML), self._html, pedido)
#|        elif formatos.intersection(TEXTOS):
#|            self._ler(TEXTO, self._passar, pedido)
#|        elif PNG in formatos:
#|            self._ler(IMAGEM, self._passar, pedido)
#|
#|    def _html(self, _area, dados, pedido):
#|        if pedido[0] != self.vez:
#|            return
#|        if dados.get_length() > 0 and SO_IMAGEM.fullmatch(dados.get_data()):
#|            self._reter({"UTF8_STRING"}, pedido)  # o endereço da imagem
#|            self._ler(IMAGEM, self._passar, pedido)
#|        else:
#|            self._ler(TEXTO, self._passar, pedido)
#|
#|    def _reter(self, formatos, pedido):
#|        """Guarda a marca do que não é para passar, para reconhecê-lo se ele voltar sem aviso."""
#|        self.retido = None
#|        if formatos.intersection(TEXTOS):
#|            self.retido = QUALQUER
#|            self._ler(TEXTO, self._marcar, pedido)
#|        elif PNG in formatos:
#|            self._ler(IMAGEM, self._marcar, pedido)
#|
#|    def _marcar(self, tipo, corpo, _pedido):
#|        self.retido = Copiado(tipo, corpo).marca
#|
#|    def _ler(self, tipo, depois, pedido):
#|        """Lê o que está copiado, e segue só se nada novo foi copiado nesse meio-tempo."""
#|        def texto(_area, veio, _nada):
#|            if veio is not None and pedido[0] == self.vez:
#|                depois(tipo, veio.encode("utf-8", "replace"), pedido)
#|
#|        def imagem(_area, dados, _nada):
#|            if dados.get_length() > 0 and pedido[0] == self.vez:
#|                depois(tipo, dados.get_data(), pedido)
#|
#|        if tipo == TEXTO:
#|            self.area.request_text(texto, None)
#|        else:
#|            self.area.request_contents(formato(PNG), imagem, None)
#|
#|    def _passar(self, tipo, corpo, pedido):
#|        if len(corpo) > LIMITE[tipo]:
#|            contar("ignorado grande")
#|            return
#|        coisa, (_vez, quando, retido) = Copiado(tipo, corpo), pedido
#|        if retido == coisa.marca or (retido == QUALQUER and tipo == TEXTO):
#|            contar("ignorado o que ficou de um programa fechado")
#|        elif coisa.marca != self.ultimo and coisa.inteiro():
#|            self.ultimo, self.copiado_em = coisa.marca, quando
#|            self.ao_copiar(coisa)
#|
#|
#|class Conversa:
#|    """Uma ligação já criptografada com o outro PC."""
#|
#|    PERGUNTA, SILENCIO = 5, 16  # segundos
#|
#|    def __init__(self, tls, dono):
#|        self.tls, self.dono = tls, dono
#|        self.fim = Gio.Cancellable()
#|        self.fila, self.saindo, self.escrevendo = deque(), None, False
#|        self.versao, self.aberta, self.resto = 1, False, bytearray()
#|        self.ouvi = self.comecou = GLib.get_monotonic_time()
#|        self.relogio = GLib.timeout_add_seconds(self.PERGUNTA, self._vivo)
#|        self._mandar(OLA, SAUDACAO + b" %d" % VERSAO)
#|        self._ler()
#|
#|    def enviar(self, coisa, copiado_em):
#|        self.fila.clear()  # se a rede engasgar, só o mais novo interessa
#|        self._mandar(coisa.tipo, coisa.corpo, copiado_em)
#|
#|    def despedir(self):
#|        """Avisa que fechou de propósito, para o outro PC não guardar nada para depois."""
#|        try:
#|            self.tls.get_output_stream().write_all(CABECALHO.pack(TCHAU, 0), None)
#|        except GLib.Error:
#|            pass
#|
#|    def fechar(self):
#|        if self.fim.is_cancelled():
#|            return
#|        self.fim.cancel()
#|        GLib.source_remove(self.relogio)
#|        self.tls.close_async(GLib.PRIORITY_DEFAULT, None, None)
#|        self.dono.caiu(self)
#|
#|    def _vivo(self):
#|        if GLib.get_monotonic_time() - self.ouvi > self.SILENCIO * 1_000_000:
#|            self.relogio = GLib.timeout_add_seconds(3600, lambda: True)  # fechar() remove este
#|            self.fechar()
#|            return GLib.SOURCE_REMOVE
#|        if not self.fila and not self.saindo:
#|            self._mandar(VIVO)
#|        return GLib.SOURCE_CONTINUE
#|
#|    def _mandar(self, tipo, corpo=b"", copiado_em=None):
#|        self.fila.append((tipo, corpo, copiado_em))
#|        self._escrever()
#|
#|    def _escrever(self):
#|        if self.escrevendo or self.fim.is_cancelled():
#|            return
#|        if not self.saindo:
#|            if not self.fila:
#|                return
#|            tipo, corpo, copiado_em = self.fila.popleft()
#|            if copiado_em is not None:
#|                # A idade só é contada agora, porque ele pode ter esperado um print grande sair.
#|                idade = (GLib.get_monotonic_time() - copiado_em) // 1000
#|                corpo = IDADE.pack(min(idade, 0xFFFFFFFF)) + corpo
#|            self.saindo = GLib.Bytes.new(CABECALHO.pack(tipo, len(corpo)) + corpo)
#|        self.escrevendo = True
#|        self.tls.get_output_stream().write_bytes_async(
#|            self.saindo, GLib.PRIORITY_DEFAULT, self.fim, self._escreveu
#|        )
#|
#|    def _escreveu(self, saida, resultado):
#|        try:
#|            foram = saida.write_bytes_finish(resultado)
#|        except GLib.Error:
#|            self.fechar()
#|            return
#|        falta = self.saindo.get_size() - foram
#|        self.saindo = GLib.Bytes.new_from_bytes(self.saindo, foram, falta) if falta else None
#|        self.escrevendo = False
#|        self._escrever()
#|
#|    def _ler(self):
#|        self.tls.get_input_stream().read_bytes_async(65536, GLib.PRIORITY_DEFAULT, self.fim, self._leu)
#|
#|    def _leu(self, entrada, resultado):
#|        try:
#|            pedaco = entrada.read_bytes_finish(resultado).get_data()
#|        except GLib.Error:
#|            pedaco = None
#|        if not pedaco:
#|            self.fechar()
#|            return
#|        self.ouvi = GLib.get_monotonic_time()
#|        if not self.resto:
#|            self.comecou = self.ouvi
#|        self.resto += pedaco
#|        while len(self.resto) >= CABECALHO.size:
#|            tipo, tamanho = CABECALHO.unpack_from(self.resto)
#|            certo = tamanho <= MAIOR.get(tipo, -1) and (tipo not in LIMITE or tamanho >= IDADE.size)
#|            if not certo or (tipo != OLA and not self.aberta):
#|                contar("erro o outro PC mandou algo que não entendi")
#|                self.fechar()
#|                return
#|            ate = CABECALHO.size + tamanho
#|            if len(self.resto) < ate:
#|                break
#|            corpo = bytes(self.resto[CABECALHO.size:ate])
#|            del self.resto[:ate]
#|            self._entender(tipo, corpo)
#|            self.comecou = self.ouvi
#|            if self.fim.is_cancelled():
#|                return
#|        self._ler()
#|
#|    def _entender(self, tipo, corpo):
#|        if tipo == OLA and not self.aberta:
#|            numero = corpo.rpartition(b" ")[2]
#|            self.versao = int(numero) if numero.isdigit() else 1
#|            self.aberta = True
#|            self.dono.abriu(self)
#|        elif tipo == TCHAU:
#|            self.dono.despediu(self)
#|        elif tipo in LIMITE:
#|            coisa = Copiado(tipo, corpo[IDADE.size:])
#|            if coisa.inteiro():
#|                # Um print grande leva um tempo para chegar inteiro; isso também conta na idade.
#|                self.dono.chegou(coisa, IDADE.unpack_from(corpo)[0] + (self.ouvi - self.comecou) // 1000)
#|            else:
#|                contar("erro chegou algo estragado")
#|
#|
#|class Copiador:
#|    """Junta a área de transferência deste PC com a do outro."""
#|
#|    APERTO = 8  # segundos para completar uma ligação nova
#|    GUARDA = 30  # segundos: se a ligação cair, o que foi copiado há menos tempo que isso vai na volta
#|    ESPERAS = [1, 2, 4, 8]
#|
#|    def __init__(self, chaves):
#|        self.chaves, self.conversa, self.novas = chaves, None, set()
#|        self.guardado = None  # o último que foi copiado aqui, por GUARDA segundos
#|        self.despedida = False  # o outro PC fechou de propósito
#|        self.area = Area(self._copiei)
#|
#|    def _idade(self):
#|        return (GLib.get_monotonic_time() - self.area.copiado_em) // 1000
#|
#|    def _copiei(self, coisa):
#|        if self.despedida:
#|            return
#|        self.guardado = coisa
#|        GLib.timeout_add_seconds(self.GUARDA, self._esquecer, coisa.marca)
#|        if self.conversa:
#|            self._enviar(coisa)
#|
#|    def _esquecer(self, marca):
#|        if self.guardado and self.guardado.marca == marca:
#|            self.guardado = None
#|        return GLib.SOURCE_REMOVE
#|
#|    def _enviar(self, coisa):
#|        if coisa.tipo == IMAGEM and self.conversa.versao < 2:
#|            contar("ignorado imagem: o outro PC ainda só aceita texto")
#|            return
#|        self.conversa.enviar(coisa, self.area.copiado_em)
#|        contar("texto enviado" if coisa.tipo == TEXTO else "imagem enviada")
#|
#|    def chegou(self, coisa, idade):
#|        # Se os dois copiaram quase juntos ou durante uma queda, vale o mais recente.
#|        if coisa.marca != self.area.ultimo and (not self.area.copiado_em or idade <= self._idade()):
#|            self.guardado = None
#|            self.area.colocar(coisa)
#|            contar("texto recebido" if coisa.tipo == TEXTO else "imagem recebida")
#|
#|    def despediu(self, conversa):
#|        if conversa is self.conversa:
#|            self.despedida, self.guardado = True, None
#|
#|    def apertar(self, tls, ao_falhar):
#|        """Faz o TLS e só segue se a impressão digital do outro lado for a confirmada."""
#|        limite = Gio.Cancellable()
#|        relogio = GLib.timeout_add_seconds(self.APERTO, lambda: limite.cancel() or True)
#|        tls.set_database(None)
#|        tls.connect("accept-certificate", lambda _tls, certificado, _erros: self.chaves.confere(certificado))
#|
#|        def pronto(_tls, resultado):
#|            GLib.source_remove(relogio)
#|            try:
#|                tls.handshake_finish(resultado)
#|                conhecido = self.chaves.confere(tls.get_peer_certificate())
#|            except GLib.Error:
#|                conhecido = False
#|            if conhecido:
#|                self.novas.add(Conversa(tls, self))
#|            else:
#|                tls.close_async(GLib.PRIORITY_DEFAULT, None, None)
#|                ao_falhar()
#|
#|        tls.handshake_async(GLib.PRIORITY_DEFAULT, limite, pronto)
#|
#|    def abriu(self, conversa):
#|        self.novas.discard(conversa)
#|        self.despedida = False
#|        antiga, self.conversa = self.conversa, conversa
#|        if antiga:
#|            antiga.fechar()
#|        contar("conectado" if conversa.versao > 1 else "conectado (o outro PC ainda só aceita texto)")
#|        if self.guardado:
#|            self._enviar(self.guardado)
#|
#|    def caiu(self, conversa):
#|        self.novas.discard(conversa)
#|        if conversa is self.conversa:
#|            self.conversa = None
#|            contar("desconectado")
#|        self.depois_de_cair()
#|
#|    def depois_de_cair(self):
#|        pass
#|
#|
#|class Servidor(Copiador):
#|    MAXIMO = 4  # ligações ainda não confirmadas ao mesmo tempo
#|
#|    def __init__(self, chaves, porta):
#|        super().__init__(chaves)
#|        self.apertando = 0
#|        self.servico = Gio.SocketService()
#|        self.servico.add_inet_port(porta, None)
#|        self.servico.connect("incoming", self._bateu)
#|        self.servico.start()
#|        contar("escutando")
#|
#|    def _bateu(self, _servico, ligacao, _origem):
#|        de_onde = ligacao.get_remote_address().get_address().to_string()
#|        if not da_rede_local(de_onde) or self.apertando >= self.MAXIMO or len(self.novas) >= self.MAXIMO:
#|            ligacao.close_async(GLib.PRIORITY_DEFAULT, None, None)
#|            return True
#|        ligacao.get_socket().set_option(6, 1, 1)  # TCP_NODELAY
#|        tls = Gio.TlsServerConnection.new(ligacao, self.chaves.minha)
#|        tls.set_property("authentication-mode", Gio.TlsAuthenticationMode.REQUIRED)
#|        self.apertando += 1
#|        self.apertar(tls, lambda: contar("recusado"))
#|        GLib.timeout_add_seconds(self.APERTO, self._vagou)
#|        return True
#|
#|    def _vagou(self):
#|        self.apertando -= 1
#|        return GLib.SOURCE_REMOVE
#|
#|
#|class Cliente(Copiador):
#|    def __init__(self, chaves, porta, endereco):
#|        super().__init__(chaves)
#|        self.endereco, self.porta, self.falhas = endereco, porta, 0
#|        self._chamar()
#|
#|    def _chamar(self):
#|        limite = Gio.Cancellable()
#|        relogio = GLib.timeout_add_seconds(self.APERTO, lambda: limite.cancel() or True)
#|
#|        def atendeu(cliente, resultado):
#|            GLib.source_remove(relogio)
#|            try:
#|                ligacao = cliente.connect_to_host_finish(resultado)
#|            except GLib.Error:
#|                self._de_novo()
#|                return
#|            ligacao.get_socket().set_option(6, 1, 1)  # TCP_NODELAY
#|            tls = Gio.TlsClientConnection.new(ligacao, None)
#|            tls.set_certificate(self.chaves.minha)
#|            self.apertar(tls, self._nao_e_ele)
#|
#|        Gio.SocketClient().connect_to_host_async(self.endereco, self.porta, limite, atendeu)
#|        return GLib.SOURCE_REMOVE
#|
#|    def _nao_e_ele(self):
#|        contar("recusado")
#|        self._de_novo()
#|
#|    def abriu(self, conversa):
#|        self.falhas = 0
#|        super().abriu(conversa)
#|
#|    def depois_de_cair(self):
#|        self._de_novo()
#|
#|    def _de_novo(self):
#|        GLib.timeout_add_seconds(self.ESPERAS[min(self.falhas, len(self.ESPERAS) - 1)], self._chamar)
#|        self.falhas += 1
#|
#|
#|def main():
#|    opcoes = argparse.ArgumentParser(description="Copiar e colar textos e imagens entre os dois PCs")
#|    opcoes.add_argument("papel", choices=["servidor", "cliente"])
#|    opcoes.add_argument("--tls", type=Path, required=True, help="pasta com as chaves do Deskflow")
#|    opcoes.add_argument("--endereco", help="endereço do outro PC (só no cliente)")
#|    opcoes.add_argument("--porta", type=int, default=PORTA)
#|    escolha = opcoes.parse_args()
#|    if escolha.papel == "cliente" and not escolha.endereco:
#|        opcoes.error("falta --endereco")
#|
#|    # Sem isto, a memória que uma imagem grande ocupou não volta para o PC depois.
#|    ctypes.CDLL(None).mallopt(-3, 1024 * 1024)  # M_MMAP_THRESHOLD: 1 MB
#|
#|    if not Gtk.init_check([])[0]:
#|        contar("erro sem acesso à área de transferência (XWayland)")
#|        return 3
#|    try:
#|        chaves = Chaves(escolha.tls, escolha.papel)
#|        if escolha.papel == "servidor":
#|            dono = Servidor(chaves, escolha.porta)
#|        else:
#|            dono = Cliente(chaves, escolha.porta, escolha.endereco)
#|    except GLib.Error as erro:
#|        contar(f"erro {erro.message}")
#|        return 4
#|
#|    laco = GLib.MainLoop()
#|    # O botão segura a outra ponta da entrada: se ele fechar, este programa fecha junto.
#|    entrada = GioUnix.InputStream.new(sys.stdin.fileno(), False)
#|    entrada.read_bytes_async(1, GLib.PRIORITY_DEFAULT, None, lambda *_: laco.quit())
#|    for sinal in (signal.SIGTERM, signal.SIGINT):
#|        signal.signal(sinal, lambda *_: laco.quit())
#|    laco.run()
#|    if dono.conversa:
#|        dono.conversa.despedir()
#|    return 0
#|
#|
#|if __name__ == "__main__":
#|    sys.exit(main())
#<<< copiar_colar.py

#>>> desligado.svg
#|<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16" fill="#2e3436"><path opacity=".6" fill-rule="evenodd" d="M8 1a4 4 0 0 1 4 4v6a4 4 0 0 1-8 0V5a4 4 0 0 1 4-4zM8 2.5A2.5 2.5 0 0 0 5.5 5v6a2.5 2.5 0 0 0 5 0V5A2.5 2.5 0 0 0 8 2.5z"/><path opacity=".6" d="M7.25 4.75a.75.75 0 0 1 1.5 0v1.75a.75.75 0 0 1-1.5 0z"/></svg>
#<<< desligado.svg

#>>> espera.svg
#|<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16" fill="#2e3436"><path fill-rule="evenodd" d="M8 1a4 4 0 0 1 4 4v6a4 4 0 0 1-8 0V5a4 4 0 0 1 4-4zM8 2.5A2.5 2.5 0 0 0 5.5 5v6a2.5 2.5 0 0 0 5 0V5A2.5 2.5 0 0 0 8 2.5z"/><path d="M7.25 4.75a.75.75 0 0 1 1.5 0v1.75a.75.75 0 0 1-1.5 0z"/><g opacity=".45"><path d="M3 5.4v5.2L.4 8z"/><path d="M13 5.4v5.2L15.6 8z"/></g></svg>
#<<< espera.svg

#>>> ligado.svg
#|<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16" fill="#2e3436"><path fill-rule="evenodd" d="M8 1a4 4 0 0 1 4 4v6a4 4 0 0 1-8 0V5a4 4 0 0 1 4-4zM7.25 4.75a.75.75 0 0 1 1.5 0v1.75a.75.75 0 0 1-1.5 0z"/><path d="M3 5.4v5.2L.4 8z"/><path d="M13 5.4v5.2L15.6 8z"/></svg>
#<<< ligado.svg
