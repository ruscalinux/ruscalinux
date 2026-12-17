# Backing up your home folder with rsync

Before you upgrade, it's a good idea to back up everything you care about. This guide walks you through a simple, repeatable setup.

## What you'll need

- an external drive formatted as ext4 (at least as large as your home folder);
- about 20 minutes, most of which you'll spend waiting;
- the `rsync` package, which is installed by default.

## Running the first backup

Plug in the drive and check where it has been mounted:

```bash
lsblk -o NAME,SIZE,MOUNTPOINT
```

Then run:

```bash
rsync -aAX --delete --info=progress2 ~/ /media/backup/home/
```

> **Warning:** the `--delete` option removes files from the backup that no longer exist in your home folder. If you've accidentally deleted something, restore it *before* you run the command again.

The first run may take a while; subsequent runs only copy what has changed, so they're usually much faster. Eventually you'll want to automate the whole thing, but it's worth running it by hand a few times until you're confident it does what you expect.

## Checking that it actually worked

Don't just assume the backup is fine: pick two or three files at random and open them from the drive. A backup you've never restored is a backup you can't really trust.
