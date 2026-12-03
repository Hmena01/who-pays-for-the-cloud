"""Who pays for the cloud? An interactive Dash and Plotly dashboard of PJM capacity prices,
data-center demand and household bills.

Run:  python system/dashboard.py        then open http://127.0.0.1:8050
"""

import argparse
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode

from dash import ALL, Dash, Input, Output, State, ctx, dcc, html, no_update

sys.path.insert(0, str(Path(__file__).resolve().parent))

import figures as F  # noqa: E402
from records import load_data  # noqa: E402

DATA = load_data()
ZONES = DATA["zones"]
YEARS = DATA["years"]
VIEWS = {"comparison": "Overview", "auctions": "Auctions", "map": "Zone map", "bills": "Household bills", "evidence": "Data table"}
SHEETS = {"coverage": "Zone coverage", "prices": "Auction prices", "history": "July readings", "bills": "Bills, June 2026", "bills2025": "Bills, June 2025",
          "regional": "Regional prices", "sources": "Sources"}
FILES = {"coverage": "zone_map", "prices": "auction_prices", "history": "july_peaks", "bills": "bill_examples", "bills2025": "bill_history",
         "regional": "regional_prices", "sources": "sources"}
DEFAULT = {"view": "comparison", "zone": "PSEG", "year": "2028/29", "area": "COMED", "sheet": "coverage"}
GRAPH_CONFIG = {"displayModeBar": False, "responsive": True, "scrollZoom": False, "doubleClick": False}

usd, signed = F.usd, F.signed


def clean(state):
    """Keep only valid values, so a hand-edited address cannot break the page."""
    out = dict(DEFAULT)
    if state.get("view") in VIEWS:
        out["view"] = state["view"]
    if state.get("zone") in ZONES:
        out["zone"] = state["zone"]
    if state.get("year") in YEARS:
        out["year"] = state["year"]
    if state.get("sheet") in SHEETS:
        out["sheet"] = state["sheet"]
    if state.get("area") in F.AREAS:
        out["area"] = state["area"]
    return out


def from_hash(text):
    return clean({k: v[0] for k, v in parse_qs((text or "").lstrip("#")).items()})


def to_hash(state):
    return "#" + urlencode(state)


# ------------------------------------------------------------------ building blocks
def chart(fig, key=None, cls="chart"):
    """A figure with its text alternative. A figure without a fixed height fills the height that the stylesheet gives its panel."""
    graph = dcc.Graph(figure=fig, config=GRAPH_CONFIG, clear_on_unhover=True, **({"id": {"t": "pick", "k": key}} if key else {}))
    return html.Figure(className=cls + (" fill" if fig.layout.height is None else ""), children=[graph, html.Figcaption(fig.layout.meta["alt"], className="sr-only")])


def go_button(label, patch, cls="go", pressed=None):
    props = {"aria-pressed": str(pressed).lower()} if pressed is not None else {}
    return html.Button(label, id={"t": "go", "k": urlencode(patch)}, className=cls, n_clicks=0, **props)


def sources(*ids_and_labels):
    links = [html.A(label, href=DATA["sources"][sid]["url"], target="_blank", rel="noopener") for sid, label in ids_and_labels]
    return html.P(className="sources", children=["Sources:"] + links)


def panel(title, caption, body, source_line=None):
    return html.Section(className="panel", children=[html.H2(title), html.P(caption, className="caption"), body] + ([source_line] if source_line else []))


def stat(label, value, note, direction=None):
    size = " range" if len(value) > 12 else ""  # a range of two values uses smaller type so that it stays on one line
    return html.Div(className="stat", children=[html.H4(label), html.P(value, className="value" + size + (f" {direction}" if direction else "")), html.P(note, className="note")])


def table(headers, rows, numeric=(), active=None):
    head = html.Thead(html.Tr([html.Th(h, scope="col", className="n" if i in numeric else "") for i, h in enumerate(headers)]))
    body = html.Tbody([html.Tr(className="on" if active is not None and i == active else "",
                               children=[html.Td(c, className="n" if j in numeric else "") for j, c in enumerate(r)]) for i, r in enumerate(rows)])
    return html.Div(className="tablewrap", children=html.Table(className="plain", children=[head, body]))


