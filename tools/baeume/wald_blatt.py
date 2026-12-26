# Blender: Laubkarten (Zweig mit Blaettern bzw. Nadeln, Alpha) fuer den Waldsatz Teufelsberg: kiefer, eiche, birke, robinie, pappel.
# Muster: tools/baeume/blatt.py (Berlin), dort unveraendert. Zwei Varianten je Art, 938 x 1024 px (Atlas halbiert auf 469 x 512).
# Aufruf (Mac mini): nice -n 10 Blender -b -t 4 --python wald_blatt.py   -> ~/drift/teufelsberg/wald/blatt/<art><k>.png
import bpy, numpy as np, math, os
aus = os.path.expanduser('~/drift/teufelsberg/wald/blatt'); os.makedirs(aus, exist_ok=True)
ARTEN = ['kiefer', 'eiche', 'birke', 'robinie', 'pappel']

def umriss(art, n=56):
    """Blattumriss in der Blattebene: x quer, y laengs (0 = Stielansatz, 1 = Spitze), gegen den Uhrzeigersinn."""
    s = np.linspace(0, 1, n // 2 + 1)
    if art == 'eiche':      # verkehrt eifoermig, 4-5 runde Lappen je Seite, kurze Oehrchen am Grund
        w = .33 * np.sin(np.pi * np.clip(s, 0, 1) ** .75) ** .8 * (1 + .55 * np.maximum(np.cos(2 * np.pi * 4.3 * s + .6), -.55)) + .05 * np.exp(-((s - .05) / .05) ** 2)
    elif art == 'birke':    # dreieckig-eifoermig, lang zugespitzt, doppelt gesaegt
        w = .40 * np.sin(np.pi * s ** .62) ** 1.1 * (1 - .15 * s) + .018 * np.sign(np.sin(s * 70)) * (s > .12)
    elif art == 'pappel':   # deltoid, gestutzter Grund, kerbig gesaegt, kurze Spitze
        w = .50 * np.minimum(1, (s / .10) ** .5) * (1 - s) ** .85 + .015 * np.sign(np.sin(s * 48)) * (s > .06) * (s < .92)
    elif art == 'robinie':  # Fiederblaettchen elliptisch
        w = .27 * np.sin(np.pi * s) ** .75
    else:                   # Kiefernnadel
        w = .022 * np.sin(np.pi * s) ** .3
    w = np.maximum(w, 0)
    re = np.c_[w, s]; li = np.c_[-w[::-1], s[::-1]]
    return np.vstack([re, li[1:-1]])

FARBE = {'kiefer': (.050, .096, .048), 'eiche': (.058, .122, .030), 'birke': (.092, .182, .034), 'robinie': (.100, .186, .040), 'pappel': (.070, .146, .034)}
GR = {'kiefer': .060, 'eiche': .105, 'birke': .070, 'robinie': .062, 'pappel': .095}

def rot(v, ax, w):
    ax = ax / np.linalg.norm(ax); return v * math.cos(w) + np.cross(ax, v) * math.sin(w) + ax * np.dot(v, ax) * (1 - math.cos(w))

def bau(art, seed):
    rg = np.random.default_rng(seed); V = []; F = []; C = []
    uo = umriss(art, 10 if art == 'kiefer' else 56); n = len(uo); mi = np.array([0., .42])
    def blatt(p, ri, g, krumm=1.):
        no = np.array([rg.normal(0, .55), -1 + rg.normal(0, .35), rg.normal(.45, .45)]); no -= ri * np.dot(no, ri); no /= np.linalg.norm(no); q = np.cross(ri, no)
        b = len(V); f = np.array(FARBE[art]) * np.exp(rg.normal(0, .15)); f = f * np.array([1 + rg.normal(0, .12), 1, 1 + rg.normal(0, .1)])
        V.append(p + ri * g * mi[1]); C.append(f * 1.2)
        for k, sk in ((0, .5), (1, 1.)):
            for i in range(n):
                x, y = mi + (uo[i] - mi) * sk; zz = krumm * (-.16 * abs(x) ** 1.4 - .08 * y * y + .015 * math.sin(9 * x))
                V.append(p + (q * x + ri * y + no * zz) * g); ader = math.exp(-(x / .02) ** 2) if art != 'kiefer' else 0
                C.append(f * (1 + .30 * ader) * (1 if k == 0 else .92))
        for i in range(n):
            j = (i + 1) % n; F.append((b, b + 1 + i, b + 1 + j)); F.append((b + 1 + i, b + 1 + n + i, b + 1 + n + j, b + 1 + j))
    def stiel(p0, p1, r0, r1, farbe=(.10, .075, .045)):
        d = p1 - p0; d /= np.linalg.norm(d) + 1e-9; u = np.cross(d, [.3, 1, .2]); u /= np.linalg.norm(u); w = np.cross(d, u); b = len(V)
        for p, r in ((p0, r0), (p1, r1)):
            for k in range(5): V.append(p + (u * math.cos(k * 1.2566) + w * math.sin(k * 1.2566)) * r); C.append(np.array(farbe))
        for k in range(5): F.append((b + k, b + (k + 1) % 5, b + 5 + (k + 1) % 5, b + 5 + k))
    def nadeln(p, d, anzahl):
        u = np.cross(d, [0, 1, 0]); u /= np.linalg.norm(u) + 1e-9; v = np.cross(d, u)
        for _ in range(anzahl):
            a = rg.uniform(0, 2 * math.pi); w_ = rg.uniform(.5, 1.05)
            ri = d * math.cos(w_) + (u * math.cos(a) + v * math.sin(a)) * math.sin(w_) + np.array([0, 0, -.10]); ri /= np.linalg.norm(ri)
            blatt(p + rg.normal(0, .004, 3), ri, GR['kiefer'] * rg.uniform(.8, 1.15), krumm=.3)
    def nadeltrieb(p, d, L):
        # Kieferntrieb: Nadelpaare rundum, nach vorn geneigt, zur Spitze hin dichter (Pinsel)
        st = max(4, int(L / .028)); s = L / st
        for i in range(st):
            q = p + d * s; stiel(p, q, .006, .005, (.16, .09, .05)); p = q; t = (i + 1) / st
            for _ in range(int(9 + 12 * t)):
                a = rg.uniform(0, 2 * math.pi); u = np.cross(d, [0, 1, 0]); u /= np.linalg.norm(u) + 1e-9; v = np.cross(d, u)
                ri = d * math.cos(rg.uniform(.45, .95)) + (u * math.cos(a) + v * math.sin(a)) * math.sin(rg.uniform(.45, .95)); ri /= np.linalg.norm(ri)
                ri += np.array([0, 0, -.12]); ri /= np.linalg.norm(ri)
                blatt(p + rg.normal(0, .004, 3), ri, GR['kiefer'] * rg.uniform(.85, 1.2), krumm=.3)
        return p
    def fieder(p, d, g):
        # Robinie: unpaarig gefiedert, 5-7 Paare
        npaar = rg.integers(5, 8); L = g * 4.2; st = npaar + 1; s = L / st; seite = 1
        for i in range(st):
            q = p + d * s; stiel(p, q, .0025, .002, (.09, .13, .04)); p = q
            for sgn in (-1, 1):
                ri = rot(d, np.array([rg.normal(0, .3), 1, rg.normal(0, .3)]), sgn * rg.uniform(1.1, 1.45)); ri /= np.linalg.norm(ri)
                blatt(p + ri * .004, ri, g * rg.uniform(.85, 1.1), krumm=.6)
            d = d + np.array([0, 0, -.06]) + rg.normal(0, .03, 3); d /= np.linalg.norm(d)
        blatt(p, d, g * 1.05, krumm=.6)
    def zweig(p, d, L, tiefe, r):
        st = max(3, int(L / .055)); s = L / st; seite = rg.choice([-1, 1])
        for i in range(st):
            d = d + rg.normal(0, .07, 3) + np.array([0, 0, -(.06 if art == 'birke' else .02) * tiefe]); d /= np.linalg.norm(d); q = p + d * s; stiel(p, q, r * (1 - i / st * .7), r * (1 - (i + 1) / st * .7)); p = q; t = (i + 1) / st
            seite = -seite
            if art == 'kiefer':
                if tiefe < 2 and .12 < t < .92:
                    q = rot(d, np.array([rg.normal(0, .4), 1, rg.normal(0, .3)]), seite * rg.uniform(.55, .95)); zweig(p, q / np.linalg.norm(q), (.40 if tiefe == 0 else .20) * (1 - .45 * t), tiefe + 1, r * .55)
                if tiefe > 0 and t > .35: nadeln(p, d, int(8 + 10 * t))
                if tiefe > 0 and i == st - 1: nadeltrieb(p, d, .12 + .05 * rg.random())
                if tiefe == 0 and i == st - 1: nadeltrieb(p, d, .22)
                continue
            if tiefe < 2 and t > (.0 if tiefe == 0 else .2) and t < .93 and (tiefe == 0 or i % 2 == 0):
                q = rot(d, np.array([rg.normal(0, .5), 1, rg.normal(0, .3)]), seite * rg.uniform(.6, 1.05)); LL = (.58 if tiefe == 0 else .24) * (1 - .55 * t) * rg.uniform(.75, 1.2)
                zweig(p, q / np.linalg.norm(q), LL, tiefe + 1, r * .5)
            if tiefe > 0 or t > .75:
                if art == 'robinie':
                    if rg.random() < .55:
                        ri = rot(d, np.array([rg.normal(0, .6), 1, rg.normal(0, .6)]), seite * rg.uniform(.5, 1.0)); ri /= np.linalg.norm(ri); fieder(p, ri, GR['robinie'] * rg.uniform(.8, 1.15))
                    continue
                zahl = {'eiche': 3, 'birke': 2, 'pappel': 2}[art]
                if art == 'eiche' and i < st - 1 and rg.random() < .6: zahl = 1   # Eichenblaetter sitzen gebueschelt am Triebende
                for _ in range(zahl):
                    ri = rot(d, np.array([rg.normal(0, .6), 1, rg.normal(0, .6)]), seite * rg.uniform(.5, 1.3)) + np.array([0, rg.normal(0, .25), -.28 if art != 'birke' else -.55]); ri /= np.linalg.norm(ri)
                    stl = {'pappel': .045, 'birke': .02, 'eiche': .006}[art]   # Pappel: langer Blattstiel (Blaetter flattern)
                    q = p + ri * stl; stiel(p, q, .0022, .0018, (.09, .12, .04)); blatt(q, ri, GR[art] * rg.uniform(.7, 1.25))
    tiefe0 = {'kiefer': .010, 'eiche': .009, 'birke': .006, 'robinie': .008, 'pappel': .008}[art]
    zweig(np.array([0, 0, -.02]), np.array([rg.normal(0, .05), 0, 1.]), 1.4 * (.80 if art != 'kiefer' else .70), 0, tiefe0)
    return np.array(V), F, np.array(C)

sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = False
try:
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices(); [setattr(d, 'use', True) for d in pr.devices]; sc.cycles.device = 'GPU'
except Exception as e: print(e)
sc.render.film_transparent = True; sc.render.resolution_x = 938; sc.render.resolution_y = 1024; sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.15
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 1.4; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); co.location = (0, -5, .7); co.rotation_euler = (math.pi / 2, 0, 0); sc.camera = co
mat = bpy.data.materials.new('m'); mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear()
o = nt.nodes.new('ShaderNodeOutputMaterial'); d = nt.nodes.new('ShaderNodeBsdfDiffuse'); t = nt.nodes.new('ShaderNodeBsdfTranslucent'); m = nt.nodes.new('ShaderNodeMixShader'); m.inputs[0].default_value = .3; at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'col'
nt.links.new(at.outputs[0], d.inputs[0]); nt.links.new(at.outputs[0], t.inputs[0]); nt.links.new(d.outputs[0], m.inputs[1]); nt.links.new(t.outputs[0], m.inputs[2]); nt.links.new(m.outputs[0], o.inputs[0])
for ai, art in enumerate(ARTEN):
    for k in (0, 1):
        V, F, C = bau(art, 101 + k * 7 + ai * 13)
        V[:, 2] -= .05; V[:, 0] -= (V[:, 0].min() + V[:, 0].max()) / 2; me = bpy.data.meshes.new('b'); me.from_pydata(V.tolist(), [], F)
        a = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.c_[C, np.ones(len(C))].ravel()); me.materials.append(mat)
        ob = bpy.data.objects.new('b', me); sc.collection.objects.link(ob); s = 1.385 / V[:, 2].max(); sx = .625 / abs(V[:, 0]).max(); sx = min(max(sx, s * .75), s * 1.3); s = min(s, sx * 1.3); ob.scale = (sx, s, s)
        print(art, k, len(F), 'Skala', s, flush=True); sc.render.filepath = f'{aus}/{art}{k}.png'; bpy.ops.render.render(write_still=True); bpy.data.objects.remove(ob)
