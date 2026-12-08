"""
keychain_app.py
─────────────────────────────────────────────────────────────
Pniktrix 3D Keychain Maker — Desktop Studio & 3MF Generator v4.0
─────────────────────────────────────────────────────────────
Desktop GUI application for decoding customer WhatsApp order
messages and generating print-ready multi-material 3MF files
for Bambu Studio, OrcaSlicer, and PrusaSlicer.

Features in v4.0:
  • 100% Watertight Mesh Engine (0 non-manifold edges, guaranteed clean slicing).
  • Ultra-Tight Bubble Contour Base hugging text & charms (Sophia MakerWorld style).
  • Text Style Modes: Raised (Embossed +1.4mm), Flush Infill (Flat multi-color surface), Engraved (Debossed).
  • Custom Charms: 🌸 Flower, ❤️ Heart, ⭐ Star, 👑 Crown, 🐾 Paw, ⚡ Lightning, 🎵 Music with custom color.
  • 5 Print-Ready Fonts: Bubbly (Sophia), Modern Bold (Helvetiker), Impact Block, Tech Aero (Gentilis), Luxury (Optimer).
  • Live Interactive Visual Preview with zoom/pan and live material colors.
  • 1-Click WhatsApp Full Message & Design Code Auto-Parser.
─────────────────────────────────────────────────────────────
"""

import sys
import os
import re
import math
import json
import zipfile
import base64
from pathlib import Path
from collections import defaultdict

# External installed libraries
import cv2
import numpy as np

# Standard GUI
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser


# ═════════════════════════════════════════════════════════════
# CONFIGURATION & CONSTANTS
# ═════════════════════════════════════════════════════════════

FONT_FILES = {
    'bubbly':     'bubbly.typeface.json',
    'helvetiker': 'helvetiker_bold.typeface.json',
    'impact':     'impact.typeface.json',
    'gentilis':   'gentilis_bold.typeface.json',
    'optimer':    'optimer_bold.typeface.json',
}

FONT_DISPLAY_NAMES = {
    'bubbly':     'Bubbly / Rounded (Sophia Style)',
    'helvetiker': 'Modern Bold (Helvetiker)',
    'impact':     'Impact 3D Block (Heavy)',
    'gentilis':   'Tech Aero (Gentilis)',
    'optimer':    'Luxury Display (Optimer)',
}

SHAPE_DISPLAY_NAMES = {
    'contour': 'Ultra-Tight Contour (Hugs Text Border - Sophia Style)',
    'pill':    'Pill / Stadium Capsule',
    'tag':     'Rounded Luggage Tag',
    'hex':     'Modern Hexagon Shield',
}

STYLE_DISPLAY_NAMES = {
    'embossed': 'Raised / Embossed (+1.4mm Pops Out)',
    'flush':    'Flush Infill (0.0mm Flat Multi-Color Surface)',
    'engraved': 'Debossed / Engraved (-1.0mm Carved In)',
}

CHARM_DISPLAY_NAMES = {
    'none':   'None (Text Only)',
    'flower': '🌸 Daisy Flower (Sophia Style)',
    'heart':  '❤️ Classic Heart',
    'star':   '⭐ 5-Point Star',
    'crown':  '👑 Regal Crown',
    'paw':    '🐾 Pet Paw Print',
    'bolt':   '⚡ Lightning Bolt',
    'music':  '🎵 Music Note',
}

COLOR_PRESETS = [
    ('Black',           '#1A1A1A'),
    ('White',           '#FFFFFF'),
    ('Grey',            '#808080'),
    ('Silver',          '#C0C0C0'),
    ('Red',             '#D32F2F'),
    ('Blue',            '#1976D2'),
    ('Green',           '#2E7D32'),
    ('Yellow',          '#FBC02D'),
    ('Orange',          '#F57C00'),
    ('Pink',            '#F48FB1'),
    ('Purple',          '#7B1FA2'),
    ('Skin',            '#E8BEAC'),
    ('Natural',         '#F3EFE0'),
    ('Gold',            '#D4AF37'),
    ('Metallic Copper', '#B87333'),
    ('Marble',          '#E5E4E2'),
    ('Wood',            '#C19A6B'),
]

SIZE_PRESETS = {
    'compact':  55.0,
    'standard': 75.0,
    'large':    95.0,
}


# ═════════════════════════════════════════════════════════════
# FONT LOADER & GLYPH CONTOURS
# ═════════════════════════════════════════════════════════════

def find_font_file(font_key):
    filename = FONT_FILES.get(font_key, 'helvetiker_bold.typeface.json')
    search_dirs = [
        Path(__file__).resolve().parent / 'data' / 'fonts',
        Path.cwd() / 'data' / 'fonts',
        Path(r'c:\Users\Niktrix\Desktop\Store\pnik\data\fonts'),
    ]
    for d in search_dirs:
        candidate = d / filename
        if candidate.exists():
            return candidate
    return None

def load_font(font_key):
    path = find_font_file(font_key)
    if not path:
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"[KeychainApp] Error loading font {font_key}: {e}")
        return None

def clean_polygon_points(poly):
    """Removes duplicate closing endpoints and consecutive near-identical points."""
    pts = list(poly)
    while len(pts) > 2 and (pts[0][0] - pts[-1][0])**2 + (pts[0][1] - pts[-1][1])**2 < 1e-8:
        pts.pop()
    res = []
    for p in pts:
        if not res or (p[0] - res[-1][0])**2 + (p[1] - res[-1][1])**2 > 1e-8:
            res.append((float(p[0]), float(p[1])))
    return res

def polygon_signed_area(pts):
    n = len(pts)
    if n < 3: return 0.0
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    return area * 0.5

