"""Regenerate the eight fictional OCR examples with uv run tools/make_cases.py.

Requires the project's Pillow dev dependency and the named macOS fonts below.
Font revisions can affect the pixels. The benchmark uses the checked-in PNGs.
"""

import json
from functools import cache
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

CORE = Path(__file__).resolve().parents[1] / "benchmarks" / "core"
SANS = ("HelveticaNeue", 0)
BOLD = ("HelveticaNeue", 1)
HEAVY = ("HelveticaNeue", 9)
ROUND = ("Avenir Next", 2)
MONO = ("Menlo", 0)
CODE = ("Menlo", 1)
TYPE = ("Courier", 1)
ROMAN = ("Supplemental/Charter", 0)
SERIF = ("Supplemental/Charter", 3)
DISPLAY = ("Supplemental/Baskerville", 0)
ITALIC = ("Supplemental/Baskerville", 2)


@cache
def font(face, size):
    name, index = face
    return ImageFont.truetype(f"/System/Library/Fonts/{name}.ttc", size, index)


class Page:
    """Collect text in reading order. Join table cells with one space."""

    def __init__(self, w, h, paper, ink):
        self.image = Image.new("RGB", (w, h), paper)
        self.draw = ImageDraw.Draw(self.image)
        self.ink = ink
        self.lines = []

    def row(self, y, cells, face, size, color=None):
        last = 0
        words = []
        for x, text, align in cells:
            style = {"font": font(face, size), "anchor": align + "s"}
            left, top, right, bottom = self.draw.textbbox((x, y), text, **style)
            assert last <= left and right < self.image.width, text
            assert 0 < top and bottom < self.image.height, text
            last = right + 5
            self.draw.text((x, y), text, color or self.ink, **style)
            words.append(text)
        self.lines.append(" ".join(words))

    def line(self, x, y, text, face, size, color=None, align="l"):
        self.row(y, [(x, text, align)], face, size, color)

    def block(self, x, y, lines, face, size, step, color=None):
        for i, line in enumerate(lines):
            self.line(x, y + i * step, line, face, size, color)

    def rule(self, x1, x2, y, color=None, width=1):
        self.draw.line((x1, y, x2, y), color or self.ink, width)

    def save(self, slug, title, challenge, fields):
        reference = "\n".join(self.lines)
        assert len(reference.split()) <= 120, slug
        for value in fields.values():
            assert reference.count(value) == 1, value
        image = f"images/{slug}.png"
        self.image.save(CORE / image)
        return {
            "id": slug,
            "title": title,
            "challenge": challenge,
            "image": image,
            "reference": reference,
            "fields": fields,
        }


def notice():
    blue = "#164cc1"
    p = Page(900, 924, "white", "#152238")
    # Three folded sheets form the archive mark.
    for i in range(3):
        x = 72 + 21 * i
        p.draw.polygon([(x, 98), (x, 58), (x + 16, 50), (x + 16, 90)], blue)
    p.line(155, 87, "Bracken Street Archive", ROUND, 32, blue)
    p.rule(72, 828, 139, blue, 3)
    p.line(72, 226, "Reading room notice", BOLD, 59)
    p.line(73, 285, "14 April 2026", SANS, 29)
    p.block(
        73,
        393,
        [
            "The west reading room will reopen on Monday,",
            "20 April at 9 am. Please use the garden entrance",
            "while repairs continue on the main stairs.",
        ],
        SANS,
        32,
        48,
    )
    p.block(
        73,
        590,
        [
            "Collect reserved maps at desk four. Bring your",
            "reader card and the slip from your last visit.",
        ],
        SANS,
        32,
        48,
    )
    p.line(73, 758, "Visitor Services", BOLD, 31)
    p.rule(72, 828, 811, "#b7c8e8", 2)
    p.line(73, 865, "Notice BS-284", ROUND, 25, blue)
    return p.save(
        "notice",
        "Reading room notice",
        "Transcribe a clean single column with a date and notice number.",
        {
            "Archive": "Bracken Street Archive",
            "Reopening": "20 April at 9 am",
            "Entrance": "garden entrance",
            "Pickup": "maps at desk four",
            "Notice number": "Notice BS-284",
        },
    )


