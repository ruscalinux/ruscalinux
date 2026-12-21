#!/usr/bin/env node
// ---------------------------------------------------------------------------
// RuscaLinux — esporta gli sfondi 2.xx.y senza browser.
//
//   node ruscalinux-wallpaper-atelier-export.js [cartella]
//
// Usa il motore di ruscalinux-wallpaper-atelier.html (la parte fra
// "MOTORE: inizio" e "MOTORE: fine") con le impostazioni predefinite della
// pagina (DEFAULTS) e gli sfondi della distribuzione (DISTRO): per ogni tema
// la coppia chiaro e scuro, 3840x2160, stessa composizione (stesso seme):
//
//   <cartella>/ruscalinux-wallpaper-<tema>-<light|dark>-<seme>-3840x2160.png
//
// Il primo di DISTRO ("magico", Incanto di Ametista) è lo sfondo
// predefinito. Con ruscalinux-wallpaper-jolly.py e
// ruscalinux-wallpaper-stelline.py fa anche gli sfondi speciali "Jolly" e
// "Stelline". Poi: tar -cJf ../backgrounds/ruscalinux-backgrounds.tar.xz
// ruscalinux-backgrounds (vedi COME-FUNZIONA.md).
//
// Serve node-canvas (npm install canvas, nella cartella di lavoro: usa
// Cairo, come il resto di GNOME). Il marchio è in Syne ExtraBold, preso da
// branding/fonts/DM_Sans,Syne.zip (serve unzip): niente rete.
// ---------------------------------------------------------------------------
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');

let canvasLib;
try {
  canvasLib = require('canvas');
} catch (e) {
  console.error('ERRORE: manca node-canvas. Installalo con: npm install canvas');
  process.exit(1);
}
const { createCanvas, registerFont } = canvasLib;

const cartella = path.resolve(process.argv[2] || 'ruscalinux-backgrounds');
const W = 3840, H = 2160;
const QUI = __dirname;

// Il motore della pagina.
const pagina = fs.readFileSync(path.join(QUI, 'ruscalinux-wallpaper-atelier.html'), 'utf8');
const a = pagina.indexOf('// ==== MOTORE: inizio ====');
const b = pagina.indexOf('// ==== MOTORE: fine ====');
if (a < 0 || b < 0) {
  console.error('ERRORE: non trovo il motore in ruscalinux-wallpaper-atelier.html');
  process.exit(1);
}
const m = {};
new Function('m', pagina.slice(a, b) +
  '\nm.DEFAULTS = DEFAULTS; m.DISTRO = DISTRO; m.renderWallpaper = renderWallpaper;' +
  ' m.wallpaperFilename = wallpaperFilename;')(m);

// Syne ExtraBold dallo zip dei caratteri del marchio.
const zip = path.join(QUI, '..', 'fonts', 'DM_Sans,Syne.zip');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'ruscalinux-sfondi-'));
try {
  execFileSync('unzip', ['-q', '-o', zip, 'Syne/static/Syne-ExtraBold.ttf', '-d', tmp]);
} catch (e) {
  console.error(`ERRORE: non riesco a estrarre Syne ExtraBold da ${zip} (serve unzip)`);
  process.exit(1);
}
registerFont(path.join(tmp, 'Syne', 'static', 'Syne-ExtraBold.ttf'), { family: 'Syne', weight: '800' });

fs.mkdirSync(cartella, { recursive: true });
const tela = (w, h) => createCanvas(w, h);
for (const d of m.DISTRO) {
  const cfg = Object.assign({}, m.DEFAULTS, { theme: d.theme, seed: d.seed });
  for (const scuro of [false, true]) {
    const c = createCanvas(W, H);
    m.renderWallpaper(c, scuro, W, H, cfg, tela);
    const nome = m.wallpaperFilename(d.theme, scuro, d.seed, W, H);
    fs.writeFileSync(path.join(cartella, nome), c.toBuffer('image/png', { compressionLevel: 9 }));
    console.log(`  ${nome}  (${d.name}, ${scuro ? 'scuro' : 'chiaro'})`);
  }
}
fs.rmSync(tmp, { recursive: true, force: true });

// Gli sfondi speciali.
for (const script of ['ruscalinux-wallpaper-jolly.py', 'ruscalinux-wallpaper-stelline.py']) {
  try {
    execFileSync('python3', [path.join(QUI, script), cartella], { stdio: 'inherit' });
  } catch (e) {
    console.error(`ERRORE: ${script} non è riuscito`);
    process.exit(1);
  }
}
console.log(`Fatto: ${cartella}`);
