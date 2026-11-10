"""Night Edition visual layer: page CSS and the HTML blocks Streamlit's widgets can't draw.
Every function returns an HTML string for st.html()."""
import html

import numpy as np

CSS = """<style>
:root{--board:#16181b;--panel:#202327;--rule:#33373c;--chalk:#f4f4f0;--mute:#a3a7ad;
--amber:#e3a21a;--flag:#c8321e;--flap:#0d0e10;--win:#3fae74;--loss:#e2563f;
--cond:"Sofia Sans Condensed","Sofia Sans",sans-serif;--sans:"Sofia Sans",sans-serif}
::selection{background:var(--amber);color:var(--flap)}
html{scrollbar-color:#3b3f45 var(--board)}
a:focus-visible,button:focus-visible,[role="tab"]:focus-visible,summary:focus-visible{outline:2px solid var(--amber)!important;outline-offset:2px}
input,textarea{caret-color:var(--amber)}

/* top flag bar: Streamlit's header carries the navigation */
header[data-testid="stHeader"]{background:var(--flag);height:3.5rem}
header[data-testid="stHeader"]::before{content:"NBA Prop Calculator";font:900 1.45rem/3.5rem var(--cond);
  text-transform:uppercase;letter-spacing:.01em;color:#fff;padding-left:1.5rem;white-space:nowrap;align-self:center}
header[data-testid="stHeader"] a,header[data-testid="stHeader"] a span,header[data-testid="stHeader"] button{
  color:#fff!important;font-family:var(--cond)!important;font-weight:800!important;text-transform:uppercase;letter-spacing:.06em}
header[data-testid="stHeader"] a{border-radius:0!important;border-bottom:3px solid transparent;background:transparent!important}
header[data-testid="stHeader"] a[aria-current="page"],header[data-testid="stHeader"] a[aria-selected="true"]{border-bottom-color:#fff}
header[data-testid="stHeader"] svg{color:#fff;fill:#fff}
header[data-testid="stHeader"]::after{content:var(--np-when,"");position:absolute;right:3.6rem;top:0;
  font:800 1rem/3.5rem var(--cond);letter-spacing:.08em;text-transform:uppercase;color:#fff;white-space:nowrap;pointer-events:none}
[data-testid="stDecoration"]{display:none}

/* sidebar */
[data-testid="stSidebar"] label p,[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p{
  font-family:var(--cond);font-weight:800;text-transform:uppercase;letter-spacing:.08em;font-size:.82rem;color:var(--mute)}
[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3{font-size:1.05rem!important;letter-spacing:.1em;text-transform:uppercase;
  border-top:3px solid var(--chalk);padding-top:.5rem!important;margin-top:.6rem}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"]{color:var(--mute)}

/* main column */
.block-container{padding-top:5rem;max-width:1240px}
[data-testid="stMain"] h1,[data-testid="stMain"] h2{text-transform:uppercase;letter-spacing:-.005em}
[data-testid="stTabs"] [role="tablist"]{gap:1.8rem;border-bottom:1px solid var(--rule)}
[data-testid="stTab"] p{font-family:var(--cond)!important;font-weight:800!important;text-transform:uppercase;letter-spacing:.08em;font-size:1.02rem!important;color:var(--mute)}
[data-testid="stTab"]:hover p{color:var(--chalk)}
[data-testid="stTab"][aria-selected="true"] p{color:var(--amber)}
[data-testid="stTab"][aria-selected="true"] > div:last-child:not([data-testid]){background:var(--amber)!important;height:3px}
[data-testid="stMain"] [data-testid="stWidgetLabel"] p{font-family:var(--cond);font-weight:800;text-transform:uppercase;letter-spacing:.08em;font-size:.82rem;color:var(--mute)}
[data-testid="stExpander"] summary p{font-family:var(--cond);font-weight:800;text-transform:uppercase;letter-spacing:.08em}
[data-testid="stCaptionContainer"]{color:var(--mute)}
.stButton button,.stFormSubmitButton button{font-family:var(--cond);font-weight:800;text-transform:uppercase;letter-spacing:.08em}

/* ---- blocks ---- */
.np{font-family:var(--sans);color:var(--chalk);font-variant-numeric:tabular-nums}
.np-head{display:grid;grid-template-columns:1fr auto;align-items:end;gap:2rem;border-top:5px solid var(--chalk);padding-top:1rem}
.np-head h1{font:900 clamp(3rem,7vw,6rem)/.86 var(--cond);text-transform:uppercase;margin:0;padding:0;color:var(--chalk);letter-spacing:-.005em;overflow-wrap:anywhere}
.np-head.bare{grid-template-columns:1fr;border-top:0;padding-top:0}
.np-head.bare .np-figs{gap:2rem}
.np-head.bare .lab{text-align:left}
.np-deck{font:600 1.15rem/1.4 var(--sans);color:var(--mute);margin:.7rem 0 0}
.np-deck b{color:var(--chalk);font-weight:700}
.np-figs{display:flex;gap:1.4rem;align-items:flex-end}
.np-fig .lab{font:800 .82rem var(--cond);letter-spacing:.12em;text-transform:uppercase;color:var(--mute);margin-top:.5rem;text-align:right}
.np-vs{font:800 1.5rem var(--cond);color:var(--mute);padding-bottom:2.3rem}
.flap{display:flex;gap:4px}
.flap i{width:3.4rem;height:5rem;background:var(--flap);border:1px solid var(--rule);border-radius:3px;
  font:800 3.9rem/4.9rem var(--cond);font-style:normal;text-align:center;position:relative;color:var(--chalk)}
.flap i::after{content:"";position:absolute;left:0;right:0;top:50%;height:2px;background:#000}
.flap i.d{width:1.4rem}
.flap i.d::after{display:none}
.flap.amber i{color:var(--amber)}
.flap.sm i{width:2.4rem;height:3.5rem;font-size:2.7rem;line-height:3.4rem}
.flap.sm i::after{height:1px;opacity:.55}
.flap.sm i.d{width:1rem}

.np-strip{position:relative;height:9.5rem;border-top:3px solid var(--chalk);border-bottom:1px solid var(--rule);margin-top:1.4rem}
.np-bars{position:absolute;left:0;right:0;bottom:1.9rem;height:6.2rem;display:flex;align-items:flex-end;gap:2px}
.np-bars i{flex:1;background:radial-gradient(#c9ccd1 1.1px,transparent 1.35px) 0 0/5px 5px}
.np-bars i.o{background:radial-gradient(var(--amber) 1.25px,transparent 1.5px) 0 0/5px 5px}
.np-rule{position:absolute;bottom:1.4rem;top:.5rem;width:4px;margin-left:-2px;background:var(--chalk)}
.np-rule em{position:absolute;top:0;left:10px;font:900 1.35rem var(--cond);font-style:normal;white-space:nowrap;color:var(--chalk)}
.np-rule.flip em{left:auto;right:10px}
.np-mark{position:absolute;bottom:1.15rem;width:18px;height:18px;margin-left:-9px;background:var(--flag);border:3px solid var(--board);transform:rotate(45deg)}
.np-axis{position:absolute;bottom:0;left:0;right:0;height:1.2rem;font:600 .8rem var(--sans);color:var(--mute)}
.np-axis span{position:absolute;transform:translateX(-50%)}
.np-key{display:flex;gap:1.4rem;font:600 .8rem var(--sans);color:var(--mute);margin-top:.45rem}
.np-key i{display:inline-block;width:12px;height:12px;vertical-align:-1px;margin-right:6px}
.np-key i.u{background:radial-gradient(#c9ccd1 1.1px,transparent 1.35px) 0 0/5px 5px}
.np-key i.o{background:radial-gradient(var(--amber) 1.25px,transparent 1.5px) 0 0/5px 5px}
.np-key i.m{background:var(--flag);transform:rotate(45deg) scale(.8)}

.np-odds{display:grid;grid-template-columns:repeat(4,1fr);border-bottom:3px solid var(--chalk);margin-top:1rem}
.np-odds div{padding:.7rem 1rem .8rem 0;border-right:1px solid var(--rule);margin-right:1rem}
.np-odds div:last-child{border:0;margin:0}
.np-odds small{font:800 .82rem var(--cond);letter-spacing:.1em;text-transform:uppercase;color:var(--mute)}
.np-odds b{display:block;font:900 2.6rem/1.05 var(--cond);margin-top:.2rem}
.np-odds span{display:block;font:500 .85rem/1.35 var(--sans);color:var(--mute);margin-top:.2rem}
.np-odds .win b{color:var(--win)}.np-odds .loss b{color:var(--loss)}.np-odds .amber b{color:var(--amber)}

.np-sec{display:flex;justify-content:space-between;align-items:baseline;border-top:3px solid var(--chalk);
  border-bottom:1px solid var(--rule);padding:.45rem 0;margin:1.4rem 0 .2rem}
.np-sec h3{font:900 1.35rem var(--cond)!important;text-transform:uppercase;letter-spacing:.02em;margin:0!important;padding:0!important;color:var(--chalk)}
.np-sec span{font:600 .85rem var(--sans);color:var(--mute)}

.np-flag{display:grid;grid-template-columns:auto 1fr;gap:1rem;align-items:center;border:1px solid var(--rule);border-left-width:0;background:var(--panel);margin:.3rem 0}
.np-flag b{font:900 1rem var(--cond);letter-spacing:.1em;text-transform:uppercase;padding:.75rem 1rem;color:#fff;align-self:stretch;display:flex;align-items:center}
.np-flag p{margin:0;padding:.6rem 1rem .6rem 0;font:500 .95rem/1.4 var(--sans)}
.np-flag.out b{background:var(--flag)}.np-flag.warn b{background:var(--amber);color:var(--flap)}
.np-flag.info b{background:#3b3f45}.np-flag.win b{background:var(--win);color:var(--flap)}

.np-live{display:flex;gap:1.2rem;align-items:center;font:800 1rem var(--cond);letter-spacing:.1em;text-transform:uppercase;margin-bottom:.6rem}
.np-live .lamp{width:11px;height:11px;border-radius:50%;background:var(--amber);box-shadow:0 0 0 3px rgba(227,162,26,.25)}
.np-live .st{color:var(--amber)}.np-live .mt{color:var(--mute)}
.np-live.final .st{color:var(--chalk)}

.np-board{width:100%;border-collapse:collapse;font:700 1.08rem var(--cond);text-transform:uppercase;letter-spacing:.03em}
.np-board th{font:800 .78rem var(--cond);letter-spacing:.12em;color:var(--mute);text-align:left;padding:.5rem .6rem;border-bottom:1px solid var(--rule);vertical-align:bottom}
.np-board td{padding:.55rem .6rem;border-bottom:1px solid var(--rule);vertical-align:top;white-space:nowrap}
.np-board td.r,.np-board th.r{text-align:right;white-space:nowrap}
.np-board td.note{font:500 .92rem/1.4 var(--sans);text-transform:none;letter-spacing:0;color:var(--mute);min-width:16rem;white-space:normal;width:100%}
.np-board td.mute{color:var(--mute)}
.np-board tr.sel td:first-child{color:var(--amber)}
.np-board td.amber{color:var(--amber)}.np-board td.out{color:var(--loss)}.np-board td.win{color:var(--win)}
.np-board tr.hit td.res{color:var(--win)}.np-board tr.miss td.res{color:var(--loss)}
.np-board tr.pending td.res{color:var(--amber)}.np-board tr.void td,.np-board tr.push td.res{color:var(--mute)}
.np-board .tag{font-size:.75rem;letter-spacing:.1em;color:var(--amber);margin-left:.4rem}
.np-board a.del{color:#5d6168!important;text-decoration:none!important;font-weight:900;font-size:1.2rem;line-height:1;padding:0 .3rem;margin:0 .45rem 0 -.3rem}
.np-board a.del:hover,.np-board a.del:focus-visible{color:var(--flag)!important}
.np-board a.go{color:var(--amber)!important;text-decoration:underline;text-underline-offset:3px}
.np-board a.go:hover{color:var(--chalk)!important}
.np-scroll{overflow-x:auto}

.np-empty{border-top:5px solid var(--chalk);padding-top:1rem;max-width:44rem}
.np-empty h1{font:900 clamp(2.6rem,6vw,4.6rem)/.9 var(--cond);text-transform:uppercase;margin:0;padding:0;color:var(--chalk)}
.np-empty p{font:500 1.1rem/1.5 var(--sans);color:var(--mute);margin:.8rem 0 0}

@media (max-width:760px){
  header[data-testid="stHeader"]::before{font-size:1.1rem;padding:0;position:absolute;left:50%;transform:translateX(-50%)}
  header[data-testid="stHeader"]::after{display:none}
  [data-testid="stTabs"] [role="tablist"]{gap:.9rem}
  [data-testid="stTab"] p{font-size:.9rem!important;letter-spacing:.03em}
  .np-board thead{display:none}
  .np-board,.np-board tbody{display:block}
  .np-board tr{display:flex;flex-wrap:wrap;gap:.15rem 1rem;padding:.6rem 0;border-bottom:1px solid var(--rule)}
  .np-board td{border:0;padding:0;font-size:.95rem}
  .np-board td:first-child{flex:1 1 60%;font-size:1.1rem}
  .np-board td.res{order:-1;flex:0 0 auto;margin-left:auto;font-size:1.1rem}
  .np-board td:first-child{order:-2}
  .np-board td:not(:first-child):not(.res)::before{content:attr(data-label) " ";color:var(--mute);font-size:.72rem;letter-spacing:.1em}
  .np-board td.note{flex-basis:100%;min-width:0}
  .np-board.lead2 td:first-child{flex:0 1 auto}
  .np-board.lead2 td:nth-child(2){order:-2;font-size:1.1rem;flex:1 0 45%}
  .np-board.lead2 td:nth-child(2)::before{content:none}
  .np-board td.r{text-align:left}
  .block-container{padding-top:4.5rem}
  .np-head{grid-template-columns:1fr;gap:1rem}
  .np-figs{justify-content:flex-start}
  .flap i{width:2.5rem;height:3.7rem;font-size:2.8rem;line-height:3.6rem}
  .flap i.d{width:1.05rem}
  .np-vs{padding-bottom:1.7rem}
  .np-odds{grid-template-columns:1fr 1fr}
  .np-odds div:nth-child(2){border-right:0}
  .np-odds div:nth-child(-n+2){border-bottom:1px solid var(--rule)}
  .np-odds b{font-size:2.1rem}
  .np-strip{height:8rem}.np-bars{height:4.8rem}
}
</style>"""


