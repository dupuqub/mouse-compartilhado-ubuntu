"""Fotografa o menu do botao em quatro situacoes, com um Ubuntu sem tela. Quem abre a barra e a extensao foto@teste."""
import importlib.util, sys, time
from pathlib import Path
sys.dont_write_bytecode = True
import gi; gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
D = Path(sys.argv[1]); programa = Path(__file__).resolve().parents[2] / "mouse_compartilhado.py"
spec = importlib.util.spec_from_file_location("mc", programa); mc = importlib.util.module_from_spec(spec); spec.loader.exec_module(mc)
mc.processos = lambda nomes: []; mc.Copia._abrir = lambda self: None
con = Gio.bus_get_sync(Gio.BusType.SESSION, None); ctx = GLib.MainContext.default(); nomes = []
def por(s):
    fim = time.monotonic() + s
    while time.monotonic() < fim:
        while ctx.pending(): ctx.iteration(False)
        time.sleep(0.005)
def foto(nome, espera):
    por(0.5); r = {}
    def fim(c, res):
        try: r["v"] = c.call_finish(res).unpack()[0]
        except GLib.Error as e: r["v"] = "ERRO " + e.message
    con.call("teste.Foto", "/teste/Foto", "teste.Foto", "Foto", GLib.Variant("(sb)", (f"{D}/{nome}.png", True)), None, 0, 9000, None, fim)
    t = time.monotonic()
    while "v" not in r and time.monotonic() - t < 9: por(0.05)
    menu = r.get("v", "sem resposta"); assert espera in menu, (nome, menu); nomes.append(nome); print("  ok - " + nome + ": " + menu.partition(" :: ")[2], flush=True)
c = mc.Compartilhador(mc.Servidor(), None, con, mc.abrir_registro()); por(2.0)
c._mudar(mc.DESLIGADO); foto("desligado", "Ligar | Copiar e colar |")
c._mudar(mc.CONECTADO); foto("esperando", "(esperando o outro PC)")
c.copia.junto = True; c._mostrar(); foto("junto", "Desligar | Copiar e colar |")
c.copia.marcada = False; c._mostrar(); foto("desmarcado", "Conectado ao outro PC")
try: from PIL import Image
except ImportError: sys.exit(print("sem o python3-pil, as fotos ficam separadas") or 0)
quadro = Image.new("RGB", (850, 390), "white")
for i, nome in enumerate(nomes):
    im = Image.open(D / f"{nome}.png").convert("RGB"); quadro.paste(im.crop((im.width - 420, 0, im.width, 190)), ((i % 2) * 430, (i // 2) * 200))
quadro.save(D / "menu.png")