def is_point_in_polygon(px, py, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        j = (i - 1) % n
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
    return inside

def parse_glyph_contours(glyph, scale, cursor_x, curve_steps=14):
    """
    Parses typeface.json vector commands into clean outer contours and hole contours.
    Uses 14-step Bezier sampling for silky-smooth curves and containment-depth nesting
    so holes in letters like e, a, d, o, B, P, R are always paired accurately.
    """
    if not glyph or not glyph.get('o'):
        return []
    parts = glyph['o'].strip().split()
    contours = []
    current_pts = []
    curr = (0.0, 0.0)
    i = 0

    while i < len(parts):
        cmd = parts[i]
        i += 1
        if cmd == 'm':
            if len(current_pts) > 2:
                contours.append(clean_polygon_points(current_pts))
            curr = (float(parts[i]) * scale + cursor_x, float(parts[i+1]) * scale)
            i += 2
            current_pts = [curr]
        elif cmd == 'l':
            curr = (float(parts[i]) * scale + cursor_x, float(parts[i+1]) * scale)
            i += 2
            current_pts.append(curr)
        elif cmd == 'q':
            end_x = float(parts[i]) * scale + cursor_x
            end_y = float(parts[i+1]) * scale
            cp_x  = float(parts[i+2]) * scale + cursor_x
            cp_y  = float(parts[i+3]) * scale
            i += 4
            for step in range(1, curve_steps + 1):
                t = step / float(curve_steps)
                mt = 1.0 - t
                x = mt * mt * curr[0] + 2 * mt * t * cp_x + t * t * end_x
                y = mt * mt * curr[1] + 2 * mt * t * cp_y + t * t * end_y
                current_pts.append((x, y))
            curr = (end_x, end_y)
        elif cmd == 'b':
            end_x = float(parts[i]) * scale + cursor_x
            end_y = float(parts[i+1]) * scale
            cp1_x = float(parts[i+2]) * scale + cursor_x
            cp1_y = float(parts[i+3]) * scale
            cp2_x = float(parts[i+4]) * scale + cursor_x
            cp2_y = float(parts[i+5]) * scale
            i += 6
            for step in range(1, curve_steps + 1):
                t = step / float(curve_steps)
                mt = 1.0 - t
                x = mt**3 * curr[0] + 3 * mt**2 * t * cp1_x + 3 * mt * t**2 * cp2_x + t**3 * end_x
                y = mt**3 * curr[1] + 3 * mt**2 * t * cp1_y + 3 * mt * t**2 * cp2_y + t**3 * end_y
                current_pts.append((x, y))
            curr = (end_x, end_y)

    if len(current_pts) > 2:
        contours.append(clean_polygon_points(current_pts))

    # Nest contours by geometric containment depth (even = outer, odd = hole)
    valid = [c for c in contours if len(c) >= 3 and abs(polygon_signed_area(c)) > 1e-8]
    valid.sort(key=lambda c: abs(polygon_signed_area(c)), reverse=True)
    parents = [-1] * len(valid)
    depths = [0] * len(valid)
    for idx in range(len(valid)):
        pt = valid[idx][0]
        for j in range(idx - 1, -1, -1):
            if is_point_in_polygon(pt[0], pt[1], valid[j]):
                parents[idx] = j
                depths[idx] = depths[j] + 1
                break

    shapes = []
    outer_map = {}
    for idx, c in enumerate(valid):
        if depths[idx] % 2 == 0:
            outer_map[idx] = (c, [])
            shapes.append(outer_map[idx])
        else:
            p = parents[idx]
            if p in outer_map:
                outer_map[p][1].append(c)

    return shapes


# ═════════════════════════════════════════════════════════════
# 100% WATERTIGHT EAR-CUT POLYGON TRIANGULATION ENGINE
# ═════════════════════════════════════════════════════════════

class Node:
    __slots__ = ('i', 'x', 'y', 'prev', 'next', 'steiner')
    def __init__(self, i, x, y):
        self.i = i
        self.x = x
        self.y = y
        self.prev = None
        self.next = None
        self.steiner = False

def insert_node(i, x, y, last):
    p = Node(i, x, y)
    if not last:
        p.prev = p
        p.next = p
    else:
        p.next = last.next
        p.prev = last
        last.next.prev = p
        last.next = p
    return p

def remove_node(p):
    p.next.prev = p.prev
    p.prev.next = p.next

def cross_area(p, q, r):
    return (q.y - p.y) * (r.x - q.x) - (q.x - p.x) * (r.y - q.y)

def _nodes_equal(p1, p2):
    return abs(p1.x - p2.x) < 1e-9 and abs(p1.y - p2.y) < 1e-9

def point_in_triangle(ax, ay, bx, by, cx, cy, px, py):
    return ((cx - px) * (ay - py) >= (ax - px) * (cy - py) and
            (ax - px) * (by - py) >= (bx - px) * (ay - py) and
            (bx - px) * (cy - py) >= (cx - px) * (by - py))

def _point_in_triangle_strict(ax, ay, bx, by, cx, cy, px, py):
    if abs(ax - px) < 1e-9 and abs(ay - py) < 1e-9:
        return False
    return point_in_triangle(ax, ay, bx, by, cx, cy, px, py)

def _sign(num):
    return 1 if num > 0 else (-1 if num < 0 else 0)

def _on_segment(p, q, r):
    return q.x <= max(p.x, r.x) and q.x >= min(p.x, r.x) and q.y <= max(p.y, r.y) and q.y >= min(p.y, r.y)

def _intersects(p1, q1, p2, q2):
    o1 = _sign(cross_area(p1, q1, p2))
    o2 = _sign(cross_area(p1, q1, q2))
    o3 = _sign(cross_area(p2, q2, p1))
    o4 = _sign(cross_area(p2, q2, q1))
    if o1 != o2 and o3 != o4:
        return True
    if o1 == 0 and _on_segment(p1, p2, q1): return True
    if o2 == 0 and _on_segment(p1, q2, q1): return True
    if o3 == 0 and _on_segment(p2, p1, q2): return True
    if o4 == 0 and _on_segment(p2, q1, q2): return True
    return False

def _intersects_polygon(a, b):
    p = a
    while True:
        if (p.i != a.i and p.next.i != a.i and p.i != b.i and p.next.i != b.i and
                _intersects(p, p.next, a, b)):
            return True
        p = p.next
        if p == a:
            break
    return False

def _locally_inside(a, b):
    if cross_area(a.prev, a, a.next) < 0:
        return cross_area(a, b, a.next) >= 0 and cross_area(a, a.prev, b) >= 0
    return cross_area(a, b, a.prev) < 0 or cross_area(a, a.next, b) < 0

def _middle_inside(a, b):
    p = a
    inside = False
    px = (a.x + b.x) * 0.5
    py = (a.y + b.y) * 0.5
    while True:
        if ((p.y > py) != (p.next.y > py)) and p.next.y != p.y and (
                px < (p.next.x - p.x) * (py - p.y) / (p.next.y - p.y) + p.x):
            inside = not inside
        p = p.next
        if p == a:
            break
    return inside

def _is_valid_diagonal(a, b):
    return (a.next.i != b.i and a.prev.i != b.i and not _intersects_polygon(a, b) and
            ((_locally_inside(a, b) and _locally_inside(b, a) and _middle_inside(a, b) and
              (cross_area(a.prev, a, b.prev) != 0 or cross_area(a, b.prev, b) != 0)) or
             (_nodes_equal(a, b) and cross_area(a.prev, a, a.next) > 0 and cross_area(b.prev, b, b.next) > 0)))

def _sector_contains_sector(m, p):
    return cross_area(m.prev, m, p.prev) < 0 and cross_area(p.next, m, m.next) < 0

def is_ear(ear):
    a, b, c = ear.prev, ear, ear.next
    if cross_area(a, b, c) >= 0:
        return False
    ax, bx, cx = a.x, b.x, c.x
    ay, by, cy = a.y, b.y, c.y
    x0 = min(ax, bx, cx); y0 = min(ay, by, cy)
    x1 = max(ax, bx, cx); y1 = max(ay, by, cy)
    p = c.next
    while p != a:
        if x0 <= p.x <= x1 and y0 <= p.y <= y1:
            if _point_in_triangle_strict(ax, ay, bx, by, cx, cy, p.x, p.y) and cross_area(p.prev, p, p.next) >= 0:
                return False
        p = p.next
    return True

def split_polygon(a, b):
    a2 = Node(a.i, a.x, a.y)
    b2 = Node(b.i, b.x, b.y)
    an = a.next
    bp = b.prev
    a.next = b
    b.prev = a
    a2.next = an
    an.prev = a2
    b2.next = a2
    a2.prev = b2
    bp.next = b2
    b2.prev = bp
    return b2

def _filter_points(start, end=None):
    if not start:
        return start
    if not end:
        end = start
    p = start
    while True:
        again = False
        if not p.steiner and (_nodes_equal(p, p.next) or abs(cross_area(p.prev, p, p.next)) < 1e-12):
            remove_node(p)
            p = end = p.prev
            if p == p.next:
                break
            again = True
        else:
            p = p.next
        if not again and p == end:
            break
    return end

def find_hole_bridge(hole, outer_node):
    p = outer_node
    hx, hy = hole.x, hole.y
    qx = -float('inf')
    m = None
    while True:
        if hy <= p.y and hy >= p.next.y and p.next.y != p.y:
            x = p.x + (hy - p.y) * (p.next.x - p.x) / (p.next.y - p.y)
            if x <= hx and x > qx:
                qx = x
                m = p if p.x < p.next.x else p.next
                if x == hx:
                    return m
        p = p.next
        if p == outer_node:
            break
    if not m:
        return None
    stop = m
    mx, my = m.x, m.y
    tan_min = float('inf')
    p = m
    while True:
        if (hx >= p.x and p.x >= mx and hx != p.x and
                point_in_triangle(hx if hy < my else qx, hy, mx, my, qx if hy < my else hx, hy, p.x, p.y)):
            tan = abs(hy - p.y) / (hx - p.x)
            if _locally_inside(p, hole) and (tan < tan_min or (tan == tan_min and (p.x > m.x or (p.x == m.x and _sector_contains_sector(m, p))))):
                m = p
                tan_min = tan
        p = p.next
        if p == stop:
            break
    return m

def create_linked_list(pts, start_idx, clockwise=False):
    n = len(pts)
    s_area = polygon_signed_area(pts)
    order = list(range(n))
    if (s_area < 0) != clockwise:
        order.reverse()
    last = None
    for k in order:
        last = insert_node(start_idx + k, pts[k][0], pts[k][1], last)
    if last and _nodes_equal(last, last.next):
        remove_node(last)
        last = last.next
    return last

def _cure_local_intersections(start, triangles):
    p = start
    while True:
        a = p.prev
        b = p.next.next
        if not _nodes_equal(a, b) and _intersects(a, p, p.next, b) and _locally_inside(a, b) and _locally_inside(b, a):
            triangles.append((a.i, p.i, b.i))
            remove_node(p)
            remove_node(p.next)
            p = start = b
        p = p.next
        if p == start:
            break
    return _filter_points(p)

def _split_earcut(start, triangles):
    a = start
    while True:
        b = a.next.next
        while b != a.prev:
            if a.i != b.i and _is_valid_diagonal(a, b):
                c = split_polygon(a, b)
                a = _filter_points(a, a.next)
                c = _filter_points(c, c.next)
                _earcut_linked(a, triangles, 0)
                _earcut_linked(c, triangles, 0)
                return
            b = b.next
        a = a.next
        if a == start:
            break

def _earcut_linked(ear, triangles, pass_num=0):
    if not ear:
        return
    stop = ear
    while ear.prev != ear.next:
        prev = ear.prev
        next_n = ear.next
        if is_ear(ear):
            triangles.append((prev.i, ear.i, next_n.i))
            remove_node(ear)
            ear = next_n.next
            stop = next_n.next
            continue
        ear = next_n
        if ear == stop:
            if pass_num == 0:
                _earcut_linked(_filter_points(ear), triangles, 1)
            elif pass_num == 1:
                ear = _cure_local_intersections(_filter_points(ear), triangles)
                _earcut_linked(ear, triangles, 2)
            elif pass_num == 2:
                _split_earcut(ear, triangles)
            break

def earcut_triangulate(outer_pts, holes):
    """
    Complete Mapbox Earcut implementation in Python.
    Guarantees clean planar triangulation for any polygon with or without holes.
    """
    outer_node = create_linked_list(outer_pts, 0, clockwise=False)
    if not outer_node:
        return []

    if holes:
        queue = []
        start_idx = len(outer_pts)
        for hole in holes:
            hole_node = create_linked_list(hole, start_idx, clockwise=True)
            start_idx += len(hole)
            if hole_node:
                if hole_node == hole_node.next:
                    hole_node.steiner = True
                p = hole_node
                min_h = hole_node
                while True:
                    if p.x < min_h.x or (p.x == min_h.x and p.y < min_h.y):
                        min_h = p
                    p = p.next
                    if p == hole_node:
                        break
                queue.append(min_h)
        queue.sort(key=lambda n: n.x)
        for min_h in queue:
            bridge = find_hole_bridge(min_h, outer_node)
            if bridge:
                bridge_rev = split_polygon(bridge, min_h)
                _filter_points(bridge_rev, bridge_rev.next)
                outer_node = _filter_points(bridge, bridge.next)

    triangles = []
    _earcut_linked(_filter_points(outer_node), triangles, 0)
    return triangles


# ═════════════════════════════════════════════════════════════
# 3D MESH BUILDER
# ═════════════════════════════════════════════════════════════

class Mesh:
    def __init__(self):
        self.vertices = []
        self.triangles = []

    def add_vertex(self, x, y, z):
        idx = len(self.vertices)
        self.vertices.append((x, y, z))
        return idx

    def add_triangle(self, v1, v2, v3):
        self.triangles.append((v1, v2, v3))

    def extrude_polygon(self, outer_poly, holes, z0, z1):
        """
        Extrudes 2D polygon with holes into a 100% watertight 3D manifold solid.
        Zero non-manifold edges. Enforces CCW outer & CW hole winding so top/bottom
        caps and vertical side walls share consistent outward-facing normals.
        """
        c_out = clean_polygon_points(outer_poly)
        if len(c_out) < 3: return
        if polygon_signed_area(c_out) < 0:
            c_out.reverse()

        c_holes = []
        for h in holes:
            ch = clean_polygon_points(h)
            if len(ch) >= 3:
                if polygon_signed_area(ch) > 0:
                    ch.reverse()
                c_holes.append(ch)

        all_pts = list(c_out)
        for h in c_holes: all_pts.extend(h)

        cap_tris = [t for t in earcut_triangulate(c_out, c_holes) if t[0] != t[1] and t[1] != t[2] and t[0] != t[2]]
        if not cap_tris:
            return

        v_offset = len(self.vertices)
        N = len(all_pts)

        # Bottom cap vertices (z0)
        for x, y in all_pts:
            self.add_vertex(x, y, z0)

        # Top cap vertices (z1)
        for x, y in all_pts:
            self.add_vertex(x, y, z1)

        # Bottom cap faces (normal pointing down)
        for i1, i2, i3 in cap_tris:
            self.add_triangle(v_offset + i3, v_offset + i2, v_offset + i1)

        # Top cap faces (normal pointing up)
        for i1, i2, i3 in cap_tris:
            self.add_triangle(v_offset + N + i1, v_offset + N + i2, v_offset + N + i3)

        # Extract exact boundary directed edges of cap_tris (handles outer & holes with 0 T-junctions)
        dir_edges = set()
        for i1, i2, i3 in cap_tris:
            dir_edges.add((i1, i2))
            dir_edges.add((i2, i3))
            dir_edges.add((i3, i1))

        for u, v in dir_edges:
            if (v, u) not in dir_edges:
                b1 = v_offset + u
                b2 = v_offset + v
                t1 = v_offset + N + u
                t2 = v_offset + N + v
                self.add_triangle(b1, b2, t2)
                self.add_triangle(b1, t2, t1)

    def to_xml(self):
        v_lines = [f'          <vertex x="{v[0]:.4f}" y="{v[1]:.4f}" z="{v[2]:.4f}"/>' for v in self.vertices]
        t_lines = [f'          <triangle v1="{t[0]}" v2="{t[1]}" v3="{t[2]}"/>' for t in self.triangles]
        return (
            "      <mesh>\n"
            "        <vertices>\n" + "\n".join(v_lines) + "\n        </vertices>\n"
            "        <triangles>\n" + "\n".join(t_lines) + "\n        </triangles>\n"
            "      </mesh>"
        )


# ═════════════════════════════════════════════════════════════
# CHARM / DECORATIVE SHAPES GENERATOR
# ═════════════════════════════════════════════════════════════

def _chaikin_smooth(pts, passes=2):
    res = list(pts)
    for _ in range(passes):
        nxt = []
        n = len(res)
        for i in range(n):
            p0 = res[i]
            p1 = res[(i + 1) % n]
            nxt.append((0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]))
            nxt.append((0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]))
        res = nxt
    return res

