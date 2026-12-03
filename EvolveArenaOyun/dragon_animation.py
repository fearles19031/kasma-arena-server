"""EvolveArena ana menü ejderhası.

assets/menu/dragon/ içindeki parçalar (arka kanat, ön kanat, gövde, kuyruk, alev)
kendi kök noktalarından döndürülerek kanat çırpma kareleri BİR KEZ hazırlanır;
her karede yalnızca hazır kare çizilir (dönüştürme yok).

  - kanat çırpma: aşağı vuruş hızlı, yukarı kalkış yavaş; ön ve arka kanat
    birbirinden biraz farklı açıyla
  - uçuş: birkaç çırpış, sonra kanatlar açık süzülme; gövde gidiş yönüne göre
    yatar (tırmanırken burun yukarı, alçalırken aşağı)
  - iniş: kayalığa / kaleye yaklaşır, burnunu kaldırıp (fren) kanatlarını
    katlayarak konar; konmuşken nefes alır, ara ara ağzından alev; sonra
    kanatlarını açıp kalkar
  - gövde: her vuruşta hafif yükselir; ayrıca yavaş süzülme
  - kuyruk: kökünden hafif sallanır
  - ağızdan ara sıra mavi büyülü alev + kıvılcımlar
  - gövde ve kanatların çevresinde nabız gibi atan mavi-mor enerji
"""
import json
import math
import os
import random

import pygame

import menu_config as C

_RAW = {}


def _load_parts():
    if _RAW:
        return _RAW
    meta = json.load(open(os.path.join(C.DRAGON_DIR, "dragon.json"), encoding="utf-8"))
    disp = pygame.display.get_surface() is not None
    for name in ("wing_far", "wing_near", "body", "tail", "breath"):
        s = pygame.image.load(os.path.join(C.DRAGON_DIR, name + ".png"))
        _RAW[name] = s.convert_alpha() if disp else s
    _RAW["_meta"] = meta
    return _RAW


def scale_tuple(c, k):
    return (int(c[0] * k), int(c[1] * k), int(c[2] * k))


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _flap(p):
    """0 = kanatlar yukarıda, 1 = aşağıda. Aşağı vuruş döngünün %40'ı."""
    if p < 0.4:
        return _ease(p / 0.4)
    return 1.0 - _ease((p - 0.4) / 0.6)


