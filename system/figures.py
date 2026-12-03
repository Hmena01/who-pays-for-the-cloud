"""Plotly figures for the dashboard. Each function is pure: data in, figure out.

Rules that every figure follows:
  * One message per chart, stated in the alt text stored at fig.layout.meta["alt"].
  * Values are labeled directly on the marks. No legend box.
  * Color never carries a distinction alone. Sign, shape, position or a text label repeats it.
  * Simulated prices are open diamonds in their own panel. Actual prices are filled circles.
  * Circle area, not radius, is proportional to megawatts.
"""

import math

import plotly.graph_objects as go
from plotly.subplots import make_subplots

import theme as T

OPENING = ("2025/26", "2026/27")
MAX_BUBBLE_PX = 58  # diameter of the largest observed July peak change
MIN_VISIBLE_PX = 6


def usd(value):
    return f"${abs(float(value)):,.2f}"


def signed(value, dollars=False):
    value = float(value)
    mark = "−" if value < 0 else "+" if value > 0 else ""
    return mark + (usd(value) if dollars else f"{abs(value):,.0f}")


def _base(height, alt, **layout):
    """height=None lets the figure fill its container, so one view fits one screen."""
    fig = go.Figure()
    fig.update_layout(template=T.template(), height=height, autosize=True, meta={"alt": alt}, **layout)
    return fig


def _label(fig, x, y, text, size=15, color=T.INK, anchor="center", mono=False, yshift=0, xshift=0, weight=500, **kw):
    fig.add_annotation(x=x, y=y, text=text, showarrow=False, xanchor=anchor, yshift=yshift, xshift=xshift,
                       font=dict(size=size, color=color, family=T.MONO if mono else T.FONT, weight=weight), **kw)


def regional_price(data, zone):
    return next(p["actual"]["value"] for z in data["zones"].values() for y, p in z["prices"].items() if y == zone and p["actual"]["area"] == "RTO")


# ---------------------------------------------------------------- regional step chart
def regional_steps(data):
    rows = data["regional"]
    values = [float(r["price_usd_per_ucap_mw_day"]) for r in rows]
    years = [r["delivery_year"] for r in rows]
    alt = "Regional capacity price in dollars per megawatt-day by delivery year: " + ", ".join(f"{y} {usd(v)}" for y, v in zip(years, values)) + "."
    fig = _base(None, alt, margin=dict(l=8, r=8, t=34, b=38))
    xs, ys = [], []
    for i, v in enumerate(values[1:], start=1):
        xs += [i, i + 1]
        ys += [v, v]
    fig.add_trace(go.Scatter(x=[1] + xs, y=[values[0]] + ys, mode="lines", line=dict(color=T.INCREASE, width=3.5), fill="tozeroy",
                             fillcolor="rgba(174,67,19,0.09)", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[0, 1], y=[values[0], values[0]], mode="lines", line=dict(color=T.INK, width=3.5), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[i + 0.5 for i in range(len(values))], y=values, mode="markers", marker=dict(size=26, opacity=0),
                             customdata=years, hovertemplate="%{customdata}: $%{y:,.2f} per MW-day<extra></extra>"))
    for i, (y, v) in enumerate(zip(years, values)):
        _label(fig, i + 0.5, v, usd(v), size=24 if i < 2 else 18, color=T.INCREASE if i else T.INK, mono=True, yshift=19)
        _label(fig, i + 0.5, 0, y, size=15, color=T.MUTED, yshift=-18, weight=400)
    fig.update_xaxes(range=[0, len(values)], visible=False)
    fig.update_yaxes(range=[0, 380], visible=False)
    fig.add_hline(y=0, line=dict(color=T.RULE, width=1))
    return fig


