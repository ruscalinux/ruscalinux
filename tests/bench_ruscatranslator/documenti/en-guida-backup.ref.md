# Fare il backup della cartella home con rsync

Prima di aggiornare il sistema, conviene fare una copia di sicurezza di tutto ciò a cui tieni. Questa guida ti accompagna passo per passo in una configurazione semplice e ripetibile.

## Che cosa serve

- un disco esterno formattato in ext4 (grande almeno quanto la tua cartella home);
- circa 20 minuti, che passerai per lo più ad aspettare;
- il pacchetto `rsync`, che è installato in modo predefinito.

## Il primo backup

Collega il disco e controlla dove è stato montato:

```bash
lsblk -o NAME,SIZE,MOUNTPOINT
```

Poi esegui:

```bash
rsync -aAX --delete --info=progress2 ~/ /media/backup/home/
```

> **Attenzione:** l'opzione `--delete` toglie dal backup i file che non esistono più nella tua cartella home. Se hai cancellato qualcosa per errore, recuperalo *prima* di eseguire di nuovo il comando.

La prima esecuzione può richiedere un po' di tempo; le successive copiano solo ciò che è cambiato, quindi di solito sono molto più rapide. Prima o poi vorrai automatizzare tutto, ma conviene eseguirlo a mano qualche volta, finché non sei sicuro che faccia quello che ti aspetti.

## Verificare che abbia funzionato davvero

Non dare per scontato che il backup vada bene: scegli a caso due o tre file e aprili dal disco. Un backup che non hai mai ripristinato è un backup di cui non puoi fidarti davvero.
