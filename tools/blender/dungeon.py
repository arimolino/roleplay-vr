# Biblioteca nel dungeon: scena procedurale per il panorama stereo 360 (Cycles).
# Coordinate: si ragiona in coordinate three.js (x destra, y su, z verso chi guarda)
# e si converte in Blender (x, -z, y). Il giocatore ha gli occhi in (0,0,0).
import bpy, bmesh, math, random, sys
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
RES = int(ARGS[0]) if ARGS else 1024
SAMPLES = int(ARGS[1]) if len(ARGS) > 1 else 32
OUT = ARGS[2] if len(ARGS) > 2 else '/tmp/blend/out/pano'
VOL = (ARGS[3] == '1') if len(ARGS) > 3 else True

random.seed(7)
rnd = random.random
D2R = math.pi / 180
R, FLOOR, CEIL = 6.0, -1.2, 3.9
W = 2 * R * math.tan(math.pi / 12) + .02
WALLR = 6.35

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def frame(a_deg=0, r=0.0):
    a = a_deg * D2R; c, s = math.cos(a), math.sin(a)
    return Matrix(((c, 0, -s, s * r), (-s, 0, -c, c * r), (0, 1, 0, 0), (0, 0, 0, 1)))

WORLD = frame(0, 0)
def T(x, y, z): return Vector((x, -z, y))

# ---------- materiali ----------
def node_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bsdf = nt.nodes['Principled BSDF']; return m, nt, bsdf

def ramp(nt, stops, interp='LINEAR'):
    r = nt.nodes.new('ShaderNodeValToRGB'); cr = r.color_ramp; cr.interpolation = interp
    while len(cr.elements) < len(stops): cr.elements.new(0)
    for el, (p, c) in zip(cr.elements, stops): el.position = p; el.color = (*c, 1)
    return r