def esc(s) -> str:
    return html.escape(str(s))


def link(url: str, text: str) -> str:
    """A link out to another site, opened in a new tab."""
    return f'<a class="go" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(text)}</a>'


def flap(text: str, tone: str = "", size: str = "") -> str:
    cells = "".join(f'<i class="{"d" if ch in ".−-" else ""}">{esc(ch)}</i>' for ch in text)
    return f'<div class="flap {tone} {size}" aria-hidden="true">{cells}</div>'


def headline(name: str, deck: str, figs: list, vs: bool = True) -> str:
    """figs: [(label, value text, tone)]; 'vs' sits between the first two when vs is set.
    With no name, renders the figures alone (live panel)."""
    parts = []
    for i, (label, value, tone) in enumerate(figs):
        if i == 1 and vs:
            parts.append('<div class="np-vs">vs</div>')
        parts.append(f'<div class="np-fig" role="group" aria-label="{esc(label)} {esc(value)}">'
                     f'{flap(value, tone, "sm" if not name else "")}<div class="lab">{esc(label)}</div></div>')
    figs_html = f'<div class="np-figs">{"".join(parts)}</div>'
    if not name:
        return f'<section class="np np-head bare">{figs_html}</section>'
    return (f'<section class="np np-head"><div><h1>{esc(name)}</h1><p class="np-deck">{deck}</p></div>'
            f'{figs_html}</section>')


