#!/usr/bin/env python3
"""Build assets/ppt/final-M11402804-AhmadRifqi.pptx (23 slides), same style as the A4 deck.

Figures: assets/img/final/*.png (analysis.py) and assets/img/final/slides/*.png
(draw_slide_figs.py). Speaker notes: codes/final/slide_notes.json.

Run from anywhere:  python3 codes/final/build_slides.py
"""
import json
import os

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
FIG = os.path.join(REPO, "assets", "img", "final")
SFIG = os.path.join(FIG, "slides")
OUT = os.path.join(REPO, "assets", "ppt", "final-M11402804-AhmadRifqi.pptx")
NOTES = json.load(open(os.path.join(HERE, "slide_notes.json"), encoding="utf-8"))

INK = RGBColor(0x14, 0x1A, 0x24)
ACCENT = RGBColor(0x2F, 0x63, 0xE6)
PEAK = RGBColor(0xC8, 0x64, 0x1C)
MUTED = RGBColor(0x58, 0x62, 0x74)
FAINT = RGBColor(0x8A, 0x94, 0xA4)
BG = RGBColor(0xFF, 0xFF, 0xFF)
CARD = RGBColor(0xEC, 0xF1, 0xFC)
CARD2 = RGBColor(0xF6, 0xF8, 0xFB)
WARM = RGBColor(0xFB, 0xEE, 0xE3)
MINT = RGBColor(0xE6, 0xF3, 0xEC)
HAIR = RGBColor(0xD9, 0xE0, 0xEA)
GOOD = RGBColor(0x1F, 0x8A, 0x52)

HEAD, BODY, MONO = "Segoe UI Semibold", "Segoe UI", "Consolas"
FILLS = {"a": (CARD, ACCENT), "p": (WARM, PEAK), "g": (MINT, GOOD), "n": (CARD2, ACCENT)}

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
MX = 0.75
CW = 13.333 - 2 * MX
TOP = 1.95  # content starts here
BOT = 7.15  # content ends here
cw3 = (CW - 0.4) / 3  # three cards in a row
CORNER = "FINAL · M11402804"


# ---------------------------------------------------------------- helpers
def slide(idx):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    notes = NOTES[len(prs.slides) - 1]  # slides are numbered in build order; idx is only a label
    if notes:
        s.notes_slide.notes_text_frame.text = "\n".join("• " + n for n in notes)
    return s


def textbox(s, x, y, w, h, anchor=MSO_ANCHOR.TOP):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    return tb, tf


def run(p, text, size, color=INK, bold=False, font=BODY, italic=False, spacing=None, base=None):
    r = p.add_run()
    r.text = text
    f = r.font
    f.size, f.bold, f.italic, f.name = Pt(size), bold, italic, font
    f.color.rgb = color
    rPr = r._r.get_or_add_rPr()
    if base is not None:
        rPr.set("baseline", str(base))
    if spacing is not None:
        rPr.set("spc", str(int(spacing * 100)))
    return r


def para(tf, first=False, space_after=6, line=1.08, align=PP_ALIGN.LEFT):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.space_after = Pt(space_after)
    p.alignment = align
    pPr = p._p.get_or_add_pPr()
    ln = pPr.find(qn("a:lnSpc"))
    if ln is None:
        ln = pPr.makeelement(qn("a:lnSpc"), {})
        pPr.insert(0, ln)
    for c in list(ln):
        ln.remove(c)
    ln.append(ln.makeelement(qn("a:spcPct"), {"val": str(int(line * 100000))}))
    return p


def add_tab(p, inches):
    pPr = p._p.get_or_add_pPr()
    lst = pPr.makeelement(qn("a:tabLst"), {})
    lst.append(lst.makeelement(qn("a:tab"), {"pos": str(int(inches * 914400)), "algn": "l"}))
    ln = pPr.find(qn("a:lnSpc"))
    # tabLst must follow lnSpc / spcBef / spcAft in CT_TextParagraphProperties
    anchor = None
    for tag in ("a:spcAft", "a:spcBef", "a:lnSpc"):
        anchor = pPr.find(qn(tag))
        if anchor is not None:
            break
    if anchor is not None:
        anchor.addnext(lst)
    else:
        pPr.insert(0, lst)


def rich(p, text, size, color=INK, font=BODY):
    """Inline markup: **bold**, !!orange!!, ++green++, ^^sup^^, __sub__."""
    import re
    for tok in re.split(r"(\*\*.+?\*\*|!!.+?!!|\+\+.+?\+\+|\^\^.+?\^\^|__.+?__)", text):
        if not tok:
            continue
        if tok.startswith("**"):
            run(p, tok[2:-2], size, color, bold=True, font=font)
        elif tok.startswith("!!"):
            run(p, tok[2:-2], size, PEAK, bold=True, font=font)
        elif tok.startswith("++"):
            run(p, tok[2:-2], size, GOOD, bold=True, font=font)
        elif tok.startswith("^^"):
            run(p, tok[2:-2], size, color, font=font, base=30000)
        elif tok.startswith("__"):
            run(p, tok[2:-2], size, color, font=font, base=-25000)
        else:
            run(p, tok, size, color, font=font)


def rect(s, x, y, w, h, fill=None, line=None, line_w=1.0, radius=0.08, shape=None, dash=False):
    shp = s.shapes.add_shape(shape or (MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE),
                             Inches(x), Inches(y), Inches(w), Inches(h))
    if radius and shape is None:
        shp.adjustments[0] = radius
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_w)
    shp.shadow.inherit = False
    return shp


def header(s, num, section, title_text, size=None):
    num = len(prs.slides)  # numbered in build order
    _, tf = textbox(s, MX, 0.55, 9, 0.4)
    p = para(tf, first=True, space_after=0)
    run(p, f"{num:02d}   ", 13, FAINT, bold=True, font=MONO, spacing=1.5)
    run(p, "•  ", 13, PEAK, bold=True)
    run(p, section.upper(), 13, ACCENT, bold=True, font=MONO, spacing=2.0)
    _, tf = textbox(s, 9.0, 0.57, 3.58, 0.4)
    p = para(tf, first=True, space_after=0, align=PP_ALIGN.RIGHT)
    run(p, CORNER, 11, FAINT, font=MONO, spacing=1.2)
    if size is None:
        size = 28 if len(title_text) <= 52 else 25 if len(title_text) <= 62 else 23
    _, tf = textbox(s, MX, 1.0, CW, 0.8)
    p = para(tf, first=True, space_after=0, line=1.0)
    run(p, title_text, size, INK, bold=True, font=HEAD)


