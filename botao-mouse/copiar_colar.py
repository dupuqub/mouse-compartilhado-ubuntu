#!/usr/bin/python3 -I
"""Copiar e colar textos e imagens entre os dois PCs, para o botão do mouse compartilhado.

O botão abre este programa quando os dois PCs estão conectados e o fecha quando
desliga. Se ele falhar, o mouse e o teclado continuam funcionando.

O que passa: texto de até 1 MB e imagem de até 20 MB, como um print. Arquivo e o
que um gerenciador de senhas marca como senha ficam no PC onde foram copiados.
Nada do que passa é escrito em arquivo, e o registro só diz se foi texto ou imagem.

Segurança: a conversa usa TLS com as chaves do próprio Deskflow, e cada lado só
aceita a impressão digital que já foi confirmada nele. Quem escuta é o PC onde o
mouse está ligado, na porta 24801, só para endereços da rede local e só enquanto
o botão está conectado.

Uso: copiar_colar.py servidor --tls PASTA
     copiar_colar.py cliente --tls PASTA --endereco IP
"""

import argparse
import ctypes
import hashlib
import ipaddress
import os
import re
import signal
import struct
import sys
from collections import deque
from pathlib import Path

# No Wayland, o Ubuntu só mostra a área de transferência a quem está na frente da
# tela. Pelo XWayland, que ele mantém em sincronia, dá para acompanhar de fundo.
os.environ["GDK_BACKEND"] = "x11"
os.environ["NO_AT_BRIDGE"] = "1"

import gi  # noqa: E402

