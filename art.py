"""3-D eye on black: veined eyeball, lashes, gaze, blinks, blood."""
import math
import random
from functools import lru_cache

import cairo

from patterns import INK, STYLES, TAU, circle, clamp, smooth, tomoe

AWAKEN = 4.0  # seconds: tomoe turn into the Mangekyo

# (time, x, y): where the eye looks; -1 is far left, 1 far right
GAZE = [(0, 0, 0), (7.0, -1, 0), (8.8, 1, 0), (10.6, 0, 0), (14.5, -0.9, 0.2),
        (16.0, -0.35, -0.2), (17.4, 0, 0), (20.5, 1, 0.1), (22.6, -1, 0.05),
        (24.4, 0, 0), (29.0, 0.7, -0.3), (30.2, 0, 0)]
GAZE_FROM, GAZE_PERIOD = 6.0, 28.0
BLINKS = [8.0, 12.4, 12.8, 18.9, 23.3, 27.6, 32.5]  # (12.4, 12.8) is a double
BLINK_FROM, BLINK_PERIOD = 7.0, 29.0


def loop(t, start, period):
    return t if t < start else start + (t - start) % period


def gaze(t):
    """Quick jumps between fixations, the way real eyes move."""
    t = loop(t, GAZE_FROM, GAZE_PERIOD)
    x = y = 0.0
    for when, nx, ny in GAZE:
        if t < when:
            break
        k = smooth((t - when) / 0.22)
        x, y = x + (nx - x) * k, y + (ny - y) * k
    return x, y


def openness(t):
    o = smooth((t - 0.8) / 1.6)
    p = loop(t, BLINK_FROM, BLINK_PERIOD)
    for b in BLINKS:
        d = p - b
        if 0 <= d < 0.09:
            o *= 1 - smooth(d / 0.09)  # lids snap shut ...
        elif 0.09 <= d < 0.34:
            o *= smooth((d - 0.09) / 0.25)  # ... and open more slowly
    return o


# ------------------------------------------------------------- geometry

def bezier(p, u):
    v = 1 - u
    return tuple(v**3 * p[0][i] + 3 * v * v * u * p[1][i]
                 + 3 * v * u * u * p[2][i] + u**3 * p[3][i] for i in (0, 1))


def lids(hw, o, gx):
    """Upper and lower lid curves, both running left to right."""
    lid = hw * 0.62
    top = lid * (0.86 * o - 0.20 * (1 - o))
    low = lid * (0.74 * o + 0.20 * (1 - o))
    left, right = (-hw, hw * 0.05), (hw, -hw * 0.07)
    upper = (left, (-hw * (0.55 - 0.12 * gx), -top),
             (hw * (0.35 + 0.12 * gx), -top * 1.06), right)
    lower = (left, (-hw * 0.45, low * 1.05), (hw * 0.45, low), right)
    return upper, lower


def eye_path(cr, upper, lower):
    cr.new_path()
    cr.move_to(*upper[0])
    cr.curve_to(*upper[1], *upper[2], *upper[3])
    cr.curve_to(*lower[2], *lower[1], *lower[0])
    cr.close_path()


# ------------------------------------------------------------- helpers

def soft(cr, x, y, rx, ry, rgb, alpha):
    """A feathered elliptical dab of light or shadow."""
    cr.save()
    cr.translate(x, y)
    cr.scale(rx, ry)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    g.add_color_stop_rgba(0, *rgb, alpha)
    g.add_color_stop_rgba(0.6, *rgb, alpha * 0.5)
    g.add_color_stop_rgba(1, *rgb, 0)
    cr.set_source(g)
    circle(cr, 0, 0, 1)
    cr.fill()
    cr.restore()


def blurred_stroke(cr, path, width, rgb, alpha):
    for i in range(14):
        path()
        cr.set_line_width(width * (2.8 - i * 0.18))
        cr.set_source_rgba(*rgb, alpha * 0.11)
        cr.stroke()


