# RuscaVision 2.00.0 — Manual

**Version** 2.00.0 · **Author** Nunzio Curcuruto · **Distribution** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **License** GNU GPL v3 or later

RuscaVision plays the **free TV channels from all over the world** that broadcasters stream on the internet, **records** them on this computer for personal use and lets you **add other streams by hand**. The default list is **Free-TV** ([github.com/Free-TV/IPTV](https://github.com/Free-TV/IPTV)), which only collects channels that broadcasters provide for free (the same as on free-to-air terrestrial or satellite TV). With a DVB-T or DVB-T2 tuner it also receives **digital terrestrial TV** from the antenna (chapter 6).

---

## 1. Requirements

- RuscaLinux or Debian Stable, GNOME;
- Python ≥ 3.10, GTK ≥ 4.18, libadwaita ≥ 1.7;
- GStreamer to watch the channels: `gstreamer1.0-gtk4`, `python3-gst-1.0`, `gstreamer1.0-plugins-good` and — for almost every channel (HLS in MPEG-TS, H.264 video, AAC audio) — `gstreamer1.0-plugins-bad` and `gstreamer1.0-libav`. RuscaLinux already has them;
- `ffmpeg` to record;
- for digital terrestrial TV: a DVB-T or DVB-T2 tuner, an antenna and the `dvb-tools` and `dtv-scan-tables` packages;
- an internet connection.

## 2. First start

The first time, the channel column is empty and explains what happens: **Download the Channel List** downloads the Free-TV list (about 2,000 channels, a little over 1 MB) and keeps it on the computer, so it also works when the network is missing. Without downloading anything you can still **add a channel by hand** (chapter 5).

After the first download the list is updated **once a day**, at start; this can be turned off in **Preferences**, and you can update whenever you like with **Update Channel Lists** (F5) in the main menu.

## 3. Watching a channel

1. On the left, choose a **group**: all channels, **favourites**, **my channels**, or a country or a theme (news, music…). Countries are written in your language, with their flag; the one of your system language comes first.
2. Search by name (Ctrl+F): the search ignores capitals and accents.
3. Click the channel: the video starts on the right. The controls (pause, volume) appear when the pointer is over the video.

Next to each channel there is its **logo**, when the list gives one (otherwise a TV set icon), and countries have their **flag**. Some channels have a note under their name:

| Note | Meaning |
|---|---|
| **Only in its country** | The broadcaster shows it only in its own country: from here it may refuse it. |
| **SD** | Standard definition, not HD. |
| **Web page** | A channel on YouTube, Twitch or similar: it opens in the browser and cannot be recorded. |
| **Added by you** | One of your channels. |

Useful keys: **F11** or a double click on the video for full screen (Esc to leave), **Ctrl+Page Down / Ctrl+Page Up** for the next and previous channel of the group, **F9** to show or hide the channel column. The **star** adds a channel to the favourites.

If a channel does not start, the window says so: often the broadcaster changed its address or shows it only in its own country. **Try Again** calls it again. If the message talks about an unsupported format, install `gstreamer1.0-plugins-bad` and `gstreamer1.0-libav`.

## 4. Recording

- **Record** (the circle in the header bar, Ctrl+R) records the channel you are watching; the same button stops it. From the menu of each channel (⋮) you can also record a channel you are not watching, and several channels at once.
- While recording, a bar at the bottom shows the time and the file size; **Recordings** (Ctrl+Shift+R) shows those in progress, the scheduled ones and the finished ones, which open with a click.
- The stream is **copied as it is**, without re-encoding: the quality is the broadcast one and the processor hardly works.
- Files go to the **Videos/RuscaVision** folder (changed in Preferences), named after the channel and the time: `Rai 1 — 2026-12-01 21.30.mkv`. Nothing is overwritten.
- Format: **MKV** (default) or **MPEG-TS**. Both can be read even if a recording stops halfway.
- Watching and recording the same channel downloads the stream twice.
- While recording, RuscaVision keeps the computer from suspending.

### Scheduled recordings

From the menu of a channel, or from the main menu for the channel you are watching: **Schedule a Recording…**. Choose the day, the start time and the length in minutes. The recording starts on its own **if RuscaVision is open**, also in the background: when you close the window with recordings in progress or waiting, RuscaVision asks whether to **keep working in the background** (the window hides and the work goes on; opening RuscaVision again from the applications brings the window back). A recording scheduled while RuscaVision was closed is **missed**.

### Personal use

Recordings are for **personal use**: the programmes belong to their broadcasters. Do not publish or distribute them; private copying rules differ from country to country.

## 5. Adding other channels

- **Add a Channel…** (Ctrl+N, also from the **+** at the top left): name, address and, if you like, a group and the address of a logo (PNG, JPEG, GIF or WebP image). Accepted addresses start with `http://`, `https://`, `rtsp://` or `rtmp://` (HLS `.m3u8` streams, MPEG-TS over HTTP, RTSP, RTMP). Under **Advanced** you can set the user agent and referrer that some streams ask for: they are used for recording.
- **Import an M3U List…** adds the channels of an `.m3u` or `.m3u8` file to yours.
- **Export My Channels…** saves your channels to an M3U file that any IPTV player can read.
- Your channels appear in the **My Channels** group; from their menu (⋮) they can be edited or deleted (with **Undo**).
- In **Preferences → Channel Lists** you can add whole lists, from an internet address or from a file, turn them off or remove them. If you remove Free-TV, you can add it back from there.

Only use streams that you have the right to watch.

## 6. Digital terrestrial TV

With a **DVB-T or DVB-T2 tuner** (a USB stick or a card) and an antenna, RuscaVision also receives digital terrestrial channels, without internet. It needs the `dvb-tools` and `dtv-scan-tables` packages, which RuscaLinux already has. Many sticks need firmware: if the tuner does not appear, look at the messages of `sudo dmesg` after plugging it in.

1. Connect tuner and antenna, then main menu → **Search Digital Terrestrial Channels…** (the same item is in Preferences and, at the first start, in the channel column).
2. Choose the tuner and the **area**: the one of your country is already proposed. If your country is not listed, choose **All frequencies (Europe)**.
3. Press **Search**: the search tries every frequency, in DVB-T and, if the tuner receives it, in DVB-T2, and takes a few minutes.
4. The channels appear in the **📡 Digital Terrestrial** group, with their number. Radio stations are marked “Radio”.

They are watched, added to favourites and recorded like the other channels. Digital terrestrial recordings are always **MPEG-TS** (`.ts`): the antenna stream is saved as it is.

**One tuner, one multiplex.** A tuner receives one channel at a time: you can **watch the channel you are recording**, but not another digital terrestrial channel while recording (the window says which channel is using the tuner). With two tuners you can watch one and record another. A scheduled recording that finds the tuner used only for watching stops the playback.

If a channel says **No signal**, check the antenna; if the frequencies changed (it happens when a broadcaster moves), search again. The search replaces the previous digital terrestrial channels and does not touch internet channels or your own.

## 7. Preferences

| Group | Setting |
|---|---|
| Appearance | Style: follow the system, light or dark |
| Digital Terrestrial | Tuners found; channel search |
| Channel Lists | Lists in use, adding and removing; update once a day |
| Recording | Recordings folder; MKV or MPEG-TS format |
| Playback | Resume the last channel at start (off: at start no channel is contacted); channel logos (on) |

Settings are in `~/.config/ruscavision/settings.json`.

## 8. Privacy and network

RuscaVision is **the only RuscaLinux app that connects to the internet**, because that is where the television comes from. It connects only:

- to the **addresses of the chosen lists** (Free-TV is on `raw.githubusercontent.com`), when you ask or once a day if you allowed it;
- to the **broadcaster of the channel** you watch or record;
- to the sites of the **channel logos** named by the list (for Free-TV mostly `i.imgur.com` and `upload.wikimedia.org`), **only once** per logo: then they stay on the computer. They can be turned off in **Preferences → Playback → Channel Logos**.

It sends no statistics, has no account and does not connect to any TV guide service. Digital terrestrial TV uses no internet: everything comes from the antenna. As with any player, the broadcaster sees the computer's IP address. FFmpeg reads only network addresses (`-protocol_whitelist`), never files of the computer, even if a list asked for it.

| What | Where |
|---|---|
| Settings | `~/.config/ruscavision/settings.json` |
| Your channels, favourites, scheduled recordings | `~/.local/share/ruscavision/` (files readable by you only) |
| Last list downloaded | `~/.cache/ruscavision/playlists/` |
| Channel logos | `~/.cache/ruscavision/logos/` |
| Digital terrestrial channels | `~/.local/share/ruscavision/dvb-channels.conf` |
| Recordings | `~/Videos/RuscaVision/` or the chosen folder |

## 9. Keyboard shortcuts

| Keys | Action |
|---|---|
| Ctrl+F | Search channels |
| Ctrl+Page Down / Ctrl+Page Up | Next / previous channel |
| Ctrl+R | Record / stop recording |
| Ctrl+Shift+R | Recordings |
| F11 / Esc | Full screen / leave |
| F9 | Show or hide the channels |
| Ctrl+N | Add a channel |
| F5 | Update channel lists |
| Ctrl+, | Preferences |
| Ctrl+? | Keyboard shortcuts |
| Ctrl+W / Ctrl+Q | Close window / quit |

## 10. Common problems

- **The channel does not start.** Try another channel: if none starts, check the connection. If only that one fails, the broadcaster may have moved it or limited it to its own country; the Free-TV list is fixed often, so update the lists (F5).
- **Picture but no sound, or the other way round.** GStreamer plugins are missing: `sudo apt install gstreamer1.0-plugins-bad gstreamer1.0-libav`.
- **"Nothing was recorded".** The channel sent no data to FFmpeg: often it is an "only in its country" channel, or it needs a particular user agent (Advanced, in your channels).
- **The recording stopped by itself.** The stream was interrupted: the file with the recorded part is kept.

Support: info@ruscalinux.org

## 11. License

RuscaVision is free software, released under the GNU General Public License version 3 or later. The channel list is not part of the program: it is the Free-TV/IPTV project, downloaded when you ask for it; every channel belongs to its broadcaster.

The development note is in the **About** window (main menu → About RuscaVision → Development Note).
