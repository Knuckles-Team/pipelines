"""Drawing-sheet style: one inline stylesheet on the shared design tokens.

Every colour, font size, spacing step and radius in this stylesheet resolves
through the published design-token package: the verified token block emitted
by :mod:`scripts.pages_tokens` supplies the variables in light and dark, and
the alias layer below maps the drawing-sheet vocabulary onto them. The
stylesheet itself holds no raw colour literal. The sheet grows with the
viewport instead of capping at a fixed width, its tables render as cards on
a phone-width screen, and its interactive targets reach the comfortable
touch size. See PIPE-PAGES-R072.2.
"""

ALIASES = (
    ":root{--paper:var(--background);--ink:var(--foreground);--rule:var(--border);"
    "--soft:var(--secondary);--muted:var(--muted-foreground);--blue:var(--status-info);"
    "--fill:var(--status-info-surface);--red:var(--destructive);--row:var(--card);"
    '--sans:"IBM Plex Sans","Inter","Segoe UI",system-ui,sans-serif;'
    '--mono:"IBM Plex Mono","JetBrains Mono",ui-monospace,"SFMono-Regular",Menlo,Consolas,monospace}'
)

FRAME = (
    "*{box-sizing:border-box}html,body{margin:0;background:var(--paper);color:var(--ink)}"
    "body{font-family:var(--sans);font-size:var(--text-ui);line-height:var(--text-ui-leading);"
    "padding:var(--space-4)}a{color:var(--blue)}"
    ".frame{position:relative;border:1px solid var(--rule);padding:var(--space-6);margin:0 auto}"
    ".zones{position:absolute;display:flex;font:var(--text-meta) var(--mono);color:var(--muted)}"
    ".zones span{flex:1;display:flex;align-items:center;justify-content:center}"
    ".zones.h{left:var(--space-6);right:var(--space-6);height:var(--space-6)}"
    ".zones.h span+span{border-left:1px solid var(--rule)}"
    ".zones.v{top:var(--space-6);bottom:var(--space-6);width:var(--space-6);flex-direction:column}"
    ".zones.v span+span{border-top:1px solid var(--rule)}"
    ".top{top:0}.bottom{bottom:0}.left{left:0}.right{right:0}"
    ".sheet{border:1px solid var(--rule);padding:var(--space-6);display:grid;"
    "grid-template-columns:repeat(12,minmax(0,1fr));"
    "gap:var(--space-6);align-items:stretch}"
)

PANEL = (
    ".panel{grid-column:span 4;border:1px solid var(--ink);min-width:0;background:var(--paper)}"
    ".w3{grid-column:span 3}.w5{grid-column:span 5}.w6{grid-column:span 6}.w7{grid-column:span 7}"
    ".w9{grid-column:span 9}.w12{grid-column:1/-1}"
    ".bar{display:flex;align-items:stretch;border-bottom:1px solid var(--ink);min-height:var(--space-8)}"
    ".tab{background:var(--ink);color:var(--paper);font:600 var(--text-ui) var(--mono);width:var(--space-8);"
    "display:flex;align-items:center;justify-content:center;flex:none}"
    ".bar h2{font:600 var(--text-title) var(--sans);margin:0;padding:var(--space-2) var(--space-3);"
    "flex:1;align-self:center}"
    ".cap{font:var(--text-meta) var(--mono);color:var(--muted);padding:0 var(--space-3);"
    "align-self:center;text-align:right}"
    ".body{padding:var(--space-3) var(--space-4)}.note{color:var(--muted);font-size:var(--text-meta);"
    "border-top:1px solid var(--soft);"
    "padding-top:var(--space-2);margin:var(--space-3) 0 0}.note p{margin:0 0 var(--space-1)}"
    ".mono,code{font-family:var(--mono);font-size:var(--text-meta)}.ok{color:var(--blue)}.no{color:var(--red)}"
    "h3{font:600 var(--text-ui) var(--sans);margin:var(--space-4) 0 var(--space-2)}"
    "h3:first-child{margin-top:0}"
)

