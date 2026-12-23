#!/usr/bin/python3 -I
"""Mouse compartilhado: um botão na barra do topo do Ubuntu para o Deskflow.

"Ligar" pede a senha do PC (na janela do próprio Ubuntu; este programa nunca vê
a senha), inicia o Deskflow e o mantém funcionando: se ele fechar, religa; se a
tela for bloqueada, espera o desbloqueio. "Desligar" encerra tudo.

Uso: mouse_compartilhado.py servidor|cliente [--flatpak] [--endereco NOME.local]

"servidor" é o PC do mouse, onde o mouse e o teclado estão ligados; "cliente" é o
outro. São os nomes que o Deskflow dá.

Este programa não abre porta nem dá acesso remoto. Quem conversa com o outro PC
é o Deskflow, com a criptografia e a impressão digital que já foram confirmadas.
O que é copiado passa por um programa à parte, o copiar_colar.py, que usa as
mesmas chaves e pode ser desligado no menu do botão.
"""

import argparse
import gettext
import logging
import os
import re
import shutil
import signal
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

ACAO_SENHA = "local.mouse-compartilhado.ligar"
PASTA = Path(__file__).resolve().parent
REGISTRO = Path.home() / ".local/state/mouse-compartilhado/deskflow.log"
FLATPAK = "org.deskflow.deskflow"
CATALOGOS = ["/usr/share/locale-langpack", "/usr/share/locale"]  # as traduções do Ubuntu

# Situações do botão.
DESLIGADO = "desligado"
SENHA = "senha"
LIGANDO = "ligando"
PERMISSAO = "permissao"
PROCURANDO = "procurando"
CONECTADO = "conectado"
RELIGANDO = "religando"
BLOQUEADO = "bloqueado"

LINHA = re.compile(r"^(?:\[[^\]]*\]\s*)?(?:[A-Z]+:\s*)?(?P<texto>.*)$")
CLIENTE = re.compile(r'^client "(?P<nome>.+)" has (?P<oque>connected|disconnected)$')
# A permissão guardada do Ubuntu aparece no registro do Deskflow; não vai para o arquivo.
SEGREDO = re.compile(r"(restore token )\S+")


def ajustar_ini(caminho, secao, valores):
    """Troca só as chaves pedidas (None apaga) e deixa o resto do arquivo como está."""
    linhas = caminho.read_text(encoding="utf-8").splitlines() if caminho.exists() else []
    faltam = dict(valores)
    saida = []

    def completar():
        fim = len(saida)
        while fim and not saida[fim - 1].strip():
            fim -= 1
        saida[fim:fim] = [f"{c}={v}" for c, v in faltam.items() if v is not None]
        faltam.clear()

    dentro = False
    for linha in linhas:
        cabecalho = re.fullmatch(r"\s*\[(.+)\]\s*", linha)
        if cabecalho:
            if dentro:
                completar()
            dentro = cabecalho.group(1) == secao
        elif dentro and "=" in linha:
            chave = linha.split("=", 1)[0].strip()
            if chave in faltam:
                valor = faltam.pop(chave)
                if valor is None:
                    continue
                linha = f"{chave}={valor}"
        saida.append(linha)
    if dentro:
        completar()
    elif any(v is not None for v in faltam.values()):
        saida += ([""] if saida else []) + [f"[{secao}]"]
        completar()

    if saida == linhas:
        return False
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = caminho.with_name(caminho.name + ".novo")
    novo.write_text("\n".join(saida) + "\n", encoding="utf-8")
    if caminho.exists():
        shutil.copymode(caminho, novo)
    os.replace(novo, caminho)
    return True


def ler_ini(caminho, secao, chave):
    dentro = False
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        cabecalho = re.fullmatch(r"\s*\[(.+)\]\s*", linha)
        if cabecalho:
            dentro = cabecalho.group(1) == secao
        elif dentro and linha.partition("=")[0].strip() == chave:
            return linha.partition("=")[2].strip()
    return None


def acompanhar(fluxo, ao_ler, ao_acabar, resto=b""):
    """Entrega cada linha que outro programa escreve, sem travar o botão."""

    def leu(fluxo, resultado):
        try:
            pedaco = fluxo.read_bytes_finish(resultado).get_data()
        except GLib.Error:
            pedaco = None
        if not pedaco:  # o programa fechou
            ao_acabar()
            return
        *linhas, sobra = (resto + pedaco).split(b"\n")
        for linha in linhas:
            ao_ler(linha.decode("utf-8", "replace"))
        acompanhar(fluxo, ao_ler, ao_acabar, sobra)

    fluxo.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, None, leu)


