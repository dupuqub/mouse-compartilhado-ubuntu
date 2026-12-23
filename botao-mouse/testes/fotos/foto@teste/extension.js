import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
const XML = `<node><interface name="teste.Foto"><method name="Foto"><arg type="s" direction="in"/><arg type="b" direction="in"/><arg type="s" direction="out"/></method></interface></node>`;
export default class {
  enable() { this._o = Gio.DBusExportedObject.wrapJSObject(XML, this); this._o.export(Gio.DBus.session, '/teste/Foto'); Gio.DBus.session.own_name('teste.Foto', 0, null, null); }
  disable() { this._o.unexport(); }
  async FotoAsync([arq, abrir], inv) {
    try {
      Main.overview.hide(); Main.welcomeDialog?.close?.();
      const chaves = Object.keys(Main.panel.statusArea);
      const k = chaves.find(c => c.includes('mouse-compartilhado') || c.startsWith('appindicator'));
      const b = k ? Main.panel.statusArea[k] : null;
      if (b) { if (abrir) b.menu.open(false); else b.menu.close(false); }
      await new Promise(r => setTimeout(r, 700));
      const f = Gio.File.new_for_path(arq).replace(null, false, 0, null);
      await new Promise((ok, no) => { const s = new Shell.Screenshot(); s.screenshot(false, f, (o, r) => { try { o.screenshot_finish(r); ok(); } catch (e) { no(e); } }); });
      f.close(null);
      const itens = b ? b.menu._getMenuItems().map(i => (i.label?.text ?? '---') + (i.sensitive === false ? ' (cinza)' : '')).join(' | ') : '';
      inv.return_value(new GLib.Variant('(s)', [`${k ?? 'SEM BOTAO: ' + chaves.join(',')} :: ${itens}`]));
    } catch (e) { inv.return_dbus_error('teste.Erro', `${e}`); }
  }
}