def regional(year, kind="actual"):
    return next(z["prices"][year][kind]["value"] for z in ZONES.values() if z["prices"][year].get(kind, {}).get("area") == "RTO")


# ------------------------------------------------------------------ views
def overview(s):
    before, after = F.OPENING
    reg = [float(r["price_usd_per_ucap_mw_day"]) for r in DATA["regional"]]
    return html.Div(className="split", key="comparison", children=[
        panel(f"The regional price rose from {usd(reg[0])} to {usd(reg[1])} in one auction",
              "Regional capacity price in dollars per megawatt-day, by delivery year. A capacity auction sets the price for keeping power available.",
              chart(F.regional_steps(DATA)),
              sources(("auction24", "PJM 2024/25 auction results"), ("auction25", "PJM 2025/26 auction report"))),
        panel("The zone that added the most data-center load saw its price fall",
              "July data-center peak change, 2024 to 2025, beside capacity price change, 2025/26 to 2026/27, for the four zones where PJM reports both July readings.",
              chart(F.demand_and_price(DATA)),
              sources(("peaks", "PJM July peak workbook"), ("auction25", "PJM 2025/26 auction report"), ("auction26", "PJM 2026/27 auction report"))),
    ])


def auctions(s):
    area, year = s["area"], s["year"]
    name = F.AREAS[area]
    prices = F.area_prices(DATA, area)
    actual, sim = prices[year]["actual"], prices[year].get("scenario")
    side = [html.H3(f"{name}, {year}")]
    if sim is None:
        title = f"{name}: PJM published no simulation for {year}"
        side.append(stat("Auction price", usd(actual), "Per megawatt-day. The 2025/26 report has no rerun without the cap or floor."))
    else:
        gap = sim - actual
        title = f"{name}: the simulated {year} price is {usd(gap)} above the auction price"
        side.append(stat("Simulated price minus auction price", signed(gap, True), f"{usd(sim)} simulated, {usd(actual)} at auction, per megawatt-day.", "up"))
        if area != "RTO":
            reg_sim = F.area_prices(DATA, "RTO")[year]["scenario"]
            if abs(sim - reg_sim) > 0.005:
                side.append(stat("Local premium in the simulation", signed(sim - reg_sim, True), f"{usd(sim)} here against {usd(reg_sim)} for the region.", "up"))
    side.append(html.P("Eighteen of the 21 zones clear at the regional price in every auction. Dominion, BGE and ComEd are the three that differ in at least one case." if area == "RTO"
                       else f"{name} differs from the regional price in at least one case. The other 18 zones clear at the regional price.", className="note"))
    pickers = html.Div(className="pickers", children=[
        html.Div([html.Span("Price area", className="pick-label")] + [go_button(label, {"area": key}, pressed=key == area) for key, label in F.AREAS.items()]),
        html.Div([html.Span("Delivery year", className="pick-label")] + [go_button(y, {"year": y}, pressed=y == year) for y in YEARS])])
    return html.Div(className="lead-side", key="auctions", children=[
        html.Section(className="panel", children=[
            html.H2(title),
            html.P("Dollars per megawatt-day. PJM reran each auction with the same offers and no price cap or floor. Select a price area and a year.", className="caption"),
            pickers, chart(F.auction_gap(DATA, area, year), key="auction", cls="chart short"),
            sources(*[(sid, label) for sid, label in (("auction25", "PJM 2025/26 report"), ("auction26", "2026/27"), ("auction27", "2027/28"), ("auction28", "2028/29")) if sid in DATA["sources"]])]),
        html.Aside(className="side", key=f"auctions-{area}-{year}", children=side),
    ])