def line_strip(dist, line: float, marker: float, offset: float = 0, marker_label: str = "Projection") -> str:
    """Halftone distribution of the stat with a rule at the line and a diamond at the projection.
    offset shifts the distribution (live mode: current total + remaining)."""
    lo = int(min(np.floor(dist.ppf(0.003)) + offset, np.floor(line) - 2, np.floor(marker) - 2, ))
    hi = int(max(np.ceil(dist.ppf(0.997)) + offset, np.ceil(line) + 2, np.ceil(marker) + 2))
    lo = max(lo, 0)
    xs = np.arange(lo, hi + 1)
    pm = dist.pmf(xs - offset)
    pm = pm / pm.max() if pm.max() > 0 else pm
    n = len(xs)
    bars = "".join(f'<i class="{"o" if x > line else ""}" style="height:{max(h * 100, 0.8):.1f}%"></i>'
                   for x, h in zip(xs, pm))
    pos = lambda v: (v - lo + 0.5) / n * 100
    step = max(1, int(np.ceil(n / 8 / 5.0)) * 5) if n > 16 else (2 if n > 8 else 1)
    ticks = "".join(f'<span style="left:{pos(x):.2f}%">{x}</span>' for x in xs if x % step == 0)
    lp = pos(line)
    return (f'<section class="np" aria-label="Distribution of outcomes against the line">'
            f'<div class="np-strip"><div class="np-bars">{bars}</div>'
            f'<div class="np-rule{" flip" if lp > 75 else ""}" style="left:{lp:.2f}%"><em>LINE {line:g}</em></div>'
            f'<div class="np-mark" style="left:{pos(marker):.2f}%" title="{esc(marker_label)} {marker:.1f}"></div>'
            f'<div class="np-axis">{ticks}</div></div>'
            f'<div class="np-key"><span><i class="u"></i>Under outcomes</span><span><i class="o"></i>Over outcomes</span>'
            f'<span><i class="m"></i>{esc(marker_label)} {marker:.1f}</span></div></section>')