def receipt():
    p = Page(720, 1020, "#f8f5e9", "#494843")
    p.line(360, 90, "PINE & PAIL", CODE, 54, align="m")
    p.line(360, 139, "18 ALDER WHARF", TYPE, 33, align="m")
    p.line(360, 189, "07/18/26 16:08", MONO, 29, align="m")
    for y in (225, 541, 713, 878):
        for x in range(60, 652, 25):
            p.rule(x, x + 13, y, width=3)
    for i, (label, price) in enumerate(
        [
            ("2 RYE ROLLS", "3.90"),
            ("1 FIG JAM", "8.05"),
            ("3 LEMONS", "2.07"),
            ("1 OLIVE OIL", "18.80"),
            ("BOTTLE CREDIT", "-0.50"),
        ]
    ):
        p.row(287 + 54 * i, [(60, label, "l"), (660, price, "r")], TYPE, 35)
    for y, label, price in [
        (605, "SUBTOTAL", "32.32"),
        (665, "TAX 6.25%", "2.02"),
        (780, "TOTAL", "$34.34"),
        (840, "CASH", "40.00"),
        (944, "CHANGE", "5.66"),
    ]:
        p.row(y, [(60, label, "l"), (660, price, "r")], CODE if y == 780 else TYPE, 38)
    # A worn thermal print head leaves unevenly faded vertical bands.
    fade = Image.new("L", p.image.size)
    streak = ImageDraw.Draw(fade)
    rng = Random(2791)
    for x in range(720):
        amount = sum(max(0, 110 - 2 * abs(x - c)) for c in (95, 415, 602))
        streak.line((x, 0, x, 1019), amount + rng.randrange(55))
    p.image.paste("#f8f5e9", (0, 0, 720, 1020), fade)
    p.image = p.image.filter(ImageFilter.GaussianBlur(0.7)).rotate(
        3.6, Image.Resampling.BICUBIC, expand=True, fillcolor="#dad7cc"
    )
    return p.save(
        "receipt",
        "Faded market receipt",
        "Recover decimal points and a negative credit from skewed thermal print.",
        {
            "Oil": "1 OLIVE OIL 18.80",
            "Credit": "BOTTLE CREDIT -0.50",
            "Tax": "TAX 6.25% 2.02",
            "Total": "TOTAL $34.34",
            "Change": "CHANGE 5.66",
        },
    )


def invoice():
    green = "#006858"
    p = Page(976, 895, "#f9fcfb", "#102e2d")
    p.draw.rectangle((0, 0, 975, 112), green)
    p.row(
        74, [(48, "RIDGE PRINT WORKS", "l"), (928, "INVOICE", "r")], BOLD, 38, "white"
    )
    p.row(182, [(50, "Bill to Moss Hall", "l"), (926, "INV-06182", "r")], ROUND, 31)
    p.row(230, [(50, "Order MH-7206", "l"), (926, "26 May 2026", "r")], SANS, 25)
    p.draw.rectangle((46, 283, 930, 335), "#d8ebe5")
    rows = [
        ("Code", "Description", "Qty", "Unit", "Amount"),
        ("C-073", "Field guides", "128", "8.15", "1,043.20"),
        ("C-037", "Foldout maps", "182", "1.58", "287.56"),
        ("M-604", "Matte covers", "128", "1.85", "236.80"),
        ("M-640", "Matte inserts", "182", "0.85", "154.70"),
        ("A-106", "Wire binding", "128", "0.58", "74.24"),
        ("A-160", "Proof sets", "3", "18.50", "55.50"),
    ]
    for i, (sku, name, qty, unit, amount) in enumerate(rows):
        y = 318 + 50 * i
        p.row(
            y,
            [
                (58, sku, "l"),
                (218, name, "l"),
                (548, qty, "r"),
                (704, unit, "r"),
                (918, amount, "r"),
            ],
            CODE if i == 0 else MONO,
            25,
        )
        p.rule(46, 930, y + 17, "#b7cdc7")
    p.row(692, [(500, "Subtotal", "l"), (918, "1,852.00", "r")], MONO, 25)
    p.row(734, [(500, "Deposit", "l"), (918, "-400.00", "r")], MONO, 25)
    p.rule(46, 930, 765, green, 3)
    p.row(830, [(50, "Balance due", "l"), (918, "USD 1,452.00", "r")], BOLD, 37, green)
    return p.save(
        "invoice",
        "Print shop invoice",
        "Keep similar item codes paired with the correct quantities and prices.",
        {
            "Invoice": "INV-06182",
            "Guides": "C-073 Field guides 128 8.15 1,043.20",
            "Inserts": "M-640 Matte inserts 182 0.85 154.70",
            "Binding": "A-106 Wire binding 128 0.58 74.24",
            "Deposit": "Deposit -400.00",
            "Balance": "USD 1,452.00",
        },
    )