# ---------------------------------------------------------------- demand change beside price change
def demand_and_price(data):
    """Two aligned bar charts for the zones with both July readings: megawatts on the left, dollars on the right."""
    before, after = OPENING
    zones = sorted((z for z in data["zones"].values() if z["growth"] is not None), key=lambda z: -z["growth"])
    delta = lambda z: z["prices"][after]["actual"]["value"] - z["prices"][before]["actual"]["value"]
    names = [z["name"] for z in zones]
    alt = "July data-center peak change, 2024 to 2025, beside capacity price change, 2025/26 to 2026/27: " + ", ".join(
        f"{z['name']} {signed(z['growth'])} MW and {signed(delta(z), True)} per megawatt-day" for z in zones) + "."
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, horizontal_spacing=0.06, column_widths=[0.5, 0.5])
    fig.update_layout(template=T.template(), autosize=True, meta={"alt": alt}, margin=dict(l=8, r=8, t=46, b=14), bargap=0.7)
    grow = [z["growth"] for z in zones]
    fig.add_trace(go.Bar(y=names, x=grow, orientation="h", name="demand", marker=dict(color=T.DEMAND), customdata=[[z["id"]] for z in zones],
                         hovertemplate="<b>%{y}</b><br>July peak change: %{x:+,.0f} MW<extra></extra>"), row=1, col=1)
    price = [delta(z) for z in zones]
    fig.add_trace(go.Bar(y=names, x=price, orientation="h", name="price", marker=dict(color=[T.INCREASE if v > 0 else T.DECREASE for v in price]), customdata=[[z["id"]] for z in zones],
                         hovertemplate="<b>%{y}</b><br>Capacity price change: %{x:+,.2f} $/MW-day<extra></extra>"), row=1, col=2)
    for z, g, p in zip(zones, grow, price):
        fig.add_annotation(x=max(g, 0), y=z["name"], text=f"<b>{signed(g)}</b> MW", showarrow=False, xanchor="left", xshift=10, font=dict(size=19, family=T.MONO, color=T.INK), row=1, col=1)
        color = T.INCREASE if p > 0 else T.DECREASE
        fig.add_annotation(x=max(p, 0), y=z["name"], text=f"<b>{signed(p, True)}</b>", showarrow=False, xanchor="left", xshift=10, font=dict(size=19, family=T.MONO, color=color), row=1, col=2)
        fig.add_annotation(x=0, y=z["name"], text=z["name"], showarrow=False, xanchor="left", xshift=2, yanchor="bottom", yshift=30, font=dict(size=16, color=T.INK, weight=600), row=1, col=1)
    heads = (("July data-center peak change, MW", "x domain"), ("Capacity price change, $ per MW-day", "x2 domain"))
    for text, ref in heads:
        fig.add_annotation(x=0, y=1, xref=ref, yref="paper", text=text, showarrow=False, xanchor="left", yanchor="bottom", yshift=14, font=dict(size=15, color=T.MUTED))
    fig.update_xaxes(range=[-90, 1500], visible=False, row=1, col=1)
    fig.update_xaxes(range=[-150, 150], visible=False, row=1, col=2)
    fig.update_yaxes(autorange="reversed", visible=False)
    for col in (1, 2):
        fig.add_vline(x=0, line=dict(color=T.INK, width=1.5), row=1, col=col)
    return fig


# ---------------------------------------------------------------- actual and simulated auctions
AREAS = {"RTO": "PJM region", "DOM": "Dominion", "BGE": "Baltimore Gas & Electric", "COMED": "Commonwealth Edison"}  # the price areas that ever clear apart from the region


def area_prices(data, area):
    """Actual and simulated prices by delivery year for one price area. RTO is the regional price that 18 zones share."""
    zones = data["zones"]
    out = {}
    for year in data["years"]:
        if area == "RTO":
            row = {kind: next(z["prices"][year][kind]["value"] for z in zones.values() if z["prices"][year].get(kind, {}).get("area") == "RTO")
                   for kind in ("actual", "scenario") if any(kind in z["prices"][year] for z in zones.values())}
        else:
            row = {kind: p["value"] for kind, p in zones[area]["prices"][year].items()}
        out[year] = row
    return out