def processos(nomes):
    """PIDs deste usuário com esses nomes, inclusive o que roda dentro do Flatpak."""
    achados = []
    for pasta in Path("/proc").iterdir():
        if not pasta.name.isdigit():
            continue
        try:
            if pasta.stat().st_uid == os.getuid() and (pasta / "comm").read_text().strip() in nomes:
                achados.append(int(pasta.name))
        except OSError:
            continue
    return achados


def no_idioma_do_ubuntu(texto):
    """Um nome das janelas de permissão do Ubuntu, como ele aparece nesta sessão."""
    for pasta in CATALOGOS:
        traduzido = gettext.translation("xdg-desktop-portal-gnome", pasta, fallback=True).gettext(texto)
        if traduzido != texto:
            return traduzido.replace("_", "")
    return texto.replace("_", "")


class Papel:
    """O que muda entre os dois PCs, e onde fica o Deskflow de cada um."""

    ajustes = {"log": {"level": "Debug", "toFile": "false"}}  # o botão acompanha o que o Deskflow escreve

    def __init__(self, flatpak=False):
        casa, pasta, self.comando = Path.home(), ".config", ["/usr/bin/deskflow-core", self.modo]
        if flatpak:
            casa, pasta = casa / ".var/app" / FLATPAK, "config"
            self.comando = ["flatpak", "run", "--die-with-parent", "--command=deskflow-core", FLATPAK, self.modo]
        self.conf = casa / pasta / "Deskflow/Deskflow.conf"
        self.guardados = casa / ".local/state/Deskflow.state"
        self.janela, self.aceitar = no_idioma_do_ubuntu(self.janela), no_idioma_do_ubuntu("_Share")


class Servidor(Papel):
    """O PC do mouse: onde o mouse e o teclado estão ligados."""

    nome, modo, janela = "servidor", "server", "Capture Input"
    # O copiar e colar do Deskflow fica desligado, porque o nosso faz esse trabalho.
    ajustes = Papel.ajustes | {"server": {"enableClipboard": "false"}}
    procurando = "Esperando o outro PC"
    pronto = "Para usar o outro PC, leve a seta até a borda da tela do lado dele."
    falhas_seguidas = 3  # cada nova tentativa abre a janela de permissão outra vez

    def passos(self):
        return f"ligue a chave e clique em {self.aceitar}."


class Cliente(Papel):
    """O outro PC: o que recebe o mouse e o teclado."""

    nome, modo, janela = "cliente", "client", "Remote Desktop"
    procurando = "Procurando o outro PC"
    pronto = "O mouse e o teclado do outro PC já funcionam aqui. A volta é pela borda por onde a seta entrou."
    falhas_seguidas = 5

    def passos(self):
        ligar, desligado, marcar = map(
            no_idioma_do_ubuntu, ("Allow Remote _Interaction", "Allow _Clipboard Access", "_Remember This Selection")
        )
        return f"ligue {ligar}, deixe {desligado} desligado, marque {marcar} e clique em {self.aceitar}."

    def refazer_permissao(self):
        """Esquece a permissão guardada, para o Ubuntu perguntar de novo sem copiar e colar.

        A segunda chave diz ao Deskflow para aceitar "sem copiar e colar" já na
        primeira janela, em vez de insistir com outra.
        """
        ajustar_ini(self.guardados, "client", {"xdpRestoreToken": None, "xdpClipboardRetried": "true"})


XML_ITEM = """
<node><interface name="org.kde.StatusNotifierItem">
  <property name="Category" type="s" access="read"/>
  <property name="Id" type="s" access="read"/>
  <property name="Title" type="s" access="read"/>
  <property name="Status" type="s" access="read"/>
  <property name="IconName" type="s" access="read"/>
  <property name="IconThemePath" type="s" access="read"/>
  <property name="IconAccessibleDesc" type="s" access="read"/>
  <property name="ItemIsMenu" type="b" access="read"/>
  <property name="Menu" type="o" access="read"/>
  <signal name="NewIcon"/>
  <signal name="NewAccessibleDesc"/>
</interface></node>"""

