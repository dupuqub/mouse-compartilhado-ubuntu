"""O programa inteiro, como o Ubuntu o abre, com um "flatpak" de mentira. Roda sem enxergar o Deskflow de verdade."""
import os, signal, subprocess, sys, time
from pathlib import Path
import gi; gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
tmp = Path(os.environ["TMPDIR"]); casa = tmp / "casa"; b = tmp / "bin"; casa.mkdir(); b.mkdir()
def vivos(nome): return [p.name for p in Path("/proc").iterdir() if p.name.isdigit() and (p / "comm").exists() and (p / "comm").read_text().strip() == nome]
assert not vivos("deskflow") and not vivos("deskflow-core"), "o Deskflow de verdade está visível: não vou testar aqui"
def script(n, t): (b / n).write_text(t); (b / n).chmod(0o755)
script("pkcheck", "#!/bin/sh\nexit 0\n"); script("getent", "#!/bin/sh\necho 192.168.0.99 STREAM\n")
script("flatpak", f'#!/bin/sh\necho "$@" >> {tmp}/chamadas\n"{b}/deskflow-core" client\n')
script("deskflow-core", '#!/usr/bin/python3 -Iu\nimport time\nfor t in ("setting up remote desktop session with restore token abc", "connected to eis", "connected to server"): print("[x] DEBUG: " + t)\nwhile True: time.sleep(1)\n')
conf = casa / ".var/app/org.deskflow.deskflow/config/Deskflow/Deskflow.conf"; conf.parent.mkdir(parents=True); conf.write_text("[client]\nremoteHost=192.168.0.10\n")
est = casa / ".var/app/org.deskflow.deskflow/.local/state/Deskflow.state"; est.parent.mkdir(parents=True); est.write_text("[client]\nxdpRestoreToken=velho\n\n[gui]\nwindowGeometry=@Rect(1 2 3 4)\n")
amb = dict(os.environ, HOME=str(casa), PATH=f"{b}:{os.environ['PATH']}")
prog = [sys.executable, "-I", sys.argv[1], "cliente", "--flatpak"]
subprocess.run(prog + ["--refazer-permissao"], env=amb, check=True); assert est.read_text() == "[client]\nxdpClipboardRetried=true\n\n[gui]\nwindowGeometry=@Rect(1 2 3 4)\n", est.read_text(); print("ok - permissão antiga esquecida, resto preservado")
p = subprocess.Popen(prog + ["--endereco", "outro.local"], env=amb, stderr=subprocess.PIPE, text=True)
con = Gio.bus_get_sync(Gio.BusType.SESSION, None)
def dono():
    for n in con.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "ListNames", None, None, 0, 2000, None).unpack()[0]:
        if n.startswith(":"):
            try:
                if con.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "GetConnectionUnixProcessID", GLib.Variant("(s)", (n,)), None, 0, 2000, None).unpack()[0] == p.pid: return n
            except GLib.Error: pass
def situacao(): return con.call_sync(quem, "/StatusNotifierItem", "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", ("org.kde.StatusNotifierItem", "IconAccessibleDesc")), None, 0, 2000, None).unpack()[0]
def clicar(): con.call_sync(quem, "/MenuBar", "com.canonical.dbusmenu", "Event", GLib.Variant("(isvu)", (1, "clicked", GLib.Variant("i", 0), 0)), None, 0, 2000, None)
def ate(f, o, s=8):
    fim = time.monotonic() + s
    while time.monotonic() < fim:
        try:
            if f(): return
        except GLib.Error: pass
        time.sleep(0.05)
    raise AssertionError(o + ": " + str(situacao()))
quem = None
fim = time.monotonic() + 8
while not quem and time.monotonic() < fim: quem = dono(); time.sleep(0.1)
ate(lambda: situacao().endswith("desligado"), "começa desligado")
r = con.call_sync(quem, "/MenuBar", "com.canonical.dbusmenu", "GetGroupProperties", GLib.Variant("(aias)", ([], [])), None, 0, 2000, None).unpack()[0]; assert [i for i, _ in r] == [1, 4, 2, 3]
clicar(); ate(lambda: situacao().endswith("Conectado ao outro PC"), "conectar"); assert len(vivos("deskflow-core")) == 1
assert "remoteHost=192.168.0.99" in conf.read_text() and "level=Debug" in conf.read_text()
assert (tmp / "chamadas").read_text().strip() == "run --die-with-parent --command=deskflow-core org.deskflow.deskflow client"; print("ok - liga pelo menu e conecta")
clicar(); ate(lambda: situacao().endswith("desligado") and not vivos("deskflow-core") and not vivos("flatpak"), "desligar"); print("ok - desligar encerra o Deskflow de dentro do Flatpak")
# Deskflow já aberto por fora: o botão assume o lugar dele
antigo = subprocess.Popen([str(b / "deskflow-core"), "antigo"], stdout=subprocess.DEVNULL); time.sleep(0.4)
clicar(); ate(lambda: situacao().endswith("Conectado ao outro PC"), "assumir"); antigo.wait(5); assert len(vivos("deskflow-core")) == 1; print("ok - assume o lugar de um Deskflow que já estava aberto")
os.kill(int(vivos("deskflow-core")[0]), signal.SIGKILL); ate(lambda: situacao().endswith("religando…"), "perceber a queda"); ate(lambda: situacao().endswith("Conectado ao outro PC"), "religar", 12); print("ok - religa sozinho depois de cair")
p.send_signal(signal.SIGTERM); codigo = p.wait(8); time.sleep(0.5); assert codigo == 0, codigo; assert not vivos("deskflow-core"), "sobrou Deskflow rodando"; print("ok - ao sair da sessão, fecha tudo")
erros = p.stderr.read(); assert "Traceback" not in erros, erros
print("PONTA A PONTA PASSOU", "| avisos do Python:" if erros.strip() else "", erros.strip()[:400])
