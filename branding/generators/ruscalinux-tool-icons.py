#!/usr/bin/env python3
"""RuscaLinux OS Apps — generatore delle icone (GPL-3.0).

Ogni icona è l'emblema di RuscaLinux: l'anello prugna con l'apertura in basso.
Al posto dell'aeroplanino di carta, dentro l'anello c'è il simbolo del tool.
Così l'icona dice insieme "che cosa fa" e "da dove viene".

Uso: python3 gen_icons.py <cartella-di-uscita>
Scrive <tool>.svg (128 px) per ogni tool. Le icone simboliche (16 px) restano
quelle disegnate a mano: a 16 px l'anello coprirebbe il simbolo, e GNOME vuole
icone simboliche semplici e leggibili.
"""
import os, sys

# Anello dell'emblema (branding/logos/emblem-ruscalinux.svg), coordinate originali.
RING = ("M213.2,385.4c-81.2-13.6-137.1-89.8-125-171.8c10.7-72.2,71.2-127.3,144-131.2"
        "c84.2-4.5,156.4,60.8,161.1,145c3.2,57.1-23.7,110.1-66.7,141.4c-15.3,11.1-34.8,19.3-51.2,12.5"
        "c-15.6-6.5-19.1-26.6-11.4-39.8c15.1-25.9,50.7-27.1,73.5-47.8c34.3-31.1,48.2-82.7,33-126.7"
        "c-18.7-54-78.5-87.1-133.1-73.8c-55.7,13.6-94,68-85.1,124.9c7,44.7,42.2,81.1,87,88.2"
        "c16.1,2.5,23.3,23.1,13.4,36.2C241.6,411.3,222.8,387,213.2,385.4z")
# Geometria misurata sul tracciato: ingombro 87–393 × 82–390,
# foro interno: cerchio inscritto di centro (262, 199) e raggio 109.
HOLE_C, HOLE_R = (262.0, 199.0), 109.0
BOX_C = (240.0, 236.0)

# Palette RuscaLinux (specifiche, sezione 4.1)
P900, P800, P600, P500 = "#2d0a1d", "#3a1028", "#7a2357", "#8a2b5f"
P_MID = "#5c1a40"            # già usato nelle icone precedenti
R300, R200, R50, CREAM = "#f2a7c8", "#f8d7e6", "#fbf4f7", "#fff7f0"

