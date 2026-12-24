"""Draws every picture on the profile page as an SVG: light and dark, wide and phone.

    python art/build.py <Rubik .ttf> <Playpen Sans Arabic .ttf>      variable fonts; needs fonttools and uharfbuzz

Letters are saved as outlines, because GitHub lets an SVG load no fonts.
The numbers come from the README of each project.
"""
import io, os, re, sys
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = {'': sys.argv[1], 'p': sys.argv[2]}      # weights are written 700 for Rubik and 'p500' for Playpen
AR = re.compile(r'[\u0600-\u06ff]')
NAVY, CREAM, YEL, RED = '#14213D', '#F6F1E4', '#F2CF55', '#CC3B33'
n = lambda v: ('%.1f' % v).rstrip('0').rstrip('.') if '.' in '%.1f' % v else '%.1f' % v


class Face:
    all = {}

    def __new__(cls, w):
        if w in cls.all: return cls.all[w]
        s = cls.all[w] = super().__new__(cls)
        file, wght = ('p', int(w[1:])) if isinstance(w, str) else ('', w)
        f = instantiateVariableFont(TTFont(FONT[file]), {'wght': wght}); b = io.BytesIO(); f.save(b)
        cmap = f.getBestCmap(); s.vowels = {cmap[c] for c in range(0x64b, 0x653) if c in cmap}
        s.w, s.f, s.gs, s.order, s.hb = w, f, f.getGlyphSet(), f.getGlyphOrder(), hb.Font(hb.Face(b.getvalue()))
        return s

    def run(s, t, rtl):
        buf = hb.Buffer(); buf.add_str(t); buf.guess_segment_properties(); buf.direction = 'rtl' if rtl else 'ltr'
        hb.shape(s.hb, buf, {}); x, out = 0, []
        for i, p in zip(buf.glyph_infos, buf.glyph_positions):
            out.append((s.order[i.codepoint], x + p.x_offset, p.y_offset)); x += p.x_advance
        return out, x

    def line(s, t):
        """Glyphs of one line from its left edge. An Arabic line keeps its Latin words and numbers readable."""
        if not AR.search(t): return s.run(t, False)
        out, x = [], 0
        for part in reversed(re.findall(r'[A-Za-z0-9$%#.]+(?: [A-Za-z0-9$%#.]+)*|[^A-Za-z0-9$%#.]+', t)):
            g, w = s.run(part, bool(AR.search(part)) or not re.search(r'\w', part)); out += [(a, b + x, c) for a, b, c in g]; x += w
        return out, x


class Pic:
    def __init__(s, w, h, css=''):
        s.w, s.h, s.css, s.defs, s.out = w, h, css, {}, []

    def add(s, *x): s.out += x

    def width(s, t, size, w=400): return Face(w).line(t)[1] * size / 1000

    def text(s, t, x, y, size, fill, w=400, at='start', marks=None, cls=None):
        f = Face(w); g, adv = f.line(t); k = size / 1000
        x -= {'start': 0, 'middle': adv * k / 2, 'end': adv * k}[at]; plain, hot = [], []
        for name, gx, gy in g:
            if name not in f.gs: continue
            key = f'g{w}-{f.order.index(name)}'
            if key not in s.defs:
                p = SVGPathPen(f.gs, ntos=lambda v: str(round(v))); f.gs[name].draw(TransformPen(p, (1, 0, 0, -1, 0, 0))); s.defs[key] = p.getCommands()
            if not s.defs[key]: continue
            u = f'<use href="#{key}" x="{round(gx)}"' + (f' y="{-round(gy)}"' if gy else '')
            if marks and name.split('.')[0] in f.vowels: hot.append(u + f' class="vm" style="animation-delay:{(1 - gx / adv) * 1.8:.2f}s"/>')
            else: plain.append(u + '/>')
        tr = f'transform="translate({n(x)} {n(y)}) scale({k:g})"'
        s.add(f'<g fill="{fill}" {tr}{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>' + ''.join(plain) + '</g>')
        if hot: s.add(f'<g fill="{marks}" {tr}>' + ''.join(hot) + '</g>')
        return adv * k

    def para(s, t, x, y, size, fill, width, lead=1.42, w=400):
        line, rows = '', []
        for word in t.split():
            if s.width((line + ' ' + word).strip(), size, w) > width: rows.append(line); line = word
            else: line = (line + ' ' + word).strip()
        for i, r in enumerate(rows + [line]): s.text(r, x, y + i * size * lead, size, fill, w)
        return len(rows) + 1

    def save(s, name):
        d = ''.join(f'<path id="{k}" d="{v}"/>' for k, v in s.defs.items() if v)
        css = f'<style>{s.css}</style>' if s.css else ''
        t = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n(s.w)} {n(s.h)}" width="{n(s.w)}" height="{n(s.h)}">{css}<defs>{d}</defs>{"".join(s.out)}</svg>\n'
        open(os.path.join(HERE, name), 'w', encoding='utf8', newline='\n').write(t); print(f'{name:28}{len(t) / 1024:6.1f} KB')