def picture(s, path, x, y, w, h, border=True):
    """Largest fit of the image inside the box (x, y, w, h), centred; returns (x, y, w, h) used."""
    pw, ph = Image.open(path).size
    ww = min(w, h * pw / ph)
    hh = ww * ph / pw
    xx, yy = x + (w - ww) / 2, y + (h - hh) / 2
    pic = s.shapes.add_picture(path, Inches(xx), Inches(yy), width=Inches(ww), height=Inches(hh))
    if border:
        pic.line.color.rgb = HAIR
        pic.line.width = Pt(1)
    return xx, yy, ww, hh


def F(name):
    return os.path.join(FIG, name)


def SF(name):
    return os.path.join(SFIG, name)


def card(s, x, y, w, h, heading, body, kind="n", size=14, big=None, anchor=MSO_ANCHOR.TOP):
    fill, col = FILLS[kind]
    rect(s, x, y, w, h, fill=fill, line=None if kind != "n" else HAIR, radius=0.06)
    _, tf = textbox(s, x + 0.2, y + 0.16, w - 0.4, h - 0.28, anchor=anchor)
    first = True
    if heading:
        p = para(tf, first=True, space_after=6)
        run(p, heading.upper(), 10.5, col, bold=True, font=MONO, spacing=1.4)
        first = False
    if big:
        p = para(tf, first=first, space_after=4, line=1.0)
        run(p, big, 26, INK, bold=True, font=HEAD)
        first = False
    for i, ln in enumerate(body if isinstance(body, list) else [body]):
        p = para(tf, first=first and i == 0, space_after=5, line=1.1)
        rich(p, ln, size)


def bullets(s, x, y, w, h, items, size=15, gap=8):
    _, tf = textbox(s, x, y, w, h)
    for i, it in enumerate(items):
        p = para(tf, first=(i == 0), space_after=gap, line=1.12)
        run(p, "▪  ", size, ACCENT, bold=True)
        rich(p, it, size)


def table(s, x, y, w, col_w, rows, size=12, head_size=11, row_h=0.36, hl=(), align_right=(), col_colors=None, head_rows=1):
    """rows[:head_rows] are headers (col_colors tint the last one). Cell markup as in rich(); hl = row indices to tint."""
    shp = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w),
                             Inches(row_h * len(rows)))
    tbl = shp.table
    tblPr = tbl._tbl.tblPr
    st = tblPr.find(qn("a:tableStyleId"))
    if st is not None:
        tblPr.remove(st)
    scale = w / sum(col_w)
    for c, cw in enumerate(col_w):
        tbl.columns[c].width = Inches(cw * scale)
    for r, row in enumerate(rows):
        tbl.rows[r].height = Inches(row_h)
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cc = col_colors[c] if col_colors and r >= head_rows - 1 else None
            cell.fill.fore_color.rgb = ((cc or ACCENT) if r < head_rows else
                                        (CARD if r in hl else (CARD2 if r % 2 else BG)))
            p = cell.text_frame.paragraphs[0]
            cell.text_frame.word_wrap = True
            if c in align_right:
                p.alignment = PP_ALIGN.RIGHT
            if r < head_rows:
                run(p, val, head_size, BG, bold=True)
            else:
                rich(p, val, size, cc or INK)
    return tbl


def caption(s, x, y, w, text, size=11.5, align=PP_ALIGN.LEFT):
    _, tf = textbox(s, x, y, w, 0.4)
    p = para(tf, first=True, space_after=0, align=align)
    rich(p, text, size, MUTED)


def arrow(s, x0, y0, x1, y1, color=MUTED, dash=False, width=1.75):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x0), Inches(y0), Inches(x1), Inches(y1))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    if dash:
        prst = ln.makeelement(qn("a:prstDash"), {"val": "dash"})
        ln.append(prst)
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return c


def line(s, x0, y0, x1, y1, color=MUTED, dash=False, width=1.75):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x0), Inches(y0), Inches(x1), Inches(y1))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    if dash:
        ln = c.line._get_or_add_ln()
        ln.append(ln.makeelement(qn("a:prstDash"), {"val": "dash"}))
    return c


def block(s, x, y, w, h, tag, title, sub, kind="n"):
    fill, col = {"n": (BG, HAIR), "a": (CARD, ACCENT), "p": (WARM, PEAK), "g": (MINT, GOOD)}[kind]
    rect(s, x, y, w, h, fill=fill, line=col if kind != "n" else RGBColor(0xB8, 0xC2, 0xD0), line_w=1.5,
         radius=0.1)
    _, tf = textbox(s, x + 0.18, y + 0.12, w - 0.3, h - 0.2)
    p = para(tf, first=True, space_after=3)
    run(p, tag, 10, ACCENT if kind != "p" else PEAK, bold=True, font=MONO, spacing=1.2)
    if title:
        p = para(tf, space_after=2)
        run(p, title, 15, INK, bold=True, font=HEAD)
    p = para(tf, space_after=0)
    run(p, sub, 11.5, MUTED)


def two_col(x=MX, gap=0.3, left=0.5):
    lw = (CW - gap) * left
    return (x, lw), (x + lw + gap, CW - gap - lw)


# ================================================================ 1 title
s = slide(1)
_, tf = textbox(s, MX + 0.2, 1.7, CW - 0.4, 3.9)
p = para(tf, first=True, space_after=14)
run(p, "FINAL PROJECT · MODIFICATION OF THE A4 BASELINE", 15, ACCENT, bold=True, font=MONO, spacing=3)
p = para(tf, space_after=14, line=1.05)
run(p, "EDCA parameters under ", 42, INK, bold=True, font=HEAD)
run(p, "realistic", 42, ACCENT, bold=True, font=HEAD)
run(p, " multimedia traffic", 42, INK, bold=True, font=HEAD)
p = para(tf, space_after=0, line=1.2)
run(p, "Is the EDCA set that is best under saturation still best when traffic is non-saturated, bursty or "
       "frame-based? Four arrival models, a 12-knob policy search, and a control-theoretic view of the loop.",
    19, MUTED)
_, tf = textbox(s, MX + 0.2, 5.75, CW - 0.4, 1.3)
for i, (k, v) in enumerate([
        ("Student   ", "M11402804 · Ahmad Rifqi Fadhlurrahman · Advanced path: 802.11e EDCA"),
        ("Baseline  ", "A4: Kong et al. (JSAC 2004) and Xiao (TWC 2005) reproduced in ns-3.48"),
        ("Tool      ", "ns-3.48 (d2add90b4), mm-edca.cc, ≈ 32,800 runs")]):
    p = para(tf, first=(i == 0), space_after=5)
    run(p, k.upper(), 11.5, FAINT, bold=True, font=MONO, spacing=1.2)
    run(p, v, 13.5, INK)

