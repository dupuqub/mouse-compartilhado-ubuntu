"""Os dois botoes de verdade, o clique em Ligar e o copiar e colar, em dois Ubuntus simulados (Deskflow de mentira)."""
import os, sys; sys.argv = [sys.argv[0], "nada"]
from pathlib import Path
fonte = (Path(__file__).resolve().parent / "teste_copia.py").read_text().rpartition("\ntry:\n")[0]; exec(compile(fonte, "teste_copia.py", "exec"))
def script(p, nome, t): (p / nome).write_text(t); (p / nome).chmod(0o755)
FALSO = '#!/usr/bin/python3 -Iu\nimport os, sys, time\nh = os.environ["HOME"]\nfor t in %r: print("[x] DEBUG: " + t)\nwhile not os.path.exists(h + "/cair"): time.sleep(0.05)\nprint("[x] DEBUG: " + %r)\nwhile os.path.exists(h + "/cair"): time.sleep(0.05)\nprint("[x] DEBUG: " + %r)\nwhile True: time.sleep(1)\n'
def botao(p, papel):
    b = p.d / "bin"; b.mkdir(); conf = p.d / "casa" / (".config/Deskflow" if papel == "cliente" else ".var/app/org.deskflow.deskflow/config/Deskflow"); conf.mkdir(parents=True); (p.d / "tls").rename(conf / "tls"); (conf / "Deskflow.conf").write_text("[client]\nremoteHost=127.0.0.1\n")
    script(b, "pkcheck", "#!/bin/sh\nexit 0\n"); script(b, "getent", "#!/bin/sh\necho 127.0.0.1 STREAM\n"); script(b, "flatpak", "#!/bin/sh\nexec deskflow-core server\n")
    f = (["setting up input capture session", "connected to eis", 'client "b" has connected'], 'client "b" has disconnected', 'client "b" has connected') if papel == "servidor" else (["setting up remote desktop session", "connected to eis", "connected to server"], "disconnected from server", "connected to server")
    script(b, "deskflow-core", FALSO % f); prog = p.d / "programa"; prog.mkdir()
    for n in ("mouse_compartilhado.py", "copiar_colar.py"): (prog / n).write_bytes((AQUI.parent / n).read_bytes())
    t = (prog / "mouse_compartilhado.py").read_text(); assert t.count('"/usr/bin/deskflow-core"') == 1; (prog / "mouse_compartilhado.py").write_text(t.replace('"/usr/bin/deskflow-core"', '"deskflow-core"'))
    opc = ["servidor", "--flatpak"] if papel == "servidor" else ["cliente", "--endereco", "outro.local"]
    p.botao = subprocess.Popen(["python3", "-I", prog / "mouse_compartilhado.py", *opc], env={**p.amb, "PATH": f"{b}:/usr/bin:/bin"}, stderr=open(p.d / "erros-botao", "w")); vivos.append(p.botao)
    def achar():
        for n in p.c.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "ListNames", None, None, 0, 3000, None).unpack()[0]:
            try:
                if n[0] == ":" and p.c.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "GetConnectionUnixProcessID", GLib.Variant("(s)", (n,)), None, 0, 3000, None).unpack()[0] == p.botao.pid: return n
            except GLib.Error: pass
    p.quem = espera(achar, 10, 0.1); assert p.quem
def menu(p): return {i: v for i, v in p.c.call_sync(p.quem, "/MenuBar", "com.canonical.dbusmenu", "GetGroupProperties", GLib.Variant("(aias)", ([], [])), None, 0, 3000, None).unpack()[0]}
def clicar(p, item): p.c.call_sync(p.quem, "/MenuBar", "com.canonical.dbusmenu", "Event", GLib.Variant("(isvu)", (item, "clicked", GLib.Variant("i", 0), 0)), None, 0, 3000, None)
def copia(p): return menu(p)[4]["label"], menu(p)[4]["toggle-state"]
JUNTO = ("Copiar e colar", 1)
try:
    a, b = dois(); botao(a, "servidor"); botao(b, "cliente"); assert menu(a)[1]["label"] == "Ligar" and copia(a) == JUNTO
    a.copiar("antes de ligar"); clicar(a, 1); assert espera(lambda: menu(a)[3]["label"] == "Conectado ao outro PC"); assert espera(lambda: copia(a)[0].endswith("(esperando o outro PC)")), copia(a); ok("só um lado ligado: o menu diz que falta o outro PC")
    clicar(b, 1); assert espera(lambda: copia(a) == JUNTO == copia(b) and menu(b)[3]["label"] == "Conectado ao outro PC", 12), (menu(a), menu(b)); time.sleep(0.5); assert b.ver() != "antes de ligar"; ok("ligar nos dois: o copiar e colar se junta sozinho, sem mandar o que foi copiado antes")
    passou(a, b, "ida: orçamento, ação 😀"); passou(b, a, "volta: ok\n2ª linha"); passou_imagem(b, a, png(640, 360, 1)); passou_imagem(a, b, png(640, 360, 2)); passou(b, a, "texto depois do print"); ok("texto e print vão e voltam entre os dois botões de verdade")
    clicar(b, 4); assert espera(lambda: copia(b)[1] == 0 and copia(a)[0].endswith("(esperando o outro PC)")), (menu(a), menu(b)); antes = b.ver(); a.copiar("não era para ir"); time.sleep(0.8); assert b.ver() == antes and menu(b)[3]["label"] == "Conectado ao outro PC"; ok("desmarcar num PC só já para os dois sentidos, e o mouse segue")
    clicar(b, 4); assert espera(lambda: copia(a) == JUNTO == copia(b), 12); passou(b, a, "voltou")
    for p in (a, b): (p.d / "casa/cair").touch()
    assert espera(lambda: menu(a)[3]["label"] == "Esperando o outro PC" and menu(b)[3]["label"] == "Procurando o outro PC"); passou(a, b, "no meio da queda")
    for p in (a, b): (p.d / "casa/cair").unlink()
    assert espera(lambda: menu(a)[3]["label"] == "Conectado ao outro PC" == menu(b)[3]["label"]); passou(b, a, "depois da queda"); ok("o Deskflow caiu e voltou: o copiar e colar nem percebe")
    def ajudantes(): return [x for x in Path("/proc").iterdir() if x.name.isdigit() and (x / "cmdline").exists() and b"copiar_colar.py" in (x / "cmdline").read_bytes()]
    assert len(ajudantes()) == 2; a.botao.kill(); clicar(b, 1); assert espera(lambda: not ajudantes(), 5), "sobrou programa rodando"; ok("botão morto à força ou desligado: não sobra nada rodando")
    regs = "".join((p.d / "casa/.local/state/mouse-compartilhado/deskflow.log").read_text() for p in (a, b)); assert regs.count("copiar e colar: imagem enviada\n") == regs.count("copiar e colar: imagem recebida\n") == 2, regs; assert not any(x in regs for x in ("orçamento", "voltou\n", "não era", "PNG")); assert "Traceback" not in regs + "".join((p.d / "erros-botao").read_text() for p in (a, b)); ok("nada do que foi copiado aparece nos registros"); print("PASSOU tudo_junto")
finally:
    for p in vivos: p.poll() is None and p.kill()