def auction_gap(data, area, year):
    """One panel and one scale. Actual prices are filled circles on a line. Simulated prices are open diamonds, joined to the actual price by a dashed gap."""
    years = data["years"]
    prices = area_prices(data, area)
    actual = [prices[y]["actual"] for y in years]
    sim = [prices[y].get("scenario") for y in years]
    name = AREAS[area]
    alt = (f"{name}. Actual auction prices in dollars per megawatt-day: " + ", ".join(f"{y} {usd(v)}" for y, v in zip(years, actual)) +
           ". PJM simulation without cap or floor, not a real price: " + ", ".join(f"{y} {usd(v) if v is not None else 'no published case'}" for y, v in zip(years, sim)) + ".")
    fig = _base(None, alt, margin=dict(l=62, r=16, t=16, b=40), transition=dict(duration=300, easing="cubic-in-out"))
    idx = years.index(year)
    top = max(900, max(v for v in actual + sim if v is not None) + 130)
    fig.add_vrect(x0=idx - 0.5, x1=idx + 0.5, fillcolor=T.TILE, line_width=0, layer="below")
    for v in (0, 200, 400, 600, 800):
        fig.add_hline(y=v, line=dict(color=T.RULE, width=1), layer="below")
    xs = list(range(len(years)))
    have = [(x, a, s, y) for x, a, s, y in zip(xs, actual, sim, years) if s is not None]
    gx, gy = [], []
    for x, a, s, _ in have:
        gx += [x, x, None]
        gy += [a, s, None]
    fig.add_trace(go.Scatter(x=gx, y=gy, mode="lines", name="gap", line=dict(color=T.INCREASE, width=2, dash="dot"), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=xs, y=actual, mode="lines+markers", name="actual", line=dict(color=T.INK, width=3), marker=dict(symbol="circle", size=16, color=T.INK),
                             customdata=[[y] for y in years], hovertemplate="%{customdata[0]}, auction result: $%{y:,.2f} per MW-day<extra></extra>"))
    fig.add_trace(go.Scatter(x=[h[0] for h in have], y=[h[2] for h in have], mode="markers", name="simulation",
                             marker=dict(symbol="diamond-open", size=18, color=T.INCREASE, line=dict(width=3, color=T.INCREASE)), customdata=[[h[3]] for h in have],
                             hovertemplate="%{customdata[0]}, PJM simulation: $%{y:,.2f} per MW-day. Not a real price.<extra></extra>"))
    fig.add_trace(go.Scatter(x=xs, y=[top / 2] * len(xs), mode="markers", name="years", marker=dict(symbol="square", size=90, opacity=0), customdata=[[y] for y in years], hoverinfo="skip"))
    for x, y in zip(xs, years):
        bold = 700 if x == idx else 500
        back = dict(bgcolor=T.TILE if x == idx else T.PAPER, borderpad=2)
        fig.add_annotation(x=x, y=actual[x], text=usd(actual[x]), showarrow=False, yshift=-24, font=dict(size=17, family=T.MONO, color=T.INK, weight=bold), **back)
        if sim[x] is None:
            fig.add_annotation(x=x, y=actual[x], text="No simulation<br>published", showarrow=False, yshift=44, font=dict(size=14, color=T.MUTED), **back)
        else:
            fig.add_annotation(x=x, y=sim[x], text=usd(sim[x]), showarrow=False, yshift=26, font=dict(size=17, family=T.MONO, color=T.INCREASE, weight=bold), **back)
            if sim[x] - actual[x] > 60:
                fig.add_annotation(x=x, y=(sim[x] + actual[x]) / 2, text="+" + usd(sim[x] - actual[x]), showarrow=False, xanchor="left", xshift=10, font=dict(size=14, family=T.MONO, color=T.INCREASE))
    last = len(years) - 1
    fig.add_annotation(x=last, y=actual[last], text="Auction result", showarrow=False, xanchor="left", xshift=46, yshift=-24, font=dict(size=14, color=T.INK))
    if sim[last] is not None:
        fig.add_annotation(x=last, y=sim[last], text="PJM simulation.<br>Not a real price.", showarrow=False, xanchor="left", xshift=46, yshift=22, align="left", font=dict(size=14, color=T.INCREASE))
    fig.update_xaxes(range=[-0.5, len(years) - 0.5 + 0.55], tickvals=xs, ticktext=[f"<b>{y}</b>" if i == idx else y for i, y in enumerate(years)], showticklabels=True, visible=True)
    fig.update_yaxes(range=[0, top], tickvals=[0, 200, 400, 600, 800], ticktext=["$0", "$200", "$400", "$600", "$800"], showticklabels=True, visible=True)
    return fig