def zone_map(s):
    z = ZONES[s["zone"]]
    before, after = F.OPENING
    p0, p1 = z["prices"][before]["actual"]["value"], z["prices"][after]["actual"]["value"]
    side = [html.H3(f"{z['name']} ({z['id']})")]
    if z["growth"] is None:
        side.append(html.Div(className="stat", children=[html.H4("July data-center peak, 2024 to 2025"), html.P("PJM reports July readings for four zones. This zone is not one of them.", className="note")]))
    else:
        side.append(stat("July data-center peak, 2024 to 2025", signed(z["growth"]) + " MW", f"{z['before']:,.0f} MW to {z['after']:,.0f} MW."))
        side.append(chart(F.peak_history(DATA, s["zone"]), cls="chart spark"))
    side.append(stat(f"Capacity price, {before} to {after}", signed(p1 - p0, True), f"{usd(p0)} to {usd(p1)} per megawatt-day.", "up" if p1 > p0 else "down" if p1 < p0 else None))
    if z["bill"] is None:
        why = "Rockland’s estimate blends PJM and non-PJM customers, so it has no zone match." if z["id"] == "RECO" else "New Jersey publishes estimates for its own utilities only."
        side.append(html.Div(className="stat", children=[html.H4("Monthly bill at 650 kWh, June 2026"), html.P(why, className="note")]))
    else:
        side.append(stat("Monthly bill at 650 kWh, June 2026", signed(z["bill"], True), f"Estimate for {z['utility']}, before credits or offsets.", "up" if z["bill"] > 0 else "down"))
    return html.Div(className="lead-side", key="map", children=[
        panel("Where data-center demand grew, and where household bills changed",
              "Circle area shows the July peak change. A signed tag shows the June 2026 bill change. Each mark sits on a city inside its zone. Select a mark.",
              chart(F.zone_map(DATA, s["zone"]), key="map"),
              sources(("zones", "PJM zone roster"), ("peaks", "PJM July peak workbook"), ("njbpu", "NJBPU 2026 bill estimates"))),
        html.Aside(className="side", key=f"map-{s['zone']}", children=side),
    ])


def bills(s):
    match = lambda b: (b["zone_id"] or "RECO") == s["zone"]
    now = next((b for b in DATA["bills"] if match(b)), None)
    then = next((b for b in DATA["billHistory"] if match(b)), None)
    c25 = [float(b["change_usd"]) for b in DATA["billHistory"]]
    c26 = [float(b["change_usd"]) for b in DATA["bills"]]
    if now:
        v = float(now["change_usd"])
        side = [html.H3(now["utility_name"]),
                stat("June 2025", signed(then["change_usd"], True), f"{usd(then['before_usd'])} to {usd(then['after_usd'])}, a {float(then['percent_change']):.2f}% increase.", "up"),
                stat("June 2026", signed(v, True), f"{usd(now['before_usd'])} to {usd(now['after_usd'])}.", "up" if v > 0 else "down")]
    else:
        side = [html.H3("All four utilities"),
                stat("June 2025", f"{signed(min(c25), True)} to {signed(max(c25), True)}", "Every estimate rose.", "up"),
                stat("June 2026", f"{signed(min(c26), True)} to {signed(max(c26), True)}", "Two estimates rose and two fell. Select a row to see one utility.")]
    side.append(html.P("The estimates assume 650 kWh a month, before credits or offsets. They name no data-center share.", className="note"))
    return html.Div(className="lead-side", key="bills", children=[
        panel(f"Bills rose {usd(min(c25))} to {usd(max(c25))} a month in June 2025, then moved less than $4 in June 2026",
              "Estimated change in the monthly bill at 650 kWh, by New Jersey utility, effective June 1 of each year. Select a row.",
              chart(F.bills_two_years(DATA, s["zone"]), key="bills"),
              sources(("njbpu25", "NJBPU 2025 auction results"), ("njbpu", "NJBPU 2026 auction results"), ("rockland", "Rockland’s mixed-market rate"))),
        html.Aside(className="side", key=f"bills-{s['zone']}", children=side),
    ])


