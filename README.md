# RuscaLinux

A Debian-based desktop distribution — free, complete, and ready to go.
GNOME on Debian 13 (trixie), amd64, built with `live-build`.

**This is the stable release of RuscaLinux.** The next version is being
prepared as **Paperjet**, a testing line on Debian testing, in the
[`paperjet`](https://github.com/ruscalinux/ruscalinux/tree/paperjet) branch: it is a
work in progress and is not released.

Website: <https://www.ruscalinux.org/> · Downloads: [SourceForge](https://sourceforge.net/projects/ruscalinux/)

---

## Two lines

| | Branch | Based on | Versions |
|---|---|---|---|
| **Stable** — the release you can download | `paperplane` | Debian stable (trixie) | X.99.y — now 1.99.3 |
| **Paperjet** — the supersonic paper plane: testing, work in progress, not released | `paperjet` | Debian testing (forky) | 2.00.y — now 2.00.0 |

The middle number tells the lines apart: `00` is testing, `99` is stable.
New work goes into Paperjet; the stable release only gets fixes. When
Paperjet reaches 2.99.0 it becomes the next stable release, and `paperjet`
starts again as Paperjet 3.00.0. The stable release does not include
RuscaLLisse, RuscaPinball, RuscaVision or voice dictation in RuscaMark: they
are in Paperjet.

## Build it

```sh
sudo apt install live-build python3 python3-pil openssl squashfs-tools qemu-system-x86 qemu-utils ovmf
./build.sh          # produces .work/ruscalinux-<version>-amd64.iso (Paperjet: ruscalinux-paperjet-<version>-amd64.iso)
./test.sh           # boots it in QEMU
```

Needs a Debian trixie amd64 machine and about 25 GB of free space. Run it as
a normal user, not root. Each line is built on its own Debian: the bundled
AI engines are compiled against the libraries of the machine that builds
them, and `make-debs.sh` stops on any other Debian.

The version, the codename and the Debian release are written in
`release.conf` and nowhere else. They propagate to the ISO name, the volume
label, `/etc/os-release`, `/etc/issue`, the installer title, the boot menu
and the release notes.

## Layout

| Path | What it is |
|------|------------|
| `release.conf` | Settings. **The only place the version and the codename are written.** |
| `build.sh` | Builds the ISO. |
| `make-debs.sh` | Builds the bundled `.deb` packages. Called by `build.sh`. |
| `test.sh` | Boots the built ISO in QEMU. |
| `steps/` | The three scripts that determine what goes into the ISO. |
| `branding/` | Design sources: logos, icon theme, wallpapers, fonts, generators. |
| `apps/` | First-party applications, one directory each. |
| `tests/` | Tests shared by several applications, such as the common Markdown engine. |
| `local/` | Files `live-build` consumes directly: splash images, vendor logo. |
| `dist/` | Templates for the README and INSTALL published next to the ISO. |

## Documentation

**[`COME-FUNZIONA.md`](COME-FUNZIONA.md)** — the maintainer's manual, in
Italian: what each script does, how to cut a release, how to add an
application to `apps/`.

[`docs/NAMING.md`](docs/NAMING.md) — naming convention for the Rusca family of
applications, and the identifiers that must agree for each one.

## The mark

A paper plane flying between two plum-coloured vortices. The wider vortex is
the Debian world — universal, plural, deeply free. The inner one is the Red Hat
tradition — clean, professional, deliberate. Plum is the two of them meeting:
Debian blue and Red Hat red, fused. The plane is paper, the cheapest material
there is, and the first thing most of us ever engineered.

## Licensing

Build scripts and original design sources: **GPL-3.0**, see [`LICENSE`](LICENSE).

Third-party material keeps its own licence — Debian packages, the upstream
Adwaita icon theme, and the DM Sans and Syne fonts (SIL Open Font License).

The image also includes, as an option in the boot menu, the NVIDIA driver
from NVIDIA's repository: proprietary software under the NVIDIA licence, with
open-source kernel modules (MIT/GPL-2.0). The free drivers are the default.
See [`docs/NVIDIA.md`](docs/NVIDIA.md).

**Trademarks:** the name *RuscaLinux*, its logo and its emblem are **not**
covered by the GPL. See [`TRADEMARK.md`](TRADEMARK.md) and
[`docs/TRADEMARK-branding.md`](docs/TRADEMARK-branding.md).

---

Maintained by Nunzio Curcuruto.