TABLES = (
    ".scroll{max-width:100%;overflow-x:auto}table{border-collapse:collapse;width:100%}"
    "th{font:500 var(--text-meta) var(--mono);color:var(--muted);text-align:left;padding:var(--space-2);"
    "border-bottom:1px solid var(--rule);white-space:nowrap}"
    "td{padding:var(--space-2);border-bottom:1px solid var(--soft);vertical-align:top}"
    "tbody tr:nth-child(odd){background:var(--row)}td.n,th.n{text-align:right;font-family:var(--mono)}"
    ".specs small{display:block;color:var(--muted);font-size:var(--text-meta)}"
    "td.mono:first-child,.specs .mono,td:last-child .ok,td:last-child .no{white-space:nowrap}"
    "details{margin-top:var(--space-3);border-top:1px solid var(--soft);padding-top:var(--space-2)}"
    ".inventory{table-layout:fixed;min-width:42rem}.inventory th:first-child,.inventory td:first-child{width:48%}"
    ".inventory td,.specs td{overflow-wrap:anywhere}.specs{min-width:42rem}"
    ".definition{max-width:min(100%,calc(100vw - 8rem));white-space:pre-wrap;overflow-wrap:anywhere}"
    ".package-diagram{min-width:680px}.package-diagram text{font-size:var(--text-ui)}"
    "summary{cursor:pointer;font:600 var(--text-ui) var(--sans)}summary .mono{color:var(--muted);font-weight:400}"
)

TREE = (
    ".root{border:1px solid var(--blue);background:var(--fill);text-align:center;padding:var(--space-2);"
    "margin:0 auto;width:min(260px,100%)}.root b{display:block;font:600 var(--text-title) var(--sans)}"
    ".root span{color:var(--muted);font-size:var(--text-meta)}"
    ".stem{height:var(--space-3);border-left:1px solid var(--ink);margin-left:50%}"
    ".branches{position:relative;display:grid;grid-template-columns:1fr 1fr;gap:var(--space-4);padding-top:var(--space-3)}"
    '.branches:before{content:"";position:absolute;top:0;left:25%;right:25%;border-top:1px solid var(--ink)}'
    '.branches>div{position:relative}.branches>div:before{content:"";position:absolute;top:-14px;height:14px;left:50%;'
    "border-left:1px solid var(--ink)}"
    ".node{border:1px solid var(--ink);text-align:center;font-weight:600;padding:var(--space-1)}"
    ".leaves{list-style:none;margin:var(--space-2) 0 0 var(--space-2);padding:0 0 0 var(--space-3);"
    "border-left:1px solid var(--ink)}"
    ".leaves li{position:relative;padding:var(--space-1) 0 var(--space-1) var(--space-2);"
    "display:flex;justify-content:space-between;gap:var(--space-2)}"
    '.leaves li:before{content:"";position:absolute;left:-10px;top:12px;width:12px;border-top:1px solid var(--ink)}'
    ".leaves small{display:block;color:var(--muted);font-size:var(--text-meta)}"
)

LIMITS = (
    ".limit{margin:0 0 var(--space-3)}.limit .head{display:flex;justify-content:space-between;gap:var(--space-2)}"
    ".limit .head span{font:var(--text-meta) var(--mono);color:var(--blue);white-space:nowrap}"
    ".track{position:relative;height:12px;border:1px solid var(--rule);margin-top:var(--space-1)}"
    ".track i{position:absolute;left:0;top:0;bottom:0;background:var(--fill);border-right:2px solid var(--blue)}"
    ".ticks{position:relative;height:16px;font:var(--text-meta) var(--mono);color:var(--muted)}"
    ".ticks span{position:absolute;top:2px;transform:translateX(-50%)}.ticks span:first-child{transform:none}"
    ".ticks span.end{transform:translateX(-100%)}"
)

CHARTS = (
    ".charts{display:grid;grid-template-columns:1fr 1fr;gap:var(--space-1) var(--space-4)}figure{margin:0}"
    "figcaption{font:600 var(--text-meta) var(--sans);margin:var(--space-1) 0}svg{width:100%;height:auto;display:block}"
    "svg text{font:var(--text-meta) var(--mono);fill:var(--muted)}.grid{stroke:var(--soft)}.axis{stroke:var(--rule)}"
    ".scope{stroke:var(--muted);stroke-dasharray:4 3;fill:none;stroke-width:1.2}"
    ".remain{stroke:var(--blue);fill:none;stroke-width:1.6}.vbar{fill:var(--fill);stroke:var(--blue);stroke-width:1}"
)

BLOCK = (
    ".block{grid-column:span 3;border:1px solid var(--ink);display:grid;grid-template-columns:1fr 1fr}"
    ".block div{padding:var(--space-2) var(--space-3);border-top:1px solid var(--ink);min-width:0;overflow-wrap:anywhere}"
    ".block div:nth-child(even){border-left:1px solid var(--ink)}.block .title{grid-column:span 2;border-top:0}"
    ".block small{display:block;font:var(--text-meta) var(--mono);color:var(--muted)}"
    ".block .title b{font-size:var(--text-title)}"
)

