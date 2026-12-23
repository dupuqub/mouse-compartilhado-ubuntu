"""Roda o instalador numa casa de mentira, com sudo, systemctl, flatpak, gdbus e pkill de mentira.

Uso: teste_instalador.py PASTA INSTALADOR servidor|cliente deb|flatpak
"""
import os
import pty
import select
import shutil
import sys
import time
from pathlib import Path

tmp, instalador, papel, jeito = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
fonte = Path(__file__).resolve().parent.parent
casa, bin_, raiz = tmp / "casa", tmp / "bin", tmp / "raiz"
for pasta in (casa, bin_, raiz):
    pasta.mkdir(parents=True)


def script(nome, texto, pasta=bin_):
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / nome).write_text("#!/bin/bash\n" + texto + "\n")
    (pasta / nome).chmod(0o755)


ACAO = raiz / "etc/polkit-1/actions/local.mouse-compartilhado.policy"
VERSAO = 'case "$*" in *--version*) echo "deskflow-core v$(cat %s/versao), protocol v1.8";; esac' % tmp
script("sudo", f'echo "sudo $*" >> {tmp}/chamadas\n[ -e {tmp}/negar ] && exit 1\nexec "$@"')
script("systemctl", f'echo "systemctl $*" >> {tmp}/chamadas\n[ "$1" = reload ] && touch {tmp}/relido\nexit 0')
script("pkill", f'echo "pkill $*" >> {tmp}/chamadas')
script("gnome-extensions", "echo ubuntu-appindicators@ubuntu.com; sleep 0.3; echo outra@exemplo")
script("pkaction", f"[ -e {tmp}/relido ] && [ -e {ACAO} ]")
script("gdbus", f'echo "gdbus $*" >> {tmp}/chamadas\ncat {tmp}/avahi')
(tmp / "versao").write_text("1.27.0")

if jeito == "deb":
    script("deskflow-core", VERSAO, raiz / "usr/bin")
    script("flatpak", "exit 1")
    ajustes, estado = casa / ".config/Deskflow", casa / ".local/state/Deskflow.state"
else:
    script("flatpak", VERSAO + "\nexit 0")
    app = casa / ".var/app/org.deskflow.deskflow"
    ajustes, estado = app / "config/Deskflow", app / ".local/state/Deskflow.state"
OPCOES = " --flatpak" if jeito == "flatpak" else ""
PROGRAMA = casa / ".local/share/mouse-compartilhado"
UNIDADE = casa / ".config/systemd/user/app-org.deskflow.deskflow@mouse.service"
ICONES = [f"icones/mouse-compartilhado-{n}-symbolic.svg" for n in ("desligado", "espera", "ligado")]
PARES = [(PROGRAMA / n, fonte / n) for n in ("mouse_compartilhado.py", "copiar_colar.py", *ICONES)]
PARES.append((ACAO, fonte / "local.mouse-compartilhado.policy"))


def rodar(*args, enters=1, negar=False, sessao="wayland"):
    """Roda o instalador num terminal de verdade e devolve (código, o que apareceu, o que ele chamou)."""
    (tmp / "negar").touch() if negar else (tmp / "negar").unlink(missing_ok=True)
    (tmp / "chamadas").write_text("")
    texto = instalador.read_text()
    for velho, novo in (("ACOES='", f"ACOES='{raiz}"), ("PACOTE='", f"PACOTE='{raiz}")):
        assert texto.count(velho) == 1
        texto = texto.replace(velho, novo)
    alvo = tmp / instalador.name
    alvo.write_text(texto)
    pid, fd = pty.fork()
    if pid == 0:
        os.environ.update(HOME=str(casa), PATH=f"{bin_}:/usr/bin:/bin", LANG="C.UTF-8", XDG_SESSION_TYPE=sessao)
        os.execv("/bin/bash", ["bash", str(alvo), *args])
    saida, fim = b"", time.monotonic() + 25
    while time.monotonic() < fim:
        if select.select([fd], [], [], 0.1)[0]:
            try:
                pedaco = os.read(fd, 4096)
            except OSError:
                break
            if not pedaco:
                break
            saida += pedaco
            if b"Enter" in pedaco and enters:
                enters -= 1
                os.write(fd, b"\n")
    codigo = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    return codigo, saida.decode(), (tmp / "chamadas").read_text()


def ok(texto):
    print(f"  ok [{papel}, {jeito}] {texto}")


def recusa(trecho, *args, **opcoes):
    """O instalador tem que parar com esse motivo, sem ter mexido em nada."""
    codigo, saida, chamadas = rodar(*args, **opcoes)
    assert codigo == 1 and trecho in saida, (codigo, saida)
    assert not PROGRAMA.exists() and not UNIDADE.exists() and not ACAO.exists(), saida
    assert "pkill" not in chamadas and "systemctl" not in chamadas, chamadas


def executa():
    """As opções com que o botão vai abrir."""
    linha = next(x for x in UNIDADE.read_text().splitlines() if x.startswith("ExecStart="))
    return linha.partition("mouse_compartilhado.py ")[2]


MODO = {"servidor": 2, "cliente": 1}[papel]
ACEITOS = {"servidor": "trusted-clients", "cliente": "trusted-servers"}[papel]
CONF = f"[client]\nremoteHost=192.168.0.10\n\n[core]\ncomputerName=pc\ncoreMode={MODO}\n\n[security]\ntlsEnabled=true\n"
(tmp / "avahi").write_text("(2, 0, 0, '192.168.0.10', 'pc-do-mouse.local', uint32 4)\n")

