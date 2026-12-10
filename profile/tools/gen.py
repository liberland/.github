"""Generate profile graphics (SVG masters with embedded font subsets) for github.com/liberland.

Cards and section headers are sized so that text stays legible when GitHub scales
them down on a phone (a half-width card is ~185 px wide on an iPhone).
PNG versions are rendered from these SVGs by render.js.
"""
import base64, io, json, os, sys
from xml.sax.saxutils import escape
from fontTools.ttLib import TTFont
from fontTools import subset

FS = os.path.join(os.path.dirname(__file__), 'node_modules/@fontsource/')
FONTS = {
    ('LLDisplay', 500): FS + 'playfair-display/files/playfair-display-latin-500-normal.woff2',
    ('LLText', 400):    FS + 'inter/files/inter-latin-400-normal.woff2',
    ('LLText', 600):    FS + 'inter/files/inter-latin-600-normal.woff2',
    ('LLMono', 500):    FS + 'jetbrains-mono/files/jetbrains-mono-latin-500-normal.woff2',
}
_tt = {k: TTFont(v) for k, v in FONTS.items()}

def width(text, fam, w, size, ls=0.0):
    f = _tt[(fam, w)]; cmap = f.getBestCmap(); hm = f['hmtx']; upm = f['head'].unitsPerEm
    adv = sum(hm[cmap.get(ord(c), cmap[ord('?')])][0] for c in text)
    return adv * size / upm + ls * len(text)

def wrap(text, fam, w, size, maxw):
    lines, cur = [], ''
    for word in text.split(' '):
        t = (cur + ' ' + word).strip()
        if width(t, fam, w, size) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = word
    lines.append(cur)
    return lines

def font_css(used):
    css = ''
    for (fam, w), chars in sorted(used.items()):
        opts = subset.Options(); opts.flavor = 'woff2'; opts.layout_features = ['kern', 'liga']
        opts.name_IDs = []; opts.notdef_outline = True
        f = TTFont(FONTS[(fam, w)])
        s = subset.Subsetter(opts); s.populate(text=''.join(chars)); s.subset(f)
        buf = io.BytesIO(); f.flavor = 'woff2'; f.save(buf)
        b64 = base64.b64encode(buf.getvalue()).decode()
        css += f"@font-face{{font-family:'{fam}';font-weight:{w};font-style:normal;src:url(data:font/woff2;base64,{b64}) format('woff2')}}"
    return css

THEME = {
    'light': dict(bg='#FFFFFF', line='rgba(10,10,11,.13)', eyebrow='#6E6C66', title='#0A0A0B',
                  desc='#57554F', link='#8A6A00', num='#8A6A00', live='#2F6B33'),
    'dark':  dict(bg='#16171A', line='rgba(255,200,0,.18)', eyebrow='#8A8880', title='#F6F5F2',
                  desc='#B8B6AE', link='#FFC800', num='#FFC800', live='#4FA857'),
}
GOLD = '#FFC800'

class SVG:
    def __init__(self, w, h, label, desc):
        self.w, self.h, self.label, self.desc = w, h, label, desc
        self.parts, self.used = [], {}
    def text(self, x, y, s, fam, w, size, fill, ls=0.0, anchor=None):
        self.used.setdefault((fam, w), set()).update(s)
        a = f' text-anchor="{anchor}"' if anchor else ''
        self.parts.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-weight="{w}" '
                          f'font-size="{size}" letter-spacing="{ls:.2f}" fill="{fill}"{a}>{escape(s)}</text>')
    def raw(self, s): self.parts.append(s)
    def out(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
                f'height="{self.h}" role="img" aria-label="{escape(self.label)}"><title>{escape(self.label)}</title>'
                f'<desc>{escape(self.desc)}</desc><style>{font_css(self.used)}</style>' + ''.join(self.parts) + '</svg>')

