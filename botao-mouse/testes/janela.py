"""Um editor de verdade (GTK 4, Wayland) para o Ctrl+C e o Ctrl+V dos testes. Imagem colada vira D/colada, com o tamanho e a conta dos pontos."""
import hashlib, os, sys
import gi
gi.require_version("Gdk", "4.0"); gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gtk
def pontos(imagem):
    d = Gdk.TextureDownloader.new(imagem); d.set_format(Gdk.MemoryFormat.R8G8B8A8); return f"{imagem.get_width()}x{imagem.get_height()} {hashlib.sha256(d.download_bytes()[0].get_data()).hexdigest()}"
def abrir(app, D):
    j = Gtk.ApplicationWindow(application=app, default_width=500, default_height=300); v = Gtk.TextView(); j.set_child(v); j.present(); v.grab_focus(); b = v.get_buffer()
    def por(nome, t):
        with open(f"{D}/{nome}.tmp", "w") as f: f.write(t)
        os.replace(f"{D}/{nome}.tmp", f"{D}/{nome}")
    def olhar():
        try:
            with open(f"{D}/escrever") as f: t = f.read()
            os.remove(f"{D}/escrever"); b.set_text(t); v.grab_focus(); open(f"{D}/escrito", "w").close()
        except FileNotFoundError: pass
        por("tela", b.get_text(b.get_start_iter(), b.get_end_iter(), False)); return True
    def colar(v):
        c = v.get_clipboard()
        if c.get_formats().contain_mime_type("image/png"): c.read_texture_async(None, lambda c, r: por("colada", pontos(c.read_texture_finish(r))))
    v.connect("paste-clipboard", colar); GLib.timeout_add(60, olhar)
if __name__ == "__main__":
    a = Gtk.Application(application_id="teste.Janela"); a.connect("activate", abrir, sys.argv[1]); a.run()