def rect(x, y, w, h, fill, r=0, more=''): return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="{fill}"' + (f' rx="{n(r)}"' if r else '') + f'{more}/>'


def bar(x, y, w, h, fill, r=4, left=False, cls='grow', delay=0, more=''):
    """A bar that is square on its baseline and rounded at the end that carries the value."""
    d = (f'M{n(x)} {n(y)}h{n(w - r)}q{r} 0 {r} {r}v{n(h - 2 * r)}q0 {r} -{r} {r}h-{n(w - r)}z' if not left
         else f'M{n(x)} {n(y)}h-{n(w - r)}q-{r} 0 -{r} {r}v{n(h - 2 * r)}q0 {r} {r} {r}h{n(w - r)}z')
    return f'<path class="{cls}" style="transform-origin:{n(x)}px 0;animation-delay:{delay}s" d="{d}" fill="{fill}"{more}/>'


def ticks(x0, x1, y, step, fill, big=5, a=5, b=10, sw=1.4):
    out, i = [], 0
    while x0 + i * step <= x1 + .1:
        out.append(f'M{n(x0 + i * step)} {n(y)}v{b if i % big == 0 else a}'); i += 1
    return f'<path d="{"".join(out)}" stroke="{fill}" stroke-width="{sw}" fill="none"/>'


# ---------- the banner: the Qiyas logo opened up, a Qaf standing on the ruler that measures it ----------
def qaf(cx, base, height):
    """The letter from the logo without its dots, then the two dots as circles."""
    f = Face(900); (name, *_), = [g for g in f.line('ق')[0]][:1] or [(None,)]
    glyphs = f.line('ق')[0]; best = max(glyphs, key=lambda g: (lambda b: (b[2] - b[0]) * (b[3] - b[1]) if b else 0)(box(f, g[0])))
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    rec = DecomposingRecordingPen(f.gs); f.gs[best[0]].draw(rec); cs, cur = [], []
    for op in rec.value:
        cur.append(op)
        if op[0] == 'closePath': cs.append(cur); cur = []
    def bb(c):
        b = BoundsPen(f.gs)
        for op, a in c: getattr(b, op)(*a)
        return b.bounds
    top = max(bb(c)[3] for c in cs); body = [c for c in cs if not (bb(c)[3] > top * .82 and bb(c)[2] - bb(c)[0] < 260)]
    bs = [bb(c) for c in body]; x0, y0, x1, y1 = min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)
    k = height / (y1 - y0); p = SVGPathPen(f.gs, ntos=n); t = TransformPen(p, (k, 0, 0, -k, cx - (x0 + x1) / 2 * k, base + y0 * k))
    for c in body:
        for op, a in c: getattr(t, op)(*a)
    w = (x1 - x0) * k
    return p.getCommands(), cx - w / 2, cx + w / 2, base - height