def _feather(w, h, f):
    row = pygame.Surface((w, 1))
    for x in range(w):
        a = min(1.0, min(x, w - 1 - x) / float(f))
        v = int(255 * a)
        row.set_at((x, 0), (v, v, v))
    col = pygame.Surface((1, h))
    for y in range(h):
        a = min(1.0, min(y, h - 1 - y) / float(f))
        v = int(255 * a)
        col.set_at((0, y), (v, v, v))
    m = pygame.transform.scale(row, (w, h))
    m.blit(pygame.transform.scale(col, (w, h)), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return m


def _soft(surf, f):
    w, h = surf.get_size()
    for _ in range(3):
        s = pygame.transform.smoothscale(surf, (max(2, int(w / f)), max(2, int(h / f))))
        surf = pygame.transform.smoothscale(s, (w, h))
    return surf


# Gövde resmi (body.png) parçalara ayrılır: baş-boyun, ön sol ayak, ön sağ ayak, arka ayaklar.
# Parçalar kendi menteşe noktalarından döner (uçarken ayaklar toplanır, baş sallanır).
# Koordinatlar body.png pikselidir. Menteşe çevresindeki bölge gövdede de kalır: parça
# dönünce omuz / kalça boş kalmaz.
BODY_PARTS = {
    "leg_fl": ([(150, 470), (300, 470), (316, 560), (232, 700), (232, 800), (-30, 800), (-30, 660), (40, 600),
                (110, 540)], (245, 482), 70),
    "leg_fr": ([(318, 540), (474, 518), (494, 600), (470, 690), (470, 800), (234, 800), (234, 704), (292, 650)],
               (388, 548), 62),
    "leg_h": ([(494, 524), (660, 548), (800, 610), (800, 800), (472, 800), (472, 640)], (612, 546), 76),
    "head": ([(30, 0), (420, 0), (420, 300), (330, 318), (150, 318), (30, 300)], (252, 318), 46),
}
PART_ORDER = ("leg_h", "leg_fr", "leg_fl", "head")
LEG_TUCK = (88.0, 80.0, 70.0)    # uçarken toplanma açısı: ön sol, ön sağ, arka (derece)


def _gray_to_alpha(gray, w, h):
    """gri (opak) maske -> beyaz, alfası maske olan saydam yüzey (numpy'siz, bayt işlemiyle)"""
    tob = getattr(pygame.image, "tobytes", None) or pygame.image.tostring
    frb = getattr(pygame.image, "frombytes", None) or pygame.image.fromstring
    g = tob(gray, "RGB")[1::3]
    buf = bytearray(w * h * 4)
    buf[0::4] = b"\xff" * (w * h)
    buf[1::4] = b"\xff" * (w * h)
    buf[2::4] = b"\xff" * (w * h)
    buf[3::4] = g
    return frb(bytes(buf), (w, h), "RGBA")


def _split_body(body):
    """(gövde, {ad: (parça, sol_üst, menteşe)}) - hepsi body.png ölçeğinde"""
    W, H = body.get_size()

    def gray():
        g = pygame.Surface((W, H))
        g.fill((0, 0, 0))
        return g
    torso = gray()
    torso.fill((255, 255, 255))
    out = {}
    for name, (pts, hinge, hip_r) in BODY_PARTS.items():
        m = gray()
        pygame.draw.polygon(m, (255, 255, 255), pts)
        m = _soft(m, 3.0)
        m.blit(m.copy(), (0, 0), special_flags=pygame.BLEND_RGB_ADD)   # iç kısım tam dolu (iz kalmasın)
        hip = gray()
        pygame.draw.circle(hip, (255, 255, 255), hinge, hip_r)
        hip = _soft(hip, 4.0)
        inv = gray()
        inv.fill((255, 255, 255))
        inv.blit(hip, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        cut = m.copy()
        cut.blit(inv, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        torso.blit(cut, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        part = body.copy()
        part.blit(_gray_to_alpha(m, W, H), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        br = part.get_bounding_rect()
        out[name] = (part.subsurface(br).copy(), (br.x, br.y), hinge)
    t = body.copy()
    t.blit(_gray_to_alpha(torso, W, H), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return t, out


class Dragon:
    def __init__(self, D):
        """D: tasarım (1920) pikselinden ekran pikseline oran"""
        cfg = C.DRAGON
        raw = _load_parts()
        meta = raw["_meta"]
        self.D = D
        W0, H0 = meta["size"]
        k = cfg["width"] * D / float(W0)       # kaynak -> ekran
        self.k = k
        parts = {}
        torso_src, split = _split_body(raw["body"])
        for name in ("wing_far", "wing_near", "body", "tail", "breath"):
            s = torso_src if name == "body" else raw[name]
            parts[name] = pygame.transform.smoothscale(s, (max(1, int(s.get_width() * k)),
                                                           max(1, int(s.get_height() * k))))
        pos = {n: (meta["parts"][n][0] * k, meta["parts"][n][1] * k) for n in meta["parts"]}
        bx0, by0 = meta["parts"]["body"]
        # ayrı oynayan parçalar: (görüntü, sol üst, menteşe) ejderha kutusu ölçeğinde (+ aynalı)
        self.bparts = {}
        for name, (img, (ox_, oy_), (hx_, hy_)) in split.items():
            sc_img = pygame.transform.smoothscale(img, (max(1, int(img.get_width() * k)),
                                                        max(1, int(img.get_height() * k))))
            self.bparts[name] = (sc_img, ((bx0 + ox_) * k, (by0 + oy_) * k), ((bx0 + hx_) * k, (by0 + hy_) * k))
        piv = {n: (meta["pivots"][n][0] * k, meta["pivots"][n][1] * k) for n in meta["pivots"]}
        # çalışma tuvali: kanatlar dönünce dışarı taşmasın diye geniş
        mx, my = int(W0 * k * 0.12), int(H0 * k * 0.26)
        cw, ch = int(W0 * k) + 2 * mx, int(H0 * k) + 2 * my

        def pose(far_ang, far_z, near_ang, near_z, lift, tail_ang):
            canvas = pygame.Surface((cw, ch), pygame.SRCALPHA)

            def put(name, ang, zoom=1.0, dy=0.0):
                img = parts[name]
                px, py = piv.get(name, (0, 0))
                x0, y0 = pos[name]
                if ang == 0.0 and zoom == 1.0:
                    canvas.blit(img, (int(x0 + mx), int(y0 + my + dy)))
                    return
                r = pygame.transform.rotozoom(img, ang, zoom)
                cx, cy = x0 + img.get_width() / 2.0, y0 + img.get_height() / 2.0
                v = pygame.math.Vector2(cx - px, cy - py) * zoom
                v = v.rotate(-ang)
                ncx, ncy = px + v.x, py + v.y
                canvas.blit(r, (int(ncx - r.get_width() / 2.0 + mx), int(ncy - r.get_height() / 2.0 + my + dy)))

            put("wing_far", far_ang, far_z, lift)
            put("wing_near", near_ang, near_z, lift)
            put("tail", tail_ang, 1.0, lift * 0.6)
            put("body", 0.0, 1.0, lift)
            return canvas

        def flap_pose(a, p):
            return (-8.0 + 34.0 * a, 1.0 - 0.06 * a, 10.0 - 42.0 * a, 1.0 - 0.07 * a,
                    (6.0 - 14.0 * a) * k, 3.0 * math.sin(math.tau * p + 1.3))

        # katlanmış (konmuş) duruş: kanatlar sırta doğru toplanır, küçülür
        FOLD = (-38.0, 0.62, 38.0, 0.60, 0.0, 6.0)
        GLIDE_A = 0.30
        raw_frames = {"flap": [], "fold": [], "perch": []}
        n = cfg["frames"]
        for i in range(n):
            p = i / float(n)
            raw_frames["flap"].append(pose(*flap_pose(_flap(p), p)))
        g0 = flap_pose(GLIDE_A, 0.0)
        NF = 6
        for j in range(NF):
            f = _ease(j / float(NF - 1))
            q = tuple(g0[m] + (FOLD[m] - g0[m]) * f for m in range(6))
            raw_frames["fold"].append(pose(*q))
        NP = 8
        for j in range(NP):
            b = math.sin(math.tau * j / NP)              # nefes: kanatlar ve gövde çok hafif
            raw_frames["perch"].append(pose(FOLD[0] + 2.5 * b, FOLD[1], FOLD[2] - 2.5 * b, FOLD[3],
                                            -1.2 * k * b, FOLD[5] + 3.0 * math.sin(math.tau * j / NP + 0.8)))
        union = None
        for lst in raw_frames.values():
            for c_ in lst:
                br = c_.get_bounding_rect()
                union = br if union is None else union.union(br)
        union = union.inflate(int(24 * D), int(24 * D)).clip(pygame.Rect(0, 0, cw, ch))
        gp = self.gpad = int(16 * D)
        gw, gh = union.w + 2 * gp, union.h + 2 * gp
        gmask = _feather(gw, gh, gp * 1.2)

        def finish(canvas):
            f = canvas.subsurface(union).copy()
            # enerji ışıması: siluetin bulanık hâli (beyaz; renk çizimde verilir)
            sil = f.copy()
            sil.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
            g = pygame.Surface((f.get_width() + 2 * gp, f.get_height() + 2 * gp))
            g.fill((0, 0, 0))
            g.blit(sil, (gp, gp))
            g = _soft(g, max(2.0, 4 * D))
            g.blit(gmask, (0, 0), special_flags=pygame.BLEND_RGB_MULT)   # kenarda sıfır: kutu görünmesin
            return f, g

        fl = pygame.transform.flip
        self.sets = {}
        for name, lst in raw_frames.items():
            fr = [finish(c_) for c_ in lst]
            self.sets[name] = (fr, [(fl(f, True, False), fl(g, True, False)) for f, g in fr])
        # her karenin gövde kaldırması (ayaklar / baş da onunla birlikte iner-kalkar)
        self.lifts = {"flap": [(6.0 - 14.0 * _flap(i / float(n))) * k for i in range(n)],
                      "fold": [(6.0 - 14.0 * GLIDE_A) * k * (1.0 - _ease(j / float(NF - 1))) for j in range(NF)],
                      "perch": [-1.2 * k * math.sin(math.tau * j / NP) for j in range(NP)]}
        self.frames = self.sets["flap"][0]
        self.glide_idx = min(range(n), key=lambda i: abs(_flap(i / float(n)) - GLIDE_A) + (0 if i / float(n) > 0.4 else 9))
        self.ox = union.x - mx                       # kare sol üstü, ejderha kaynağının sol üstüne göre
        self.oy = union.y - my
        # alev: ağızdan sola doğru büyüyen 6 hazır kare
        b = parts["breath"]
        bx, by = pos["breath"]
        self.breath_frames = []
        for j in range(6):
            sx = 0.45 + 0.6 * j / 5.0
            img = pygame.transform.smoothscale(b, (max(1, int(b.get_width() * sx)), b.get_height()))
            self.breath_frames.append((img, bx + b.get_width() * (1 - sx), by))
        self.mouth = (meta["mouth"][0] * k, meta["mouth"][1] * k)
        self.breath_dir = (-0.88, 0.48)
        self.Wd = W0 * k                              # ejderha kutusunun genişliği (ekran pikseli)
        self.breath_flip = [(fl(img, True, False), self.Wd - bx - img.get_width(), by)
                            for img, bx, by in self.breath_frames]
        self.rnd = random.Random(42)
        self.next_breath = 2.5
        self.breath_t = -1.0
        self.sparks = []
        self.size = self.frames[0][0].get_size()
        self._rot = {}                                # yazılım yolu: döndürülmüş kare önbelleği
        fl_ = pygame.transform.flip
        self.bparts_flip = {n: (fl_(img, True, False), (self.Wd - p_[0] - img.get_width(), p_[1]),
                                (self.Wd - h_[0], h_[1]))
                            for n, (img, p_, h_) in self.bparts.items()}
        self.tuck = 0.0               # ayakların toplanması (0 açık .. 1 toplanmış)
        self.pang = {n: 0.0 for n in BODY_PARTS}
        self.puffs = []               # buz izi / nefes buharı / kar savrulması parçacıkları
        self.puff_t = 0.0
        self.dive_t = -1.0
        self.touched = False
        # ---- uçuş ----
        self.dir = -1                 # -1: sağdan sola (görselin kendi yönü), +1: soldan sağa
        self.face = -1
        self.phase = 0.0
        self.legs = []
        self.leg_t = 0.0
        self.pos = (-9999.0, -9999.0)
        self.visible = False
        self.state = "wait"
        self.angle = 0.0              # gövdenin eğimi (derece, + saat yönünün tersi)
        self.fold = 0.0               # 0 açık kanat .. 1 katlanmış
        self.mode = "flap"            # uçarken: flap | glide
        self.mode_t = 0.0
        self.cur = ("flap", 0)
        self._plan(first=True)

    def _plan(self, first=False):
        """bir tur: gel - kon - bekle - kalk - süzülerek başka yere uç - kon - bekle - kalk - git"""
        R = C.DRAGON_ROUTE
        A, B = R["spot_a"], R["spot_b"]
        off_r, off_l = R["off_right"], R["off_left"]
        hv, cr = R["hover"], R["cross_time"]
        top = R["cross_top"]
        ent, lv = R["enter_time"], R["leave_time"]
        land, tko = R.get("land_time", 1.1), R.get("takeoff_time", 0.9)
        if self.dir < 0:
            p0, p1, p2, p3 = off_r, A, B, off_l
        else:
            p0, p1, p2, p3 = off_l, B, A, off_r

        def arrive(a, b):
            # yukarıdan süzülerek alçalır, son kısımda yavaşça iner
            return ((a[0] * 0.55 + b[0] * 0.45, min(a[1], b[1]) - 110), (b[0] + (a[0] - b[0]) * 0.18, b[1] - 70))

        def depart(a, b):
            return ((a[0] + (b[0] - a[0]) * 0.15, a[1] - 90), ((a[0] + b[0]) / 2.0, min(a[1], b[1]) - 120))
        c2 = ((p1[0] * 2 + p2[0]) / 3.0, top), ((p1[0] + p2[0] * 2) / 3.0, top + 40)
        legs = []
        if not first:
            legs.append(("wait", R["away"], None))
        c1 = arrive(p0, p1)
        c3 = depart(p2, p3)
        legs += [("fly", ent, (p0, c1[0], c1[1], p1)), ("land", land, p1), ("perch", hv, p1), ("takeoff", tko, p1),
                 ("fly", cr, (p1, c2[0], c2[1], p2)), ("land", land, p2), ("perch", hv, p2), ("takeoff", tko, p2),
                 ("fly", lv, (p2, c3[0], c3[1], p3))]
        self.legs = legs
        self.leg_t = 0.0

    @staticmethod
    def _bez(P, u):
        a, b, c, d = P
        m = 1 - u
        return (m ** 3 * a[0] + 3 * m * m * u * b[0] + 3 * m * u * u * c[0] + u ** 3 * d[0],
                m ** 3 * a[1] + 3 * m * m * u * b[1] + 3 * m * u * u * c[1] + u ** 3 * d[1])

    # ---- her kare ----
    def update(self, dt):
        cfg = C.DRAGON
        D = self.D
        if not self.legs:
            self.dir = -self.dir
            self._plan()
        kind, dur, data = self.legs[0]
        self.leg_t += dt
        u = min(1.0, self.leg_t / dur)
        self.state = kind
        target_ang = 0.0
        per = cfg["flap_period"]
        if kind == "wait":
            self.visible = False
            self.fold = 0.0
        elif kind in ("land", "perch", "takeoff"):
            self.visible = True
            x, y = data
            if kind == "land":
                # dokunuş: son anda birkaç piksel yukarıdan oturur, kanatlar katlanır
                self.fold = _ease((u - 0.25) / 0.75)
                y -= 10.0 * (1.0 - _ease(u))
                target_ang = 11.0 * math.sin(math.pi * min(1.0, u * 1.3))   # fren: burun yukarı
                per *= 0.55
            elif kind == "takeoff":
                self.fold = 1.0 - _ease(u / 0.7)
                y -= 14.0 * _ease(u)
                target_ang = 9.0 * _ease(u)
                per *= 0.5
            else:
                self.fold = 1.0
            self.pos = (x * D, y * D)
        else:
            self.visible = True
            self.fold = 0.0
            e = u * u * (3 - 2 * u)
            x, y = self._bez(data, e)
            u2 = min(1.0, u + 0.02)
            e2 = u2 * u2 * (3 - 2 * u2)
            x2, y2 = self._bez(data, e2)
            vx, vy = x2 - x, y2 - y
            px = self.pos[0]
            self.pos = (x * D, y * D)
            if abs(self.pos[0] - px) > 0.3 * D:
                self.face = 1 if self.pos[0] > px else -1
            # gidiş yönüne göre yatma: tırmanırken burun yukarı, alçalırken aşağı
            if abs(vx) + abs(vy) > 1e-6:
                pitch = math.degrees(math.atan2(-vy, abs(vx) + 1e-6))
                pitch = max(-16.0, min(16.0, pitch * 0.75))
                target_ang = -pitch if self.face < 0 else pitch
            climbing = vy < -0.6 * abs(vx)
            # çırp - süz döngüsü: tırmanırken / inişe yaklaşırken hep çırpar
            self.mode_t += dt
            if self.mode == "flap":
                if self.mode_t > 2.2 * per and not climbing and 0.08 < u < 0.82:
                    self.mode, self.mode_t = "glide", 0.0
            elif self.mode_t > 1.7 or climbing or u > 0.86:
                self.mode, self.mode_t = "flap", 0.0
            if self.mode == "glide":
                target_ang += 2.0 * math.sin(self.leg_t * 1.1)       # süzülürken hafif salınım
            # uzun geçişin ortasında kısa dalış: kanatlar yarı kapanır, burun aşağı
            if dur > 8.0 and 0.40 < u < 0.56:
                self.mode = "dive"
                target_ang += 9.0 if self.face < 0 else -9.0
            elif self.mode == "dive":
                self.mode, self.mode_t = "flap", 0.0
            per *= 0.85 if self.mode != "flap" or self.mode_t > 0.8 else 0.6
        if u >= 1.0:
            self.legs.pop(0)
            self.leg_t = 0.0
            if kind == "fly":
                self.mode, self.mode_t = "flap", 0.0
        # eğim yumuşakça hedefe gelir
        self.angle += (target_ang - self.angle) * min(1.0, dt * 3.0)
        # kanat karesi
        n = len(self.frames)
        if self.fold >= 0.999 and kind != "takeoff":
            self.phase = (self.phase + dt / 3.2) % 1.0                        # nefes alma döngüsü
            self.cur = ("perch", int(self.phase * 8) % 8)
        elif self.fold > 0.001:
            self.cur = ("fold", min(5, int(round(self.fold * 5))))
            self.phase = self.glide_idx / float(n)
        elif kind == "fly" and self.mode == "dive":
            self.cur = ("fold", 3)
            self.phase = self.glide_idx / float(n)
        elif kind == "fly" and self.mode == "glide":
            # süzülme: kanatlar açık, karesine yumuşakça gelir ve orada durur
            gp = self.glide_idx / float(n)
            if abs(((self.phase - gp + 0.5) % 1.0) - 0.5) > 0.02:
                self.phase = (self.phase + dt / per) % 1.0
            else:
                self.phase = gp
            wob = int(round(math.sin(self.mode_t * 2.4) * 0.6))
            self.cur = ("flap", (int(self.phase * n) + wob) % n)
        else:
            self.phase = (self.phase + dt / per) % 1.0
            self.cur = ("flap", int(self.phase * n) % n)
        self._update_parts(dt, kind, u)
        # alev: yalnız konmuşken
        if kind == "perch":
            self.next_breath -= dt
            if self.next_breath <= 0 and self.breath_t < 0:
                self.breath_t = 0.0
                self.next_breath = self.rnd.uniform(*cfg["breath_every"])
        if self.breath_t >= 0:
            self.breath_t += dt
            if self.breath_t > cfg["breath_time"] or self.state != "perch":
                self.breath_t = -1.0
        for s in self.sparks:
            s[0] += s[2] * dt
            s[1] += s[3] * dt
            s[3] += 10 * self.D * dt
            s[4] -= dt
        self.sparks = [s for s in self.sparks if s[4] > 0]

    def _update_parts(self, dt, kind, u):
        """ayaklar uçarken toplanır, inişte açılır; baş kanat çırpışıyla sallanır; parçacıklar"""
        nxt = self.legs[1][0] if len(self.legs) > 1 else None
        if kind == "fly":
            tgt = 0.0 if (nxt == "land" and u > 0.70) else 1.0       # inişe yaklaşırken ayaklarını uzatır
        elif kind == "takeoff":
            tgt = 1.0 if u > 0.35 else 0.0
        else:
            tgt = 0.0
        self.tuck += (tgt - self.tuck) * min(1.0, dt * 3.2)
        T = self.tuck
        ph = self.phase * math.tau
        flying = kind == "fly" and self.mode == "flap"
        sw = math.sin(ph) if flying or kind == "takeoff" else 0.0
        tt = self.leg_t
        A = self.pang
        A["leg_fl"] = T * LEG_TUCK[0] + sw * 5.0 * T + (1 - T) * 2.0 * math.sin(tt * 0.9)
        A["leg_fr"] = T * LEG_TUCK[1] + sw * 4.0 * T
        A["leg_h"] = T * LEG_TUCK[2] + math.sin(ph + 0.8) * 3.5 * T
        if kind == "perch":
            # konmuşken: etrafa bakınır, alev püskürtürken başını hafif indirir
            head = 4.0 * math.sin(tt * 0.55) + 2.0 * math.sin(tt * 1.7)
            if self.breath_t >= 0:
                head += 5.0
        elif kind == "land":
            head = -5.0 * math.sin(math.pi * u)           # fren: baş yukarı
        elif kind == "fly" and self.mode == "dive":
            head = 7.0
        elif flying:
            head = 4.0 * math.sin(ph + 1.3)                # çırpışla öne-arkaya
        else:
            head = 1.5 * math.sin(tt * 1.3)
        A["head"] += (head - A["head"]) * min(1.0, dt * 6.0)
        # ---- parçacıklar ----
        D = self.D
        X, Y = self.pos
        flip = self.face > 0
        if self.visible:
            self.puff_t -= dt
            if flying and self.phase < 0.4 and self.puff_t <= 0:
                # kanat uçlarından buz izi
                self.puff_t = 0.05
                for tx, ty in ((1600, 70), (40, 200)):
                    px_ = (self.Wd - tx * self.k) if flip else tx * self.k
                    self.puffs.append([X + px_ + self.rnd.uniform(-8, 8) * D, Y + ty * self.k + self.rnd.uniform(-6, 6) * D,
                                       self.rnd.uniform(-20, 20) * D, self.rnd.uniform(10, 40) * D, 0.9, 0.9,
                                       (190, 230, 255), 2.4])
            if kind == "fly" and int(tt / 1.6) != int((tt - dt) / 1.6):
                # soğuk nefes buharı
                mx_, my_ = self.mouth_world()
                for _ in range(6):
                    self.puffs.append([mx_, my_, (-1 if not flip else 1) * self.rnd.uniform(30, 90) * D,
                                       self.rnd.uniform(-20, 10) * D, 0.8, 0.8, (230, 245, 255), 3.2])
            touch = (kind == "land" and u >= 0.78 and not self.touched) or (kind == "takeoff" and u < 0.15
                                                                            and not self.touched)
            if touch:
                self.touched = True
                fy_ = Y + 760 * self.k
                for _ in range(34):
                    fx_ = X + self.rnd.uniform(560, 1640) * self.k * (1 if not flip else 1)
                    fx_ = (X + self.Wd - (fx_ - X)) if flip else fx_
                    a_ = self.rnd.uniform(math.pi * 1.05, math.pi * 1.95)
                    sp_ = self.rnd.uniform(40, 150) * D
                    self.puffs.append([fx_, fy_, math.cos(a_) * sp_, math.sin(a_) * sp_, 1.1, 1.1,
                                       (240, 246, 255), 3.0])
            if kind not in ("land", "takeoff"):
                self.touched = False
        for q in self.puffs:
            q[0] += q[2] * dt
            q[1] += q[3] * dt
            q[3] += 30 * D * dt
            q[2] *= (1.0 - min(0.9, dt * 1.5))
            q[4] -= dt
        self.puffs = [q for q in self.puffs if q[4] > 0][-180:]

    def _part_xform(self, name, fx, fy, fw, fh, lift):
        """parçanın (görüntü, merkez x, merkez y, toplam açı) - gövde eğimi + kendi açısı"""
        flip = self.face > 0
        img, (px_, py_), (hx, hy) = (self.bparts_flip if flip else self.bparts)[name]
        X, Y = self.pos
        loc = self.pang[name] * (-1 if flip else 1)
        ang = self.angle
        hw = pygame.math.Vector2(X + hx, Y + hy + lift)
        fc = pygame.math.Vector2(fx + fw / 2.0, fy + fh / 2.0)
        hw = fc + (hw - fc).rotate(-ang)
        tot = ang + loc
        crel = pygame.math.Vector2(px_ + img.get_width() / 2.0 - hx, py_ + img.get_height() / 2.0 - hy)
        c = hw + crel.rotate(-tot)
        return img, c.x, c.y, tot

    def mouth_world(self):
        """ağzın dünyadaki yeri (baş dönünce ağız da onunla döner)"""
        flip = self.face > 0
        X, Y = self.pos
        mx = (self.Wd - self.mouth[0]) if flip else self.mouth[0]
        my = self.mouth[1]
        _img, (px_, py_), (hx, hy) = (self.bparts_flip if flip else self.bparts)["head"]
        loc = self.pang["head"] * (-1 if flip else 1) + self.angle
        v = pygame.math.Vector2(mx - hx, my - hy).rotate(-loc)
        return X + hx + v.x, Y + hy + v.y

    def _draw_part(self, be, name, fx, fy, fw, fh, lift, fade):
        img, cx, cy, tot = self._part_xform(name, fx, fy, fw, fh, lift)
        if hasattr(be, "ren"):
            be.draw(img, cx - img.get_width() / 2.0, cy - img.get_height() / 2.0, alpha=int(255 * fade), angle=-tot)
            return
        q = int(round(tot / 2.0))
        key = (id(img), q)
        hit = self._rot.get(key)
        if hit is None or hit[0] is not img:
            if len(self._rot) > 140:
                self._rot.clear()
            hit = self._rot[key] = (img, pygame.transform.rotozoom(img, q * 2.0, 1.0))
        r = hit[1]
        be.draw(r, cx - r.get_width() / 2.0, cy - r.get_height() / 2.0, alpha=int(255 * fade))

    def bbox(self):
        """ekrandaki kaba kutu (görünmüyorsa None) - üstüne binen butonlar yeniden basılır"""
        if not self.visible:
            return None
        f = self.frames[0][0]
        X, Y = self.pos
        ox = (self.Wd - self.ox - f.get_width()) if self.face > 0 else self.ox
        return pygame.Rect(int(X + ox - 20 * self.D), int(Y + self.oy - 20 * self.D),
                           int(f.get_width() + 40 * self.D), int(f.get_height() + 40 * self.D))

    def _blit(self, be, img, x, y, ang, **kw):
        """eğimli çizim: ekran kartında dönerek (bedava), yazılım yolunda hazır döndürülmüş kare"""
        if abs(ang) < 0.4:
            be.draw(img, x, y, **kw)
            return
        if hasattr(be, "ren"):
            be.draw(img, x, y, angle=-ang, **kw)
            return
        q = int(round(ang / 2.0))
        key = (id(img), q)
        hit = self._rot.get(key)
        if hit is None or hit[0] is not img:
            if len(self._rot) > 48:
                self._rot.clear()
            r = pygame.transform.rotozoom(img, q * 2.0, 1.0)
            hit = self._rot[key] = (img, r)
        r = hit[1]
        be.draw(r, x + (img.get_width() - r.get_width()) / 2.0, y + (img.get_height() - r.get_height()) / 2.0, **kw)

    def draw(self, be, t, fade=1.0):
        """be: çizim arka ucu (main_menu.Backend)"""
        cfg = C.DRAGON
        D = self.D
        if self.visible:
            flip = self.face > 0
            setname, idx = self.cur
            frames = self.sets[setname][1 if flip else 0]
            frame, glow = frames[idx % len(frames)]
            X, Y = self.pos
            if self.state == "fly":
                X += math.sin(t * 0.23) * cfg["drift"][0] * D * 0.25
                Y += math.sin(t * 0.41 + 1.0) * cfg["drift"][1] * D * 0.25
            ox = (self.Wd - self.ox - frame.get_width()) if flip else self.ox
            fx, fy = X + ox, Y + self.oy
            pulse = 0.55 + 0.45 * math.sin(t * 1.9)
            gl = int((70 + 70 * pulse) * fade) // 16 * 16
            if not hasattr(be, "ren"):
                gl = int(104 * fade) // 16 * 16      # yazılım yolu: renk kademesi başına kopya bellekte kalıyordu
            ang = self.angle
            # ışıma yumuşak bir bulut: yazılım yolunda döndürülmez (bellek), ekran kartında döner
            self._blit(be, glow, fx - self.gpad, fy - self.gpad, ang if hasattr(be, "ren") else 0.0,
                       color=(int(gl * 0.55), int(gl * 0.5), gl), add=True)
            self._blit(be, frame, fx, fy, ang, alpha=int(255 * fade))
            setname, idx = self.cur
            lift = self.lifts[setname][idx % len(self.lifts[setname])]
            for pn in PART_ORDER:
                self._draw_part(be, pn, fx, fy, frame.get_width(), frame.get_height(), lift, fade)
            bt = self.breath_t
            if bt >= 0:
                T = cfg["breath_time"]
                grow = min(1.0, bt / 0.35)
                env = min(1.0, bt / 0.15) * (1.0 if bt < T - 0.5 else max(0.0, (T - bt) / 0.5))
                bf = self.breath_flip if flip else self.breath_frames
                img, bx, by = bf[min(5, int(grow * 5.999))]
                flick = 0.85 + 0.15 * math.sin(t * 31.0)
                a = int(255 * env * flick * fade)
                mxo = (self.Wd - self.mouth[0]) if flip else self.mouth[0]
                mx_, my_ = self.mouth_world()
                X = X + (mx_ - (X + mxo))
                Y = Y + (my_ - (Y + self.mouth[1]))
                sgn = 1 if flip else -1
                be.glow(mx_ + sgn * 30 * D, my_ + 20 * D, 60 * D, (40, 120, 200), env * 0.9 * fade)
                be.draw(img, X + bx, Y + by, alpha=a)
                be.draw(img, X + bx, Y + by, alpha=int(a * 0.5), add=True)
                if env > 0.3 and self.rnd.random() < 0.8:
                    sp = self.rnd.uniform(90, 170) * D
                    ang_ = math.atan2(self.breath_dir[1], -self.breath_dir[0] if flip else self.breath_dir[0])
                    ang_ += self.rnd.uniform(-0.35, 0.35)
                    self.sparks.append([mx_ + self.rnd.uniform(-4, 4) * D, my_ + self.rnd.uniform(-4, 6) * D,
                                        math.cos(ang_) * sp, math.sin(ang_) * sp, self.rnd.uniform(0.4, 0.8)])
            for j in range(4):
                v = math.sin(t * 2.3 + j * 1.9)
                if v > 0.6:
                    ex = fx + frame.get_width() * (0.08 + 0.28 * j)
                    ey = fy + frame.get_height() * (0.18 + 0.12 * (j % 2))
                    be.glow(ex, ey, 14 * D, (90, 80, 220), (v - 0.6) * 2.0 * fade)
        for q in self.puffs:
            k = max(0.0, q[4] / q[5])
            be.glow(q[0], q[1], q[7] * 3.2 * D, scale_tuple(q[6], 0.35), k * fade)
            be.dot(q[0], q[1], max(1, int(q[7] * D * (0.5 + 0.5 * k) + 0.5)), q[6], int(220 * k * fade))
        for s in self.sparks:
            k = max(0.0, s[4] / 0.8)
            be.glow(s[0], s[1], 9 * D, (70, 170, 255), k * fade)
            be.dot(s[0], s[1], max(1, int(2 * D * k + 0.5)), (220, 245, 255), int(255 * k * fade))