# ── Simboli dei tool, disegnati in un riquadro 100 × 100 (centro 50, 50) ──
# Colori sul disco crema: prugna per il segno, rosa per i dettagli.
GLYPHS = {
"ruscacleaner": f'''
  <g transform="rotate(-35 50 50)">
    <rect x="44" y="-6" width="12" height="52" rx="6" fill="{P_MID}"/>
    <rect x="34" y="43" width="32" height="11" rx="3.5" fill="{P600}"/>
    <path d="M35 55H65L75 96Q76.5 103 69 103H31Q23.5 103 25 96Z" fill="{R300}"/>
    <g stroke="{P600}" stroke-width="3.2" stroke-linecap="round" fill="none" opacity="0.8">
      <path d="M42 62 37 97M50 62V97M58 62 63 97"/>
    </g>
  </g>
  <path d="M84 4c1.5 5.8 4.2 8.5 10 10-5.8 1.5-8.5 4.2-10 10-1.5-5.8-4.2-8.5-10-10 5.8-1.5 8.5-4.2 10-10z" fill="{P500}"/>''',

"ruscahub": f'''
  <g stroke="{P_MID}" stroke-width="9" stroke-linecap="round">
    <path d="M38 38 22 22M62 38 78 22M38 62 22 78M62 62 78 78"/>
  </g>
  <g fill="{P600}">
    <circle cx="16" cy="16" r="10"/><circle cx="84" cy="16" r="10"/>
    <circle cx="16" cy="84" r="10"/><circle cx="84" cy="84" r="10"/>
  </g>
  <circle cx="50" cy="50" r="19" fill="{P_MID}"/>
  <circle cx="50" cy="50" r="7" fill="{R300}"/>''',

"ruscamark": f'''
  <g stroke="{P_MID}" stroke-width="13" stroke-linecap="round" fill="none">
    <path d="M40 8 32 92M72 8 64 92M12 32H90M10 68H88"/>
  </g>''',

"ruscawriter": f'''
  <path d="M26 4h48v28c0 22-14 40-24 60-10-20-24-38-24-60z" fill="{P_MID}"/>
  <rect x="26" y="4" width="48" height="11" fill="{P600}"/>
  <path d="M50 44v44" stroke="{CREAM}" stroke-width="4" stroke-linecap="round"/>
  <circle cx="50" cy="42" r="6.5" fill="{CREAM}"/>''',

"ruscallama": f'''
  <path d="M12 10h76a10 10 0 0 1 10 10v46a10 10 0 0 1-10 10H44L22 96V76H12A10 10 0 0 1 2 66V20a10 10 0 0 1 10-10z" fill="{P_MID}"/>
  <path d="M50 20c2.8 11 7.6 15.8 18.6 18.6C57.6 41.4 52.8 46.2 50 57.2 47.2 46.2 42.4 41.4 31.4 38.6 42.4 35.8 47.2 31 50 20z" fill="{CREAM}"/>
  <circle cx="74" cy="22" r="4" fill="{R300}"/>
  <circle cx="27" cy="56" r="3" fill="{R300}"/>''',

"ruscatranslator": f'''
  <path d="M8 2h50a9 9 0 0 1 9 9v30a9 9 0 0 1-9 9H32L16 64V50H8a9 9 0 0 1-9-9V11a9 9 0 0 1 9-9z" fill="{R300}"/>
  <g stroke="{P_MID}" stroke-width="6" stroke-linecap="round"><path d="M12 18h34M12 32h22"/></g>
  <path d="M92 34H42a9 9 0 0 0-9 9v30a9 9 0 0 0 9 9h26l16 14V82h8a9 9 0 0 0 9-9V43a9 9 0 0 0-9-9z" fill="{P_MID}"/>
  <g stroke="{CREAM}" stroke-width="6" stroke-linecap="round"><path d="M46 50h36M46 64h22"/></g>''',

"ruscadubbing": f'''
  <!-- ciak (il video) e onde della voce (il doppiaggio) -->
  <rect x="4" y="40" width="66" height="54" rx="7" fill="{P_MID}"/>
  <rect x="4" y="40" width="66" height="12" fill="{P600}"/>
  <g transform="rotate(-16 6 36)">
    <rect x="4" y="24" width="66" height="13" rx="3" fill="{P600}"/>
    <g fill="{CREAM}"><path d="M14 24h9l-7 13H7zM32 24h9l-7 13h-9zM50 24h9l-7 13h-9z"/></g>
  </g>
  <circle cx="8" cy="40" r="4.5" fill="{R300}"/>
  <g stroke="{CREAM}" stroke-width="5" stroke-linecap="round"><path d="M16 66h30M16 79h20"/></g>
  <g fill="none" stroke="{P500}" stroke-width="6" stroke-linecap="round">
    <path d="M80 54a14 14 0 0 1 0 24"/>
    <path d="M90 44a28 28 0 0 1 0 44" stroke="{R300}"/>
  </g>''',

"ruscallisse": f'''
  <!-- Ellittica: diva del muto, ricci biondi, kohl, una palpebra pesante, matita, orbita -->
  <defs>
    <radialGradient id="ell-hair" cx="0.38" cy="0.3" r="0.75">
      <stop offset="0" stop-color="#f6e7be"/><stop offset="0.6" stop-color="#e8cc8e"/><stop offset="1" stop-color="#b9925a"/>
    </radialGradient>
    <radialGradient id="ell-skin" cx="0.42" cy="0.38" r="0.7">
      <stop offset="0" stop-color="#fffaf8"/><stop offset="1" stop-color="#ecd5d7"/>
    </radialGradient>
  </defs>
  <ellipse cx="50" cy="24" rx="48" ry="11" transform="rotate(-14 50 24)" fill="none" stroke="{R300}" stroke-width="3" stroke-dasharray="74 300" stroke-dashoffset="-148" opacity="0.8"/>
  <path d="M16 100C18 88 32 82 50 82C68 82 82 88 84 100Z" fill="#f3e8e2"/>
  <path d="M42 83 50 100 58 83Q50 87 42 83Z" fill="{P600}"/>
  <g fill="url(#ell-hair)">
    <ellipse cx="50" cy="42" rx="40" ry="34"/><circle cx="14.4" cy="55.0" r="8.5"/><circle cx="10.8" cy="46.5" r="9.5"/><circle cx="10.1" cy="37.6" r="10.5"/><circle cx="12.4" cy="28.8" r="8.5"/><circle cx="17.4" cy="20.9" r="9.5"/><circle cx="24.8" cy="14.4" r="10.5"/><circle cx="34.1" cy="9.7" r="8.5"/><circle cx="44.6" cy="7.3" r="9.5"/><circle cx="55.4" cy="7.3" r="10.5"/><circle cx="65.9" cy="9.7" r="8.5"/><circle cx="75.2" cy="14.4" r="9.5"/><circle cx="82.6" cy="20.9" r="10.5"/><circle cx="87.6" cy="28.8" r="8.5"/><circle cx="89.9" cy="37.6" r="9.5"/><circle cx="89.2" cy="46.5" r="10.5"/><circle cx="85.6" cy="55.0" r="8.5"/>
    <circle cx="20" cy="70" r="8"/><circle cx="80" cy="70" r="8"/>
  </g>
  <g fill="none" stroke="#7a582c" stroke-width="1.1" opacity="0.45"><path d="M48.6 33.0a2.6 3 0 1 1 3 2.4"/><path d="M32.7 17.9a2.6 3 0 1 1 3 2.4"/><path d="M63.4 23.6a2.6 3 0 1 1 3 2.4"/><path d="M61.8 29.9a2.6 3 0 1 1 3 2.4"/><path d="M42.2 14.4a2.6 3 0 1 1 3 2.4"/><path d="M20.6 20.3a2.6 3 0 1 1 3 2.4"/><path d="M33.1 33.0a2.6 3 0 1 1 3 2.4"/><path d="M41.7 18.3a2.6 3 0 1 1 3 2.4"/><path d="M60.9 31.8a2.6 3 0 1 1 3 2.4"/><path d="M42.4 27.1a2.6 3 0 1 1 3 2.4"/><path d="M48.9 34.5a2.6 3 0 1 1 3 2.4"/><path d="M28.4 17.8a2.6 3 0 1 1 3 2.4"/><path d="M29.1 10.7a2.6 3 0 1 1 3 2.4"/><path d="M36.5 12.9a2.6 3 0 1 1 3 2.4"/><path d="M75.2 12.9a2.6 3 0 1 1 3 2.4"/><path d="M39.1 18.3a2.6 3 0 1 1 3 2.4"/><path d="M21.8 30.2a2.6 3 0 1 1 3 2.4"/><path d="M37.3 18.5a2.6 3 0 1 1 3 2.4"/><path d="M68.9 17.5a2.6 3 0 1 1 3 2.4"/><path d="M18.3 35.5a2.6 3 0 1 1 3 2.4"/><path d="M67.0 15.5a2.6 3 0 1 1 3 2.4"/><path d="M60.3 23.6a2.6 3 0 1 1 3 2.4"/></g>
  <ellipse cx="50" cy="56" rx="25" ry="29" fill="url(#ell-skin)"/>
  <path d="M25 50C27 34 38 28 50 30C62 28 73 34 75 50C70 42 64 39 58 40C54 37 46 37 42 40C36 39 30 42 25 50Z" fill="url(#ell-hair)"/>
  <g transform="translate(78 37) rotate(-54)">
    <rect x="-3" y="-15" width="6" height="26" fill="#e8b04a"/>
    <rect x="-3" y="-19" width="6" height="4.5" fill="{R300}"/>
    <path d="M-3 11H3L0 17Z" fill="{P900}"/>
  </g>
  <ellipse cx="40" cy="55" rx="8.5" ry="6.5" fill="#7a526e" opacity="0.35"/>
  <ellipse cx="60" cy="55" rx="8.5" ry="6.5" fill="#7a526e" opacity="0.35"/>
  <ellipse cx="40" cy="56" rx="6" ry="4.8" fill="#ffffff"/>
  <ellipse cx="60" cy="56" rx="6" ry="4.8" fill="#ffffff"/>
  <circle cx="40" cy="56" r="3.3" fill="#a396b8"/><circle cx="60" cy="56.5" r="3.3" fill="#a396b8"/>
  <circle cx="40" cy="56" r="1.6" fill="{P900}"/><circle cx="60" cy="56.5" r="1.6" fill="{P900}"/>
  <path d="M53.5 51.5H66.5V55.5Q60 54 53.5 54.8Z" fill="#c6a2b8"/>
  <path d="M34 55.5Q40 49.5 46.5 54.5M53.5 55Q60 54 66.5 56.5" fill="none" stroke="#331428" stroke-width="2" stroke-linecap="round"/>
  <path d="M33 47Q39 41 46 45M54 48Q60 46 66 49" fill="none" stroke="#4e2a2e" stroke-width="1.3" stroke-linecap="round"/>
  <path d="M44.5 70Q47.5 67 50 69Q52.5 67 55.5 69.5Q53 73.5 50 73.5Q47 73.5 44.5 70Z" fill="#8e1f48"/>
  <ellipse cx="50" cy="24" rx="48" ry="11" transform="rotate(-14 50 24)" fill="none" stroke="{R300}" stroke-width="3" stroke-dasharray="148 300"/>
  <circle cx="95" cy="12.5" r="4.2" fill="{P600}" stroke="{CREAM}" stroke-width="1.6"/>''',

"ruscapinball": f'''
  <!-- il tavolo «Amethyst»: tre funghi, due flipper e la pallina in corsa -->
  <defs>
    <radialGradient id="pin-ball" cx="0.36" cy="0.32" r="0.75">
      <stop offset="0" stop-color="#ffffff"/><stop offset="0.6" stop-color="{R200}"/><stop offset="1" stop-color="#cfa9bd"/>
    </radialGradient>
    <linearGradient id="pin-cap" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{R200}"/><stop offset="1" stop-color="{R300}"/>
    </linearGradient>
  </defs>
  <path d="M7 100V34C7 10 27 0 50 0S93 10 93 34V100" fill="none" stroke="{P600}" stroke-width="4.5" stroke-linecap="round"/>
  <path d="M93 34V100" stroke="{P_MID}" stroke-width="4.5"/>
  <path d="M16 56V70L30 79Z" fill="{R300}" stroke="{P600}" stroke-width="3" stroke-linejoin="round"/>
  <path d="M84 56V70L70 79Z" fill="{R300}" stroke="{P600}" stroke-width="3" stroke-linejoin="round"/>
  <g>
    <ellipse cx="31" cy="27" rx="13" ry="8.5" fill="{P_MID}"/>
    <ellipse cx="31" cy="22" rx="13" ry="8.5" fill="url(#pin-cap)" stroke="{P600}" stroke-width="3"/>
    <ellipse cx="69" cy="27" rx="13" ry="8.5" fill="{P_MID}"/>
    <ellipse cx="69" cy="22" rx="13" ry="8.5" fill="url(#pin-cap)" stroke="{P600}" stroke-width="3"/>
    <ellipse cx="50" cy="46" rx="13" ry="8.5" fill="{P_MID}"/>
    <ellipse cx="50" cy="41" rx="13" ry="8.5" fill="url(#pin-cap)" stroke="{P600}" stroke-width="3"/>
  </g>
  <g stroke="{P_MID}" stroke-width="11" stroke-linecap="round">
    <path d="M22 83 42 94M78 83 58 94"/>
  </g>
  <circle cx="22" cy="83" r="2.6" fill="{CREAM}"/>
  <circle cx="78" cy="83" r="2.6" fill="{CREAM}"/>
  <g fill="none" stroke="{R300}" stroke-width="3" stroke-linecap="round">
    <path d="M51 51C54 55 56 57 58 59" opacity="0.45"/>
    <path d="M49 58C51 61 53 63 55 64" opacity="0.8"/>
  </g>
  <circle cx="62" cy="67" r="9" fill="url(#pin-ball)" stroke="{P600}" stroke-width="2"/>
  <circle cx="59.2" cy="63.8" r="2.5" fill="#ffffff"/>''',
}