# ---------------------------------------------------------------- two-variable symbol map
def bubble_area(mw):
    """Marker size value for Plotly's area mode. Area is proportional to megawatts."""
    return abs(mw)


def bubble_sizeref(data):
    """Plotly's area mode draws a radius of sqrt(size / (2 * sizeref)) pixels.

    This value makes the largest observed change exactly MAX_BUBBLE_PX wide.
    """
    largest = max(abs(z["growth"]) for z in data["zones"].values() if z["growth"] is not None)
    return 2 * largest / MAX_BUBBLE_PX**2


def bubble_diameter_px(mw, data):
    """Drawn diameter in pixels. A mark is never drawn smaller than MIN_VISIBLE_PX."""
    return max(MIN_VISIBLE_PX, (2 * bubble_area(mw) / bubble_sizeref(data)) ** 0.5)


# The map window, in degrees. It holds the 13 states and the District of Columbia where PJM operates.
# The neighboring states are drawn as outlines, and a small map of the country shows where the window sits.
WEST, EAST, SOUTH, NORTH = -91.7, -68.6, 33.7, 42.8
MID_LAT = 38.5
SHRINK = math.cos(math.radians(MID_LAT))  # one degree of longitude is this fraction of one degree of latitude at the map centre
NJ_COLUMN, NJ_TOP = -73.3, 40.8  # the four New Jersey zones sit within 200 km, so their labels move to a column over the ocean
LOCATOR = (-72.0, -68.75, 42.72)  # west edge, east edge and top edge of the small map of the country
LABEL_SIDE = {"AEP": "above", "PENELEC": "above", "PPL": "above", "ATSI": "above", "DAY": "left", "DEOK": "left", "EKPC": "left", "DUQ": "left", "APS": "left",
              "METED": "left", "PEPCO": "left", "DOM": "left", "BGE": "above", "PECO": "below", "DPL": "below"}


def project(lon, lat):
    """Equirectangular projection with its standard parallel at the map centre. Distances are true along that parallel."""
    return (lon - (WEST + EAST) / 2) * SHRINK, lat - MID_LAT