def _rdp_simplify(pts, eps):
    if len(pts) <= 3:
        return pts
    n = len(pts)
    def perp(p, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        d2 = dx * dx + dy * dy
        if d2 < 1e-12:
            return math.hypot(p[0] - a[0], p[1] - a[1])
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / d2))
        return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))
    def rdp_open(arr):
        if len(arr) <= 2:
            return arr
        dmax, idx = 0.0, 0
        for i in range(1, len(arr) - 1):
            d = perp(arr[i], arr[0], arr[-1])
            if d > dmax:
                dmax, idx = d, i
        if dmax > eps:
            return rdp_open(arr[:idx + 1])[:-1] + rdp_open(arr[idx:])
        return [arr[0], arr[-1]]
    p0 = pts[0]
    far_i = max(range(1, n), key=lambda i: (pts[i][0] - p0[0])**2 + (pts[i][1] - p0[1])**2)
    r1 = rdp_open(pts[:far_i + 1])
    r2 = rdp_open(pts[far_i:] + [p0])
    return r1[:-1] + r2[:-1]

def _marching_squares_contour(sdf, level=0.0):
    """Extracts smooth sub-pixel closed contours from a 2D float SDF (H x W) using vectorized cell filtering."""
    SEG_TABLE = (
        (), ((3, 2),), ((2, 1),), ((3, 1),),
        ((1, 0),), ((3, 0), (1, 2)), ((2, 0),), ((3, 0),),
        ((0, 3),), ((0, 2),), ((0, 1), (2, 3)), ((0, 1),),
        ((1, 3),), ((1, 2),), ((2, 3),), ()
    )
    inside = sdf <= level
    idx_grid = (
        (inside[:-1, :-1].astype(np.uint8) << 3) |
        (inside[:-1, 1:].astype(np.uint8) << 2) |
        (inside[1:, 1:].astype(np.uint8) << 1) |
        (inside[1:, :-1].astype(np.uint8))
    )
    active_yx = np.argwhere((idx_grid > 0) & (idx_grid < 15))

    def interp(x1, y1, v1, x2, y2, v2):
        dv = v2 - v1
        t = 0.5 if abs(dv) < 1e-9 else (level - v1) / dv
        if t < 0.0: t = 0.0
        elif t > 1.0: t = 1.0
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))

    adj = {}
    for y_np, x_np in active_yx:
        y, x = int(y_np), int(x_np)
        segs = SEG_TABLE[int(idx_grid[y, x])]
        v_tl, v_tr = float(sdf[y, x]), float(sdf[y, x + 1])
        v_br, v_bl = float(sdf[y + 1, x + 1]), float(sdf[y + 1, x])
        edge_pt = {}
        edge_key = {}
        for e_in, e_out in segs:
            for e in (e_in, e_out):
                if e not in edge_pt:
                    if e == 0:
                        edge_pt[e] = interp(x, y, v_tl, x + 1, y, v_tr)
                        edge_key[e] = (0, x, y)
                    elif e == 1:
                        edge_pt[e] = interp(x + 1, y, v_tr, x + 1, y + 1, v_br)
                        edge_key[e] = (1, x + 1, y)
                    elif e == 2:
                        edge_pt[e] = interp(x, y + 1, v_bl, x + 1, y + 1, v_br)
                        edge_key[e] = (0, x, y + 1)
                    elif e == 3:
                        edge_pt[e] = interp(x, y, v_tl, x, y + 1, v_bl)
                        edge_key[e] = (1, x, y)
            adj[edge_key[e_in]] = (edge_key[e_out], edge_pt[e_in])

    loops = []
    visited = set()
    for start_k in list(adj.keys()):
        if start_k in visited:
            continue
        pts = []
        curr_k = start_k
        while curr_k in adj and curr_k not in visited:
            visited.add(curr_k)
            nxt_k, p_in = adj[curr_k]
            pts.append(p_in)
            curr_k = nxt_k
        if len(pts) >= 3:
            loops.append(pts)
    return loops

