# tools/

Script per chi sviluppa RuscaLinux. Non entrano nella ISO.

| Script | A cosa serve |
|---|---|
| `ruscalinux-forky.sh` | costruisce Paperjet dentro un Debian testing (forky) in `/srv/ruscalinux-forky`, dal PC con Debian stable |
| `ruscalinux-backup.sh` | backup e ripristino del git locale (rami, tag, hook, lavoro non salvato) in `~/ruscalinux-backup` |

Stanno qui perché così hanno una storia, arrivano con le patch come il resto
e finiscono nel backup insieme al repository.

## Come si installano

Si lanciano dalla home, come sempre, ma in due modi diversi:

```bash
# forky: un collegamento. Ogni patch allo script vale subito.
ln -sf ~/ruscalinux-paperjet/tools/ruscalinux-forky.sh ~/ruscalinux-forky.sh

# backup: una COPIA, non un collegamento. Serve anche quando il repository
# e' rotto o sparito, cioe' proprio quando bisogna ripristinarlo.
cp ~/ruscalinux-paperjet/tools/ruscalinux-backup.sh ~/ruscalinux-backup.sh
chmod +x ~/ruscalinux-backup.sh
```

Dopo una patch a `ruscalinux-backup.sh`, si rifà la copia con lo stesso `cp`.

## Cosa resta fuori dal backup

- `/srv/ruscalinux-forky`: si rifà con `~/ruscalinux-forky.sh crea`.
- `.work/`, `.gen/`, `local/extra_debs/`, le cache: si rifanno con la build.
- **La chiave di firma dei moduli NVIDIA** (`~/.local/share/ruscalinux/mok`):
  è l'unica cosa che **non si rifà**. Una chiave nuova obbligherebbe chi ha
  registrato quella di RuscaLinux a registrarne un'altra. Va salvata a parte,
  fuori dal PC (per esempio su una chiavetta tenuta altrove), e **mai** in
  questo repository: è una chiave privata.