gi.require_version("Gdk", "3.0")
gi.require_version("GioUnix", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GioUnix, GLib, Gtk  # noqa: E402

PORTA = 24801
OLA, TEXTO, IMAGEM, VIVO, TCHAU = b"O", b"T", b"I", b"V", b"F"
SAUDACAO, VERSAO = b"mouse-compartilhado", 2  # a versão 1 da conversa só levava texto
CABECALHO = struct.Struct(">cI")
IDADE = struct.Struct(">I")  # vai antes do que foi copiado: há quantos ms isso aconteceu
LIMITE = {TEXTO: 1024 * 1024, IMAGEM: 20 * 1024 * 1024}  # bytes
MAIOR = {OLA: 100, VIVO: 0, TCHAU: 0} | {tipo: IDADE.size + limite for tipo, limite in LIMITE.items()}

SENHA = "x-kde-passwordManagerHint"
ARQUIVOS = {"text/uri-list", "x-special/gnome-copied-files", "application/vnd.portal.files"}
# Na ordem em que o GTK os oferece: há programas que pegam o primeiro que conhecem.
TEXTOS = ("UTF8_STRING", "COMPOUND_TEXT", "TEXT", "STRING", "text/plain;charset=utf-8", "text/plain")
PNG, HTML = "image/png", "text/html"
# Quando o programa que copiou fecha, o Ubuntu oferece de novo o texto (ou a imagem, se não
# havia texto) só num destes jeitos, sem dizer que era uma senha ou um arquivo. O terminal
# e o print copiam do mesmo jeito, e por isso o conteúdo também é comparado.
SOBRAS = ({"UTF8_STRING", "text/plain;charset=utf-8"}, {"STRING", "text/plain"}, {PNG})
QUALQUER = b"?"  # no lugar da marca, enquanto não se sabe qual é o texto
# Planilhas copiam texto e imagem juntos, e aí vale o texto. O navegador também faz isso
# em "Copiar imagem", mas ali o texto é só o endereço dela, e o HTML é a imagem e mais nada.
SO_IMAGEM = re.compile(rb"\s*(?:<meta[^>]*>\s*)*<img\b[^>]*>\s*", re.IGNORECASE)


def formato(nome):
    return Gdk.Atom.intern(nome, False)


def formatos_de(dados):
    """Os formatos em que algo foi copiado; nenhum, se não há nada copiado."""
    atomos = dados.get_targets()[1] if dados.get_length() > 0 else []
    return {atomo.name() for atomo in atomos} - {"TARGETS", "TIMESTAMP"}


def contar(texto):
    """O botão grava estas linhas no registro; aqui nunca entra o que foi copiado."""
    print(texto, flush=True)


def da_rede_local(endereco):
    ip = ipaddress.ip_address(endereco.partition("%")[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_private or ip.is_link_local or ip.is_loopback


class Chaves:
    """A chave deste PC e as impressões digitais que ele já aceitou no Deskflow."""

    def __init__(self, pasta, papel):
        self.minha = Gio.TlsCertificate.new_from_file(str(pasta / "deskflow.pem"))
        self.aceitas = pasta / ("trusted-clients" if papel == "servidor" else "trusted-servers")

    def confere(self, certificado):
        if certificado is None:
            return False
        digital = hashlib.sha256(bytes(certificado.get_property("certificate"))).hexdigest()
        try:
            linhas = self.aceitas.read_text(encoding="utf-8").splitlines()
        except OSError:
            return False
        return any(
            linha.strip().lower().rpartition("sha256:")[2].replace(":", "") == digital
            for linha in linhas if "sha256:" in linha.lower()
        )


class Copiado:
    """Algo copiado num dos PCs: um texto em UTF-8 ou uma imagem em PNG."""

    def __init__(self, tipo, corpo):
        self.tipo, self.corpo = tipo, corpo
        self.marca = hashlib.sha256(tipo + corpo).digest()  # para reconhecer o que já passou

    def inteiro(self):
        if self.tipo == IMAGEM:
            return self.corpo.startswith(b"\x89PNG\r\n\x1a\n")
        try:
            return bool(self.corpo.decode("utf-8"))
        except UnicodeDecodeError:
            return False


class Area:
    """A área de transferência deste PC."""

    def __init__(self, ao_copiar):
        self.ao_copiar = ao_copiar
        self.ultimo = None  # a marca do último que passou, para não devolver o que chegou
        self.retido = QUALQUER  # a marca do que está copiado aqui e não é para passar
        self.copiado_em = 0
        self.vez = 0
        self.area = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        self.area.connect("owner-change", self._mudou)
        # O que chega é entregue aos outros programas por esta janela, que nunca aparece. O GTK
        # só sabe pôr uma imagem depois de abri-la e refazê-la; daqui o PNG sai como chegou. E
        # texto e imagem saem da mesma janela: com duas, quem lesse na hora da troca de uma
        # para a outra ficava esperando para sempre.
        self.exposto, self.vitrine = None, Gtk.Invisible()
        self.vitrine.connect("selection-get", self._entregar)
        self.vitrine.connect("selection-clear-event", self._outro_copiou)
        self.area.request_contents(formato("TARGETS"), self._ja_tinha, None)

    def colocar(self, coisa):
        self.vez += 1  # o que estava sendo lido aqui já ficou velho
        self.ultimo, self.retido, self.exposto = coisa.marca, None, coisa
        Gtk.selection_clear_targets(self.vitrine, Gdk.SELECTION_CLIPBOARD)
        for nome in TEXTOS if coisa.tipo == TEXTO else (PNG,):
            Gtk.selection_add_target(self.vitrine, Gdk.SELECTION_CLIPBOARD, formato(nome), 0)
        Gtk.selection_owner_set(self.vitrine, Gdk.SELECTION_CLIPBOARD, Gdk.CURRENT_TIME)

    def _entregar(self, _vitrine, dados, _numero, _hora):
        if self.exposto and self.exposto.tipo == TEXTO:
            dados.set_text(self.exposto.corpo.decode("utf-8"), -1)
        elif self.exposto:
            dados.set(dados.get_target(), 8, self.exposto.corpo)

    def _outro_copiou(self, _vitrine, _evento):
        self.exposto = None
        return False

    def _ja_tinha(self, _area, dados, _nada):
        # O que foi copiado antes de este programa abrir também não é para passar.
        if not self.vez:
            self._reter(formatos_de(dados), (0, 0, None))

    def _mudou(self, area, evento):
        if evento.reason != Gdk.OwnerChange.NEW_OWNER:
            return
        self.vez += 1
        area.request_contents(formato("TARGETS"), self._formatos, (self.vez, GLib.get_monotonic_time()))

    def _formatos(self, area, dados, pedido):
        formatos = formatos_de(dados)
        if pedido[0] != self.vez or not formatos:
            return
        pedido += (self.retido if formatos in SOBRAS else None,)
        self.retido = None
        if SENHA in formatos or formatos & ARQUIVOS:
            contar("ignorado senha" if SENHA in formatos else "ignorado arquivo")
            self._reter(formatos, pedido)
        elif formatos.intersection(TEXTOS) and {PNG, HTML} <= formatos:
            area.request_contents(formato(HTML), self._html, pedido)
        elif formatos.intersection(TEXTOS):
            self._ler(TEXTO, self._passar, pedido)
        elif PNG in formatos:
            self._ler(IMAGEM, self._passar, pedido)

    def _html(self, _area, dados, pedido):
        if pedido[0] != self.vez:
            return
        if dados.get_length() > 0 and SO_IMAGEM.fullmatch(dados.get_data()):
            self._reter({"UTF8_STRING"}, pedido)  # o endereço da imagem
            self._ler(IMAGEM, self._passar, pedido)
        else:
            self._ler(TEXTO, self._passar, pedido)

    def _reter(self, formatos, pedido):
        """Guarda a marca do que não é para passar, para reconhecê-lo se ele voltar sem aviso."""
        self.retido = None
        if formatos.intersection(TEXTOS):
            self.retido = QUALQUER
            self._ler(TEXTO, self._marcar, pedido)
        elif PNG in formatos:
            self._ler(IMAGEM, self._marcar, pedido)

    def _marcar(self, tipo, corpo, _pedido):
        self.retido = Copiado(tipo, corpo).marca

    def _ler(self, tipo, depois, pedido):
        """Lê o que está copiado, e segue só se nada novo foi copiado nesse meio-tempo."""
        def texto(_area, veio, _nada):
            if veio is not None and pedido[0] == self.vez:
                depois(tipo, veio.encode("utf-8", "replace"), pedido)

        def imagem(_area, dados, _nada):
            if dados.get_length() > 0 and pedido[0] == self.vez:
                depois(tipo, dados.get_data(), pedido)

        if tipo == TEXTO:
            self.area.request_text(texto, None)
        else:
            self.area.request_contents(formato(PNG), imagem, None)

    def _passar(self, tipo, corpo, pedido):
        if len(corpo) > LIMITE[tipo]:
            contar("ignorado grande")
            return
        coisa, (_vez, quando, retido) = Copiado(tipo, corpo), pedido
        if retido == coisa.marca or (retido == QUALQUER and tipo == TEXTO):
            contar("ignorado o que ficou de um programa fechado")
        elif coisa.marca != self.ultimo and coisa.inteiro():
            self.ultimo, self.copiado_em = coisa.marca, quando
            self.ao_copiar(coisa)


class Conversa:
    """Uma ligação já criptografada com o outro PC."""

    PERGUNTA, SILENCIO = 5, 16  # segundos

    def __init__(self, tls, dono):
        self.tls, self.dono = tls, dono
        self.fim = Gio.Cancellable()
        self.fila, self.saindo, self.escrevendo = deque(), None, False
        self.versao, self.aberta, self.resto = 1, False, bytearray()
        self.ouvi = self.comecou = GLib.get_monotonic_time()
        self.relogio = GLib.timeout_add_seconds(self.PERGUNTA, self._vivo)
        self._mandar(OLA, SAUDACAO + b" %d" % VERSAO)
        self._ler()

    def enviar(self, coisa, copiado_em):
        self.fila.clear()  # se a rede engasgar, só o mais novo interessa
        self._mandar(coisa.tipo, coisa.corpo, copiado_em)

    def despedir(self):
        """Avisa que fechou de propósito, para o outro PC não guardar nada para depois."""
        try:
            self.tls.get_output_stream().write_all(CABECALHO.pack(TCHAU, 0), None)
        except GLib.Error:
            pass

    def fechar(self):
        if self.fim.is_cancelled():
            return
        self.fim.cancel()
        GLib.source_remove(self.relogio)
        self.tls.close_async(GLib.PRIORITY_DEFAULT, None, None)
        self.dono.caiu(self)

    def _vivo(self):
        if GLib.get_monotonic_time() - self.ouvi > self.SILENCIO * 1_000_000:
            self.relogio = GLib.timeout_add_seconds(3600, lambda: True)  # fechar() remove este
            self.fechar()
            return GLib.SOURCE_REMOVE
        if not self.fila and not self.saindo:
            self._mandar(VIVO)
        return GLib.SOURCE_CONTINUE

    def _mandar(self, tipo, corpo=b"", copiado_em=None):
        self.fila.append((tipo, corpo, copiado_em))
        self._escrever()

    def _escrever(self):
        if self.escrevendo or self.fim.is_cancelled():
            return
        if not self.saindo:
            if not self.fila:
                return
            tipo, corpo, copiado_em = self.fila.popleft()
            if copiado_em is not None:
                # A idade só é contada agora, porque ele pode ter esperado um print grande sair.
                idade = (GLib.get_monotonic_time() - copiado_em) // 1000
                corpo = IDADE.pack(min(idade, 0xFFFFFFFF)) + corpo
            self.saindo = GLib.Bytes.new(CABECALHO.pack(tipo, len(corpo)) + corpo)
        self.escrevendo = True
        self.tls.get_output_stream().write_bytes_async(
            self.saindo, GLib.PRIORITY_DEFAULT, self.fim, self._escreveu
        )

    def _escreveu(self, saida, resultado):
        try:
            foram = saida.write_bytes_finish(resultado)
        except GLib.Error:
            self.fechar()
            return
        falta = self.saindo.get_size() - foram
        self.saindo = GLib.Bytes.new_from_bytes(self.saindo, foram, falta) if falta else None
        self.escrevendo = False
        self._escrever()

    def _ler(self):
        self.tls.get_input_stream().read_bytes_async(65536, GLib.PRIORITY_DEFAULT, self.fim, self._leu)

    def _leu(self, entrada, resultado):
        try:
            pedaco = entrada.read_bytes_finish(resultado).get_data()
        except GLib.Error:
            pedaco = None
        if not pedaco:
            self.fechar()
            return
        self.ouvi = GLib.get_monotonic_time()
        if not self.resto:
            self.comecou = self.ouvi
        self.resto += pedaco
        while len(self.resto) >= CABECALHO.size:
            tipo, tamanho = CABECALHO.unpack_from(self.resto)
            certo = tamanho <= MAIOR.get(tipo, -1) and (tipo not in LIMITE or tamanho >= IDADE.size)
            if not certo or (tipo != OLA and not self.aberta):
                contar("erro o outro PC mandou algo que não entendi")
                self.fechar()
                return
            ate = CABECALHO.size + tamanho
            if len(self.resto) < ate:
                break
            corpo = bytes(self.resto[CABECALHO.size:ate])
            del self.resto[:ate]
            self._entender(tipo, corpo)
            self.comecou = self.ouvi
            if self.fim.is_cancelled():
                return
        self._ler()

    def _entender(self, tipo, corpo):
        if tipo == OLA and not self.aberta:
            numero = corpo.rpartition(b" ")[2]
            self.versao = int(numero) if numero.isdigit() else 1
            self.aberta = True
            self.dono.abriu(self)
        elif tipo == TCHAU:
            self.dono.despediu(self)
        elif tipo in LIMITE:
            coisa = Copiado(tipo, corpo[IDADE.size:])
            if coisa.inteiro():
                # Um print grande leva um tempo para chegar inteiro; isso também conta na idade.
                self.dono.chegou(coisa, IDADE.unpack_from(corpo)[0] + (self.ouvi - self.comecou) // 1000)
            else:
                contar("erro chegou algo estragado")


class Copiador:
    """Junta a área de transferência deste PC com a do outro."""

    APERTO = 8  # segundos para completar uma ligação nova
    GUARDA = 30  # segundos: se a ligação cair, o que foi copiado há menos tempo que isso vai na volta
    ESPERAS = [1, 2, 4, 8]

    def __init__(self, chaves):
        self.chaves, self.conversa, self.novas = chaves, None, set()
        self.guardado = None  # o último que foi copiado aqui, por GUARDA segundos
        self.despedida = False  # o outro PC fechou de propósito
        self.area = Area(self._copiei)

    def _idade(self):
        return (GLib.get_monotonic_time() - self.area.copiado_em) // 1000

    def _copiei(self, coisa):
        if self.despedida:
            return
        self.guardado = coisa
        GLib.timeout_add_seconds(self.GUARDA, self._esquecer, coisa.marca)
        if self.conversa:
            self._enviar(coisa)

    def _esquecer(self, marca):
        if self.guardado and self.guardado.marca == marca:
            self.guardado = None
        return GLib.SOURCE_REMOVE

    def _enviar(self, coisa):
        if coisa.tipo == IMAGEM and self.conversa.versao < 2:
            contar("ignorado imagem: o outro PC ainda só aceita texto")
            return
        self.conversa.enviar(coisa, self.area.copiado_em)
        contar("texto enviado" if coisa.tipo == TEXTO else "imagem enviada")

    def chegou(self, coisa, idade):
        # Se os dois copiaram quase juntos ou durante uma queda, vale o mais recente.
        if coisa.marca != self.area.ultimo and (not self.area.copiado_em or idade <= self._idade()):
            self.guardado = None
            self.area.colocar(coisa)
            contar("texto recebido" if coisa.tipo == TEXTO else "imagem recebida")

    def despediu(self, conversa):
        if conversa is self.conversa:
            self.despedida, self.guardado = True, None

    def apertar(self, tls, ao_falhar):
        """Faz o TLS e só segue se a impressão digital do outro lado for a confirmada."""
        limite = Gio.Cancellable()
        relogio = GLib.timeout_add_seconds(self.APERTO, lambda: limite.cancel() or True)
        tls.set_database(None)
        tls.connect("accept-certificate", lambda _tls, certificado, _erros: self.chaves.confere(certificado))

        def pronto(_tls, resultado):
            GLib.source_remove(relogio)
            try:
                tls.handshake_finish(resultado)
                conhecido = self.chaves.confere(tls.get_peer_certificate())
            except GLib.Error:
                conhecido = False
            if conhecido:
                self.novas.add(Conversa(tls, self))
            else:
                tls.close_async(GLib.PRIORITY_DEFAULT, None, None)
                ao_falhar()

        tls.handshake_async(GLib.PRIORITY_DEFAULT, limite, pronto)

    def abriu(self, conversa):
        self.novas.discard(conversa)
        self.despedida = False
        antiga, self.conversa = self.conversa, conversa
        if antiga:
            antiga.fechar()
        contar("conectado" if conversa.versao > 1 else "conectado (o outro PC ainda só aceita texto)")
        if self.guardado:
            self._enviar(self.guardado)

    def caiu(self, conversa):
        self.novas.discard(conversa)
        if conversa is self.conversa:
            self.conversa = None
            contar("desconectado")
        self.depois_de_cair()

    def depois_de_cair(self):
        pass


class Servidor(Copiador):
    MAXIMO = 4  # ligações ainda não confirmadas ao mesmo tempo

    def __init__(self, chaves, porta):
        super().__init__(chaves)
        self.apertando = 0
        self.servico = Gio.SocketService()
        self.servico.add_inet_port(porta, None)
        self.servico.connect("incoming", self._bateu)
        self.servico.start()
        contar("escutando")

    def _bateu(self, _servico, ligacao, _origem):
        de_onde = ligacao.get_remote_address().get_address().to_string()
        if not da_rede_local(de_onde) or self.apertando >= self.MAXIMO or len(self.novas) >= self.MAXIMO:
            ligacao.close_async(GLib.PRIORITY_DEFAULT, None, None)
            return True
        ligacao.get_socket().set_option(6, 1, 1)  # TCP_NODELAY
        tls = Gio.TlsServerConnection.new(ligacao, self.chaves.minha)
        tls.set_property("authentication-mode", Gio.TlsAuthenticationMode.REQUIRED)
        self.apertando += 1
        self.apertar(tls, lambda: contar("recusado"))
        GLib.timeout_add_seconds(self.APERTO, self._vagou)
        return True

    def _vagou(self):
        self.apertando -= 1
        return GLib.SOURCE_REMOVE


class Cliente(Copiador):
    def __init__(self, chaves, porta, endereco):
        super().__init__(chaves)
        self.endereco, self.porta, self.falhas = endereco, porta, 0
        self._chamar()

    def _chamar(self):
        limite = Gio.Cancellable()
        relogio = GLib.timeout_add_seconds(self.APERTO, lambda: limite.cancel() or True)

        def atendeu(cliente, resultado):
            GLib.source_remove(relogio)
            try:
                ligacao = cliente.connect_to_host_finish(resultado)
            except GLib.Error:
                self._de_novo()
                return
            ligacao.get_socket().set_option(6, 1, 1)  # TCP_NODELAY
            tls = Gio.TlsClientConnection.new(ligacao, None)
            tls.set_certificate(self.chaves.minha)
            self.apertar(tls, self._nao_e_ele)

        Gio.SocketClient().connect_to_host_async(self.endereco, self.porta, limite, atendeu)
        return GLib.SOURCE_REMOVE

    def _nao_e_ele(self):
        contar("recusado")
        self._de_novo()

    def abriu(self, conversa):
        self.falhas = 0
        super().abriu(conversa)

    def depois_de_cair(self):
        self._de_novo()

    def _de_novo(self):
        GLib.timeout_add_seconds(self.ESPERAS[min(self.falhas, len(self.ESPERAS) - 1)], self._chamar)
        self.falhas += 1


def main():
    opcoes = argparse.ArgumentParser(description="Copiar e colar textos e imagens entre os dois PCs")
    opcoes.add_argument("papel", choices=["servidor", "cliente"])
    opcoes.add_argument("--tls", type=Path, required=True, help="pasta com as chaves do Deskflow")
    opcoes.add_argument("--endereco", help="endereço do outro PC (só no cliente)")
    opcoes.add_argument("--porta", type=int, default=PORTA)
    escolha = opcoes.parse_args()
    if escolha.papel == "cliente" and not escolha.endereco:
        opcoes.error("falta --endereco")

    # Sem isto, a memória que uma imagem grande ocupou não volta para o PC depois.
    ctypes.CDLL(None).mallopt(-3, 1024 * 1024)  # M_MMAP_THRESHOLD: 1 MB

    if not Gtk.init_check([])[0]:
        contar("erro sem acesso à área de transferência (XWayland)")
        return 3
    try:
        chaves = Chaves(escolha.tls, escolha.papel)
        if escolha.papel == "servidor":
            dono = Servidor(chaves, escolha.porta)
        else:
            dono = Cliente(chaves, escolha.porta, escolha.endereco)
    except GLib.Error as erro:
        contar(f"erro {erro.message}")
        return 4

    laco = GLib.MainLoop()
    # O botão segura a outra ponta da entrada: se ele fechar, este programa fecha junto.
    entrada = GioUnix.InputStream.new(sys.stdin.fileno(), False)
    entrada.read_bytes_async(1, GLib.PRIORITY_DEFAULT, None, lambda *_: laco.quit())
    for sinal in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sinal, lambda *_: laco.quit())
    laco.run()
    if dono.conversa:
        dono.conversa.despedir()
    return 0


if __name__ == "__main__":
    sys.exit(main())
