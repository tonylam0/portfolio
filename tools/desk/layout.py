ROOM = ["wall", "floor", "desk", "window", "credit", "curtain", "igor", "kungfu", "goals", "photo", "ripped", "tape", "egg1", "egg2", "egg3"]
BOOKS = [
    ("vagabond", 0.146, 0.222, 0.042, 4, 0.000),
    ("goggins", 0.152, 0.229, 0.029, -9, 0.007),
    ("vinland", 0.140, 0.203, 0.036, 7, -0.006),
    ("1984", 0.129, 0.198, 0.022, -13, 0.010),
    ("frankenstein", 0.132, 0.202, 0.020, 2, -0.004),
    ("kingdom", 0.127, 0.190, 0.019, -21, 0.008),
]
READING = ("crime", 0.129, 0.198, 0.036)

KEY_ROWS = [
    [(1, x) for x in ["esc"] + [f"F{n}" for n in range(1, 13)] + [""]],
    [(1, x) for x in ["~`", "!1", "@2", "#3", "$4", "%5", "^6", "&7", "*8", "(9", ")0", "_-", "+="]] + [(1.5, "delete")],
    [(1.5, "tab")] + [(1, x) for x in "QWERTYUIOP"] + [(1, "{["), (1, "}]"), (1, "|\\")],
    [(1.75, "caps lock")] + [(1, x) for x in "ASDFGHJKL"] + [(1, ":;"), (1, "\"'"), (1.75, "return")],
    [(2.25, "shift")] + [(1, x) for x in "ZXCVBNM"] + [(1, "<,"), (1, ">."), (1, "?/"), (2.25, "shift")],
    [(1, "fn"), (1, "control"), (1, "option"), (1.25, "command"), (5, ""), (1.25, "command"), (1, "option"), (1, "left"), (1, "updown"), (1, "right")],
]
KEY_AREA = (-.138, .138, -.0305, .082)


def keycaps():
    y = KEY_AREA[3]
    for i, row in enumerate(KEY_ROWS):
        high = .0095 if i == 0 else .0163
        unit = .276 / sum(w for w, _ in row); x = KEY_AREA[0]
        for k, (w, name) in enumerate(row):
            wide = w * unit; half = high / 2 - .0003; low = y - high + half / 2
            if name == "updown":
                yield x + wide / 2, y - half / 2, wide - .0026, half, "up", i, k
                yield x + wide / 2, low, wide - .0026, half, "down", i, k
            elif name in ("left", "right"):
                yield x + wide / 2, low, wide - .0026, half, name, i, k
            else:
                yield x + wide / 2, y - high / 2, wide - .0026, high, name, i, k
            x += wide
        y -= high + .0027