def columns():
    rust = "#ab3b22"
    p = Page(1010, 908, "#f8f4e9", "#242421")
    p.row(
        69,
        [(53, "OBSERVATORY LETTERS", "l"), (957, "AUTUMN 2026", "r")],
        ROUND,
        24,
        rust,
    )
    p.rule(53, 957, 93, rust, 3)
    p.line(505, 206, "The sound of rain", DISPLAY, 106, align="m")
    p.line(505, 268, "Field notes from the upper valley", ITALIC, 40, rust, "m")
    p.rule(53, 957, 314)
    p.draw.line((505, 351, 505, 784), "#aea796", 2)
    p.block(
        53,
        379,
        [
            "Before sunrise we set three",
            "tin bowls along the ridge.",
            "One sat under a fir tree, one",
            "on bare rock and the last at",
            "the edge of a shallow pool.",
        ],
        ROMAN,
        31,
        43,
    )
    p.block(
        53,
        636,
        [
            "The first drops fell at 6:17.",
            "We expected the open bowl",
            "to ring first. Instead, a soft",
            "tapping came from the",
        ],
        ROMAN,
        31,
        43,
    )
    p.block(
        547,
        379,
        [
            "trees. Fog had gathered on",
            "the needles overnight and",
            "now ran down the branches",
            "in slow, heavy drops.",
        ],
        ROMAN,
        31,
        43,
    )
    p.block(
        547,
        594,
        [
            "By seven the rain was so",
            "loud that we could barely",
            "hear each other. All three",
            "bowls held the same depth",
            "of water by noon.",
        ],
        ROMAN,
        31,
        43,
    )
    p.rule(53, 957, 824)
    p.line(505, 874, "VALLEY SERIES / 08", ROUND, 22, rust, "m")
    return p.save(
        "columns",
        "Observatory letters",
        "Follow the story down the left column before continuing at the top right.",
        {
            "Series": "OBSERVATORY LETTERS",
            "Location": "edge of a shallow pool.",
            "Time": "first drops fell at 6:17.",
            "Column break": "came from the\ntrees.",
            "Weather": "slow, heavy drops.",
            "Closing": "of water by noon.",
        },
    )


def menu():
    plum = "#682343"
    p = Page(820, 1030, "#fffbf1", "#36212d")
    p.draw.rectangle((24, 24, 795, 1005), outline=plum, width=2)
    p.draw.rectangle((32, 32, 787, 997), outline=plum)
    p.line(410, 142, "Café Églantine", ITALIC, 90, plum, "m")
    p.line(410, 201, "WINTER SUPPER", ROUND, 24, plum, "m")
    for i, (name, price, note) in enumerate(
        [
            ("Chèvre chaud", "€8.50", "Toasted sourdough, pear and honey"),
            ("Sautéed plaice", "€21.75", "Béarnaise sauce and baby potatoes"),
            ("Wild mushroom pâté", "€9.25", "Walnut oil and cornichons"),
            ("Crème brûlée", "€6.80", "Vanilla custard with orange zest"),
            ("Café noisette", "€3.40", "Espresso with a dash of milk"),
        ]
    ):
        y = 322 + 128 * i
        p.row(y, [(88, name, "l"), (732, price, "r")], SERIF, 40, plum)
        p.line(88, y + 43, note, ROMAN, 28)
    for y in (248, 920):
        p.rule(88, 392, y, plum)
        p.rule(428, 732, y, plum)
        p.draw.polygon([(410, y - 8), (418, y), (410, y + 8), (402, y)], plum)
    return p.save(
        "menu",
        "Winter supper menu",
        "Keep the accents in dish names and the euro sign beside each price.",
        {
            "Restaurant": "Café Églantine",
            "Starter": "Chèvre chaud €8.50",
            "Fish": "Sautéed plaice €21.75",
            "Sauce": "Béarnaise sauce",
            "Dessert": "Crème brûlée €6.80",
            "Coffee": "Café noisette €3.40",
        },
    )


def inventory():
    saw = "#ffc543"
    p = Page(904, 751, "#f2f3ed", "#161d1d")
    p.draw.rectangle((0, 0, 903, 155), saw)
    p.line(50, 102, "TOOL CRIB", HEAVY, 77)
    for x in range(590, 795, 48):
        p.draw.polygon([(x, 114), (x + 23, 114), (x + 58, 39), (x + 35, 39)], p.ink)
    p.line(52, 249, "Digital level", BOLD, 49)
    p.line(54, 305, "CALIBRATION RECORD", ROUND, 25)
    for i, (key, code) in enumerate(
        [
            ("Asset ID", "TI-10O8-B85S"),
            ("Serial", "0OI1-5SZ2-G6Q9"),
            ("Firmware", "v1.0.7-bI1l"),
            ("Gauge", "L0-O1-I7-01"),
            ("Seal", "8B5S-Z2Q0"),
        ]
    ):
        y = 395 + 71 * i
        p.rule(52, 852, y - 47, "#969d96", 2)
        p.row(y, [(55, key, "l"), (383, code, "l")], MONO, 34)
    return p.save(
        "inventory",
        "Equipment record",
        "Distinguish zero from O, one from I and lowercase l, and five from S.",
        {
            "Asset": "Asset ID TI-10O8-B85S",
            "Serial": "Serial 0OI1-5SZ2-G6Q9",
            "Firmware": "Firmware v1.0.7-bI1l",
            "Gauge": "Gauge L0-O1-I7-01",
            "Seal": "Seal 8B5S-Z2Q0",
        },
    )