XML_MENU = """
<node><interface name="com.canonical.dbusmenu">
  <property name="Version" type="u" access="read"/>
  <property name="TextDirection" type="s" access="read"/>
  <property name="Status" type="s" access="read"/>
  <property name="IconThemePath" type="as" access="read"/>
  <method name="GetLayout">
    <arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="as" direction="in"/>
    <arg type="u" direction="out"/><arg type="(ia{sv}av)" direction="out"/>
  </method>
  <method name="GetGroupProperties">
    <arg type="ai" direction="in"/><arg type="as" direction="in"/><arg type="a(ia{sv})" direction="out"/>
  </method>
  <method name="GetProperty">
    <arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/>
  </method>
  <method name="Event">
    <arg type="i" direction="in"/><arg type="s" direction="in"/>
    <arg type="v" direction="in"/><arg type="u" direction="in"/>
  </method>
  <method name="EventGroup">
    <arg type="a(isvu)" direction="in"/><arg type="ai" direction="out"/>
  </method>
  <method name="AboutToShow">
    <arg type="i" direction="in"/><arg type="b" direction="out"/>
  </method>
  <method name="AboutToShowGroup">
    <arg type="ai" direction="in"/><arg type="ai" direction="out"/><arg type="ai" direction="out"/>
  </method>
  <signal name="LayoutUpdated"><arg type="u"/><arg type="i"/></signal>
</interface></node>"""


class Barra:
    """Ícone e menu na barra do topo, pelo indicador de aplicativos do Ubuntu."""

    ITEM, MENU = "/StatusNotifierItem", "/MenuBar"
    BOTAO, DIVISA, SITUACAO, COPIA = 1, 2, 3, 4

    def __init__(self, con, ao_clicar, ao_marcar_copia):
        self.con, self.cliques = con, {self.BOTAO: ao_clicar, self.COPIA: ao_marcar_copia}
        self.icone, self.acao, self.situacao = "desligado", "Ligar", ""
        self.copia, self.copia_marcada = "", False
        self.revisao = 1
        item = Gio.DBusNodeInfo.new_for_xml(XML_ITEM).interfaces[0]
        menu = Gio.DBusNodeInfo.new_for_xml(XML_MENU).interfaces[0]
        con.register_object_with_closures2(self.ITEM, item, None, self._ler_item, None)
        con.register_object_with_closures2(self.MENU, menu, self._chamada, self._ler_menu, None)
        # O indicador some e volta quando a barra reinicia; é preciso se registrar de novo.
        Gio.bus_watch_name_on_connection(
            con, "org.kde.StatusNotifierWatcher", Gio.BusNameWatcherFlags.NONE, self._registrar, None
        )

    def _registrar(self, con, _nome, dono):
        con.call(
            dono, "/StatusNotifierWatcher", "org.kde.StatusNotifierWatcher",
            "RegisterStatusNotifierItem", GLib.Variant("(s)", (self.ITEM,)),
            None, Gio.DBusCallFlags.NONE, -1, None, None,
        )

    def mostrar(self, *novo):
        if novo == (self.icone, self.acao, self.situacao, self.copia, self.copia_marcada):
            return
        self.icone, self.acao, self.situacao, self.copia, self.copia_marcada = novo
        self.revisao += 1
        for sinal in ("NewIcon", "NewAccessibleDesc"):
            self.con.emit_signal(None, self.ITEM, "org.kde.StatusNotifierItem", sinal, None)
        self.con.emit_signal(
            None, self.MENU, "com.canonical.dbusmenu", "LayoutUpdated", GLib.Variant("(ui)", (self.revisao, 0))
        )

    def _ler_item(self, _con, _quem, _caminho, _interface, nome):
        return {
            "Category": GLib.Variant("s", "Hardware"),
            "Id": GLib.Variant("s", "mouse-compartilhado"),
            "Title": GLib.Variant("s", "Mouse compartilhado"),
            "Status": GLib.Variant("s", "Active"),
            "IconName": GLib.Variant("s", f"mouse-compartilhado-{self.icone}-symbolic"),
            "IconThemePath": GLib.Variant("s", str(PASTA / "icones")),
            "IconAccessibleDesc": GLib.Variant("s", f"Mouse compartilhado: {self.situacao}"),
            "ItemIsMenu": GLib.Variant("b", True),
            "Menu": GLib.Variant("o", self.MENU),
        }[nome]

    def _ler_menu(self, _con, _quem, _caminho, _interface, nome):
        return {
            "Version": GLib.Variant("u", 3),
            "TextDirection": GLib.Variant("s", "ltr"),
            "Status": GLib.Variant("s", "normal"),
            "IconThemePath": GLib.Variant("as", []),
        }[nome]

    def _itens(self):
        return {
            self.BOTAO: {"label": GLib.Variant("s", self.acao)},
            self.COPIA: {
                "label": GLib.Variant("s", self.copia),
                "toggle-type": GLib.Variant("s", "checkmark"),
                "toggle-state": GLib.Variant("i", int(self.copia_marcada)),
            },
            self.DIVISA: {"type": GLib.Variant("s", "separator")},
            self.SITUACAO: {"label": GLib.Variant("s", self.situacao), "enabled": GLib.Variant("b", False)},
        }

    def _chamada(self, _con, _quem, _caminho, _interface, metodo, dados, resposta):
        dados = dados.unpack()
        itens = self._itens()
        if metodo == "GetLayout":
            if dados[0] == 0:
                filhos = [GLib.Variant("(ia{sv}av)", (i, p, [])) for i, p in itens.items()]
                raiz = (0, {"children-display": GLib.Variant("s", "submenu")}, filhos)
            else:
                raiz = (dados[0], itens.get(dados[0], {}), [])
            resposta.return_value(GLib.Variant("(u(ia{sv}av))", (self.revisao, raiz)))
        elif metodo == "GetGroupProperties":
            pedidos = dados[0] or list(itens)
            resposta.return_value(GLib.Variant("(a(ia{sv}))", ([(i, itens[i]) for i in pedidos if i in itens],)))
        elif metodo == "GetProperty":
            valor = itens.get(dados[0], {}).get(dados[1])
            if valor is None:
                resposta.return_dbus_error("com.canonical.dbusmenu.Error", "propriedade desconhecida")
            else:
                resposta.return_value(GLib.Variant("(v)", (valor,)))
        elif metodo == "Event":
            resposta.return_value(None)
            self._evento(dados[0], dados[1])
        elif metodo == "EventGroup":
            resposta.return_value(GLib.Variant("(ai)", ([],)))
            for evento in dados[0]:
                self._evento(evento[0], evento[1])
        elif metodo == "AboutToShow":
            resposta.return_value(GLib.Variant("(b)", (False,)))
        elif metodo == "AboutToShowGroup":
            resposta.return_value(GLib.Variant("(aiai)", ([], [])))

    def _evento(self, item, tipo):
        if tipo == "clicked" and item in self.cliques:
            self.cliques[item]()


