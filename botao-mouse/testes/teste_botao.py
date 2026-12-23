"""Testa o botão num barramento separado, com Deskflow, senha, tela e avisos de mentira."""
import faulthandler, importlib.util, os, re, stat, sys, tempfile, threading, time
faulthandler.dump_traceback_later(35, exit=True)
from pathlib import Path

assert os.environ["XDG_RUNTIME_DIR"].startswith(os.environ["TMPDIR"]), "use uma pasta temporária separada, nunca a da sessão"
base = Path(tempfile.mkdtemp(prefix="botao-", dir=os.environ["TMPDIR"]))
casa = base / "casa"; casa.mkdir()
os.environ["HOME"] = str(casa)
bin_ = base / "bin"; bin_.mkdir()
os.environ["PATH"] = f"{bin_}:{os.environ['PATH']}"

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

fonte = Path(__file__).resolve().parent.parent / "mouse_compartilhado.py"
spec = importlib.util.spec_from_file_location("mc", fonte)
mc = importlib.util.module_from_spec(spec); sys.dont_write_bytecode = True; spec.loader.exec_module(mc)

def script(nome, texto):
    p = bin_ / nome; p.write_text(texto); p.chmod(0o755); return str(p)

script("pkcheck", f'#!/bin/sh\necho "$@" > {base}/pkcheck.args\nsleep "$(cat {base}/senha.demora 2>/dev/null || echo 0)"\nexit "$(cat {base}/senha.codigo)"\n')
script("getent", f'#!/bin/sh\ncat {base}/endereco 2>/dev/null\n')
nucleo = script("nucleo-falso", f'''#!/usr/bin/python3 -Iu
import os, signal, sys, time
n = {str(base)!r}
with open(n + "/inicios", "a") as f: f.write(str(os.getpid()) + "\\n")
rodada = sum(1 for _ in open(n + "/inicios"))
roteiros = open(n + "/roteiro").read().split("---\\n")
for linha in roteiros[min(rodada, len(roteiros)) - 1].splitlines():
    if not linha: continue
    acao, _, resto = linha.partition(" ")
    if acao == "diz": print("[2026-12-22T16:00:00.000] DEBUG: " + resto)
    elif acao == "dorme": time.sleep(float(resto))
    elif acao == "sai": sys.exit(int(resto))
    elif acao == "trava": os.kill(os.getpid(), signal.SIGSEGV)
    elif acao == "espera":
        while not os.path.exists(n + "/" + resto): time.sleep(0.02)
while True: time.sleep(1)
''')
# Nunca olhar para o Deskflow de verdade: só para os de mentira iniciados aqui.
def falsos(nomes):
    if "deskflow-core" not in nomes or not (base / "inicios").exists(): return []
    vivos = []
    for pid in (base / "inicios").read_text().split():
        try:
            if Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] != "Z": vivos.append(int(pid))
        except OSError: pass
    return vivos
mc.processos = falsos
copia_falsa = script("copia-falsa", f'''import os, sys, time
n = {str(base)!r}
with open(n + "/copias", "a") as f: f.write(str(os.getpid()) + " " + " ".join(sys.argv[1:]) + "\\n")
if os.path.exists(n + "/copia.quebra"): sys.exit("quebrou")
print("escutando", flush=True)
while not os.path.exists(n + "/copia.junta"): time.sleep(0.02)
print("conectado" + " (o outro PC ainda só aceita texto)" * os.path.exists(n + "/copia.antiga") + "\\ntexto enviado\\nimagem recebida", flush=True); sys.stdin.read()
''')
mc.Copia.PROGRAMA = Path(copia_falsa); mc.Copia.PAUSA, mc.Copia.FOLGA = 60, 700
def copias():
    linhas = (base / "copias").read_text().splitlines() if (base / "copias").exists() else []
    def viva(pid):
        try: return Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] != "Z"
        except OSError: return False
    return linhas, [l for l in linhas if viva(l.split()[0])]