def arrow(x, y, color, s=1.0):
    return (f'<path d="M{x:.1f} {y:.1f}l{12.6*s:.1f} -{12.6*s:.1f}M{x+3.8*s:.1f} {y-12.6*s:.1f}h{8.8*s:.1f}v{8.8*s:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="{2.4*s:.2f}" stroke-linecap="round" stroke-linejoin="round"/>')

def card(c, theme, full=False):
    """Half-width card 600x300, or full-width 1216x300 (renders at the same text size)."""
    t = THEME[theme]; W, H = (1216 if full else 600), 300; P = 40
    svg = SVG(W, H, c['title'], f"{c['desc']} ({c['link']})")
    svg.raw(f'<rect x=".75" y=".75" width="{W-1.5}" height="{H-1.5}" rx="22" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="1.5"/>')
    svg.raw(f'<rect x="{P}" y="38" width="34" height="4" rx="2" fill="{GOLD}"/>')
    svg.text(P + 48, 46, c['eyebrow'].upper(), 'LLMono', 500, 19, t['eyebrow'], ls=1.9)
    if c.get('live'):
        lw = width('LIVE', 'LLMono', 500, 18, 1.8); pw = lw + 56; px = W - P - pw
        svg.raw(f'<rect x="{px:.1f}" y="22" width="{pw:.1f}" height="38" rx="19" fill="none" stroke="{t["live"]}" stroke-opacity=".6" stroke-width="1.5"/>')
        svg.raw(f'<circle cx="{px+21:.1f}" cy="41" r="6" fill="{t["live"]}"/>')
        svg.text(px + 36, 47.5, 'LIVE', 'LLMono', 500, 18, t['live'], ls=1.8)
    maxw = W - 2 * P
    size = 70
    while width(c['title'], 'LLDisplay', 500, size, -0.01 * size) > maxw and size > 44: size -= 2
    svg.text(P - 2, 124, c['title'], 'LLDisplay', 500, size, t['title'], ls=-0.01 * size)
    lines = wrap(c['desc'], 'LLText', 400, 33, maxw)[:2]
    for i, ln in enumerate(lines):
        svg.text(P, 176 + i * 41, ln, 'LLText', 400, 33, t['desc'])
    svg.raw(f'<rect x="{P}" y="243" width="{maxw}" height="1.5" fill="{t["line"]}"/>')
    ls_ = 24
    while width(c['link'], 'LLMono', 500, ls_, 0.3) > maxw - 30 and ls_ > 17: ls_ -= 1
    svg.text(P, 282, c["link"], 'LLMono', 500, ls_, t['link'], ls=0.3)
    lx = P + width(c['link'], 'LLMono', 500, ls_, 0.3) + 12
    svg.raw(arrow(lx, 281, t['link'], ls_ / 24))
    return svg.out()