class Avisos:
    """Um balão de aviso por vez; o novo substitui o anterior."""

    def __init__(self, con):
        self.con, self.numero = con, 0

    def mostrar(self, titulo, texto, passageiro=False):
        dicas = {"transient": GLib.Variant("b", passageiro), "urgency": GLib.Variant("y", 1)}
        self.con.call(
            "org.freedesktop.Notifications", "/org/freedesktop/Notifications",
            "org.freedesktop.Notifications", "Notify",
            GLib.Variant(
                "(susssasa{sv}i)",
                ("Mouse compartilhado", self.numero, "input-mouse", titulo, texto, [], dicas, -1),
            ),
            GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, -1, None, self._guardar,
        )

    def _guardar(self, con, resultado):
        try:
            self.numero = con.call_finish(resultado).unpack()[0]
        except GLib.Error:
            self.numero = 0


class Tela:
    """Sabe se a tela está bloqueada e avisa quando isso muda."""

    NOME, CAMINHO = "org.gnome.ScreenSaver", "/org/gnome/ScreenSaver"

    def __init__(self, con, ao_mudar):
        self.con = con
        con.signal_subscribe(
            self.NOME, self.NOME, "ActiveChanged", self.CAMINHO, None, Gio.DBusSignalFlags.NONE,
            lambda *sinal: ao_mudar(sinal[5].unpack()[0]),
        )

    def bloqueada(self):
        try:
            return self.con.call_sync(
                self.NOME, self.CAMINHO, self.NOME, "GetActive", None,
                GLib.VariantType("(b)"), Gio.DBusCallFlags.NO_AUTO_START, 2000, None,
            ).unpack()[0]
        except GLib.Error:
            return False


