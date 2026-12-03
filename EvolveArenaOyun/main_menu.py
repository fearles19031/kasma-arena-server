"""EvolveArena ana menüsü (görsel tabanlı, ekran kartında çizilir).

- Arka plan: assets/menu/EvolveArena_1920x1080.png ya da _2560x1440.png. Ekrana
  uygun olan seçilir, BİR KEZ yüklenir ve ekran kartına doku olarak verilir.
- Görselin üstüne ikinci bir buton / yazı / panel çizilmez. Görseldeki
  butonların yerine görünmez, gerçek tıklama alanları konur; her biri oyunun
  MEVCUT işlevini çağırır.
- Değişen bilgiler (zorluk, elmas, karakter, giriş durumu, kartopu hakkı)
  görseldekinden farklıysa yalnız o küçük alan temizlenip gerçek değer yazılır
  (menu_config.LIVE_VALUES ile kapatılabilir).
- Günlük ödül alınmışsa / çark hakkı bitmişse o buton mora döner ("alındı").
- Menü ekranın gerçek çözünürlüğünde (1920x1080, 2560x1440...) çizilir. Her
  karede yalnızca hazır dokular yerine konur: görüntü üretme / ölçekleme yok.
- Bir hata olursa oyun çökmez: hata crash_log.txt'ye yazılır, oyunun kendi eski
  menüsüne geçilir.

Kurulum: EvolveArena.py sonunda  main_menu.install(globals())  çağrılır.
"""
import math
import os
import time
import traceback

import pygame

import menu_config as C
import menu_effects as FX
import dragon_animation as DR

G = None               # EvolveArena.py'nin global adları (install ile bağlanır)
_ORIG = {}             # oyunun eski menü yöntemleri (yedek)
_BG_RAW = {}           # dosya adı -> yüklenmiş görsel
_BG_SCALED = {}        # (dosya, w, h) -> o boya getirilmiş görsel
_FONTS = {}
_TEXT = {}
_DEAD = [False]        # yeni menü hata verdiyse True
CAPTURE = [False, None]  # test aracı: True yapılırsa son kare CAPTURE[1]'e kopyalanır


# ---------------------------------------------------------------------------
# yazı
# ---------------------------------------------------------------------------
def _font(face, px):
    px = max(6, int(px))
    key = (face, px)
    f = _FONTS.get(key)
    if f is None:
        fn = {"b5": "BarlowSC-Medium.ttf", "b6": "BarlowSC-SemiBold.ttf", "b7": "BarlowSC-Bold.ttf"}[face]
        try:
            f = pygame.font.Font(os.path.join(C.FONT_DIR, fn), px)
        except Exception:
            f = pygame.font.Font(None, int(px * 1.3))
        _FONTS[key] = f
    return f


