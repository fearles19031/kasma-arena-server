"""EvolveArena ana menü efektleri: kar, ışık parıltıları, yerdeki kar ışıltısı,
buton ışıması ve OYNA altın parıltısı.

Hepsi arka plan görselinin ÜSTÜNE çizilir; görselin kendisi değişmez. Bütün
görüntüler (ışık, kar tanesi, buton ışıması, parıltı kareleri) bir kez
hazırlanır; her karede yalnızca konum / parlaklık değişir. Çizim main_menu.py'deki
arka uç (Backend) üzerinden yapılır: ekran kartı varsa doku olarak.
"""
import math
import random

import pygame


def soften(surf, radius, passes=3):
    """küçült-büyüt ile yumuşatma (en küçük kenar 8 pikselin altına inmez)"""
    w, h = surf.get_size()
    f = max(1.5, float(radius))
    sw, sh = max(8, int(w / f)), max(8, int(h / f))
    for _ in range(passes):
        small = pygame.transform.smoothscale(surf, (min(w, sw), min(h, sh)))
        surf = pygame.transform.smoothscale(small, (w, h))
    return surf


def feather_mask(w, h, fx, fy):
    """kenarlara doğru yumuşakça kararan maske (beyaz = görünür)"""
    w, h = int(w), int(h)
    row = pygame.Surface((w, 1))
    for x in range(w):
        a = min(1.0, min(x, w - 1 - x) / float(fx))
        v = int(255 * a * a * (3 - 2 * a))
        row.set_at((x, 0), (v, v, v))
    col = pygame.Surface((1, h))
    for y in range(h):
        a = min(1.0, min(y, h - 1 - y) / float(fy))
        v = int(255 * a * a * (3 - 2 * a))
        col.set_at((0, y), (v, v, v))
    m = pygame.transform.scale(row, (w, h))
    m.blit(pygame.transform.scale(col, (w, h)), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return m


def radial(r):
    """beyaz, kenara doğru sönen yuvarlak ışık (siyah zemin; toplamalı çizim için)"""
    r = max(4, int(r))
    s = pygame.Surface((r * 2, r * 2))
    s.fill((0, 0, 0))
    n = max(10, r // 2)
    for i in range(n, 0, -1):
        f = i / float(n)
        v = int(255 * (1.0 - f) ** 2.0)
        pygame.draw.circle(s, (v, v, v), (r, r), max(1, int(r * f)))
    return s


def shape_points(shape, x, y, w, h, cut):
    if shape == "hexa":
        return [(x, y + h / 2.0), (x + cut, y), (x + w - cut, y), (x + w, y + h / 2.0), (x + w - cut, y + h),
                (x + cut, y + h)]
    return [(x + cut, y), (x + w - cut, y), (x + w, y + cut), (x + w, y + h - cut), (x + w - cut, y + h),
            (x + cut, y + h), (x, y + h - cut), (x, y + cut)]


def button_glow(w, h, shape, cut, spread):
    """butonun dışına yayılan beyaz yumuşak ışık (içi kısık: yazılar okunur kalır)"""
    W, H = int(w + spread * 4), int(h + spread * 4)
    s = pygame.Surface((W, H))
    s.fill((0, 0, 0))
    pygame.draw.polygon(s, (255, 255, 255), shape_points(shape, spread * 2, spread * 2, w, h, cut))
    s = soften(s, spread * 0.55, 3)
    inner = pygame.Surface((W, H))
    inner.fill((255, 255, 255))
    pygame.draw.polygon(inner, (70, 70, 70), shape_points(shape, spread * 2 + 4, spread * 2 + 4, w - 8, h - 8,
                                                          max(1, cut - 3)))
    s.blit(inner, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return s


def sweep_frames(mask, n=18, width=None):
    """OYNA üstünden kayan parıltının hazır kareleri (yalnız butonun içinde)"""
    w, h = mask.get_size()
    width = width or int(h * 0.75)
    band = pygame.Surface((width, int(h * 1.4)))
    band.fill((0, 0, 0))
    for i in range(width):
        d = abs(i - width / 2.0) / (width / 2.0)
        a = max(0.0, 1.0 - d) ** 1.6
        pygame.draw.line(band, (int(150 * a), int(118 * a), int(46 * a)), (i, 0), (i, band.get_height()))
    band = pygame.transform.rotate(band, -16)
    out = []
    for i in range(n):
        f = pygame.Surface((w, h))
        f.fill((0, 0, 0))
        bx = -band.get_width() + (w + band.get_width() * 2) * (i / float(n - 1))
        f.blit(band, (int(bx - band.get_width() / 2), int(-h * 0.25)))
        f.blit(mask, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        out.append(f)
    return out


def flake_sprite(r):
    R = max(2, int(math.ceil(r * 2.2)))
    s = pygame.Surface((R * 2, R * 2), pygame.SRCALPHA)
    for i in range(R, 0, -1):
        f = i / float(R)
        a = (1.0 - f) ** 0.8 if f > 0.45 else 1.0
        pygame.draw.circle(s, (245, 248, 255, int(255 * a)), (R, R), max(1, int(i)))
    return s


class Snow:
    """üç katmanlı kar: uzak (küçük, yavaş, soluk) - yakın (büyük, hızlı, parlak).
    Tanecik sayısı sabit; ekrandan çıkan tane yukarıdan yeniden girer (yeni nesne yok)."""

    SIZES = 5

    def __init__(self, W, H, count, layers, seed=11):
        self.W, self.H = W, H
        rnd = random.Random(seed)
        self.rnd = rnd
        k = W / 1920.0
        n = min(260, int(count * k))
        self.sprites = [flake_sprite((0.8 + 0.55 * i) * k) for i in range(self.SIZES)]
        self.flakes = []
        for i in range(n):
            li = 0 if i % 10 < 5 else (1 if i % 10 < 8 else 2)
            alpha, vmin, vmax, size = layers[li]
            si = min(self.SIZES - 1, max(0, int(round((size * rnd.uniform(0.75, 1.3) - 0.8) / 0.55))))
            self.flakes.append([rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(vmin, vmax) * k,
                                si, int(255 * alpha), rnd.uniform(0, math.tau), rnd.uniform(0.4, 1.2)])
        # aynı görüntüyü kullananlar art arda çizilsin (daha az durum değişimi)
        self.flakes.sort(key=lambda f: (f[3], f[4]))

    def set_blockers(self, polys, cell=4):
        """butonların / panellerin kapladığı yerler (ekran pikseli çokgenleri): bu bölgelere düşen
        kar taneleri çizilmez, böylece kar butonların ARKASINDAN geçiyormuş gibi görünür.
        Haritası bir kez, 1/cell çözünürlükte hazırlanır."""
        mw, mh = self.W // cell + 1, self.H // cell + 1
        m = pygame.Surface((mw, mh))
        m.fill((0, 0, 0))
        for pts in polys:
            pygame.draw.polygon(m, (255, 255, 255), [(x / cell, y / cell) for x, y in pts])
        raw = pygame.image.tobytes(m, "RGB") if hasattr(pygame.image, "tobytes") else pygame.image.tostring(m, "RGB")
        self.block = (bytes(raw[0::3]), mw, mh, cell)

    def update_draw(self, be, t, dt, fade=1.0):
        W, H = self.W, self.H
        blk = getattr(self, "block", None)
        if blk is not None:
            bm, bw, bh, cell = blk
        k = W / 1920.0
        wind = math.sin(t * 0.13) * 14 * k
        sway = 16 * k
        sprites = self.sprites
        draw = be.draw
        sin = math.sin
        for f in self.flakes:
            f[1] += f[2] * dt
            f[0] += (sin(t * f[6] + f[5]) * sway + wind) * dt
            if f[1] > H + 6:
                f[1] = -6.0
                f[0] = self.rnd.uniform(-20, W + 20)
            if f[0] < -10:
                f[0] += W + 20
            elif f[0] > W + 10:
                f[0] -= W + 20
            if blk is not None:
                cx, cy = int(f[0]) // cell, int(f[1]) // cell
                if 0 <= cx < bw and 0 <= cy < bh and bm[cy * bw + cx]:
                    continue                  # butonun arkasında
            s = sprites[f[3]]
            draw(s, f[0] - s.get_width() * 0.5, f[1] - s.get_height() * 0.5, alpha=int(f[4] * fade))


class Lights:
    """görseldeki ışık kaynaklarında (meşale, fener, ay, kuzey ışığı) hafif nefes alan
    parıltı; yerdeki karda ara ara yanıp sönen ışıltılar"""

    def __init__(self, bg, D, avoid=(), seed=5):
        self.D = D
        rnd = random.Random(seed)
        small = pygame.transform.smoothscale(bg, (480, 270))
        warm, snow = [], []

        def blocked(X, Y):
            return any(a <= X <= a + w and b <= Y <= b + h for a, b, w, h in avoid)
        for y in range(270):
            for x in range(480):
                r, g, b = small.get_at((x, y))[:3]
                X, Y = x * 4, y * 4
                if blocked(X, Y):
                    continue
                if r > 235 and g > 150 and b < 140 and Y > 180:
                    warm.append((X, Y))
                elif Y > 840 and r > 190 and g > 185 and b > 215 and max(r, g, b) - min(r, g, b) < 60:
                    snow.append((X, Y))
        self.warm = []
        for (x, y) in warm:
            if all((x - a) ** 2 + (y - b) ** 2 > 44 ** 2 for a, b, _ in self.warm):
                self.warm.append((x, y, rnd.uniform(0, math.tau)))
        rnd.shuffle(snow)
        self.snow = [(x + rnd.uniform(-2, 2), y + rnd.uniform(-2, 2), rnd.uniform(0, math.tau), rnd.uniform(0.6, 1.4))
                     for x, y in snow[:70]]
        self.fixed = [(512, 165, 220, (46, 38, 80), 0.9, 0.0),         # ay
                      (920, 90, 280, (8, 50, 40), 1.0, 1.7),            # kuzey ışığı
                      (1220, 70, 200, (8, 44, 36), 0.8, 3.1)]

    def draw(self, be, t, fade=1.0):
        D = self.D
        for (x, y, r, col, amp, ph) in self.fixed:
            be.glow(x * D, y * D, r * D, col, (0.55 + 0.45 * math.sin(t * 0.45 + ph)) * amp * fade)
        for (x, y, ph) in self.warm:
            v = (0.45 + 0.25 * math.sin(t * 7.3 + ph) + 0.15 * math.sin(t * 17.0 + ph * 1.7)) * fade
            be.glow(x * D, y * D, 34 * D, (130, 70, 18), v)
        for (x, y, ph, sp) in self.snow:
            v = math.sin(t * sp + ph)
            if v > 0.6:
                a = (v - 0.6) / 0.4 * fade
                be.glow(x * D, y * D, 9 * D, (150, 160, 200), a)
                be.dot(x * D, y * D, max(1, int(1.6 * D * a + 0.5)), (255, 255, 255), int(255 * a))
