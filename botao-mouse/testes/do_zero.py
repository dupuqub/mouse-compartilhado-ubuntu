"""Do zero, com o Deskflow e as janelas de permissao de verdade, em dois Ubuntus simulados.

Conecta os dois pelas janelas do Deskflow, como em docs/deskflow.md, roda o instalar.sh, liga pelos
botoes, usa a seta, o teclado e o copiar e colar, desliga, liga de novo e remove.
Precisa do pacote .deb do Deskflow 1.27. As posicoes dos cliques valem para uma tela de 1024 x 600.
"""
import os, sys; sys.argv = [sys.argv[0], "nada"]
from pathlib import Path
fonte = (Path(__file__).resolve().parent / "teste_copia.py").read_text().rpartition("\ntry:\n")[0]; exec(compile(fonte, "teste_copia.py", "exec"))
CAPTURA, REMOTA, LIGADO = "Capture Input", "Remote Desktop", "Conectado ao outro PC"
def tem_nome(p, n): return p.c.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", (n,)), None, 0, 3000, None).unpack()[0]
def abrir(p, nome, *cmd): x = subprocess.Popen([str(c) for c in cmd], env=p.amb, stdout=open(p.d / f"{nome}.log", "a"), stderr=subprocess.STDOUT); vivos.append(x); return x
def preparar(p):
    """Mouse virtual, o servico de permissoes do Ubuntu e uma pasta temporaria propria (o Deskflow so abre um por pasta)."""
    (p.d / "tmp").mkdir(); bin_ = p.d / "bin"; bin_.mkdir(); p.politica = p.d / "raiz/etc/polkit-1/actions/local.mouse-compartilhado.policy"
    for nome, t in {"sudo": 'exec "$@"', "systemctl": "exit 0", "pkill": "exit 0", "pkcheck": "exit 0", "gnome-extensions": "echo ubuntu-appindicators@ubuntu.com", "pkaction": f"[ -e {p.politica} ]"}.items(): (bin_ / nome).write_text(f"#!/bin/bash\n{t}\n"); (bin_ / nome).chmod(0o755)
    p.amb |= {"PATH": f"{bin_}:/usr/bin:/bin", "TMPDIR": str(p.d / "tmp"), "DBUS_SYSTEM_BUS_ADDRESS": p.amb["DBUS_SESSION_BUS_ADDRESS"], "XDG_CURRENT_DESKTOP": "ubuntu:GNOME", "XDG_SESSION_TYPE": "wayland", "LANGUAGE": "en"}
    p.js("(() => { const C = imports.gi.Clutter; globalThis.rato = C.get_default_backend().get_default_seat().create_virtual_device(C.InputDeviceType.POINTER_DEVICE); Main.overview.hide(); return 1 })()")
    for arq, nome in (("xdg-permission-store", "org.freedesktop.impl.portal.PermissionStore"), ("xdg-desktop-portal-gnome", "org.freedesktop.impl.portal.desktop.gnome"), ("xdg-desktop-portal", "org.freedesktop.portal.Desktop")):
        abrir(p, arq, f"/usr/libexec/{arq}"); assert espera(lambda: tem_nome(p, nome), 10, 0.1), arq
def janelas(p): return {t: r for t, *r in p.js("global.get_window_actors().map(a => { const w = a.meta_window, r = w.get_frame_rect(); return [w.get_title(), r.x, r.y, r.width, r.height] })")}
def mover(p, x, y): p.js(f"(() => {{ rato.notify_absolute_motion(imports.gi.GLib.get_monotonic_time(), {x}, {y}); return 1 }})()"); time.sleep(0.12)
def trazer(p, titulo):
    """Poe a janela na frente e so segue quando o foco e dela (um aviso que abre junto pode cobri-la)."""
    assert espera(lambda: p.js(f"(() => {{ const w = global.get_window_actors().map(a => a.meta_window).find(w => w.get_title() === {json.dumps(titulo)}); if (!w || global.display.focus_window === w) return true; Main.activateWindow(w); return false }})()"), 6, 0.2), (titulo, janelas(p)); time.sleep(0.2)
def tocar(p, titulo, *pontos, fecha=True, prazo=15):
    """Espera a janela e clica nela, de novo se preciso, ate ela fechar. Ponto negativo conta da direita e de baixo."""
    assert espera(lambda: titulo in janelas(p), prazo, 0.1), (p.nome, titulo, janelas(p), registro(p)[-900:]); time.sleep(0.6)
    for vez in (pontos, pontos[-1:], pontos, pontos[-1:], pontos):  # na segunda, a chave ja pode estar ligada: so o botao
        for dx, dy in vez:
            trazer(p, titulo)
            if titulo not in janelas(p): return
            x, y, l, a = janelas(p)[titulo]; mover(p, x + dx + l * (dx < 0), y + dy + a * (dy < 0)); p.js("(() => { const t = imports.gi.GLib.get_monotonic_time(); rato.notify_button(t, 1, 1); rato.notify_button(t + 40000, 1, 0); return 1 })()"); time.sleep(0.4)
        if not fecha or espera(lambda: titulo not in janelas(p), 1.5, 0.1): return
    raise AssertionError((p.nome, titulo, "nao fechou", janelas(p)))