# ================================================================ 2 problem
s = slide(2)
header(s, 2, "Problem", "Both baselines assume saturated traffic: every queue is always full")
(lx, lw), (rx, rw) = two_col(left=0.6)
bullets(s, lx, TOP + 0.1, lw, 3.6, [
    "**Saturation** keeps Kong's and Xiao's Markov chains solvable, and every published \"optimal\" "
    "EDCA set is derived under it.",
    "**Real traffic is not saturated:** voice is talkspurts, XR video is a burst of 2–4 packets every 16.7 ms "
    "with a 10 ms deadline, web objects are heavy-tailed, and the number of users changes over the day.",
    "**Why it matters:** APs ship with the 802.11e defaults, and published optima are saturation-optimal. "
    "If those lose capacity under real traffic, operators tune against the wrong model."], size=15.5, gap=12)
card(s, rx, TOP + 0.1, rw, 3.4, "Research question",
     "Is the saturation-optimal EDCA set still the best under non-saturated, bursty or frame-based traffic? "
     "If not, which set is best per traffic model, and how much QoS does the saturation-tuned set lose?",
     kind="a", size=16)
card(s, MX, 5.75, CW, 1.3, "Hypothesis (tested in the results)",
     "When queues are mostly empty, QoS should depend on how fast a burst drains and on the delay tail, not on "
     "the throughput share of a full queue, so a set tuned for saturation may be tuned for the wrong thing.",
     kind="p", size=14.5)

# ================================================================ 3 related work
s = slide(3)
header(s, 3, "Related work", "Everyone tunes under saturation; nobody says when to adapt")
table(s, MX, TOP, CW, [2.3, 4.2, 4.6], [
    ["Work", "What it does", "Taken / added here"],
    ["Bianchi, JSAC 2000", "2-D Markov chain, saturated DCF", "the template both baselines extend"],
    ["**Kong et al., JSAC 2004**", "3-D Markov chain per AC: AIFS, virtual collisions, retry limit",
     "the network and its lesson: AIFS can starve the low AC"],
    ["**Xiao, TWC 2005**", "2-D Markov chain per class: W₀, σ, retry limit; frame loss",
     "knob-by-knob view of priority, under saturation"],
    ["Banchs & Vollero, 2006", "closed-form optimal CWmin/CWmax, saturated", "a saturation-optimal set, the kind tested here"],
    ["Malone, Duffy & Leith, 2007", "Markov chain for non-saturated DCF", "saturation changes the answer; asked here in ns-3"],
    ["Boggia 2007; Patras 2011", "feedback control of 802.11e", "precedent for a control loop; here: when to adapt"],
    ["Morse 1955", "how fast a queue settles, ∝ (1 − ρ)^^−2^^", "the predicted response time (part 2)"]],
    size=13, head_size=12, row_h=0.45)
card(s, MX, 5.85, CW, 1.2, "The gap",
     "No one measures what a saturation-tuned set costs under realistic traffic, or uses the network's response "
     "times to decide when adapting EDCA is worth it.", kind="p", size=15)

# ================================================================ 4 background
s = slide(4)
header(s, 4, "Background", "How the baseline models work: a Markov chain of the backoff")
(lx, lw), (rx, rw) = two_col(left=0.53)
picture(s, SF("backoff_flow.png"), lx, TOP, lw, BOT - TOP)
card(s, rx, TOP, rw, 1.85, "What is a Markov chain?",
     "A model that moves between **states**, where the next state depends only on the current one. Here a state "
     "is (stage j, counter k): one box of the flowchart at a given counter value. Solving the chain gives the "
     "long-run share of time in each state, and from that **τ**, the chance a station transmits in a slot.",
     kind="a", size=12)
rect(s, rx, TOP + 1.97, rw, BOT - TOP - 1.97, fill=CARD2, line=HAIR, radius=0.04)
_, tf = textbox(s, rx + 0.2, TOP + 2.07, rw - 0.4, BOT - TOP - 2.15)
p = para(tf, first=True, space_after=4)
run(p, "SYMBOLS AND ABBREVIATIONS", 10.5, ACCENT, bold=True, font=MONO, spacing=1.4)
for sym, desc in [
        ("AC", "access category: VO, VI, BE, BK"),
        ("DCF/EDCA", "plain 802.11 / 802.11e with per-AC priority"),
        ("AIFS(N)", "idle time an AC waits after the channel was busy"),
        ("CW", "contention window: counter drawn from 0 … CW"),
        ("CWmin, W₀", "initial window size (first attempt)"),
        ("CWmax", "largest window after repeated collisions"),
        ("σ", "window growth per collision (802.11: × 2)"),
        ("L", "retry limit before a frame is dropped"),
        ("τ", "probability a queue transmits in a slot"),
        ("p", "**collision** probability of one attempt"),
        ("p^^L+1^^", "**drop** probability: every attempt collided"),
        ("S", "normalized throughput (share of channel time)"),
        ("n, M", "number of stations"),
        ("ρ", "channel load: fraction of time it is busy"),
        ("λ", "arrival rate of traffic"),
        ("TXOP", "transmit opportunity; 0 = one frame per access")]:
    p = para(tf, space_after=0.5, line=1.0)
    add_tab(p, 1.4)
    rich(p, sym, 10.5, ACCENT, font=MONO)
    run(p, "\t", 10.5)
    rich(p, desc, 10.5, INK)

# ================================================================ 5 system model
s = slide(5)
header(s, 5, "System model", "A4's network, with four ACs, 802.11a and new traffic")
(lx, lw), (rx, rw) = two_col(left=0.58)
table(s, lx, TOP, lw, [1.5, 2.4, 2.6], [
    ["", "A4 baseline (Kong in ns-3)", "Final project"],
    ["Topology", "1 AP + M STAs, ideal channel, uplink", "same"],
    ["ACs per station", "2: VO, BK", "**4: VO, VI, BE, BK**"],
    ["Traffic", "saturated, 1000 B", "**4 arrival models + n(t), λ(t), variable lengths**"],
    ["PHY", "802.11b 11 Mb/s, RTS/CTS", "**802.11a 54 Mb/s, basic access**"],
    ["EDCA", "Table I, 2 ACs", "policy under test; baseline = 802.11e defaults"],
    ["TXOP · retry", "0 · 7", "same"]], size=13.5, head_size=12, row_h=0.62, hl=(2, 3, 4))
card(s, rx, TOP, rw, 1.45, "Why 802.11a",
     "A station offers ≈ 2.5 Mb/s. 802.11b carries ≈ 4–5 Mb/s, so it would overload at 2 stations with any "
     "settings: nothing left to optimize.", kind="p", size=13)
table(s, rx, TOP + 1.6, rw, [0.7, 3.8], [
    ["AC", "QoS target"],
    ["VO", "95th pct delay ≤ 20 ms, ≤ 1 % late/lost"],
    ["VI", "≥ 99 % of frames within 10 ms"],
    ["BK", "≥ 95 % delivered (no starvation)"]], size=13, row_h=0.4)
