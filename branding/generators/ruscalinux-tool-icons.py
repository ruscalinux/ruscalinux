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
  <!-- Ellittica: diva del muto con la cuffia e il copricapo a raggiera, kohl, bocca a cuore, orecchini con l'aeroplanino -->
  <defs>
    <radialGradient id="ell-skin" cx="0.42" cy="0.38" r="0.7">
      <stop offset="0" stop-color="#fffaf8"/><stop offset="1" stop-color="#efd3de"/>
    </radialGradient>
    <linearGradient id="ell-cap" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{P600}"/><stop offset="1" stop-color="{P_MID}"/>
    </linearGradient>
  </defs>
  <g transform="translate(50 58) scale(1.28) translate(-50 -58)">
  <g stroke="{R300}" stroke-width="2.2" stroke-linecap="round"><path d="M73.6 53.5L98.3 57.5"/><path d="M74.0 50.8L99.0 51.7"/><path d="M73.9 48.1L98.8 46.0"/><path d="M73.4 45.5L97.7 40.3"/><path d="M72.4 42.9L95.8 34.8"/><path d="M71.1 40.5L93.1 29.5"/><path d="M69.4 38.2L89.6 24.6"/><path d="M67.3 36.1L85.3 20.2"/><path d="M64.9 34.3L80.5 16.3"/><path d="M62.3 32.8L75.1 13.1"/><path d="M59.4 31.6L69.2 10.4"/><path d="M56.4 30.7L63.0 8.5"/><path d="M53.2 30.2L56.6 7.4"/><path d="M50.0 30.0L50.0 7.0"/><path d="M46.8 30.2L43.4 7.4"/><path d="M43.6 30.7L37.0 8.5"/><path d="M40.6 31.6L30.8 10.4"/><path d="M37.7 32.8L24.9 13.1"/><path d="M35.1 34.3L19.5 16.3"/><path d="M32.7 36.1L14.7 20.2"/><path d="M30.6 38.2L10.4 24.6"/><path d="M28.9 40.5L6.9 29.5"/><path d="M27.6 42.9L4.2 34.8"/><path d="M26.6 45.5L2.3 40.3"/><path d="M26.1 48.1L1.2 46.0"/><path d="M26.0 50.8L1.0 51.7"/><path d="M26.4 53.5L1.7 57.5"/></g>
  <g fill="{R200}"><circle cx="98.3" cy="57.5" r="1.5"/><circle cx="99.0" cy="51.7" r="1.5"/><circle cx="98.8" cy="46.0" r="1.5"/><circle cx="97.7" cy="40.3" r="1.5"/><circle cx="95.8" cy="34.8" r="1.5"/><circle cx="93.1" cy="29.5" r="1.5"/><circle cx="89.6" cy="24.6" r="1.5"/><circle cx="85.3" cy="20.2" r="1.5"/><circle cx="80.5" cy="16.3" r="1.5"/><circle cx="75.1" cy="13.1" r="1.5"/><circle cx="69.2" cy="10.4" r="1.5"/><circle cx="63.0" cy="8.5" r="1.5"/><circle cx="56.6" cy="7.4" r="1.5"/><circle cx="50.0" cy="7.0" r="1.5"/><circle cx="43.4" cy="7.4" r="1.5"/><circle cx="37.0" cy="8.5" r="1.5"/><circle cx="30.8" cy="10.4" r="1.5"/><circle cx="24.9" cy="13.1" r="1.5"/><circle cx="19.5" cy="16.3" r="1.5"/><circle cx="14.7" cy="20.2" r="1.5"/><circle cx="10.4" cy="24.6" r="1.5"/><circle cx="6.9" cy="29.5" r="1.5"/><circle cx="4.2" cy="34.8" r="1.5"/><circle cx="2.3" cy="40.3" r="1.5"/><circle cx="1.2" cy="46.0" r="1.5"/><circle cx="1.0" cy="51.7" r="1.5"/><circle cx="1.7" cy="57.5" r="1.5"/></g>
  <path d="M14 100C16 89 30 84 50 84C70 84 84 89 86 100Z" fill="#f2c9dc"/>
  <path d="M30 88Q50 97 70 88" fill="none" stroke="{R300}" stroke-width="1.6" stroke-dasharray="0.1 3.2" stroke-linecap="round"/>
  <path d="M43 74H57V86Q50 89 43 86Z" fill="#eccbd9"/>
  <ellipse cx="50" cy="62" rx="17" ry="20" fill="url(#ell-skin)"/>
  <path d="M29 52C29 22 71 22 71 52Z" fill="url(#ell-cap)"/>
  <g stroke="{R300}" stroke-width="1.1" stroke-linecap="round" opacity="0.7"><path d="M50 47L60.4 41.0"/><path d="M50 47L57.7 37.8"/><path d="M50 47L54.1 35.7"/><path d="M50 47L50.0 35.0"/><path d="M50 47L45.9 35.7"/><path d="M50 47L42.3 37.8"/><path d="M50 47L39.6 41.0"/></g>
  <path d="M28 50H72V54.5H28Z" fill="{P600}"/>
  <path d="M28 50H34V64Q30 64 28 60Z" fill="{P_MID}"/><path d="M72 50H66V64Q70 64 72 60Z" fill="{P_MID}"/>
  <ellipse cx="43" cy="59" rx="6.5" ry="4.6" fill="{P800}" opacity="0.45"/>
  <ellipse cx="57" cy="59" rx="6.5" ry="4.6" fill="{P800}" opacity="0.45"/>
  <ellipse cx="43" cy="59.5" rx="4.3" ry="2.7" fill="#fcf7f9"/>
  <ellipse cx="57" cy="59.5" rx="4.3" ry="2.7" fill="#fcf7f9"/>
  <circle cx="43" cy="59.5" r="2.3" fill="#a07890"/><circle cx="57" cy="59.5" r="2.3" fill="#a07890"/>
  <circle cx="43" cy="59.5" r="1.1" fill="{P900}"/><circle cx="57" cy="59.5" r="1.1" fill="{P900}"/>
  <path d="M38 59.5Q43 54.5 48 59M52 59Q57 54.5 62 59.5" fill="none" stroke="#12030a" stroke-width="1.5" stroke-linecap="round"/>
  <path d="M37.5 55.5Q43 52.5 48 55M52 55Q57 52.5 62.5 55.5" fill="none" stroke="{P900}" stroke-width="0.9" stroke-linecap="round"/>
  <path d="M45.5 73Q48 70.5 50 72Q52 70.5 54.5 73Q52.5 76.5 50 76.5Q47.5 76.5 45.5 73Z" fill="#491532"/>
  <g stroke="{P600}" stroke-width="1"><path d="M31 63Q28 68 31 72Q34 68 31 63Z" fill="{R200}"/><path d="M69 63Q66 68 69 72Q72 68 69 63Z" fill="{R200}"/></g>
  <path d="M31 72.5 33.5 78 31 76.5 28.5 78ZM69 72.5 71.5 78 69 76.5 66.5 78Z" fill="{CREAM}" stroke="{P600}" stroke-width="0.7" stroke-linejoin="round"/>
  </g>''',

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
