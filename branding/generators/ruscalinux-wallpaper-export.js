#!/usr/bin/env node
// ---------------------------------------------------------------------------
// RuscaLinux — esporta gli sfondi della distribuzione senza browser.
//
//   node ruscalinux-wallpaper-export.js [seme] [cartella] [--senza-rete]
//
// Usa il motore di ruscalinux-wallpaper-generator.html (la parte fra
// "MOTORE: inizio" e "MOTORE: fine"), con le impostazioni predefinite della
// pagina: 6 aeroplanini, opacita' 75%, testo 54, "ruscalinux" e "Free,
// complete, and ready to go.", mondo neuronale acceso. Crea i due sfondi
// della distribuzione, la coppia chiaro e scuro (light, dark), in 3840x2160:
//
//   <cartella>/ruscalinux-wallpaper-<tema>-<seme>-3840x2160.png
//
// e, con ruscalinux-wallpaper-jolly.py e ruscalinux-wallpaper-stelline.py,
// gli sfondi speciali "Jolly" e "Stelline":
//
//   <cartella>/ruscalinux-wallpaper-jolly-3840x2160.png
//   <cartella>/ruscalinux-wallpaper-stelline-3840x2160.png
//
// I PNG li disegna librsvg (rsvg-convert, pacchetto librsvg2-bin), il motore
// SVG di GNOME: calcola le sfocature grandi tutte insieme, mentre
// l'esportazione del browser senza scheda grafica le calcola a riquadri, e i
// riquadri si vedono nelle onde. librsvg non legge i caratteri incorporati
// nell'SVG: lo script li installa per l'utente (Syne e DM Sans, in
// ~/.local/share/fonts/ruscalinux-wallpaper/).
//
// La coppia della stabile 1.99.y: seme 4526880, mondo neuronale. Paperjet
// (2.xx.y) usa gli sfondi dell'atelier: ruscalinux-wallpaper-atelier.html e
// ruscalinux-wallpaper-atelier-export.js, che lancia anche Jolly e Stelline.
// ---------------------------------------------------------------------------
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');

const args = process.argv.slice(2);
const senzaRete = args.includes('--senza-rete');
const pos = args.filter(a => !a.startsWith('--'));
const seme = parseInt(pos[0] || '4526880', 10) >>> 0;
const cartella = path.resolve(pos[1] || 'ruscalinux-backgrounds');
const W = 3840, H = 2160;
const TEMI = ['light', 'dark'];

const pagina = fs.readFileSync(path.join(__dirname, 'ruscalinux-wallpaper-generator.html'), 'utf8');
const fonti = pagina.slice(pagina.indexOf('const FONTS = {'), pagina.indexOf('if (typeof document'));
const a = pagina.indexOf('// ==== MOTORE: inizio ===='), b = pagina.indexOf('// ==== MOTORE: fine ====');
if (a < 0 || b < 0 || !fonti.startsWith('const FONTS')) {
  console.error('ERRORE: non trovo il motore o i caratteri in ruscalinux-wallpaper-generator.html');
  process.exit(1);
}
const m = {};
new Function('m', fonti + pagina.slice(a, b) +
  '\nm.FONTS = FONTS; m.FONT_FACES = FONT_FACES; m.buildLayout = buildLayout; m.render = render;')(m);

// Caratteri del marchio per librsvg.
const dirFont = path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(), '.local', 'share'),
                          'fonts', 'ruscalinux-wallpaper');
fs.mkdirSync(dirFont, { recursive: true });
for (const [nome, b64] of Object.entries(m.FONTS))
  fs.writeFileSync(path.join(dirFont, nome + '.ttf'), Buffer.from(b64, 'base64'));
try { execFileSync('fc-cache', ['-f', dirFont]); } catch (e) { /* fc-cache facoltativo */ }

try { execFileSync('rsvg-convert', ['--version']); }
catch (e) {
  console.error('ERRORE: manca rsvg-convert. Installalo con:  sudo apt install librsvg2-bin');
  process.exit(1);
}

fs.mkdirSync(cartella, { recursive: true });
const layout = m.buildLayout(seme, 6);
for (const tema of TEMI) {
  let svg = m.render(layout, tema, 'export', {
    alpha: 0.75, textSize: 54, mainText: 'ruscalinux',
    subText: 'Free, complete, and ready to go.', neural: !senzaRete,
  });
  svg = svg.replace(/<svg ([^>]*)width="1920" height="1080">/,
                    `<svg $1width="${W}" height="${H}"><style>${m.FONT_FACES}</style>`);
  const tmp = path.join(os.tmpdir(), `ruscalinux-wallpaper-${tema}-${process.pid}.svg`);
  fs.writeFileSync(tmp, svg);
  const out = path.join(cartella, `ruscalinux-wallpaper-${tema}-${seme}-${W}x${H}.png`);
  execFileSync('rsvg-convert', ['-w', String(W), '-h', String(H), tmp, '-o', out]);
  fs.unlinkSync(tmp);
  console.log('==> ' + out);
}
// Lo sfondo speciale "Jolly" (la cameretta con l'aeroplanino e il trenino)
// ha un generatore suo, in Python: si mette nella stessa cartella.
execFileSync('python3', [path.join(__dirname, 'ruscalinux-wallpaper-jolly.py'), cartella],
             { stdio: 'inherit' });
// "Stelline" (l'aeroplanino fra le stelline che sorridono), anche lui in Python.
execFileSync('python3', [path.join(__dirname, 'ruscalinux-wallpaper-stelline.py'), cartella],
             { stdio: 'inherit' });

console.log(`\nPer il pacchetto:\n  tar --sort=name --owner=0 --group=0 -cJf ruscalinux-backgrounds.tar.xz ${path.basename(cartella)}`);