def evidence(s):
    z = ZONES[s["zone"]]
    tab = s["sheet"]
    link = lambda sid, label: html.A(label, href=DATA["sources"][sid]["url"], target="_blank", rel="noopener")
    num = lambda v, d=2: "No reading" if v is None else f"{v:,.{d}f}"
    if tab == "coverage":
        zs = sorted(ZONES.values(), key=lambda v: v["name"])
        body = table(["Load zone", "City that places the map mark", "July 2024 (MW)", "July 2025 (MW)", "Change (MW)", "June 2026 bill change"],
                     [[go_button(f"{v['name']} ({v['id']})", {"zone": v["id"], "view": "map"}, "link"), f"{v['city']}, {v['cityState']}", num(v["before"]), num(v["after"]),
                       "No reading" if v["growth"] is None else signed(v["growth"]),
                       ("Mixed markets" if v["id"] == "RECO" else "No estimate") if v["bill"] is None else signed(v["bill"], True)] for v in zs], numeric=(2, 3, 4, 5),
                     active=next(i for i, v in enumerate(zs) if v["id"] == z["id"]))
    elif tab == "prices":
        rows = []
        for area, name in F.AREAS.items():
            prices = F.area_prices(DATA, area)
            holder = next(zone for zone in ZONES.values() if (zone["id"] == area) or (area == "RTO" and zone["id"] not in F.AREAS))
            for y in YEARS:
                cell = holder["prices"][y]["actual"]
                rows.append([name, y, usd(prices[y]["actual"]), usd(prices[y]["scenario"]) if "scenario" in prices[y] else "No published case",
                             html.Span([link(cell["source"], "Report"), f" ({cell['where']})"])])
        body = table(["Price area", "Delivery year", "Actual ($/MW-day)", "Simulated ($/MW-day)", "Report and locator"], rows, numeric=(2, 3))
    elif tab == "history":
        with_history = sorted((zone for zone in ZONES.values() if zone["history"]), key=lambda zone: zone["name"])
        body = table(["Zone", "July", "Reported peak (MW)", "Source cell"],
                     [[zone["name"], k["year"], f"{k['mw']:,.3f}", link("peaks", k["where"])] for zone in with_history for k in zone["history"]], numeric=(2,))
    elif tab in ("bills", "bills2025"):
        rows = DATA["bills"] if tab == "bills" else DATA["billHistory"]
        body = table(["Utility", "Zone match", "Monthly kWh", "Before ($)", "After ($)", "Change ($)", "Source"],
                     [[b["utility_name"], go_button(b["zone_id"], {"zone": b["zone_id"], "view": "bills"}, "link") if b["zone_id"] else link("rockland", "Excluded: mixed markets"),
                       b["usage_kwh"], usd(b["before_usd"]), usd(b["after_usd"]), signed(b["change_usd"], True), link(b["source_id"], "Regulator’s page")] for b in rows], numeric=(2, 3, 4, 5))
    elif tab == "regional":
        body = table(["Delivery year", "Regional price ($/MW-day)", "Report and locator"],
                     [[r["delivery_year"], usd(r["price_usd_per_ucap_mw_day"]), html.Span([link(r["source_id"], "Report"), f" ({r['source_locator']})"])] for r in DATA["regional"]], numeric=(1,))
    else:
        body = table(["Publication", "Where to find the record"], [[link(v["source_id"], v["title"]), v["locator"]] for v in DATA["sources"].values()])
    scope = {"prices": " for the four price areas. The other 18 zones clear at the PJM region price", "history": " for the four zones that PJM reports"}.get(tab, "")
    return html.Section(className="panel sheet", key="evidence", children=[
        html.H2("The records behind each chart"),
        html.P(f"{SHEETS[tab]}{scope}. Each row links to its source. The download is the full source table.", className="caption"),
        html.Div(className="sheet-top", children=[html.Div([go_button(label, {"sheet": key}, pressed=key == tab) for key, label in SHEETS.items()]),
                                                  html.Button("Download full CSV", id={"t": "dl", "k": FILES[tab]}, className="go", n_clicks=0)]),
        body,
    ])


RENDER = {"comparison": overview, "auctions": auctions, "map": zone_map, "bills": bills, "evidence": evidence}


def tabs(view):
    return [html.Button(label, id={"t": "go", "k": urlencode({"view": key, "nav": 1})}, n_clicks=0, **({"aria-current": "page"} if key == view else {})) for key, label in VIEWS.items()]


