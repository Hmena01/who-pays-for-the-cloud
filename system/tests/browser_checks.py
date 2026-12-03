"""Open the dashboard in a real browser, check what is drawn, and save the evidence images.

    python system/tests/browser_checks.py --evidence evidence

The script starts the dashboard on a free port. It measures rendered marks, exercises the
interactions, and writes each chart as rendered, in grayscale, and under three color-vision
simulations.
"""

import argparse
import json
import platform
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

SYSTEM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SYSTEM))
import figures as F  # noqa: E402
import theme as T  # noqa: E402
from records import load_data  # noqa: E402

DATA = load_data()
CHARTS = {  # evidence name: (address fragment, index of the chart on that page)
    "regional-steps": ("view=comparison&zone=DOM", 0),
    "demand-and-price": ("view=comparison&zone=DOM", 1),
    "auction-gap": ("view=auctions&area=COMED&year=2028/29", 0),
    "zone-map": ("view=map&zone=PSEG", 0),
    "bills-two-years": ("view=bills&zone=PSEG", 0),
}
VIEW_NAMES = {"comparison": "Overview", "auctions": "Auctions", "map": "Zone map", "bills": "Household bills", "evidence": "Data table"}
results = []


def check(name, passed, detail=""):
    results.append({"check": name, "passed": bool(passed), "detail": str(detail)})
    print(("pass  " if passed else "FAIL  ") + name + (f"  ({detail})" if detail else ""), flush=True)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def to_linear(img):
    a = np.asarray(img.convert("RGB"), dtype=np.float64) / 255
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def to_image(linear):
    a = np.clip(linear, 0, 1)
    a = np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)
    return Image.fromarray((a * 255 + 0.5).astype(np.uint8))


def grayscale(img):
    """Luminance computed in linear light, as a print or a grayscale display shows it."""
    y = to_linear(img) @ np.array([0.2126, 0.7152, 0.0722])
    return to_image(np.repeat(y[..., None], 3, axis=2))


def simulate(img, kind):
    return to_image(to_linear(img) @ np.array(T.CVD[kind]).T)