def zone_map(data, zone):
    zones = list(data["zones"].values())
    measured = [z for z in zones if z["growth"] is not None]
    billed = [z for z in zones if z["bill"] is not None]
    alt = (f"Map of the PJM region with one mark for each of {len(zones)} load zones, placed on a named city in the zone. Circle area shows the July 2024 to July 2025 change in data-center peak: " +
           ", ".join(f"{z['id']} {signed(z['growth'])} MW" for z in measured) + ". A signed tag shows the June 2026 monthly bill change: " +
           ", ".join(f"{z['id']} {signed(z['bill'], True)}" for z in billed) + ". A small gray dot marks a zone with no paired July reading.")
    (x0, y0), (x1, y1) = project(WEST, SOUTH), project(EAST, NORTH)
    fig = _base(None, alt, margin=dict(l=4, r=4, t=4, b=4))
    def outline(rings, fill):
        xs, ys = [], []
        for ring in rings:  # one trace per state: rings are separated by a gap
            pts = [project(lon, lat) for lon, lat in ring]
            xs += [p[0] for p in pts] + [None]
            ys += [p[1] for p in pts] + [None]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", fill="toself" if fill else "none", fillcolor=fill, line=dict(color=T.RULE, width=1), hoverinfo="skip"))

    for rings in data["context"].values():
        outline(rings, None)
    for rings in data["outlines"].values():
        outline(rings, T.TILE)
    locator(fig, data)
    at = {z["id"]: project(z["lon"], z["lat"]) for z in zones}
    radius = lambda z: bubble_diameter_px(z["growth"], data) / 2 if z["growth"] is not None else 3
    jersey = sorted((z for z in zones if z["cityState"] == "NJ"), key=lambda z: -z["lat"])
    rows = {}  # New Jersey zone: label position in the column
    for i, z in enumerate(jersey):
        rows[z["id"]] = project(NJ_COLUMN, NJ_TOP - i * 0.64)
        fig.add_shape(type="line", x0=at[z["id"]][0], y0=at[z["id"]][1], x1=rows[z["id"]][0], y1=rows[z["id"]][1], line=dict(color=T.BORDER, width=1), layer="below")
    sizeref = bubble_sizeref(data)
    floor = MIN_VISIBLE_PX**2 * sizeref / 2
    missing = [z for z in zones if z["growth"] is None]
    fig.add_trace(go.Scatter(x=[at[z["id"]][0] for z in missing], y=[at[z["id"]][1] for z in missing], mode="markers", name="no reading",
                             marker=dict(symbol="circle", size=6, color=T.BORDER), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[at[z["id"]][0] for z in measured], y=[at[z["id"]][1] for z in measured], mode="markers", name="peak change",
                             marker=dict(size=[max(bubble_area(z["growth"]), floor) for z in measured], sizemode="area", sizeref=sizeref, sizemin=MIN_VISIBLE_PX / 2,
                                         color=T.DEMAND, opacity=1, line=dict(width=0)), customdata=[[z["id"]] for z in measured], hoverinfo="skip"))
    chosen = data["zones"][zone]
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name="hover", marker=dict(symbol="circle-open", size=30, color=T.MUTED, line=dict(width=2, color=T.MUTED)), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[at[zone][0]], y=[at[zone][1]], mode="markers", name="selected",
                             marker=dict(symbol="circle-open", size=max(2 * radius(chosen) + 12, 19), color=T.INK, line=dict(width=2.5, color=T.INK)), hoverinfo="skip"))
    for z in zones:
        value = "" if z["growth"] is None else "  " + signed(z["growth"])
        text = f"<b>{z['id']}</b>{value}" if z["growth"] is not None or z["bill"] is not None or z["id"] == zone else z["id"]
        weight = 700 if z["id"] == zone else 500
        tone = T.INK if z["growth"] is not None or z["bill"] is not None or z["id"] == zone else T.MUTED
        if z["id"] in rows:
            x, y = rows[z["id"]]
            fig.add_annotation(x=x, y=y, text=text, showarrow=False, xanchor="left", xshift=6, font=dict(size=15, color=tone, weight=weight), bgcolor=T.PAPER, borderpad=2)
            if z["bill"] is not None:
                color = T.INCREASE if z["bill"] > 0 else T.DECREASE
                fig.add_annotation(x=x, y=y, text=signed(z["bill"], True), showarrow=False, xanchor="left", xshift=112, bgcolor=color, borderpad=4,
                                   font=dict(size=15, family=T.MONO, color=T.text_on(color), weight=600))
            continue
        side, gap = LABEL_SIDE.get(z["id"], "right"), radius(z) + 11
        place = {"right": dict(xanchor="left", xshift=gap), "left": dict(xanchor="right", xshift=-gap), "above": dict(xanchor="center", yshift=gap + 8), "below": dict(xanchor="center", yshift=-gap - 8)}[side]
        fig.add_annotation(x=at[z["id"]][0], y=at[z["id"]][1], text=text, showarrow=False, font=dict(size=15 if tone == T.INK else 13, color=tone, weight=weight), **place)
    hover, spots, ids = [], [], []
    first, second = OPENING
    for z in zones:
        change = z["prices"][second]["actual"]["value"] - z["prices"][first]["actual"]["value"]
        g = "July peak change: not reported by PJM" if z["growth"] is None else f"July peak change: {signed(z['growth'])} MW"
        p = f"Capacity price change: {signed(change, True)} per MW-day"
        b = ("Bill estimate: blends two markets, no zone match" if z["id"] == "RECO" else "Bill estimate: New Jersey utilities only") if z["bill"] is None else f"June 2026 bill change: {signed(z['bill'], True)}"
        for spot in [at[z["id"]]] + ([(rows[z["id"]][0] + 0.9, rows[z["id"]][1])] if z["id"] in rows else []):
            hover.append(f"<b>{z['name']} ({z['id']})</b><br>{g}<br>{p}<br>{b}<br>Mark placed on {z['city']}, {z['cityState']}")
            spots.append(spot)
            ids.append([z["id"], round(2 * radius(z) + 14)])  # zone ID, and the diameter of the ring drawn while the pointer is over the zone
    fig.add_trace(go.Scatter(x=[s[0] for s in spots], y=[s[1] for s in spots], mode="markers", name="zones",
                             marker=dict(symbol="square", size=30, opacity=0), customdata=ids, hovertext=hover, hovertemplate="%{hovertext}<extra></extra>"))
    # key, in the ocean, drawn with the same sizeref as the map
    key = ((-73.9, 100), (-72.6, 400), (-70.8, 1000))
    fig.add_trace(go.Scatter(x=[project(lon, 35.6)[0] for lon, _ in key], y=[project(0, 35.6)[1]] * len(key), mode="markers", name="key",
                             marker=dict(size=[mw for _, mw in key], sizemode="area", sizeref=sizeref, color=T.DEMAND, opacity=1, line=dict(width=0)), hoverinfo="skip"))
    kx = project(-74.35, 0)[0]
    _label(fig, kx, project(0, 36.55)[1], "July peak change, MW", size=14, color=T.MUTED, anchor="left", weight=400)
    for lon, mw in key:
        _label(fig, project(lon, 0)[0], project(0, 35.6)[1], f"{mw:,}", size=14, color=T.MUTED, weight=400, yshift=-bubble_diameter_px(1000, data) / 2 - 13)
    _label(fig, kx, project(0, 34.05)[1], "●  no July reading reported", size=13, color=T.MUTED, anchor="left", weight=400)
    fig.update_xaxes(range=[x0, x1], visible=False, constrain="range")  # the window can widen to fill the panel and never narrows
    fig.update_yaxes(range=[y0, y1], visible=False, scaleanchor="x", scaleratio=1, constrain="range")
    fig.update_layout(transition=dict(duration=300, easing="cubic-in-out"), hoverdistance=95)  # a label is within reach of its mark, so the label also shows the tooltip and selects the zone
    return fig