def odds_row(cells: list) -> str:
    """cells: [(label, big value, sub line, tone)]"""
    body = "".join(f'<div class="{tone}"><small>{esc(label)}</small><b>{esc(value)}</b><span>{sub}</span></div>'
                   for label, value, sub, tone in cells)
    cols = "" if len(cells) == 4 else f' style="grid-template-columns:repeat({len(cells)},minmax(0,15rem))"'
    return f'<section class="np np-odds"{cols}>{body}</section>'


def header_when(text: str) -> str:
    """Game date and matchup for the right side of the red flag bar."""
    safe = text.replace("\\", "").replace('"', "'").replace("<", "").replace(">", "")
    return f'<style>:root{{--np-when:"{safe}"}}</style>'


def section(title: str, note: str = "") -> str:
    return f'<div class="np np-sec"><h3>{esc(title)}</h3><span>{esc(note)}</span></div>'


def flag_note(tone: str, title: str, text: str) -> str:
    return f'<div class="np np-flag {tone}" role="status"><b>{esc(title)}</b><p>{text}</p></div>'


def live_state(state: str, meta: str, live: bool = True) -> str:
    lamp = '<span class="lamp"></span>' if live else ""
    return (f'<div class="np np-live{"" if live else " final"}">{lamp}<span class="st">{esc(state)}</span>'
            f'<span class="mt">{esc(meta)}</span></div>')