card(s, rx, TOP + 3.4, rw, 1.1, "Headline metric",
     "**QoS capacity n∗**: the largest number of stations with every target met.",
     kind="a", size=14)

# ================================================================ 6 topology and load forms
s = slide(6)
header(s, 6, "System model · topology and load over the day",
       "The network, and two ways the load can grow during the day")
picture(s, SF("topology.png"), MX, TOP, 4.0, BOT - TOP)
picture(s, SF("load_forms.png"), MX + 4.2, TOP, CW - 4.2, BOT - TOP)

# ================================================================ 7 traffic
s = slide(7)
header(s, 7, "Modification · traffic", "Four traffic classes; only the arrival timing changes between models")
table(s, MX, TOP, CW, [0.7, 3.3, 3.6, 1.6], [
    ["AC", "What it carries", "Message size", "Mean rate / STA"],
    ["**VO**", "G.711 voice, silence suppression", "172 B speech, 22 B in silence", "30 kb/s"],
    ["**VI**", "XR video (3GPP, as in A2)", "frame ≈ 3125 B → 2–4 packets", "1.5 Mb/s"],
    ["**BE**", "web objects", "Pareto, 4–200 kB → 1–143 packets", "0.5 Mb/s"],
    ["**BK**", "rate-limited backup", "uniform 200–1400 B", "0.5 Mb/s"]],
    size=13, row_h=0.36, align_right=(3,))
tb = table(s, MX, TOP + 1.95, CW, [1.6, 2.2, 2.4, 5.0], [
    ["When messages arrive", "Poisson", "MMPP (bursty)", "Realistic (per application)"],
    ["**VO**", "at random times, steady mean rate", "ON 0.1 s at 3× the mean, OFF 0.3 s at 0.3×",
     "talkspurts: ~1 s talking, ~1.35 s silent (Brady)"],
    ["**VI**", "", "", "a frame every 16.7 ms (60 fps), ±2 ms jitter"],
    ["**BE**", "", "", "browsing sessions: Pareto ON/OFF, objects during ON"],
    ["**BK**", "", "", "constant bit rate"]], size=13, row_h=0.36)
for c in (1, 2):
    tb.cell(1, c).merge(tb.cell(4, c))
    tb.cell(1, c).fill.solid()
    tb.cell(1, c).fill.fore_color.rgb = BG
card(s, MX, 5.95, CW, 1.1, "",
     "Same message sizes and mean rates in every column, so **any difference in the results comes from arrival "
     "timing alone**. A fourth model, **saturated**, keeps 5 packets in every queue: the papers' assumption.",
     kind="a", size=14, anchor=MSO_ANCHOR.MIDDLE)

# ================================================================ 7b arrival models
s = slide(8)
header(s, 8, "Modification · arrival models", "Poisson vs MMPP: same mean rate, different timing")
picture(s, SF("arrivals.png"), MX, TOP - 0.1, CW, 3.85, border=False)
for i, (h, t, k) in enumerate([
        ("Poisson", "Every message arrives independently at a **constant rate**. Gaps are random, so small "
         "clumps happen by chance, but the rate never changes.", "a"),
        ("MMPP (bursty)", "An ON/OFF switch (2-state Markov chain) sets the rate: **3.08×** for ~0.1 s, "
         "**0.31×** for ~0.3 s. Same mean, but 25 % of the time it sends 3× harder.", "p"),
        ("Not the same as n(t) / λ(t)", "Poisson and MMPP shape the timing **within a second**, per station. "
         "n(t) and λ(t) change the total load **over a day**: more users or busier users.", "g")]):
    card(s, MX + i * (cw3 + 0.2), 5.8, cw3, 1.35, h, t, kind=k, size=12.5)

# ================================================================ 7c realistic per-AC models
s = slide(8)
header(s, 8, "Modification · realistic traffic per AC", "The realistic model: each AC behaves like its real application")
picture(s, SF("app_traffic.png"), MX, TOP - 0.05, 7.55, 3.3)
table(s, MX, TOP + 3.35, 7.55, [0.6, 3.2, 3.75], [
    ["AC", "From a spec / measurement", "Own choice or deviation"],
    ["**VO**", "G.711 20 ms frames; Brady talk/silence", "SID interval from AMR; no IP/UDP header"],
    ["**VI**", "3GPP TR 38.838: frame size and jitter", "rate 1.5 Mb/s (3GPP: 30–60 Mb/s)"],
    ["**BE**", "Crovella & Bestavros: Pareto shapes", "ON/OFF times, size range, rate"],
    ["**BK**", "—", "CBR: no standard background model"]],
    size=10.5, head_size=10, row_h=0.33)
rx, rw = MX + 7.75, CW - 7.75
for i, (h, t) in enumerate([
        ("VO · talkspurts (Brady 1969)", "Talk ~1.0 s, silence ~1.35 s (exponential): 43 % talking. G.711 "
         "frame 172 B every 20 ms, 22 B comfort noise every 160 ms. **≈ 30 kb/s.**"),
        ("VI · XR video (3GPP, A2)", "60 fps, ±4 ms jitter. Frame ≈ 3125 B (Gaussian, ±10.5 %) → "
         "2–4 packets that arrive **together**. **1.5 Mb/s.**"),
        ("BE · web, Pareto ON/OFF", "Browsing ~0.2 s / reading ~0.6 s, Pareto α = 1.4. Objects Pareto "
         "α = 1.5, 4–200 kB: rare **huge bursts**. **0.5 Mb/s.**"),
        ("BK · backup, CBR", "One packet every 12.8 ms, uniform 200–1400 B. Smooth and predictable. "
         "**0.5 Mb/s.**")]):
    card(s, rx, TOP + i * 1.31, rw, 1.21, h, t, kind=("a", "p", "g", "n")[i], size=11.5)

# ================================================================ 8 greedy search
s = slide(8)
header(s, 8, "Modification · policy search", "Greedy search over the 12 EDCA knobs, once per traffic model")
picture(s, SF("greedy.png"), MX, TOP, CW, 4.75)
caption(s, MX, 6.85, CW, "Design load n = the first number of stations where the default fails a QoS target "
        "(10 for saturated, Poisson and realistic; 6 for MMPP).", align=PP_ALIGN.CENTER)

