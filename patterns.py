"""The Sharingan and Mangekyo iris patterns."""
import math

TAU = 2 * math.pi
RED = (0.78, 0.02, 0.04)
INK = (0.03, 0.0, 0.0)


def clamp(x):
    return max(0.0, min(1.0, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def polar(r, a):
    return r * math.cos(a), r * math.sin(a)


def circle(cr, x, y, r):
    cr.new_sub_path()
    cr.arc(x, y, r, 0, TAU)


def tomoe(cr, R):
    """Ordinary three-tomoe Sharingan."""
    cr.set_source_rgb(*INK)
    cr.set_line_width(R * 0.018)
    circle(cr, 0, 0, R * 0.55)
    cr.stroke()
    circle(cr, 0, 0, R * 0.17)
    cr.fill()
    for k in range(3):
        a = k * TAU / 3
        x, y = polar(R * 0.55, a)
        circle(cr, x, y, R * 0.13)
        cr.fill()
        # tail curling back along the ring
        cr.move_to(*polar(R * 0.68, a))
        cr.curve_to(*polar(R * 0.74, a - 0.25), *polar(R * 0.70, a - 0.50),
                    *polar(R * 0.62, a - 0.68))
        cr.curve_to(*polar(R * 0.62, a - 0.42), *polar(R * 0.58, a - 0.25),
                    *polar(R * 0.52, a - 0.14))
        cr.close_path()
        cr.fill()


def itachi(cr, R):
    cr.set_source_rgb(*INK)
    for k in range(3):
        a = k * TAU / 3
        cr.move_to(*polar(R * 0.26, a))
        cr.curve_to(*polar(R * 0.72, a - 0.15), *polar(R * 0.98, a + 0.45),
                    *polar(R * 0.90, a + 1.30))
        cr.curve_to(*polar(R * 0.68, a + 0.70), *polar(R * 0.42, a + 0.95),
                    *polar(R * 0.26, a + TAU / 3))
        cr.close_path()
        cr.fill()
    circle(cr, 0, 0, R * 0.28)
    cr.fill()
    cr.set_source_rgb(*RED)
    circle(cr, 0, 0, R * 0.08)
    cr.fill()


def sasuke(cr, R):
    cr.set_source_rgb(*INK)
    cr.set_line_width(R * 0.07)
    for k in range(3):
        cr.save()
        cr.rotate(k * math.pi / 3)
        cr.scale(1.0, 0.34)
        circle(cr, 0, 0, R * 0.88)
        cr.restore()  # stroke after restore so the line width stays even
        cr.stroke()
    circle(cr, 0, 0, R * 0.19)
    cr.fill()
    cr.set_source_rgb(*RED)
    circle(cr, 0, 0, R * 0.07)
    cr.fill()


def obito(cr, R):
    cr.set_source_rgb(*INK)
    for k in range(3):
        a = k * TAU / 3
        cr.move_to(*polar(R * 0.20, a - 0.9))
        cr.curve_to(*polar(R * 0.62, a - 0.8), *polar(R * 0.90, a - 0.35),
                    *polar(R * 0.96, a + 0.55))
        cr.curve_to(*polar(R * 0.66, a + 0.10), *polar(R * 0.52, a + 0.30),
                    *polar(R * 0.34, a + 0.95))
        cr.close_path()
        cr.fill()
    circle(cr, 0, 0, R * 0.36)
    cr.fill()
    cr.set_source_rgb(*RED)
    circle(cr, 0, 0, R * 0.22)
    cr.fill()
    cr.set_source_rgb(*INK)
    circle(cr, 0, 0, R * 0.10)
    cr.fill()


STYLES = {"itachi": itachi, "sasuke": sasuke, "obito": obito}