CONF_SERVIDOR, CONF_CLIENTE = mc.Servidor().conf, mc.Cliente(True).conf
def catalogo(pasta, frases):
    """Um arquivo de tradução como os do Ubuntu, para não depender do idioma deste PC."""
    import struct
    pares = sorted((a.encode(), b.encode()) for a, b in ({"": "Content-Type: text/plain; charset=UTF-8\n"} | frases).items())
    n, corpo, indices = len(pares), b"", ([], [])
    for lado in (0, 1):
        for par in pares: indices[lado].append(struct.pack("<II", len(par[lado]), 28 + 16 * n + len(corpo))); corpo += par[lado] + b"\0"
    p = Path(pasta) / "pt_BR/LC_MESSAGES/xdg-desktop-portal-gnome.mo"; p.parent.mkdir(parents=True)
    p.write_bytes(struct.pack("<7I", 0x950412DE, 0, n, 28, 28 + 8 * n, 0, 0) + b"".join(indices[0] + indices[1]) + corpo)
catalogo(base / "traducoes", {"Capture Input": "Capturar entrada", "Remote Desktop": "Área de trabalho remota", "_Share": "_Compartilhar", "Allow Remote _Interaction": "Permitir _interação remota", "Allow _Clipboard Access": "Permitir acesso à área de _transferência", "_Remember This Selection": "_Lembrar desta seleção"})
mc.CATALOGOS = [str(base / "vazio"), str(base / "traducoes")]; os.environ["LANGUAGE"] = "en"
mc.Compartilhador.VIDA_CURTA = 20
mc.Compartilhador.ESPERA_PERMISSAO, mc.Compartilhador.ESPERA_OUTRO_PC, mc.Compartilhador.ESPERA_BLOQUEIO = 250, 600, 200
mc.Compartilhador.TENTATIVAS = [50, 80, 100, 120, 150]

avisos, registros, tela = [], [], {"bloqueada": False}
falso, pronto = None, threading.Event()
def servicos():
    global falso
    fila = GLib.MainContext.new(); fila.push_thread_default()
    falso = Gio.DBusConnection.new_for_address_sync(os.environ["DBUS_SESSION_BUS_ADDRESS"],
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
    def exportar(xml, caminho, chamada):
        falso.register_object(caminho, Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0], chamada, None, None)
    def ch_tela(c, q, o, i, m, d, r): r.return_value(GLib.Variant("(b)", (tela["bloqueada"],)))
    def ch_aviso(c, q, o, i, m, d, r): avisos.append((d.unpack()[3], d.unpack()[4])); r.return_value(GLib.Variant("(u)", (7,)))
    def ch_reg(c, q, o, i, m, d, r): registros.append((q, d.unpack()[0])); r.return_value(None)
    exportar('<node><interface name="org.gnome.ScreenSaver"><method name="GetActive"><arg type="b" direction="out"/></method><signal name="ActiveChanged"><arg type="b"/></signal></interface></node>', "/org/gnome/ScreenSaver", ch_tela)
    exportar('<node><interface name="org.freedesktop.Notifications"><method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method></interface></node>', "/org/freedesktop/Notifications", ch_aviso)
    exportar('<node><interface name="org.kde.StatusNotifierWatcher"><method name="RegisterStatusNotifierItem"><arg type="s" direction="in"/></method></interface></node>', "/StatusNotifierWatcher", ch_reg)
    for n in ("org.gnome.ScreenSaver", "org.freedesktop.Notifications", "org.kde.StatusNotifierWatcher"):
        Gio.bus_own_name_on_connection(falso, n, Gio.BusNameOwnerFlags.NONE, None, None)
    pronto.set(); GLib.MainLoop.new(fila, False).run()
threading.Thread(target=servicos, daemon=True).start(); pronto.wait(5)

ctx = GLib.MainContext.default()
def ate(cond, prazo=6, o=""):
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        while ctx.pending(): ctx.iteration(False)
        if cond(): return True
        time.sleep(0.005)
    raise AssertionError(f"não aconteceu em {prazo}s: {o}")
