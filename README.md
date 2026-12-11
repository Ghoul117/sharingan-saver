# Mangekyo Sharingan screensaver

An animated eye that opens just before your screen goes idle, for GNOME on Linux.

![The eye after the Mangekyo has awakened](preview.png)

## What happens

1. A closed eye opens on a black screen.
2. The three tomoe spin up and turn into the Mangekyo.
3. The eye turns bloodshot and blood pours from it.
4. It looks left and right, blinks, and stares at you.

Any key, click or mouse movement closes it.

## Requirements

- GNOME (tested only on Ubuntu 24.04, GNOME 46, Wayland)
- The system Python with GTK 4 and cairo:

```bash
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0
```

## Install

```bash
git clone https://github.com/Ghoul117/sharingan-saver.git
cd sharingan-saver
/usr/bin/python3 sharingan.py     # try it first
./install.sh                      # start now and at every login
```

Keep the folder: the service runs the code from where you cloned it.

Use `/usr/bin/python3` rather than a Conda or virtualenv `python3`, which
usually cannot see the GTK libraries.

## Choose the eye and the timing

```bash
./install.sh sasuke 120    # style, then seconds before the screen blanks
```

| Style | Pattern |
|---|---|
| `itachi` (default) | three curved blades |
| `sasuke` | six-pointed star of ellipses |
| `obito` | hooked pinwheel |

The eye opens `lead` seconds before the delay set in
**Settings → Power → Screen Blank**. With a 5 minute delay and the default lead
of 60, it appears after 4 idle minutes. If blanking is set to *Never*, it
appears after 5 minutes.

## How it works

GNOME on Wayland has no screensaver plug-ins, so this is a small background
program instead.

- **When to open.** Four times a second it asks GNOME (over D-Bus) how long you
  have been idle. It stays closed while the screen is locked, or while a video
  or presentation is blocking screen blanking.
- **What it shows.** One fullscreen window per monitor. Everything is drawn in
  code with cairo; there are no image or video files.
- **How it looks 3-D.** The eye white is lit pixel by pixel as if it were a
  sphere, and the iris narrows as it turns.
- **Speed.** Slow parts (veins, lighting, iris fibres) are drawn once and
  reused. Frames are at most 1920 px wide and the GPU scales them up.

| File | Contents |
|---|---|
| `sharingan.py` | idle detection and windows |
| `art.py` | eyeball, lids, lashes, gaze, blinks, blood |
| `patterns.py` | the tomoe and Mangekyo shapes |
| `install.sh` | sets up the login service |

## Troubleshooting

- **Logs:** `journalctl --user -u sharingan-saver`
- **It opens behind other windows:** GNOME may refuse focus to a window from a
  background program. Test with `/usr/bin/python3 sharingan.py --delay 10` and
  leave the keyboard and mouse alone.
- **High CPU while showing:** drawing happens on the CPU and can use about one
  core while the eye is on screen.

## Uninstall

```bash
systemctl --user disable --now sharingan-saver
rm ~/.config/systemd/user/sharingan-saver.service
```

## License

The code is [MIT licensed](LICENSE): use, change and share it freely.

This is an unofficial fan project. *Naruto* and the Sharingan designs belong to
Masashi Kishimoto and their publishers; the MIT license does not grant rights
to them.