GLYPHS["ruscamodels"] = f'''
  <!-- RuscaModels: tre strati di modelli impilati e la freccia che li importa -->
  <path d="M50 66 92 78 50 92 8 78Z" fill="{P_MID}"/>
  <path d="M8 78V84L50 98V92Z" fill="{P900}" opacity="0.55"/><path d="M92 78V84L50 98V92Z" fill="{P900}" opacity="0.8"/>
  <path d="M50 50 92 62 50 76 8 62Z" fill="{P600}"/>
  <path d="M8 62V68L50 82V76Z" fill="{P_MID}" opacity="0.8"/><path d="M92 62V68L50 82V76Z" fill="{P900}" opacity="0.6"/>
  <path d="M50 34 92 46 50 60 8 46Z" fill="{R300}"/>
  <path d="M8 46V52L50 66V60Z" fill="{P600}" opacity="0.7"/><path d="M92 46V52L50 66V60Z" fill="{P_MID}" opacity="0.8"/>
  <path d="M50 4V30" stroke="{P500}" stroke-width="9" stroke-linecap="round"/>
  <path d="M36 20 50 34 64 20" fill="none" stroke="{P500}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>'''

GLYPHS["ruscavision"] = f'''
  <!-- RuscaVision: un televisore con l'antenna; sullo schermo il mondo, in basso il punto della registrazione -->
  <path d="M34 4 50 20 66 4" fill="none" stroke="{P_MID}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
  <rect x="4" y="20" width="92" height="70" rx="12" fill="{P_MID}"/>
  <rect x="12" y="28" width="62" height="54" rx="7" fill="{P900}"/>
  <circle cx="43" cy="55" r="19" fill="{R300}"/>
  <g fill="none" stroke="{P600}" stroke-width="3.2">
    <ellipse cx="43" cy="55" rx="8.5" ry="19"/>
    <path d="M24 55H62M27 45H59M27 65H59"/>
  </g>
  <circle cx="85" cy="40" r="5" fill="{R200}"/>
  <circle cx="85" cy="56" r="5" fill="{R200}"/>
  <circle cx="85" cy="74" r="6.5" fill="{P500}" stroke="{R300}" stroke-width="2.5"/>
  <path d="M22 90 18 98M78 90 82 98" stroke="{P_MID}" stroke-width="6" stroke-linecap="round"/>'''

