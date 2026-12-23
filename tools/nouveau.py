"""The VINYLZ word: art-nouveau letters drawn from our own flared strokes (no font, nothing traced). Units: letter height 100.
Each stroke is a smooth curve through its points with a width at every point, so stems pinch at the waist and swell at the
feet; (x, y, r) balls finish the curls. MIT, (c) 2026 GreasyCratez."""
import math

from PIL import Image, ImageDraw

# letter -> (advance, [strokes], [balls]); a stroke is [(x, y, width), ...]
GLYPHS = {
    "V": (58, [[(13, 27, 2.5), (4, 25, 3.5), (0, 14, 4.5), (6, 3, 6), (16, 5, 9), (23, 26, 12.5), (29, 62, 13), (34, 101, 6)],
               [(33.4, 101, 6), (39, 70, 4.5), (45, 36, 4.2), (50, 14, 5), (57, -1, 9.5)]], [(13, 25.5, 4.2)]),
    "I": (15, [[(7.5, -1, 17), (7.5, 9, 10.5), (7.5, 30, 7.5), (7.5, 62, 8.5), (7.5, 88, 12), (7.5, 101, 20)]], []),
    "N": (54, [[(6, -1, 15), (6, 9, 8.5), (6, 40, 5.5), (6, 76, 6.5), (6, 91, 9), (6, 101, 17)],
               [(5, 0, 7), (13, 20, 12), (27, 60, 13.5), (41, 101, 6)],
               [(41.2, 101, 5.5), (41, 66, 5), (41, 32, 6), (44, 9, 6), (53, 0, 5), (60, 8, 3.6), (54, 17, 2.6)]], [(54.5, 15.5, 4.2)]),
    "Y": (50, [[(4, -1, 17), (4.6, 12, 11), (8, 34, 9), (18, 49, 8), (30, 47, 6), (41, 32, 4)],
               [(43, -1, 17), (42.6, 10, 10), (42, 42, 7), (41, 72, 8), (34, 94, 7.5), (22, 101, 5.5), (12, 93, 4), (16, 83, 2.6)]],
          [(16.5, 84.5, 4.2)]),
    "L": (46, [[(8, -1, 18), (8, 9, 10.5), (7, 34, 7), (6.6, 68, 7.5), (5, 98, 12)],
               [(-1, 98, 7), (12, 94, 9.5), (26, 98.5, 10), (39, 94, 6), (45, 82, 4), (39, 75, 2.6)]], [(39.4, 76.6, 4.2)]),
    "Z": (58, [[(8, 27, 2.5), (0, 20, 3.5), (3, 7, 5.5), (15, 2.5, 8), (31, 6.5, 9), (52, 1, 6)],
               [(53, -1, 7), (41, 26, 8.5), (25, 62, 12), (4, 99, 11)],
               [(-1, 99, 8), (17, 94, 10.5), (36, 99, 10.5), (53, 100, 7), (64, 89, 4.2), (60, 77, 3), (53.5, 78.5, 2.6)]], [(8.2, 25.4, 4.2), (54.6, 79, 4.2)]),
}


def _curve(pts, n=26):
    """Centripetal Catmull-Rom through (x, y, w) points."""
    p = [tuple(2 * a - b for a, b in zip(pts[0], pts[1]))] + list(pts) + [tuple(2 * a - b for a, b in zip(pts[-1], pts[-2]))]
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        ts = [0.0]
        for u, v in ((a, b), (b, c), (c, d)):
            ts.append(ts[-1] + max(1e-3, math.hypot(u[0] - v[0], u[1] - v[1])) ** .5)
        for k in range(n + (i == len(p) - 3)):
            t = ts[1] + (ts[2] - ts[1]) * k / n
            q = []
            for j in range(3):
                L = lambda u, v, s, e: u + (v - u) * (t - s) / (e - s)  # noqa: E731
                a1, a2, a3 = L(a[j], b[j], ts[0], ts[1]), L(b[j], c[j], ts[1], ts[2]), L(c[j], d[j], ts[2], ts[3])
                q.append(L(L(a1, a2, ts[0], ts[2]), L(a2, a3, ts[1], ts[3]), ts[1], ts[2]))
            out.append((q[0], q[1], max(2.0, q[2])))
    return out


def outline(stroke):
    c = _curve(stroke)
    left, right = [], []
    for i, (x, y, w) in enumerate(c):
        a, b = c[max(0, i - 1)], c[min(len(c) - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        m = math.hypot(dx, dy) or 1
        nx, ny = -dy / m * w / 2, dx / m * w / 2
        left.append((x + nx, y + ny))
        right.append((x - nx, y - ny))
    return c, left, right


KERN = {"NY": 6, "LZ": -8, "VI": -2}


def word_mask(word, h, scale, gap=11, fit=lambda u: (0.0, 1.0), pad=8, grow=0.0):
    """An "L" mask of the word at `scale` pixels per page px, h page px high. fit(u) = (top, bottom) of the letters as parts of
    h at u = 0..1 along the word (the envelope). Returns (mask, width, pad) in page px."""
    tot = sum(GLYPHS[c][0] for c in word) + gap * (len(word) - 1) + sum(KERN.get(word[i:i + 2], 0) for i in range(len(word) - 1))
    k = h / 100.0
    S = 3
    im = Image.new("L", (int((tot * k + 2 * pad) * scale * S), int((h + 2 * pad) * scale * S)), 0)
    d = ImageDraw.Draw(im)

    def at(x, y):
        a, b = fit(min(1, max(0, x / tot)))
        return (x * k + pad) * scale * S, (h * (a + (b - a) * y / 100) + pad) * scale * S
    x0 = 0
    for i, c in enumerate(word):
        adv, strokes, balls = GLYPHS[c]
        for st in strokes:
            st = [(x, y, w + grow) for x, y, w in st]
            cen, lf, rt = outline(st)
            for j in range(len(lf) - 1):                                  # quads, so tight curls never cancel out
                d.polygon([at(x0 + p[0], p[1]) for p in (lf[j], lf[j + 1], rt[j + 1], rt[j])], fill=255)
            for x, y, w in cen[2:-2]:                                     # round joints, but never past the flat ends
                if min(math.hypot(x - cen[0][0], y - cen[0][1]), math.hypot(x - cen[-1][0], y - cen[-1][1])) < w * .9:
                    continue
                r = w / 2 * k * scale * S * .985
                px, py = at(x0 + x, y)
                d.ellipse([px - r, py - r, px + r, py + r], fill=255)
        for x, y, r in balls:
            r = (r + grow / 2) * k * scale * S
            px, py = at(x0 + x, y)
            d.ellipse([px - r, py - r, px + r, py + r], fill=255)
        x0 += adv + gap + KERN.get(word[i:i + 2], 0)
    return im.resize((im.width // S, im.height // S), Image.LANCZOS), tot * k, pad


if __name__ == "__main__":
    import sys
    m, w, _ = word_mask("VINYLZ", 74, 4, fit=lambda u: (.10 - .10 * abs(2 * u - 1) ** 1.6, .86 + .14 * abs(2 * u - 1) ** 1.6))
    bg = Image.new("RGB", m.size, (24, 24, 26))
    bg.paste((236, 206, 140), (0, 0), m)
    bg.save(sys.argv[1])
    print(w)
