"""Copiar e colar entre dois Ubuntus simulados. Uso: teste_copia.py texto|teclado|imagem|formatos|retido|lento|antigo|seguranca|quedas|fio"""
import hashlib, json, os, random, re, signal, socket, ssl, struct, subprocess, sys, threading, time, zlib
from pathlib import Path
from gi.repository import Gio, GLib
T = Path(os.environ["ENSAIO"]); assert not list(Path(f"/run/user/{os.getuid()}").iterdir()), "enxergou a sessao real"
AQUI = Path(__file__).resolve().parent; PROG = AQUI.parent / "copiar_colar.py"; PORTA = 24801; vivos = []
def ok(t): print(f"  ok - {t}")
def espera(f, s=6, passo=0.02):
    fim = time.monotonic() + s
    while time.monotonic() < fim:
        if (r := f()): return r
        time.sleep(passo)
    return f()
def chave(pasta, *extra):
    pasta.mkdir(parents=True, exist_ok=True)
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=Deskflow", "-keyout", pasta / "k", "-out", pasta / "c", *(extra or ("-days", "365"))], check=True, stderr=subprocess.DEVNULL)
    (pasta / "deskflow.pem").write_text((pasta / "k").read_text() + (pasta / "c").read_text())
    return subprocess.run(["openssl", "x509", "-in", pasta / "c", "-noout", "-fingerprint", "-sha256"], check=True, capture_output=True, text=True).stdout.split("=")[1].strip().replace(":", "").lower()
def marca(dados): return hashlib.sha256(dados).hexdigest()
def png(largura, altura, semente, ruido=False):
    """Um PNG de verdade. Com ruido ele nao comprime: fica com uns largura x altura x 3 bytes."""
    r = random.Random(semente); linhas = b"".join(b"\0" + (r.randbytes(largura * 3) if ruido else bytes([(semente * 40 + y) % 256, y % 256, 90]) * largura) for y in range(altura))
    def parte(nome, d): return struct.pack(">I", len(d)) + nome + d + struct.pack(">I", zlib.crc32(nome + d))
    return b"\x89PNG\r\n\x1a\n" + parte(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0)) + parte(b"IDAT", zlib.compress(linhas, 1)) + parte(b"IEND", b"")