def por(seg): ate_ = time.monotonic() + seg; ate(lambda: time.monotonic() > ate_, seg + 1)
def bloquear(b): tela["bloqueada"] = b; falso.emit_signal(None, "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver", "ActiveChanged", GLib.Variant("(b)", (b,)))
def nova(papel, roteiro, senha=0, endereco=None, comando=(nucleo,)):
    for f in ("inicios", "permitir", "conectar", "cair", "voltar", "fechar", "endereco", "copias", "copia.junta", "copia.antiga", "copia.quebra"): (base / f).unlink(missing_ok=True)
    (base / "roteiro").write_text(roteiro); (base / "senha.codigo").write_text(str(senha)); avisos.clear(); tela["bloqueada"] = False
    p = papel(papel is mc.Cliente); p.comando = list(comando)
    return mc.Compartilhador(p, endereco, con2(), mc.abrir_registro())
def con2():
    # uma conexão nova por caso, para cada botão ter o seu ícone
    return Gio.DBusConnection.new_for_address_sync(os.environ["DBUS_SESSION_BUS_ADDRESS"],
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
def inicios(): return len((base / "inicios").read_text().split()) if (base / "inicios").exists() else 0
def clicar_no_menu(quem, item=1):
    falso.call(quem, "/MenuBar", "com.canonical.dbusmenu", "Event", GLib.Variant("(isvu)", (item, "clicked", GLib.Variant("i", 0), 0)), None, 0, 2000, None, None)
ok = lambda t: print("  ok -", t)

PADRAO = "diz setting up input capture session\nespera permitir\ndiz connected to eis\nespera conectar\ndiz client \"notebook\" has connected\nespera cair\ndiz client \"notebook\" has disconnected\n"
def caso1():
    print("1. arquivo de configuração: troca só o que foi pedido")
    a = base / "x.conf"
    a.write_text("[client]\nremoteHost=1.1.1.1\nxdpRestoreToken=abc\n\n[internalConfig]\nscreens\\7\\name=a=b\n\n[log]\nlevel=Info\n"); a.chmod(0o640)
    assert mc.ajustar_ini(a, "log", {"level": "Debug", "toFile": "false"})
    assert mc.ajustar_ini(a, "client", {"xdpRestoreToken": None, "xdpClipboardRetried": "true"})
    assert a.read_text() == "[client]\nremoteHost=1.1.1.1\nxdpClipboardRetried=true\n\n[internalConfig]\nscreens\\7\\name=a=b\n\n[log]\nlevel=Debug\ntoFile=false\n", a.read_text()
    assert not mc.ajustar_ini(a, "log", {"level": "Debug"}) and stat.S_IMODE(a.stat().st_mode) == 0o640
    b = base / "novo/y.conf"; mc.ajustar_ini(b, "client", {"xdpRestoreToken": None, "k": "1"}); assert b.read_text() == "[client]\nk=1\n"
    assert not mc.ajustar_ini(base / "z.conf", "client", {"k": None}); ok("edita, cria, apaga e preserva o resto")

def caso2():
    print("2. servidor: clique, senha, permissão, conexão, queda e desligar")
    registros.clear(); c = nova(mc.Servidor, PADRAO)
    ate(lambda: registros, o="registro na barra"); quem = registros[-1][0]
    CONF_SERVIDOR.parent.mkdir(parents=True, exist_ok=True); CONF_SERVIDOR.write_text("[core]\ncomputerName=pc\n\n[server]\nenableClipboard=true\nheartbeat=5\n")
    clicar_no_menu(quem); ate(lambda: c.estado == mc.PERMISSAO, o="pedir permissão")
    assert CONF_SERVIDOR.read_text() == "[core]\ncomputerName=pc\n\n[server]\nenableClipboard=false\nheartbeat=5\n\n[log]\nlevel=Debug\ntoFile=false\n", CONF_SERVIDOR.read_text()
    args = (base / "pkcheck.args").read_text(); assert f"--process {os.getpid()}," in args and "--allow-user-interaction" in args and mc.ACAO_SENHA in args, args
    ate(lambda: avisos and "Capture Input" in avisos[-1][1]); (base / "permitir").touch()
    ate(lambda: c.estado == mc.PROCURANDO); ate(lambda: avisos[-1][0] == "Ainda não achei o outro PC"); (base / "conectar").touch()
    ate(lambda: c.estado == mc.CONECTADO); por(0.1); assert avisos[-1][0] == "Conectado" and "borda da tela do lado dele" in avisos[-1][1], avisos
    (base / "cair").touch(); ate(lambda: c.estado == mc.PROCURANDO); n = len(avisos); por(0.8); assert len(avisos) == n, "avisou de novo à toa"
    clicar_no_menu(quem); ate(lambda: c.estado == mc.DESLIGADO and not falsos({"deskflow-core"}), o="desligar"); por(0.3); assert inicios() == 1; ok("tudo na ordem, um aviso por etapa, nada sobra rodando")

def caso3():
    print("3. senha"); 
    c = nova(mc.Servidor, PADRAO, senha=3); c.clicar(); assert c.estado == mc.SENHA; ate(lambda: c.estado == mc.DESLIGADO); por(0.1); assert not avisos and inicios() == 0; ok("janela fechada: não liga e não reclama")
    c = nova(mc.Servidor, PADRAO, senha=1); c.clicar(); ate(lambda: c.estado == mc.DESLIGADO and avisos); assert inicios() == 0; ok("senha errada: não liga")
    (base / "senha.demora").write_text("5"); c = nova(mc.Servidor, PADRAO); c.clicar(); por(0.1); c.clicar(); ate(lambda: c.estado == mc.DESLIGADO, 2); assert inicios() == 0; (base / "senha.demora").unlink(); ok("cancelar pelo botão")

def caso4():
    print("4. janela de permissão fechada")
    c = nova(mc.Servidor, "diz setting up input capture session\ndiz failed to start input capture session, quitting: cancelled\nsai 0\n"); c.clicar()
    ate(lambda: c.estado == mc.DESLIGADO and avisos); por(0.4); assert inicios() == 1 and "Capture Input" in avisos[-1][1]; ok("desliga e explica, sem insistir")

def caso5():
    print("5. servidor com a tela bloqueada")
    c = nova(mc.Servidor, "diz setting up input capture session\ndiz connected to eis\nespera fechar\ndiz portal input capture session was closed, exiting\nsai 0\n---\ndiz setting up input capture session\ndiz connected to eis\n"); c.clicar()
    ate(lambda: c.estado == mc.PROCURANDO); (base / "fechar").touch(); bloquear(True); ate(lambda: c.estado == mc.BLOQUEADO); por(0.5); assert inicios() == 1, "religou com a tela bloqueada"
    bloquear(False); ate(lambda: c.estado == mc.PROCURANDO and inicios() == 2); c.desligar("fim"); ate(lambda: not falsos({"deskflow-core"})); ok("espera o desbloqueio e volta sozinho")

def caso6():
    print("6. travamento do Deskflow")
    c = nova(mc.Servidor, "diz setting up input capture session\ndiz connected to eis\ntrava\n---\ndiz setting up input capture session\ndiz connected to eis\ndiz client \"notebook\" has connected\n"); c.clicar()
    ate(lambda: c.estado == mc.CONECTADO and inicios() == 2); c.desligar("fim"); ate(lambda: not falsos({"deskflow-core"})); ok("religa depois de travar")
    c = nova(mc.Servidor, "trava\n"); c.clicar(); ate(lambda: c.estado == mc.DESLIGADO and avisos and avisos[-1][0] == "Desliguei"); por(0.4); assert inicios() == 3, inicios(); ok("desiste depois de 3 travamentos seguidos")

def caso7():
    print("7. cliente")
    CONF_CLIENTE.parent.mkdir(parents=True); CONF_CLIENTE.write_text("[client]\nremoteHost=192.168.0.10\n\n[core]\ncomputerName=notebook\n")
    CLI = "diz setting up remote desktop session with restore token 1234-segredo\ndiz connected to eis\ndiz connected to server\nespera cair\ndiz disconnected from server\nespera voltar\ndiz connected to server\nespera fechar\ndiz portal remote desktop session was closed, reconnecting\ndiz setting up remote desktop session with restore token 1234-segredo\ndiz failed to initialize remote desktop session: inhibited\ndorme 0.5\ndiz setting up remote desktop session with restore token 1234-segredo\ndiz connected to eis\ntrava\n---\ndiz setting up remote desktop session with restore token 1234-segredo\ndiz connected to eis\ndiz connected to server\n"
    c = nova(mc.Cliente, CLI, endereco="outro.local"); (base / "endereco").write_text("192.168.0.77   STREAM outro.local\n"); c.clicar()
    ate(lambda: c.estado == mc.CONECTADO); por(0.4); assert [t for t, _ in avisos] == ["Conectado"], avisos
    assert CONF_CLIENTE.read_text() == "[client]\nremoteHost=192.168.0.77\n\n[core]\ncomputerName=notebook\n\n[log]\nlevel=Debug\ntoFile=false\n", CONF_CLIENTE.read_text(); ok("endereço novo do outro PC entra na configuração")
    (base / "cair").touch(); ate(lambda: c.estado == mc.PROCURANDO); (base / "voltar").touch(); ate(lambda: c.estado == mc.CONECTADO); por(0.1); assert len(avisos) == 1; ok("queda e volta sem encher de avisos")
    tela["bloqueada"] = True; (base / "fechar").touch(); ate(lambda: c.estado == mc.BLOQUEADO); tela["bloqueada"] = False
    ate(lambda: inicios() == 2 and c.estado == mc.CONECTADO); assert c.ligado; ok("bloqueio seguido de travamento: volta sozinho, sem desligar")
    c.desligar("fim"); ate(lambda: not falsos({"deskflow-core"}))
    c = nova(mc.Cliente, CLI, endereco="outro.local"); c.clicar(); ate(lambda: c.estado == mc.CONECTADO); assert "192.168.0.77" in CONF_CLIENTE.read_text(); c.desligar("fim"); ate(lambda: not falsos({"deskflow-core"})); ok("sem resposta do nome na rede: mantém o endereço que já tinha")
    for idioma, janela, frase in (
        ("pt_BR", "Área de trabalho remota", "Na janela Área de trabalho remota, ligue Permitir interação remota, deixe Permitir acesso à área de transferência desligado, marque Lembrar desta seleção e clique em Compartilhar."),
        ("en", "Remote Desktop", "Na janela Remote Desktop, ligue Allow Remote Interaction, deixe Allow Clipboard Access desligado, marque Remember This Selection e clique em Share."),
    ):
        os.environ["LANGUAGE"] = idioma; c = nova(mc.Cliente, "diz setting up remote desktop session with restore token (null)\nespera permitir\ndiz connected to eis\n"); c.clicar(); ate(lambda: avisos and avisos[-1][1] == frase, o=frase); assert janela in c.barra.situacao, c.barra.situacao; c.desligar("fim"); ate(lambda: not falsos({"deskflow-core"}))
    ok("primeira permissão: explica as chaves com os nomes do Ubuntu, em português e em inglês")

def caso8():
    print("8. registro")
    t = mc.REGISTRO.read_text(); assert "segredo" not in t and "(oculto)" in t and "travamento" in t and stat.S_IMODE(mc.REGISTRO.stat().st_mode) & 0o077 in (0, 0o044, 0o064); ok("a permissão guardada não vai para o arquivo")
    def vez(motivo): return ["connecting to '192.168.0.10': 192.168.0.10:24800", "opening new socket: 08054880", "openssl version: OpenSSL 3.5.5", "closing socket: 08054880", f"failed to connect to server: {motivo}", "retry in 1 seconds"]
    espera_longa = [l for i in range(2000) for l in vez(("Não há rota para o host", "Timed out")[i % 2])] + [l for _ in range(300) for l in vez("Conexão recusada")] + vez("")[:3]
    notas = []; m = mc.Tentativas(notas.append); foram = [l for l in espera_longa if m.guardar(l)]; assert not notas and foram == espera_longa[:18] + ["failed to connect to server: Conexão recusada"], (len(foram), foram[18:22], notas)
    assert m.guardar("connected to secure socket") and len(notas) == 1 and re.fullmatch(r"procurei o outro PC 2301 vezes seguidas, desde \d\d/\d\d \d\d:\d\d:\d\d", notas[0]), notas; assert all(map(m.guardar, vez("Timed out") * 3 + ["tls connection closed"])) and len(notas) == 1
    c = nova(mc.Cliente, "diz setting up remote desktop session with restore token (null)\ndiz connected to eis\n" + "".join(f"diz {l}\n" for l in vez("Conexão recusada") * 50) + "espera voltar\ndiz connected to server\n"); antes = len(mc.REGISTRO.read_text()); c.clicar(); ate(lambda: c.estado == mc.PROCURANDO); por(0.6); (base / "voltar").touch(); ate(lambda: c.estado == mc.CONECTADO)
    novo = mc.REGISTRO.read_text()[antes:]; n = novo.count("connected to server\n"); assert n and novo.count("retry in 1 seconds") == 3 * n and novo.count("BOTAO: procurei o outro PC 50 vezes seguidas") == n, (n, novo[-900:]); c.desligar("fim"); ate(lambda: not falsos({"deskflow-core"})); ok("com o PC do mouse desligado por horas, as tentativas viram uma linha só, e o resto continua no registro")
def caso9():
    print("9. Deskflow de verdade, isolado, sem ninguém para dar a permissão")
    import shutil
    conf = casa / ".config/Deskflow"; origem = Path(os.environ["CASA_REAL"]) / ".config/Deskflow"
    shutil.copytree(origem, conf); os.environ["XDG_CONFIG_HOME"] = str(casa / ".config"); os.environ["XDG_STATE_HOME"] = str(casa / ".local/state")
    mc.ajustar_ini(CONF_SERVIDOR, "core", {"port": "24999", "interface": "127.0.0.1"})
    c = nova(mc.Servidor, "", comando=("/usr/bin/deskflow-core", "--new-instance", "server")); c.clicar(); ate(lambda: c.nucleo, o="iniciar"); pid = int(c.nucleo.get_identifier())
    mc.processos = lambda nomes: [pid] if "deskflow-core" in nomes and Path(f"/proc/{pid}").exists() and Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] != "Z" else []
    ate(lambda: c.estado == mc.DESLIGADO, 30, "terminar"); r = mc.REGISTRO.read_text(); print("".join("    " + l + "\n" for l in r.splitlines() if re.search("config|tls|openssl|listening|started|BOTAO|shape", l, re.I)))
    assert "configuration read successfully" in r and "started server, waiting for clients" in r, r; ok("o Deskflow aceita a configuração e sobe o servidor")
    assert "BOTAO: desligado: a permissão não foi dada" in r, r; ok("sem a permissão, o botão percebe e desliga em vez de insistir")