def stone_mat(name, base=(.16, .135, .11), var=.35, moss=False):
    m, nt, b = node_mat(name); L = nt.links
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    isl = nt.nodes.new('ShaderNodeObjectInfo')
    rpi = nt.nodes.new('ShaderNodeGeometry') if False else None
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 3.0; n1.inputs['Detail'].default_value = 10; n1.inputs['Roughness'].default_value = .62
    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 28; n2.inputs['Detail'].default_value = 6
    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 9
    L.new(tc.outputs['Object'], n1.inputs['Vector']); L.new(tc.outputs['Object'], n2.inputs['Vector']); L.new(tc.outputs['Object'], vor.inputs['Vector'])
    # variazione per singola pietra
    attr = nt.nodes.new('ShaderNodeAttribute'); attr.attribute_name = 'rnd'
    k = base
    cr = ramp(nt, [(0, (k[0]*.55, k[1]*.55, k[2]*.55)), (.5, k), (1, (k[0]*1.45, k[1]*1.35, k[2]*1.25))])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'FLOAT'; mix.inputs['Factor'].default_value = .5
    L.new(attr.outputs['Fac'], mix.inputs['A']); L.new(n1.outputs['Fac'], mix.inputs['B'])
    L.new(mix.outputs['Result'], cr.inputs['Fac'])
    col = cr.outputs['Color']
    # sporco e muschio nelle cavità
    dirt = nt.nodes.new('ShaderNodeMix'); dirt.data_type = 'RGBA'; dirt.blend_type = 'MULTIPLY'
    dirt.inputs['Factor'].default_value = .55
    cr2 = ramp(nt, [(0, (.35, .33, .3)), (.6, (1, 1, 1))]); L.new(n2.outputs['Fac'], cr2.inputs['Fac'])
    L.new(col, dirt.inputs['A']); L.new(cr2.outputs['Color'], dirt.inputs['B']); col = dirt.outputs['Result']
    if moss:
        sep = nt.nodes.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sep.inputs[0])
        mr = ramp(nt, [(0, (1, 1, 1)), (.25, (0, 0, 0))]); L.new(sep.outputs['Z'], mr.inputs['Fac'])
        mm = nt.nodes.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; L.new(mr.outputs['Color'], mm.inputs[0]); L.new(n1.outputs['Fac'], mm.inputs[1])
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; L.new(mm.outputs[0], mx.inputs['Factor'])
        L.new(col, mx.inputs['A']); mx.inputs['B'].default_value = (.05, .07, .025, 1); col = mx.outputs['Result']
    L.new(col, b.inputs['Base Color'])
    rr = ramp(nt, [(0, (.78, .78, .78)), (1, (.97, .97, .97))]); L.new(n2.outputs['Fac'], rr.inputs['Fac']); L.new(rr.outputs['Color'], b.inputs['Roughness'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .55; bump.inputs['Distance'].default_value = .02
    add = nt.nodes.new('ShaderNodeMath'); add.operation = 'ADD'
    L.new(n2.outputs['Fac'], add.inputs[0]); L.new(vor.outputs['Distance'], add.inputs[1])
    L.new(add.outputs[0], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m

def wood_mat(name, base=(.09, .05, .025)):
    m, nt, b = node_mat(name); L = nt.links
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1, 1, 14)
    L.new(tc.outputs['Object'], mp.inputs['Vector'])
    wv = nt.nodes.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'Z'
    wv.inputs['Scale'].default_value = 2.2; wv.inputs['Distortion'].default_value = 9; wv.inputs['Detail'].default_value = 6
    L.new(mp.outputs['Vector'], wv.inputs['Vector'])
    attr = nt.nodes.new('ShaderNodeAttribute'); attr.attribute_name = 'rnd'
    k = base
    cr = ramp(nt, [(0, (k[0]*.5, k[1]*.5, k[2]*.5)), (1, (k[0]*1.4, k[1]*1.35, k[2]*1.3))])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'FLOAT'; mix.inputs['Factor'].default_value = .35
    L.new(wv.outputs['Fac'], mix.inputs['A']); L.new(attr.outputs['Fac'], mix.inputs['B']); L.new(mix.outputs['Result'], cr.inputs['Fac'])
    L.new(cr.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .72
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .25; L.new(wv.outputs['Fac'], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m

def book_mat():
    m, nt, b = node_mat('libri'); L = nt.links
    attr = nt.nodes.new('ShaderNodeAttribute'); attr.attribute_name = 'rnd'
    pal = [(.16, .035, .03), (.11, .06, .035), (.05, .075, .045), (.035, .05, .085), (.14, .09, .04), (.2, .15, .07),
           (.07, .045, .085), (.045, .035, .03), (.18, .12, .07), (.09, .1, .04), (.22, .18, .11), (.12, .025, .04)]
    cr = ramp(nt, [(i / len(pal), c) for i, c in enumerate(pal)], 'CONSTANT'); L.new(attr.outputs['Fac'], cr.inputs['Fac'])
    tc = nt.nodes.new('ShaderNodeTexCoord'); n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 60
    L.new(tc.outputs['Object'], n.inputs['Vector'])
    # fasce dorate sul dorso: bande orizzontali in coordinate locali dell'isola, approssimate con onda
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = .4
    L.new(cr.outputs['Color'], mx.inputs['A']); L.new(n.outputs['Color'], mx.inputs['B'])
    L.new(mx.outputs['Result'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .6
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .15; L.new(n.outputs['Fac'], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m

def simple(name, col, rough=.6, metal=0., emit=None, estr=0.):
    m, nt, b = node_mat(name)
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = estr
    return m

def emission(name, col, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes):
        if n.type == 'BSDF_PRINCIPLED': nt.nodes.remove(n)
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*col, 1); e.inputs['Strength'].default_value = strength
    nt.links.new(e.outputs[0], nt.nodes['Material Output'].inputs['Surface']); return m

def image_mat(name, path, rough=.9):
    m, nt, b = node_mat(name)
    im = nt.nodes.new('ShaderNodeTexImage'); im.image = bpy.data.images.load(path)
    nt.links.new(im.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = rough
    return m

M = {
    'wall': stone_mat('muro', (.085, .075, .065), moss=True),
    'floor': stone_mat('pavimento', (.07, .062, .055)),
    'dress': stone_mat('pietra_lavorata', (.11, .095, .08)),
    'wood': wood_mat('legno', (.085, .045, .022)),
    'dwood': wood_mat('legno_scuro', (.04, .022, .012)),
    'books': book_mat(),
    'mortar': simple('malta', (.025, .022, .02), .95),
    'iron': simple('ferro', (.035, .033, .032), .55, .85),
    'wax': simple('cera', (.55, .48, .36), .45),
    'paper': simple('pagine', (.5, .43, .3), .9),
    'redbook': simple('libro_rosso', (.32, .02, .015), .45),
    'cloth': simple('stendardo', (.13, .012, .016), .95),
    'gold': simple('oro', (.55, .38, .12), .35, 1.),
    'embers': emission('braci', (1., .28, .05), 7.),
    'wick': emission('stoppino', (1., .55, .2), 12.),
    'dark': emission('buio', (0, 0, 0), 0),
}
M['sky'] = emission('cielo', (.03, .05, .11), 1.)
M['moon'] = emission('luna', (.8, .85, 1.), 6.)
M['rebus'] = image_mat('pergamena', __import__('os').path.join(__import__('os').path.dirname(__file__), 'rebus.png'))

# ---------- costruzione mesh ----------
class Build:
    def __init__(s): s.bm = {}; s.isl = {}
    def get(s, k):
        if k not in s.bm:
            b = bmesh.new(); b.faces.layers.float.new('rnd'); s.bm[k] = b
        return s.bm[k]
    def box(s, mat, fr, x, y, z, sx, sy, sz, rx=0, ry=0, rz=0, rv=None):
        b = s.get(mat)
        loc = Matrix.Translation((x, y, z)) @ (Matrix.Rotation(ry, 4, 'Y') @ Matrix.Rotation(rx, 4, 'X') @ Matrix.Rotation(rz, 4, 'Z'))
        sm = Matrix.Diagonal((sx, sy, sz, 1))
        res = bmesh.ops.create_cube(b, size=1, matrix=fr @ loc @ sm)
        lay = b.faces.layers.float['rnd']; v = rnd() if rv is None else rv
        fs = set(f for vv in res['verts'] for f in vv.link_faces)
        for f in fs: f[lay] = v
    def cyl(s, mat, fr, x, y, z, r1, r2, h, seg=12, rx=0, rz=0, cap=True):
        b = s.get(mat)
        mtx = fr @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(rx, 4, 'X') @ Matrix.Rotation(-math.pi / 2, 4, 'X')
        res = bmesh.ops.create_cone(b, cap_ends=cap, segments=seg, radius1=r1, radius2=r2, depth=h, matrix=mtx)
        lay = b.faces.layers.float['rnd']; v = rnd()
        for f in set(f for vv in res['verts'] for f in vv.link_faces): f[lay] = v
    def finish(s, bevel=None):
        for k, b in s.bm.items():
            me = bpy.data.meshes.new(k); b.to_mesh(me); b.free()
            # trasferisce l'attributo per faccia come attributo "rnd"
            ob = bpy.data.objects.new(k, me); sc.collection.objects.link(ob)
            me.materials.append(M[k.split('#')[0]])
            for p in me.polygons: p.use_smooth = False
            bw = (bevel or {}).get(k.split('#')[0])
            if bw:
                md = ob.modifiers.new('bevel', 'BEVEL'); md.width = bw; md.segments = 2; md.limit_method = 'ANGLE'; md.harden_normals = False
        s.bm = {}

B = Build()

# muri: blocchi irregolari su tutto il cerchio
y = FLOOR
row = 0
while y < CEIL + .2:
    h = .26 + rnd() * .1
    a = rnd() * 10
    while a < 360 + 0:
        ln = .45 + rnd() * .5
        da = ln / WALLR / D2R
        ac = a + da / 2
        fr = frame(ac, WALLR + .15 + (rnd() - .5) * .03)
        B.box('wall', fr, 0, y + h / 2, 0, ln - .025, h - .025, .3, rz=(rnd() - .5) * .02, ry=(rnd() - .5) * .03)
        a += da
    y += h; row += 1
# malta dietro
bm = B.get('mortar'); bmesh.ops.create_cone(bm, cap_ends=False, segments=96, radius1=WALLR + .2, radius2=WALLR + .2, depth=CEIL - FLOOR + .6,
                                            matrix=Matrix.Translation((0, 0, (CEIL + FLOOR) / 2)))

# pavimento a lastre
x0 = -7.0
xs = []
x = x0
while x < 7:
    w = .4 + rnd() * .35; xs.append((x, w)); x += w
for (x, w) in xs:
    z = -7.0
    while z < 7:
        d = .35 + rnd() * .5
        cx, cz = x + w / 2, z + d / 2
        if cx * cx + cz * cz < (WALLR + .3) ** 2:
            B.box('floor', WORLD, cx, FLOOR - .06 + (rnd() - .5) * .015, cz, w - .03, .12, d - .03, rx=(rnd() - .5) * .012, rz=(rnd() - .5) * .012)
        z += d
bm = B.get('mortar'); bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=WALLR + .4, matrix=Matrix.Translation((0, 0, FLOOR - .1)))

# volta: cupola ribassata di conci
Rv = WALLR + .15; H0 = CEIL + .1; Hv = 2.0
ring = 0
phi = 0.0
while phi < math.pi / 2 - .12:
    dphi = .11
    rr = Rv * math.cos(phi); zz = H0 + Hv * math.sin(phi)
    n = max(6, int(2 * math.pi * rr / (.55 + rnd() * .1)))
    off = rnd() * 360
    for i in range(n):
        ac = off + (i + .5) * 360 / n
        fr = frame(ac, rr) @ Matrix.Translation((0, zz, 0)) @ Matrix.Rotation(-(phi + dphi / 2) * (Hv / Rv) * 1.6, 4, 'X')
        B.box('wall', fr, 0, 0, 0, 2 * math.pi * rr / n - .03, .3, Hv * dphi * 1.3, ry=(rnd() - .5) * .03)
    phi += dphi; ring += 1
bm = B.get('mortar'); _r = bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=1, matrix=Matrix.Translation((0, 0, H0 - .2)) @ Matrix.Diagonal((Rv + .3, Rv + .3, Hv + .3, 1)))
bmesh.ops.delete(bm, geom=[v for v in _r['verts'] if v.co.z < H0 - .25], context='VERTS')

# costoloni
for zc in (-1.2, -3.6):
    rz = math.sqrt(WALLR ** 2 - zc ** 2) - .1
    for i in range(24):
        t0 = i / 24 * math.pi; t1 = (i + 1) / 24 * math.pi; tm = (t0 + t1) / 2
        px = math.cos(tm) * rz; py = 1.1 + math.sin(tm) * (CEIL + 1.6 - 1.1)
        B.box('dress', WORLD, px, py, zc, .3, .34, rz * (t1 - t0) * 1.25, rz=0, rx=0, ry=0) if False else None
        fr = WORLD @ Matrix.Translation((px, py, zc)) @ Matrix.Rotation(tm, 4, 'Z')
        B.box('dress', fr, 0, 0, 0, .34, rz * (t1 - t0) * 1.3, .32)

# torce
torch_pos = []
for yaw in (-75, -15, 15, 75):
    fr = frame(yaw, WALLR - .02)
    yy = 1.55
    B.box('iron', fr, 0, yy - .25, -.02, .14, .34, .06)
    B.cyl('dwood', fr, 0, yy + .02, .14, .03, .025, .55, 8, rx=-.35)
    B.cyl('iron', fr, 0, yy + .24, .24, .04, .085, .13, 10)
    B.cyl('embers', fr, 0, yy + .31, .245, .07, .07, .02, 10)
    torch_pos.append((fr @ Vector((0, yy + .45, .27, 1))).to_3d())

# braciere
BR = T(0, 0, -3.6)
frb = Matrix.Translation(BR) @ WORLD
for i in range(3):
    a = i / 3 * math.pi * 2
    B.box('iron', frb, math.cos(a) * .24, FLOOR + .5, math.sin(a) * .24, .05, 1.02, .05, rx=math.sin(a) * .25, rz=-math.cos(a) * .25)
B.cyl('iron', frb, 0, FLOOR + 1.05, 0, .24, .44, .26, 18, cap=False)
B.cyl('iron', frb, 0, FLOOR + .93, 0, .24, .24, .02, 18)
for i in range(26):
    a = rnd() * 6.28; r = rnd() * .32
    B.box('embers', frb, math.cos(a) * r, FLOOR + 1.1 + rnd() * .05, math.sin(a) * r, .07 + rnd() * .06, .05, .06 + rnd() * .05, ry=rnd() * 3)
for i in range(10):
    a = rnd() * 6.28; r = rnd() * .3
    B.box('iron', frb, math.cos(a) * r, FLOOR + 1.14, math.sin(a) * r, .08, .05, .07, ry=rnd() * 3)

# scaffali
SHELF_Y = [-1.12, -.37, .38, 1.13, 1.88, 2.63]
candles = []
def candle(fr, x, y, z, h):
    B.cyl('wax', fr, x, y + h / 2, z, .035, .04, h, 10)
    B.cyl('wick', fr, x, y + h + .012, z, .006, .006, .025, 5)
    candles.append((fr @ Vector((x, y + h + .09, z, 1))).to_3d())

def shelf(i, gap=None):
    fr = frame(i * 30, R); H = 4.55; cy = FLOOR + H / 2
    B.box('dwood', fr, 0, cy, .02, W - .3, H, .05)
    B.box('wood', fr, -W / 2 + .2, cy, .22, .1, H, .46); B.box('wood', fr, W / 2 - .2, cy, .22, .1, H, .46)
    B.box('wood', fr, 0, FLOOR + H + .06, .25, W - .1, .16, .52); B.box('wood', fr, 0, FLOOR + .06, .25, W - .3, .12, .48)
    for si, y in enumerate(SHELF_Y):
        B.box('wood', fr, 0, y, .21, W - .4, .05, .44)
        x = -W / 2 + .3
        while x < W / 2 - .32:
            bw = .035 + rnd() * .06; bh = .3 + rnd() * .3
            if rnd() < .06: x += .14; continue
            if not (gap and gap[0] == si and x + bw > gap[1] - .09 and x < gap[1] + .09):
                lean = (.12 + rnd() * .2) * (1 if rnd() < .5 else -1) if rnd() < .07 else 0
                d = .24 + rnd() * .07
                B.box('books', fr, x + bw / 2 + (math.sin(lean) * bh / 2 if lean else 0), y + .025 + bh / 2 * (math.cos(lean) if lean else 1), .44 - d / 2 - rnd() * .04, bw, bh, d, rz=-lean)
            x += bw + .003
        if rnd() < .5 and si < 5:  # pila orizzontale
            xx = (rnd() - .5) * (W - 1.2); yy = y + .025
            for k in range(2 + int(rnd() * 3)):
                th = .04 + rnd() * .03
                B.box('books', fr, xx, yy + th / 2, .25, .32 + rnd() * .1, th, .24 + rnd() * .05, ry=(rnd() - .5) * .3); yy += th
    for x in (-.7, .5): candle(fr, x, FLOOR + H + .14, .3, .1 + rnd() * .14)
for i in (9, 1): shelf(i)
shelf(11, (2, .55))
fr11 = frame(330, R)
B.box('redbook', fr11, .55, SHELF_Y[2] + .025 + .275, .33, .09, .55, .3, ry=.12)

# arco con saracinesca (davanti)
fr0 = frame(0, R)
for sx in (-1.25, 1.25):
    yy = FLOOR
    while yy < FLOOR + 3.2:
        hh = .3 + rnd() * .12
        B.box('dress', fr0, sx, yy + hh / 2, .3, .58, hh - .02, .62); yy += hh
for i in range(15):
    t0 = i / 15 * math.pi; t1 = (i + 1) / 15 * math.pi; tm = (t0 + t1) / 2
    frr = fr0 @ Matrix.Translation((math.cos(tm) * 1.25, FLOOR + 3.2 + math.sin(tm) * 1.25, .32)) @ Matrix.Rotation(tm, 4, 'Z')
    B.box('dress', frr, 0, 0, 0, .56, 1.25 * (t1 - t0) - .02, .64)
B.box('dark', fr0, 0, FLOOR + 2.2, -.1, 2.1, 4.4, .02)
for i in range(-4, 5): B.box('iron', fr0, i * .23, FLOOR + 3.55, .42, .045, 1.5, .045)
for yy in (2.82, 3.6): B.box('iron', fr0, 0, FLOOR + yy, .42, 2.1, .06, .06)
for i in range(-4, 5): B.cyl('iron', fr0, i * .23, FLOOR + 2.75, .42, .0, .03, .12, 6)
# stendardi: tela con pieghe
for sx in (-2.3, 2.3):
    b = B.get('cloth'); fr = fr0
    res = bmesh.ops.create_grid(b, x_segments=12, y_segments=20, size=.5)
    for v in res['verts']:
        lx, ly = v.co.x * .8, v.co.y * 1.6
        v.co = (fr @ Matrix.Translation((sx, FLOOR + 3.6, .14)) @ Vector((lx, ly, .03 * math.sin(lx * 18) + (.04 if ly < -.75 else 0), 1))).to_3d()
    B.box('gold', fr0, sx, FLOOR + 4.42, .16, .95, .04, .04)

# feritoia con sbarre (destra)
fr2 = frame(60, R)
B.box('dress', fr2, 0, FLOOR + .55, .2, W - .4, 1.1, .4)
B.box('sky', fr2, 0, 2.1, -.25, 1.0, 1.8, .02)
B.box('dress', fr2, 0, 1.18, .12, 1.25, .2, .35); B.box('dress', fr2, 0, 3.02, .12, 1.25, .2, .35)
for sx in (-.6, .6): B.box('dress', fr2, sx, 2.1, .12, .2, 1.9, .35)
for i in range(-2, 3): B.cyl('iron', fr2, i * .18, 2.1, .12, .018, .018, 1.75, 8)
B.cyl('moon', fr2, .2, 2.55, -.3, .09, .09, .01, 16, rx=math.pi / 2)
moon_dir = (fr2 @ Vector((0, 2.1, 0, 1))).to_3d()

# porta rinforzata (bordo destro)
fr3 = frame(90, R)
B.box('dress', fr3, 0, FLOOR + 1.5, .1, 1.8, 3.0, .3)
for k in range(6): B.box('dwood', fr3, -.55 + k * .22, FLOOR + 1.25, .28, .21, 2.5, .08)
for yy in (.4, 1.25, 2.1): B.box('iron', fr3, 0, FLOOR + yy, .33, 1.34, .08, .04)
B.cyl('iron', fr3, .42, FLOOR + 1.2, .36, .09, .09, .02, 16, rx=math.pi / 2)

# rebus (sinistra)
fr10 = frame(300, R)
B.box('dress', fr10, 0, FLOOR + .55, .2, W - .4, 1.1, .42)
B.box('dwood', fr10, 0, 1.35, .06, 2.1, 1.6, .08)
b = B.get('rebus')
if not b.loops.layers.uv: b.loops.layers.uv.new()
res = bmesh.ops.create_grid(b, x_segments=1, y_segments=1, size=.5, calc_uvs=True)
for v in res['verts']: v.co = (fr10 @ Matrix.Translation((0, 1.35, .105)) @ Matrix.Rotation(.015, 4, 'Z') @ Vector((v.co.x * 1.8, v.co.y * 1.35, 0, 1))).to_3d()
for (xx, yy) in ((-.85, 1.98), (.85, 1.98), (-.85, .72), (.85, .72)): B.cyl('iron', fr10, xx, yy, .115, .025, .02, .015, 8, rx=math.pi / 2)
for xx in (-.6, 0, .55): candle(fr10, xx, FLOOR + 1.1, .3, .1 + rnd() * .2)

# leggio con libro aperto
a = 24
p = T(math.sin(a * D2R) * 2.8, 0, -math.cos(a * D2R) * 2.8)
frl = Matrix.Translation(p) @ frame(a, 0)
B.box('wood', frl, 0, FLOOR + .5, 0, .12, 1.0, .12); B.box('wood', frl, 0, FLOOR + .03, 0, .5, .06, .4)
top = frl @ Matrix.Translation((0, FLOOR + 1.02, 0)) @ Matrix.Rotation(-.38, 4, 'X')
B.box('wood', top, 0, 0, 0, .72, .05, .52)
for sx in (-1, 1):
    for k in range(5):
        B.box('paper', top, sx * (.16 - k * .0), .035 + k * .006, 0, .3 - k * .01, .008, .4, rz=sx * (.05 + k * .02))
B.box('redbook', top, 0, .03, 0, .66, .015, .44)
candle(frl, .42, FLOOR + 1.03, 0, .14)

# casse e pile di libri a terra
frc = frame(-40, 4.6)
B.box('dwood', frc, 0, FLOOR + .3, 0, 1.0, .6, .6, ry=.2)
for yy in (.12, .48): B.box('iron', frc, 0, FLOOR + yy, 0, 1.02, .05, .62, ry=.2)
for (aa, rr) in ((40, 4.9), (-80, 4.9), (70, 4.7)):
    frp = frame(aa, rr); yy = FLOOR
    for k in range(3 + int(rnd() * 4)):
        th = .05 + rnd() * .04
        B.box('books', frp, (rnd() - .5) * .05, yy + th / 2, 0, .3 + rnd() * .1, th, .22 + rnd() * .06, ry=(rnd() - .5) * .5); yy += th

B.finish(bevel={'wall': .03, 'floor': .025, 'dress': .02, 'wood': .006, 'dwood': .006, 'books': .004})

# l'attributo per faccia 'rnd' diventa un attributo leggibile dal nodo Attribute
for ob in sc.collection.objects:
    me = ob.data
    if 'rnd' in me.attributes and me.attributes['rnd'].domain != 'FACE': pass

# ---------- luci ----------
def plight(pos, col, power, size=.05):
    ld = bpy.data.lights.new('L', 'POINT'); ld.color = col; ld.energy = power; ld.shadow_soft_size = size
    ob = bpy.data.objects.new('L', ld); ob.location = pos; sc.collection.objects.link(ob)
for p in torch_pos: plight(p, (1., .5, .2), 90, .08)
for p in candles: plight(p, (1., .62, .32), 4, .02)
plight(BR + Vector((0, 0, FLOOR + 1.55)), (1., .48, .18), 420, .25)
# luna: faretto azzurro dalla feritoia
sd = bpy.data.lights.new('luna', 'SPOT'); sd.color = (.55, .65, 1.); sd.energy = 260; sd.spot_size = .6; sd.spot_blend = .6; sd.shadow_soft_size = .05
so = bpy.data.objects.new('luna', sd); md = moon_dir * 1.08; so.location = md + Vector((0, 0, .6)); sc.collection.objects.link(so)
d = (Vector((0, 0, FLOOR)) + moon_dir * .35) - so.location
so.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

# mondo e nebbia
wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes['Background'].inputs['Color'].default_value = (.002, .002, .003, 1)
if VOL:
    vm = bpy.data.materials.new('nebbia'); vm.use_nodes = True; nt = vm.node_tree
    for n in list(nt.nodes):
        if n.type == 'BSDF_PRINCIPLED': nt.nodes.remove(n)
    pv = nt.nodes.new('ShaderNodeVolumePrincipled'); pv.inputs['Density'].default_value = .018; pv.inputs['Color'].default_value = (.8, .75, .7, 1)
    nt.links.new(pv.outputs[0], nt.nodes['Material Output'].inputs['Volume'])
    bpy.ops.mesh.primitive_cube_add(size=1); cube = bpy.context.active_object
    cube.scale = (12.4, 12.4, 8); cube.location = (0, 0, 2); cube.data.materials.append(vm)

# ---------- camera panoramica stereo ----------
cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, 0, 0); cam.rotation_euler = (math.pi / 2, 0, 0)
cd.type = 'PANO'
try: cd.panorama_type = 'EQUIRECTANGULAR'
except Exception: cd.cycles.panorama_type = 'EQUIRECTANGULAR'
cd.stereo.convergence_mode = 'PARALLEL'; cd.stereo.interocular_distance = .064
cd.stereo.use_spherical_stereo = True if hasattr(cd.stereo, 'use_spherical_stereo') else None
cd.stereo.use_pole_merge = True; cd.stereo.pole_merge_angle_from = 60 * D2R; cd.stereo.pole_merge_angle_to = 80 * D2R
cd.clip_start = .05

sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True
sc.cycles.max_bounces = 6; sc.cycles.volume_bounces = 1; sc.cycles.volume_step_rate = 4
sc.render.resolution_x = RES * 2; sc.render.resolution_y = RES; sc.render.resolution_percentage = 100
sc.render.use_multiview = True; sc.render.views_format = 'STEREO_3D'
sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 88
sc.render.image_settings.views_format = 'INDIVIDUAL'
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'None'
sc.view_settings.exposure = float(ARGS[4]) if len(ARGS) > 4 else 0.0
sc.render.filepath = OUT
if len(ARGS) > 5: sc.render.use_border = True; sc.render.use_crop_to_border = False; sc.render.border_min_x = .2; sc.render.border_max_x = .8
bpy.ops.render.render(write_still=True)
print('DONE')