def box(f, g):
    b = BoundsPen(f.gs); f.gs[g].draw(b); return b.bounds


def banner(dark, phone):
    W, H, R = (390, 372, 40) if phone else (846, 332, 46)
    field, ink = (NAVY, CREAM) if dark else (YEL, NAVY); strip = '#F3EEDF' if dark else '#FFFDF6'; hi, on = (YEL, NAVY) if dark else ('#FFFDF6', NAVY)
    css = ('.t{animation:pass 9s linear infinite}.k{animation:stay 9s linear infinite}'
           f'@keyframes pass{{0%,2%{{fill:{NAVY}}}4%{{fill:{RED}}}9%,100%{{fill:{NAVY}}}}}'
           f'@keyframes stay{{0%,2%{{fill:{NAVY}}}4%,92%{{fill:{RED}}}97%,100%{{fill:{NAVY}}}}}'
           '.d{animation:hop 9s cubic-bezier(.3,0,.2,1) infinite}@keyframes hop{0%,16%{transform:none}19%{transform:translateY(-9px)}23%{transform:translateY(2px)}26%,100%{transform:none}}'
           '.hl{animation:mark 1.1s .5s cubic-bezier(.3,0,.1,1) backwards}@keyframes mark{from{transform:scaleX(0)}}')
    p = Pic(W, H, css); base = H - R
    p.add(f'<clipPath id="c"><rect width="{W}" height="{H}" rx="12"/></clipPath><g clip-path="url(#c)">', rect(0, 0, W, H, field))
    q, x0, x1, top = qaf(298 if phone else 706, base, 122 if phone else 172)
    letter = YEL if dark else NAVY; r = 14 if phone else 20; cx = (x0 + x1) / 2
    p.add(rect(0, base, W, R, strip), f'<path d="{q}" fill="{letter}" stroke="{letter}" stroke-width="1.2" stroke-linejoin="round"/>')
    gap = 1.28 * r
    for i, (dx, dy) in enumerate(((-gap, 5), (gap, -5))):
        p.add(f'<circle class="d" style="animation-delay:{i * .14:.2f}s" cx="{n(cx + dx + r * .3)}" cy="{n(top - r * 1.35 + dy)}" r="{r}" fill="{"#E4574E" if dark else RED}"/>')
    left, step = (24, 9.0) if phone else (44, 9.475); i = 0
    while left + i * step <= W - left + .5:
        x = left + i * step; on_letter = x0 - step / 2 <= x <= x1 + step / 2; tall = 22 if i % 10 == 0 else 15 if i % 5 == 0 else 10
        p.add(f'<rect class="{"k" if on_letter else "t"}" style="animation-delay:{i * .018:.2f}s" x="{n(x - 1.1)}" y="{base}" width="2.2" height="{tall}" fill="{RED if on_letter else NAVY}"/>'); i += 1
    if phone: size, y, lines, ls = 57, 78, (122, 157), 21
    else: size, y, lines, ls = 88, 122, (180, 222), 27
    name(p, left - 2, y, size, ink, '#E4574E' if dark else RED)
    a, b = 'I train models, make video,', 'and measure the result.'
    p.text(a, left, lines[0], ls, ink, 600); w = p.width(b, ls, 600); y1 = lines[1]
    p.add(f'<path class="hl" style="transform-origin:{left}px 0" d="M{left - 5} {n(y1 - ls * .93)}L{n(left + w * .52)} {n(y1 - ls * 1.04)}L{n(left + w + 9)} {n(y1 - ls * 1.0)}L{n(left + w + 6)} {n(y1 + ls * .36)}L{n(left + w * .4)} {n(y1 + ls * .42)}L{left - 7} {n(y1 + ls * .34)}z" fill="{hi}"/>')
    p.text(b, left, y1, ls, on, 600); p.add('</g>'); p.save(f'banner{"-phone" if phone else ""}-{"dark" if dark else "light"}.svg')


