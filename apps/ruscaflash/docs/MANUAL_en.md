# RuscaFlash — User Guide

**Version** 2.00.0 · **Author** Nunzio Curcuruto · **Distribution** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **Licence** GNU GPL v3 or later

---

## 1. What it is

RuscaFlash writes a **boot image** to a **USB stick** or an **SD card**: the RuscaLinux ISO, or any `.iso` or `.img` file, also compressed (`.img.xz`, `.img.gz`). It then **checks the copy** and, when you need the stick for files again, **turns it back into a normal disk** (FAT32 or exFAT).

- It works **only from a file** you already have: it downloads nothing and never uses the network.
- It shows **only USB sticks and SD cards**, never the disk of the running system, nor the stick a RuscaLinux live session started from.
- It **never runs as root**: UDisks2 opens the device, and the GNOME system dialog (polkit) asks for the password.

---

## 2. Installation

Requirements: RuscaLinux or Debian, GNOME, Python 3.10+, GTK 4.18+, libadwaita 1.7+, UDisks2 (present on every GNOME desktop).

```bash
sha256sum -c SHA256SUMS                                  # check integrity first
sudo apt install ./ruscaflash-ruscalinux_2.00.0_all.deb  # also installs dependencies
```

To build the package from source: `./make-deb.sh`. The package and `SHA256SUMS` are created in `build-deb/`.

RuscaFlash is in the **RuscaTools** folder of the applications menu. You can also open an image directly: right-click the `.iso` file → **Open With** → RuscaFlash, or `ruscaflash file.iso` from the terminal.

---

## 3. Writing an image

1. **Image** → **Choose…** and open the file. Below the name you see its size and, for RuscaLinux ISOs, the version.
2. **Expected SHA256** (optional). If a checksum file sits next to the image (`<name>.sha256`, `SHA256SUMS`, `sha256sum.txt`), RuscaFlash reads it by itself. Otherwise you can paste the checksum published with the image.
3. **Device**: insert the stick or card and it appears in the list by itself. If there is only one, it is already chosen. Devices too small for the image are greyed out.
4. **Check the Copy**: on, recommended (see chapter 4).
5. **Write**. A dialog asks for confirmation and repeats the device's name, path (`/dev/sdb`) and size: everything on it will be erased. If the disk is very large (over 256 GB) it reminds you to make sure it is not your backup disk.
6. GNOME asks for the password. Then you see the progress, the speed and the time left. The computer does not suspend while writing.
7. **Done**: **Eject**, and the stick can be removed.

Open folders on the stick (for example a mounted photo stick) are closed before writing: the confirmation dialog says so.

**Stop** interrupts the writing: the device is left half written and will not boot. You can write it again, or restore it as a normal disk.

---

## 4. The check: why the stick's checksum "changes"

You may compute the SHA256 of a stick after writing it and find it differs from the ISO's, even though the copy was perfect. There are two reasons:

- **the stick is larger than the image**: a checksum of the whole device also covers all the space after the image, with whatever was there before;
- **on first boot many live systems modify the stick**: they add a partition, enlarge the partition table, write persistence data. From then on the bytes are no longer the ISO's.

So RuscaFlash checks in two ways that are not affected by either problem:

1. **The file**: while reading it to write it, it computes its SHA256 and compares it with the expected one, if any. Either the compressed file's checksum or the decompressed image's is accepted. If it does not match, the file is damaged or incomplete: writing ends with an error and the stick should not be used.
2. **The copy**: **right after** writing, before any boot, it reads back from the device **only the length of the image** and compares its checksum with that of what it wrote. The read-back comes from the device, not from the computer's memory, and uses the same exclusive access used for writing: meanwhile no other program (for example GNOME's automount) touches the stick.

If the copy check fails, the stick is faulty, or it is a counterfeit stick that claims more space than it really has.

To repeat the same check by hand (replace the length in bytes and the device):

```bash
sudo head -c <length> /dev/sdX | sha256sum
```

---

## 5. Turning the stick back into a normal disk

A stick written with an ISO has a special layout: the file manager sees it as small, read-only, or not at all. To use it for files again:

1. choose the device in the list;
2. ☰ menu → **Restore as Normal Disk…**;
3. choose the format and the name:
   - **FAT32**: readable everywhere (Windows, macOS, TVs, car radios), but a single file cannot exceed 4 GB;
   - **exFAT**: larger files, read by recent systems;
4. **Erase and Restore**, then the password.

RuscaFlash creates a new partition table (MBR) and a single partition as large as the disk.

---

## 6. Keyboard shortcuts

| Keys | Action |
|---|---|
| Ctrl+O | Choose an image |
| F5 | Refresh devices |
| Ctrl+Enter | Write |
| Ctrl+? | Keyboard shortcuts |
| F10 | Main menu |
| Ctrl+W / Ctrl+Q | Close the window / Quit |

---

## 7. Troubleshooting

| Message | What to do |
|---|---|
| No USB stick or SD card | Insert it; if it does not appear, try another port. Internal disks never appear. |
| Devices cannot be listed | The UDisks2 service is not running: `systemctl status udisks2`. |
| The password was not given | You closed the password dialog: nothing has been written. |
| The device could not be opened | Another program is using it (another write, Disks, a file copy): close it and try again. |
| The image does not match the expected SHA256 | The file is damaged or incomplete, or the checksum belongs to another file: download the image again. |
| The copy does not match the image | Faulty or counterfeit stick: try another one. |

---

## 8. Privacy and security

- No network access, no data sent.
- RuscaFlash only remembers the folder of the last image, the check setting and the window size (`~/.config/ruscaflash/settings.json`).
- The device is opened through UDisks2 and polkit: the program never has root rights.
- Always excluded: non-USB and non-SD disks, read-only disks, optical drives, disks with the root, `/boot`, `/home` or other system mount points, and the live session's stick.