def build_app():
    app = Dash(__name__, title="Who pays for the cloud?", update_title=None, suppress_callback_exceptions=True)
    zone_options = [{"label": f"{z['name']} ({z['id']})", "value": z["id"]} for z in sorted(ZONES.values(), key=lambda v: v["name"])]
    app.layout = html.Div([
        dcc.Location(id="url", refresh=False), dcc.Store(id="state", data=DEFAULT), dcc.Store(id="hover-sink"), dcc.Download(id="download"),
        html.A("Skip to the charts", href="#main", className="skip"),
        html.Header(className="bar", children=[
            html.H1("Who pays for the cloud?"),
            html.Nav(id="tabs", className="views", **{"aria-label": "Views"}, children=tabs(DEFAULT["view"])),
            html.P("PJM capacity prices, data-center demand and household bills", className="strap"),
        ]),
        html.Main(id="main", tabIndex=-1, children=RENDER[DEFAULT["view"]](DEFAULT)),
        html.P(id="status", className="sr-only", role="status", **{"aria-live": "polite"}),
    ])

    @app.callback(Output("state", "data"), Output("url", "hash"), Input("url", "hash"),
                  Input({"t": "go", "k": ALL}, "n_clicks"), Input({"t": "pick", "k": ALL}, "clickData"), State("state", "data"))
    def reduce(url_hash, _go, _pick, state):
        state = clean(state or DEFAULT)
        new = dict(state)
        trig = ctx.triggered_id
        if trig is None or trig == "url":
            new = from_hash(url_hash) if url_hash else dict(DEFAULT)
        elif trig.get("t") == "go":
            if not ctx.triggered[0]["value"]:
                return no_update, no_update
            new.update({k: v[0] for k, v in parse_qs(trig["k"]).items() if k != "nav"})
        elif trig.get("t") == "pick":  # a selected mark carries a zone ID or a delivery year
            picked = ((ctx.triggered[0]["value"] or {}).get("points") or [{}])[0].get("customdata") or [None]
            if picked[0] in ZONES:
                new["zone"] = picked[0]
            elif picked[0] in YEARS:
                new["year"] = picked[0]
            else:
                return no_update, no_update
        new = clean(new)
        target = to_hash(new)
        return (new if new != state or trig is None else no_update), (target if target != (url_hash or "") else no_update)

    @app.callback(Output("main", "children"), Output("tabs", "children"), Output("status", "children"), Input("state", "data"))
    def render(state):
        s = clean(state or DEFAULT)
        detail = {"auctions": f"{F.AREAS[s['area']]}, {s['year']}.", "map": f"Selected zone {ZONES[s['zone']]['name']}.", "bills": f"Selected zone {ZONES[s['zone']]['name']}."}.get(s["view"], "")
        return RENDER[s["view"]](s), tabs(s["view"]), f"{VIEWS[s['view']]}. {detail}"

    @app.callback(Output("download", "data"), Input({"t": "dl", "k": ALL}, "n_clicks"), prevent_initial_call=True)
    def download(_clicks):
        if not ctx.triggered or not ctx.triggered[0]["value"]:
            return no_update
        return dcc.send_file(str(Path(__file__).resolve().parent / "data" / f"{ctx.triggered_id['k']}.csv"))

    # While the pointer is over a zone on the map, draw a ring on that zone. This runs in the browser, so it follows the pointer without a server call.
    app.clientside_callback(
        """
        function(hovers) {
            const skip = window.dash_clientside.no_update;
            const gd = document.querySelector('#main .js-plotly-plot');
            if (!gd || !gd.data || !window.Plotly) { return skip; }
            const ring = gd.data.findIndex(d => d.name === 'hover');
            const zones = gd.data.find(d => d.name === 'zones');
            if (ring < 0 || !zones) { return skip; }
            const over = (hovers || []).find(v => v && v.points && v.points.length && v.points[0].customdata);
            let x = [null], y = [null], size = 30;
            if (over) {
                const i = zones.customdata.findIndex(c => c[0] === over.points[0].customdata[0]);
                if (i >= 0) { x = [zones.x[i]]; y = [zones.y[i]]; size = zones.customdata[i][1]; }
            }
            window.Plotly.restyle(gd, {x: [x], y: [y], 'marker.size': size}, [ring]);
            return skip;
        }
        """,
        Output("hover-sink", "data"), Input({"t": "pick", "k": ALL}, "hoverData"))

    return app


app = build_app()
server = app.server

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--open", action="store_true", help="Open the dashboard in the default browser once the server is up.")
    args = parser.parse_args()
    print(f"Open http://127.0.0.1:{args.port} in your browser. Press Ctrl+C to stop.", flush=True)
    if args.open:
        import threading
        import webbrowser

        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    app.run(host="127.0.0.1", port=args.port, debug=args.debug)