def name(p, x, y, size, ink, red):
    """Qais Qasem, with the dot of the i as a red circle, like the dots of the logo."""
    f = Face(900); g, _ = f.run('Qa\u0131s Qasem', False); k = size / 1000; p.text('Qa\u0131s Qasem', x, y, size, ink, 900)
    d = g[2]; b = box(f, d[0]); p.add(f'<circle cx="{n(x + (d[1] + (b[0] + b[2]) / 2) * k)}" cy="{n(y - size * .672)}" r="{n(size * .1)}" fill="{red}"/>')


# ---------- link buttons ----------
def button(key, label, icon, dark, main=False):
    p = Pic(10, 40); tw = p.width(label, 15.5, 600); W = round(16 + 18 + 9 + tw + 17); p.w = W
    fill, ink, line = ((YEL, NAVY, YEL) if dark else (NAVY, CREAM, NAVY)) if main else (('#18233B', '#F3EEDF', '#3A4768') if dark else ('#FFFDF6', NAVY, '#C9C6BC'))
    p.add(rect(.75, .75, W - 1.5, 38.5, fill, 9, f' stroke="{line}" stroke-width="1.5"'))
    p.add(f'<path transform="translate(16 11) scale(.75)" fill="{ink}" d="{icon}"/>'); p.text(label, 43, 25.6, 15.5, ink, 600)
    p.save(f'link-{key}-{"dark" if dark else "light"}.svg')


# ---------- project cards ----------
CW, CH, PH = 415, 248, 142
GROW = '.grow{animation:g 1s cubic-bezier(.2,.7,.2,1) backwards}@keyframes g{from{transform:scaleX(0)}}'
MARK = '.vm{animation:v 14s cubic-bezier(.2,.7,.2,1) infinite}@keyframes v{0%{opacity:0;transform:translateY(-110px)}4%,96%{opacity:1;transform:none}99%,100%{opacity:0;transform:none}}'
POP = '.b1,.b2{animation:b .6s .3s cubic-bezier(.2,.7,.2,1) backwards}.b2{animation-delay:1.5s}@keyframes b{from{opacity:0;transform:translateY(10px)}}'


def card(key, title, body, tone, draw, css=GROW):
    for dark in (False, True):
        p = Pic(CW, CH, css); paper, ink, soft, edge = ('#18233B', '#F3EEDF', '#B5BACB', '#2C3956') if dark else ('#FFFDF6', NAVY, '#4A5470', '#D9D4C5')
        bg, fg, fg2 = {'yellow': (YEL, NAVY, '#38415C'), 'navy': ('#263661' if dark else NAVY, '#F6F1E4', '#C3C9DA'), 'red': ('#B9342D', '#FFFDF6', '#FBE3DC')}[tone]
        p.add(f'<clipPath id="c"><rect width="{CW}" height="{CH}" rx="12"/></clipPath><g clip-path="url(#c)">', rect(0, 0, CW, CH, paper), rect(0, 0, CW, PH, bg))
        draw(p, fg, fg2, bg); p.text(title, 22, PH + 35, 21, ink, 700)
        rows = p.para(body, 22, PH + 62, 15, soft, CW - 42); assert rows <= 2, (key, rows)
        p.add('</g>', f'<rect x=".5" y=".5" width="{CW - 1}" height="{CH - 1}" rx="11.5" fill="none" stroke="{edge}"/>'); p.save(f'card-{key}-{"dark" if dark else "light"}.svg')


def d_shakkil(p, fg, fg2, bg):
    p.text('قَرَأْتُ كِتَابًا مُفِيدًا', CW / 2, 82, 50, fg, 'p500', 'middle', marks='#C4302A')
    p.text('8.4% of letters get a wrong mark on unseen text', CW / 2, 124, 14.5, fg, 500, 'middle')