# ================================================================ 9 objective
s = slide(9)
header(s, 9, "Modification · policy search", "What the search maximizes: meet every QoS target first, then goodput")
rect(s, MX, TOP, CW, 1.25, fill=BG, line=HAIR, radius=0.06)
picture(s, SF("objective.png"), MX + 0.3, TOP + 0.12, CW - 0.6, 1.0, border=False)
(lx, lw), (rx, rw) = two_col(left=0.5)
y = TOP + 1.45
rect(s, lx, y, lw, 2.6, fill=CARD2, line=HAIR, radius=0.05)
_, tf = textbox(s, lx + 0.2, y + 0.16, lw - 0.4, 2.35)
p = para(tf, first=True, space_after=6)
run(p, "TERMS", 10.5, ACCENT, bold=True, font=MONO, spacing=1.4)
for sym, desc in [("θ", "the EDCA set: 12 knobs"), ("v__k__", "how far QoS target k is missed, 0 if met"),
                  ("v__k__^^max^^", "the target's own limit (common scale)"),
                  ("G", "total goodput [Mb/s]"), ("D^^95^^__BE__", "BE 95th-percentile delay [ms]")]:
    p = para(tf, space_after=4)
    add_tab(p, 1.3)
    rich(p, sym, 14, ACCENT, font=MONO)
    run(p, "\t", 14)
    rich(p, desc, 14)
card(s, rx, y, rw, 1.22, "Reading it", "×100 makes any missed target outweigh every Mb/s of goodput. Among sets "
     "that meet all targets, more goodput wins; BE delay only breaks ties.", kind="a", size=13)
card(s, rx, y + 1.38, rw, 1.22, "Saturated search", "Uses the papers' view instead: maximize throughput, with "
     "access-delay limits for VO and VI and BK ≥ 5 % of throughput.", kind="p", size=13)
table(s, MX, 6.3, CW, [1.4, 2.5, 2.2, 2.8, 1.6], [
    ["Target k", "VO 95th-pct delay", "VO late or lost", "VI frames on time", "BK loss"],
    ["limit", "≤ 20 ms", "≤ 1 %", "≥ 99 % within 10 ms", "≤ 5 %"]], size=13, row_h=0.37)

# ================================================================ 10 plant
s = slide(10)
header(s, 10, "Modification · the control view", "The network as a system to control")
# blocks (inches)
block(s, 4.8, TOP + 0.05, 3.4, 0.85, "DISTURBANCE  d(t)", "", "users n(t), rate λ(t), bursts", kind="p")
block(s, 0.9, TOP + 1.3, 2.9, 1.15, "INPUT  θ", "EDCA set", "12 knobs: CW, AIFSN per AC", kind="a")
block(s, 4.8, TOP + 1.2, 3.4, 1.35, "PLANT", "WLAN + queues", "1 AP, n stations, 4 ACs each")
block(s, 9.3, TOP + 1.3, 2.9, 1.15, "OUTPUT  y", "QoS per AC", "delay, VI on time, loss", kind="g")
block(s, 2.55, TOP + 3.0, 2.9, 0.85, "CONTROLLER", "", "busy > 0.6 → high-load set", kind="a")
block(s, 7.35, TOP + 3.0, 3.3, 0.85, "MEASURE", "", "channel busy fraction, every 100 ms")
cy = TOP + 1.875
arrow(s, 6.5, TOP + 0.9, 6.5, TOP + 1.2, color=PEAK)
arrow(s, 3.8, cy, 4.8, cy)
arrow(s, 8.2, cy, 9.3, cy)
j_in, j_out = 4.0, 8.75  # junctions on the two arrows
for jx in (j_in, j_out):
    dot = rect(s, jx - 0.06, cy - 0.06, 0.12, 0.12, fill=ACCENT, radius=0, shape=MSO_SHAPE.OVAL)
arrow(s, j_out, cy + 0.06, j_out, TOP + 3.0, color=ACCENT, dash=True)
arrow(s, 7.35, TOP + 3.425, 5.45, TOP + 3.425, color=ACCENT, dash=True)
arrow(s, j_in, TOP + 3.0, j_in, cy + 0.06, color=ACCENT, dash=True)
caption(s, j_in + 0.12, TOP + 2.6, 1.6, "switches θ", size=11)
caption(s, j_out + 0.12, TOP + 2.6, 2.2, "taps the network", size=11)
caption(s, 10.8, TOP + 3.15, 1.9, "feedback loop (part 2), dashed", size=11)
cw4 = (CW - 0.6) / 4
for i, (h, t, k) in enumerate([
        ("Gain", "If I turn one knob, how much does QoS change, and in which direction?", "a"),
        ("Response time", "When the load jumps, how long until the delays settle?", "a"),
        ("Frequency response", "Which load changes can the network follow, and which does it average out?", "a"),
        ("Closed loop", "Does switching the EDCA set automatically with the load help?", "p")]):
    card(s, MX + i * (cw4 + 0.2), 5.8, cw4, 1.35, h, t, kind=k, size=12)

# ================================================================ 11 setup
s = slide(11)
header(s, 11, "ns-3 setup", "One scenario file, Python around it, ≈ 32,800 runs (100 seeds per point)")
picture(s, SF("flow.png"), MX, TOP, CW, BOT - TOP)

# ================================================================ 11b system + traffic at a glance
s = slide(12)
header(s, 12, "Recap · system and traffic model", "System and traffic model at a glance, before the results")
(lx, lw), (rx, rw) = two_col(left=0.44)
tb = table(s, lx, TOP, lw, [1.25, 3.75], [
    ["System model", ""],
    ["Topology", "1 AP + n stations on a 5 m circle, uplink, ideal channel (no errors, no hidden nodes)"],
    ["Station", "4 EDCA queues: **VO, VI, BE, BK**, one flow each"],
    ["PHY", "802.11a: 54 Mb/s data, 24 Mb/s control, basic access"],
    ["MAC", "EDCA θ = CWmin, CWmax, AIFSN per AC (**12 knobs**); TXOP 0, retry 7"],
    ["Load", "n = 2–14 stations, or time-varying n(t) / λ(t)"],
    ["QoS targets", "VO 95th ≤ 20 ms, ≤ 1 % late · VI ≥ 99 % frames ≤ 10 ms · BK ≥ 95 % delivered"],
    ["Output", "per-AC delay, loss, VI on time → **QoS capacity n∗**"]],
    size=12, head_size=12, row_h=0.6)
tb.cell(0, 0).merge(tb.cell(0, 1))
table(s, rx, TOP, rw, [0.6, 2.4, 2.3, 1.0], [
    ["AC", "Traffic (per station)", "Message size", "Rate"],
    ["**VO**", "G.711 voice", "172 B talk / 22 B silence", "30 kb/s"],
    ["**VI**", "XR video, 60 fps (3GPP)", "≈ 3125 B → 2–4 packets", "1.5 Mb/s"],
    ["**BE**", "web objects", "Pareto, mean ≈ 10 kB", "0.5 Mb/s"],
    ["**BK**", "background", "uniform 200–1400 B", "0.5 Mb/s"]],
    size=12, head_size=12, row_h=0.36, align_right=(3,))
