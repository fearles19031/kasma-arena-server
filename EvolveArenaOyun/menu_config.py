"""EvolveArena ana menü ayarları.

Bütün koordinatlar 1920x1080 TASARIM uzayındadır (EvolveArena_1920x1080.png'nin
pikselleri). 2560x1440 görsel aynı yerleşimin büyüğüdür; kod koordinatları
otomatik olarak çözünürlüğe göre çarpar. Bir butonun yeri tutmazsa yalnız
buradaki sayıyı değiştirmen yeterli.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
MENU_DIR = os.path.join(HERE, "assets", "menu")
FONT_DIR = os.path.join(MENU_DIR, "fonts")
DRAGON_DIR = os.path.join(MENU_DIR, "dragon")

DESIGN_W, DESIGN_H = 1920, 1080

# (genişlik, yükseklik, dosya). Hedef genişliğe eşit ya da büyük olanların en küçüğü seçilir.
BACKGROUNDS = [
    (2560, 1440, "EvolveArena_2560x1440.png"),
    (1920, 1080, "EvolveArena_1920x1080.png"),
]

# ---- butonlar (görseldeki yerleri) ----
# shape: "hexa" (uçları sivri altıgen; cut = uç payı) ya da "chamfer" (köşesi kesik; cut = kesik)
# action: main_menu.py'deki işlem (oyunun mevcut işlevlerine bağlıdır)
# glow: fare üzerindeyken dış ışıma; lift: butonun kendi aydınlanma oranı (0..1)
BUTTONS = {
    "play":     dict(rect=(707, 463, 510, 118), shape="hexa", cut=58, action="play", lift=0.08),
    "codex":    dict(rect=(482, 628, 266, 74), shape="chamfer", cut=14, action="codex"),
    "scores":   dict(rect=(793, 628, 335, 74), shape="chamfer", cut=14, action="scores"),
    "books":    dict(rect=(1173, 628, 272, 74), shape="chamfer", cut=14, action="books"),
    "ach":      dict(rect=(482, 724, 266, 74), shape="chamfer", cut=14, action="ach"),
    "world":    dict(rect=(793, 724, 335, 74), shape="chamfer", cut=14, action="world"),
    "skin":     dict(rect=(1173, 724, 272, 74), shape="chamfer", cut=14, action="skin"),
    "mastery":  dict(rect=(755, 830, 410, 77), shape="chamfer", cut=14, action="mastery"),
    "settings": dict(rect=(36, 20, 74, 73), shape="chamfer", cut=12, action="settings"),
    "friends":  dict(rect=(140, 20, 75, 73), shape="chamfer", cut=12, action="friends"),
    "login":    dict(rect=(1688, 22, 200, 58), shape="chamfer", cut=12, action="login"),
    "diff":     dict(rect=(763, 325, 395, 47), shape="hexa", cut=24, action="difficulty"),
    "kart":     dict(rect=(267, 959, 213, 51), shape="chamfer", cut=12, action="snowball"),
    # panellerin içindekiler
    "char":     dict(rect=(52, 427, 275, 323), shape="chamfer", cut=20, action="char", glow=False, lift=0.0),
    "store":    dict(rect=(1606, 426, 266, 326), shape="chamfer", cut=20, action="store", glow=False, lift=0.0),
    "gift":     dict(rect=(1622, 597, 238, 68), shape="chamfer", cut=10, action="daily_gift"),
    "wheel":    dict(rect=(1622, 676, 238, 65), shape="chamfer", cut=10, action="wheel"),
}
# Çizim ve tıklama sırası (öndeki sonra). Paneller önce, içlerindeki satırlar sonra.
BUTTON_ORDER = ["char", "store", "gift", "wheel", "diff", "kart", "settings", "friends", "login",
                "codex", "scores", "books", "ach", "world", "skin", "mastery", "play"]

# Karın arkasından geçtiği, buton dışındaki parçalar (zorluk açıklaması şeridi)
SNOW_COVERS = {
    "desc": dict(rect=(522, 367, 864, 46), shape="hexa", cut=26),
}

GLOW_COLORS = {
    "play": (255, 170, 40), "mastery": (170, 90, 255), "gift": (255, 160, 60), "wheel": (255, 150, 80),
    "login": (80, 210, 240), "kart": (140, 190, 255),
}
GLOW_DEFAULT = (150, 100, 255)

# Günlük ödül alınmışsa / çark hakkı bitmişse butonun mor "alındı" görünümü
CLAIMED_TINT = (150, 110, 230)      # çarpım rengi (koyu mor)
CLAIMED_ALPHA = 235

# ---- görseldeki değişken bilgiler ----
# Görselde sabit yazan değerler (zorluk, elmas, karakter, giriş durumu) oyuncunun
# gerçek verisinden farklıysa yalnız o küçük alan temizlenip gerçek değer yazılır.
# False: görsel hiç değiştirilmeden gösterilir.
LIVE_VALUES = True

LIVE = {
    "diff_label": dict(rect=(852, 333, 220, 32), center=(961, 349), size=27),
    "diff_desc": dict(rect=(570, 377, 770, 28), center=(955, 391), size=21, max_w=800),
    "gems": dict(rect=(1737, 525, 62, 34), center=(1741, 542), size=33, max_w=96),
    "login": dict(rect=(1764, 34, 116, 36), center=(1772, 52), size=22, max_w=106),
    "char_art": dict(rect=(104, 468, 196, 122)),
    "char_name": dict(rect=(100, 594, 172, 30), center=(186, 609), size=25),
    "char_center": (176, 548),
    "kart": dict(rect=(330, 972, 138, 30), center=(337, 986), size=21),
}
# görseldeki karakter (bu skin + bu pet kuşanılıysa karakter alanına dokunulmaz)
IMAGE_SKIN_NAME = "Sakura Ninjası"
IMAGE_PET_ID = "pet_ghost"
IMAGE_GEMS = 240
IMAGE_LOGIN = "GİRİŞ YAP"
IMAGE_DIFF = "nightmare"

# ---- ejderha ----
DRAGON = dict(
    width=350,               # görünen genişlik (tasarım pikseli)
    frames=28,               # kanat çırpma karesi (bir kez hazırlanır)
    flap_period=1.25,        # bir kanat çırpışı (sn); uçarken daha hızlı
    breath_every=(3.0, 6.0), # beklerken ağızdan alev aralığı (sn)
    breath_time=1.6,
    drift=(10, 6),           # beklerken yavaş süzülme genliği (x, y)
)
# Rota: sağdan gelir, sağdaki uçan kayalığa KONAR (kanatlarını katlar), 10 sn bekler;
# kalkar, logonun üstünden süzülerek soldaki kaleye konar, 10 sn bekler; kalkıp soldan
# çıkar. 20 sn sonra bu kez soldan gelir (ters yönde). Noktalar ejderha kutusunun sol
# üst köşesidir (tasarım, 1920x1080); konma noktalarında ayaklar kayanın üstüne basar.
DRAGON_ROUTE = dict(
    spot_a=(1438, -20),      # sağdaki büyük uçan kayalık (çam ağacının önü)
    spot_b=(132, 86),        # soldaki kalenin surları
    off_right=(2010, -60),
    off_left=(-450, -60),
    cross_top=-70,           # iki konma yeri arası: logonun üst kısmından süzülerek geçer
    enter_time=7.0, land_time=1.2, hover=10.0, takeoff_time=1.0, cross_time=9.5, leave_time=6.5,
    away=20.0,               # kaybolduktan sonra yeniden gelme süresi (sn)
)
# ejderhanın önünde kalan (onun üstüne çizilen) butonlar
DRAGON_BEHIND = ("login", "settings", "friends")

# ---- Noel Baba ----
# Görseldeki kızak görselden ayrıldı (assets/menu/santa_*.png); soldan gelip ayın önünden
# geçer, sağdaki ağaçlığa doğru küçülerek uçar ve kaybolur.
SANTA = dict(
    size=(172, 57),          # tasarım boyu
    path=((-260, 150), (300, 30), (1240, -40), (1872, 222)),   # Bezier kontrol noktaları (sol üst köşe)
    fly_time=15.0, gap=9.0,  # uçuş süresi, iki geçiş arası (sn)
    start_u=0.33,            # menü açılınca ayın önünden başlasın
    shrink_from=0.55, end_scale=0.35,
    fade_from=0.62,          # buradan sonra yumuşak eğriyle (~5,5 sn) hissettirmeden kaybolur
    ho_at=0.64,              # giderken "HO HO HO" der (yazı + ses)
)

# ---- çizim ----
# Menü ekran kartında (SDL Renderer) çizilir. Ekran kartı hızlandırması yoksa
# (basma süresi GPU_SLOW_MS'den uzunsa) kendiliğinden yazılım yoluna geçilir.
GPU_AUTO_FALLBACK = True
GPU_SLOW_MS = 12.0

# ---- efektler ----
SNOW_FLAKES = 170            # 1920 genişliği için (çözünürlükle orantılı); en çok 260
SNOW_LAYERS = ((0.45, 18, 34, 1.0), (0.75, 34, 60, 1.8), (1.0, 60, 95, 2.8))  # (opaklık, min hız, maks hız, boyut)
INTRO_TIME = 0.9             # menü açılış animasyonu (sn)
SPLASH_LOGO = (834, 104, 254, 220)   # açılış ekranında kullanılan amblem (x, y, w, h)