class Copia:
    """O copiar e colar: um programa à parte, aberto só com os dois PCs conectados.

    Se ele falhar, o mouse e o teclado continuam funcionando.
    """

    PROGRAMA = PASTA / "copiar_colar.py"
    DESMARCADA = REGISTRO.with_name("copiar-e-colar-desligado")
    PAUSA = 3000  # ms antes de abrir de novo
    FOLGA = 30000  # ms: numa queda curta do Deskflow, continua aberto
    VIDA_CURTA, FALHAS_SEGUIDAS = 20, 3

    def __init__(self, papel, ao_mudar, anotar):
        self.papel, self.ao_mudar, self.anotar = papel, ao_mudar, anotar
        self.marcada = not self.DESMARCADA.exists()
        self.conectado = self.junto = False
        self.processo, self.falhas, self.relogio, self.adeus = None, 0, 0, 0

    def situacao(self):
        """O que aparece no menu: o texto e se fica marcado."""
        texto = "Copiar e colar"
        if self.marcada and self.conectado:
            if self.falhas >= self.FALHAS_SEGUIDAS:
                texto += " (não abriu)"
            elif not self.junto:
                texto += " (esperando o outro PC)"
        return texto, self.marcada

    def alternar(self):
        self.marcada = not self.marcada
        self.anotar(f"copiar e colar {'ligado' if self.marcada else 'desligado'} no menu")
        if self.marcada:
            self.DESMARCADA.unlink(missing_ok=True)
        else:
            self.DESMARCADA.touch()
        self._refazer()

    def acompanhar(self, conectado, folga=False):
        if self.adeus:
            GLib.source_remove(self.adeus)
            self.adeus = 0
        if conectado == self.conectado:
            return
        if folga and not conectado:
            self.adeus = GLib.timeout_add(self.FOLGA, self._acabou_a_folga)
            return
        self.conectado = conectado
        self._refazer()

    def _acabou_a_folga(self):
        self.adeus, self.conectado = 0, False
        self._refazer()
        return GLib.SOURCE_REMOVE

    def _refazer(self):
        self._fechar()
        self.falhas = 0
        if self.marcada and self.conectado:
            self._abrir()
        self.ao_mudar()

    def _abrir(self):
        self.relogio = 0
        comando = [
            sys.executable, "-I", str(self.PROGRAMA), self.papel.nome, "--tls", str(self.papel.conf.parent / "tls")
        ]
        try:
            if self.papel.nome == "cliente":
                comando += ["--endereco", ler_ini(self.papel.conf, "client", "remoteHost") or ""]
            processo = Gio.Subprocess.new(
                comando,
                Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE,
            )
        except (OSError, GLib.Error) as erro:
            self.anotar(f"copiar e colar: não abriu: {erro}")
            self.falhas = self.FALHAS_SEGUIDAS
            return GLib.SOURCE_REMOVE
        self.processo, inicio = processo, GLib.get_monotonic_time()
        acompanhar(
            processo.get_stdout_pipe(),
            lambda linha: self._ouvir(processo, linha),
            lambda: processo.wait_async(None, lambda p, r: self._fechou(p, r, inicio)),
        )
        return GLib.SOURCE_REMOVE

    def _ouvir(self, processo, linha):
        if processo is not self.processo:
            return
        self.anotar(f"copiar e colar: {linha}")
        palavra = linha.partition(" ")[0]
        if palavra in ("conectado", "desconectado"):
            self.junto = palavra == "conectado"
            self.ao_mudar()

    def _fechou(self, processo, resultado, inicio):
        processo.wait_finish(resultado)
        if processo is not self.processo:
            return
        vida = (GLib.get_monotonic_time() - inicio) / 1e6
        self.anotar(f"copiar e colar: fechou sozinho depois de {vida:.0f} s")
        self.processo, self.junto = None, False
        self.falhas = self.falhas + 1 if vida < self.VIDA_CURTA else 1
        if self.falhas < self.FALHAS_SEGUIDAS:
            self.relogio = GLib.timeout_add(self.PAUSA, self._abrir)
        self.ao_mudar()

    def _fechar(self):
        if self.relogio:
            GLib.source_remove(self.relogio)
            self.relogio = 0
        processo, self.processo, self.junto = self.processo, None, False
        if processo:
            processo.send_signal(signal.SIGTERM)
            GLib.timeout_add(2000, lambda: processo.force_exit() or GLib.SOURCE_REMOVE)


class Tentativas:
    """Junta numa linha do registro as tentativas seguidas de achar o PC do mouse.

    Com aquele PC desligado, o Deskflow tenta sem parar e escreve 6 linhas por vez. Sem isto,
    uma hora de espera apagava do registro tudo o que tinha acontecido antes.
    """

    INTEIRAS = 3  # as primeiras vão por extenso
    LINHAS = (
        "connecting to '", "opening new socket", "openssl version", "closing socket",
        "failed to connect to server", "retry in ",
    )

    def __init__(self, escrever):
        self.escrever = escrever
        self._zerar()

    def _zerar(self):
        self.vezes = 0
        self.motivos = set()
        self.desde = None

    def guardar(self, texto):
        """Diz se esta linha do Deskflow vai para o registro."""
        if not texto.startswith(self.LINHAS):
            self.fechar()
            return True
        if texto.startswith("connecting to '"):
            self.vezes += 1
            self.desde = self.desde or GLib.DateTime.new_now_local()
        novidade = texto.startswith("failed to connect to server") and texto not in self.motivos
        if novidade:
            self.motivos.add(texto)
        return novidade or self.vezes <= self.INTEIRAS

    def fechar(self):
        """Aconteceu outra coisa: escreve quantas foram."""
        vezes, desde = self.vezes, self.desde
        self._zerar()
        if vezes > self.INTEIRAS:
            self.escrever(f"procurei o outro PC {vezes} vezes seguidas, desde {desde.format('%d/%m %H:%M:%S')}")