table(s, rx, TOP + 2.0, rw, [1.5, 4.8], [
    ["Arrival model", "When messages arrive"],
    ["Saturated", "queues always full (the papers' assumption)"],
    ["Poisson", "random times, constant rate"],
    ["MMPP", "bursty: ON 0.1 s at 3.08× the mean, OFF 0.3 s at 0.31×"],
    ["Realistic", "per app: talkspurts, 60 fps frames, Pareto ON/OFF, CBR"],
    ["n(t) · λ(t)", "load over a day: more users · busier users"]],
    size=12, head_size=12, row_h=0.36)
card(s, rx, TOP + 4.3, rw, 0.9, "",
     "Same sizes and mean rates (**≈ 2.5 Mb/s per station**) in every model: "
     "**only the arrival timing differs**.", kind="a", size=13, anchor=MSO_ANCHOR.MIDDLE)

# ================================================================ 12 bridge
s = slide(12)
header(s, 12, "Results · baseline bridge", "Kong's lesson still holds with 4 ACs on 802.11a")
picture(s, F("fin_saturation.png"), MX, TOP, CW, 4.25)
(lx, lw), (rx, rw) = two_col(left=0.5)
bullets(s, lx, 6.35, lw, 0.8, ["**VO and VI take the channel.** BK gets 2 kb/s at n = 2 and nothing "
                               "measurable from n = 4; BE falls from 0.49 to 0.08 Mb/s."], size=13.5)
bullets(s, rx, 6.35, rw, 0.8, ["**Total throughput collapses** 14.4 → 5.3 Mb/s (n = 2 → 10): VO's window 3–7 "
                               "and VI's 7–15 are tiny for 20+ always-full queues."], size=13.5)

# ================================================================ 13 load curves
s = slide(13)
header(s, 13, "Results · traffic models", "Same mean load, but QoS capacity ranges from 5 to 8 stations")
picture(s, F("fin_loadcurve.png"), MX, TOP, 8.2, BOT - TOP)
rx, rw = MX + 8.4, CW - 8.4
table(s, rx, TOP, rw, [2.6, 0.8], [["Default EDCA", "n*"], ["MMPP (bursty)", "!!5!!"], ["Poisson", "8"],
                                    ["Realistic", "8"]], size=13, row_h=0.36, align_right=(1,))
bullets(s, rx, TOP + 1.6, rw, 0.4, ["**Video fails first** (realistic: BK)."], size=13)
card(s, rx, TOP + 2.05, rw, 1.15, "Packet length?",
     "Fixed vs variable length does not change capacity. **Timing matters, not size.**", kind="a", size=12.5)
rect(s, rx, TOP + 3.35, rw, BOT - TOP - 3.35, fill=CARD2, line=HAIR, radius=0.05)
_, tf = textbox(s, rx + 0.18, TOP + 3.47, rw - 0.36, 0.3)
run(para(tf, first=True, space_after=0), "TWO PANEL METRICS", 10.5, ACCENT, bold=True, font=MONO, spacing=1.4)
picture(s, SF("metrics.png"), rx + 0.15, TOP + 3.8, rw - 0.3, 0.9, border=False)
_, tf = textbox(s, rx + 0.18, TOP + 4.72, rw - 0.36, 0.5)
rich(para(tf, first=True, space_after=0), "T = 20 s window. Only data that arrived counts: no headers, retries or "
     "losses.", 11, MUTED)

# ================================================================ 14 search results
s = slide(14)
header(s, 14, "Results · policy search", "Every realistic optimum puts BE below BK")
picture(s, F("fin_search.png"), MX, TOP, CW, 2.75)
AC_VO, AC_VI = RGBColor(0x2F, 0x63, 0xE6), RGBColor(0xC8, 0x64, 0x1C)
AC_BE, AC_BK = RGBColor(0x1F, 0x8A, 0x52), RGBColor(0x7C, 0x4D, 0xBF)
tb = table(s, MX, TOP + 2.8, 7.9, [1.75, 0.95, 0.95, 1.2, 1.2, 1.45], [
    ["", "Optimum (CWmin, CWmax, AIFSN)", "", "", "", ""],
    ["Model (design n*)", "VO", "VI", "BE", "BK", "J"],
    ["802.11e default", "3,7,2", "7,15,2", "15,1023,3", "15,1023,7", ""],
    ["saturated (10)", "7,15,2", "**1,7,2**", "31,1023,3", "**31,63,2**", "−142 → 5.1"],
    ["Poisson (10)", "3,15,2", "**15,15,2**", "15,1023,**9**", "31,511,7", "−2166 → −111"],
    ["MMPP (6)", "3,7,2", "7,15,2", "15,1023,**7**", "15,1023,7", "−174 → 14.9"],
    ["realistic (10)", "3,7,2", "**15,15,2**", "31,1023,**8**", "31,1023,**5**", "−683 → 19.0"]],
    size=12, head_size=11.5, row_h=0.29, hl=(5,), align_right=(5,),
    col_colors=[None, AC_VO, AC_VI, AC_BE, AC_BK, None], head_rows=2)
tb.cell(0, 1).merge(tb.cell(0, 4))
tb.cell(0, 1).text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
caption(s, MX, TOP + 4.9, 7.9, "**Bold** = the key change from the default. "
        "* design n = first n where the default fails; the default holds 5 stations under MMPP, so its search "
        "runs at 6.", size=10.5)
rx, rw = MX + 8.1, CW - 8.1
card(s, rx, TOP + 2.9, rw, 1.05, "1 · BE below BK", "BE AIFSN → 7–9: web bursts are what delay video.",
     kind="a", size=12.5)
card(s, rx, TOP + 4.05, rw, 1.15, "2 · Sign flip", "A smaller VI window: best move under saturation, among the "
     "worst with real video.", kind="p", size=12.5)

# ================================================================ 15 cross-eval
s = slide(15)
header(s, 15, "Results · cross-evaluation", "The answer: no. The saturation optimum is the worst set")
picture(s, F("fin_crosseval.png"), MX, TOP, 7.9, BOT - TOP - 0.62)
rect(s, MX, BOT - 0.55, 7.9, 0.55, fill=CARD, radius=0.08)
caption(s, MX + 0.15, BOT - 0.49, 7.6, "**Each line = one fixed EDCA set:** the 802.11e default, or an optimum from the previous slide's table (searched under one traffic model). **Each column = the traffic it is tested under.**", size=11)
rx, rw = MX + 8.1, CW - 8.1
table(s, rx, TOP, rw, [1.6, 1.0, 0.85, 0.75], [
    ["QoS capacity n*", "Poisson", "MMPP", "Real."],
    ["802.11e default", "8", "5", "8"],
    ["saturation-opt.", "!!6!!", "!!4!!", "!!7!!"],
    ["Poisson-opt.", "++9++", "++6++", "++10++"],
    ["MMPP-opt.", "8", "6", "9"],
    ["realistic-opt.", "8", "6", "10"]], size=12.5, head_size=11, row_h=0.38, hl=(2,), align_right=(1, 2, 3))