def d_store(p, fg, fg2, bg):
    zero, k = 128, 232 / 2282.1; p.text('Profit by discount', 22, 32, 14.5, fg, 600)
    p.add(bar(zero, 50, 2282.1 * k, 22, YEL), bar(zero, 88, 814.7 * k, 22, '#F0766C', left=True, delay=.35), f'<path d="M{zero} 44v72" stroke="{fg}" stroke-width="1.6"/>')
    p.text('up to 20% off', zero - 9, 66, 13.5, fg2, 400, 'end'); p.text('+2,282.1K', zero + 11, 66.5, 15, NAVY, 700)
    p.text('over 20% off', zero + 10, 104, 13.5, fg2); p.text('−814.7K', zero - 9, 104.5, 13.5, NAVY, 700, 'end')


def d_clinic(p, fg, fg2, bg):
    q, a, b = 'كم سعر تنظيف الأسنان؟', 'تنظيف الأسنان: السعر 35 USD،', 'المدة حوالي 30 دقيقة.'
    w = p.width(q, 16.5, 500) + 30; x = CW - 22 - w
    p.add('<g class="b1">', f'<path d="M{n(x + 12)} 18h{n(w - 24)}q12 0 12 12v24h-{n(w - 12)}q-12 0 -12 -12v-12q0 -12 12 -12z" fill="{YEL}"/>'); p.text(q, CW - 37, 42, 16.5, NAVY, 500, 'end')
    w = max(p.width(a, 16.5, 400), p.width(b, 16.5, 400)) + 30
    p.add('</g><g class="b2">', f'<path d="M34 66h{n(w - 24)}q12 0 12 12v34q0 12 -12 12h-{n(w - 12)}v-46q0 -12 12 -12z" fill="#FFFDF6"/>')
    p.text(a, 22 + w - 15, 89, 16.5, NAVY, 400, 'end'); p.text(b, 22 + w - 15, 113, 16.5, NAVY, 400, 'end'); p.add('</g>')


def d_freight(p, fg, fg2, bg):
    x, k = 22, 300 / 219.34; p.text('Average error per load', 22, 32, 14.5, fg, 600)
    p.add(bar(x + .8, 48.8, 219.34 * k - 1.6, 20.4, 'none', more=f' stroke="{NAVY}" stroke-width="1.6"'), bar(x, 82, 115.95 * k, 22, NAVY, delay=.35), ticks(x, x + 300, 112, 15, fg))
    p.text('price per mile', x + 11, 64, 13.5, fg, 500); p.text('$219.34', x + 309, 64.5, 15, fg, 700)
    p.text('LightGBM', x + 11, 98, 13.5, CREAM, 500); p.text('$115.95', x + 115.95 * k + 9, 98.5, 15, fg, 700)


def d_insurance(p, fg, fg2, bg):
    x, k = 22, 330; p.text('F1 score of the same Random Forest', 22, 32, 14.5, fg, 600)
    p.add(f'<rect x="{x + .8}" y="48.8" width="{n(.921 * k - 1.6)}" height="20.4" rx="4" fill="none" stroke="{fg}" stroke-width="1.6" stroke-dasharray="5 4"/>', bar(x, 82, .306 * k, 22, '#FFFDF6'), ticks(x, x + k, 112, 16.5, fg))
    p.text('0.92 as I first reported it', x + 11, 64, 13.5, fg, 500); p.text('0.31 on new customers', x + .306 * k + 9, 98, 13.5, fg, 600)


def d_news(p, fg, fg2, bg):
    v = [('first try', 23.7), ('padding', 24.3), ('no dropout', 37.4), ('all states', 90.7), ('GRU', 94.3)]; base, top = 112, 70; step = (CW - 44) / 5
    p.text('Test accuracy after each change', 22, 30, 14.5, fg, 600); p.add(f'<path d="M22 {base}H{CW - 22}" stroke="{fg}" stroke-width="1.4"/>')
    for i, (t, a) in enumerate(v):
        h = a / 100 * top * .76; cx = 22 + step * (i + .5); y = base - h
        p.add(f'<path class="up" style="animation-delay:{i * .16:.2f}s" d="M{n(cx - 14)} {base}v-{n(h - 4)}q0 -4 4 -4h20q4 0 4 4v{n(h - 4)}z" fill="{YEL if a > 80 else "#8E9BBF"}"/>')
        p.text(f'{a}%', cx + 0, y - 6, 13, fg, 700, 'middle'); p.text(t, cx, 129, 12.5, fg2, 400, 'middle')