class Compartilhador:
    """Liga, desliga e mantém o Deskflow funcionando."""

    ESPERA_PERMISSAO = 1500  # ms: com a permissão lembrada, nenhuma janela aparece
    ESPERA_OUTRO_PC = 25000
    ESPERA_BLOQUEIO = 1500  # ao bloquear, o Deskflow fecha um instante antes da tela
    TENTATIVAS = [500, 1000, 3000, 8000, 15000]
    VIDA_CURTA = 20  # segundos: fechou antes disso, conta como falha seguida

    def __init__(self, papel, endereco, con, registro):
        self.papel, self.endereco, self.registro = papel, endereco, registro
        self.tentativas = Tentativas(self._escrever)
        self.copia = Copia(papel, self._mostrar, self._anotar)
        self.barra = Barra(con, self.clicar, self.copia.alternar)
        self.avisos = Avisos(con)
        self.tela = Tela(con, self._tela_mudou)
        self.estado = DESLIGADO
        self.ligado = False
        self.senha = None
        self.nucleo = None
        self.rodada = 0  # muda a cada início ou parada; respostas de rodadas antigas são ignoradas
        self.relogios = {}
        self._zerar()
        self._mudar(DESLIGADO)

    def _zerar(self):
        self.falhas = 0
        self.avisou_conexao = self.avisou_procura = False
        self._zerar_rodada()

    def _zerar_rodada(self):
        self.permitido = self.recusado = False
        self.conectados = set()
        self.inicio = GLib.get_monotonic_time()

    # Botão

    def clicar(self):
        if self.estado == SENHA:
            self.senha.force_exit()
        elif self.ligado:
            self.desligar("pedido no botão")
        else:
            self._pedir_senha()

    def _pedir_senha(self):
        # O próprio Ubuntu mostra a janela e confere a senha; aqui só chega "sim" ou "não".
        inicio = Path("/proc/self/stat").read_text().rpartition(")")[2].split()[19]
        quem = f"{os.getpid()},{inicio},{os.getuid()}"
        try:
            self.senha = Gio.Subprocess.new(
                ["pkcheck", "--action-id", ACAO_SENHA, "--process", quem, "--allow-user-interaction"],
                Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE,
            )
        except GLib.Error as erro:
            self._anotar(f"não consegui pedir a senha: {erro.message}")
            self.avisos.mostrar("Não liguei", "O Ubuntu não conseguiu abrir a janela de senha.")
            return
        self._mudar(SENHA)
        self.senha.wait_async(None, self._senha_respondida)

    def _senha_respondida(self, processo, resultado):
        processo.wait_finish(resultado)
        self.senha = None
        codigo = processo.get_exit_status() if processo.get_if_exited() else 3
        if codigo == 0:
            self._ligar()
            return
        self._mudar(DESLIGADO)
        if codigo != 3:  # 3 = a pessoa fechou a janela
            self._anotar(f"senha não confirmada (pkcheck saiu com {codigo})")
            self.avisos.mostrar("Não liguei", "A senha não foi confirmada.")

    def _ligar(self):
        self._anotar("ligado no botão")
        self.ligado = True
        self._zerar()
        self._mudar(LIGANDO)
        # A janela do Deskflow, se estiver aberta, impediria este de iniciar.
        self._encerrar({"deskflow", "deskflow-core"}, self._preparar)

    def desligar(self, motivo):
        self._anotar(f"desligado: {motivo}")
        self.ligado = False
        self.rodada += 1
        self.nucleo = None
        self._parar_relogios()
        self._mudar(DESLIGADO)
        self._encerrar({"deskflow-core"}, lambda: None)

    # Deskflow

    def _encerrar(self, nomes, depois):
        rodada = self.rodada
        prazo = GLib.get_monotonic_time() + 3_000_000
        alvos = processos(nomes)
        self._sinalizar(alvos, signal.SIGTERM)

        def conferir():
            vivos = [pid for pid in alvos if pid in processos(nomes)]
            if vivos and GLib.get_monotonic_time() < prazo:
                return GLib.SOURCE_CONTINUE
            self._sinalizar(vivos, signal.SIGKILL)
            if rodada == self.rodada:
                depois()
            return GLib.SOURCE_REMOVE

        if alvos:
            GLib.timeout_add(100, conferir)
        else:
            conferir()

    @staticmethod
    def _sinalizar(pids, sinal):
        for pid in pids:
            try:
                os.kill(pid, sinal)
            except ProcessLookupError:
                pass

    def _preparar(self):
        """Confere o endereço do outro PC (ele pode mudar) e os ajustes do Deskflow."""
        try:
            for secao, valores in self.papel.ajustes.items():
                ajustar_ini(self.papel.conf, secao, valores)
        except OSError as erro:
            self._anotar(f"não consegui ajustar {self.papel.conf}: {erro}")
        if not self.endereco:
            self._iniciar()
            return
        rodada = self.rodada
        busca = Gio.Subprocess.new(
            ["timeout", "4", "getent", "ahostsv4", self.endereco],
            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE,
        )

        def achou(processo, resultado):
            texto = processo.communicate_utf8_finish(resultado)[1] or ""
            if rodada != self.rodada or not self.ligado:
                return
            numero = texto.split()[0] if texto.split() else None
            if numero and ajustar_ini(self.papel.conf, "client", {"remoteHost": numero}):
                self._anotar(f"o outro PC agora está em {numero}")
            self._iniciar()

        busca.communicate_utf8_async(None, None, achou)

    def _iniciar(self):
        if not self.ligado:
            return
        self.rodada += 1
        self._zerar_rodada()
        self._mudar(LIGANDO)
        try:
            self.nucleo = Gio.Subprocess.new(
                self.papel.comando, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE
            )
        except GLib.Error as erro:
            self.desligar(f"o Deskflow não abriu: {erro.message}")
            self.avisos.mostrar("Não liguei", "Não encontrei o Deskflow neste PC.")
            return
        nucleo, rodada = self.nucleo, self.rodada

        def linha_nova(linha):
            texto = LINHA.match(linha)["texto"]
            if self.tentativas.guardar(texto):
                self.registro.info(SEGREDO.sub(r"\1(oculto)", linha))
            if rodada == self.rodada:
                self._entender(texto)

        acompanhar(
            nucleo.get_stdout_pipe(), linha_nova,
            lambda: nucleo.wait_async(None, lambda p, r: self._fechou(p, r, rodada)),
        )

    def _entender(self, texto):
        """Acompanha a conexão pelas mensagens do Deskflow 1.27."""
        if texto.startswith(("setting up input capture session", "setting up remote desktop session")):
            self.permitido = self.recusado = False
            self._relogio("permissao", self.ESPERA_PERMISSAO, self._cobrar_permissao)
        elif texto == "connected to eis":
            self.permitido, self.recusado = True, False
        elif "session was closed" in texto:
            self.permitido = False
        elif texto.startswith((
            "failed to initialize input capture session", "failed to start input capture session",
            "failed to initialize remote desktop session", "failed to start portal remote desktop session",
        )):
            self.recusado = True
        elif texto == "connected to server":
            self.conectados.add("servidor")
        elif texto == "disconnected from server":
            self.conectados.discard("servidor")
        elif achado := CLIENTE.match(texto):
            if achado["oque"] == "connected":
                self.conectados.add(achado["nome"])
            else:
                self.conectados.discard(achado["nome"])
        else:
            return
        self._avaliar()

    def _avaliar(self):
        if not self.permitido:
            # Enquanto o Deskflow daqui segue vivo, ele mesmo pede a permissão de novo.
            if self.estado in (PROCURANDO, CONECTADO):
                self._mudar(BLOQUEADO if self.tela.bloqueada() else RELIGANDO)
        elif self.conectados:
            self._mudar(CONECTADO)
            if not self.avisou_conexao:
                self.avisou_conexao = self.avisou_procura = True
                self.avisos.mostrar("Conectado", self.papel.pronto, passageiro=True)
        else:
            self._mudar(PROCURANDO)
            if not self.avisou_procura:
                self._relogio("procura", self.ESPERA_OUTRO_PC, self._cobrar_outro_pc)

    def _cobrar_permissao(self):
        if self.permitido or not self.nucleo:
            return
        if self.tela.bloqueada():
            self._mudar(BLOQUEADO)
            return
        self._mudar(PERMISSAO)
        self.avisos.mostrar("Falta um passo", f"Na janela {self.papel.janela}, {self.papel.passos()}")

    def _cobrar_outro_pc(self):
        if self.estado == PROCURANDO and not self.avisou_procura:
            self.avisou_procura = True
            self.avisos.mostrar(
                "Ainda não achei o outro PC",
                "Veja se o botão de lá está ligado e se os dois PCs estão na mesma rede.",
            )

    def _fechou(self, processo, resultado, rodada):
        processo.wait_finish(resultado)
        if rodada != self.rodada or not self.ligado:
            return
        self.nucleo = None
        vida = (GLib.get_monotonic_time() - self.inicio) / 1e6
        como = f"código {processo.get_exit_status()}" if processo.get_if_exited() else "travamento"
        self._anotar(f"o Deskflow fechou sozinho depois de {vida:.0f} s ({como})")
        self._mudar(RELIGANDO)
        self._relogio("decidir", self.ESPERA_BLOQUEIO, lambda: self._decidir(vida))

    def _decidir(self, vida):
        if self.tela.bloqueada():
            self._mudar(BLOQUEADO)  # continua em _tela_mudou
            return
        if self.recusado:
            self.desligar("a permissão não foi dada")
            self.avisos.mostrar(
                "Não liguei", f"A janela {self.papel.janela} foi fechada. Clique em Ligar para tentar de novo."
            )
            return
        self.falhas = self.falhas + 1 if vida < self.VIDA_CURTA else 0
        if self.falhas >= self.papel.falhas_seguidas:
            self.desligar("o Deskflow fechou várias vezes seguidas")
            self.avisos.mostrar("Desliguei", f"O Deskflow fechou várias vezes seguidas. O registro está em {REGISTRO}")
            return
        self._relogio("religar", self.TENTATIVAS[self.falhas], self._preparar)

    def _tela_mudou(self, bloqueada):
        if bloqueada or not self.ligado or self.estado != BLOQUEADO:
            return
        if self.nucleo:
            self._relogio("permissao", self.ESPERA_PERMISSAO, self._cobrar_permissao)
        else:
            self._relogio("religar", 1000, self._preparar)

    # Apoio

    def _mudar(self, estado):
        self.estado = estado
        self.copia.acompanhar(estado == CONECTADO, folga=estado in (LIGANDO, PROCURANDO, RELIGANDO))
        self._mostrar()

    def _mostrar(self):
        icone = {DESLIGADO: "desligado", CONECTADO: "ligado"}.get(self.estado, "espera")
        acao = {DESLIGADO: "Ligar", SENHA: "Cancelar"}.get(self.estado, "Desligar")
        situacao = {
            DESLIGADO: "Mouse compartilhado desligado",
            SENHA: "Esperando a senha deste PC",
            LIGANDO: "Ligando…",
            PERMISSAO: f"Clique em {self.papel.aceitar} na janela {self.papel.janela}",
            PROCURANDO: self.papel.procurando,
            CONECTADO: "Conectado ao outro PC",
            RELIGANDO: "Caiu, religando…",
            BLOQUEADO: "Pausado: tela bloqueada",
        }[self.estado]
        self.barra.mostrar(icone, acao, situacao, *self.copia.situacao())

    def _relogio(self, nome, espera, funcao):
        self._parar_relogio(nome)

        def tocar():
            self.relogios.pop(nome, None)
            funcao()
            return GLib.SOURCE_REMOVE

        self.relogios[nome] = GLib.timeout_add(espera, tocar)

    def _parar_relogio(self, nome):
        if nome in self.relogios:
            GLib.source_remove(self.relogios.pop(nome))

    def _parar_relogios(self):
        for nome in list(self.relogios):
            self._parar_relogio(nome)

    def _anotar(self, texto):
        self.tentativas.fechar()
        self._escrever(texto)

    def _escrever(self, texto):
        self.registro.info(f"[{GLib.DateTime.new_now_local().format('%Y-%m-%dT%H:%M:%S')}] BOTAO: {texto}")