bullets(s, rx, TOP + 2.5, rw, 2.7, [
    "Saturation-opt. loses 1–2 stations vs the default and is the only set that breaks the **voice** target.",
    "**Price paid by BE:** its delay is 1.2–2.6× the default's.",
    "Goodput differs < 1 Mb/s: what changes is **who** waits."], size=13.5)

# ================================================================ 16 primer
s = slide(16)
header(s, 16, "Part 2 · should EDCA adapt during the day?", "Three plain questions, with a shower as the analogy")
cw3 = (CW - 0.4) / 3
for i, (tag, big, t) in enumerate([
        ("Question 1 · gain", "Which way, how much?", "Turning the shower knob: how much hotter does the water get? "
         "Here: which way does each EDCA knob move QoS?"),
        ("Question 2 · response time", "How fast?", "After you turn it, how long until the water at your head "
         "changes? Here: after the load jumps, how long until delays settle?"),
        ("Question 3 · frequency response", "Can it keep up?", "Wiggle the knob fast and the temperature can't "
         "follow; it averages out. Here: which load changes does the network follow?")]):
    card(s, MX + i * (cw3 + 0.2), TOP, cw3, 2.7, tag, t, kind="a", size=15, big=big)
(lx, lw), (rx, rw) = two_col(left=0.55)
card(s, lx, TOP + 2.95, lw, 2.2, "Quasi-static: the word to remember",
     "If the load changes **much more slowly** than the network responds, the network is always in its steady "
     "state for the current load. Then QoS at any moment is just a lookup: \"what is the QoS at this many users?\"",
     kind="g", size=15)
card(s, rx, TOP + 2.95, rw, 2.2, "Why it matters for the design",
     "Quasi-static ⇒ a fixed EDCA set, or a simple table of sets by load, is enough. Not quasi-static ⇒ you need "
     "a fast controller.", kind="p", size=15)

# ================================================================ 17 step
s = slide(17)
header(s, 17, "Part 2 · questions 1 and 2", "Knob effects flip with the traffic; voice and video settle in tens of ms")
picture(s, F("fin_step.png"), MX, TOP, CW, 3.35)
for i, (h, t, k) in enumerate([
        ("How to read", "At t = 0 the number of stations jumps (e.g. 4 → 10). The curves show each AC's delay "
         "climbing to its new level. **Response time** = time to cover 63 % of the change.", "n"),
        ("Q2 · How fast", "VO, VI, BE: **5–60 ms**. BK: **up to 0.5 s**, since it waits for everyone else. "
         "No overshoot.", "a"),
        ("Q1 · Which way", "The same knob can help under saturation and hurt under real traffic (VI window). "
         "Tuning from the papers' models can push it the wrong way.", "p")]):
    card(s, MX + i * (cw3 + 0.2), 5.45, cw3, 1.65, h, t, kind=k, size=12.5)

# ================================================================ 18 Bode
s = slide(18)
header(s, 18, "Part 2 · question 3", "A day is far too slow to matter: the network is quasi-static")
picture(s, SF("bode_sketch.png"), MX, TOP, 5.1, 3.3)
picture(s, F("fin_bode.png"), MX + 5.3, TOP, CW - 5.3, 3.3)
for i, (h, t, k) in enumerate([
        ("What is measured", "**Mean packet delay** (send → AP) per AC while n swings 4 ↔ 9. Gain = measured "
         "delay swing ÷ the swing the steady-state curve predicts.", "n"),
        ("Slow vs fast region", "**Slow (green):** 0 dB = ×1, the delay follows the load fully, no lag. "
         "**Fast (grey):** queues can't fill and drain in time: the swing is **damped** (−6 dB = half), delay "
         "stays near its average.", "a"),
        ("So", "A day is **tens of thousands of times slower** than the slowest corner (BK, ≈ 4 s period): "
         "always in the slow region. Time of day needs no fast controller.", "g")]):
    card(s, MX + i * (cw3 + 0.2), 5.35, cw3, 1.8, h, t, kind=k, size=12)

# ================================================================ 18b Bode in time: slow vs fast
s = slide(0)
header(s, 0, "Part 2 · question 3, in time", "What “keeping up” looks like: the same 4 ↔ 9 swing, slow vs fast")
picture(s, F("fin_bode_time.png"), MX, TOP, 8.3, BOT - TOP)
rx, rw = MX + 8.5, CW - 8.5
for i, (h, t, k) in enumerate([('Slow · 5 s swing', 'Both delays sit on the dashed steady-state line. **VI follows at once**; BK follows about **0.3 s late** and still reaches nearly its full level. The network **keeps up**.', 'g'), ('Fast · 0.05 s swing', "Same swing, but queues can't fill or drain in 25 ms. VI moves only **0.8–1.6 ms** (not 0.75–2.2), BK stays at **2–5 ms** (not 0–75): **damped** toward the average.", 'a'), ('But damped ≠ harmless', 'Only the **mean** is smoothed. Packets that arrive in the 9-station moments still wait longer, so deadlines feel every burst. Next: why bursts cost capacity.', 'p')]):
    card(s, rx, TOP + i * 1.75, rw, 1.65, h, t, kind=k, size=11.5)

# ================================================================ 19 Jensen
s = slide(19)
header(s, 19, "Part 2 · why bursts cost capacity", "Bursty traffic loses 3 stations of capacity because the QoS curve bends")
picture(s, SF("jensen.png"), MX, TOP, 4.4, 3.3)
picture(s, F("fin_mmpp_qs.png"), MX + 4.6, TOP, CW - 4.6, 3.3)
for i, (h, t, k) in enumerate([
        ("The idea", "MMPP spends 75 % of the time quiet and 25 % at 3× the load. Near capacity the late-frame "
         "curve bends up, so the busy 25 % hurts far more than the quiet 75 % helps.", "n"),
        ("The prediction (right)", "Average the Poisson curve over the ON and OFF loads. It predicts MMPP's video "
         "result **within 2–3 points**, with no extra simulation.", "a"),
        ("So", "The drop from 8 (Poisson) to 5 stations (MMPP) is explained by the bend. Voice and video react "
         "faster than a burst, so they feel every burst.", "g")]):
    card(s, MX + i * (cw3 + 0.2), 5.4, cw3, 1.7, h, t, kind=k, size=12.5)