def digitar(p, t): p.js(f"(() => {{ const t = globalThis.tec; let i = imports.gi.GLib.get_monotonic_time(); for (const l of {json.dumps(t)}) {{ const k = imports.gi.Clutter.unicode_to_keysym(l.codePointAt(0)); t.notify_keyval(i++, k, 1); t.notify_keyval(i++, k, 0) }} return 1 }})()"); time.sleep(0.3)
def capturar(p): tocar(p, CAPTURA, (430, 123), (456, 23))
def permitir(p): tocar(p, REMOTA, (575, 157), (617, 23))
def motor(p, ligar=lambda: None):
    """Clica em Start ou Connect. A janela do Deskflow procura o proprio motor so 3 vezes, em 1 ou 2 segundos. Num PC
    ocupado ela desiste e nunca mostra os codigos: ai para e liga de novo, como docs/deskflow.md manda fazer."""
    def ler(): return (p.d / "deskflow.log").read_text(errors="replace")
    for _ in range(5):
        vezes = ler().count("running command:"); tocar(p, "Deskflow", (587, 207), fecha=False); assert espera(lambda: ler().count("running command:") > vezes, 6, 0.1), ler()[-600:]; ligar()
        if not espera(lambda: "failed to establish core ipc" in ler().rpartition("running command:")[2], 3, 0.2): return
        print("  (a janela do Deskflow desistiu do motor no PC", p.nome + "; parei e liguei de novo)"); tocar(p, "Deskflow", (587, 207), fecha=False); time.sleep(1)
    raise AssertionError(ler()[-900:])
def registro(p): arq = p.d / "casa/.local/state/mouse-compartilhado/deskflow.log"; return arq.read_text() if arq.exists() else ""
def instalar(p, *args):
    texto = (AQUI.parent.parent / "instalar.sh").read_text(); assert texto.count("ACOES='") == 1; (p.d / "instalar.sh").write_text(texto.replace("ACOES='", f"ACOES='{p.d}/raiz"))
    r = subprocess.run(["script", "-qec", " ".join(["bash", str(p.d / "instalar.sh"), *args]), "/dev/null"], input="\n", capture_output=True, text=True, env=p.amb); assert r.returncode == 0, r.stdout; return r.stdout
def botao(p):
    linha = next(l for l in (p.d / "casa/.config/systemd/user/app-org.deskflow.deskflow@mouse.service").read_text().splitlines() if l.startswith("ExecStart=")); p.botao = abrir(p, "botao", *linha[10:].replace("%h", str(p.d / "casa")).split())
    def achar():
        for n in p.c.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "ListNames", None, None, 0, 3000, None).unpack()[0]:
            try:
                if n[0] == ":" and p.c.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "GetConnectionUnixProcessID", GLib.Variant("(s)", (n,)), None, 0, 3000, None).unpack()[0] == p.botao.pid: return n
            except GLib.Error: pass
    p.quem = espera(achar, 10, 0.1); assert p.quem, (p.d / "botao.log").read_text()
def menu(p): return [v["label"] for _, v in p.c.call_sync(p.quem, "/MenuBar", "com.canonical.dbusmenu", "GetGroupProperties", GLib.Variant("(aias)", ([], [])), None, 0, 3000, None).unpack()[0] if v.get("label")]
def clicar_ligar(p): p.c.call_sync(p.quem, "/MenuBar", "com.canonical.dbusmenu", "Event", GLib.Variant("(isvu)", (1, "clicked", GLib.Variant("i", 0), 0)), None, 0, 3000, None)
def rodando(): return subprocess.run(["pgrep", "-af", "deskflow-core|copiar_colar.py"], capture_output=True, text=True).stdout
def onde(p): return p.js("global.get_pointer().slice(0, 2)")
def andar(p, dx, n):
    for _ in range(n): p.js(f"(() => {{ rato.notify_relative_motion(imports.gi.GLib.get_monotonic_time(), {dx}, 0); return 1 }})()"); time.sleep(0.02)
    time.sleep(0.3)
def usar(a, b):
    assert espera(lambda: LIGADO in menu(a) and LIGADO in menu(b), 15, 0.2), (menu(a), menu(b), registro(a)[-700:], registro(b)[-700:]); mover(a, 300, 300); andar(a, -20, 25); x = onde(b)[0]; andar(a, -20, 8); assert onde(b)[0] < x and onde(a)[0] == 0, (onde(a), onde(b), x)