def _text_surf(txt, face, px, col, max_w=None, shadow=True):
    """gölgeli yazı görüntüsü (önbellekli) ve büyük harf ortasının yüksekliği"""
    txt = str(txt)
    while max_w and px > 8 and _font(face, px).size(txt)[0] > max_w:
        px -= 1
    key = (txt, face, px, tuple(col), shadow)
    hit = _TEXT.get(key)
    if hit is not None:
        return hit
    f = _font(face, px)
    img = f.render(txt, True, col)
    sd = max(1, px // 14)
    s = pygame.Surface((img.get_width() + 2, img.get_height() + sd + 1), pygame.SRCALPHA)
    if shadow:
        sh = f.render(txt, True, (8, 4, 18))
        sh.set_alpha(170)
        s.blit(sh, (1, sd))
    s.blit(img, (0, 0))
    if pygame.display.get_surface() is not None:
        s = s.convert_alpha()
    if len(_TEXT) > 300:
        _TEXT.clear()
    hit = _TEXT[key] = (s, f.get_ascent() - px * 0.36)
    return hit


def _put_text(be, txt, x, y, face, px, col, anchor="c", max_w=None, shadow=True, alpha=255):
    s, cap = _text_surf(txt, face, px, col, max_w, shadow)
    if anchor == "c":
        x0 = x - s.get_width() / 2.0
    elif anchor == "r":
        x0 = x - s.get_width()
    else:
        x0 = x
    be.draw(s, x0, y - cap, alpha=alpha)


# ---------------------------------------------------------------------------
# çizim arka uçları
# ---------------------------------------------------------------------------
class GPUBackend:
    """SDL Renderer: her görüntü bir kez dokuya çevrilir, sonra yalnız çizilir."""

    def __init__(self, ren):
        self.ren = ren
        self.tex = {}
        from pygame._sdl2 import video as _vid
        self._vid = _vid
        self._glow = None
        self._white = None

    def texture(self, surf):
        k = id(surf)
        hit = self.tex.get(k)
        if hit is None or hit[0] is not surf:
            if len(self.tex) > 900:
                self.tex.clear()
            t = self._vid.Texture.from_surface(self.ren, surf)
            hit = self.tex[k] = (surf, t, bool(surf.get_flags() & pygame.SRCALPHA))
        return hit

    def forget(self, surf):
        self.tex.pop(id(surf), None)

    def draw(self, surf, x, y, w=None, h=None, alpha=255, color=None, add=False, angle=0.0):
        if alpha <= 0:
            return
        _s, t, has_a = self.texture(surf)
        if add:
            t.blend_mode = 2
        elif has_a or alpha < 255:
            t.blend_mode = 1
        else:
            t.blend_mode = 0
        t.alpha = max(0, min(255, int(alpha)))
        t.color = color if color is not None else (255, 255, 255)
        dst = (int(x), int(y), int(w if w is not None else surf.get_width()),
               int(h if h is not None else surf.get_height()))
        if angle:
            t.draw(dstrect=dst, angle=angle)          # kendi merkezi çevresinde
        else:
            t.draw(dstrect=dst)

    def glow(self, x, y, r, col, k):
        if k <= 0.02 or r < 1:
            return
        if self._glow is None:
            self._glow = FX.radial(96)
        k = min(1.0, k)
        self.draw(self._glow, x - r, y - r, 2 * r, 2 * r, color=(int(col[0] * k), int(col[1] * k), int(col[2] * k)),
                  add=True)

    def dot(self, x, y, size, col, alpha):
        if self._white is None:
            self._white = pygame.Surface((4, 4), pygame.SRCALPHA)
            self._white.fill((255, 255, 255, 255))
        self.draw(self._white, x, y, size, size, alpha=alpha, color=col)

    def fill(self, rect, col, alpha=255):
        if self._white is None:
            self._white = pygame.Surface((4, 4), pygame.SRCALPHA)
            self._white.fill((255, 255, 255, 255))
        self.draw(self._white, rect[0], rect[1], rect[2], rect[3], alpha=alpha, color=col)


class CPUBackend:
    """Ekran kartı kullanılamazsa (reklam filmi, eski sürücü): aynı çizimler yüzeye."""

    def __init__(self, target):
        self.target = target
        self.cache = {}
        self._glow = FX.radial(96)

    def _mod(self, surf, w, h, alpha, color, add):
        key = (id(surf), w, h, alpha // 16, color and tuple(c // 16 for c in color), add)
        s = self.cache.get(key)
        if s is None or s[0] is not surf:
            img = surf
            if (w, h) != surf.get_size():
                img = pygame.transform.smoothscale(surf, (max(1, int(w)), max(1, int(h))))
            if color is not None and color != (255, 255, 255):
                img = img.copy()
                img.fill(tuple(color[:3]), special_flags=pygame.BLEND_RGB_MULT)
            if alpha < 255 and not add:
                img = img.copy() if img is surf else img
                img.set_alpha(alpha)
            if len(self.cache) > 600:
                self.cache.clear()
            s = self.cache[key] = (surf, img)
        return s[1]

    def draw(self, surf, x, y, w=None, h=None, alpha=255, color=None, add=False):
        if alpha <= 0:
            return
        w = int(w if w is not None else surf.get_width())
        h = int(h if h is not None else surf.get_height())
        img = surf
        if (w, h) != surf.get_size() or alpha < 255 or (color is not None and color != (255, 255, 255)):
            img = self._mod(surf, w, h, int(alpha), color, add)
        self.target.blit(img, (int(x), int(y)), special_flags=pygame.BLEND_RGB_ADD if add else 0)

    def glow(self, x, y, r, col, k):
        if k <= 0.05 or r < 2:
            return
        lv = max(1, min(8, int(k * 8 + 0.5)))
        r = max(2, int(r) // 2 * 2)
        c = (col[0] * lv // 8, col[1] * lv // 8, col[2] * lv // 8)
        self.draw(self._glow, x - r, y - r, 2 * r, 2 * r, color=c, add=True)

    def dot(self, x, y, size, col, alpha):
        if alpha > 40:
            self.target.fill(col, (int(x), int(y), int(size), int(size)))

    def fill(self, rect, col, alpha=255):
        if alpha >= 255:
            self.target.fill(col, rect)
        elif alpha > 0:
            s = self.cache.get(("fill", rect[2], rect[3]))
            if s is None:
                s = self.cache[("fill", rect[2], rect[3])] = pygame.Surface((rect[2], rect[3]))
            s.fill(col)
            s.set_alpha(alpha)
            self.target.blit(s, (rect[0], rect[1]))


# ---------------------------------------------------------------------------
# yardımcılar
# ---------------------------------------------------------------------------
def _pick_background(tw):
    have = [(w, h, fn) for (w, h, fn) in C.BACKGROUNDS if os.path.exists(os.path.join(C.MENU_DIR, fn))]
    if not have:
        raise FileNotFoundError("assets/menu içinde menü görseli yok")
    big = sorted([b for b in have if b[0] >= tw], key=lambda b: b[0])
    return (big[0] if big else max(have, key=lambda b: b[0]))[2]


def _background(tw, th):
    """hedef boydaki arka plan (görseller 16:9: esnemez, kırpılmaz). Diskten bir kez okunur."""
    fn = _pick_background(tw)
    key = (fn, tw, th)
    s = _BG_SCALED.get(key)
    if s is not None:
        return s
    raw = _BG_RAW.get(fn)
    if raw is None:
        raw = pygame.image.load(os.path.join(C.MENU_DIR, fn))
        if pygame.display.get_surface() is not None:
            raw = raw.convert()
        _BG_RAW[fn] = raw
    s = raw if raw.get_size() == (tw, th) else pygame.transform.smoothscale(raw, (tw, th))
    if len(_BG_SCALED) > 2:
        _BG_SCALED.clear()
    _BG_SCALED[key] = s
    return s


def _point_in_poly(x, y, pts):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi:
            inside = not inside
        j = i
    return inside


def _log_error(where):
    try:
        path = os.path.join(G["get_save_dir"](), "crash_log.txt")
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n=== %s  v%s  yeni ana menü kapatıldı (%s) ===\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), G.get("GAME_VERSION", "?"), where))
            f.write(traceback.format_exc())
    except Exception:
        pass
    print("yeni ana menü kapatıldı:", where)
    traceback.print_exc()


# ---------------------------------------------------------------------------
# ekran kartında çizim (Display'e eklenir)
# ---------------------------------------------------------------------------
def _gpu_begin(disp):
    """(arka uç, W, H) ya da None (o zaman 1280x720 yazılım yolu kullanılır).
    Kip 1 (ekran kartı): menü, ekranın kendi çözünürlüğündeki bir hedef dokuya çizilir.
    Kip 2 (yazılım, yerel çözünürlük): ekran kartı yavaşsa menü işlemcide yerel çözünürlükteki
    bir yüzeye çizilir ve tek doku olarak ekrana verilir (netlik korunur).
    Pencerenin mantıksal boyuna (1280x720) hiç dokunulmaz: fare koordinatları değişmez."""
    if G.get("IS_WEB") or G.get("MOBILE") or getattr(disp, "_mm_native_off", False):
        return None
    if getattr(disp, "scaled_mode", False) is not True or disp.canvas is not disp.screen:
        return None
    try:
        win = G["_sdl_window"]()
        ww, wh = win.size
        VW, VH = G["VIRTUAL_W"], G["VIRTUAL_H"]
        S = max(0.5, min(ww / float(VW), wh / float(VH)))
        W, H = int(round(VW * S)), int(round(VH * S))
        rc = getattr(disp, "_mm_ren", None)
        if rc is None or rc[0] is not disp.screen:
            from pygame._sdl2 import video as _vid
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ren = _vid.Renderer.from_window(win)
            old = os.environ.get("SDL_RENDER_SCALE_QUALITY", "1")
            os.environ["SDL_RENDER_SCALE_QUALITY"] = "1"
            try:
                ovl_tex = _vid.Texture(ren, (VW, VH), streaming=True)
            finally:
                os.environ["SDL_RENDER_SCALE_QUALITY"] = old
            ovl_tex.blend_mode = 1
            rc = disp._mm_ren = [disp.screen, ren, GPUBackend(ren), ovl_tex,
                                 pygame.Surface((VW, VH), pygame.SRCALPHA), _vid, None]
        _scr, ren, be, ovl_tex, ovl, _vid, tgt = rc
        if getattr(disp, "_mm_gpu_off", False):
            sw = getattr(disp, "_mm_sw", None)
            if sw is None or sw[0].get_size() != (W, H):
                old = os.environ.get("SDL_RENDER_SCALE_QUALITY", "1")
                os.environ["SDL_RENDER_SCALE_QUALITY"] = "1"
                try:
                    tex = _vid.Texture(ren, (W, H), streaming=True)
                finally:
                    os.environ["SDL_RENDER_SCALE_QUALITY"] = old
                surf = pygame.Surface((W, H)).convert()
                sw = disp._mm_sw = (surf, tex, CPUBackend(surf))
            be = sw[2]
        else:
            if tgt is None or tgt.width != W or tgt.height != H:
                old = os.environ.get("SDL_RENDER_SCALE_QUALITY", "1")
                os.environ["SDL_RENDER_SCALE_QUALITY"] = "1"
                try:
                    tgt = rc[6] = _vid.Texture(ren, (W, H), target=True)
                finally:
                    os.environ["SDL_RENDER_SCALE_QUALITY"] = old
            ren.target = tgt
            ren.draw_color = (0, 0, 0, 255)
            ren.clear()
        ovl.fill((0, 0, 0, 0))
        disp._mm_t0 = time.perf_counter()
        disp.canvas = ovl          # imleç, sohbet, eğitim, FPS yazısı... bu saydam katmana çizilir
        disp._mm_on = (W, H)
        G["_GLOW_ON_ALPHA"] = True
        return be, W, H
    except Exception:
        _log_error("ekran kartı")
        try:
            rc = getattr(disp, "_mm_ren", None)
            if rc is not None:
                rc[1].target = None
        except Exception:
            pass
        if getattr(disp, "_mm_gpu_off", False):
            disp._mm_native_off = True
        disp._mm_gpu_off = True
        return None


def _gpu_end(disp, present=True):
    _scr, ren, be, ovl_tex, ovl, _vid, tgt = disp._mm_ren
    W, H = disp._mm_on
    disp._mm_on = None
    disp.canvas = disp.screen
    G["_GLOW_ON_ALPHA"] = False
    VW, VH = G["VIRTUAL_W"], G["VIRTUAL_H"]
    sw_mode = getattr(disp, "_mm_gpu_off", False) and getattr(disp, "_mm_sw", None) is not None
    try:
        if not present:
            return
        if sw_mode:
            surf, tex, _be = disp._mm_sw
            # yazılım kipi: üst katman yerel çözünürlüğe büyütülüp yüzeye bindirilir
            small = getattr(disp, "_mm_small", None)
            if small is None:
                small = disp._mm_small = pygame.Surface((VW // 8, VH // 8), pygame.SRCALPHA)
            pygame.transform.smoothscale(ovl, small.get_size(), small)
            r = small.get_bounding_rect()
            if r.w and r.h:
                Sx = W / float(VW)
                r = pygame.Rect(r.x * 8 - 8, r.y * 8 - 8, r.w * 8 + 16, r.h * 8 + 16).clip(ovl.get_rect())
                big = pygame.transform.smoothscale(ovl.subsurface(r), (max(1, int(round(r.w * Sx))),
                                                                       max(1, int(round(r.h * Sx)))))
                surf.blit(big, (int(round(r.x * Sx)), int(round(r.y * Sx))))
            if CAPTURE[0]:
                CAPTURE[1] = surf.copy()
            tex.update(surf)
            ren.draw_color = (0, 0, 0, 255)
            ren.clear()
            tex.draw(dstrect=(0, 0, VW, VH))
            ren.present()
            return
        # ekran kartı kipi: üst katman bütün olarak yüklenip menü dokusunun üstüne çizilir
        ovl_tex.update(ovl)
        ovl_tex.draw(dstrect=(0, 0, W, H))
        if CAPTURE[0]:                      # yalnız test aracı için: çizilen kareyi sakla
            if CAPTURE[1] is None or CAPTURE[1].get_size() != (W, H):
                CAPTURE[1] = pygame.Surface((W, H))
            ren.to_surface(CAPTURE[1])
        ren.target = None
        ren.draw_color = (0, 0, 0, 255)
        ren.clear()
        tgt.draw(dstrect=(0, 0, VW, VH))    # mantıksal 1280x720 = pencerenin gerçek pikselleri (1:1)
        ren.present()
        _watch_renderer(disp, time.perf_counter() - getattr(disp, "_mm_t0", time.perf_counter()))
    finally:
        try:
            ren.target = None
        except Exception:
            pass


def _watch_renderer(disp, sec):
    """Ekran kartı hızlandırması yoksa (SDL yazılım çizicisi) dokularla çizim yavaş kalır:
    ilk ~2 sn menünün ortalama çizim + basma süresi çok uzunsa yazılım yoluna geçilir."""
    if not C.GPU_AUTO_FALLBACK:
        return
    st = disp.__dict__.setdefault("_mm_watch", [0, 0.0])
    if st[0] < 0:
        return
    st[0] += 1
    if st[0] > 10:                      # ilk kareler (doku yükleme) sayılmaz
        st[1] += sec
    if st[0] >= 130:
        avg = st[1] / 120.0
        st[0] = -1
        if avg > C.GPU_SLOW_MS / 1000.0:
            print("ekran kartı yavaş (%.1f ms/kare): menü işlemcide (yerel çözünürlükte) çiziliyor" % (avg * 1000))
            disp._mm_gpu_off = True


def _present(disp):
    if not getattr(disp, "_mm_on", None):
        return _ORIG["present"](disp)
    try:
        _gpu_end(disp)
    except Exception:
        _log_error("ekrana basma")
        if getattr(disp, "_mm_gpu_off", False):
            disp._mm_native_off = True
        disp._mm_gpu_off = True
        try:
            pygame.display.flip()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Noel Baba
# ---------------------------------------------------------------------------
def _blit_alpha(be, surf, x, y, alpha):
    """sürekli (basamaksız) saydamlıkla basar: yazılım yolunda önbellekli kopyalar 16
    kademeliydi, solma adım adım görünüyordu"""
    alpha = max(0, min(255, int(alpha)))
    if alpha <= 0:
        return
    if isinstance(be, CPUBackend):
        surf.set_alpha(alpha)
        be.target.blit(surf, (int(x), int(y)))
        surf.set_alpha(255)
    else:
        be.draw(surf, x, y, alpha=alpha)


def _smooth(f):
    f = max(0.0, min(1.0, f))
    return f * f * (3.0 - 2.0 * f)


_HOHO = [None, False]          # (ses, hazırlanıyor mu)


def _make_hohoho():
    """'HO HO HO' + çan sesi: oyunun kendi ses üreticisiyle (ses dosyası yok), arka planda bir kez"""
    try:
        T, M = G["_env_tone"], G["_mix"]
        parts = []
        for i, (f0, f1, d) in enumerate(((128, 104, 0.30), (124, 100, 0.30), (116, 84, 0.56))):
            o = i * 0.40
            parts += [(T(0, 0.08, 0.09, "noise", power=2.0), o),                       # "h" nefesi
                      (T(f0, d, 0.40, "sine", f_end=f1, attack=0.035, power=0.9, vib=0.025), o + 0.03),
                      (T(f0 * 2, d, 0.20, "tri", f_end=f1 * 2, attack=0.035, power=1.1), o + 0.03),
                      (T(f0 * 3, d * 0.8, 0.07, "sine", f_end=f1 * 3, attack=0.03, power=1.3), o + 0.03)]
        for k in range(7):                                                               # kızak çanları
            parts.append((T(2093 if k % 2 else 1760, 0.24, 0.06, "sine", power=2.4), 1.25 + k * 0.075))
        au = G["audio"]
        raw = G["_to_bytes"](M(parts), getattr(au, "channels", 1))
        if getattr(au, "ok", False):
            au.sounds["hohoho"] = pygame.mixer.Sound(buffer=raw)
            _HOHO[0] = True
    except Exception:
        _log_error("hohoho")


def _hohoho_prepare():
    if _HOHO[1]:
        return
    _HOHO[1] = True
    try:
        import threading
        threading.Thread(target=_make_hohoho, daemon=True).start()
    except Exception:
        pass


class Santa:
    """Görselden ayrılan kızak: soldan gelir, ayın önünden geçer, sağdaki ağaçlığa doğru
    küçülerek uçar ve hissettirmeden yavaşça kaybolur; giderken "HO HO HO" der.
    Bir süre sonra yeniden gelir."""

    STEPS = 64                 # ölçek kademesi (0.35 .. 1.0): adım adım küçülme görünmesin

    def __init__(self, D):
        cfg = C.SANTA
        self.D = D
        fn = "santa_2560.png" if D > 1.01 else "santa_1920.png"
        raw = pygame.image.load(os.path.join(C.MENU_DIR, fn))
        if pygame.display.get_surface() is not None:
            raw = raw.convert_alpha()
        self.raw = raw
        self.w0, self.h0 = cfg["size"][0] * D, cfg["size"][1] * D
        self.lo = cfg["end_scale"] - 0.02
        self.sizes = {}
        self.u = cfg["start_u"]
        self.wait = 0.0
        self.trail = []
        self.rnd = __import__("random").Random(3)
        self.said = False
        self.ho_t = -1.0           # "HO HO HO" yazısının yaşı (-1: yok)
        self.ho_pos = (0.0, 0.0)
        _hohoho_prepare()

    def img(self, sc):
        """ölçeğe en yakın hazır görüntü (64 kademe, gerektikçe hazırlanır)"""
        q = int(round((sc - self.lo) / (1.0 - self.lo) * (self.STEPS - 1)))
        q = max(0, min(self.STEPS - 1, q))
        im = self.sizes.get(q)
        if im is None:
            f = self.lo + (1.0 - self.lo) * q / float(self.STEPS - 1)
            im = self.sizes[q] = pygame.transform.smoothscale(
                self.raw, (max(1, int(self.w0 * f)), max(1, int(self.h0 * f))))
        return im

    def pos(self, u):
        a, b, c, d = C.SANTA["path"]
        m = 1 - u
        return (m ** 3 * a[0] + 3 * m * m * u * b[0] + 3 * m * u * u * c[0] + u ** 3 * d[0],
                m ** 3 * a[1] + 3 * m * m * u * b[1] + 3 * m * u * u * c[1] + u ** 3 * d[1])

    def update(self, dt):
        cfg = C.SANTA
        if self.wait > 0:
            self.wait -= dt
            if self.wait <= 0:
                self.u = 0.0
                self.said = False
        else:
            self.u += dt / cfg["fly_time"]
            if self.u >= 1.0:
                self.u = 1.0
                self.wait = cfg["gap"]
            if not self.said and self.u >= cfg.get("ho_at", 0.66):
                self.said = True
                self.ho_t = 0.0
                x, y = self.pos(self.u)
                self.ho_pos = (x, y)
                try:
                    G["sfx"]("hohoho", 0.9, 0.0)
                except Exception:
                    pass
        if self.ho_t >= 0:
            self.ho_t += dt
            if self.ho_t > 3.2:
                self.ho_t = -1.0
        for p in self.trail:
            p[2] -= dt * 0.9
            p[1] += dt * 7 * self.D
        self.trail = [p for p in self.trail if p[2] > 0][-60:]

    def scale(self, u):
        cfg = C.SANTA
        if u <= cfg["shrink_from"]:
            return 1.0
        f = _smooth((u - cfg["shrink_from"]) / (1.0 - cfg["shrink_from"]))
        return 1.0 - (1.0 - cfg["end_scale"]) * f

    def alpha(self, u):
        """kayboluş: yumuşak eğriyle, birkaç saniyeye yayılmış (göz fark etmeden)"""
        fa = C.SANTA["fade_from"]
        if u <= fa:
            return 1.0
        return 1.0 - _smooth((u - fa) / (1.0 - fa))

    def draw(self, be, t, fade=1.0):
        D = self.D
        for p in self.trail:
            k = p[2]
            be.glow(p[0], p[1], 7 * D * p[3], (170, 130, 50), k * fade)
            be.dot(p[0], p[1], max(1, int(2 * D * p[3] * k + 0.5)), (255, 236, 170), int(230 * k * fade))
        self.draw_ho(be, t, fade)
        if self.wait > 0:
            return
        u = self.u
        x, y = self.pos(u)
        sc = self.scale(u)
        img = self.img(sc)
        a = self.alpha(u)
        bob = math.sin(t * 2.6) * 2.0 * D * sc
        X, Y = x * D, y * D + bob
        if self.rnd.random() < 0.75 * a:
            self.trail.append([X + img.get_width() * 0.08, Y + img.get_height() * 0.7, a, sc])
        be.glow(X + img.get_width() * 0.5, Y + img.get_height() * 0.5, 60 * D * sc, (40, 30, 60), 0.7 * a * fade)
        _blit_alpha(be, img, X, Y, 255 * a * fade)

    def draw_ho(self, be, t, fade):
        """'HO HO HO' yazısı: sözcükler sesle birlikte sırayla belirir, yükselip söner"""
        if self.ho_t < 0:
            return
        D = self.D
        if self.wait <= 0:
            # yazı kızağı izler (kızağın üstünde, biraz önünde)
            sc = self.scale(self.u)
            px_, py_ = self.pos(self.u)
            self.ho_pos = (px_ + C.SANTA["size"][0] * sc * 0.30, py_ - 8)
        hx, hy = self.ho_pos
        for i in range(3):
            age = self.ho_t - i * 0.40
            if age <= 0:
                continue
            a = _smooth(age / 0.25) * (1.0 - _smooth((age - 1.6) / 1.0))
            if a <= 0.01:
                continue
            px = 30 * D
            sx = (hx - 52 + i * 46) * D
            sy = (hy - 14 - age * 12 - i * 7) * D + math.sin(t * 5 + i) * 2 * D
            s, cap = _text_surf("HO", "b7", px, (255, 244, 214))
            be.glow(sx + s.get_width() * 0.5, sy + s.get_height() * 0.5, 34 * D, (120, 40, 30), 0.5 * a * fade)
            _blit_alpha(be, s, sx, sy - cap, 255 * a * fade)


# ---------------------------------------------------------------------------
# menü
# ---------------------------------------------------------------------------
class MainMenu:
    def __init__(self, app):
        self.app = app
        self.size = None
        self.hover = {}
        self.was_hover = None
        self.cache = {}
        self.intro_t = 0.0
        self.last_t = -99.0
        self.dragon = None
        self._live_now = set()

    # ---- koordinatlar ----
    def poly(self, name, D=1.0):
        b = C.BUTTONS[name]
        x, y, w, h = b["rect"]
        return [(px * D, py * D) for px, py in FX.shape_points(b["shape"], x, y, w, h, b["cut"])]

    def logical_rect(self, name):
        k = G["VIRTUAL_W"] / float(C.DESIGN_W)
        x, y, w, h = C.BUTTONS[name]["rect"]
        return pygame.Rect(int(x * k), int(y * k), int(w * k), int(h * k))

    def hit(self, mouse_pos):
        k = C.DESIGN_W / float(G["VIRTUAL_W"])
        mx, my = mouse_pos[0] * k, mouse_pos[1] * k
        for name in reversed(C.BUTTON_ORDER):
            if _point_in_poly(mx, my, self.poly(name)):
                return name
        return None

    # ---- hazırlık (çözünürlük değişince bir kez) ----
    def prepare(self, W, H):
        if self.size == (W, H):
            return
        self.size = (W, H)
        self.cache = {}
        self.bg = _background(W, H)
        D = self.D = W / float(C.DESIGN_W)
        self.snow = FX.Snow(W, H, C.SNOW_FLAKES, C.SNOW_LAYERS)
        self.lights = FX.Lights(self.bg, D)
        # kar butonların ve panellerin ARKASINDAN geçsin: kardan sonra bu parçalar yeniden basılır
        polys = []
        for b in list(C.BUTTONS.values()) + list(C.SNOW_COVERS.values()):
            x, y, w, h = [v * D for v in b["rect"]]
            g = 3 * D                         # tanenin yarıçapı kadar pay: kenara değmeden kaybolsun
            polys.append(FX.shape_points(b["shape"], x - g, y - g, w + 2 * g, h + 2 * g, b["cut"] * D + g))
        self.snow.set_blockers(polys)
        self.santa = Santa(D) if C.SANTA else None
        try:
            self.dragon = DR.Dragon(D)
        except Exception:
            _log_error("ejderha")
            self.dragon = None
        # buton ışımaları (beyaz; renk çizimde verilir) ve aydınlatma görüntüleri
        self.glows, self.lifts = {}, {}
        for name, b in C.BUTTONS.items():
            x, y, w, h = [v * D for v in b["rect"]]
            if b.get("glow", True):
                sp = (22 if name == "play" else 16) * D
                self.glows[name] = (FX.button_glow(w, h, b["shape"], b["cut"] * D, sp), x - sp * 2, y - sp * 2)
            if b.get("lift", 1.0) > 0:
                self.lifts[name] = self.crop(name)
        x, y, w, h = [int(v * D) for v in C.BUTTONS["play"]["rect"]]
        m = pygame.Surface((w, h))
        m.fill((0, 0, 0))
        pygame.draw.polygon(m, (255, 255, 255), [(px - x, py - y) for px, py in self.poly("play", D)])
        self.sweep = FX.sweep_frames(m)
        self.play_px = (x, y, w, h)
        self.claimed = {n: self.claimed_img(n) for n in ("gift", "wheel")}

    def crop(self, name, src=None):
        """butonun görseldeki pikselleri, şekil dışı siyah (toplamalı aydınlatma için)"""
        D = self.D
        src = src or self.bg
        x, y, w, h = [int(v * D) for v in C.BUTTONS[name]["rect"]]
        r = pygame.Rect(x, y, w, h).clip(src.get_rect())
        s = src.subsurface(r).copy()
        m = pygame.Surface(r.size)
        m.fill((0, 0, 0))
        pygame.draw.polygon(m, (255, 255, 255), [(px - r.x, py - r.y) for px, py in self.poly(name, D)])
        s.blit(m, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        return s, r.x, r.y

    def patched_bg(self):
        """canlı değer alanları (zorluk, elmas, giriş, karakter...) temizlenmiş görsel"""
        bgp = self.cache.get("patched_bg")
        if bgp is None:
            bgp = self.bg.copy()
            for key, spec in C.LIVE.items():
                if isinstance(spec, dict) and "rect" in spec:
                    img, x, y = self.patch(key, spec["rect"], spec.get("side", "both"))
                    bgp.blit(img, (x, y))
            self.cache["patched_bg"] = bgp
        return bgp

    def live_keys_of(self, name):
        """butonun üstüne düşen canlı değer alanları"""
        ck = ("lk", name)
        ks = self.cache.get(ck)
        if ks is None:
            br = pygame.Rect(C.BUTTONS[name]["rect"])
            ks = self.cache[ck] = tuple(k for k, sp in C.LIVE.items()
                                        if isinstance(sp, dict) and "rect" in sp and br.colliderect(sp["rect"]))
        return ks

    def lift_img(self, name):
        """üstüne gelinince aydınlatma: alanda canlı değer yazılıysa temizlenmiş görselden
        (yoksa görselde basılı eski yazı - ör. KABUS - aydınlanıp hafifçe beliriyordu)"""
        lf = self.lifts.get(name)
        if lf is None:
            return None
        if any(k in self._live_now for k in self.live_keys_of(name)):
            ck = ("liftp", name)
            p = self.cache.get(ck)
            if p is None:
                p = self.cache[ck] = self.crop(name, self.patched_bg())
            return p
        return lf

    def cover(self, name, spec=None):
        """butonun / panelin görseldeki pikselleri, şekil dışı saydam"""
        D = self.D
        b = spec or C.BUTTONS[name]
        x, y, w, h = [int(v * D) for v in b["rect"]]
        r = pygame.Rect(x - 1, y - 1, w + 2, h + 2).clip(self.bg.get_rect())
        s = pygame.Surface(r.size, pygame.SRCALPHA)
        s.blit(self.bg, (0, 0), area=r)
        m = pygame.Surface(r.size, pygame.SRCALPHA)
        pts = FX.shape_points(b["shape"], x, y, w, h, b["cut"] * D)
        pygame.draw.polygon(m, (255, 255, 255, 255), [(px - r.x, py - r.y) for px, py in pts])
        s.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        if pygame.display.get_surface() is not None:
            s = s.convert_alpha()
        return s, r.x, r.y

    def claimed_img(self, name):
        """alınmış ödül / bitmiş çark: aynı buton, gri-mor tonda"""
        D = self.D
        x, y, w, h = [int(v * D) for v in C.BUTTONS[name]["rect"]]
        r = pygame.Rect(x, y, w, h).clip(self.bg.get_rect())
        s = self.bg.subsurface(r).copy()
        try:
            s = pygame.transform.grayscale(s)
        except Exception:
            pass
        s.fill(C.CLAIMED_TINT, special_flags=pygame.BLEND_RGB_MULT)
        s.fill((18, 8, 40), special_flags=pygame.BLEND_RGB_ADD)
        s = s.convert_alpha() if pygame.display.get_surface() is not None else s.convert_alpha()
        m = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.polygon(m, (255, 255, 255, 255), [(px - r.x, py - r.y) for px, py in self.poly(name, D)])
        s.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return s, r.x, r.y

    def patch(self, key, rect, side="both"):
        """görselin küçük bir alanını temizler: her satır, alanın solundaki ve sağındaki renkler
        arasında yumuşak geçişle doldurulur (yazının izi kalmaz). Bir kez hazırlanır."""
        ck = ("patch", key)
        s = self.cache.get(ck)
        if s is None:
            D = self.D
            x, y, w, h = [int(round(v * D)) for v in rect]
            bg = self.bg
            edge = pygame.Surface((2, h))
            for yy in range(h):
                rs = [bg.get_at((min(bg.get_width() - 1, x + w + i), y + yy))[:3] for i in range(3)]
                rc = tuple(sum(c[j] for c in rs) // 3 for j in range(3))
                if side == "right":
                    lc = rc
                else:
                    ls = [bg.get_at((max(0, x - 1 - i), y + yy))[:3] for i in range(3)]
                    lc = tuple(sum(c[j] for c in ls) // 3 for j in range(3))
                edge.set_at((0, yy), lc)
                edge.set_at((1, yy), rc)
            fill = pygame.transform.smoothscale(pygame.transform.scale(edge, (8, h)), (w, h))
            s = self.cache[ck] = (fill, x, y)
        return s

    # ---- canlı değerler ----
    def put_live(self, be, key, txt, face="b6", col=(246, 244, 252), anchor="c"):
        spec = C.LIVE[key]
        self._live_now.add(key)
        img, x, y = self.patch(key, spec["rect"], spec.get("side", "both"))
        be.draw(img, x, y)
        D = self.D
        cx, cy = spec["center"]
        _put_text(be, txt, cx * D, cy * D, face, spec["size"] * D, col, anchor=anchor,
                  max_w=spec.get("max_w", spec["rect"][2]) * D)

    def live(self, be, t):
        self._live_now = set()
        app = self.app
        L = G["L"]
        tr = G["lang"]() == "tr"
        if app.diff != C.IMAGE_DIFF or not tr:
            lab = L("ui.difficulty", G["LX"]("diff." + app.diff, G["DIFF_LABEL"][app.diff])).replace("  »", " »")
            self.put_live(be, "diff_label", lab, col=(236, 232, 255))
            self.put_live(be, "diff_desc", G["LX"]("diffd." + app.diff, G["DIFF_DESC"][app.diff]), face="b5",
                          col=(236, 234, 246))
        gems = app.save.get_gems()
        if gems != C.IMAGE_GEMS:
            self.put_live(be, "gems", G["fmt_num"](gems), col=(248, 246, 255), anchor="l")
        lab = self.login_label()
        if lab != C.IMAGE_LOGIN:
            self.put_live(be, "login", lab, anchor="l")
        sk = G["get_skin"](app.save.equipped_skin_id())
        pid = app.save.equipped_cosmetic_id("pet")
        if G["skin_name"](sk) != C.IMAGE_SKIN_NAME or pid != C.IMAGE_PET_ID or not tr:
            img, x, y = self.patch("char_art", C.LIVE["char_art"]["rect"])
            self._live_now.add("char_art")
            be.draw(img, x, y)
            self.character(be, t, sk, pid)
            self.put_live(be, "char_name", G["skin_name"](sk), face="b7", col=G["lighten"](sk["color"], 0.2))
        left = app.rewards.snow_left()
        if left != 3:
            self.put_live(be, "kart", L("snow.badge", left), anchor="l", col=(246, 248, 255) if left else (170, 170, 190))

    def character(self, be, t, sk, pid):
        """kuşanılmış skin + pet canlı önizlemesi (küçük bir yüzeye çizilip doku olarak basılır)"""
        app = self.app
        D = self.D
        rx, ry, rw, rh = C.LIVE["char_art"]["rect"]
        W, H = int(rw * D), int(rh * D)
        surf = self.cache.get("char_surf")
        if surf is None:
            surf = self.cache["char_surf"] = pygame.Surface((W, H), pygame.SRCALPHA)
        # 20 Hz yeterli: skin önizlemesi ağır olabilir
        if t - self.cache.get("char_t", -9) >= 0.05:
            self.cache["char_t"] = t
            surf.fill((0, 0, 0, 0))
            cx0, cy0 = C.LIVE["char_center"]
            cx, cy = (cx0 - rx) * D, (cy0 - ry + math.sin(t * 1.8) * 2.5) * D
            R = int(38 * D)
            fake = type("FP", (), {})()
            fake.radius = R
            fake.aim_dir = (math.sin(t * 0.6) * 0.30, 1.0)
            fake.cosmetics = app.save.equipped_cosmetics()
            fake.skin = sk
            locked = app.save.cosmetics_locked()
            if not locked:
                G["draw_cosmetic_cape"](surf, fake, cx, cy, t)
            G["draw_skin_preview"](surf, sk, cx, cy, t, r=R, weapon=False, aim=fake.aim_dir,
                                   hide_eyes=() if locked else G["eyes_hidden"](fake))
            if not locked:
                G["draw_cosmetic_eyewear"](surf, fake, cx, cy, t)
                G["draw_cosmetic_hat"](surf, fake, cx, cy, t)
            pt = G["pet_def"](pid) if pid else None
            if pt and G["CFG"].get("pet_show", True):
                G["draw_pet_def"](surf, pt, cx + 78 * D, cy + 10 * D, int(16 * D), t, face=-1, shadow=False)
            if hasattr(be, "forget"):
                be.forget(surf)          # içerik değişti: doku yeniden yüklensin
        cx0, cy0 = C.LIVE["char_center"]
        be.glow(cx0 * D, cy0 * D, 80 * D, G["scale_col"](sk["color"], 0.4), 0.8)
        be.draw(surf, rx * D, ry * D)

    def login_label(self):
        acc = self.app.account
        L = G["L"]
        if not acc.enabled:
            return C.IMAGE_LOGIN
        if acc.logged_in():
            return L("ui.pick_name") if acc.needs_username() else acc.display_name()
        if acc.booting:
            return L("ui.srv_waking") if getattr(acc, "boot_try", 0) else L("ui.connecting")
        if not acc.server_ok:
            return L("ui.acc_offline_chip")
        return L("ui.sign_in")

    def claimed_state(self):
        rw = self.app.rewards
        wh = self.app.wheel
        return {"gift": not rw.gift_ready(), "wheel": (not wh.ready()) and wh.left() <= 0}

    # ---- efektler ----
    def effects(self, be, t, dt, hov, fade):
        for name in C.BUTTON_ORDER:
            target = 1.0 if name == hov else 0.0
            a = self.hover.get(name, 0.0)
            a += (target - a) * min(1.0, dt * 12)
            self.hover[name] = a
            if a < 0.03:
                continue
            col = C.GLOW_COLORS.get(name, C.GLOW_DEFAULT)
            g = self.glows.get(name)
            if g is not None:
                gk = a * (0.35 if name == "play" else 1.0)
                be.draw(g[0], g[1], g[2], color=tuple(int(c * gk) for c in col), add=True)
            lf = self.lift_img(name)
            k = C.BUTTONS[name].get("lift", 1.0) * a
            if lf is not None and k > 0.03:
                v = int(64 * k)
                be.draw(lf[0], lf[1], lf[2], color=(v, v, v + 10), add=True)
        # OYNA: nabız gibi atan altın ışık + ara ara kayan parıltı + kıvılcımlar
        pulse = 0.5 + 0.5 * math.sin(t * 2.2)
        g = self.glows["play"]
        v = (0.17 + 0.14 * pulse) * fade
        be.draw(g[0], g[1], g[2], color=(int(255 * v), int(170 * v), int(40 * v)), add=True)
        ph = (t % 3.6) / 3.6
        if ph < 0.35:
            fr = self.sweep[min(len(self.sweep) - 1, int(ph / 0.35 * len(self.sweep)))]
            x, y, w, h = self.play_px
            be.draw(fr, x, y, add=True, color=(170, 170, 170))
        x, y, w, h = self.play_px
        D = self.D
        for i in range(5):
            k = max(0.0, math.sin(t * 1.7 + i * 1.3))
            if k > 0.2:
                be.glow(x + w * (0.12 + 0.19 * i), y + (6 if i % 2 else h - 6), 12 * D, (170, 120, 30), k * fade)

    # ---- açılış ekranı ----
    def splash(self, be, W, H):
        app = self.app
        t = app.splash_t
        D = self.D
        if "splash" not in self.cache:
            base = pygame.Surface((W, H))
            for yy in range(H):
                f = yy / float(H)
                base.fill((int(4 + 28 * f), int(10 + 14 * f), int(46 + 46 * f)), (0, yy, W, 1))
            lx, ly, lw, lh = [int(v * D) for v in C.SPLASH_LOGO]
            logo = self.bg.subsurface(pygame.Rect(lx, ly, lw, lh)).copy()
            m = FX.feather_mask(lw, lh, lw * 0.16, lh * 0.16)
            logo.blit(m, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
            self.cache["splash"] = (base, logo)
        base, logo = self.cache["splash"]
        a = 1.0
        if t > app.SPLASH_TIME - app.SPLASH_FADE:
            a = max(0.0, (app.SPLASH_TIME - t) / app.SPLASH_FADE)
        A = int(255 * a)
        be.draw(base, 0, 0, alpha=A)
        k_in = min(1.0, t / 0.6) * a
        cy = H * 0.40
        be.glow(W / 2, cy, 260 * D, (90, 50, 150), 0.9 * a)
        be.draw(logo, W / 2 - logo.get_width() / 2, cy - logo.get_height() / 2 - 40 * D,
                add=True, color=(int(255 * k_in),) * 3)
        _put_text(be, "EVOLVE ARENA", W / 2, cy + 120 * D, "b7", 64 * D, (246, 240, 255), alpha=int(255 * k_in))
        _put_text(be, G["L"]("ui.tagline") if "ui.tagline" in G["STRINGS"] else "HAYATTA KAL. VUR. EVRİL.",
                  W / 2, cy + 175 * D, "b6", 26 * D, (210, 190, 250), alpha=int(220 * k_in))
        bw = int(420 * D)
        frac = max(0.0, min(1.0, t / max(0.1, app.SPLASH_TIME - app.SPLASH_FADE)))
        bh = max(4, int(10 * D))
        bx, by = W // 2 - bw // 2, int(H - 170 * D)
        be.fill((bx, by, bw, bh), (40, 30, 64), A)
        if frac > 0.02:
            be.fill((bx, by, int(bw * frac), bh), (246, 196, 92), A)
            be.glow(bx + bw * frac, by + bh / 2, 22 * D, (170, 120, 30), a)
        _put_text(be, G["L"]("ui.tap_skip"), W / 2, H - 140 * D, "b5", 19 * D, (170, 158, 196), shadow=False, alpha=A)

    # ---- tıklama ----
    def act(self, name):
        app = self.app
        sfx = G["sfx"]
        rw = app.rewards
        a = C.BUTTONS[name]["action"]
        if a == "daily_gift":
            if rw.gift_ready():
                r = self.logical_rect(name)
                app._claim_gift(r.centerx, r.y)
            else:
                sfx("error", 0.4, 0.0)
            return
        sfx("click", 0.6, 0.0)
        if a == "play":
            app.open_map_select()
        elif a == "codex":
            app.goto(G["STATE_WEAPON_CODEX"])
        elif a == "scores":
            app.goto(G["STATE_LEADERBOARD"])
        elif a == "books":
            app.goto(G["STATE_BOOK_MARKET"])
        elif a == "ach":
            app.goto(G["STATE_ACHIEVEMENTS"])
        elif a == "world":
            app.goto(G["STATE_WORLD_LB"])
        elif a in ("skin", "char"):
            app.goto(G["STATE_SKIN_MARKET"])
        elif a == "mastery":
            app.goto(G["STATE_MASTERY"])
        elif a == "settings":
            app.goto(G["STATE_SETTINGS"])
        elif a == "friends":
            app.open_friends(G["STATE_MENU"])
        elif a == "login":
            acc = app.account
            if not acc.enabled:
                return
            if app.login_mode == "pick" and not acc.needs_username():
                app.login_mode = "in"
            app.login_focus = app._login_field_order()[0]
            acc.status = ""
            app.goto(G["STATE_LOGIN"])
        elif a == "store":
            app.store_tab = "free" if rw.anything_ready() else "gems"
            app.goto(G["STATE_GEM_STORE"])
        elif a == "wheel":
            app.store_tab = "free"
            app.goto(G["STATE_GEM_STORE"])
            app.wheel.show()
        elif a == "difficulty":
            app.cycle_diff()
        elif a == "snowball":
            app._snow_open()

    # ---- her kare ----
    def update(self, dt, mouse_pos, clicked):
        app = self.app
        if app.splash_t < app.SPLASH_TIME:
            app.splash_t += dt
            if clicked and app.splash_t > 0.2:
                app.splash_t = max(app.splash_t, app.SPLASH_TIME - app.SPLASH_FADE)
            clicked = False
        overlay_click = clicked
        if app.ad_play is not None:
            clicked = False
        if app.t - self.last_t > 0.3:           # menüye yeni girildi: giriş animasyonu baştan
            self.intro_t = 0.0
            self.hover = {}
        self.last_t = app.t
        got = None if getattr(app, "shadow", False) else _gpu_begin(app.display)
        if got is None:
            canvas = app.display.canvas
            be = self.cache.get("cpu_be")
            if be is None or be.target is not canvas:
                be = CPUBackend(canvas)
            W, H = canvas.get_size()
            self.prepare(W, H)
            self.cache["cpu_be"] = be
        else:
            be, W, H = got
            self.prepare(W, H)
        t = app.t
        splash_on = app.splash_t < app.SPLASH_TIME
        if not splash_on:
            self.intro_t += dt
        e = min(1.0, self.intro_t / C.INTRO_TIME)
        fade = 1.0 - (1.0 - e) ** 3
        hov = None if (splash_on or app.ad_play is not None) else self.hit(mouse_pos)
        if hov != self.was_hover:
            if hov is not None:
                G["sfx"]("hover", 0.4, 0.05)
            self.was_hover = hov
        # ---- çizim ----
        be.draw(self.bg, 0, 0)
        self.lights.draw(be, t, fade)
        if self.santa is not None:
            self.santa.update(dt)
            self.santa.draw(be, t, fade)
        if self.dragon is not None:
            self.dragon.update(dt)
            self.dragon.draw(be, t, fade)
            # ejderha butonların ARKASINDAN geçer (konduğu kayalığın yanındaki giriş /
            # ayarlar butonu üstüne binmesin): üst üste binen butonlar yeniden basılır
            bb = self.dragon.bbox()
            if bb is not None:
                for name in C.DRAGON_BEHIND:
                    cv = self.cache.get(("cover", name))
                    if cv is None:
                        cv = self.cache[("cover", name)] = self.cover(name)
                    img, x, y = cv
                    if bb.colliderect((x, y, img.get_width(), img.get_height())):
                        be.draw(img, x, y)
        self.snow.update_draw(be, t, dt, fade)
        if C.LIVE_VALUES:
            self.live(be, t)
        claimed = self.claimed_state()
        for n, on in claimed.items():
            if on:
                img, x, y = self.claimed[n]
                be.draw(img, x, y, alpha=C.CLAIMED_ALPHA)
        self.effects(be, t, dt, hov, fade)
        if e < 1.0:
            be.fill((0, 0, W, H), (6, 4, 16), int(255 * (1.0 - fade)))
        if splash_on:
            self.splash(be, W, H)
        # ---- tıklama ----
        if clicked and hov is not None and e > 0.3:
            self.act(hov)
        # ---- üst katman (oyunun kendi çizimleri, 1280x720) ----
        canvas = app.display.canvas
        if app.save.used_cheat_code() or app.save.is_board_banned():
            wr = pygame.Rect(0, 0, 560, 46)
            wr.center = (G["VIRTUAL_W"] / 2, 668)
            G["panel"](canvas, wr, bg=(44, 18, 22), edge=(92, 44, 48), alpha=238, radius=10, edge_w=2)
            banned = app.save.is_board_banned()
            G["draw_text"](canvas, G["L"]("ui.banned_title") if banned else G["L"]("ui.world_locked"),
                           (wr.x + 40, wr.y + 7), 13, G["RED"], bold=True, shadow=False)
            G["draw_text"](canvas, G["L"]("ui.ac_banned_sub") if banned else app.save.taint_text(),
                           (wr.x + 40, wr.y + 25), 10, (212, 158, 158), shadow=False)
        tip = None
        if hov == "settings":
            tip = G["L"]("ui.settings")
        elif hov == "friends":
            tip = G["L"]("fr.menu_btn")
        elif hov == "gift" and claimed["gift"]:
            tip = "%s  ·  %s" % (G["L"]("ui.daily_gift"), G["fmt_clock"](G["seconds_to_midnight"]()))
        if tip and not splash_on:
            r = self.logical_rect(hov)
            tw = G["text_width"](tip, 13, True) + 20
            tx = min(r.x, G["VIRTUAL_W"] - tw - 6)
            tr_ = pygame.Rect(tx, r.bottom + 6, tw, 28)
            G["panel"](canvas, tr_, bg=(28, 22, 36), alpha=240, radius=8, edge_w=1)
            G["draw_text"](canvas, tip, (tr_.x + 10, tr_.y + 6), 13, G["TEXT"], bold=True, shadow=False)
        app._draw_reward_fx(canvas, dt)
        app._draw_ad_overlay(canvas, dt, mouse_pos, overlay_click)


# ---------------------------------------------------------------------------
# App'e bağlanan yöntemler
# ---------------------------------------------------------------------------
def _menu_of(app):
    m = app.__dict__.get("_main_menu")
    if m is None:
        m = app.__dict__["_main_menu"] = MainMenu(app)
    return m


def _usable():
    return (not _DEAD[0] and G.get("VIRTUAL_W") == 1280 and not G.get("MOBILE")
            and any(os.path.exists(os.path.join(C.MENU_DIR, b[2])) for b in C.BACKGROUNDS))


def _fail(app, where):
    _log_error(where)
    _DEAD[0] = True
    d = app.display
    if getattr(d, "_mm_on", None):
        try:
            _gpu_end(d, present=False)
        except Exception:
            d._mm_on = None
            d.canvas = d.screen
            G["_GLOW_ON_ALPHA"] = False
    try:
        _ORIG["build"](app)
    except Exception:
        pass


def build_menu_buttons(self):
    """gerçek butonlar (eğitim ve arkadaş bildirimi bu dikdörtgenleri kullanır)"""
    if not _usable():
        return _ORIG["build"](self)
    try:
        m = _menu_of(self)
        Button = G["Button"]
        self.menu_buttons = []
        for key in ("play", "codex", "scores", "books", "ach", "world", "skin", "mastery"):
            b = Button(m.logical_rect(key), "", (lambda k=key: m.act(k)))
            b.mkey = key
            self.menu_buttons.append(b)
        self._corner_settings = m.logical_rect("settings")
        self._fr_menu_btn = m.logical_rect("friends")
    except Exception:
        _fail(self, "butonlar")


def update_menu(self, dt, mouse_pos, clicked):
    if not _usable():
        return _ORIG["update"](self, dt, mouse_pos, clicked)
    try:
        if getattr(self, "_mm_lang", None) != G["lang"]():
            self._mm_lang = G["lang"]()
            build_menu_buttons(self)
        _menu_of(self).update(dt, mouse_pos, clicked)
    except Exception:
        _fail(self, "çizim")


class _Live(dict):
    """oyunun global sözlüğünü canlı okur / yazar (ör. _GLOW_ON_ALPHA)"""

    def __init__(self, g):
        super().__init__()
        self._g = g

    def __getitem__(self, k):
        return self._g[k]

    def __contains__(self, k):
        return k in self._g

    def get(self, k, d=None):
        return self._g.get(k, d)

    def __setitem__(self, k, v):
        self._g[k] = v


def install(g):
    """EvolveArena.py'nin sonunda çağrılır: menüyü oyunun gerçek döngüsüne bağlar."""
    global G
    G = _Live(g)
    App, Display = g["App"], g["Display"]
    _ORIG["update"] = App.update_menu
    _ORIG["build"] = App.build_menu_buttons
    _ORIG["present"] = Display.present
    App.update_menu = update_menu
    App.build_menu_buttons = build_menu_buttons
    Display.present = _present
