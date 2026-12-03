"""Colors, type and the Plotly template for the dashboard, with the color math used by the tests.

Every color pair that carries meaning is checked in tests/test_color.py for contrast against the
page, for separation in grayscale, and for separation under three color-vision simulations.
"""

import plotly.graph_objects as go

FONT = '"IBM Plex Sans", "Segoe UI", system-ui, -apple-system, Arial, sans-serif'
MONO = '"IBM Plex Mono", Consolas, "SF Mono", Menlo, monospace'

PAPER = "#f6f3ec"  # page and plot background
INK = "#15191f"  # text, axes, actual auction prices
MUTED = "#5b626c"  # secondary text, context marks
RULE = "#cfc9bb"  # gridlines and borders
TILE = "#ebe6da"  # map land fill, highlighted column
BORDER = "#7f7969"  # leader lines: 3:1 against the page and the land fill
INCREASE = "#ae4313"  # a value that rose or sits above its reference: bill increase, price rise, simulated price
DECREASE = "#0f3d73"  # a value that fell: bill decrease, price fall
DEMAND = "#15191f"  # data-center peak circles: neutral, because size carries the value

# Pairs a reader must tell apart, and the second channel that also separates them.
MEANINGFUL_PAIRS = {
    ("INCREASE", "DECREASE"): "plus or minus sign, bar direction, line slope",
    ("INK", "INCREASE"): "filled circle against open diamond, separate panel, text label",
    ("INK", "DECREASE"): "direct text label on every mark",
}

# Machado, Oliveira and Fernandes (2009), severity 1.0, linear RGB.
CVD = {
    "protanopia": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "deuteranopia": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "tritanopia": [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
}


def hex_to_linear(color):
    raw = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in raw]


def luminance(color):
    """WCAG relative luminance, 0 to 1."""
    r, g, b = hex_to_linear(color)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """WCAG contrast ratio, 1 to 21."""
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def lightness(color):
    """CIE L*, 0 to 100. This is what a grayscale print keeps."""
    y = luminance(color)
    return 116 * y ** (1 / 3) - 16 if y > 0.008856 else 903.3 * y


def simulate(color, kind):
    """Return linear RGB as seen with one color-vision deficiency."""
    rgb = hex_to_linear(color)
    return [min(1, max(0, sum(m * c for m, c in zip(row, rgb)))) for row in CVD[kind]]


def lab(linear_rgb):
    r, g, b = linear_rgb
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def difference(a, b, kind=None):
    """CIE76 color difference, optionally under a color-vision simulation. About 2.3 is just noticeable."""
    la = lab(simulate(a, kind) if kind else hex_to_linear(a))
    lb = lab(simulate(b, kind) if kind else hex_to_linear(b))
    return sum((p - q) ** 2 for p, q in zip(la, lb)) ** 0.5


def text_on(fill):
    """Pick the label color with the higher contrast on a filled mark."""
    return "#ffffff" if contrast("#ffffff", fill) >= contrast(INK, fill) else INK


def template():
    axis = dict(showgrid=False, zeroline=False, showline=False, ticks="", tickfont=dict(size=15, color=MUTED), title=dict(font=dict(size=15, color=MUTED)), fixedrange=True)
    return go.layout.Template(
        layout=dict(
            font=dict(family=FONT, size=15, color=INK),
            paper_bgcolor=PAPER,
            plot_bgcolor=PAPER,
            margin=dict(l=8, r=8, t=8, b=8),
            xaxis=axis,
            yaxis=axis,
            showlegend=False,
            hoverlabel=dict(bgcolor="#ffffff", bordercolor=INK, font=dict(family=FONT, size=15, color=INK)),
            dragmode=False,
        )
    )