def tela(p): arq = p.d / "tela"; return arq.read_text() if arq.exists() else ""
try:
    a, b = PC("a"), PC("b"); a.pronto(); b.pronto()
    for p, nome in ((a, "pc-do-mouse"), (b, "outro-pc")): preparar(p); c = p.d / "casa/.config/Deskflow"; c.mkdir(parents=True); (c / "Deskflow.conf").write_text(f"[core]\ncomputerName={nome}\n\n[gui]\nenableUpdateCheck=false\n"); p.janela = abrir(p, "deskflow", "/usr/bin/deskflow")
    def aviso(vistos=[]): capturar(a); vistos or tocar(a, "Deskflow Server", (-52, -25)); vistos.append(1)  # este aviso so aparece na primeira vez
    tocar(a, "Deskflow", (38, 146), fecha=False); motor(a, aviso); tocar(b, "Deskflow", (344, 146), (400, 207), fecha=False); digitar(b, "127.0.0.1"); motor(b)
    tocar(a, "New client connecting", (-52, -25)); tocar(b, "Connecting to a new server", (-52, -25)); tocar(a, "Deskflow - New Client", (-52, -25)); tocar(a, "Server Configuration", (-61, -37)); capturar(a); permitir(b)
    assert "right = pc-do-mouse" in (a.d / "casa/.config/Deskflow/deskflow-server.conf").read_text(); antes = onde(b); assert espera(lambda: mover(a, 300, 300) or andar(a, -20, 25) or onde(b) != antes, 15, 0.2), (onde(a), onde(b)); ok("os dois PCs se conectaram pelas janelas do Deskflow, comparando os codigos, e a seta passou")
    for p in (a, b): p.janela.terminate(); p.janela.wait(8)
    assert espera(lambda: not rodando(), 5, 0.1), rodando(); assert "Este é o PC do mouse" in instalar(a) and "usa o mouse e o teclado de 127.0.0.1" in instalar(b); ok("o instalador entende a configuracao que o Deskflow criou e descobre qual e cada PC")
    # Os dois dividem a lista de programas, e ligar um botao fecha o Deskflow do outro PC. Por isso o outro PC
    # liga primeiro: o botao dele abre o Deskflow de novo sozinho, com a permissao que ja ficou guardada.
    botao(a); botao(b); clicar_ligar(b); permitir(b); assert espera(lambda: "Procurando o outro PC" in menu(b), 8, 0.1), menu(b); clicar_ligar(a); capturar(a); usar(a, b); ok("ligou pelos botoes, e a seta foi para o outro PC")
    j = abrir(b, "editor", "/usr/bin/env", "GDK_BACKEND=wayland", "python3", "-I", AQUI / "janela.py", b.d); assert espera(lambda: b.js("global.get_window_actors().length") > 0, 12, 0.1); foco(b); digitar(a, "teclado do PC do mouse"); assert espera(lambda: "teclado do PC do mouse" in tela(b)), tela(b)
    andar(a, 20, 70); assert onde(a)[0] > 100; digitar(a, "fica aqui"); time.sleep(0.5); assert "fica aqui" not in tela(b); ok("o teclado acompanha a seta, na ida e na volta")
    assert espera(lambda: "Copiar e colar" in menu(a) and "Copiar e colar" in menu(b), 15, 0.2), (menu(a), menu(b)); passou(a, b, "ida: ação 😀"); passou(b, a, "volta\n2ª linha"); passou_imagem(a, b, png(1280, 720, 1)); passou_imagem(b, a, png(1280, 720, 2)); time.sleep(0.5); assert LIGADO in menu(a) and LIGADO in menu(b); ok("texto e imagem passam nos dois sentidos")
    clicar_ligar(a); clicar_ligar(b); assert espera(lambda: not rodando(), 8, 0.1), rodando(); clicar_ligar(b); assert espera(lambda: "Procurando o outro PC" in menu(b), 8, 0.1) and REMOTA not in janelas(b), (menu(b), janelas(b)); clicar_ligar(a); capturar(a); usar(a, b); ok("desligar nao deixa nada rodando, e ligar de novo nao pede a permissao no outro PC")
    clicar_ligar(a); clicar_ligar(b); assert espera(lambda: not rodando(), 8, 0.1), rodando()
    for p in (a, b): p.botao.terminate(); p.botao.wait(8); instalar(p, "remover"); casa = p.d / "casa"; assert not p.politica.exists() and not (casa / ".local/share/mouse-compartilhado").exists() and (casa / ".config/Deskflow/tls/deskflow.pem").exists() and "Traceback" not in registro(p) + (p.d / "botao.log").read_text()
    ok("remover tira o botao e deixa o Deskflow como estava"); print("PASSOU do_zero")
finally:
    for p in vivos: p.poll() is None and p.kill()