def caso10():
    print("10. copiar e colar")
    mc.Copia.DESMARCADA.unlink(missing_ok=True); registros.clear(); c = nova(mc.Servidor, PADRAO + "espera voltar\ndiz client \"notebook\" has connected\nespera sumir\ndiz client \"notebook\" has disconnected\n"); (base / "permitir").touch(); ate(lambda: registros); quem = registros[-1][0]
    rotulo = lambda: (c.barra.copia, c.barra.copia_marcada)
    assert rotulo() == ("Copiar e colar", True); c.clicar(); ate(lambda: c.estado == mc.PROCURANDO); por(0.2); assert not copias()[0]; ok("só abre depois que os dois PCs se conectam")
    (base / "conectar").touch(); ate(lambda: copias()[1]); por(0.1); linha = copias()[1][0]; assert linha.endswith(f"servidor --tls {casa}/.config/Deskflow/tls"), linha; assert rotulo()[0].endswith("(esperando o outro PC)"), rotulo()
    (base / "copia.junta").touch(); ate(lambda: rotulo() == ("Copiar e colar", True)); por(0.1); r = mc.REGISTRO.read_text(); assert "copiar e colar: texto enviado\n" in r and "copiar e colar: imagem recebida\n" in r, r[-400:]; ok("menu mostra a espera e depois a ligação; o registro diz se foi texto ou imagem")
    clicar_no_menu(quem, 4); ate(lambda: not copias()[1] and rotulo() == ("Copiar e colar", False), o="desmarcar"); assert c.estado == mc.CONECTADO and mc.Copia.DESMARCADA.exists(); assert not nova(mc.Servidor, PADRAO).copia.marcada; ok("desmarcar no menu fecha na hora, mantém o mouse e fica lembrado")
    (base / "copia.junta").touch(); clicar_no_menu(quem, 4); ate(lambda: copias()[1] and rotulo() == ("Copiar e colar", True)); assert not mc.Copia.DESMARCADA.exists()
    pid = copias()[1][0]; (base / "voltar").unlink(missing_ok=True); (base / "cair").touch(); ate(lambda: c.estado == mc.PROCURANDO); por(0.3); assert copias()[1] == [pid], "fechou cedo demais"; (base / "voltar").touch(); ate(lambda: c.estado == mc.CONECTADO); por(0.9); assert copias()[1] == [pid]; ok("queda curta: continua aberto")
    (base / "sumir").touch(); ate(lambda: c.estado == mc.PROCURANDO); ate(lambda: not copias()[1], 3); por(0.2); assert not copias()[1] and rotulo() == ("Copiar e colar", True); ok("queda longa: fecha")
    c.clicar(); ate(lambda: c.estado == mc.DESLIGADO and not copias()[1]); (base / "sumir").unlink(); ok("marcar abre de novo; desligar o botão fecha")
    c = nova(mc.Servidor, PADRAO); (base / "permitir").touch(); (base / "conectar").touch(); (base / "copia.quebra").touch(); c.clicar(); ate(lambda: rotulo2(c).endswith("(não abriu)")); por(0.4); assert len(copias()[0]) == 3 and c.estado == mc.CONECTADO and not falsos_parados(), copias(); c.desligar("fim"); ok("se quebrar 3 vezes seguidas, para de tentar e o mouse continua")
    conf = CONF_CLIENTE; mc.ajustar_ini(conf, "client", {"remoteHost": "192.168.0.10"}); c = nova(mc.Cliente, PADRAO); (base / "permitir").touch(); (base / "conectar").touch(); c.clicar(); ate(lambda: copias()[1]); assert copias()[1][0].endswith(f"cliente --tls {conf.parent}/tls --endereco 192.168.0.10"), copias(); c.desligar("fim"); ate(lambda: not copias()[1]); ok("no outro PC, abre com o endereço certo")
    c = nova(mc.Servidor, PADRAO); [(base / f).touch() for f in ("permitir", "conectar", "copia.antiga", "copia.junta")]; c.clicar(); ate(lambda: rotulo2(c) == "Copiar e colar" and c.copia.junto); assert "(o outro PC ainda só aceita texto)" in mc.REGISTRO.read_text(); c.desligar("fim"); ate(lambda: not copias()[1]); ok("com o outro PC na versão antiga, junta do mesmo jeito e anota no registro")
def rotulo2(c): return c.barra.copia
def falsos_parados(): return not falsos({"deskflow-core"})

for n in sys.argv[1:]: globals()["caso" + n]()
print("PASSOU:", *sys.argv[1:], flush=True); os._exit(0)
