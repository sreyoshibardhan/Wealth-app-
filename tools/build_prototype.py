#!/usr/bin/env python3
"""
Build the static prototype from the Claude Design canvas export.

Usage:
    python3 tools/build_prototype.py <design project folder> <output folder> [--thumbs]

<design project folder> holds canvas.json and the *.dc.html screens (the `project/` folder of the
canvas). The output is plain HTML/CSS/JS that any static host (Vercel, Netlify, GitHub Pages) serves
as is. The "Phase 1" page and the theme explorations are built; parked copies and the v0 page are left out.
With --thumbs, screenshots for the index are taken with Playwright (pip install playwright).
"""
import shutil
import html
import json
import os
import re
import sys

PAGE = "phase1"
PAGES = ["phase1", "themes"]
SKIP_SECTION = re.compile(r"^Old copies", re.I)
LOGO_BLOB = "/_blob/5078078093a2a1d993555357c0f048c8"
LOGO_PATH = "assets/pocketful-logo.png"
FONT_LINK = re.compile(r'<link[^>]+fonts\.googleapis\.com[^>]*>\s*', re.I)

ARROW_L = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 18l-6-6 6-6"></path></svg>'
ARROW_R = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18l6-6-6-6"></path></svg>'
GRID = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5"></rect><rect x="14" y="3" width="7" height="7" rx="1.5"></rect><rect x="3" y="14" width="7" height="7" rx="1.5"></rect><rect x="14" y="14" width="7" height="7" rx="1.5"></rect></svg>'


def split_title(title):
    m = re.match(r"^([A-Z]*\d+)\s+(.*)$", title)
    return (m.group(1), m.group(2)) if m else ("", title)


# "All screens" sits beside the theme button in the app header (same look as that button).
PALETTE = re.compile(r'(<a href="ThemePicker\.dc\.html" aria-label="Change theme" style="([^"]*)">.*?</a>)', re.S)
SCREENS_BTN = ('<a href="index.html" aria-label="All screens" title="All screens" style="{style}">'
               '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#4F4C4D" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
               '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"></rect><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"></rect>'
               '<rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"></rect><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"></rect></svg></a>')

# The bottom tab bar (Portfolio, Explore, Inbox) stays on screen for every in-app page.
# Same inline styles as the screens' own bar, so the app themes restyle it too.
CONCEPT_SECTION = re.compile(r"^[ABC] · ")
NO_TABS = {"RMPlanReview.dc.html", "RMLeads.dc.html"}  # the RM's own app, not the client's
# sign-up, linking and the plan questionnaire are step-by-step flows: no tab bar, so nothing covers their buttons
FLOW_SECTION = re.compile(r"^([123] · |Existing Pocketful user)")
FLOW_SCREENS = {f + ".dc.html" for f in ("PersonaIntro", "PersonaGoals", "PersonaSituation", "PersonaRisk", "PersonaResult", "PlanAmounts",
                                         "GoalApprove", "PlanApproval", "PlanApproved", "BeforeStart", "GoalStatus", "PlanSent")}
EXPLORE_TAB = {"Explore", "MFStartEmpty", "ExploreStart", "ExploreMF", "ExploreMFNew", "MFSearch", "MFCollection", "MFHoldings", "MFWatchlist", "Deal", "MFDiscover", "MFBuyFund", "MFOrder", "MFPay", "MFOrderDone", "PMSDetail",
               "PMSOnboard", "AIFDetail", "AIFCommit", "CompareMF", "RiskMismatch"}
INBOX_TAB = {"Inbox", "Reco", "Executed"}
NO_ACTIVE_TAB = {"Me", "ThemePicker", "ThemeHome"}
TAB_ICONS = {
    "Portfolio": '<path d="M21 12a9 9 0 1 1-9-9v9z"></path><path d="M14 3.3A9 9 0 0 1 20.7 10H14z"></path>',
    "Explore": '<circle cx="12" cy="12" r="9"></circle><path d="M15.5 8.5l-2 5-5 2 2-5z"></path>',
    "Inbox": '<path d="M4 13l3-8h10l3 8v6H4zM4 13h5l1 2h4l1-2h5"></path>',
}


