# Shared mouse for Ubuntu

[Em português](README.md)

Use one mouse and one keyboard on two Ubuntu 26.04 PCs, as if they were a single PC with two monitors. The pointer leaves through the edge of one screen and enters the other, and the keyboard follows. Whatever you copy on one PC, text or a screenshot, can be pasted on the other.

![The button's menu in four situations](imagens/menu.png)

[Deskflow](https://github.com/deskflow/deskflow) carries the mouse and keyboard over the network. This project adds what we missed in daily use:

- **A button in the top bar.** It turns everything on with the PC's password, reconnects by itself and says what is going on.
- **Copy and paste for text and images.** Deskflow 1.27 [cannot do this yet](https://github.com/deskflow/deskflow/issues/10448) when the PC with the mouse runs GNOME 50, the one in Ubuntu 26.04.
- **Screenshots that don't drop the connection.** With clipboard access allowed, taking a screenshot on the other PC made Deskflow disconnect for a few seconds.

The button, its messages and the detailed docs are in Portuguese. Translations are welcome.

## Requirements

- Two PCs with Ubuntu 26.04 (GNOME 50, Wayland) on the same network.
- Deskflow 1.27 on both, already connecting to each other, with TLS on and the fingerprints confirmed. The [official packages](https://github.com/deskflow/deskflow/releases/tag/v1.27.0) and the Flathub version both work. Ubuntu's own package is 1.26, which lacks Wayland fixes. The [step-by-step guide](docs/deskflow.md) is in Portuguese, but it has pictures, and Deskflow's own window is in English.

## Install

On both PCs, in a terminal, without `sudo`:

```bash
wget -O instalar.sh https://raw.githubusercontent.com/dupuqub/mouse-compartilhado-ubuntu/main/instalar.sh
```

```bash
bash instalar.sh
```

The installer finds out which PC has the mouse. The first time, it waits for Enter and asks for your password once, to register the text of the button's password window. Download and run it again to update, or run `bash instalar.sh remover` to remove everything it added.

## Use

1. On both PCs, click the mouse icon in the top bar, then **Ligar** (turn on), and type the PC's password.
2. On the PC with the mouse, in the **Capture Input** window, turn on the switch and click **Share**. GNOME 50 asks for this every time.
3. On the other PC, the first time only, in the **Remote Desktop** window: turn on **Allow Remote Interaction**, keep **Remember This Selection** ticked and click **Share**. If **Allow Clipboard Access** also shows up, leave it off (grey).
4. Move the pointer to the edge of the screen next to the other PC. **Desligar** turns everything off.

## Good to know

- **Everything you copy goes to the other PC right away**, screenshots included. To turn off only this part, untick **Copiar e colar** in the menu.
- Text up to 1 MB and images up to 20 MB go through. Files don't. Anything a password manager marks as a password stays where it was copied.
- The connection is encrypted with Deskflow's own keys, and only the PC you confirmed in Deskflow can join. If the firewall is on, open TCP ports 24800 and 24801 on the PC with the mouse, to the local network only.
- **If the mouse and keyboard freeze on the PC with the mouse**, press `Super+Shift+Esc`. This is a [known GNOME 50 bug](https://github.com/deskflow/deskflow/issues/10305).

It has been in real use since 22 December 2026 on two notebooks. This generic installer is newer: so far it has only run on two simulated Ubuntu PCs, with the real Deskflow. The code was written with the help of Claude Code. [MIT](LICENSE) license. Not affiliated with Deskflow, GNOME or Ubuntu.