def sheet(img, out):
    """One image with five versions of a chart, each labeled."""
    versions = [("As rendered", img), ("Grayscale", grayscale(img))] + [(k.capitalize(), simulate(img, k)) for k in T.CVD]
    scale = 620 / img.width
    thumbs = [(label, v.resize((620, round(img.height * scale)), Image.LANCZOS)) for label, v in versions]
    pad, head = 24, 34
    cols = 2
    rows = -(-len(thumbs) // cols)
    h = thumbs[0][1].height
    canvas = Image.new("RGB", (cols * 620 + (cols + 1) * pad, rows * (h + head) + (rows + 1) * pad), "#ffffff")
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    for i, (label, thumb) in enumerate(thumbs):
        x = pad + (i % cols) * (620 + pad)
        y = pad + (i // cols) * (h + head + pad)
        draw.text((x, y), label, fill="#15191f", font=font)
        canvas.paste(thumb, (x, y + head))
    canvas.save(out)


def count(img, color, tolerance=2):
    rgb = np.array([int(color[i : i + 2], 16) for i in (1, 3, 5)])
    a = np.asarray(img.convert("RGB"), dtype=np.int32)
    return int((np.abs(a - rgb).max(axis=2) <= tolerance).sum())


def gray_of(img, color):
    rgb = np.array([int(color[i : i + 2], 16) for i in (1, 3, 5)])
    a = np.asarray(img.convert("RGB"), dtype=np.int32)
    mask = np.abs(a - rgb).max(axis=2) <= 2
    return float(np.asarray(grayscale(img).convert("L"))[mask].mean())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=Path("evidence"))
    parser.add_argument("--executable", help="Path to a Chromium or Chrome binary. Default: the browser that Playwright installed.")
    args = parser.parse_args()
    out = args.evidence
    for sub in ("", "grayscale", "color-vision", "views"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    port = free_port()
    base = f"http://127.0.0.1:{port}/"
    server = subprocess.Popen([sys.executable, str(SYSTEM / "dashboard.py"), "--port", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(80):
            try:
                urlopen(base, timeout=1).read()
                break
            except OSError:
                time.sleep(0.25)
        with sync_playwright() as p:
            launch = {"args": ["--no-sandbox"]}
            if args.executable:
                launch["executable_path"] = args.executable
            browser = p.chromium.launch(**launch)
            page = browser.new_page(viewport={"width": 1536, "height": 864}, device_scale_factor=2, accept_downloads=True)
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))

            def show(fragment, charts=1):
                page.goto("about:blank")
                page.goto(base + "#" + fragment)
                page.wait_for_function("n => document.querySelectorAll('#main .js-plotly-plot .main-svg').length >= n", arg=charts)
                page.wait_for_timeout(700)

            # ---- every chart: evidence images and alt text
            for name, (fragment, index) in CHARTS.items():
                show(fragment, index + 1)
                figure = page.locator("#main figure.chart").nth(index)
                figure.scroll_into_view_if_needed()
                path = out / f"{name}.png"
                figure.screenshot(path=str(path))
                img = Image.open(path)
                grayscale(img).save(out / "grayscale" / f"{name}.png")
                sheet(img, out / "color-vision" / f"{name}.png")
                alt = figure.locator("figcaption").inner_text()
                check(f"{name}: text alternative is present", len(alt) > 40, f"{len(alt)} characters")
            for view in ("comparison", "auctions", "map", "bills", "evidence"):
                show(f"view={view}&zone=PSEG", 0 if view == "evidence" else 1)
                page.screenshot(path=str(out / "views" / f"{view}.png"))
                tall = page.evaluate("document.documentElement.scrollHeight")
                check(f"{VIEW_NAMES[view]}: the view fits one 1536 by 864 screen without scrolling", tall <= 864, f"page height {tall} px")

            # ---- circle area on screen
            show("view=map&zone=DOM")
            widths = page.evaluate("""() => { const g = document.querySelectorAll('#main .js-plotly-plot')[0];
                const i = g.data.findIndex(d => d.name === 'peak change');
                return [...g.querySelectorAll('.scatterlayer .trace')[i].querySelectorAll('path.point')].map(p => p.getBoundingClientRect().width); }""")
            measured = [z for z in DATA["zones"].values() if z["growth"] is not None]
            expected = [F.bubble_diameter_px(z["growth"], DATA) for z in measured]
            worst = max(abs(a - b) for a, b in zip(sorted(widths), sorted(expected)))
            check("map: each circle is drawn at its computed diameter", len(widths) == len(expected) and worst <= 1.0, f"largest difference {worst:.2f} px")
            big, second = sorted(widths)[-1], sorted(widths)[-2]
            mw = sorted(abs(z["growth"]) for z in measured)
            check("map: drawn circle areas keep the megawatt ratio", abs((second / big) ** 2 - mw[-2] / mw[-1]) < 0.03, f"area ratio {(second / big) ** 2:.3f}, megawatt ratio {mw[-2] / mw[-1]:.3f}")

            # ---- rendered colors are the tested palette
            img = Image.open(out / "zone-map.png")
            found = {name: count(img, getattr(T, name)) for name in ("INCREASE", "DECREASE", "DEMAND")}
            check("map: drawn colors equal the tested palette", all(v > 200 for v in found.values()), found)
            gap = abs(gray_of(img, T.INCREASE) - gray_of(img, T.DECREASE))
            check("map: increase and decrease tags differ in grayscale", gap >= 30, f"{gap:.0f} of 255 gray levels")
            bills = Image.open(out / "bills-two-years.png")
            gap = abs(gray_of(bills, T.INCREASE) - gray_of(bills, T.DECREASE))
            check("bills: increase and decrease bars differ in grayscale", gap >= 30, f"{gap:.0f} of 255 gray levels")
            show("view=auctions&area=COMED&year=2028/29")
            shapes = page.evaluate("""() => { const g = document.querySelectorAll('#main .js-plotly-plot')[0];
                const d = name => { const i = g.data.findIndex(t => t.name === name);
                    return [...g.querySelectorAll('.scatterlayer .trace')[i].querySelectorAll('path.point')].map(p => [p.getAttribute('d').includes('A') ? 'circle' : 'diamond', getComputedStyle(p).fill === 'none' ? 'open' : 'filled']); };
                return {actual: d('actual'), simulated: d('simulation')}; }""")
            check("auctions: actual prices are filled circles", len(shapes["actual"]) == 4 and all(s == ["circle", "filled"] for s in shapes["actual"]), shapes["actual"])
            check("auctions: simulated prices are open diamonds", len(shapes["simulated"]) == 3 and all(s == ["diamond", "open"] for s in shapes["simulated"]), shapes["simulated"])
            check("auctions: ComEd 2028/29 difference is shown", "+$451.69" in page.locator(".side").inner_text())
            page.get_by_role("button", name="Dominion").click()
            page.get_by_role("button", name="2027/28").click()
            page.wait_for_function("() => location.hash.includes('area=DOM') && location.hash.includes('2027') && document.querySelector('.side h3').textContent.includes('Dominion, 2027/28')", timeout=5000)
            check("auctions: the price area and year buttons update the chart and the side panel", "+$209.39" in page.locator(".side").inner_text(), page.locator("#main h2").inner_text())

            # ---- interaction
            show("view=map&zone=DOM")
            spot = page.evaluate("""() => { const g = document.querySelectorAll('#main .js-plotly-plot')[0]; const t = g.data.find(d => d.name === 'zones');
                const i = t.customdata.findIndex(c => c[0] === 'AEP'); const L = g._fullLayout; const r = g.getBoundingClientRect();
                return [r.left + L.xaxis._offset + L.xaxis.l2p(t.x[i]), r.top + L.yaxis._offset + L.yaxis.l2p(t.y[i])]; }""")
            page.mouse.move(spot[0] - 80, spot[1] - 80)
            page.mouse.move(spot[0], spot[1], steps=8)
            page.wait_for_timeout(600)
            ring = page.evaluate("(() => { const g = document.querySelector('#main .js-plotly-plot'); const h = g.data.find(d => d.name === 'hover'); const z = g.data.find(d => d.name === 'zones'); const i = z.customdata.findIndex(c => c[0] === 'AEP'); return h.x[0] === z.x[i] && h.y[0] === z.y[i]; })()")
            check("map: a ring marks the zone under the pointer", ring)
            tip = page.evaluate("[...document.querySelectorAll('#main .js-plotly-plot')[0].querySelectorAll('.hoverlayer text tspan')].map(t => t.textContent).join(' | ')")
            check("map: the tooltip names the zone, its values and its city", "American Electric Power" in tip and "+887" in tip and "Columbus" in tip, tip)
            cursor = page.evaluate("getComputedStyle(document.querySelector('#main .js-plotly-plot .nsewdrag')).cursor")
            check("map: the pointer changes over a selectable mark", cursor == "pointer", cursor)
            page.mouse.click(*spot)
            page.wait_for_function("() => location.hash.includes('zone=AEP') && document.querySelector('.side h3').textContent.includes('American')", timeout=5000)
            check("map: selecting a mark selects its zone in every view", "American Electric Power" in page.locator(".side h3").inner_text(), page.url.split("#")[1])
            page.locator("nav.views button", has_text="Household bills").focus()
            page.keyboard.press("Enter")
            page.wait_for_function("() => location.hash.includes('view=bills')", timeout=5000)
            check("keyboard: Enter on a view name opens that view and keeps the zone", "zone=AEP" in page.url)
            page.go_back()
            page.wait_for_function("() => location.hash.includes('view=map')", timeout=5000)
            page.wait_for_timeout(500)
            check("browser Back returns to the earlier view", page.locator("nav.views button[aria-current=page]").inner_text() == "Zone map")
            show("view=bills&zone=DOM")
            check("bills: with no utility selected, the side panel summarizes all four", "All four utilities" in page.locator(".side").inner_text())
            show("view=nonsense&zone=XYZ&year=1999", 1)
            check("an invalid address falls back to the default view", page.locator("nav.views button[aria-current=page]").inner_text() == "Overview")
            show("view=evidence&zone=PSEG&sheet=bills2025", 0)
            page.wait_for_selector("table.plain")
            with page.expect_download() as got:
                page.get_by_role("button", name="Download full CSV").click()
            saved = Path(got.value.path()).read_bytes()
            check("data table: the download equals the source CSV", saved == (SYSTEM / "data" / "bill_history.csv").read_bytes(), got.value.suggested_filename)
            check("no browser errors", not errors, errors[:3])
            version = browser.version
            browser.close()
    finally:
        server.terminate()
    report = {"browser": f"Chromium {version}", "system": platform.platform(), "python": platform.python_version(), "viewport": "1536 x 864 at 2x",
              "passed": sum(r["passed"] for r in results), "total": len(results), "checks": results}
    (out / "browser-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['passed']} of {report['total']} checks passed. Evidence written to {out}/")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