def abrir_registro():
    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    arquivo = RotatingFileHandler(REGISTRO, maxBytes=2_000_000, backupCount=1, encoding="utf-8")
    arquivo.setFormatter(logging.Formatter("%(message)s"))
    registro = logging.getLogger("mouse-compartilhado")
    registro.setLevel(logging.INFO)
    registro.propagate = False
    registro.addHandler(arquivo)
    return registro


def main():
    opcoes = argparse.ArgumentParser(description="Botão do mouse compartilhado (Deskflow)")
    opcoes.add_argument("papel", choices=["servidor", "cliente"])
    opcoes.add_argument("--flatpak", action="store_true", help="o Deskflow deste PC veio do Flathub")
    opcoes.add_argument("--endereco", help="nome do PC do mouse na rede, como fulano.local (só no cliente)")
    opcoes.add_argument("--refazer-permissao", action="store_true", help="só no cliente: pergunta tudo de novo e sai")
    escolha = opcoes.parse_args()
    papel = (Servidor if escolha.papel == "servidor" else Cliente)(escolha.flatpak)
    if escolha.refazer_permissao:
        if escolha.papel != "cliente":
            opcoes.error("--refazer-permissao só existe no cliente")
        papel.refazer_permissao()
        return 0

    os.umask(0o077)
    con = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    laco = GLib.MainLoop()
    compartilhador = Compartilhador(papel, escolha.endereco, con, abrir_registro())

    def sair(*_):
        if compartilhador.ligado:
            compartilhador.desligar("fim da sessão")
        GLib.timeout_add(300, laco.quit)

    signal.signal(signal.SIGTERM, sair)
    signal.signal(signal.SIGINT, sair)
    laco.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