# ================================================================ 20 day
s = slide(20)
header(s, 20, "Part 2 · a compressed day", "At rush hour the network can jam, and stays jammed until load drops")
picture(s, F("fin_day.png"), MX, TOP, 7.4, BOT - TOP)
rx, rw = MX + 7.6, CW - 7.6
table(s, rx, TOP, rw, [2.45, 1.45, 1.1], [
    ["Policy", "Runs jammed", "Video on time"],
    ["802.11e default", "!!100 / 100!!", "63 %"],
    ["saturation-opt.", "!!100 / 100!!", "39 %"],
    ["realistic-opt.", "49 / 100", "89 %"],
    ["**Poisson-opt.**", "++12 / 100++", "++97 %++"],
    ["switch default ↔ Poisson-opt.", "11 / 100", "97 %"]],
    size=12, head_size=11, row_h=0.38, hl=(4,), align_right=(1, 2))
card(s, rx, TOP + 2.45, rw, 1.45, "Like a traffic jam", "Near 11–12 users a run can tip into a jam at a random "
     "moment. Full queues keep contention high, so it only clears when users leave. (100 runs per set.)", kind="p", size=12)
card(s, rx, TOP + 4.0, rw, 1.2, "So", "The best set is the one with the most room at the peak. Switching sets "
     "adds nothing: it switches long before the peak.", kind="g", size=12)

# ================================================================ 21 rate day
s = slide(21)
header(s, 21, "Part 2 · more users or busier users?", "What jams the network is how many users compete, not just the load")
picture(s, F("fin_rateday.png"), MX, TOP, 7.4, BOT - TOP)
table(s, rx, TOP, rw, [3.3, 1.5], [
    ["Default EDCA, same peak load", "Jammed"],
    ["12 users at the peak, n(t)", "!!100 / 100!!"],
    ["12 users, each busier, λ(t)", "!!100 / 100!!"],
    ["**7 users, each busier, λ(t)**", "++0 / 100++"]], size=12.5, head_size=11, row_h=0.4, hl=(3,),
      align_right=(1,))
bullets(s, rx, TOP + 1.85, rw, 2.0, [
    "Below capacity, more users and busier users give the **same QoS**.",
    "At the peak, **12 light users jam; 7 heavy users never do** (p < 10^^−50^^).",
    "The Poisson-optimal set rarely jams: 0–12 of 100 runs."], size=13)
card(s, rx, TOP + 3.9, rw, 1.3, "So", "A busy-hour model that only raises each user's rate, as my A1 did, "
     "**underestimates** the jam risk.", kind="p", size=13)

# ================================================================ 22 limitations
s = slide(22)
header(s, 22, "Limitations", "What this does not cover, and how far it scales")
cw2 = (CW - 0.3) / 2
for i, (h, t) in enumerate([('Network', 'One BSS, uplink only, ideal channel. Legacy 802.11a without aggregation, TXOP 0. No TCP, so web traffic does not slow down under delay.'), ('Traffic', 'Synthetic models (Brady, 3GPP XR, Pareto web), no traces. Every station has the same traffic mix.'), ('Search and statistics', 'Greedy search finds a local optimum; retry limit and σ not searched; search on 3 seeds, evaluation on 100. BE has no QoS target.'), ('Control analysis', 'Linear tools on a nonlinear network describe it only near one load. One controller design, not tuned. Jam counts: 100 runs per policy.')]):
    card(s, MX + (i % 2) * (cw2 + 0.3), TOP + (i // 2) * 1.32, cw2, 1.2, h, t, size=12.5)
_, tf = textbox(s, MX, TOP + 2.68, CW, 0.3)
run(para(tf, first=True, space_after=0), "SCALING TO MORE STATIONS", 10.5, FAINT, bold=True, font=MONO, spacing=1.4)
for i, (h, t, k) in enumerate([('Why it breaks near 12 stations', 'Each station offers **≈ 2.5 Mb/s**; 802.11a without aggregation delivers **≈ 23 Mb/s**. The channel is full at ≈ 9–10 stations; at 12 the load is ~30 % above capacity. Breaking point = capacity ÷ load per station.', 'a'), ('Should carry over', 'Timing matters more than the mean load; the QoS curve bends near capacity; saturation-tuned sets misfit real traffic; a day is quasi-static; margin at the peak beats a fast controller.', 'g'), ('Not shown for larger networks', 'Station counts (5 / 8 / 8), corners, best knob values (the ideal CW grows with contenders) and the jam threshold. More, lighter stations may jam sooner: needs runs at lower rate per station or on 802.11ax.', 'p')]):
    card(s, MX + i * (cw3 + 0.2), TOP + 3.0, cw3, 2.2, h, t, kind=k, size=12.5)

# ================================================================ 23 conclusion
s = slide(23)
header(s, 23, "Conclusion", "The story in four steps")
for i, (h, t, k) in enumerate([
        ("1 · The question", "The EDCA set tuned for saturated traffic is the **worst** of five under realistic "
         "traffic: 1–2 stations fewer than the default, and it breaks voice.", "p"),
        ("2 · Why", "What decides it is **when** traffic arrives and how each class behaves, not packet size. "
         "Fix: put BE below BK and widen VI's window.", "a"),
        ("3 · Over the day", "Load changes slowly, so the network is always settled (quasi-static). A fixed set "
         "is enough; a switching controller adds nothing.", "a"),
        ("4 · The real danger", "A **jam at rush hour**, triggered by how many users compete. Choose the set with "
         "the most room at the peak.", "g")]):
    card(s, MX + (i % 2) * (cw2 + 0.3), TOP + (i // 2) * 1.45, cw2, 1.3, h, t, kind=k, size=14.5)
_, tf = textbox(s, MX, TOP + 2.95, CW, 0.3)
run(para(tf, first=True, space_after=0), "THREE NUMBERS TO REMEMBER (ONE PER FINDING)", 10.5, FAINT, bold=True,
    font=MONO, spacing=1.4)
for i, (big, t) in enumerate([
        ("5 / 8 / 8", "stations the default EDCA set can serve under bursty / Poisson / realistic traffic, at the "
         "**same mean load** → timing matters (step 2)"),
        ("12 vs 49 of 100", "day runs that jammed at rush hour: Poisson-optimal vs realistic-optimal set → choose for "
         "margin (step 4)"),
        ("0 vs 100 of 100", "runs that jammed with the default set: same peak load from 7 heavy vs 12 light users "
         "→ contenders matter (step 4)")]):
    card(s, MX + i * (cw3 + 0.2), TOP + 3.3, cw3, 1.85, "", t, size=12.5, big=big)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
prs.save(OUT)
print("saved", OUT, "slides:", len(prs.slides._sldIdLst))