def hair(cr, p, ctrl, tip, width):
    """A single tapered hair."""
    x, y = p
    cr.move_to(x - width, y)
    cr.curve_to(ctrl[0] - width * 0.5, ctrl[1], *tip, *tip)
    cr.curve_to(*tip, ctrl[0] + width * 0.5, ctrl[1], x + width, y)
    cr.close_path()
    cr.fill()


# ------------------------------------------------------- cached layers

def layer(w, h):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(surf)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    return surf, cr


def vessel(cr, rng, x, y, angle, length, width, rgb, alpha, depth=0):
    """A curving blood vessel that tapers and forks, filled so it has no beads."""
    n = 22
    pts, kink = [(x, y)], 0.0
    for _ in range(n):
        kink = kink * 0.55 + rng.gauss(0, 0.30)  # meander, not jitter
        a = angle + kink
        x, y = x + length / n * math.cos(a), y + length / n * math.sin(a)
        pts.append((x, y))

    for spread, opacity in ((2.8, 0.16), (1.0, 1.0)):  # bleed, then core
        left, right = [], []
        for i, (px, py) in enumerate(pts):
            qx, qy = pts[min(i + 1, n)]
            ox, oy = pts[max(i - 1, 0)]
            tx, ty = qx - ox, qy - oy
            norm = math.hypot(tx, ty) or 1
            half = (width * (1 - i / n) ** 0.8 + 0.5) * spread / 2
            left.append((px - ty / norm * half, py + tx / norm * half))
            right.append((px + ty / norm * half, py - tx / norm * half))
        cr.new_path()
        for p in left + right[::-1]:
            cr.line_to(*p)
        cr.close_path()
        cr.set_source_rgba(*rgb, alpha * opacity)
        cr.fill()

    if depth < 3:
        for i in range(4, n - 3, 5):
            if rng.random() < 0.65:
                heading = math.atan2(pts[i + 1][1] - pts[i][1],
                                     pts[i + 1][0] - pts[i][0])
                vessel(cr, rng, *pts[i],
                       heading + rng.choice([-1, 1]) * rng.uniform(0.5, 1.1),
                       length * rng.uniform(0.35, 0.55),
                       width * (1 - i / n) * 0.65, rgb, alpha * 0.9,
                       depth + 1)


def veins(cr, hw, seed, count, alpha):
    rng = random.Random(seed)
    for i in range(count):
        side = -1 if i % 2 else 1
        y = rng.uniform(-0.36, 0.36) * hw
        x = side * hw * (1.04 - abs(y) / hw * 1.35)
        aim = math.atan2(-y * 0.45, -x) + rng.gauss(0, 0.35)
        deep = rng.random() < 0.3  # deeper veins look wider, bluer, fainter
        vessel(cr, rng, x, y, aim, hw * rng.uniform(0.28, 0.66),
               hw * rng.uniform(0.006, 0.013),
               (0.46, 0.14, 0.24) if deep else (0.68, 0.03, 0.04),
               alpha * (0.55 if deep else 1.0))
    for _ in range(count * 3):  # hair-fine capillaries near the corners
        side = rng.choice([-1, 1])
        x = side * hw * rng.uniform(0.55, 0.95)
        y = rng.gauss(0, hw * 0.10) * (1.1 - abs(x) / hw)
        vessel(cr, rng, x, y, rng.uniform(0, TAU), hw * rng.uniform(0.04, 0.11),
               hw * 0.0025, (0.72, 0.08, 0.08), alpha * 0.8, depth=3)