# ---------- tools: each list hangs on its own upright ruler ----------
TOOLS = [('Models', ['PyTorch', 'TensorFlow', 'scikit-learn', 'LightGBM']), ('Data', ['pandas', 'NumPy', 'Power BI', 'OpenCV']),
         ('Agents', ['FastAPI', 'LangChain', 'ChromaDB', 'Meta Graph API']), ('Video', ['Faster-Whisper', 'Seedance 2.5', 'Nano Banana 3', 'Omni 1.2'])]


def tools(dark, phone):
    W, cols = (390, 2) if phone else (846, 4); gap = 12; cw = (W - gap * (cols - 1)) / cols; ch = 194; H = ch * (4 // cols) + gap * (4 // cols - 1); p = Pic(W, H)
    tone = [(YEL, NAVY, RED), ('#263661' if dark else NAVY, CREAM, '#F0766C'), ('#263661' if dark else NAVY, CREAM, '#F0766C'), (YEL, NAVY, RED)] if phone else [(YEL, NAVY, RED), ('#263661' if dark else NAVY, CREAM, '#F0766C')] * 2
    for i, (head, items) in enumerate(TOOLS):
        x, y = (i % cols) * (cw + gap), (i // cols) * (ch + gap); bg, fg, hot = tone[i]; p.add(rect(x, y, cw, ch, bg, 12)); p.text(head, x + 20, y + 40, 24, fg, 800); d = []
        for t in range(16): d.append(f'M{n(x + 20)} {n(y + 66 + t * 7)}h{6 if t % 4 else 0}')
        p.add(f'<path d="{"".join(d)}" stroke="{fg}" stroke-opacity=".6" stroke-width="1.4"/>')
        for j, it in enumerate(items): p.add(rect(x + 20, y + 65 + j * 28, 16, 2.4, hot)); p.text(it, x + 45, y + 71.5 + j * 28, 16, fg, 500)
    p.save(f'tools{"-phone" if phone else ""}-{"dark" if dark else "light"}.svg')


if __name__ == '__main__':
    import json
    icons = json.load(open(os.path.join(HERE, 'icons.json'), encoding='utf8'))
    for dark in (False, True):
        for phone in (False, True): banner(dark, phone); tools(dark, phone)
        for key, label in (('portfolio', 'Portfolio'), ('linkedin', 'LinkedIn'), ('instagram', 'Instagram'), ('tiktok', 'TikTok'), ('youtube', 'YouTube')): button(key, label, icons[key], dark, key == 'portfolio')
    card('shakkil', 'Shakkil-Net', 'A Transformer I wrote from scratch that puts the missing vowel marks back on Arabic text.', 'yellow', d_shakkil, MARK)
    card('superstore', 'Global Superstore', 'A four-page Power BI report on 51,290 order lines. I checked every number again in pandas.', 'navy', d_store)
    card('clinic', 'Clinic DM agent', 'Answers patients in Arabic and English, checks free slots and books. Shown on an invented clinic.', 'navy', d_clinic, POP)
    card('freight', 'Freight rate prediction', 'Prices a truck load, and is tested only on months the model has never seen.', 'yellow', d_freight)
    card('insurance', 'Vehicle insurance interest', 'My first score was wrong: SMOTE ran before the split. I found it, fixed it and kept both numbers.', 'red', d_insurance)
    card('news', 'Deep learning notebooks', 'One of five exercises: a news classifier that was only guessing, fixed one change at a time.', 'navy', d_news, '.up{transform-origin:0 112px;animation:u 1s cubic-bezier(.2,.7,.2,1) backwards}@keyframes u{from{transform:scaleY(0)}}')