def tab_for(file):
    name = file[:-8]
    if name in NO_ACTIVE_TAB:
        return ""
    if name in EXPLORE_TAB:
        return "Explore"
    if name in INBOX_TAB:
        return "Inbox"
    return "Portfolio"


def tab_bar(active):
    items = []
    for label, href in (("Portfolio", "Home.dc.html"), ("Explore", "Explore.dc.html"), ("Inbox", "Inbox.dc.html")):
        on = label == active
        style = ("background: #EDEDED; border-radius: 100px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; text-decoration: none; color: #6E52FA; font-size: 10px; font-weight: 600"
                 if on else "display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; text-decoration: none; color: #757373; font-size: 10px; font-weight: 500")
        items.append(f'<a href="{href}"{" aria-current=\"page\"" if on else ""} style="{style}">'
                     f'<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="flex: none">{TAB_ICONS[label]}</svg>{label}</a>')
    return ('<nav class="proto-tabs" aria-label="Main" style="height: 62px; box-sizing: border-box; padding: 8px; background: rgba(244, 244, 244, 0.94); border: 1px solid #FFFFFF; border-radius: 100px; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 4px">'
            + "".join(items) + "</nav>")


def sections(canvas):
    """Sections in canvas order, Phase 1 first, then theme explorations: [{title, sub, notes, screens:[file…]}]."""
    out = []
    for page in PAGES:
        out += page_sections(canvas, page)
    return out


def page_sections(canvas, page):
    notes = canvas["notes"]
    boards = canvas["boards"]
    titles = sorted(
        (n["y"], n["x"], n["text"]) for n in notes.values()
        if n.get("page") == page and n.get("kind") == "title1"
    )
    rows = sorted({t[0] for t in titles})
    out = []
    for i, ry in enumerate(rows):
        next_y = rows[i + 1] if i + 1 < len(rows) else float("inf")
        row_titles = sorted((t for t in titles if t[0] == ry), key=lambda t: t[1])
        for j, (ty, tx, text) in enumerate(row_titles):
            next_x = row_titles[j + 1][1] if j + 1 < len(row_titles) else float("inf")
            inside = lambda x, y: ry < y < next_y and tx <= x < next_x
            screens = sorted(
                (b["y"], b["x"], f) for f, b in boards.items()
                if b.get("page") == page and inside(b["x"], b["y"])
            )
            sticky = [
                n["text"] for _, n in sorted(notes.items(), key=lambda kv: (kv[1]["y"], kv[1]["x"]))
                if n.get("page") == page and n.get("kind") != "title1" and inside(n["x"], n["y"] + 1)
            ]
            out.append({"title": text, "notes": sticky, "screens": [s[2] for s in screens]})
    return [s for s in out if s["screens"] and not SKIP_SECTION.match(s["title"])]


def parse_screen(src):
    title = re.search(r"<title>(.*?)</title>", src, re.S).group(1).strip()
    xdc = re.search(r"<x-dc>(.*)</x-dc>", src, re.S).group(1)
    helmet_m = re.search(r"<helmet>(.*?)</helmet>", xdc, re.S)
    helmet = helmet_m.group(1) if helmet_m else ""
    body = xdc.replace(helmet_m.group(0), "", 1) if helmet_m else xdc
    script_m = re.search(r"<script type=\"text/x-dc\" data-dc-script data-props='(.*?)'>(.*?)</script>", src, re.S)
    meta = json.loads(html.unescape(script_m.group(1))) if script_m else {}
    code = script_m.group(2) if script_m else "class Component extends DCLogic {}"
    props = {k: v["default"] for k, v in meta.items() if not k.startswith("$") and isinstance(v, dict) and "default" in v}
    preview = meta.get("$preview", {})
    return {
        "title": title,
        "helmet": FONT_LINK.sub("", helmet).strip(),
        "body": body.strip(),
        "code": code.strip(),
        "props": props,
        "width": int(preview.get("width", 390)),
    }