def eye_layer(hw, wide=1.0):
    """A surface the size of the eye, with the origin in its middle."""
    surf, cr = layer(int(2 * hw * wide) + 4, int(hw * 0.62 * 2.1))
    cr.translate(surf.get_width() // 2, surf.get_height() // 2)
    return surf, cr


def ellipse_gradient(cr, x, y, rx, ry, stops, focus=(0, 0)):
    """Paint everything with an elliptical radial gradient."""
    cr.save()
    cr.translate(x, y)
    cr.scale(rx, ry)
    g = cairo.RadialGradient(*focus, 0, 0, 0, 1)
    for stop in stops:
        g.add_color_stop_rgba(*stop)
    cr.set_source(g)
    cr.paint()
    cr.restore()


@lru_cache(maxsize=4)
def sclera(hw):
    """Colour of the eye white before any lighting: ivory, blotchy, pink."""
    surf, cr = eye_layer(hw)
    lid = hw * 0.62
    ellipse_gradient(cr, 0, 0, hw * 1.05, lid * 1.20,
                     [(0, 0.96, 0.94, 0.90, 1), (0.55, 0.93, 0.87, 0.83, 1),
                      (0.85, 0.83, 0.60, 0.57, 1), (1, 0.66, 0.34, 0.33, 1)])
    rng = random.Random(19)
    for _ in range(420):  # uneven tissue
        x, y = rng.uniform(-hw, hw), rng.uniform(-lid * 0.8, lid * 0.8)
        edge = abs(x) / hw
        tone = rng.choice([(0.86, 0.45, 0.44), (0.88, 0.76, 0.55),
                           (0.62, 0.62, 0.70), (1.0, 0.98, 0.96)])
        r = hw * rng.uniform(0.015, 0.10)
        soft(cr, x, y, r * 1.7, r, tone, 0.07 + 0.14 * edge)
    return surf


@lru_cache(maxsize=8)
def vein_layer(hw, bloodshot):
    """Veins on their own layer, so they can roll with the eyeball."""
    surf, cr = eye_layer(hw, 1.35)
    cr.scale(1.18, 1)
    if bloodshot:
        veins(cr, hw, 23, 26, 0.85)
    else:
        veins(cr, hw, 11, 18, 0.55)
    return surf


@lru_cache(maxsize=3)
def veined(hw, dx, dy):
    surf, cr = eye_layer(hw)
    blit(cr, sclera(hw))
    cr.translate(dx, dy)
    blit(cr, vein_layer(hw, True))
    return surf


@lru_cache(maxsize=4)
def ball_shade(hw):
    """Per-pixel light on a sphere: shadow side, terminator and wet gloss."""
    surf, cr = eye_layer(hw)
    W, H = surf.get_width(), surf.get_height()
    gw = 300
    gh = round(gw * H / W)
    lid = hw * 0.62
    lx, ly, lz = -0.42, -0.50, 0.76  # lamp: up and to the left
    hn = math.sqrt(lx * lx + ly * ly + (lz + 1) ** 2)
    hx, hy, hz = lx / hn, ly / hn, (lz + 1) / hn
    data = bytearray(gw * gh * 4)
    for j in range(gh):
        for i in range(gw):
            nx = ((i + 0.5) / gw - 0.5) * W / (hw * 1.06)
            ny = ((j + 0.5) / gh - 0.5) * H / (lid * 1.02)
            r2 = nx * nx + ny * ny
            if r2 > 0.985:
                k = math.sqrt(0.985 / r2)
                nx, ny, r2 = nx * k, ny * k, 0.985
            nz = math.sqrt(1 - r2)
            diffuse = max(0.0, nx * lx + ny * ly + nz * lz)
            light = min(1.0, (0.10 + 0.98 * diffuse) * (0.30 + 0.70 * nz ** 0.55))
            dark = min(0.96, (1 - light) * 1.04)
            # shadows are blood-warm at the edge of light, cold-black beyond
            warm = math.exp(-((light - 0.45) / 0.22) ** 2)
            sr, sg, sb = 0.07 + 0.22 * warm, 0.01 + 0.01 * warm, 0.03
            ndh = max(0.0, nx * hx + ny * hy + nz * hz)
            gloss = 0.85 * ndh ** 90 + 0.16 * ndh ** 14
            # faint light bounced up from the lower lid
            gloss += 0.20 * max(0.0, ny) ** 2 * nz ** 0.4
            gloss = min(1.0, gloss)
            a = gloss + dark * (1 - gloss)
            p = (j * gw + i) * 4  # premultiplied BGRA
            data[p] = int(255 * (gloss * 0.95 + sb * dark * (1 - gloss)))
            data[p + 1] = int(255 * (gloss * 0.95 + sg * dark * (1 - gloss)))
            data[p + 2] = int(255 * (gloss + sr * dark * (1 - gloss)))
            data[p + 3] = int(255 * a)
    small = cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32,
                                               gw, gh, gw * 4)
    cr.save()
    cr.translate(-W / 2, -H / 2)
    cr.scale(W / gw, H / gh)
    cr.set_source_surface(small, 0, 0)
    cr.get_source().set_extend(cairo.EXTEND_PAD)
    cr.paint()
    cr.restore()
    return surf


