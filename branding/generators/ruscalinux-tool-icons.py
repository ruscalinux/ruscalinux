#!/usr/bin/env python3
"""RuscaLinux OS Apps — generatore delle icone (GPL-3.0).

Lo stile e' quello dell'icona di RuscaLLisse: un'illustrazione rotonda su
fondo prugna, con la raggiera di stecche rosa dietro il soggetto (il segno
di famiglia) e l'anello Rosa 300 intorno. Ogni tool ha il suo soggetto,
disegnato con sfumature: una scopa, un ciak, una lama, un televisore...

Solo forme e sfumature, senza filtri ne' maschere: le icone si vedono uguali
in GNOME (librsvg) e come icona della finestra di RuscaPinball (pygame, che
legge gli SVG con nanosvg). RuscaLLisse ha la sua icona, il ritratto 3D di
Ellittica (branding/generators/ruscallisse-volto-3d/genera_volto_3d.py).

Uso: python3 ruscalinux-tool-icons.py <cartella-di-uscita>
Scrive <tool>.svg (128 px, disegnati in uno spazio 512) per ogni tool. Le
icone simboliche (16 px) restano quelle disegnate a mano.
"""
import math
import os
import sys

# Palette RuscaLinux (specifiche, sezione 4.1) e toni derivati
CREAM, R50, R100, R200 = "#fff7f0", "#fbf4f7", "#f9e6ef", "#f8d7e6"
R300, R400, R500 = "#f2a7c8", "#e77fb0", "#d65a96"
P400, P500, P600, P700, P800, P900 = "#a8336f", "#8a2b5f", "#7a2357", "#5c1a40", "#3a1028", "#2d0a1d"
INK = "#1a0511"

O = 256.0                     # centro dell'icona
R_IN = 236.0                  # dove finiscono le stecche della raggiera


def lin(id_, x1, y1, x2, y2, *stops):
    s = "".join(f'<stop offset="{o}" stop-color="{c}"{"" if a == 1 else f" stop-opacity={chr(34)}{a}{chr(34)}"}/>'
                for o, c, a in (st if len(st) == 3 else (*st, 1) for st in stops))
    return f'<linearGradient id="{id_}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{s}</linearGradient>'


def rad(id_, cx, cy, r, *stops, fx=None, fy=None):
    s = "".join(f'<stop offset="{o}" stop-color="{c}"{"" if a == 1 else f" stop-opacity={chr(34)}{a}{chr(34)}"}/>'
                for o, c, a in (st if len(st) == 3 else (*st, 1) for st in stops))
    f = f' fx="{fx}" fy="{fy}"' if fx is not None else ""
    return f'<radialGradient id="{id_}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{r}"{f}>{s}</radialGradient>'


def star(x, y, r, fill=CREAM, op=1):
    k = r * .18
    return (f'<path d="M{x} {y - r}C{x + k} {y - k} {x + k} {y - k} {x + r} {y}C{x + k} {y + k} {x + k} {y + k} '
            f'{x} {y + r}C{x - k} {y + k} {x - k} {y + k} {x - r} {y}C{x - k} {y - k} {x - k} {y - k} {x} {y - r}Z" '
            f'fill="{fill}" opacity="{op}"/>')