def card_compact(c, theme, full=False):
    """Desktop card: same width as card(), shorter and with smaller text. Phones get card()."""
    t = THEME[theme]; W, H = (1216 if full else 600), 220; P = 34
    svg = SVG(W, H, c['title'], f"{c['desc']} ({c['link']})")
    svg.raw(f'<rect x=".75" y=".75" width="{W-1.5}" height="{H-1.5}" rx="18" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="1.5"/>')
    svg.raw(f'<rect x="{P}" y="32" width="28" height="3.5" rx="1.75" fill="{GOLD}"/>')
    svg.text(P + 40, 39, c['eyebrow'].upper(), 'LLMono', 500, 17, t['eyebrow'], ls=1.6)
    if c.get('live'):
        lw = width('LIVE', 'LLMono', 500, 16, 1.6); pw = lw + 48; px = W - P - pw
        svg.raw(f'<rect x="{px:.1f}" y="19" width="{pw:.1f}" height="32" rx="16" fill="none" stroke="{t["live"]}" stroke-opacity=".6" stroke-width="1.5"/>')
        svg.raw(f'<circle cx="{px+18:.1f}" cy="35" r="5" fill="{t["live"]}"/>')
        svg.text(px + 30, 40.5, 'LIVE', 'LLMono', 500, 16, t['live'], ls=1.6)
    maxw = W - 2 * P
    size = 44
    while width(c['title'], 'LLDisplay', 500, size, -0.01 * size) > maxw and size > 32: size -= 2
    svg.text(P - 1, 96, c['title'], 'LLDisplay', 500, size, t['title'], ls=-0.01 * size)
    lines = wrap(c['desc'], 'LLText', 400, 26, maxw)
    assert len(lines) <= 2, c['id']
    for i, ln in enumerate(lines):
        svg.text(P, 134 + i * 32, ln, 'LLText', 400, 26, t['desc'])
    ls_ = 18
    while width(c['link'], 'LLMono', 500, ls_, 0.3) > maxw - 26 and ls_ > 14: ls_ -= 1
    svg.text(P, 200 if len(lines) > 1 else 180, c["link"], 'LLMono', 500, ls_, t['link'], ls=0.3)
    lx = P + width(c['link'], 'LLMono', 500, ls_, 0.3) + 10
    svg.raw(arrow(lx, (200 if len(lines) > 1 else 180) - 1, t['link'], ls_ / 24))
    return svg.out()

def header(h, theme):
    t = THEME[theme]; W = 1000
    lines = wrap(h['desc'], 'LLText', 400, 31, W - 4)
    H = 186 + 42 * (len(lines) - 1) + 22
    svg = SVG(W, H, f"{h['num']} {h['eyebrow']}: {h['title']}", h['desc'])
    svg.text(2, 40, h['num'], 'LLMono', 500, 20, t['num'], ls=1.0)
    nx = 2 + width(h['num'], 'LLMono', 500, 20, 1.0) + 16
    svg.raw(f'<rect x="{nx:.1f}" y="31.5" width="40" height="3.5" rx="1.75" fill="{GOLD}"/>')
    svg.text(nx + 58, 40, h['eyebrow'].upper(), 'LLText', 600, 19, t['eyebrow'], ls=4.2)
    svg.text(0, 122, h['title'], 'LLDisplay', 500, 72, t['title'], ls=-0.9)
    for i, ln in enumerate(lines):
        svg.text(2, 180 + i * 42, ln, 'LLText', 400, 31, t['desc'])
    return svg.out()

def header_compact(h, theme):
    """Slim desktop heading: number, gold rule and eyebrow only. Phones get the full header()."""
    t = THEME[theme]; W, H = 1000, 58
    svg = SVG(W, H, f"{h['num']} {h['eyebrow']}", h['title'])
    svg.text(2, 38, h['num'], 'LLMono', 500, 26, t['num'], ls=1.2)
    nx = 2 + width(h['num'], 'LLMono', 500, 26, 1.2) + 18
    svg.raw(f'<rect x="{nx:.1f}" y="27.5" width="48" height="4" rx="2" fill="{GOLD}"/>')
    svg.text(nx + 68, 38, h['eyebrow'].upper(), 'LLText', 600, 25, t['eyebrow'], ls=5.0)
    svg.raw(f'<rect x="0" y="{H-1.5}" width="{W}" height="1.5" fill="{t["line"]}"/>')
    return svg.out()

if __name__ == '__main__':
    spec = json.load(open(sys.argv[1])); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    for h in spec['headers']:
        for th in THEME:
            open(f"{out}/h-{h['id']}-{th}.svg", 'w').write(header(h, th))
            open(f"{out}/h-{h['id']}-compact-{th}.svg", 'w').write(header_compact(h, th))
    for c in spec['cards']:
        for th in THEME:
            open(f"{out}/c-{c['id']}-{th}.svg", 'w').write(card(c, th, c.get('full', False)))
            open(f"{out}/c-{c['id']}-compact-{th}.svg", 'w').write(card_compact(c, th, c.get('full', False)))
    print('ok')