def screen_page(file, scr, board_title, prev_file, next_file, prev_title, next_title, tabs=None):
    code, name = split_title(board_title)
    body = scr["body"].replace(LOGO_BLOB, LOGO_PATH)
    body = PALETTE.sub(lambda m: m.group(1) + " " + SCREENS_BTN.format(style=m.group(2)), body)
    js = scr["code"].replace(LOGO_BLOB, LOGO_PATH)
    if "</script" in js.lower() or "</template" in body.lower():
        raise SystemExit(f"{file}: cannot embed safely")
    props = json.dumps(scr["props"], ensure_ascii=False).replace("</", "<\\/")
    has_tabs = tabs is not None
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(name)} · Pocketful Wealth prototype</title>
<link rel="icon" href="{LOGO_PATH}">
<link rel="stylesheet" href="css/fonts.css">
{scr["helmet"]}
<link rel="stylesheet" href="css/themes.css">
<script src="js/theme.js"></script>
<link rel="stylesheet" href="css/prototype.css">
</head>
<body class="proto{' has-tabs' if has_tabs else ''}">
<main class="proto-stage">
  <div id="screen-root" class="proto-screen" data-width="{scr["width"]}" style="width: {scr["width"]}px"></div>
</main>
{tab_bar(tabs) if has_tabs else ''}
<template id="screen-template">
{body}
</template>
<script src="js/screen-runtime.js"></script>
<script>
(function () {{
{js}
DCScreen.mount(Component, {props});
}})();
</script>
</body>
</html>
"""


def index_page(secs, boards, thumbs, first):
    total = sum(len(s["screens"]) for s in secs)
    toc, parts = [], []
    for n, s in enumerate(secs, 1):
        sid = f"s{n}"
        m = re.match(r"^(\d+[a-z]?)\s*·\s*(.*)$", s["title"])
        kicker, heading = (f"Section {m.group(1)}", m.group(2)) if m else ("", s["title"])
        toc.append(f'<a href="#{sid}">{html.escape(s["title"])}</a>')
        cards = []
        for f in s["screens"]:
            code, name = split_title(boards[f]["title"])
            thumb = (f'<img src="assets/thumbs/{f[:-8]}.jpg" alt="" loading="lazy" width="390" height="600">'
                     if f in thumbs else "")
            cards.append(
                f'<a class="ix-card" href="{f}"><div class="ix-thumb">{thumb}</div>'
                f'<div><div class="ix-code">{html.escape(code)}</div><div class="ix-name">{html.escape(name)}</div></div></a>'
            )
        notes = "".join(f'<p class="ix-note">{html.escape(t)}</p>' for t in s["notes"])
        parts.append(
            f'<section class="ix-section" id="{sid}">'
            + (f"<h2>{html.escape(kicker)}</h2>" if kicker else "")
            + f"<h3>{html.escape(heading)}</h3>{notes}"
            f'<div class="ix-grid">{"".join(cards)}</div></section>'
        )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pocketful Wealth · client app prototype</title>
<meta name="robots" content="noindex">
<link rel="icon" href="{LOGO_PATH}">
<link rel="stylesheet" href="css/fonts.css">
<link rel="stylesheet" href="css/prototype.css">
</head>
<body class="proto">
<main class="ix">
  <header class="ix-head">
    <img src="{LOGO_PATH}" alt="">
    <div class="ix-brand">Pocketful Wealth<small>Client mobile app · Phase 1 design</small></div>
  </header>
  <h1>Clickable prototype of the client app</h1>
  <p class="ix-lede">Every screen from the Phase 1 design canvas, linked the way the flow works: sign-up, account linking, the first visit and a mutual fund plan drafted by AI and approved by the RM (with the RM for PMS and AIF), the portfolio tabs, goals and portfolio health, buying and selling mutual funds, PMS and AIF, and four app themes. These are designed screens with sample data. Nothing here is live.</p>
  <div class="ix-actions">
    <a class="ix-btn" href="{first}?stage=reset">Start from the welcome screen {ARROW_R}</a>
    <a class="ix-btn alt" href="HomeStart.dc.html?stage=new">Skip to the first visit</a>
    <a class="ix-btn alt" href="Home.dc.html?stage=started">See a client with a plan</a>
  </div>
  <div class="ix-meta">{total} screens in {len(secs)} sections. The prototype remembers where you are in the journey on this device, so Portfolio and Goals open the right screen for that moment. Start from the welcome screen to begin again.</div>
  <nav class="ix-toc" aria-label="Sections">{"".join(toc)}</nav>
  {"".join(parts)}
  <footer class="ix-foot">Built from the "Wealth App — Client Mobile Flow" design canvas. Screens use sample figures; fees, tax lines, product names, investor-profile questions and scoring are placeholders for compliance to confirm. Tap inside a screen to follow the flow. The tab bar at the bottom goes to Portfolio, Explore and Inbox, back buttons return to the screen you came from, and the grid button beside the theme button on Home brings you back to this list.</footer>
</main>
</body>
</html>
"""