def glow(x, y, r, colore=R300, a=.55, id_=None):
    """Un alone morbido: un cerchio con una sfumatura che svanisce."""
    id_ = id_ or f"g{int(x)}_{int(y)}_{int(r)}"
    return (f'<defs>{rad(id_, x, y, r, (0, colore, a), (.45, colore, a * .45), (1, colore, 0))}</defs>'
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#{id_})"/>')


def raggiera(cx, cy, n=70, da=196, a=-16, r0=46):
    """Le stecche della raggiera, dal centro (cx, cy) fino al bordo interno
    dell'anello, come il copricapo di Ellittica."""
    linee, punte = [], []
    for i in range(n):
        t = math.radians(da + (a - da) * i / (n - 1))
        dx, dy = math.cos(t), -math.sin(t)
        # dove la stecca incontra il cerchio di raggio R_IN
        px, py = cx - O, cy - O
        b = px * dx + py * dy
        c = px * px + py * py - R_IN * R_IN
        t1 = -b + math.sqrt(max(0.0, b * b - c))
        x0, y0 = cx + dx * r0, cy + dy * r0
        x1, y1 = cx + dx * (t1 - 9), cy + dy * (t1 - 9)
        linee.append(f"M{x0:.1f} {y0:.1f}L{x1:.1f} {y1:.1f}")
        punte.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="3.6"/>')
    return (f'<path d="{"".join(linee)}" stroke="{R200}" stroke-width="3.2" stroke-linecap="round" opacity=".42"/>'
            f'<g fill="{R100}" opacity=".7">{"".join(punte)}</g>')


def icona(titolo, soggetto, centro=(256, 300), luce=(256, 280)):
    cx, cy = centro
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 512 512">
  <title>{titolo}</title>
  <desc>Icona di {titolo}, nello stile di RuscaLinux: il soggetto su fondo prugna, la raggiera e l'anello Rosa 300. Generata da branding/generators/ruscalinux-tool-icons.py.</desc>
  <defs>
    {rad("fondo", 256, 200, 300, (0, "#6a2049"), (.5, P800), (1, "#16040e"))}
    {rad("luce", luce[0], luce[1], 210, (0, R300, .55), (.5, R300, .16), (1, R300, 0))}
    {rad("ombra", 256, 256, 240, (0, INK, 0), (.7, INK, 0), (1, INK, .5))}
    {lin("anello", 60, 40, 450, 480, (0, R200), (.5, R300), (1, R400))}
  </defs>
  <circle cx="256" cy="256" r="246" fill="url(#fondo)"/>
  {raggiera(cx, cy)}
  <circle cx="256" cy="256" r="240" fill="url(#luce)"/>
  <circle cx="256" cy="256" r="240" fill="url(#ombra)"/>
  {soggetto}
  <circle cx="256" cy="256" r="238.5" fill="none" stroke="{INK}" stroke-width="3" opacity=".55"/>
  <circle cx="256" cy="256" r="246" fill="none" stroke="url(#anello)" stroke-width="13"/>
</svg>
'''


# ── i soggetti ───────────────────────────────────────────────────────────
def cleaner():
    setole = "".join(f'<path d="M{238 + i * 9} 330 Q{232 + i * 12} 380 {214 + i * 17} 432" stroke="{P600}" stroke-width="2.4" fill="none" opacity=".35"/>' for i in range(5))
    return f'''<defs>
    {lin("cl-man", 240, 0, 272, 0, (0, P400), (.45, P500), (1, P800))}
    {lin("cl-fer", 220, 0, 292, 0, (0, R200), (.5, R300), (1, R500))}
    {lin("cl-set", 0, 330, 0, 440, (0, R100), (.5, R300), (1, R400))}
  </defs>
  {glow(214, 372, 104, R300, .5, "cl-alone")}
  <g transform="rotate(32 256 300)">
    <rect x="244" y="84" width="26" height="236" rx="13" fill="url(#cl-man)"/>
    <rect x="249" y="92" width="6" height="214" rx="3" fill="{R200}" opacity=".35"/>
    <path d="M226 312H288L292 336H222Z" fill="url(#cl-fer)"/>
    <path d="M224 320H290" stroke="{P600}" stroke-width="3" opacity=".5"/>
    <path d="M222 336H292C306 372 322 404 338 438C300 452 214 452 176 438C192 404 208 372 222 336Z" fill="url(#cl-set)"/>
    {setole}
    <path d="M176 438C214 452 300 452 338 438" stroke="{P600}" stroke-width="3" fill="none" opacity=".4"/>
  </g>
  <path d="M96 404C120 376 150 372 170 388" stroke="{R200}" stroke-width="5" stroke-linecap="round" stroke-dasharray="2 14" fill="none" opacity=".8"/>
  {star(118, 330, 26)}{star(160, 286, 14, R200)}{star(92, 380, 12, R200, .8)}{star(372, 150, 18, CREAM, .9)}
  <g fill="{CREAM}" opacity=".7"><circle cx="140" cy="352" r="4"/><circle cx="118" cy="416" r="3"/><circle cx="182" cy="340" r="3"/></g>'''


def dubbing():
    fori = "".join(f'<rect x="{126 + i * 40}" y="382" width="18" height="13" rx="3"/><rect x="{126 + i * 40}" y="434" width="18" height="13" rx="3"/>' for i in range(7))
    fot = "".join(f'<rect x="{126 + i * 56}" y="401" width="46" height="26" rx="4"/>' for i in range(5))
    strisce = "".join(f'<path d="M{150 + i * 46} 0l28 0l-22 46h-28Z"/>' for i in range(5))
    return f'''<defs>
    {lin("du-cor", 0, 210, 0, 360, (0, P500), (1, P800))}
    {lin("du-fil", 0, 376, 0, 460, (0, P700), (1, INK))}
    {lin("du-ast", 0, 0, 0, 46, (0, R100), (1, R300))}
  </defs>
  {glow(256, 280, 170, R300, .45, "du-alone")}
  <g transform="rotate(-6 256 420)">
    <rect x="112" y="374" width="288" height="80" rx="10" fill="url(#du-fil)"/>
    <g fill="{R100}" opacity=".85">{fori}</g>
    <g fill="{R300}" opacity=".55">{fot}</g>
  </g>
  <rect x="146" y="214" width="220" height="150" rx="14" fill="url(#du-cor)"/>
  <rect x="152" y="220" width="208" height="10" rx="5" fill="{R300}" opacity=".35"/>
  <path d="M176 262H300M176 292H272M176 322H318" stroke="{R200}" stroke-width="9" stroke-linecap="round" opacity=".85"/>
  <g transform="translate(146 160) rotate(-14 0 54)">
    <rect x="0" y="0" width="226" height="46" rx="8" fill="url(#du-ast)"/>
    <g fill="{P700}" transform="translate(-118 0)">{strisce}</g>
  </g>
  <rect x="146" y="206" width="226" height="16" rx="6" fill="{P900}"/>
  <circle cx="160" cy="214" r="9" fill="{R200}"/>
  <g fill="none" stroke="{R300}" stroke-width="10" stroke-linecap="round">
    <path d="M392 236a46 46 0 0 1 0 74"/><path d="M418 208a84 84 0 0 1 0 130" stroke="{R200}" opacity=".7"/>
  </g>'''


def english():
    """Le cuffie intorno a un fumetto: ascoltare il parlato vero, una frase
    alla volta. Le onde escono dal fumetto verso le cuffie."""
    return f'''<defs>
    {lin("en-arc", 0, 96, 0, 300, (0, R300), (.5, P400), (1, P700))}
    {lin("en-cup", 0, 250, 0, 400, (0, P500), (1, P900))}
    {lin("en-pad", 0, 250, 0, 400, (0, R200), (1, R400))}
    {lin("en-fum", 0, 200, 0, 360, (0, CREAM), (.6, R100), (1, R300))}
  </defs>
  {glow(256, 280, 170, R300, .5, "en-alone")}
  <path d="M120 300V250a136 136 0 0 1 272 0v50" fill="none" stroke="url(#en-arc)" stroke-width="26" stroke-linecap="round"/>
  <path d="M146 196a118 118 0 0 1 62 -60" fill="none" stroke="{CREAM}" stroke-width="7" stroke-linecap="round" opacity=".45"/>
  <rect x="86" y="262" width="74" height="132" rx="30" fill="url(#en-cup)"/>
  <rect x="352" y="262" width="74" height="132" rx="30" fill="url(#en-cup)"/>
  <rect x="140" y="276" width="30" height="104" rx="14" fill="url(#en-pad)"/>
  <rect x="342" y="276" width="30" height="104" rx="14" fill="url(#en-pad)"/>
  <path d="M196 214h120a34 34 0 0 1 34 34v62a34 34 0 0 1 -34 34h-52l-34 34v-34h-34a34 34 0 0 1 -34 -34v-62a34 34 0 0 1 34 -34Z" fill="url(#en-fum)"/>
  <g stroke="{P600}" stroke-width="12" stroke-linecap="round">
    <path d="M214 262v30"/><path d="M240 246v62"/><path d="M266 234v86" opacity=".9"/><path d="M292 250v54"/><path d="M318 266v22"/>
  </g>
  {star(386, 176, 20, CREAM, .9)}{star(130, 168, 12, R200, .9)}'''


def flash():
    """Una chiavetta USB inclinata con un lampo: l'immagine che passa dal
    file alla chiavetta. Dal connettore escono tre righe di luce."""
    return f'''<defs>
    {lin("fl-cor", 190, 0, 322, 0, (0, P400), (.45, P500), (1, P800))}
    {lin("fl-met", 214, 0, 298, 0, (0, R100), (.5, CREAM), (1, R300))}
    {lin("fl-lam", 0, 230, 0, 380, (0, CREAM), (.6, R100), (1, R300))}
  </defs>
  {glow(256, 300, 170, R300, .5, "fl-alone")}
  <g transform="rotate(35 256 300)">
    <rect x="218" y="132" width="76" height="66" rx="6" fill="url(#fl-met)"/>
    <rect x="234" y="148" width="16" height="16" rx="3" fill="{P700}"/>
    <rect x="262" y="148" width="16" height="16" rx="3" fill="{P700}"/>
    <path d="M218 192H294" stroke="{P600}" stroke-width="4" opacity=".4"/>
    <rect x="192" y="194" width="128" height="244" rx="30" fill="url(#fl-cor)"/>
    <rect x="202" y="206" width="14" height="216" rx="7" fill="{R200}" opacity=".3"/>
    <circle cx="256" cy="412" r="9" fill="{R300}" opacity=".8"/>
    <path d="M272 236L222 318H254L238 388L292 296H260Z" fill="url(#fl-lam)"/>
  </g>
  <g stroke="{R200}" stroke-width="8" stroke-linecap="round" opacity=".85">
    <path d="M378 118l26 -26"/><path d="M398 156l36 -8" opacity=".75"/><path d="M342 96l8 -34" opacity=".75"/>
  </g>
  {star(132, 196, 22)}{star(400, 360, 14, R200, .9)}{star(112, 398, 12, R200, .8)}'''


def hub():
    def tessera(x, y, ang, fondo, segno, id_):
        return f'''<g transform="translate({x} {y}) rotate({ang})">
      <rect x="-40" y="-40" width="80" height="80" rx="20" fill="url(#{id_})"/>
      <rect x="-34" y="-36" width="68" height="18" rx="9" fill="{CREAM}" opacity=".35"/>
      {segno}</g>'''
    return f'''<defs>
    {lin("hu-sin", 120, 0, 256, 0, (0, P500), (1, P700))}
    {lin("hu-des", 256, 0, 392, 0, (0, P700), (1, P900))}
    {lin("hu-in", 0, 268, 0, 330, (0, R400), (1, P600))}
    {lin("hu-t1", 0, -40, 0, 40, (0, R100), (1, R300))}
    {lin("hu-t2", 0, -40, 0, 40, (0, R300), (1, R500))}
    {lin("hu-t3", 0, -40, 0, 40, (0, CREAM), (1, R200))}
  </defs>
  {glow(256, 300, 150, R300, .7, "hu-alone")}
  <path d="M120 300L256 260L392 300L256 340Z" fill="url(#hu-in)"/>
  {glow(256, 300, 90, CREAM, .8, "hu-bagliore")}
  {tessera(186, 196, -16, "", f'<circle r="15" fill="{P700}"/>', "hu-t1")}
  {tessera(330, 176, 14, "", f'<path d="M-18 14L0 -18L18 14Z" fill="{CREAM}"/>', "hu-t2")}
  {tessera(258, 116, 4, "", f'<path d="M-16 0H16M0 -16V16" stroke="{P600}" stroke-width="9" stroke-linecap="round"/>', "hu-t3")}
  <path d="M120 300L256 340V448L120 408Z" fill="url(#hu-sin)"/>
  <path d="M392 300L256 340V448L392 408Z" fill="url(#hu-des)"/>
  <path d="M120 300L256 340L392 300" fill="none" stroke="{R200}" stroke-width="5" stroke-linejoin="round"/>
  <path d="M120 300L66 262L196 226L256 260Z" fill="{P500}"/>
  <path d="M392 300L446 262L316 226L256 260Z" fill="{P700}"/>
  <path d="M120 300L66 262L196 226" fill="none" stroke="{R300}" stroke-width="4" stroke-linejoin="round" opacity=".7"/>
  <path d="M256 352V440" stroke="{R300}" stroke-width="3" opacity=".4"/>
  <path d="M176 372l40 12M176 392l24 7" stroke="{R200}" stroke-width="7" stroke-linecap="round" opacity=".55"/>'''


def llama():
    lana = "".join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for x, y, r in
                   ((262, 196, 19), (282, 184, 20), (304, 186, 18), (246, 212, 15), (322, 198, 13)))
    collo = "".join(f'<path d="M{212 + i * 6} {330 + i * 34}q20 -10 40 0t40 0" stroke="{R200}" stroke-width="4" fill="none" opacity=".6"/>' for i in range(3))
    return f'''<defs>
    {lin("ll-pel", 200, 180, 380, 420, (0, CREAM), (.55, R100), (1, R300))}
    {lin("ll-col", 180, 0, 330, 0, (0, R300), (.4, R100), (1, R200))}
    {lin("ll-fum", 90, 110, 220, 210, (0, R300), (1, R500))}
  </defs>
  {glow(286, 270, 170, R300, .55, "ll-alone")}
  <path d="M184 474C194 404 206 340 228 290L326 292C318 352 322 414 336 482A238 238 0 0 1 184 474Z" fill="url(#ll-col)"/>
  {collo}
  <path d="M246 210C232 166 234 128 252 100C268 128 272 168 268 206Z" fill="url(#ll-pel)"/>
  <path d="M252 118C256 140 260 168 260 196" stroke="{R400}" stroke-width="6" stroke-linecap="round" fill="none" opacity=".6"/>
  <path d="M290 206C286 162 296 126 318 104C330 134 324 172 310 208Z" fill="url(#ll-pel)"/>
  <path d="M316 122C312 146 306 172 302 198" stroke="{R400}" stroke-width="6" stroke-linecap="round" fill="none" opacity=".6"/>
  <ellipse cx="288" cy="250" rx="64" ry="54" transform="rotate(-8 288 250)" fill="url(#ll-pel)"/>
  <ellipse cx="350" cy="270" rx="46" ry="34" transform="rotate(10 350 270)" fill="url(#ll-pel)"/>
  <g fill="{CREAM}">{lana}</g>
  <path d="M302 236Q316 224 332 234Q318 248 302 236Z" fill="{P800}"/>
  <circle cx="318" cy="236" r="6" fill="{INK}"/><circle cx="320" cy="233" r="2.2" fill="{CREAM}"/>
  <path d="M298 232Q316 214 338 230" stroke="{INK}" stroke-width="4" fill="none" stroke-linecap="round"/>
  <path d="M302 226l-6 -9M310 221l-3 -10M320 219l1 -10M330 222l4 -9" stroke="{INK}" stroke-width="2.6" stroke-linecap="round"/>
  <path d="M376 262q8 -6 14 2" stroke="{P700}" stroke-width="4" fill="none" stroke-linecap="round"/>
  <path d="M352 292q14 8 30 -4" stroke="{P600}" stroke-width="4" fill="none" stroke-linecap="round"/>
  <ellipse cx="286" cy="270" rx="16" ry="9" fill="{R300}" opacity=".5"/>
  <path d="M92 136a24 24 0 0 1 24 -24h96a24 24 0 0 1 24 24v44a24 24 0 0 1 -24 24h-46l-30 30v-30h-20a24 24 0 0 1 -24 -24Z" fill="url(#ll-fum)"/>
  {star(164, 158, 26)}{star(208, 132, 10, CREAM, .85)}<circle cx="122" cy="176" r="5" fill="{CREAM}" opacity=".8"/>'''


def mark():
    return f'''<defs>
    {lin("ma-fog", 150, 110, 360, 430, (0, CREAM), (1, R200))}
    {lin("ma-pen", 0, 0, 40, 0, (0, P400), (.45, P600), (1, P900))}
    {lin("ma-pun", 0, 0, 40, 0, (0, R200), (1, R400))}
  </defs>
  {glow(250, 280, 170, R300, .5, "ma-alone")}
  <g transform="rotate(-7 256 280)">
    <path d="M150 112H320L364 156V430H150Z" fill="url(#ma-fog)"/>
    <path d="M320 112V156H364Z" fill="{R300}"/>
    <path d="M178 150l-8 56M206 150l-8 56M164 166h48M160 190h48" stroke="{P600}" stroke-width="10" stroke-linecap="round"/>
    <rect x="226" y="158" width="92" height="26" rx="13" fill="{P700}"/>
    <rect x="174" y="282" width="150" height="34" rx="6" fill="{R300}" opacity=".75"/>
    <path d="M176 240H334M176 300H318M176 356H330M176 396H286" stroke="{P500}" stroke-width="11" stroke-linecap="round" opacity=".55"/>
  </g>
  <g transform="translate(352 300) rotate(36)">
    <rect x="-22" y="-150" width="44" height="170" rx="16" fill="url(#ma-pen)"/>
    <rect x="-16" y="-142" width="9" height="150" rx="4.5" fill="{R200}" opacity=".3"/>
    <rect x="-24" y="-60" width="48" height="16" rx="5" fill="{R300}"/>
    <path d="M-22 20H22L14 58H-14Z" fill="{P800}"/>
    <path d="M-14 58H14L6 86H-6Z" fill="url(#ma-pun)"/>
  </g>
  {star(388, 156, 16, CREAM, .9)}'''


def models():
    def lastra(y, alto, basso, lato, id_=None, bordo=R200):
        return f'''<path d="M256 {y - 64}L392 {y}L256 {y + 64}L120 {y}Z" fill="{alto}"/>
    <path d="M120 {y}L256 {y + 64}V{y + 84}L120 {y + 20}Z" fill="{lato}"/>
    <path d="M392 {y}L256 {y + 64}V{y + 84}L392 {y + 20}Z" fill="{basso}"/>
    <path d="M120 {y}L256 {y - 64}L392 {y}" fill="none" stroke="{bordo}" stroke-width="4" stroke-linejoin="round" opacity=".8"/>'''
    return f'''<defs>
    {lin("mo-a", 120, 0, 392, 0, (0, CREAM), (1, R300))}
    {lin("mo-b", 120, 0, 392, 0, (0, R300), (1, R500))}
    {lin("mo-c", 120, 0, 392, 0, (0, P500), (1, P700))}
    {lin("mo-fr", 0, 40, 0, 200, (0, R300, 0), (.4, R300, .8), (1, CREAM))}
  </defs>
  {glow(256, 340, 180, R300, .55, "mo-alone")}
  {lastra(400, "url(#mo-c)", P900, P800, bordo=R400)}
  {lastra(340, "url(#mo-b)", P700, P600)}
  {lastra(280, "url(#mo-a)", R400, R300, bordo=CREAM)}
  {glow(256, 270, 70, CREAM, .7, "mo-luce")}
  <path d="M256 44V186" stroke="url(#mo-fr)" stroke-width="26" stroke-linecap="round"/>
  <path d="M214 150L256 194L298 150" fill="none" stroke="{CREAM}" stroke-width="26" stroke-linecap="round" stroke-linejoin="round"/>
  {star(160, 214, 14, CREAM, .85)}{star(356, 196, 10, R200, .9)}'''


def pinball():
    return f'''<defs>
    {lin("pi-tav", 0, 110, 0, 440, (0, P700), (1, P900))}
    {lin("pi-bor", 0, 110, 0, 440, (0, R200), (1, R400))}
    {rad("pi-pal", 300, 330, 34, (0, CREAM), (.45, R100), (1, R400), fx=290, fy=318)}
    {lin("pi-fun", 0, -18, 0, 18, (0, R100), (1, R400))}
  </defs>
  {glow(256, 270, 180, R300, .45, "pi-alone")}
  <path d="M196 108H316L404 440H108Z" fill="url(#pi-tav)"/>
  <path d="M196 108H316L404 440H108Z" fill="none" stroke="url(#pi-bor)" stroke-width="12" stroke-linejoin="round"/>
  <path d="M200 120Q256 96 312 120" stroke="{R300}" stroke-width="6" fill="none"/>
  {glow(220, 190, 44, R300, .7, "pi-l1")}{glow(292, 190, 44, R300, .7, "pi-l2")}{glow(256, 246, 48, R300, .7, "pi-l3")}
  <g>
    <ellipse cx="220" cy="196" rx="30" ry="14" fill="{P900}"/><ellipse cx="220" cy="186" rx="30" ry="14" fill="url(#pi-fun)" transform="translate(0 0)"/>
    <ellipse cx="292" cy="196" rx="30" ry="14" fill="{P900}"/><ellipse cx="292" cy="186" rx="30" ry="14" fill="url(#pi-fun)"/>
    <ellipse cx="256" cy="252" rx="32" ry="15" fill="{P900}"/><ellipse cx="256" cy="242" rx="32" ry="15" fill="url(#pi-fun)"/>
  </g>
  <path d="M150 330V372L196 396Z" fill="{R300}"/><path d="M362 330V372L316 396Z" fill="{R300}"/>
  <path d="M150 330V372L196 396" fill="none" stroke="{CREAM}" stroke-width="4" stroke-linejoin="round" opacity=".7"/>
  <g stroke="{R100}" stroke-width="18" stroke-linecap="round"><path d="M176 404L232 426"/><path d="M336 404L280 426"/></g>
  <path d="M206 140l10 14 10 -14M286 140l10 14 10 -14" stroke="{R400}" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M262 286L294 318" stroke="{R200}" stroke-width="16" stroke-linecap="round" opacity=".25"/>
  <circle cx="304" cy="330" r="22" fill="url(#pi-pal)"/>
  <circle cx="297" cy="322" r="6" fill="#ffffff" opacity=".9"/>'''


def translator():
    return f'''<defs>
    {lin("tr-a", 90, 110, 290, 300, (0, P500), (1, P800))}
    {lin("tr-b", 220, 200, 420, 420, (0, CREAM), (1, R200))}
  </defs>
  {glow(256, 270, 175, R300, .5, "tr-alone")}
  <rect x="96" y="106" width="214" height="162" rx="34" fill="url(#tr-a)"/>
  <path d="M136 260L122 316L182 262Z" fill="{P700}"/>
  <path d="M100 140a30 30 0 0 1 30 -30h146" stroke="{R300}" stroke-width="5" fill="none" opacity=".55" stroke-linecap="round"/>
  <path d="M166 238L204 130L242 238M180 200H228" fill="none" stroke="{CREAM}" stroke-width="20" stroke-linecap="round" stroke-linejoin="round"/>
  <rect x="206" y="236" width="210" height="158" rx="34" fill="url(#tr-b)"/>
  <path d="M330 386L382 438L372 386Z" fill="{R200}"/>
  <g stroke="{P700}" stroke-width="14" stroke-linecap="round" stroke-linejoin="round" fill="none">
    <path d="M262 278H364M313 262V300"/><path d="M276 312H350L330 356"/><path d="M302 330C296 352 280 368 262 376M326 342C338 356 352 368 370 374"/>
  </g>
  <g fill="none" stroke="{R300}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round">
    <path d="M380 156a64 64 0 0 1 28 50"/><path d="M394 196l14 12 10 -16"/>
    <path d="M132 362a64 64 0 0 1 -22 -48"/><path d="M118 324l-8 -12 -12 14"/>
  </g>'''


def vision():
    meridiani = f'''<ellipse cx="236" cy="286" rx="30" ry="62"/><path d="M174 286H298M184 254H288M184 318H288"/>'''
    return f'''<defs>
    {lin("vi-mob", 0, 170, 0, 410, (0, P500), (1, P800))}
    {rad("vi-sch", 236, 270, 110, (0, CREAM), (.45, R200), (1, R400))}
    {lin("vi-man", 0, 0, 0, 30, (0, R100), (1, R400))}
  </defs>
  {glow(250, 290, 180, R300, .5, "vi-alone")}
  <path d="M200 168L150 92M300 168L364 86" stroke="{R200}" stroke-width="9" stroke-linecap="round"/>
  <circle cx="150" cy="92" r="13" fill="{R300}"/><circle cx="364" cy="86" r="13" fill="{R300}"/>
  <path d="M206 176a46 30 0 0 1 92 0Z" fill="{P700}"/>
  <path d="M176 400L158 446M336 400L354 446" stroke="{P800}" stroke-width="16" stroke-linecap="round"/>
  <rect x="104" y="170" width="306" height="236" rx="40" fill="url(#vi-mob)"/>
  <rect x="112" y="178" width="290" height="14" rx="7" fill="{R300}" opacity=".3"/>
  <rect x="128" y="196" width="216" height="182" rx="42" fill="{INK}"/>
  <rect x="136" y="204" width="200" height="166" rx="36" fill="url(#vi-sch)"/>
  <g fill="none" stroke="{P600}" stroke-width="6" opacity=".75">{meridiani}<circle cx="236" cy="286" r="62"/></g>
  <path d="M152 222q40 -14 80 -6" stroke="#ffffff" stroke-width="8" stroke-linecap="round" opacity=".55" fill="none"/>
  <circle cx="374" cy="226" r="17" fill="url(#vi-man)"/><circle cx="374" cy="272" r="17" fill="url(#vi-man)"/>
  <path d="M374 214v12M374 260v12" stroke="{P700}" stroke-width="5" stroke-linecap="round"/>
  {glow(374, 340, 34, "#ff6aa8", .8, "vi-rec-alone")}
  <circle cx="374" cy="340" r="15" fill="#f0447f" stroke="{R100}" stroke-width="4"/>'''


def vox():
    griglia = "".join(f'<path d="M{214} {148 + i * 22}H{298}"/>' for i in range(7))
    return f'''<defs>
    {lin("vo-cap", 200, 0, 312, 0, (0, R100), (.35, CREAM), (.7, R300), (1, R500))}
    {lin("vo-ste", 0, 0, 30, 0, (0, P400), (1, P800))}
    {lin("vo-bas", 0, 420, 0, 460, (0, P500), (1, P900))}
  </defs>
  {glow(256, 230, 160, R300, .6, "vo-alone")}
  <path d="M186 214v26a70 70 0 0 0 140 0v-26" fill="none" stroke="{P600}" stroke-width="16" stroke-linecap="round"/>
  <rect x="241" y="304" width="30" height="124" rx="6" fill="url(#vo-ste)"/>
  <ellipse cx="256" cy="438" rx="86" ry="22" fill="url(#vo-bas)"/>
  <ellipse cx="256" cy="430" rx="80" ry="16" fill="{P500}"/>
  <rect x="198" y="112" width="116" height="196" rx="58" fill="url(#vo-cap)"/>
  <g stroke="{P600}" stroke-width="7" stroke-linecap="round" opacity=".55">{griglia}</g>
  <rect x="198" y="204" width="116" height="18" fill="{P700}" opacity=".85"/>
  <path d="M214 128q20 -10 42 -10" stroke="#ffffff" stroke-width="8" stroke-linecap="round" opacity=".6" fill="none"/>
  <g fill="none" stroke="{R300}" stroke-width="11" stroke-linecap="round">
    <path d="M156 160a110 110 0 0 0 0 120"/><path d="M118 136a150 150 0 0 0 0 168" stroke="{R200}" opacity=".6"/>
  </g>
  <g stroke="{R100}" stroke-width="12" stroke-linecap="round">
    <path d="M352 170H418"/><path d="M352 206H400"/><path d="M352 242H426"/><path d="M352 278H390" opacity=".7"/>
  </g>'''


def writer():
    righe = "".join(f'<path d="M{150 + (i % 2) * 2} {342 + i * 18}q48 -8 92 2" stroke="{P500}" stroke-width="5" stroke-linecap="round" fill="none" opacity=".35"/>' for i in range(4))
    righe2 = "".join(f'<path d="M{272} {344 + i * 18}q48 -10 92 -2" stroke="{P500}" stroke-width="5" stroke-linecap="round" fill="none" opacity=".35"/>' for i in range(4))
    return f'''<defs>
    {lin("wr-pag", 0, 320, 0, 450, (0, CREAM), (1, R200))}
    {lin("wr-cop", 0, 330, 0, 470, (0, P500), (1, P800))}
    {lin("wr-pen", 220, 0, 300, 0, (0, R100), (.45, R300), (1, R500))}
    {lin("wr-cor", 230, 0, 290, 0, (0, P400), (.5, P600), (1, P900))}
  </defs>
  {glow(256, 300, 180, R300, .5, "wr-alone")}
  <path d="M112 340Q184 314 256 340Q328 314 400 340V444Q328 420 256 444Q184 420 112 444Z" fill="url(#wr-cop)"/>
  <path d="M126 326Q191 296 256 326V430Q191 402 126 430Z" fill="url(#wr-pag)"/>
  <path d="M386 326Q321 296 256 326V430Q321 402 386 430Z" fill="url(#wr-pag)"/>
  <path d="M256 326V430" stroke="{R400}" stroke-width="4"/>
  {righe}{righe2}
  <g transform="rotate(14 256 240)">
    <rect x="232" y="40" width="48" height="126" rx="20" fill="url(#wr-cor)"/>
    <rect x="240" y="48" width="9" height="110" rx="4.5" fill="{R200}" opacity=".3"/>
    <rect x="228" y="150" width="56" height="20" rx="6" fill="{R300}"/>
    <path d="M226 170H286C292 214 276 262 256 300C236 262 220 214 226 170Z" fill="url(#wr-pen)"/>
    <path d="M256 222V296" stroke="{P800}" stroke-width="4" stroke-linecap="round"/>
    <circle cx="256" cy="216" r="9" fill="{P800}"/>
    <path d="M236 180Q236 220 248 256" stroke="#ffffff" stroke-width="5" opacity=".5" fill="none" stroke-linecap="round"/>
  </g>
  <path d="M232 306q8 14 0 22q-8 -8 0 -22Z" fill="{P700}" opacity=".8"/>
  {star(150, 196, 16, CREAM, .9)}{star(372, 150, 12, R200, .9)}'''


SOGGETTI = {
    "ruscacleaner": ("RuscaCleaner", cleaner),
    "ruscadubbing": ("RuscaDubbing", dubbing),
    "ruscaenglish": ("RuscaEnglish", english),
    "ruscaflash": ("RuscaFlash", flash),
    "ruscahub": ("RuscaHub", hub),
    "ruscallama": ("RuscaLLama", llama),
    "ruscamark": ("RuscaMark", mark),
    "ruscamodels": ("RuscaModels", models),
    "ruscapinball": ("RuscaPinball", pinball),
    "ruscatranslator": ("RuscaTranslator", translator),
    "ruscavision": ("RuscaVision", vision),
    "ruscavox": ("RuscaVox", vox),
    "ruscawriter": ("RuscaWriter", writer),
}


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    for tool, (titolo, f) in SOGGETTI.items():
        with open(os.path.join(out, f"{tool}.svg"), "w", encoding="utf-8") as fh:
            fh.write(icona(titolo, f()))
        print("scritto", tool)