def blit(cr, surf, alpha=1.0):
    """Paint a cached surface centred on the origin."""
    cr.save()
    cr.set_source_surface(surf, -(surf.get_width() // 2),
                          -(surf.get_height() // 2))
    cr.rectangle(-(surf.get_width() // 2), -(surf.get_height() // 2),
                 surf.get_width(), surf.get_height())
    cr.clip()
    cr.paint_with_alpha(alpha)
    cr.restore()


@lru_cache(maxsize=4)
def iris_texture(R):
    size = int(R * 2) + 4
    surf, cr = layer(size, size)
    rng = random.Random(3)
    cr.translate(size / 2, size / 2)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, R)
    g.add_color_stop_rgb(0, 0.55, 0.0, 0.0)
    g.add_color_stop_rgb(0.45, 0.93, 0.07, 0.04)
    g.add_color_stop_rgb(0.80, 0.70, 0.01, 0.03)
    g.add_color_stop_rgb(1, 0.22, 0.0, 0.01)
    cr.set_source(g)
    circle(cr, 0, 0, R)
    cr.fill()
    for _ in range(850):  # radial fibres
        a = rng.uniform(0, TAU)
        r0 = R * rng.uniform(0.08, 0.6)
        r1 = min(R * 0.97, r0 + R * rng.uniform(0.12, 0.45))
        tone = rng.choice([(1, 0.45, 0.25), (0.25, 0, 0), (1, 0.15, 0.1)])
        cr.set_source_rgba(*tone, rng.uniform(0.10, 0.34))
        cr.set_line_width(R * rng.uniform(0.003, 0.013))
        cr.move_to(r0 * math.cos(a), r0 * math.sin(a))
        mid, am = (r0 + r1) / 2, a + rng.gauss(0, 0.05)
        end = (r1 * math.cos(a), r1 * math.sin(a))
        cr.curve_to(mid * math.cos(am), mid * math.sin(am), *end, *end)
        cr.stroke()
    return surf


# ------------------------------------------------------------- pieces

def eyeball(cr, hw, t, style):
    lid = hw * 0.62
    rage = smooth((t - AWAKEN) / 2.5)  # eye turns bloodshot on awakening
    gx, gy = gaze(t)
    dx, dy = round(gx * hw * 0.17), round(gy * lid * 0.06)  # veins roll
    if rage < 1:
        blit(cr, sclera(hw))
        cr.save()
        cr.translate(dx, dy)
        blit(cr, vein_layer(hw, False))
        blit(cr, vein_layer(hw, True), rage)
        cr.restore()
    else:  # one cached picture while the gaze holds still
        blit(cr, veined(hw, dx, dy))
    # inner corner flesh
    soft(cr, -hw * 0.91, hw * 0.045, hw * 0.15, lid * 0.15,
         (0.70, 0.18, 0.18), 1.0)
    soft(cr, -hw * 0.93, hw * 0.030, hw * 0.055, lid * 0.055,
         (0.98, 0.66, 0.62), 0.9)
    blit(cr, ball_shade(hw))

    R = lid * 0.58
    turn, tilt = gx * 0.52, gy * 0.35  # radians the eyeball has rotated
    cr.save()
    cr.translate(hw * 0.62 * math.sin(turn),
                 -lid * 0.04 + lid * 0.30 * math.sin(tilt))
    cr.scale(math.cos(turn), math.cos(tilt))
    # the cornea's shadow falls away from the light
    soft(cr, R * 0.10, R * 0.12, R * 1.30, R * 1.30, (0.12, 0.0, 0.0), 0.80)
    tex = iris_texture(round(R))
    cr.set_source_surface(tex, -tex.get_width() / 2, -tex.get_height() / 2)
    cr.paint()

    cr.save()
    circle(cr, 0, 0, R)
    cr.clip()
    cr.translate(R * 0.07 * gx, R * 0.05 * gy)  # parallax under the cornea
    morph = smooth((t - AWAKEN) / 0.8)
    if morph < 1:
        cr.push_group()
        cr.rotate(1.2 * t + 7 * max(0.0, t - 2.4) ** 2)
        tomoe(cr, R)
        cr.pop_group_to_source()
        cr.paint_with_alpha(1 - morph)
    if morph > 0:
        cr.push_group()
        s = max(0.0, t - AWAKEN)
        # spins in, then slows to a stop with an occasional lazy turn
        cr.rotate(6.0 * (1 - math.exp(-1.4 * s)) + 0.12 * s)
        STYLES[style](cr, R * 0.95)
        cr.pop_group_to_source()
        cr.paint_with_alpha(morph)
    cr.restore()

    # domed cornea: dark rim, and light pooling opposite the highlight
    cr.save()
    circle(cr, 0, 0, R)
    cr.clip()
    ellipse_gradient(cr, -R * 0.12, -R * 0.12, R * 1.18, R * 1.18,
                     [(0, 0, 0, 0, 0), (0.55, 0, 0, 0, 0.05),
                      (1, 0.02, 0, 0, 0.92)])
    soft(cr, R * 0.26, R * 0.50, R * 0.66, R * 0.34, (1.0, 0.45, 0.25), 0.50)
    cr.restore()
    cr.set_source_rgba(*INK, 0.9)
    cr.set_line_width(R * 0.045)
    circle(cr, 0, 0, R * 0.985)
    cr.stroke()
    flash = math.exp(-((t - AWAKEN - 0.4) / 0.22) ** 2)
    soft(cr, 0, 0, R * 1.9, R * 1.9, (1, 0.1, 0.05), 0.8 * flash)
    # reflections sit on the cornea, so they lag behind the iris
    hx, hy = -R * 0.34 - R * 0.14 * gx, -R * 0.34
    soft(cr, hx, hy, R * 0.30, R * 0.24, (1, 1, 1), 0.55)
    soft(cr, hx, hy, R * 0.11, R * 0.09, (1, 1, 1), 1.0)
    cr.set_source_rgba(1, 1, 1, 0.95)
    circle(cr, hx, hy, R * 0.055)
    cr.fill()
    circle(cr, R * 0.36 - R * 0.10 * gx, R * 0.32, R * 0.028)
    cr.fill()
    cr.restore()


def trace(cr, curve, dy=0.0, new=True):
    if new:
        cr.new_path()
        cr.move_to(curve[0][0], curve[0][1] + dy)
    cr.curve_to(*[v for x, y in curve[1:] for v in (x, y + dy)])


def lid_shadow(cr, upper, lower, hw):
    """The upper lid and lashes shade the eyeball."""
    blurred_stroke(cr, lambda: trace(cr, upper), hw * 0.080,
                   (0.08, 0.0, 0.01), 0.65)
    blurred_stroke(cr, lambda: trace(cr, lower), hw * 0.025,
                   (0.30, 0.05, 0.05), 0.55)


def lid_rims(cr, upper, lower, hw, o):
    """Thick, rounded lid edges floating on black."""
    for curve, out, thick in ((upper, -1, hw * 0.052), (lower, 1, hw * 0.034)):
        bulge = out * thick * 1.33  # tapers to nothing at both corners
        cr.new_path()
        trace(cr, curve)
        back = (curve[3], (curve[2][0], curve[2][1] + bulge),
                (curve[1][0], curve[1][1] + bulge), curve[0])
        trace(cr, back, new=False)
        cr.close_path()
        mid = bezier(curve, 0.5)[1]
        g = cairo.LinearGradient(0, mid, 0, mid + out * thick)
        g.add_color_stop_rgb(0, 0.60, 0.24, 0.23)
        g.add_color_stop_rgb(0.35, 0.30, 0.09, 0.09)
        g.add_color_stop_rgb(1, 0.03, 0.0, 0.0)
        cr.set_source(g)
        cr.fill()
        trace(cr, curve)  # wet shine along the edge
        cr.set_line_width(hw * 0.004)
        cr.set_source_rgba(1, 0.80, 0.78, 0.45)
        cr.stroke()


def lashes(cr, upper, lower, hw, o):
    rng = random.Random(5)
    hairs = []
    for i in range(130):
        u = clamp(0.03 + 0.95 * i / 130 + rng.uniform(-0.008, 0.008))
        x, y = bezier(upper, u)
        y -= hw * 0.030 * o * math.sin(math.pi * u)
        n = hw * (0.06 + 0.13 * math.sin(math.pi * u) ** 0.7
                  + 0.04 * u) * rng.uniform(0.7, 1.15)
        dx = (u - 0.38) * 1.5 + rng.gauss(0, 0.08)
        dy = 0.75 - 1.55 * o  # hang down when shut, curl up when open
        hairs.append(((x, y), (x + n * dx * 0.45, y + n * (0.30 - 0.12 * o)),
                      (x + n * dx, y + n * dy), hw * 0.0040))
    for i in range(55):
        u = 0.10 + 0.88 * i / 55 + rng.uniform(-0.008, 0.008)
        x, y = bezier(lower, u)
        n = hw * (0.025 + 0.045 * u) * rng.uniform(0.6, 1.2)
        dx = (u - 0.45) * 1.4 + rng.gauss(0, 0.1)
        y += hw * 0.020
        hairs.append(((x, y), (x + n * dx * 0.4, y + n * 0.6),
                      (x + n * dx, y + n * 0.8), hw * 0.0025))
    # near-black hair with a grey sheen so it shows against black
    for i, h in enumerate(hairs):
        shade = 0.17 + 0.09 * (i % 3)
        cr.set_source_rgb(shade, shade * 0.80, shade * 0.80)
        hair(cr, *h)


def stream_path(x0, y0, x1, y1, sway, seed, n=70):
    """A trail that wanders unevenly, as liquid does over a surface."""
    ctrl = ((x0, y0), (x0 - sway, y0 + (y1 - y0) * 0.30),
            (x1 + sway, y0 + (y1 - y0) * 0.65), (x1, y1))
    rng = random.Random(seed)
    waves = [(rng.uniform(2, 5), rng.uniform(0, TAU), 0.55),
             (rng.uniform(7, 12), rng.uniform(0, TAU), 0.20)]
    pts = []
    for i in range(n + 1):
        u = i / n
        x, y = bezier(ctrl, u)
        drift = sum(k * math.sin(f * u * math.pi + ph) for f, ph, k in waves)
        pts.append((x + sway * 0.45 * drift * smooth(u * 5), y))
    return pts


def ribbon(cr, pts, half, scale, shift):
    cr.new_path()
    for (x, y), h in zip(pts, half):
        cr.line_to(x + h * (shift - scale), y)
    for (x, y), h in zip(pts[::-1], half[::-1]):
        cr.line_to(x + h * (shift + scale), y)
    cr.close_path()
    cr.fill()


def rivulet(cr, pts, width, reach, t, seed):
    """Thick glossy liquid pouring from pts[0] downwards."""
    n = int((len(pts) - 1) * reach)
    if n < 3 or width < 1:
        return
    rng = random.Random(seed)
    p1, p2 = rng.uniform(0, TAU), rng.uniform(0, TAU)
    half = []
    for i in range(n + 1):
        swell = (0.17 * math.sin(i * 0.23 + p1 - t * 1.9)    # slow bulges
                 + 0.09 * math.sin(i * 0.51 + p2 - t * 3.1))  # slide down
        flare = 1 + 0.9 * math.exp(-i / 3.5)
        head = 1 + 0.75 * math.exp(-((n - i - 2) / 2.5) ** 2) * (reach < 1)
        half.append(width / 2 * (1 + swell) * flare * head)
    part = pts[:n + 1]
    if reach < 1:  # the stream narrows into the drop drawn at its tip
        for i, k in ((-1, 0.55), (-2, 0.75), (-3, 0.9)):
            half[i] *= k

    cr.set_source_rgba(0.35, 0.0, 0.0, 0.28)  # soft halo
    ribbon(cr, part, half, 1.28, 0.0)
    # many nested layers: near-black rim to a deep red body, lit from the left
    for k in range(9):
        u = k / 8
        glow = math.sin(math.pi * u * 0.72)
        cr.set_source_rgb(0.13 + 0.52 * glow, 0.0, 0.004 + 0.012 * glow)
        ribbon(cr, part, half, 1 - 0.86 * u, -0.30 * u)
    cr.set_source_rgba(0.95, 0.10, 0.08, 0.40)  # light through the far edge
    ribbon(cr, part, half, 0.07, 0.66)

    # broken glints that travel down with the flow
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    step = 17
    first = int(t * 11) % step
    for j, start in enumerate(range(first - step, n, step)):
        length = 6 + (j * 7) % 6
        span = range(max(start, 1), min(start + length, n - 2))
        for i in span:
            fade = math.sin(math.pi * (i - start + 0.5) / length)
            for thick, rgba in ((0.30, (1, 0.35, 0.30, 0.35)),
                                (0.11, (1, 0.90, 0.88, 0.90))):
                cr.set_source_rgba(*rgba[:3], rgba[3] * fade)
                cr.set_line_width(max(0.5, half[i] * thick * fade))
                cr.move_to(part[i][0] - half[i] * 0.46, part[i][1])
                cr.line_to(part[i + 1][0] - half[i + 1] * 0.46, part[i + 1][1])
                cr.stroke()
    if reach < 1:
        drop(cr, *part[-1], width * 0.62, 1.25)


def drop(cr, x, y, r, stretch):
    cr.save()
    cr.translate(x, y)
    cr.scale(1, stretch)
    soft(cr, 0, 0, r * 1.5, r * 1.5, (0.30, 0, 0), 0.9)
    g = cairo.RadialGradient(-r * 0.3, -r * 0.2, 0, 0, 0, r)
    g.add_color_stop_rgb(0, 0.72, 0.02, 0.02)
    g.add_color_stop_rgb(0.7, 0.44, 0.0, 0.01)
    g.add_color_stop_rgb(1, 0.14, 0.0, 0.0)
    cr.set_source(g)
    circle(cr, 0, 0, r)
    cr.fill()
    soft(cr, -r * 0.38, -r * 0.38, r * 0.30, r * 0.30, (1, 0.92, 0.9), 1.0)
    soft(cr, r * 0.30, r * 0.48, r * 0.40, r * 0.22, (1, 0.25, 0.2), 0.7)
    cr.restore()


def blood(cr, lower, hw, bottom, t):
    """Blood wells along the lower lid and pours down in streams."""
    run = t - AWAKEN - 0.5
    if run <= 0:
        return
    _, still = lids(hw, 1.0, 0.0)
    cr.save()  # streams only exist below the lower lid
    trace(cr, lower)
    cr.line_to(hw * 1.2, bottom + hw * 0.2)
    cr.line_to(-hw * 1.2, bottom + hw * 0.2)
    cr.close_path()
    cr.clip()
    # (lid position, width, delay, drift)
    for seed, (u, width, delay, drift) in enumerate((
            (0.31, 0.165, 0.0, -0.06), (0.47, 0.068, 1.3, 0.05),
            (0.18, 0.042, 2.4, -0.09), (0.36, 0.036, 3.0, 0.02),
            (0.66, 0.022, 4.0, 0.03))):
        age = run - delay
        if age <= 0:
            continue
        x0, y0 = bezier(still, u)
        pts = stream_path(x0, y0, x0 + hw * drift, bottom + hw * 0.1,
                          hw * 0.040, 40 + seed)
        ly = bezier(lower, u)[1]
        for i in range(10):  # the top follows the blinking lid
            x, y = pts[i]
            pts[i] = (x, y + (ly - y0) * (1 - i / 10) ** 2)
        rivulet(cr, pts, hw * width * smooth(age / 2.0),
                clamp((age / (2.2 + 25 * (0.175 - width))) ** 1.4),
                t + seed * 2.7, seed)
    cr.restore()

    # blood brimming over the lower lid, hanging lower where streams leave
    pool = smooth(run / 2.0)
    us = [0.07 + 0.84 * i / 60 for i in range(61)]
    edge = []
    for i, u in enumerate(us):
        x, y = bezier(lower, u)
        taper = math.sin(math.pi * i / 60) ** 0.7
        sag = (0.022 + 0.050 * math.exp(-((u - 0.31) / 0.07) ** 2)
               + 0.022 * math.exp(-((u - 0.48) / 0.05) ** 2)
               + 0.006 * math.sin(u * 43) + 0.004 * math.sin(u * 79 + t * 1.3))
        edge.append((x, y, y + hw * sag * taper * pool))
    for lift, shade in ((1.0, 0.16), (0.72, 0.34), (0.45, 0.52)):
        cr.new_path()
        for x, y, _ in edge:
            cr.line_to(x, y - hw * 0.006 * pool)
        for x, y, low in edge[::-1]:
            cr.line_to(x, y + (low - y) * lift)
        cr.close_path()
        cr.set_source_rgb(shade, 0.0, 0.006)
        cr.fill()
    for u, size in ((0.17, 1.0), (0.29, 1.8), (0.34, 0.8), (0.52, 1.1),
                    (0.71, 0.7)):
        x, y = bezier(lower, u)
        soft(cr, x, y + hw * 0.007, hw * 0.020 * size, hw * 0.0045 * size,
             (1, 0.80, 0.78), 0.85 * pool)

    # heavy drops breaking away and falling
    for k, (u, period, offset) in enumerate(((0.38, 1.7, 0.0), (0.23, 2.3, 0.9),
                                             (0.55, 2.9, 1.6))):
        age = run - 2.0 - offset
        if age <= 0:
            continue
        p = (age % period) / period
        x, y = bezier(still, u)
        y += (bottom - y + hw * 0.1) * p * p
        drop(cr, x, y, hw * (0.022 - 0.004 * k), 1 + 1.3 * p)


# ------------------------------------------------------------- frame

def draw(cr, w, h, t, style):
    hw = round(min(w * 0.36, h * 0.60))
    cy = h * 0.43  # a little high, leaving room for the stream
    o = openness(t)
    upper, lower = lids(hw, o, gaze(t)[0])

    cr.set_source_rgb(0, 0, 0)
    cr.paint()
    cr.save()
    cr.translate(w / 2, cy)

    cr.save()
    eye_path(cr, upper, lower)
    cr.clip()
    eyeball(cr, hw, t, style)
    lid_shadow(cr, upper, lower, hw)
    cr.restore()

    lid_rims(cr, upper, lower, hw, o)
    lashes(cr, upper, lower, hw, o)
    blood(cr, lower, hw, h - cy, t)
    cr.restore()

    fade = 1 - smooth(t / 1.0)  # emerge from black
    if fade > 0:
        cr.set_source_rgba(0, 0, 0, fade)
        cr.paint()