def terms():
    slate = "#48546d"
    p = Page(918, 924, "#fefefe", "#232637")
    p.line(70, 80, "LAUREL COURT STUDIOS", ROUND, 25, slate)
    p.rule(70, 848, 109, slate, 2)
    p.line(70, 196, "Studio hire agreement", SERIF, 58)
    p.line(70, 251, "Schedule A / Booking LC-9024", SANS, 30, slate)
    p.line(70, 355, "1. Access", BOLD, 29)
    p.block(
        70,
        405,
        [
            "The hirer may use Studio 3 on 18 June 2026 from 08:30 to",
            "17:00. Return both keys to reception before leaving.*",
        ],
        ROMAN,
        28,
        43,
    )
    p.line(70, 538, "2. Fees", BOLD, 29)
    p.block(
        70,
        588,
        [
            "The day rate is £420.00 including equipment. A deposit",
            "of £105.00 secures the booking. Late fees may apply.**",
        ],
        ROMAN,
        28,
        43,
    )
    p.rule(70, 848, 731, slate)
    p.block(
        70,
        767,
        [
            "* A replacement key costs £16.75 per copy. Report a lost key within 24 hours to avoid a lock change.",
            "** After a 12-minute grace period, each additional 15 minutes costs £18.95, capped at £113.70 per day.",
            "The hirer may dispute charges in writing within 7 working days. Quote clause 4(b) and the booking number.",
        ],
        SANS,
        15,
        25,
        slate,
    )
    p.line(70, 874, "Revision 3.2 / Effective 01 May 2026", MONO, 15, slate)
    return p.save(
        "terms",
        "Studio hire agreement",
        "Read the small contractual footnotes without losing exceptions or fee limits.",
        {
            "Booking": "Booking LC-9024",
            "Deposit": "£105.00",
            "Key cost": "£16.75 per copy",
            "Grace period": "12-minute grace period",
            "Daily limit": "capped at £113.70 per day",
            "Dispute": "clause 4(b)",
        },
    )


def parcel():
    p = Page(976, 758, "#fffefa", "#121212")
    p.draw.rectangle((25, 25, 950, 732), outline=p.ink, width=5)
    p.draw.rectangle((25, 25, 950, 154), p.ink)
    p.row(112, [(63, "NORTHLINE", "l"), (912, "GROUND", "r")], HEAVY, 68, "white")
    p.line(65, 218, "DELIVER TO", BOLD, 27)
    p.block(
        62,
        286,
        [
            "LARCH DEPOT",
            "BAY 07 / WEST YARD",
            "16 TIMBER ROW",
        ],
        BOLD,
        48,
        60,
    )
    p.draw.line((664, 154, 664, 450), p.ink, 4)
    p.line(806, 230, "ROUTE", BOLD, 29, align="m")
    p.line(806, 364, "K24", HEAVY, 115, align="m")
    p.rule(25, 950, 450, width=4)
    p.row(506, [(64, "BOX 2 OF 5", "l"), (914, "12.60 KG", "r")], CODE, 35)
    p.rule(25, 950, 537, width=4)
    # Decorative bars, with a human-readable tracking code on its own line.
    rng = Random(246)
    x = 110
    while x < 864:
        width = rng.choice((2, 4, 6, 8))
        p.draw.rectangle((x, 565, x + width - 1, 647), p.ink)
        x += width + rng.choice((2, 4, 6))
    p.line(488, 700, "NL-7041-3368-52", CODE, 35, align="m")
    p.image = p.image.transpose(Image.Transpose.ROTATE_270)
    return p.save(
        "parcel",
        "Sideways shipping label",
        "Read the label in its upright order despite a clockwise quarter turn.",
        {
            "Depot": "LARCH DEPOT",
            "Destination": "BAY 07 / WEST YARD",
            "Route": "K24",
            "Box": "BOX 2 OF 5",
            "Weight": "12.60 KG",
            "Tracking": "NL-7041-3368-52",
        },
    )


if __name__ == "__main__":
    (CORE / "images").mkdir(parents=True, exist_ok=True)
    cases = [
        notice(),
        receipt(),
        invoice(),
        columns(),
        menu(),
        inventory(),
        terms(),
        parcel(),
    ]
    (CORE / "manifest.json").write_text(
        json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