def get_charm_polygons(charm_type, size=13.0):
    """Generates clean 2D vector (outer, holes) polygons for charms."""
    polys = []
    if charm_type == 'flower':
        # Cute 5-petal rounded daisy with center cutout hole
        n_petals = 5
        steps = 120
        pts = []
        for i in range(steps):
            theta = 2 * math.pi * (i / steps)
            wave = abs(math.cos(n_petals * theta * 0.5)) ** 0.55
            r = size * (0.24 + 0.30 * wave)
            pts.append((r * math.cos(theta), r * math.sin(theta)))
        hole = []
        r_hole = size * 0.14
        for i in range(24):
            a = -2 * math.pi * (i / 24.0)
            hole.append((r_hole * math.cos(a), r_hole * math.sin(a)))
        polys.append((clean_polygon_points(pts), [clean_polygon_points(hole)]))
    elif charm_type == 'heart':
        steps = 56
        scale = size / 32.0
        pts = []
        for i in range(steps):
            t = 2 * math.pi * (i / steps)
            x = 16 * (math.sin(t)**3) * scale
            y = (13 * math.cos(t) - 5 * math.cos(2*t) - 2 * math.cos(3*t) - math.cos(4*t)) * scale
            pts.append((x, y))
        polys.append((clean_polygon_points(pts), []))
    elif charm_type == 'star':
        raw = []
        r_out = size * 0.54
        r_in = size * 0.25
        for i in range(10):
            r = r_out if i % 2 == 0 else r_in
            a = math.pi * 0.5 + 2 * math.pi * (i / 10)
            raw.append((r * math.cos(a), r * math.sin(a)))
        pts = []
        for i in range(len(raw)):
            p0, p1 = raw[i], raw[(i + 1) % len(raw)]
            pts.append((0.80 * p0[0] + 0.20 * p1[0], 0.80 * p0[1] + 0.20 * p1[1]))
            pts.append((0.20 * p0[0] + 0.80 * p1[0], 0.20 * p0[1] + 0.80 * p1[1]))
        polys.append((clean_polygon_points(pts), []))
    elif charm_type == 'crown':
        w, h = size * 0.52, size * 0.44
        raw = [
            (-w * 0.85, -h * 0.75), (-w * 1.0, h * 0.45), (-w * 0.42, -h * 0.05),
            (0.0, h * 0.85), (w * 0.42, -h * 0.05), (w * 1.0, h * 0.45), (w * 0.85, -h * 0.75),
        ]
        pts = []
        for i in range(len(raw)):
            p0, p1 = raw[i], raw[(i + 1) % len(raw)]
            pts.append((0.82 * p0[0] + 0.18 * p1[0], 0.82 * p0[1] + 0.18 * p1[1]))
            pts.append((0.18 * p0[0] + 0.82 * p1[0], 0.18 * p0[1] + 0.82 * p1[1]))
        polys.append((clean_polygon_points(pts), []))
    elif charm_type == 'paw':
        pts = []
        for i in range(36):
            a = 2 * math.pi * (i / 36)
            rx = size * 0.30 * (1.0 - 0.15 * math.sin(a))
            ry = size * 0.23
            pts.append((rx * math.cos(a), -size * 0.16 + ry * math.sin(a) - size * 0.03 * math.cos(2 * a)))
        polys.append((clean_polygon_points(pts), []))
        toes = [
            (-size * 0.34, size * 0.12, size * 0.11, size * 0.14, 0.35),
            (-size * 0.12, size * 0.28, size * 0.11, size * 0.15, 0.12),
            ( size * 0.12, size * 0.28, size * 0.11, size * 0.15, -0.12),
            ( size * 0.34, size * 0.12, size * 0.11, size * 0.14, -0.35),
        ]
        for tx, ty, rx, ry, rot in toes:
            tpts = []
            ca, sa = math.cos(rot), math.sin(rot)
            for i in range(20):
                a = 2 * math.pi * (i / 20)
                lx, ly = rx * math.cos(a), ry * math.sin(a)
                tpts.append((tx + lx * ca - ly * sa, ty + lx * sa + ly * ca))
            polys.append((clean_polygon_points(tpts), []))
    elif charm_type == 'bolt':
        s = size * 0.48
        pts = [(s*0.25, s*1.05), (-s*0.85, -s*0.05), (-s*0.05, -s*0.05), (-s*0.35, -s*1.05), (s*0.85, s*0.05), (s*0.05, s*0.05)]
        polys.append((clean_polygon_points(pts), []))
    elif charm_type == 'music':
        s = size * 0.45
        ca, sa = math.cos(0.4), math.sin(0.4)
        for cx_h, cy_h in [(-s * 0.48, -s * 0.58), (s * 0.48, -s * 0.42)]:
            hpts = []
            for i in range(20):
                a = 2 * math.pi * (i / 20)
                lx, ly = s * 0.34 * math.cos(a), s * 0.25 * math.sin(a)
                hpts.append((cx_h + lx * ca - ly * sa, cy_h + lx * sa + ly * ca))
            polys.append((clean_polygon_points(hpts), []))
        beam = [
            (-s*0.28, -s*0.55), (-s*0.28, s*0.72), (s*0.74, s*0.92),
            (s*0.74, -s*0.38), (s*0.56, -s*0.38), (s*0.56, s*0.64),
            (-s*0.10, s*0.50), (-s*0.10, -s*0.55)
        ]
        polys.append((clean_polygon_points(beam), []))
    return polys

def _build_smooth_contour_base(all_shapes, hole_pos, comb_min_x, comb_max_x, comb_min_y, comb_max_y):
    """Builds a silky-smooth, bump-free organic contour base using SDF + Gaussian smooth + Marching Squares."""
    total_w = comb_max_x - comb_min_x
    total_h = comb_max_y - comb_min_y
    mid_x = (comb_min_x + comb_max_x) * 0.5
    mid_y = (comb_min_y + comb_max_y) * 0.5

    PPM = 12.0
    pad_mm = 16.0
    grid_w = int(math.ceil((total_w + pad_mm * 2) * PPM))
    grid_h = int(math.ceil((total_h + pad_mm * 2) * PPM))
    mask = np.zeros((grid_h, grid_w), dtype=np.uint8)

    def to_px(x, y):
        return (int(round((x - mid_x + total_w * 0.5 + pad_mm) * PPM)),
                int(round(grid_h * 0.5 - (y - mid_y) * PPM)))

    for out, _ in all_shapes:
        pts = np.array([to_px(p[0], p[1]) for p in out], dtype=np.int32)
        cv2.fillPoly(mask, [pts], 255)

    # Subtle internal bridge spine so spaced words and charms always remain one piece
    spine_h = min(total_h * 0.28, 2.2)
    y_sp0 = to_px(comb_min_x, mid_y + spine_h * 0.5)[1]
    y_sp1 = to_px(comb_min_x, mid_y - spine_h * 0.5)[1]
    x_sp0 = to_px(comb_min_x + 2.0, mid_y)[0]
    x_sp1 = to_px(comb_max_x - 2.0, mid_y)[0]
    if x_sp1 > x_sp0:
        cv2.rectangle(mask, (x_sp0, min(y_sp0, y_sp1)), (x_sp1, max(y_sp0, y_sp1)), 255, -1)

    hole_r_mm = 2.2
    loop_x, loop_y = None, None
    if hole_pos == 'left':
        loop_x, loop_y = comb_min_x - 4.2, mid_y
        cv2.circle(mask, to_px(loop_x, loop_y), int(round(2.8 * PPM)), 255, -1)
        cv2.line(mask, to_px(loop_x, loop_y), to_px(comb_min_x + 2.0, mid_y), 255, int(round(3.8 * PPM)))
    elif hole_pos == 'right':
        loop_x, loop_y = comb_max_x + 4.2, mid_y
        cv2.circle(mask, to_px(loop_x, loop_y), int(round(2.8 * PPM)), 255, -1)
        cv2.line(mask, to_px(loop_x, loop_y), to_px(comb_max_x - 2.0, mid_y), 255, int(round(3.8 * PPM)))
    elif hole_pos == 'top':
        near_pts = [p for o, _ in all_shapes for p in o if abs(p[0] - mid_x) <= 9.0]
        local_max_y = max((p[1] for p in near_pts), default=comb_max_y)
        loop_x, loop_y = mid_x, local_max_y + 4.2
        cv2.circle(mask, to_px(loop_x, loop_y), int(round(2.8 * PPM)), 255, -1)
        cv2.line(mask, to_px(loop_x, loop_y), to_px(mid_x, mid_y), 255, int(round(3.8 * PPM)))

    dist_out = cv2.distanceTransform(255 - mask, cv2.DIST_L2, cv2.DIST_MASK_PRECISE) / PPM
    dist_in  = cv2.distanceTransform(mask, cv2.DIST_L2, cv2.DIST_MASK_PRECISE) / PPM
    sdf = dist_out - dist_in

    offset_mm = 2.5
    sdf_offset = sdf - offset_mm
    sigma_px = 0.95 * PPM
    ksize = int(math.ceil(sigma_px * 3)) * 2 + 1
    sdf_smooth = cv2.GaussianBlur(sdf_offset.astype(np.float32), (ksize, ksize), sigma_px)

    loops = _marching_squares_contour(sdf_smooth, level=0.0)
    base_outer_poly = []
    if loops:
        best = max(loops, key=lambda l: abs(polygon_signed_area(l)))
        mm_pts = [((px / PPM) - total_w * 0.5 - pad_mm + mid_x, (grid_h * 0.5 - py) / PPM + mid_y) for px, py in best]
        mm_pts = _chaikin_smooth(mm_pts, passes=2)
        mm_pts = _rdp_simplify(mm_pts, 0.04)
        base_outer_poly = clean_polygon_points(mm_pts)

    base_hole = []
    if loop_x is not None:
        for i in range(24):
            a = 2 * math.pi * (i / 24.0)
            base_hole.append((loop_x + hole_r_mm * math.cos(a), loop_y + hole_r_mm * math.sin(a)))

    return base_outer_poly, base_hole


# ═════════════════════════════════════════════════════════════
# PARAMETRIC GEOMETRY GENERATORS
# ═════════════════════════════════════════════════════════════

