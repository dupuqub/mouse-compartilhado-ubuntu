"""Um programa que copia varios formatos de uma vez, como fazem o navegador e a planilha. Uso: oferecer.py FORMATO=ARQUIVO..."""
import os, sys
os.environ.update(GDK_BACKEND="x11", NO_AT_BRIDGE="1")
import gi
gi.require_version("Gdk", "3.0"); gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk
Gtk.init([]); j = Gtk.Invisible(); tem = dict(a.rsplit("=", 1) for a in sys.argv[1:])
for f in tem: Gtk.selection_add_target(j, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern(f, False), 0)
j.connect("selection-get", lambda _j, d, _n, _h: d.set(d.get_target(), 8, open(tem[d.get_target().name()], "rb").read()))
Gtk.selection_owner_set(j, Gdk.SELECTION_CLIPBOARD, Gdk.CURRENT_TIME); print("copiei", flush=True); Gtk.main()