def take_thumbs(out_dir, files):
    from playwright.sync_api import sync_playwright
    os.makedirs(os.path.join(out_dir, "assets", "thumbs"), exist_ok=True)
    done = set()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 600}, device_scale_factor=1)
        for f in files:
            page.goto("file://" + os.path.join(out_dir, f))
            page.wait_for_function("document.fonts.status === 'loaded'")
            page.wait_for_timeout(150)
            el = page.locator("#screen-root")
            box = el.bounding_box()
            page.screenshot(path=os.path.join(out_dir, "assets", "thumbs", f[:-8] + ".jpg"), type="jpeg", quality=72,
                            clip={"x": box["x"], "y": box["y"], "width": 390, "height": 600})
            done.add(f)
        browser.close()
    return done


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    src_dir, out_dir = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    canvas = json.load(open(os.path.join(src_dir, "canvas.json"), encoding="utf-8"))
    boards = canvas["boards"]
    secs = sections(canvas)
    order = [f for s in secs for f in s["screens"]]
    # every screen of the app gets the tab bar, except step-by-step flows; the theme concept boards keep their own bars
    tabbed = {f for s in secs if not CONCEPT_SECTION.match(str(s.get("title", ""))) and not FLOW_SECTION.match(str(s.get("title", ""))) for f in s["screens"]} - NO_TABS - FLOW_SCREENS
    # app themes: one stylesheet and one small script, shared by every screen
    for name, dest in (("theme.css", "css/themes.css"), ("theme.js", "js/theme.js")):
        if os.path.exists(os.path.join(src_dir, name)):
            shutil.copyfile(os.path.join(src_dir, name), os.path.join(out_dir, dest))
    for i, f in enumerate(order):
        scr = parse_screen(open(os.path.join(src_dir, f), encoding="utf-8").read())
        prev_f = order[i - 1] if i > 0 else None
        next_f = order[i + 1] if i + 1 < len(order) else None
        page = screen_page(
            f, scr, boards[f]["title"], prev_f, next_f,
            boards[prev_f]["title"] if prev_f else "", boards[next_f]["title"] if next_f else "",
            tabs=tab_for(f) if f in tabbed else None,
        )
        with open(os.path.join(out_dir, f), "w", encoding="utf-8") as fh:
            fh.write(page)
    thumbs = set()
    if "--thumbs" in sys.argv:
        thumbs = take_thumbs(out_dir, order)
    else:
        tdir = os.path.join(out_dir, "assets", "thumbs")
        thumbs = {f for f in order if os.path.exists(os.path.join(tdir, f[:-8] + ".jpg"))}
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(index_page(secs, boards, thumbs, order[0]))
    print(f"built {len(order)} screens in {len(secs)} sections, {len(thumbs)} thumbnails")


if __name__ == "__main__":
    main()