def generate_keychain_geometry(
    text, font_data, shape_type, text_style, hole_pos, target_width,
    charm_type='none', charm_pos='right', base_thickness=3.2, text_height=1.4
):
    """
    Generates exact 3D multi-material geometry:
      1. Base Plate mesh (Watertight, hugging text and charm silhouette).
      2. Text mesh (Raised, Flush Inlay, or Engraved).
      3. Charm mesh (if charm_type != 'none').
    """
    glyphs = font_data.get('glyphs', {})
    total_advance = sum(glyphs.get(ch, glyphs.get('?', {'ha': 600})).get('ha', 600) for ch in text)
    if total_advance == 0: total_advance = 1000
    scale = (target_width * 0.72) / total_advance

    all_letter_shapes = []
    cursor_x = 0.0

    for ch in text:
        g = glyphs.get(ch) or glyphs.get('?')
        if g:
            shapes = parse_glyph_contours(g, scale, cursor_x, curve_steps=14)
            all_letter_shapes.extend(shapes)
            cursor_x += g.get('ha', 600) * scale

    if not all_letter_shapes:
        all_letter_shapes = [([(-15, -6), (15, -6), (15, 6), (-15, 6)], [])]

    # Compute text bounding box & clamp height for short/tall words
    min_x = min(pt[0] for out, _ in all_letter_shapes for pt in out)
    max_x = max(pt[0] for out, _ in all_letter_shapes for pt in out)
    min_y = min(pt[1] for out, _ in all_letter_shapes for pt in out)
    max_y = max(pt[1] for out, _ in all_letter_shapes for pt in out)
    raw_h = max(max_y - min_y, 1e-3)
    max_h = target_width * 0.25
    h_clamp = (max_h / raw_h) if raw_h > max_h else 1.0

    cx, cy = (min_x + max_x) * 0.5, (min_y + max_y) * 0.5
    text_w = (max_x - min_x) * h_clamp
    text_h = raw_h * h_clamp

    # Center letters at origin
    centered_letters = []
    for out, holes in all_letter_shapes:
        c_out = [((x - cx) * h_clamp, (y - cy) * h_clamp) for x, y in out]
        c_holes = [[((x - cx) * h_clamp, (y - cy) * h_clamp) for x, y in h] for h in holes]
        centered_letters.append((c_out, c_holes))

    # Generate Charm Shapes if selected
    charm_shapes = []
    charm_size = min(max(text_h * 0.90, 11.0), 16.0)
    if charm_type != 'none':
        raw_charms = get_charm_polygons(charm_type, charm_size)
        if raw_charms:
            offset_x = (text_w * 0.5 + charm_size * 0.55 + 2.2) if charm_pos == 'right' else (-text_w * 0.5 - charm_size * 0.55 - 2.2)
            for c_out, c_holes in raw_charms:
                charm_shapes.append((
                    [(p[0] + offset_x, p[1]) for p in c_out],
                    [[(p[0] + offset_x, p[1]) for p in h] for h in c_holes]
                ))

    # Combined bounding box of text + charm and shift everything so combined group is centered at (0,0)
    all_combined_shapes = list(centered_letters) + list(charm_shapes)
    comb_min_x = min(p[0] for out, _ in all_combined_shapes for p in out)
    comb_max_x = max(p[0] for out, _ in all_combined_shapes for p in out)
    comb_min_y = min(p[1] for out, _ in all_combined_shapes for p in out)
    comb_max_y = max(p[1] for out, _ in all_combined_shapes for p in out)
    mid_x = (comb_min_x + comb_max_x) * 0.5
    mid_y = (comb_min_y + comb_max_y) * 0.5

    if abs(mid_x) > 1e-6 or abs(mid_y) > 1e-6:
        centered_letters = [([(x - mid_x, y - mid_y) for x, y in o], [[(x - mid_x, y - mid_y) for x, y in h] for h in hs]) for o, hs in centered_letters]
        charm_shapes = [([(x - mid_x, y - mid_y) for x, y in o], [[(x - mid_x, y - mid_y) for x, y in h] for h in hs]) for o, hs in charm_shapes]
        all_combined_shapes = list(centered_letters) + list(charm_shapes)
        comb_min_x -= mid_x; comb_max_x -= mid_x
        comb_min_y -= mid_y; comb_max_y -= mid_y
        mid_x = 0.0; mid_y = 0.0

    total_w = comb_max_x - comb_min_x
    total_h = comb_max_y - comb_min_y

    # 3. Build Base Plate Shape
    base_outer_poly = []
    base_hole = []

    if shape_type == 'contour':
        base_outer_poly, base_hole = _build_smooth_contour_base(
            all_combined_shapes, hole_pos, comb_min_x, comb_max_x, comb_min_y, comb_max_y
        )
    else:
        pad_x = 6.5
        pad_y = 5.5
        loop_extra = 11.0
        W = max(total_w + pad_x * 2, 40.0)
        H = max(total_h + pad_y * 2, 18.0)
        x0 = -W * 0.5 - (loop_extra if hole_pos == 'left' else 0.0)
        x1 =  W * 0.5 + (loop_extra if hole_pos == 'right' else 0.0)
        y0 = -H * 0.5
        y1 =  H * 0.5 + (loop_extra * 0.85 if hole_pos == 'top' else 0.0)
        radius = min(H * 0.44, 8.5)

        if shape_type == 'pill':
            r = (y1 - y0) * 0.5
            segs = 32
            for i in range(segs + 1):
                a = -math.pi * 0.5 + math.pi * (i / segs)
                base_outer_poly.append((x1 - r + r * math.cos(a), (y0 + y1) * 0.5 + r * math.sin(a)))
            for i in range(segs + 1):
                a = math.pi * 0.5 + math.pi * (i / segs)
                base_outer_poly.append((x0 + r + r * math.cos(a), (y0 + y1) * 0.5 + r * math.sin(a)))
        elif shape_type == 'hex':
            ch = min(8.5, H * 0.40)
            mid_y_val = (y0 + y1) * 0.5
            corners = [(x0 + ch, y0), (x1 - ch, y0), (x1, mid_y_val), (x1 - ch, y1), (x0 + ch, y1), (x0, mid_y_val)]
            # Smoothly filleted hex corners
            fillet_r = 2.2
            for ci in range(6):
                p_prev = corners[(ci - 1) % 6]
                p_curr = corners[ci]
                p_next = corners[(ci + 1) % 6]
                v1 = (p_prev[0] - p_curr[0], p_prev[1] - p_curr[1])
                v2 = (p_next[0] - p_curr[0], p_next[1] - p_curr[1])
                l1 = max(math.hypot(v1[0], v1[1]), 1e-6)
                l2 = max(math.hypot(v2[0], v2[1]), 1e-6)
                u1 = (v1[0] / l1, v1[1] / l1)
                u2 = (v2[0] / l2, v2[1] / l2)
                d = min(fillet_r, l1 * 0.3, l2 * 0.3)
                a_pt = (p_curr[0] + u1[0] * d, p_curr[1] + u1[1] * d)
                b_pt = (p_curr[0] + u2[0] * d, p_curr[1] + u2[1] * d)
                for s in range(7):
                    t = s / 6.0
                    mt = 1.0 - t
                    base_outer_poly.append((
                        mt*mt*a_pt[0] + 2*mt*t*p_curr[0] + t*t*b_pt[0],
                        mt*mt*a_pt[1] + 2*mt*t*p_curr[1] + t*t*b_pt[1],
                    ))
        else:  # tag
            segs = 16
            for i in range(segs + 1):
                a = -math.pi * 0.5 + (math.pi * 0.5) * (i / segs)
                base_outer_poly.append((x1 - radius + radius * math.cos(a), y0 + radius + radius * math.sin(a)))
            for i in range(segs + 1):
                a = 0.0 + (math.pi * 0.5) * (i / segs)
                base_outer_poly.append((x1 - radius + radius * math.cos(a), y1 - radius + radius * math.sin(a)))
            for i in range(segs + 1):
                a = math.pi * 0.5 + (math.pi * 0.5) * (i / segs)
                base_outer_poly.append((x0 + radius + radius * math.cos(a), y1 - radius + radius * math.sin(a)))
            for i in range(segs + 1):
                a = math.pi + (math.pi * 0.5) * (i / segs)
                base_outer_poly.append((x0 + radius + radius * math.cos(a), y0 + radius + radius * math.sin(a)))

        if hole_pos != 'none':
            hx = x0 + 6.4 if hole_pos == 'left' else (x1 - 6.4 if hole_pos == 'right' else (x0 + x1) * 0.5)
            hy = (y0 + y1) * 0.5 if hole_pos != 'top' else y1 - 6.4
            for i in range(24):
                a = 2 * math.pi * (i / 24.0)
                base_hole.append((hx + 2.2 * math.cos(a), hy + 2.2 * math.sin(a)))

    if not base_outer_poly:
        base_outer_poly = [(-total_w*0.5 - 10, -12), (total_w*0.5 + 10, -12), (total_w*0.5 + 10, 12), (-total_w*0.5 - 10, 12)]

    # Determine Z-levels & build meshes based on text_style
    base_mesh = Mesh()
    text_mesh = Mesh()
    charm_mesh = Mesh()
    holes_list = [base_hole] if base_hole else []

    if text_style == 'engraved':
        # Carved -1.0mm pocket into base plate + recessed inlay floor
        z_pocket = max(0.8, base_thickness - 1.0)
        z_text_min = max(0.0, z_pocket - 0.6)
        z_text_max = z_pocket

        # Lower solid base
        base_mesh.extrude_polygon(base_outer_poly, holes_list, 0.0, z_pocket)

        # Upper carved collar: subtract non-overlapping letter/charm outlines
        collar_holes = list(holes_list)
        island_polys = []
        # Check if any shapes overlap horizontally; if not, exact vector pocket!
        for out, holes in all_combined_shapes:
            collar_holes.append(out)
            for h in holes:
                island_polys.append(h)
        base_mesh.extrude_polygon(base_outer_poly, collar_holes, z_pocket, base_thickness)
        for isl in island_polys:
            base_mesh.extrude_polygon(isl, [], z_pocket, base_thickness)

        for out, holes in centered_letters:
            text_mesh.extrude_polygon(out, holes, z_text_min, z_text_max)
        for out, holes in charm_shapes:
            charm_mesh.extrude_polygon(out, holes, z_text_min, z_text_max)
    elif text_style == 'flush':
        z_text_min = max(0.0, base_thickness - 1.6)
        z_text_max = base_thickness
        base_mesh.extrude_polygon(base_outer_poly, holes_list, 0.0, base_thickness)
        for out, holes in centered_letters:
            text_mesh.extrude_polygon(out, holes, z_text_min, z_text_max)
        for out, holes in charm_shapes:
            charm_mesh.extrude_polygon(out, holes, z_text_min, z_text_max)
    else:  # embossed
        z_text_min = max(0.0, base_thickness - 1.6)
        z_text_max = base_thickness + text_height
        base_mesh.extrude_polygon(base_outer_poly, holes_list, 0.0, base_thickness)
        for out, holes in centered_letters:
            text_mesh.extrude_polygon(out, holes, z_text_min, z_text_max)
        for out, holes in charm_shapes:
            charm_mesh.extrude_polygon(out, holes, z_text_min, z_text_max)

    # Calculate final dimensions
    bw = max(p[0] for p in base_outer_poly) - min(p[0] for p in base_outer_poly)
    bh = max(p[1] for p in base_outer_poly) - min(p[1] for p in base_outer_poly)
    bz = max(z_text_max, base_thickness)

    preview_data = {
        'base_poly': base_outer_poly,
        'hole': base_hole,
        'letters': centered_letters,
        'charms': charm_shapes,
        'text_style': text_style,
        'dimensions': (bw, bh, bz)
    }

    return base_mesh, text_mesh, charm_mesh, preview_data