def locator(fig, data):
    """A small map of the 48 contiguous states with the PJM states filled, drawn in the corner of the main map."""
    west, east, top = LOCATOR
    (bx0, by1), (bx1, _) = project(west, top), project(east, top)
    lon0, lon1, lat0, lat1, k = -125.0, -66.5, 24.3, 49.6, math.cos(math.radians(38))
    scale = (bx1 - bx0 - 0.16) / ((lon1 - lon0) * k)
    height = (lat1 - lat0) * scale
    by0 = by1 - height - 0.5
    fig.add_trace(go.Scatter(x=[bx0, bx1, bx1, bx0, bx0], y=[by0, by0, by1, by1, by0], mode="lines", fill="toself", fillcolor=T.PAPER, line=dict(color=T.RULE, width=1), hoverinfo="skip"))
    place = lambda lon, lat: (bx0 + 0.08 + (lon - lon0) * k * scale, by1 - 0.08 - (lat1 - lat) * scale)
    for inside in (False, True):
        xs, ys = [], []
        for code, rings in data["locator"].items():
            if (code in data["outlines"]) != inside:
                continue
            for ring in rings:
                pts = [place(lon, lat) for lon, lat in ring]
                xs += [p[0] for p in pts] + [None]
                ys += [p[1] for p in pts] + [None]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", fill="toself", fillcolor=T.MUTED if inside else T.TILE, line=dict(color=T.PAPER, width=0.5), hoverinfo="skip"))
    _label(fig, bx0 + 0.1, by0 + 0.2, "The PJM states", size=12, color=T.MUTED, anchor="left", weight=400)