# The phone contract: one column, tables become cards with their column labels
# kept as per-cell captions, fixed table widths lift so the sheet never scrolls
# sideways, and every interactive target reaches the comfortable touch size.
PHONE = (
    "@media (max-width:1100px){.sheet{grid-template-columns:repeat(6,minmax(0,1fr))}"
    ".panel,.w3,.w5,.w6,.w7,.w9,.block{grid-column:span 6}}"
    "@media (max-width:620px){body{padding:var(--space-4) var(--space-2)}.frame{padding:var(--space-3)}"
    ".zones.h{left:var(--space-3);right:var(--space-3);height:14px}"
    ".zones.v{top:var(--space-3);bottom:var(--space-3);width:14px}.zones{font-size:var(--text-meta)}"
    ".sheet{padding:var(--space-3);gap:var(--space-4)}"
    ".body{padding:var(--space-3)}"
    ".charts,.branches{grid-template-columns:1fr}"
    ".cap{display:none}"
    ".scroll{overflow-x:visible}.scroll:has(.package-diagram){overflow-x:auto}"
    ".inventory,.specs,.legend{min-width:0}"
    ".scroll table{display:block}"
    ".scroll thead{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip-path:inset(50%)}"
    ".scroll tbody tr{display:block;border:1px solid var(--rule);border-radius:var(--radius-control);"
    "background:var(--paper);padding:var(--space-2) var(--space-3);margin:0 0 var(--space-3)}"
    ".scroll tbody td{display:flex;flex-wrap:wrap;align-items:baseline;gap:var(--space-1) var(--space-3);"
    "border-bottom:0;padding:var(--space-1) 0;text-align:left;white-space:normal}"
    ".scroll tbody td::before{content:attr(data-col);flex:none;font:500 var(--text-meta) var(--mono);"
    "color:var(--muted)}"
    ".scroll tbody td.n{text-align:left}"
    ".scroll tbody td a,.scroll tbody td .ok,.scroll tbody td .no{display:inline-flex;align-items:center;"
    "min-height:var(--target-comfortable)}"
    "nav.site a,nav.site summary,summary{display:flex;align-items:center;"
    "min-height:var(--target-comfortable);min-width:var(--target-comfortable)}"
    "nav.site ul{position:static;margin:0;padding:0;border:0;background:none}"
    "}"
)

NAV = (
    ".skip{position:absolute;left:-999px}.skip:focus{left:var(--space-4);top:var(--space-2);"
    "background:var(--paper);padding:var(--space-1) var(--space-2);z-index:3}"
    "nav.site{display:flex;flex-wrap:wrap;gap:var(--space-4);align-items:center;margin:0 auto var(--space-3);"
    "padding:var(--space-2) var(--space-6);border:1px solid var(--rule);font-family:var(--sans);"
    "font-size:var(--text-ui)}nav.site .brand{font-weight:600}"
    "nav.site [aria-current=page]{color:var(--ink);font-weight:600;text-decoration:none}"
    "nav.site details{margin:0;border:0;padding:0;position:relative}nav.site ul{position:absolute;z-index:2;"
    "list-style:none;margin:var(--space-1) 0 0;padding:var(--space-2) var(--space-3);background:var(--paper);"
    "border:1px solid var(--rule)}"
    "nav.site li{padding:var(--space-1) 0}nav.site [aria-current=true]{font-weight:600;color:var(--ink)}"
)

STYLE = "<style>" + ALIASES + NAV + FRAME + PANEL + TABLES + TREE + LIMITS + CHARTS + BLOCK + PHONE + "</style>"


def zones():
    """Drawing-sheet zone markers: columns 1-8 on top and bottom, rows A-D on the sides."""
    columns = "".join(f"<span>{index}</span>" for index in range(1, 9))
    rows = "".join(f"<span>{letter}</span>" for letter in "ABCD")
    return "".join(
        f'<div class="zones {axis} {side}" aria-hidden="true">{cells}</div>'
        for axis, side, cells in [
            ("h", "top", columns),
            ("h", "bottom", columns),
            ("v", "left", rows),
            ("v", "right", rows),
        ]
    )


def panel(letter, title, *, caption, body, width=""):
    """One lettered sheet panel. The caller escapes every argument."""
    return (
        f'<section class="panel {width}" aria-labelledby="panel-{letter}"><div class="bar">'
        f'<span class="tab">{letter}</span><h2 id="panel-{letter}">{title}</h2>'
        f'<span class="cap">{caption}</span></div><div class="body">{body}</div></section>'
    )


def mark(positive, word):
    """A glyph plus a word, so the meaning never depends on colour alone."""
    glyph, css = ("&#10003;", "ok") if positive else ("&#10005;", "no")
    return f'<span class="{css}">{glyph} {word}</span>'