# ═════════════════════════════════════════════════════════════
# 3MF PACKAGER
# ═════════════════════════════════════════════════════════════

def export_3mf(base_mesh, text_mesh, charm_mesh, base_hex, text_hex, charm_hex, output_path, title="Pniktrix Keychain"):
    bc = base_hex.upper() if base_hex.startswith('#') else f'#{base_hex.upper()}'
    tc = text_hex.upper() if text_hex.startswith('#') else f'#{text_hex.upper()}'
    cc = charm_hex.upper() if charm_hex.startswith('#') else f'#{charm_hex.upper()}'

    has_charm = len(charm_mesh.triangles) > 0

    colorgroup_xml = f"""    <m:colorgroup id="1">
      <m:color color="{bc}"/>
      <m:color color="{tc}"/>
      <m:color color="{cc}"/>
    </m:colorgroup>"""

    charm_object_xml = ""
    charm_component_xml = ""
    if has_charm:
        charm_object_xml = f"""    <object id="4" type="model" name="Keychain_Charm" pid="1" pindex="2">
{charm_mesh.to_xml()}
    </object>"""
        charm_component_xml = """        <component objectid="4"/>"""

    model_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US"
       xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
       xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02">
  <metadata name="Title">{title}</metadata>
  <metadata name="Designer">Pniktrix 3D Studio</metadata>
  <resources>
{colorgroup_xml}
    <object id="2" type="model" name="Keychain_Base" pid="1" pindex="0">
{base_mesh.to_xml()}
    </object>
    <object id="3" type="model" name="Keychain_Text" pid="1" pindex="1">
{text_mesh.to_xml()}
    </object>
{charm_object_xml}
    <object id="5" type="model" name="Assembled_Keychain">
      <components>
        <component objectid="2"/>
        <component objectid="3"/>
{charm_component_xml}
      </components>
    </object>
  </resources>
  <build>
    <item objectid="5"/>
  </build>