def empty(title: str, text: str) -> str:
    return f'<section class="np np-empty"><h1>{esc(title)}</h1><p>{text}</p></section>'


def board(rows: list, cols: list, cls: str = "") -> str:
    """rows: list of dicts with key 'cls' plus values for cols; cols: [(key, header, align, cell class)]"""
    head = "".join(f'<th class="{a}">{esc(h)}</th>' for _, h, a, _ in cols)
    body = "".join("<tr class='{}'>{}</tr>".format(
        r.get("cls", ""), "".join(f'<td class="{a} {r.get("cls_" + k, c)}" data-label="{esc(h)}">{r[k]}</td>'
                                  for k, h, a, c in cols)) for r in rows)
    return (f'<div class="np np-scroll"><table class="np-board {cls}"><thead><tr>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


def board_df(df, formats: dict | None = None, right=(), notes=(), cell_cls=None) -> str:
    """A DataFrame as board rows. formats: {col: fn(value) -> str}; right: numeric columns;
    notes: wrapping prose columns; cell_cls: fn(col, value) -> extra class (state colors)."""
    formats = formats or {}
    cols = [(f"c{i}", str(c), "r" if c in right else "", "note" if c in notes else "")
            for i, c in enumerate(df.columns)]
    rows = []
    for _, r in df.iterrows():
        row = {}
        for (k, _, _, _), c in zip(cols, df.columns):
            v = r[c]
            missing = v is None or (isinstance(v, float) and np.isnan(v))
            row[k] = "—" if missing else esc(formats[c](v) if c in formats else v)
            if cell_cls and not missing:
                extra = cell_cls(c, v)
                if extra:
                    row["cls_" + k] = extra
        rows.append(row)
    return board(rows, cols)