recusa("ainda não foi instalado e aberto")
ajustes.mkdir(parents=True)
(ajustes / "Deskflow.conf").write_text("[gui]\nlogExpanded=true\n")
recusa("ainda não sabe se o mouse está neste ou no outro")
(ajustes / "Deskflow.conf").write_text(CONF)
recusa("ainda não se conectaram pelo Deskflow")
(ajustes / "tls").mkdir()
(ajustes / "tls/deskflow.pem").write_text("chave\n")
recusa("ainda não se conectaram pelo Deskflow")
(ajustes / "tls" / ACEITOS).write_text("v2:sha256:00\n")
ok("sem o Deskflow pronto, diz o que falta e não mexe em nada")
for ajuste in ("tlsEnabled", "checkPeerFingerprints"):
    (ajustes / "Deskflow.conf").write_text(CONF.replace("tlsEnabled=true", f"{ajuste}=false"))
    recusa("a criptografia ou a confirmação dos códigos está desligada")
(ajustes / "Deskflow.conf").write_text(CONF)
recusa("sessão Wayland", sessao="x11")
recusa("ou nada", "qualquer-coisa")
recusa("senha não foi aceita", negar=True)
ok("sem criptografia, fora do Wayland ou com a senha recusada, não mexe em nada")
estado.parent.mkdir(parents=True, exist_ok=True)
estado.write_text("[client]\nxdpRestoreToken=velho\n")

codigo, saida, chamadas = rodar()
assert codigo == 0 and "Pronto." in saida and "Aviso" not in saida, (codigo, saida)
for gravado, original in PARES:
    assert gravado.read_bytes() == original.read_bytes(), gravado
ok("arquivos gravados idênticos aos originais")
ESPERADO = papel + OPCOES + (" --endereco pc-do-mouse.local" if papel == "cliente" else "")
assert executa() == ESPERADO, executa()
ok("descobre sozinho qual é este PC e abre no login com as opções certas")
if papel == "cliente":
    assert "usa o mouse e o teclado de pc-do-mouse.local" in saida, saida
    assert "192.168.0.10 0" in chamadas, chamadas
    texto = estado.read_text()
    assert "xdpRestoreToken" not in texto and "xdpClipboardRetried=true" in texto and chamadas.count("pkill") == 2
    ok("acha o nome do PC do mouse pelo endereço e apaga a permissão antiga")
else:
    assert "Este é o PC do mouse" in saida and "velho" in estado.read_text() and "pkill" not in chamadas, saida
    ok("não fecha o Deskflow nem mexe na permissão")
assert chamadas.count("sudo") == 2 and "sudo systemctl reload polkit.service" in chamadas, chamadas
ok("pasta nova: manda o Ubuntu reler o pedido de senha")

# Um PC que já tem uma versão antiga, com as opções de antes.
estado.write_text("[client]\nxdpRestoreToken=guardada\n")
(PROGRAMA / "mouse_compartilhado.py").write_text("versão antiga")
(PROGRAMA / "copiar_colar.py").unlink()
UNIDADE.write_text(UNIDADE.read_text().replace(ESPERADO, f"{papel} --borda direita"))
codigo, saida, chamadas = rodar(enters=0)
assert codigo == 0 and "atualizado" in saida and all(a.read_bytes() == o.read_bytes() for a, o in PARES), saida
assert executa() == ESPERADO and "sudo" not in chamadas and "pkill" not in chamadas, chamadas
assert "guardada" in estado.read_text()
ok("atualizar troca tudo sem pedir senha e sem perder a permissão guardada")
(tmp / "relido").unlink()
codigo, saida, chamadas = rodar()
assert codigo == 0 and "Falta só o Ubuntu reler" in saida and "guardada" in estado.read_text(), (codigo, saida)
ok("instalação que parou no meio: termina sem refazer o resto")

codigo, saida, _ = rodar({"servidor": "cliente", "cliente": "servidor"}[papel], enters=0)
assert codigo == 1 and "ainda não se conectaram" in saida and executa() == ESPERADO, saida
ok("dizer o papel errado não estraga o que estava instalado")
if papel == "cliente":
    for nome, esperado in (("fulano", "fulano.local"), ("fulano.casa", "fulano.casa")):
        codigo, saida, chamadas = rodar("cliente", nome, enters=0)
        assert codigo == 0 and executa() == f"cliente{OPCOES} --endereco {esperado}" and "gdbus" not in chamadas, saida
    for ruim in ("a b", "x;reboot", "$(id)", "-x", "a%b"):
        codigo, saida, _ = rodar("cliente", ruim, enters=0)
        assert codigo == 1 and "letras que não podem" in saida and "fulano.casa" in executa(), saida
    (tmp / "avahi").write_text("Error: não achei\n")
    codigo, saida, _ = rodar(enters=0)
    assert codigo == 0 and "não descobri o nome" in saida and executa() == "cliente" + OPCOES, saida
    (ajustes / "Deskflow.conf").write_text(CONF.replace("192.168.0.10", "pc-do-mouse"))
    codigo, saida, _ = rodar(enters=0)
    assert codigo == 0 and executa() == ESPERADO, saida
    ok("aceita o nome do PC do mouse dito por você, recusa nome estranho e avisa se não achar")
(tmp / "versao").write_text("1.26.0")
codigo, saida, _ = rodar(enters=0)
assert codigo == 0 and "o deste PC é o 1.26.0" in saida, saida
ok("avisa quando o Deskflow é de outra versão")

codigo, saida, _ = rodar("remover")
assert codigo == 0 and not PROGRAMA.exists() and not UNIDADE.exists() and not ACAO.exists(), saida
assert (ajustes / "Deskflow.conf").exists()
ok("remover tira tudo o que ele pôs e deixa o Deskflow")
shutil.rmtree(tmp / "raiz")