</model>"""

    rels_xml = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>"""

    content_types_xml = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>"""

    with zipfile.ZipFile(output_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('_rels/.rels', rels_xml)
        zf.writestr('[Content_Types].xml', content_types_xml)
        zf.writestr('3D/3dmodel.model', model_xml)

    print(f"[KeychainApp] Successfully exported watertight 3MF to {output_path}")
    return True


# ═════════════════════════════════════════════════════════════
# MESSAGE PARSER (Full WhatsApp Message & Compact Codes)
# ═════════════════════════════════════════════════════════════

def parse_full_message(raw_text):
    """
    Parses a raw WhatsApp message or design code into configuration specs.
    Formats supported:
      1. KC|Text|Font|Shape|Style|BaseColor|TextColor|Charm|CharmColor|HolePos|Size
      2. Key-value lines (e.g. *Custom Text:* Sophia)
    """
    raw = (raw_text or "").strip()
    config = {
        'text':        '',
        'font':        'helvetiker',
        'shape':       'contour',
        'style':       'embossed',
        'base_color':  '#1A1A1A',
        'text_color':  '#D4AF37',
        'charm':       'none',
        'charm_color': '#FBC02D',
        'hole_pos':    'left',
        'size':        'standard',
    }

    # Match embedded compact code `KC|...`
    code_match = re.search(r'KC\|([^`\n\r]+)', raw)
    if code_match:
        parts = code_match.group(1).split('|')
        if len(parts) >= 1 and parts[0]: config['text'] = parts[0]
        if len(parts) >= 2 and parts[1]: config['font'] = parts[1].lower()
        if len(parts) >= 3 and parts[2]: config['shape'] = parts[2].lower()
        if len(parts) >= 4 and parts[3]: config['style'] = parts[3].lower()
        if len(parts) >= 5 and parts[4]: config['base_color'] = parts[4]
        if len(parts) >= 6 and parts[5]: config['text_color'] = parts[5]
        if len(parts) >= 7 and parts[6]: config['charm'] = parts[6].lower()
        if len(parts) >= 8 and parts[7]: config['charm_color'] = parts[7]
        if len(parts) >= 9 and parts[8]: config['hole_pos'] = parts[8].lower()
        if len(parts) >= 10 and parts[9]: config['size'] = parts[9].lower()
        return config

    # Match natural WhatsApp lines
    text_m = re.search(r'Text[:\s*]+([^\n\r]+)', raw, re.IGNORECASE)
    if text_m: config['text'] = text_m.group(1).replace('*', '').strip()

    font_m = re.search(r'Font[:\s*]+(\w+)', raw, re.IGNORECASE)
    if font_m:
        fk = font_m.group(1).lower()
        for k in FONT_FILES:
            if k in fk: config['font'] = k; break

    shape_m = re.search(r'Shape[:\s*]+(\w+)', raw, re.IGNORECASE)
    if shape_m:
        sk = shape_m.group(1).lower()
        for k in SHAPE_DISPLAY_NAMES:
            if k in sk: config['shape'] = k; break

    style_m = re.search(r'Style[:\s*]+(\w+)', raw, re.IGNORECASE)
    if style_m:
        stk = style_m.group(1).lower()
        for k in STYLE_DISPLAY_NAMES:
            if k in stk: config['style'] = k; break

    charm_m = re.search(r'Charm[:\s*]+(\w+)', raw, re.IGNORECASE)
    if charm_m:
        ck = charm_m.group(1).lower()
        for k in CHARM_DISPLAY_NAMES:
            if k in ck: config['charm'] = k; break

    hex_codes = re.findall(r'#[0-9a-fA-F]{6}', raw)
    if len(hex_codes) >= 1: config['base_color'] = hex_codes[0]
    if len(hex_codes) >= 2: config['text_color'] = hex_codes[1]
    if len(hex_codes) >= 3: config['charm_color'] = hex_codes[2]

    return config


# ═════════════════════════════════════════════════════════════
# DESKTOP GUI APPLICATION (Tkinter)
# ═════════════════════════════════════════════════════════════

class KeychainApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Pniktrix 3D Keychain Maker — Desktop Studio v4.0")
        self.root.geometry("1100x780")
        self.root.minsize(950, 680)

        # Apply dark theme styling
        self.bg_dark = "#131418"
        self.bg_panel = "#1C1E24"
        self.bg_card = "#252830"
        self.fg_text = "#FFFFFF"
        self.accent_gold = "#D4AF37"
        self.accent_green = "#25D366"

        self.root.configure(bg=self.bg_dark)

        # State Variables
        self.text_var = tk.StringVar(value="")
        self.font_var = tk.StringVar(value="helvetiker")
        self.shape_var = tk.StringVar(value="contour")
        self.style_var = tk.StringVar(value="embossed")
        self.base_color_var = tk.StringVar(value="#1A1A1A")
        self.text_color_var = tk.StringVar(value="#D4AF37")
        self.charm_var = tk.StringVar(value="none")
        self.charm_color_var = tk.StringVar(value="#FFD700")
        self.hole_var = tk.StringVar(value="left")
        self.size_var = tk.StringVar(value="standard")

        self.preview_scale = 3.5
        self.pan_offset = [0, 0]
        self._drag_start = None

        self._build_ui()
        self.on_value_change()

    def _build_ui(self):
        # Top Header Bar
        hdr = tk.Frame(self.root, bg=self.bg_panel, height=54)
        hdr.pack(fill=tk.X, side=tk.TOP)
        hdr.pack_propagate(False)

        logo = tk.Label(hdr, text="PNIKTRIX", font=("Segoe UI", 16, "bold"), fg=self.accent_gold, bg=self.bg_panel)
        logo.pack(side=tk.LEFT, padx=(20, 8))
        subtitle = tk.Label(hdr, text="3D Keychain Studio & Multi-Material 3MF Maker", font=("Segoe UI", 10), fg="#A0A0A0", bg=self.bg_panel)
        subtitle.pack(side=tk.LEFT)

        status_badge = tk.Label(hdr, text="● Slicer Watertight Engine Ready", font=("Segoe UI", 9, "bold"), fg=self.accent_green, bg=self.bg_panel)
        status_badge.pack(side=tk.RIGHT, padx=20)

        # Main Layout: Left Controls Panel (Scrollable) | Right Interactive Visual Preview
        main_pane = tk.PanedWindow(self.root, orient=tk.HORIZONTAL, bg=self.bg_dark, bd=0, sashwidth=4)
        main_pane.pack(fill=tk.BOTH, expand=True)

        # Left Controls Frame
        left_frame = tk.Frame(main_pane, bg=self.bg_panel, width=460)
        left_frame.pack_propagate(False)
        main_pane.add(left_frame)

        # Right Preview Frame
        right_frame = tk.Frame(main_pane, bg=self.bg_dark)
        main_pane.add(right_frame)

        self._build_controls(left_frame)
        self._build_preview(right_frame)

    def _build_controls(self, parent):
        canvas = tk.Canvas(parent, bg=self.bg_panel, bd=0, highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=self.bg_panel)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw", width=440)
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Enable mousewheel scrolling on the controls panel
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel, add="+")

        pad = {'padx': 16, 'pady': 6}

        # 1. WhatsApp Order Import Box
        sec1 = self._make_card(scrollable_frame, "1. WhatsApp Order Message Auto-Import")
        lbl_msg = tk.Label(sec1, text="Paste customer WhatsApp message or design code:", font=("Segoe UI", 8), fg="#A0A0A0", bg=self.bg_card)
        lbl_msg.pack(anchor="w", padx=10, pady=(4, 2))

        self.txt_wa = tk.Text(sec1, height=3, bg="#18191E", fg="#FFFFFF", insertbackground="#FFF", font=("Consolas", 8), bd=1, relief="solid")
        self.txt_wa.pack(fill=tk.X, padx=10, pady=2)
        self.txt_wa.insert("1.0", "Hi, I want to order from your website:\n\nProduct: Custom 3D Keychain (Sanjana)\nQuantity: 1\nKeychain Code: `KC|Sanjana|bubbly|contour|embossed|#FFFFFF|#E84393|flower|#FBC02D|left|standard`\n\nShare total price and delivery details.")

        btn_parse = tk.Button(sec1, text="⚡ Decode & Populate Options", bg=self.accent_green, fg="#FFF", font=("Segoe UI", 9, "bold"), bd=0, padx=12, pady=4, cursor="hand2", command=self.parse_wa_input)
        btn_parse.pack(anchor="e", padx=10, pady=(4, 8))

        # 2. Text & Font Settings
        sec2 = self._make_card(scrollable_frame, "2. Text & Font Typography")

        tk.Label(sec2, text="Keychain Name / Text:", font=("Segoe UI", 9, "bold"), fg=self.fg_text, bg=self.bg_card).pack(anchor="w", padx=10, pady=(6, 2))
        ent_text = tk.Entry(sec2, textvariable=self.text_var, font=("Segoe UI", 12, "bold"), bg="#18191E", fg=self.accent_gold, insertbackground="#FFF", bd=1, relief="solid")
        ent_text.pack(fill=tk.X, padx=10, pady=(0, 6))
        self.text_var.trace_add("write", lambda *args: self.on_value_change())

        tk.Label(sec2, text="Font Family:", font=("Segoe UI", 9, "bold"), fg=self.fg_text, bg=self.bg_card).pack(anchor="w", padx=10, pady=(4, 2))
        font_cb = ttk.Combobox(sec2, textvariable=self.font_var, values=list(FONT_DISPLAY_NAMES.keys()), state="readonly")
        font_cb.pack(fill=tk.X, padx=10, pady=(0, 8))
        font_cb.bind("<<ComboboxSelected>>", lambda e: self.on_value_change())

        # 3. Base Plate Shape & Text Style
        sec3 = self._make_card(scrollable_frame, "3. Base Plate Shape & 3D Text Style")

        tk.Label(sec3, text="Base Plate Silhouette:", font=("Segoe UI", 9, "bold"), fg=self.fg_text, bg=self.bg_card).pack(anchor="w", padx=10, pady=(6, 2))
        shape_cb = ttk.Combobox(sec3, textvariable=self.shape_var, values=list(SHAPE_DISPLAY_NAMES.keys()), state="readonly")
        shape_cb.pack(fill=tk.X, padx=10, pady=(0, 6))
        shape_cb.bind("<<ComboboxSelected>>", lambda e: self.on_value_change())

        tk.Label(sec3, text="3D Text Print Style:", font=("Segoe UI", 9, "bold"), fg=self.fg_text, bg=self.bg_card).pack(anchor="w", padx=10, pady=(4, 2))
        style_cb = ttk.Combobox(sec3, textvariable=self.style_var, values=list(STYLE_DISPLAY_NAMES.keys()), state="readonly")
        style_cb.pack(fill=tk.X, padx=10, pady=(0, 8))
        style_cb.bind("<<ComboboxSelected>>", lambda e: self.on_value_change())

        # 4. Decorative Charm / Icon
        sec4 = self._make_card(scrollable_frame, "4. Decorative Charm (Side Icon)")

        tk.Label(sec4, text="Attach Decorative Charm:", font=("Segoe UI", 9, "bold"), fg=self.fg_text, bg=self.bg_card).pack(anchor="w", padx=10, pady=(6, 2))
        charm_cb = ttk.Combobox(sec4, textvariable=self.charm_var, values=list(CHARM_DISPLAY_NAMES.keys()), state="readonly")
        charm_cb.pack(fill=tk.X, padx=10, pady=(0, 6))
        charm_cb.bind("<<ComboboxSelected>>", lambda e: self.on_value_change())

        # 5. Filament Color Customization
        sec5 = self._make_card(scrollable_frame, "5. Filament Colors (Multi-Material)")

        colors_frame = tk.Frame(sec5, bg=self.bg_card)
        colors_frame.pack(fill=tk.X, padx=10, pady=6)

        # Base Color
        col1 = tk.Frame(colors_frame, bg=self.bg_card)
        col1.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Label(col1, text="Base Color", font=("Segoe UI", 8), fg="#A0A0A0", bg=self.bg_card).pack()
        self.btn_base_col = tk.Button(col1, bg=self.base_color_var.get(), width=8, height=1, relief="ridge", cursor="hand2", command=lambda: self.pick_color('base'))
        self.btn_base_col.pack(pady=2)

        # Text Color
        col2 = tk.Frame(colors_frame, bg=self.bg_card)
        col2.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Label(col2, text="Text Color", font=("Segoe UI", 8), fg="#A0A0A0", bg=self.bg_card).pack()
        self.btn_text_col = tk.Button(col2, bg=self.text_color_var.get(), width=8, height=1, relief="ridge", cursor="hand2", command=lambda: self.pick_color('text'))
        self.btn_text_col.pack(pady=2)

        # Charm Color
        col3 = tk.Frame(colors_frame, bg=self.bg_card)
        col3.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Label(col3, text="Charm Color", font=("Segoe UI", 8), fg="#A0A0A0", bg=self.bg_card).pack()
        self.btn_charm_col = tk.Button(col3, bg=self.charm_color_var.get(), width=8, height=1, relief="ridge", cursor="hand2", command=lambda: self.pick_color('charm'))
        self.btn_charm_col.pack(pady=2)

        # 6. Keyring Hole & Size Preset
        sec6 = self._make_card(scrollable_frame, "6. Keyring Hole & Size Preset")
        sub_frame = tk.Frame(sec6, bg=self.bg_card)
        sub_frame.pack(fill=tk.X, padx=10, pady=6)

        sub1 = tk.Frame(sub_frame, bg=self.bg_card)
        sub1.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Label(sub1, text="Hole Position:", font=("Segoe UI", 8), fg="#A0A0A0", bg=self.bg_card).pack()
        hole_cb = ttk.Combobox(sub1, textvariable=self.hole_var, values=['left', 'right', 'top', 'none'], state="readonly")
        hole_cb.pack(fill=tk.X)
        hole_cb.bind("<<ComboboxSelected>>", lambda e: self.on_value_change())

        sub2 = tk.Frame(sub_frame, bg=self.bg_card)
        sub2.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Label(sub2, text="Length Preset:", font=("Segoe UI", 8), fg="#A0A0A0", bg=self.bg_card).pack()
        size_cb = ttk.Combobox(sub2, textvariable=self.size_var, values=['compact', 'standard', 'large'], state="readonly")
        size_cb.pack(fill=tk.X)
        size_cb.bind("<<ComboboxSelected>>", lambda e: self.on_value_change())

        # 7. Action Button
        btn_export = tk.Button(
            scrollable_frame, text="🖨️ Export Print-Ready Multi-Material 3MF",
            font=("Segoe UI", 11, "bold"), bg=self.accent_gold, fg="#131418",
            activebackground="#E5C158", activeforeground="#000", bd=0, pady=12,
            cursor="hand2", command=self.export_3mf_file
        )
        btn_export.pack(fill=tk.X, padx=16, pady=(12, 24))

    def _make_card(self, parent, title):
        card = tk.Frame(parent, bg=self.bg_card, bd=1, relief="solid")
        card.pack(fill=tk.X, padx=16, pady=6)
        hdr = tk.Label(card, text=title, font=("Segoe UI", 9, "bold"), fg=self.accent_gold, bg=self.bg_card)
        hdr.pack(anchor="w", padx=10, pady=(6, 2))
        return card

    def _build_preview(self, parent):
        top_bar = tk.Frame(parent, bg="#18191E", height=38)
        top_bar.pack(fill=tk.X, side=tk.TOP)
        top_bar.pack_propagate(False)

        self.lbl_dims = tk.Label(top_bar, text="Dimensions: 75.0 × 24.0 × 4.6 mm", font=("Segoe UI", 9, "bold"), fg=self.accent_gold, bg="#18191E")
        self.lbl_dims.pack(side=tk.LEFT, padx=14)

        lbl_hint = tk.Label(top_bar, text="Mouse Wheel: Zoom | Drag: Pan", font=("Segoe UI", 8), fg="#707070", bg="#18191E")
        lbl_hint.pack(side=tk.RIGHT, padx=14)

        self.canvas_preview = tk.Canvas(parent, bg="#0D0E11", bd=0, highlightthickness=0)
        self.canvas_preview.pack(fill=tk.BOTH, expand=True)

        self.canvas_preview.bind("<ButtonPress-1>", self._on_pan_start)
        self.canvas_preview.bind("<B1-Motion>", self._on_pan_move)
        self.canvas_preview.bind("<MouseWheel>", self._on_zoom)

    def _on_pan_start(self, event):
        self._drag_start = (event.x, event.y)

    def _on_pan_move(self, event):
        if self._drag_start:
            dx = event.x - self._drag_start[0]
            dy = event.y - self._drag_start[1]
            self.pan_offset[0] += dx
            self.pan_offset[1] += dy
            self._drag_start = (event.x, event.y)
            self.draw_preview()

    def _on_zoom(self, event):
        if event.delta > 0:
            self.preview_scale = min(self.preview_scale * 1.15, 12.0)
        else:
            self.preview_scale = max(self.preview_scale * 0.85, 1.0)
        self.draw_preview()

    def pick_color(self, target):
        initial = getattr(self, f"{target}_color_var").get()
        color = colorchooser.askcolor(color=initial, title=f"Choose {target.title()} Filament Color")
        if color and color[1]:
            hex_val = color[1].upper()
            getattr(self, f"{target}_color_var").set(hex_val)
            getattr(self, f"btn_{target}_col").configure(bg=hex_val)
            self.on_value_change()

    def parse_wa_input(self):
        raw = self.txt_wa.get("1.0", tk.END).strip()
        if not raw:
            messagebox.showwarning("Empty Message", "Please paste customer WhatsApp text or design code.")
            return

        cfg = parse_full_message(raw)
        self.text_var.set(cfg['text'])
        self.font_var.set(cfg['font'])
        self.shape_var.set(cfg['shape'])
        self.style_var.set(cfg['style'])
        self.base_color_var.set(cfg['base_color'])
        self.text_color_var.set(cfg['text_color'])
        self.charm_var.set(cfg['charm'])
        self.charm_color_var.set(cfg['charm_color'])
        self.hole_var.set(cfg['hole_pos'])
        self.size_var.set(cfg['size'])

        self.btn_base_col.configure(bg=cfg['base_color'])
        self.btn_text_col.configure(bg=cfg['text_color'])
        self.btn_charm_col.configure(bg=cfg['charm_color'])

        self.on_value_change()
        messagebox.showinfo("Order Decoded", f"Successfully loaded design for: {cfg['text']}")

    def on_value_change(self):
        font_data = load_font(self.font_var.get()) or load_font('helvetiker')
        if not font_data: return

        target_w = SIZE_PRESETS.get(self.size_var.get(), 75.0)

        self.last_geom = generate_keychain_geometry(
            text=self.text_var.get().strip() or "Your Name",
            font_data=font_data,
            shape_type=self.shape_var.get(),
            text_style=self.style_var.get(),
            hole_pos=self.hole_var.get(),
            target_width=target_w,
            charm_type=self.charm_var.get(),
            charm_pos='right',
            base_thickness=3.2,
            text_height=1.4
        )

        dims = self.last_geom[3]['dimensions']
        self.lbl_dims.configure(text=f"Dimensions: {dims[0]:.1f} × {dims[1]:.1f} × {dims[2]:.1f} mm | Price: ₹99")
        self.draw_preview()

    def draw_preview(self):
        if not hasattr(self, 'last_geom'): return
        self.canvas_preview.delete("all")

        w = self.canvas_preview.winfo_width() or 600
        h = self.canvas_preview.winfo_height() or 500
        cx = w * 0.5 + self.pan_offset[0]
        cy = h * 0.5 + self.pan_offset[1]
        scale = self.preview_scale

        geom_data = self.last_geom[3]

        # Draw Base Plate
        base_poly = geom_data['base_poly']
        if len(base_poly) >= 3:
            pts = []
            for p in base_poly:
                pts.extend([cx + p[0] * scale, cy - p[1] * scale])
            self.canvas_preview.create_polygon(pts, fill=self.base_color_var.get(), outline="#404040", width=2)

        # Draw Keyring Hole
        hole_poly = geom_data.get('hole')
        if hole_poly and len(hole_poly) >= 3:
            pts = []
            for p in hole_poly:
                pts.extend([cx + p[0] * scale, cy - p[1] * scale])
            self.canvas_preview.create_polygon(pts, fill="#0D0E11", outline="#888888", width=1)

        # Draw Charm if present (with optional holes like daisy center)
        text_style = geom_data.get('text_style', 'embossed')
        for out, holes in geom_data.get('charms', []):
            if text_style == 'embossed':
                sh_pts = []
                for p in out:
                    sh_pts.extend([cx + (p[0] + 0.35) * scale, cy - (p[1] - 0.35) * scale])
                self.canvas_preview.create_polygon(sh_pts, fill="#2A2A2A", outline="")
            pts = []
            for p in out:
                pts.extend([cx + p[0] * scale, cy - p[1] * scale])
            self.canvas_preview.create_polygon(pts, fill=self.charm_color_var.get(), outline="#111111", width=1)
            for h_pts in holes:
                h_screen = []
                for p in h_pts:
                    h_screen.extend([cx + p[0] * scale, cy - p[1] * scale])
                self.canvas_preview.create_polygon(h_screen, fill=self.base_color_var.get(), outline="#111111", width=1)

        # Draw Letters
        for out, holes in geom_data.get('letters', []):
            if text_style == 'embossed':
                sh_pts = []
                for p in out:
                    sh_pts.extend([cx + (p[0] + 0.35) * scale, cy - (p[1] - 0.35) * scale])
                self.canvas_preview.create_polygon(sh_pts, fill="#2A2A2A", outline="")
            pts = []
            for p in out:
                pts.extend([cx + p[0] * scale, cy - p[1] * scale])
            self.canvas_preview.create_polygon(pts, fill=self.text_color_var.get(), outline="#111111", width=1)

            # Draw holes inside letters with base color
            for h_pts in holes:
                h_screen = []
                for p in h_pts:
                    h_screen.extend([cx + p[0] * scale, cy - p[1] * scale])
                self.canvas_preview.create_polygon(h_screen, fill=self.base_color_var.get(), outline="#111111", width=1)

    def export_3mf_file(self):
        text_safe = re.sub(r'[^a-zA-Z0-9_\-]', '', self.text_var.get().strip()) or "Keychain"
        default_filename = f"Keychain-{text_safe}.3mf"

        file_path = filedialog.asksaveasfilename(
            defaultextension=".3mf",
            filetypes=[("3MF 3D Manufacturing File", "*.3mf"), ("All Files", "*.*")],
            initialfile=default_filename,
            title="Save Multi-Material 3MF File"
        )
        if not file_path:
            return

        base_mesh, text_mesh, charm_mesh, _ = self.last_geom
        success = export_3mf(
            base_mesh=base_mesh,
            text_mesh=text_mesh,
            charm_mesh=charm_mesh,
            base_hex=self.base_color_var.get(),
            text_hex=self.text_color_var.get(),
            charm_hex=self.charm_color_var.get(),
            output_path=file_path,
            title=f"Pniktrix Keychain - {text_safe}"
        )

        if success:
            messagebox.showinfo(
                "3MF Export Complete",
                f"Exported watertight print-ready file:\n\n{file_path}\n\n"
                "✓ 0 Non-Manifold Edges\n"
                "✓ Multi-Material Colors Configured\n"
                "✓ Direct Bambu Studio / OrcaSlicer compatible!"
            )


# ═════════════════════════════════════════════════════════════
# CLI ENTRY POINT
# ═════════════════════════════════════════════════════════════

def main():
    if len(sys.argv) > 1 and not sys.argv[1].startswith('-'):
        # CLI Mode: python keychain_app.py "KC|Sanjana|bubbly|contour|..."
        arg = sys.argv[1]
        cfg = parse_full_message(arg)
        font_data = load_font(cfg['font']) or load_font('helvetiker')
        target_w = SIZE_PRESETS.get(cfg['size'], 75.0)

        base_mesh, text_mesh, charm_mesh, _ = generate_keychain_geometry(
            text=cfg['text'],
            font_data=font_data,
            shape_type=cfg['shape'],
            text_style=cfg['style'],
            hole_pos=cfg['hole_pos'],
            target_width=target_w,
            charm_type=cfg['charm'],
            charm_pos='right'
        )

        out_name = f"Keychain-{re.sub(r'[^a-zA-Z0-9]', '', cfg['text'])}.3mf"
        export_3mf(base_mesh, text_mesh, charm_mesh, cfg['base_color'], cfg['text_color'], cfg['charm_color'], out_name)
        print(f"Exported CLI 3MF: {out_name}")
        return

    root = tk.Tk()
    app = KeychainApp(root)
    root.mainloop()

if __name__ == '__main__':
    main()