# ---------------------------------------------------------------- household bills, two years
def bills_two_years(data, zone):
    then = {b["utility_id"]: b for b in data["billHistory"]}
    now = {b["utility_id"]: b for b in data["bills"]}
    order = sorted(then, key=lambda u: -float(then[u]["change_usd"]))
    alt = "Estimated change in the monthly bill at 650 kWh. " + " ".join(
        f"{then[u]['utility_name']}: {signed(then[u]['change_usd'], True)} in June 2025 and {signed(now[u]['change_usd'], True)} in June 2026." for u in order)
    fig = _base(None, alt, margin=dict(l=8, r=8, t=8, b=34))
    fig.add_vline(x=0, line=dict(color=T.INK, width=1.5))
    for i, u in enumerate(order):
        y = i
        v25, v26 = float(then[u]["change_usd"]), float(now[u]["change_usd"])
        picked = (then[u]["zone_id"] or "RECO") == zone
        c26 = T.INCREASE if v26 > 0 else T.DECREASE
        fig.add_shape(type="rect", x0=0, x1=v25, y0=y - 0.36, y1=y - 0.04, fillcolor=T.INCREASE, line=dict(width=0))
        fig.add_shape(type="rect", x0=min(0, v26), x1=max(0, v26), y0=y + 0.1, y1=y + 0.26, fillcolor=c26, line=dict(width=0))
        _label(fig, v25, y - 0.2, signed(v25, True), size=20, anchor="left", xshift=10, mono=True)
        _label(fig, max(v26, 0), y + 0.18, signed(v26, True), size=16, color=c26, anchor="left", xshift=10, mono=True)
        _label(fig, -5.4, y - 0.2, "2025", size=14, color=T.MUTED, anchor="right", weight=400)
        _label(fig, -5.4, y + 0.18, "2026", size=14, color=T.MUTED, anchor="right", weight=400)
        name = then[u]["utility_name"]
        note = "" if then[u]["zone_id"] else f"<br><span style='font-size:13px;color:{T.MUTED}'>also serves customers outside PJM</span>"
        _label(fig, -8.6, y - 0.02, (f"<b>{name}</b>" if picked else name) + note, size=16, anchor="right", weight=600 if picked else 500, align="right")
    fig.add_trace(go.Scatter(x=[12] * len(order), y=list(range(len(order))), mode="markers", name="rows", marker=dict(symbol="square", size=60, opacity=0),
                             customdata=[[then[u]["zone_id"] or "RECO"] for u in order],
                             hovertext=[f"<b>{then[u]['utility_name']}</b><br>June 2025: {signed(then[u]['change_usd'], True)} a month<br>June 2026: {signed(now[u]['change_usd'], True)} a month" for u in order],
                             hovertemplate="%{hovertext}<extra></extra>"))
    for v in (0, 10, 20, 30):
        _label(fig, v, len(order) - 0.42, ("+" if v else "") + f"${v}", size=15, color=T.MUTED, yshift=-16, weight=400)
    fig.update_xaxes(range=[-34, 36], visible=False)
    fig.update_yaxes(range=[len(order) - 0.35, -0.6], visible=False)
    return fig


# ---------------------------------------------------------------- July peak history
def peak_history(data, zone):
    z = data["zones"][zone]
    h = z["history"]
    if not h:
        return None
    alt = f"July data-center peak in {z['name']}, megawatts: " + ", ".join(f"{k['year']} {k['mw']:,.0f}" for k in h) + "."
    fig = _base(118, alt, margin=dict(l=8, r=84, t=12, b=28))
    fig.add_trace(go.Scatter(x=[k["year"] for k in h], y=[k["mw"] for k in h], mode="lines+markers", line=dict(color=T.INK, width=2.5), marker=dict(size=6, color=T.INK),
                             hovertemplate="July %{x}: %{y:,.0f} MW<extra></extra>"))
    _label(fig, h[-1]["year"], h[-1]["mw"], f"{h[-1]['mw']:,.0f} MW", size=15, anchor="left", xshift=8, mono=True)
    fig.update_xaxes(visible=True, showticklabels=True, tickvals=[h[0]["year"], h[-1]["year"]], tickformat="d")
    fig.update_yaxes(range=[0, max(k["mw"] for k in h) * 1.18], visible=False)
    fig.add_hline(y=0, line=dict(color=T.RULE, width=1))
    return fig