TITLES = {"ruscacleaner": "RuscaCleaner", "ruscahub": "RuscaHub", "ruscamark": "RuscaMark",
          "ruscawriter": "RuscaWriter", "ruscallama": "RuscaLLama", "ruscatranslator": "RuscaTranslator",
          "ruscallisse": "RuscaLLisse", "ruscapinball": "RuscaPinball",
          "ruscadubbing": "RuscaDubbing", "ruscamodels": "RuscaModels",
          "ruscavision": "RuscaVision"}


def full_icon(tool):
    size = 128
    s = 116.0 / 308.0                     # l'anello occupa 116 px su 128
    tx, ty = 64 - BOX_C[0] * s, 64 - BOX_C[1] * s + 1
    hx, hy = HOLE_C[0] * s + tx, HOLE_C[1] * s + ty
    hr = HOLE_R * s
    g = 0.64 * hr * 2 / 100.0            # il simbolo occupa il 64% del foro
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">
  <title>{TITLES[tool]}</title>
  <desc>Icona di {TITLES[tool]}: l’emblema di RuscaLinux con il simbolo del tool al posto dell’aeroplanino. Generata da gen_icons.py.</desc>
  <defs>
    <linearGradient id="ring" x1="0.15" y1="0" x2="0.75" y2="1">
      <stop offset="0" stop-color="{P500}"/>
      <stop offset="0.5" stop-color="{P600}"/>
      <stop offset="1" stop-color="{P_MID}"/>
    </linearGradient>
    <radialGradient id="disc" cx="0.4" cy="0.35" r="0.75">
      <stop offset="0" stop-color="{CREAM}"/>
      <stop offset="1" stop-color="{R200}"/>
    </radialGradient>
  </defs>
  <!-- disco interno: dà al simbolo un fondo chiaro su qualsiasi sfondo -->
  <circle cx="{hx:.2f}" cy="{hy:.2f}" r="{hr + 1:.2f}" fill="url(#disc)"/>
  <!-- ombra sottile dell'anello (niente sfocature: resta nitida a ogni dimensione) -->
  <path d="{RING}" transform="translate({tx:.3f} {ty + 2:.3f}) scale({s:.5f})" fill="{P900}" opacity="0.22"/>
  <!-- anello dell'emblema RuscaLinux -->
  <path d="{RING}" transform="translate({tx:.3f} {ty:.3f}) scale({s:.5f})" fill="url(#ring)"/>
  <!-- simbolo del tool -->
  <g transform="translate({hx - 50 * g:.3f} {hy - 50 * g:.3f}) scale({g:.4f})">{GLYPHS[tool]}
  </g>
</svg>
'''


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    for tool in GLYPHS:
        with open(os.path.join(out, f"{tool}.svg"), "w", encoding="utf-8") as f:
            f.write(full_icon(tool))
        print("scritto", tool)