class PC:
    def __init__(s, nome):
        s.nome, s.d, s.linhas, s.ajudante = nome, T / nome, [], None; s.d.mkdir()
        s.shell = subprocess.Popen(["dbus-run-session", f"--config-file={os.environ['BUSCONF']}", "--", "bash", AQUI / "pc_de_mentira.sh", s.d, f"pc-{nome}"]); vivos.append(s.shell)
    def pronto(s):
        def tentar():
            try: s.c = Gio.DBusConnection.new_for_address_sync((s.d / "bus").read_text().strip(), Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None); return s.js("Main.layoutManager._startingUp") is False
            except (OSError, GLib.Error): return False
        assert espera(tentar, 40, 0.25), "o Ubuntu simulado nao subiu"
        s.amb = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": str(s.d / "casa"), "XDG_RUNTIME_DIR": str(s.d / "run"), "DISPLAY": s.js("imports.gi.GLib.getenv('DISPLAY')"), "XAUTHORITY": s.js("imports.gi.GLib.getenv('XAUTHORITY')"), "WAYLAND_DISPLAY": f"pc-{s.nome}", "DBUS_SESSION_BUS_ADDRESS": (s.d / "bus").read_text().strip(), "GSETTINGS_BACKEND": "memory"}
        s.js("(() => { imports.gi.Meta; const C = imports.gi.Clutter; globalThis.tec = C.get_default_backend().get_default_seat().create_virtual_device(C.InputDeviceType.KEYBOARD_DEVICE); return 1 })()"); return s
    def js(s, codigo):
        r = s.c.call_sync("org.gnome.Shell", "/org/gnome/Shell", "org.gnome.Shell", "Eval", GLib.Variant("(s)", (codigo,)), None, 0, 30000, None).unpack(); assert r[0], r[1]; return json.loads(r[1]) if r[1] else None
    CB = "imports.gi.St.Clipboard.get_default()"; TP = "imports.gi.St.ClipboardType.CLIPBOARD"
    def copiar(s, t): s.js(f"(() => {{ {s.CB}.set_text({s.TP}, {json.dumps(t)}); return 1 }})()")
    def copiar_tipo(s, tipo, t): s.js(f"(() => {{ {s.CB}.set_content({s.TP}, {json.dumps(tipo)}, new imports.gi.GLib.Bytes(new TextEncoder().encode({json.dumps(t)}))); return 1 }})()")
    def ver(s): return s.js(f"new Promise(r => {s.CB}.get_text({s.TP}, (c, t) => r(t)))")
    def copiar_imagem(s, dados): (s.d / "imagem").write_bytes(dados); s.js(f"(() => {{ const G = imports.gi.GLib, [, d] = G.file_get_contents({json.dumps(str(s.d / 'imagem'))}); {s.CB}.set_content({s.TP}, 'image/png', new G.Bytes(d)); return 1 }})()")
    def ver_imagem(s): return s.js(f"new Promise(r => {s.CB}.get_content({s.TP}, 'image/png', (c, b) => {{ const G = imports.gi.GLib; r(b?.get_size() ? G.compute_checksum_for_bytes(G.ChecksumType.SHA256, b) : null) }}))")
    def tecla(s, letra): s.apertar("Control_L", letra)
    def apertar(s, *teclas):  # juntas, num teclado virtual
        s.js(f"(() => {{ const C = imports.gi.Clutter, t = globalThis.tec, k = [{', '.join('C.KEY_' + x for x in teclas)}]; let i = imports.gi.GLib.get_monotonic_time(); for (const x of k) t.notify_keyval(i++, x, C.KeyState.PRESSED); for (const x of k.reverse()) t.notify_keyval(i++, x, C.KeyState.RELEASED); return 1 }})()")
    def ligar(s, *args, tls=None):
        s.linhas = []; s.ajudante = p = subprocess.Popen(["python3", "-I", PROG, *args, "--tls", str(tls or s.d / "tls")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(s.d / "erros", "a"), text=True, env=s.amb); vivos.append(p); ls = s.linhas
        threading.Thread(target=lambda: [ls.append(l.strip()) for l in p.stdout], daemon=True).start(); return s
    def tem(s, l, seg=8): return espera(lambda: l in s.linhas, seg)
    def conta(s, inicio): return sum(l.startswith(inicio) for l in s.linhas)
def dois():
    a, b = PC("a"), PC("b"); fa, fb = chave(a.d / "tls"), chave(b.d / "tls"); a.pronto(); b.pronto()
    (a.d / "tls/trusted-clients").write_text(f"v2:sha256:{fb}\n"); (b.d / "tls/trusted-servers").write_text(f"v2:sha256:{fa}\n"); return a, b
def juntos(a, b):
    a.ligar("servidor"); assert a.tem("escutando"), (a.linhas, (a.d / "erros").read_text()[-600:])
    b.ligar("cliente", "--endereco", "127.0.0.1"); assert a.tem("conectado") and b.tem("conectado"), (a.linhas, b.linhas, (b.d / "erros").read_text()[-600:]); return a, b
class Fio:
    """O 'cabo' entre os dois, que da para arrancar no meio."""
    def __init__(s):
        s.ligado, s.pontas, s.por_segundo = True, [], 0; s.l = socket.create_server(("127.0.0.1", 24999)); threading.Thread(target=s.aceitar, daemon=True).start()
    def aceitar(s):
        while True:
            x, _ = s.l.accept()
            if not s.ligado: x.close(); continue
            y = socket.create_connection(("127.0.0.1", PORTA)); s.pontas += [x, y]
            for p, q in ((x, y), (y, x)): threading.Thread(target=s.levar, args=(p, q), daemon=True).start()
    def levar(s, p, q):
        try:
            while d := p.recv(16384): q.sendall(d); s.por_segundo and time.sleep(len(d) / s.por_segundo)
        except OSError: pass
        for z in (p, q): z.close()
    def arrancar(s):
        s.ligado = False
        for p in s.pontas:
            try: p.shutdown(socket.SHUT_RDWR)
            except OSError: pass
        s.pontas = []
def passou(de, para, t):  # copiar() usa os mesmos formatos do terminal do Ubuntu
    i = time.monotonic(); de.copiar(t); assert espera(lambda: para.ver() == t), (de.linhas[-3:], para.linhas[-3:], (para.ver() or "")[:80]); return (time.monotonic() - i) * 1000
def passou_imagem(de, para, dados, seg=10):
    i = time.monotonic(); de.copiar_imagem(dados); assert espera(lambda: para.ver_imagem() == marca(dados), seg), (de.linhas[-3:], para.linhas[-3:]); return (time.monotonic() - i) * 1000
def editores(a, b):
    js = []
    for p in (a, b): js.append(subprocess.Popen(["python3", "-I", AQUI / "janela.py", str(p.d)], env={**p.amb, "GDK_BACKEND": "wayland"}, stderr=subprocess.DEVNULL)); vivos.append(js[-1])
    for p in (a, b):
        assert espera(lambda: p.js("global.get_window_actors().length") > 0, 15, 0.1), "o editor nao abriu"
        foco(p)
def foco(p):  # o Ubuntu simulado abre na visao geral, e um pedido de foco feito cedo demais se perde: repete ate dar
    assert espera(lambda: p.js("(() => { const w = global.get_window_actors()[0]?.meta_window; if (!Main.overview.visible && w && global.display.focus_window === w) return true; Main.overview.hide(); if (w) Main.activateWindow(w); return false })()"), 25, 0.5), "o editor nao ganhou o foco"
def caso_teclado():
    a, b = juntos(*dois()); editores(a, b)
    def tela(p): return (p.d / "tela").read_text() if (p.d / "tela").exists() else None
    def por(p, t): (p.d / "escrito").unlink(missing_ok=True); (p.d / "escrever").write_text(t); assert espera(lambda: (p.d / "escrito").exists(), 15), "o editor nao abriu"; time.sleep(0.3)
    for de, para, t in ((a, b, "Do PC do mouse: ação, ç, ê, 😀\nsegunda linha"), (b, a, "Do outro PC: R$ 1.234,56 — ok"), (a, b, "de novo, texto curto")):
        por(para, ""); por(de, t)
        for vez in range(1, 5):  # logo que abre, o editor de teste pode ainda nao estar ouvindo o teclado
            de.tecla("a"); time.sleep(0.15); de.tecla("c")
            if espera(lambda: de.ver() == t, 2): break
        else: raise AssertionError(("o editor de teste nao copiou; o copiar e colar nem foi usado", de.ver()))
        if vez > 1: print(f"  (o editor de teste so copiou na tentativa {vez})")
        assert espera(lambda: para.ver() == t), ("copiou, mas nao chegou", de.linhas, para.linhas)
        para.tecla("v"); assert espera(lambda: tela(para) == t), ("nao colou", tela(para)); ok(f"Ctrl+C em '{de.nome}', Ctrl+V em '{para.nome}': {t.splitlines()[0]!r}")
def caso_texto():
    a, b = juntos(*dois()); passou(a, b, "aquecimento"); m = [passou(*((a, b) if i % 2 else (b, a)), f"texto {i} ção") for i in range(12)]; ok(f"12 cópias alternadas; do Ctrl+C até estar no outro PC: {sorted(m)[6]:.0f} ms, pior {max(m):.0f} ms")
    time.sleep(0.5); assert (a.conta("texto enviado") + b.conta("texto enviado"), a.conta("texto recebido") + b.conta("texto recebido")) == (13, 13), (a.linhas, b.linhas); ok("cada cópia passa uma vez só, sem ficar indo e voltando")
    passou(a, b, "x"); passou(b, a, "y"); passou(a, b, "x"); ok("copiar de novo um texto antigo funciona")
    for i in range(25): a.copiar(f"rajada {i}")
    assert espera(lambda: b.ver() == "rajada 24"), b.ver(); ok("25 cópias em rajada: vale a última")
    g = "linha com acentuação\n" * 44000; assert 950_000 < len(g.encode()) < 1048576; ms = passou(b, a, g); ok(f"texto de {len(g.encode())/1e6:.1f} MB passa ({ms:.0f} ms)")
    antes = b.ver(); a.copiar("z" * 1_100_000); assert a.tem("ignorado grande") and (time.sleep(0.6) or b.ver() == antes); ok("acima de 1 MB fica no PC de origem")
    for tipo, nome in (("x-special/gnome-copied-files", "ignorado arquivo"), ("text/uri-list", "ignorado arquivo"), ("x-kde-passwordManagerHint", "ignorado senha")): a.linhas.clear(); a.copiar_tipo(tipo, "copy\nfile:///x"); assert a.tem(nome), (tipo, a.linhas)
    a.copiar_tipo("image/png", "isto não é um PNG"); time.sleep(0.6); assert not a.conta("imagem") and b.ver() == antes, a.linhas; ok("arquivo, senha marcada e imagem estragada não passam")
    tudo = "\n".join(a.linhas + b.linhas); assert "rajada" not in tudo and not re.search(r"\d", tudo), tudo; ok("nem o que foi copiado nem o tamanho aparecem no registro")
    b.ajudante.stdin.close(); assert espera(lambda: b.ajudante.poll() is not None, 4) is not False and b.ajudante.returncode == 0; passou_antes = b.ver(); assert passou_antes == antes, passou_antes[:50]; ok("quando o botão fecha, ele fecha junto e o último texto continua colável")
def memoria(p): return int(next(l for l in Path(f"/proc/{p.ajudante.pid}/smaps_rollup").read_text().splitlines() if l.startswith("Private_Dirty")).split()[1]) // 1024
def caso_imagem():
    sys.path.insert(0, str(AQUI)); from janela import Gdk, pontos
    a, b = juntos(*dois()); editores(a, b); usava = [memoria(p) for p in (a, b)]
    for de, para in ((a, b), (b, a)):
        de.apertar("Print"); assert espera(lambda: de.js("Main.screenshotUI.visible"), 8, 0.1), "a tela de print nao abriu"; time.sleep(0.7); de.apertar("Return")
        assert espera(lambda: de.ver_imagem() and de.ver_imagem() != para.ver_imagem() or para.conta("imagem recebida"), 10, 0.05), "o print nao foi para a area de transferencia"; m = de.ver_imagem(); i = time.monotonic()
        assert espera(lambda: para.ver_imagem() == m, 10), (de.linhas, para.linhas); arquivo = espera(lambda: next((f for f in (de.d / "casa").rglob("*.png") if marca(f.read_bytes()) == m), None), 10, 0.1); assert arquivo, "o print colado nao e igual ao arquivo salvo"
        foco(para); para.tecla("v"); assert espera(lambda: (para.d / "colada").exists(), 8), "nao colou"; certo = pontos(Gdk.Texture.new_from_filename(str(arquivo))); assert (para.d / "colada").read_text() == certo, ((para.d / "colada").read_text(), certo)
        ok(f"Print Screen em '{de.nome}' e Ctrl+V em '{para.nome}': a mesma imagem, ponto a ponto ({certo.split()[0]}, {arquivo.stat().st_size} bytes)")
    time.sleep(0.5); assert [p.conta(l) for p in (a, b) for l in ("imagem enviada", "imagem recebida")] == [1] * 4, (a.linhas, b.linhas); ok("cada print passa uma vez só, sem ficar indo e voltando")
    m = [passou_imagem(*((a, b) if i % 2 else (b, a)), png(1920, 1080, i)) for i in range(8)]; ok(f"8 imagens alternadas de 1920 x 1080: {sorted(m)[4]:.0f} ms, pior {max(m):.0f} ms")
    for de, para, l, h in ((a, b, 1920, 1080), (b, a, 1920, 1080), (a, b, 2640, 2640), (b, a, 2640, 2640)): d = png(l, h, l + (de is a), True); ms = passou_imagem(de, para, d, 20); ok(f"imagem de {len(d) / 1e6:.1f} MB de '{de.nome}' para '{para.nome}': {ms:.0f} ms")
    antes = b.ver_imagem(); a.linhas.clear(); a.copiar_imagem(png(2660, 2640, 9, True)); assert a.tem("ignorado grande", 15) and (time.sleep(0.6) or b.ver_imagem() == antes), a.linhas; ok("acima de 20 MB fica no PC de origem")
    passou(b, a, "libera"); time.sleep(0.5); usa = [memoria(p) for p in (a, b)]; assert all(d - x < 15 for x, d in zip(usava, usa)), (usava, usa); ok(f"depois das imagens grandes, a memória volta: {max(usa)} MB, e eram {max(usava)} MB no começo")
    passou(a, b, "texto"); passou_imagem(b, a, png(300, 200, 1)); assert not a.ver(); passou(a, b, "outro"); assert not b.ver_imagem(); passou_imagem(a, b, png(300, 200, 1)); passou_imagem(b, a, png(300, 200, 2)); ok("texto e imagem alternados: vale sempre o último, nos dois sentidos")
    m = a.ver_imagem(); a.ajudante.stdin.close(); assert espera(lambda: a.ajudante.poll() is not None, 4) is not False and a.ajudante.returncode == 0; time.sleep(0.3); assert a.ver_imagem() == m; ok("quando o botão fecha, a última imagem que chegou continua colável")
    erros = [(p.d / "erros").read_text() for p in (a, b)]; assert not any("Traceback" in e for e in erros), erros
def oferecer(p, **f):
    for n, d in f.items(): (p.d / n).write_bytes(d)
    alvo = {"texto": ["UTF8_STRING", "text/plain;charset=utf-8", "text/plain"], "html": ["text/html"], "imagem": ["image/png"], "rtf": ["text/rtf"], "simples": ["text/plain"], "senha": ["x-kde-passwordManagerHint"], "arquivo": ["text/uri-list", "x-special/gnome-copied-files"]}
    o = subprocess.Popen(["python3", "-I", AQUI / "oferecer.py", *(f"{t}={p.d / n}" for n in f for t in alvo[n])], env=p.amb, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True); vivos.append(o); assert o.stdout.readline() == "copiei\n"; return o
def fechar(o): o.kill(); o.wait(); time.sleep(0.8)  # nesse meio-tempo o Ubuntu oferece de novo o texto que guardou
def caso_formatos():
    a, b = juntos(*dois()); link, f = b"https://exemplo.com.br/foto.png", png(200, 100, 5)
    o = oferecer(a, texto=link, html=b'<meta http-equiv="content-type" content="text/html; charset=utf-8"><img src="https://exemplo.com.br/foto.png" alt="uma foto">', imagem=f); assert espera(lambda: b.ver_imagem() == marca(f)) and not b.ver(), (a.linhas, b.linhas); ok("'Copiar imagem' do navegador: passa a imagem, e não o endereço dela")
    fechar(o); assert a.ver() == link.decode() and b.ver_imagem() == marca(f) and a.conta("imagem enviada") == 1 and not a.conta("texto enviado"), (a.linhas, b.linhas); ok("o navegador fechou, e o Ubuntu guardou só o endereço: no outro PC a imagem continua")
    f = png(200, 100, 7); o = oferecer(a, imagem=f); assert espera(lambda: b.ver_imagem() == marca(f)); fechar(o); assert a.ver_imagem() == b.ver_imagem() == marca(f) and a.conta("imagem enviada") == 2, (a.linhas, b.linhas); ok("um programa que só copia a imagem fechou: ela continua colável nos dois, sem ser mandada de novo")
    o = oferecer(b, texto=link, html=b"<table><tr><td>https://exemplo.com.br/foto.png</td></tr></table>", rtf=b"{\\rtf1}", imagem=png(200, 100, 6)); assert espera(lambda: a.ver() == link.decode()), (a.linhas, b.linhas); assert not a.ver_imagem(); ok("célula de planilha, que copia texto e imagem juntos: passa o texto"); fechar(o)
    o = oferecer(a, texto="ação\r\nsegunda linha".encode()); assert espera(lambda: b.ver() == "ação\nsegunda linha"), b.ver(); n = a.conta("texto enviado"); fechar(o); assert a.conta("texto enviado") == n, a.linhas; ok("texto de um programa antigo (XWayland) passa, e não vai de novo quando ele fecha")
    b.js(f"(() => {{ const n = globalThis.n = {{ini: 0, fim: 0, segue: true}}; imports.gi.GLib.timeout_add(0, 1, () => {{ if (n.ini - n.fim < 40) {{ n.ini += 2; {b.CB}.get_text({b.TP}, () => n.fim++); {b.CB}.get_content({b.TP}, 'image/png', () => n.fim++) }} return n.segue }}); return 1 }})()")
    fim, k, fotos = time.monotonic() + 5, 0, [png(300, 200, s) for s in range(20)]
    while time.monotonic() < fim: k += 1; a.copiar(f"texto {k}") if k % 2 else a.copiar_imagem(fotos[k // 2 % 20]); time.sleep(0.01)
    b.js("(() => { globalThis.n.segue = false; return 1 })()"); assert espera(lambda: b.js("globalThis.n.ini === globalThis.n.fim"), 5, 0.1), b.js("globalThis.n"); ok(f"{k} trocas seguidas entre texto e imagem, com alguém lendo o tempo todo: toda leitura tem resposta")
def caso_retido():  # o que não é para passar: nem ao copiar, nem quando o programa que copiou fecha e o Ubuntu oferece o texto de novo
    a, b = dois(); f = png(200, 100, 8); oa, ob = oferecer(a, texto=b"copiado antes de ligar"), oferecer(b, imagem=f); juntos(a, b); time.sleep(0.5); fechar(oa); fechar(ob)
    assert a.ver() == "copiado antes de ligar" and b.ver_imagem() == marca(f) and not any(p.conta(x + " enviad") for p in (a, b) for x in ("texto", "imagem")), (a.linhas, b.linhas); passou(a, b, "copiado depois"); passou_imagem(b, a, png(200, 100, 9)); ok("o que já estava copiado antes de ligar fica onde está, texto ou imagem")
    casos = (("senha marcada", "ignorado senha", dict(texto="minha-sênha".encode(), senha=b"secret")), ("arquivo", "ignorado arquivo", dict(texto=b"/home/eu/a.png\n/home/eu/b.png", arquivo=b"file:///home/eu/a.png\r\nfile:///home/eu/b.png")), ("senha num formato antigo", "ignorado senha", dict(simples="minha-sênha".encode(), senha=b"secret")))
    for nome, aviso, f in casos:
        for p, q in ((a, b), (b, a)):
            passou(p, q, "antes"); p.linhas.clear(); q.linhas.clear(); o = oferecer(p, **f); assert p.tem(aviso), p.linhas; time.sleep(0.4); assert q.ver() == "antes", ("VAZOU", nome, q.ver())
            fechar(o); assert p.ver() and p.ver() != "antes", "o Ubuntu nao guardou o texto"; assert p.tem("ignorado o que ficou de um programa fechado") and q.ver() == "antes", ("VAZOU", nome, p.linhas, q.ver()); passou(p, q, "depois")
            if "texto" in f: o = oferecer(p, **f); time.sleep(0.3); passou(p, q, "do terminal, com o outro programa ainda aberto"); fechar(o); assert q.ver() == "do terminal, com o outro programa ainda aberto"
        ok(f"{nome} não passa, nem quando o programa que copiou fecha; o que é copiado depois passa")
    o = oferecer(a, texto=b"", senha=b"secret"); time.sleep(0.4); assert b.ver() == "depois", b.ver(); passou(a, b, "do terminal"); ok("o gerenciador apagou a senha com um texto vazio: nada passa, e a cópia seguinte passa")
class Espiao:
    """Fala com o programa pelo fio, com a chave certa, como a versao antiga fazia."""
    def __init__(s, b, ola):
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE; c.load_cert_chain(b.d / "tls/deskflow.pem"); s.s = c.wrap_socket(socket.create_connection(("127.0.0.1", PORTA), 4)); s.s.settimeout(3); s.chegou = []; s.mandar(b"O", ola); threading.Thread(target=s.ler, daemon=True).start()
    def mandar(s, tipo, corpo=b""): s.s.sendall(tipo + len(corpo).to_bytes(4, "big") + corpo)
    def ler(s):
        r = b""
        while True:
            try: d = s.s.recv(65536)
            except TimeoutError: continue
            except OSError: return
            if not d: return
            r += d
            while len(r) >= 5 and len(r) >= 5 + (n := int.from_bytes(r[1:5], "big")): s.chegou.append((r[:1], r[5:5 + n])); r = r[5 + n:]
def caso_antigo():
    a, b = dois(); a.ligar("servidor"); assert a.tem("escutando"); e = Espiao(b, b"mouse-compartilhado 1"); assert a.tem("conectado (o outro PC ainda só aceita texto)"), a.linhas
    a.copiar_imagem(png(200, 100, 1)); assert a.tem("ignorado imagem: o outro PC ainda só aceita texto"), a.linhas; a.copiar("texto novo"); assert espera(lambda: (b"T", b"texto novo") in [(t, c[4:]) for t, c in e.chegou]), e.chegou; assert {t for t, _ in e.chegou} <= {b"O", b"T", b"V"}, e.chegou; ok("outro PC na versão antiga: o texto passa e a imagem nem é mandada")
    e.mandar(b"T", b"\0\0\0\0" + b"do antigo"); assert espera(lambda: a.ver() == "do antigo"), a.linhas; assert not a.conta("desconectado"); ok("o que vem da versão antiga chega, sem derrubar a conversa")
    a.linhas.clear(); e.mandar(b"I", b"\0\0\0\0nao sou um PNG"); assert a.tem("erro chegou algo estragado") and not a.conta("desconectado") and a.ver() == "do antigo", a.linhas; ok("imagem estragada é jogada fora, e a conversa segue")
def caso_lento():
    global PROG
    t = PROG.read_text(); assert t.count("PERGUNTA, SILENCIO = 5, 16") == 1; PROG = T / "copiar_colar.py"; PROG.write_text(t.replace("PERGUNTA, SILENCIO = 5, 16", "PERGUNTA, SILENCIO = 1, 3"))  # 3 s sem ouvir o outro ja derruba
    a, b = dois(); f = Fio(); a.ligar("servidor"); assert a.tem("escutando"); b.ligar("cliente", "--endereco", "127.0.0.1", "--porta", "24999"); assert a.tem("conectado") and b.tem("conectado"); f.por_segundo = 1_000_000
    d = png(1500, 1500, 1, True); ms = passou_imagem(a, b, d, 20); assert ms > 5000 and not a.conta("desconectado") + b.conta("desconectado"), (ms, a.linhas, b.linhas); ok(f"rede lenta: imagem de {len(d) / 1e6:.1f} MB leva {ms / 1000:.0f} s e chega, sem cair por silêncio")
    a.copiar_imagem(png(1200, 1200, 2, True)); assert espera(lambda: a.conta("imagem enviada") == 2); time.sleep(1); b.copiar("copiado depois"); assert espera(lambda: a.ver() == "copiado depois"), a.linhas; time.sleep(5); assert (a.ver(), b.ver(), b.conta("imagem recebida")) == ("copiado depois", "copiado depois", 1), (a.linhas, b.linhas); ok("copiei no outro PC enquanto um print ainda chegava: vale o mais recente, igual nos dois")
    a.linhas.clear(); b.linhas.clear(); d = png(1200, 1200, 3, True); a.copiar_imagem(d); assert a.tem("imagem enviada"); time.sleep(1.5); f.arrancar(); assert a.tem("desconectado") and b.tem("desconectado") and not b.conta("imagem recebida"), (a.linhas, b.linhas); f.por_segundo = 0; f.ligado = True; assert espera(lambda: b.ver_imagem() == marca(d), 14), (a.linhas, b.linhas); ok("a rede caiu no meio do print: ele vai de novo quando ela volta")
def caso_seguranca():
    a, b = dois(); fx = chave(T / "x"); juntos(a, b); passou(a, b, "certo"); (T / "x/trusted-servers").write_text((b.d / "tls/trusted-servers").read_text())
    def bater(ctx, manda=b""):
        try:
            with ctx.wrap_socket(socket.create_connection(("127.0.0.1", PORTA), 4)) as s: s.settimeout(4); s.sendall(manda or b"O" + (21).to_bytes(4, "big") + b"mouse-compartilhado 1"); d = s.recv(100); return d
        except (OSError, ssl.SSLError) as e: return type(e).__name__
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE; r = bater(c); assert not isinstance(r, bytes) or r == b"", r; ok(f"sem chave nenhuma: recusado ({r!r})")
    c.load_cert_chain(T / "x/deskflow.pem"); r = bater(c); assert not isinstance(r, bytes) or r == b"", r; assert a.conta("recusado") >= 2, a.linhas; ok(f"com chave desconhecida: recusado ({r!r})")
    with socket.create_connection(("127.0.0.1", PORTA), 4) as s:
        s.sendall(b"GET / HTTP/1.0\r\n\r\n"); s.settimeout(10)
        try: r = s.recv(200)
        except ConnectionResetError: r = b""
        assert b"certo" not in r
    presas = [socket.create_connection(("127.0.0.1", PORTA), 4) for _ in range(12)]; passou(b, a, "segue normal"); ok("quem conecta sem se apresentar não atrapalha a conversa"); [p.close() for p in presas]
    c2 = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c2.check_hostname = False; c2.verify_mode = ssl.CERT_NONE; c2.load_cert_chain(b.d / "tls/deskflow.pem")
    def entrar():  # as que ficaram presas ocupam as vagas por 8 a 9 segundos
        try: return c2.wrap_socket(socket.create_connection(("127.0.0.1", PORTA), 4))
        except OSError: return None
    s = espera(entrar, 15, 0.5); assert s, "as vagas não voltaram"
    with s: s.settimeout(5); s.sendall(b"T" + (0xFFFFFFFF).to_bytes(4, "big")); assert espera(lambda: any(l.startswith("erro") for l in a.linhas)), a.linhas
    assert a.ajudante.poll() is None; passou(a, b, "sigo de pé"); a.linhas.clear(); e = Espiao(b, b"mouse-compartilhado 2"); assert a.tem("conectado"); e.s.sendall(b"I" + (20 * 1024 * 1024 + 5).to_bytes(4, "big")); assert espera(lambda: any(l.startswith("erro") for l in a.linhas)), a.linhas; assert b.tem("conectado") and espera(lambda: a.conta("conectado") == 2, 20), (a.linhas, b.linhas); passou(b, a, "ainda de pé"); ok("pedido absurdo ou imagem grande demais é cortado, e o resto continua")
    b.ajudante.terminate(); a.ajudante.terminate(); a.ajudante.wait(5); b.ajudante.wait(5); a.ligar("servidor", tls=T / "x"); (T / "x/trusted-clients").write_text((a.d / "tls/trusted-clients").read_text()); assert a.tem("escutando"); b.ligar("cliente", "--endereco", "127.0.0.1"); assert b.tem("recusado") and "conectado" not in b.linhas; b.copiar("segredo"); time.sleep(0.8); assert b.conta("texto enviado") == 0 and a.ver() != "segredo"; ok("um PC se passando pelo do mouse: o outro recusa e não manda nada")
    b.ajudante.terminate(); a.ajudante.terminate(); b.ajudante.wait(5); a.ajudante.wait(5); fv = chave(b.d / "tls", "-not_before", "20240101000000Z", "-not_after", "20250101000000Z"); (a.d / "tls/trusted-clients").write_text(f"v2:sha256:{fv}\n"); juntos(a, b); passou(a, b, "vencida mas confirmada"); ok("chave vencida (o Deskflow cria com 1 ano) segue valendo se for a confirmada")
def caso_fio():
    a, b = dois(); f = Fio(); a.ligar("servidor"); assert a.tem("escutando"); b.ligar("cliente", "--endereco", "127.0.0.1", "--porta", "24999"); assert a.tem("conectado") and b.tem("conectado"); passou(a, b, "antes")
    def cair(): a.linhas.clear(); b.linhas.clear(); f.arrancar(); assert a.tem("desconectado") and b.tem("desconectado"), (a.linhas, b.linhas)
    def voltar(): a.linhas.clear(); b.linhas.clear(); f.ligado = True; assert a.tem("conectado", 14) and b.tem("conectado", 14)
    cair(); a.copiar("só em casa"); time.sleep(0.4); voltar(); assert espera(lambda: b.ver() == "só em casa"), b.linhas; ok("a rede caiu, copiei num PC: chega quando a rede volta")
    cair(); a.copiar("mais velho"); time.sleep(0.6); b.copiar("mais novo"); time.sleep(0.4); voltar(); assert espera(lambda: a.ver() == "mais novo"); time.sleep(0.6); assert (a.ver(), b.ver()) == ("mais novo", "mais novo"), (a.ver(), b.ver()); ok("copiei nos dois durante a queda: vale o mais recente, igual nos dois")
    passou(a, b, "x1"); passou(b, a, "x2"); ok("depois disso segue normal")
def caso_quedas():
    a, b = juntos(*dois()); passou(a, b, "um"); a.ajudante.kill(); assert b.tem("desconectado"), b.linhas; b.linhas.clear(); a.ajudante.wait(); b.copiar("copiado durante a queda"); a.ligar("servidor"); assert b.tem("conectado", 14), b.linhas; assert espera(lambda: a.ver() == "copiado durante a queda"), (a.linhas, b.linhas); passou(b, a, "dois"); ok("o outro lado caiu e voltou: reconecta sozinho e entrega o que foi copiado no meio")
    b.linhas.clear(); i = time.monotonic(); a.ajudante.send_signal(signal.SIGSTOP); assert b.tem("desconectado", 25), b.linhas; s = time.monotonic() - i; a.ajudante.send_signal(signal.SIGCONT); assert b.tem("conectado", 20); time.sleep(0.5); passou(a, b, "três"); passou(b, a, "quatro"); ok(f"outro lado travado: percebe em {s:.0f} s e volta sozinho")
    b.ajudante.kill(); b.ajudante.wait(); a.linhas.clear(); b.ligar("cliente", "--endereco", "127.0.0.1"); assert b.tem("conectado", 12); passou(a, b, "cinco"); ok("reabrir só um dos lados funciona")
    a2 = subprocess.run(["python3", "-I", PROG, "servidor", "--tls", str(a.d / "tls")], env=a.amb, stdin=subprocess.PIPE, capture_output=True, text=True, timeout=15); assert a2.returncode == 4 and a2.stdout.startswith("erro"), a2; ok("porta ocupada: avisa e sai")
    s = subprocess.run(["python3", "-I", PROG, "servidor", "--tls", str(a.d / "tls")], env={**a.amb, "DISPLAY": ":77"}, stdin=subprocess.PIPE, capture_output=True, text=True, timeout=15); assert s.returncode == 3, s; ok("sem XWayland: avisa e sai")
try:
    globals()["caso_" + sys.argv[1]](); print("PASSOU", sys.argv[1])
finally:
    for p in vivos: p.poll() is None and p.kill()
