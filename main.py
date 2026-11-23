# -*- coding: utf-8 -*-
# ==============================================================
#  TARZI  v3.0  -  لعبة FPS بنمط البكسل لتطبيق Pydroid 3 (pygame)
# ==============================================================
#  المتطلبات : pygame  (Pydroid 3 > Pip > pygame)
#  الأفضل    : تدوير الجهاز أفقياً (Landscape)
#
#  الجديد في v3.0:
#   - واجهة كاملة بنمط البكسل (قائمة، أزرار، خطوط)  |  الاسم الجديد: TARZI
#   - دعم كامل للكيبورد (قوائم + لعب)  |  اختيار المرحلة بعد فتحها
#   - درع (ARMOR) جديد  |  خيار تشغيل/إيقاف الصوت  |  حماية من اللمس بعد النهاية
#
#  التحكم باللمس:
#    النصف الأيسر : عصا حركة  |  النصف الأيمن : اسحب للدوران
#    FIRE : نار (اضغط مطولاً)  |  SWAP : تبديل السلاح  |  II : إيقاف مؤقت
#
#  الكيبورد:
#    WASD / الأسهم : حركة (A,D جانبي - اليمين/اليسار دوران)   SHIFT : ركض
#    SPACE : نار   1-4 : اختيار سلاح   Q / E أو TAB : السلاح السابق / التالي
#    ESC أو P : إيقاف مؤقت   M : الصوت   في القوائم: الأسهم + ENTER
# ==============================================================

import pygame, math, random, sys, array, os, json, asyncio

try:
    pygame.mixer.pre_init(22050, -16, 1, 512)
except Exception:
    pass
pygame.init()

if sys.platform == 'emscripten':
    screen = pygame.display.set_mode((960, 540))
else:
    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
W, H = screen.get_size()
SU = min(W, H)
clock = pygame.time.Clock()
PX = max(3, int(SU / 190))   # حجم "البكسل" الكبير للواجهة
try:
    PBASE = pygame.font.Font(None, 20)
except Exception:
    PBASE = pygame.font.SysFont(None, 20)
try:
    PBASE.set_bold(True)
except Exception:
    pass
PBH = max(1, PBASE.get_height())


class PF(object):
    def __init__(self, frac):
        self.k = max(1, int(round(SU * frac / PBH)))


font = PF(0.055)
font_s = PF(0.04)
font_m = PF(0.075)
big = PF(0.16)
title_f = PF(0.26)

# ---------- جودة العرض: (الاسم, عدد أعمدة العرض) ----------
QUALS = [("LOW", 112), ("MEDIUM", 160), ("HIGH", 224)]

FOV_T = math.tan(math.radians(60) / 2)
PI2 = math.pi * 2
TS = 64
NSH = 12


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else v


def norm(a):
    return (a + math.pi) % PI2 - math.pi


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def fmt_time(s):
    s = int(s)
    return "%d:%02d" % (s // 60, s % 60)


# ==============================================================
#  الأصوات (تُولَّد برمجياً)
# ==============================================================
SND = {}
MUSIC = None


def make_sound(f0, f1, dur, vol=0.5, noise=0.0, decay=2.0):
    n = int(22050 * dur)
    buf = array.array('h')
    ph = 0.0
    for i in range(n):
        t = i / n
        f = f0 + (f1 - f0) * t
        ph += PI2 * f / 22050
        v = math.sin(ph) * (1 - noise) + random.uniform(-1, 1) * noise
        v *= (1 - t) ** decay * vol
        buf.append(int(clamp(v, -1, 1) * 32767))
    return pygame.mixer.Sound(buffer=buf.tobytes())


try:
    SND['pistol'] = make_sound(900, 120, 0.13, 0.5, 0.6, 2)
    SND['chain'] = make_sound(700, 160, 0.07, 0.4, 0.7, 2)
    SND['shotgun'] = make_sound(320, 50, 0.32, 0.8, 0.85, 1.6)
    SND['rocket'] = make_sound(300, 90, 0.28, 0.6, 0.7, 1.8)
    SND['boom'] = make_sound(140, 25, 0.7, 0.9, 0.7, 1.3)
    SND['hurt'] = make_sound(220, 70, 0.25, 0.55, 0.25, 1.5)
    SND['edie'] = make_sound(330, 50, 0.45, 0.5, 0.3, 1.4)
    SND['fire'] = make_sound(160, 420, 0.3, 0.35, 0.6, 2)
    SND['roar'] = make_sound(90, 40, 0.7, 0.7, 0.4, 1.2)
    SND['pick'] = make_sound(600, 1300, 0.15, 0.4, 0.0, 1)
    SND['click'] = make_sound(200, 150, 0.04, 0.3, 0.8, 1)
    SND['ehit'] = make_sound(180, 90, 0.08, 0.4, 0.5, 1)
    SND['menu'] = make_sound(500, 900, 0.09, 0.4, 0.0, 1)
except Exception:
    SND = {}


def play(name):
    if not G.get('sound', True):
        return
    s = SND.get(name)
    if s:
        try:
            s.play()
        except Exception:
            pass


def start_music():
    # موسيقى خلفية مظلمة تتكرر بسلاسة (ثانيتان)
    try:
        n = 44100
        buf = array.array('h')
        for i in range(n):
            t = i / 22050.0
            lfo = 0.6 + 0.4 * math.sin(PI2 * 0.5 * t)
            v = 0.30 * math.sin(PI2 * 55 * t) * lfo
            v += 0.16 * math.sin(PI2 * 82.5 * t)
            v += 0.12 * math.sin(PI2 * 110 * t + math.sin(PI2 * 0.5 * t) * 2)
            bt = t % 0.5
            v += 0.5 * math.sin(PI2 * (90 * bt - 90 * bt * bt)) * math.exp(-bt * 12)
            buf.append(int(clamp(v * 0.6, -1, 1) * 32767))
        snd = pygame.mixer.Sound(buffer=buf.tobytes())
        snd.set_volume(0.3)
        global MUSIC
        MUSIC = snd
        if G.get('sound', True):
            snd.play(loops=-1)
    except Exception:
        pass


def set_sound(on):
    G['sound'] = on
    try:
        if MUSIC:
            if on:
                MUSIC.play(loops=-1)
            else:
                MUSIC.stop()
    except Exception:
        pass


# ==============================================================
#  الأنسجة (Textures) - تُرسم برمجياً
# ==============================================================
def noisy(s, amt):
    for y in range(TS):
        for x in range(TS):
            r, g, b, _ = s.get_at((x, y))
            d = random.randint(-amt, amt)
            s.set_at((x, y), (clamp(r + d), clamp(g + d), clamp(b + d)))
    return s


def tex_brick():
    s = pygame.Surface((TS, TS))
    s.fill((58, 46, 42))
    for row in range(4):
        y = row * 16
        off = 16 if row % 2 else 0
        for bx in range(-1, 3):
            x = bx * 32 + off
            c = random.randint(-14, 14)
            pygame.draw.rect(s, (150 + c, 58 + c // 2, 42 + c // 3), (x + 1, y + 1, 30, 14))
            pygame.draw.line(s, (196 + c, 104, 72), (x + 1, y + 1), (x + 30, y + 1))
            pygame.draw.line(s, (98 + c, 34, 24), (x + 1, y + 14), (x + 30, y + 14))
    return noisy(s, 10)


def tex_stone():
    s = pygame.Surface((TS, TS))
    s.fill((60, 60, 66))
    for by in range(2):
        for bx in range(2):
            c = random.randint(-12, 12)
            pygame.draw.rect(s, (112 + c, 112 + c, 120 + c), (bx * 32 + 1, by * 32 + 1, 30, 30))
            pygame.draw.line(s, (150, 150, 158), (bx * 32 + 1, by * 32 + 1), (bx * 32 + 30, by * 32 + 1))
    for _ in range(5):
        x, y = random.randint(4, 60), random.randint(4, 60)
        for _ in range(8):
            nx, ny = x + random.randint(-4, 4), y + random.randint(0, 5)
            pygame.draw.line(s, (40, 40, 46), (x, y), (nx, ny))
            x, y = nx, ny
    return noisy(s, 14)


def tex_tech():
    s = pygame.Surface((TS, TS))
    s.fill((38, 48, 62))
    pygame.draw.rect(s, (72, 92, 114), (2, 2, 60, 28))
    pygame.draw.rect(s, (72, 92, 114), (2, 34, 60, 28))
    pygame.draw.rect(s, (110, 132, 156), (2, 2, 60, 28), 1)
    pygame.draw.rect(s, (110, 132, 156), (2, 34, 60, 28), 1)
    for (x, y) in ((5, 5), (58, 5), (5, 58), (58, 58), (5, 37), (58, 37)):
        pygame.draw.circle(s, (170, 180, 190), (x, y), 2)
    pygame.draw.rect(s, (8, 28, 20), (10, 8, 44, 18))
    for i in range(4):
        pygame.draw.line(s, (40, 230, 110), (13, 11 + i * 4), (13 + random.randint(10, 36), 11 + i * 4))
    cols = [(230, 40, 40), (240, 220, 40), (50, 220, 80), (60, 200, 240)]
    for i in range(8):
        pygame.draw.rect(s, cols[i % 4], (9 + i * 6, 42, 4, 8))
        pygame.draw.rect(s, (20, 20, 24), (9 + i * 6, 42, 4, 8), 1)
    return noisy(s, 8)


def tex_hell():
    s = pygame.Surface((TS, TS))
    s.fill((72, 16, 16))
    for _ in range(9):
        x = random.randint(0, 63)
        for y in range(0, 64, 3):
            x += random.randint(-2, 2)
            pygame.draw.line(s, (170, 50, 20) if random.random() < 0.5 else (40, 6, 6), (x, y), (x, y + 3))
    pygame.draw.ellipse(s, (210, 198, 172), (18, 8, 28, 30))
    pygame.draw.rect(s, (210, 198, 172), (24, 32, 16, 12))
    pygame.draw.circle(s, (20, 0, 0), (26, 22), 5)
    pygame.draw.circle(s, (20, 0, 0), (38, 22), 5)
    pygame.draw.circle(s, (255, 60, 0), (26, 22), 2)
    pygame.draw.circle(s, (255, 60, 0), (38, 22), 2)
    pygame.draw.polygon(s, (30, 10, 10), [(32, 27), (29, 33), (35, 33)])
    for i in range(5):
        pygame.draw.line(s, (50, 40, 30), (25 + i * 4, 36), (25 + i * 4, 43))
    pygame.draw.line(s, (50, 40, 30), (24, 38), (40, 38))
    for x in range(0, 64, 9):
        pygame.draw.line(s, (150, 0, 0), (x, 0), (x, random.randint(6, 16)), 2)
    return noisy(s, 12)


def tex_marble():
    s = pygame.Surface((TS, TS))
    s.fill((38, 92, 52))
    for _ in range(9):
        x, y = random.randint(0, 63), random.randint(0, 63)
        col = random.choice([(20, 60, 32), (80, 150, 96), (14, 40, 22)])
        for _ in range(10):
            nx, ny = x + random.randint(-7, 7), y + random.randint(-7, 7)
            pygame.draw.line(s, col, (x, y), (nx, ny))
            x, y = nx % 64, ny % 64
    pygame.draw.rect(s, (110, 190, 130), (0, 0, 64, 64), 1)
    pygame.draw.rect(s, (18, 44, 26), (1, 1, 62, 62), 1)
    return noisy(s, 12)


def tex_steel():
    s = pygame.Surface((TS, TS))
    s.fill((84, 90, 100))
    for (x, y) in ((0, 0), (32, 0), (0, 28), (32, 28)):
        pygame.draw.rect(s, (112, 118, 130), (x + 1, y + 1, 30, 26))
        pygame.draw.rect(s, (60, 64, 72), (x + 1, y + 1, 30, 26), 1)
        for (rx, ry) in ((x + 4, y + 4), (x + 27, y + 4), (x + 4, y + 23), (x + 27, y + 23)):
            pygame.draw.circle(s, (170, 176, 188), (rx, ry), 2)
    for i in range(-64, 64, 14):
        pygame.draw.polygon(s, (230, 190, 20), [(i, 56), (i + 7, 56), (i + 14, 64), (i + 7, 64)])
    pygame.draw.rect(s, (20, 20, 22), (0, 55, 64, 1))
    return noisy(s, 9)


def tex_lava():
    s = pygame.Surface((TS, TS))
    s.fill((46, 12, 8))
    for _ in range(14):
        x, y = random.randint(0, 63), random.randint(0, 63)
        for _ in range(7):
            nx, ny = x + random.randint(-8, 8), y + random.randint(-8, 8)
            pygame.draw.line(s, (255, 110, 20), (x, y), (nx, ny), 3)
            pygame.draw.line(s, (255, 220, 90), (x, y), (nx, ny), 1)
            x, y = nx % 64, ny % 64
    for _ in range(10):
        pygame.draw.circle(s, (20, 4, 2), (random.randint(0, 63), random.randint(0, 63)), random.randint(2, 6))
    return noisy(s, 14)


TEXCOLS = {}
WALLCOL = {1: (160, 70, 50), 2: (130, 130, 140), 3: (80, 110, 150), 4: (150, 30, 30),
           5: (60, 140, 80), 6: (140, 146, 160), 7: (230, 90, 20)}


def build_textures():
    makers = {1: tex_brick, 2: tex_stone, 3: tex_tech, 4: tex_hell, 5: tex_marble, 6: tex_steel, 7: tex_lava}
    for k, fn in makers.items():
        base = fn().convert()
        levels = []
        for lv in range(NSH):
            f = max(0.07, 1 - lv * 0.085)
            t = base.copy()
            v = int(255 * f)
            t.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
            levels.append([t.subsurface((x, 0, 1, TS)) for x in range(TS)])
        TEXCOLS[k] = levels


# ==============================================================
#  الرسوم (Sprites) - وحوش وأغراض ترسم برمجياً
# ==============================================================
def outline(S):
    try:
        pts = pygame.mask.from_surface(S).outline()
        if len(pts) > 2:
            pygame.draw.lines(S, (22, 8, 8), True, pts, 1)
    except Exception:
        pass
    return S


PAL = {
    'z': dict(body=(86, 108, 66), dark=(48, 64, 38), light=(128, 150, 98), eye=(255, 255, 255), wd=0.95, hr=8, head=(214, 170, 130)),
    'i': dict(body=(150, 88, 44), dark=(92, 52, 26), light=(196, 128, 72), eye=(255, 230, 40), wd=1.0, hr=9, horn=True),
    'r': dict(body=(226, 220, 200), dark=(118, 110, 94), light=(252, 250, 238), eye=(255, 50, 20), wd=0.9, hr=9, bones=True),
    'd': dict(body=(206, 104, 126), dark=(140, 58, 80), light=(238, 150, 166), eye=(255, 255, 110), wd=1.25, hr=11, horn=True),
    'b': dict(body=(70, 158, 80), dark=(30, 92, 42), light=(124, 206, 134), eye=(255, 90, 0), wd=1.5, hr=12, horn=True),
    'B': dict(body=(176, 60, 34), dark=(88, 28, 18), light=(230, 110, 70), eye=(255, 255, 60), wd=1.7, hr=13, horn=True, cyber=True),
}


def humanoid(kind, pose):
    S = pygame.Surface((64, 64), pygame.SRCALPHA)
    pl = PAL[kind]
    body, dark, light, eye, wd, hr = pl['body'], pl['dark'], pl['light'], pl['eye'], pl['wd'], pl['hr']
    headc = pl.get('head') or body
    step = {'walk0': (5, 0), 'walk1': (0, 5)}.get(pose, (0, 0))
    # الأرجل
    for i, sg in enumerate((-1, 1)):
        lift = step[i]
        w = int(8 * wd)
        x0 = int(32 + sg * 6 * wd - w / 2)
        pygame.draw.rect(S, dark, (x0, 42, w, 20 - lift))
        pygame.draw.rect(S, body, (x0 + 1, 42, w - 3, 18 - lift))
        pygame.draw.rect(S, (232, 226, 200), (x0 - 1, 60 - lift, w + 2, 3))
    # الجذع
    tw = int(13 * wd)
    pygame.draw.ellipse(S, dark, (32 - tw, 22, tw * 2, 26))
    pygame.draw.ellipse(S, body, (32 - tw + 2, 23, tw * 2 - 4, 23))
    pygame.draw.ellipse(S, light, (32 - tw // 2, 30, tw, 14))
    nrib = 4 if pl.get('bones') else 3
    for k in range(nrib):
        pygame.draw.line(S, dark, (32 - tw // 2, 30 + k * 4), (32 + tw // 2, 30 + k * 4), 2 if pl.get('bones') else 1)
    if pl.get('cyber'):
        pygame.draw.rect(S, (120, 126, 138), (32 - tw // 2, 25, tw, 9))
        pygame.draw.rect(S, (60, 64, 72), (32 - tw // 2, 25, tw, 9), 1)
        pygame.draw.circle(S, (255, 60, 40), (32, 29), 2)
    # الأذرع
    sh = int(tw - 1)
    ranged_one = kind in 'irz'
    if pose == 'attack':
        if kind == 'z':
            hands = [(32 - 14, 44), (32 + 16, 28)]
        elif ranged_one:
            hands = [(32 - 17, 44), (32 + 17, 10)]
        else:
            hands = [(32 - int(17 * wd), 20), (32 + int(17 * wd), 20)]
    elif pose == 'pain':
        hands = [(32 - int(18 * wd), 24), (32 + int(18 * wd), 24)]
    else:
        hands = [(32 - int(17 * wd), 47), (32 + int(17 * wd), 47)]
        if kind == 'z':
            hands = [(32 - 14, 44), (32 + 12, 40)]
    for sg, hnd in zip((-1, 1), hands):
        sp = (32 + sg * sh, 28)
        pygame.draw.line(S, dark, sp, hnd, 7)
        pygame.draw.line(S, body, sp, hnd, 4)
        if pl.get('cyber') and sg == 1:
            pygame.draw.rect(S, (110, 116, 128), (hnd[0] - 5, hnd[1] - 4, 11, 9))
            pygame.draw.rect(S, (30, 30, 36), (hnd[0] - 2, hnd[1] - 1, 8, 3))
        else:
            pygame.draw.circle(S, dark, hnd, 4)
            for c in (-2, 0, 2):
                pygame.draw.line(S, (240, 236, 210), (hnd[0] + c, hnd[1]), (hnd[0] + c, hnd[1] + 4))
    if kind == 'z':
        hx, hy2 = hands[1]
        pygame.draw.line(S, (24, 24, 28), (hx - 8, hy2 + 1), (hx + 10, hy2 - 1), 3)
        pygame.draw.line(S, (96, 64, 34), (hx - 8, hy2 + 1), (hx - 3, hy2 + 3), 3)
        if pose == 'attack':
            pygame.draw.circle(S, (255, 220, 60), (hx + 12, hy2 - 1), 3)
    elif pose == 'attack' and ranged_one:
        gc = (255, 120, 0) if kind != 'b' else (60, 255, 80)
        pygame.draw.circle(S, gc, hands[1], 6)
        pygame.draw.circle(S, (255, 240, 120), hands[1], 3)
    elif pose == 'attack' and kind == 'b':
        for h2 in hands:
            pygame.draw.circle(S, (60, 255, 80), h2, 5)
            pygame.draw.circle(S, (220, 255, 200), h2, 2)
    # الرأس
    hy = 14 if hr <= 9 else 15
    hw = hr
    if pl.get('horn'):
        pygame.draw.polygon(S, (230, 220, 190), [(32 - hw, hy - 4), (32 - hw - 5, hy - 15), (32 - hw + 5, hy - 7)])
        pygame.draw.polygon(S, (230, 220, 190), [(32 + hw, hy - 4), (32 + hw + 5, hy - 15), (32 + hw - 5, hy - 7)])
    pygame.draw.circle(S, dark, (32, hy), hr + 1)
    pygame.draw.circle(S, headc, (32, hy), hr)
    pygame.draw.circle(S, light if kind != 'z' else (236, 192, 150), (30, hy - 3), hr // 2)
    if kind == 'z':
        pygame.draw.ellipse(S, (70, 92, 54), (32 - hr - 1, hy - hr - 2, hr * 2 + 2, hr + 2))
        pygame.draw.rect(S, (40, 56, 30), (32 - hr - 1, hy - 2, hr * 2 + 2, 2))
    if pl.get('bones'):
        for sg in (-1, 1):
            pygame.draw.circle(S, (20, 10, 10), (32 + sg * 4, hy - 1), 3)
            pygame.draw.circle(S, eye, (32 + sg * 4, hy - 1), 1)
        for k in range(4):
            pygame.draw.line(S, (60, 56, 48), (29 + k * 2, hy + 5), (29 + k * 2, hy + 8))
    elif kind != 'z':
        for sg in (-1, 1):
            pygame.draw.circle(S, (200, 20, 0), (32 + sg * 4, hy - 1), 3)
            pygame.draw.circle(S, eye, (32 + sg * 4, hy - 1), 2)
    else:
        for sg in (-1, 1):
            pygame.draw.circle(S, (255, 255, 255), (32 + sg * 3, hy), 2)
            pygame.draw.circle(S, (20, 20, 20), (32 + sg * 3, hy), 1)
    if pose == 'attack' and kind != 'z':
        pygame.draw.rect(S, (60, 0, 0), (28, hy + 3, 9, 6))
        for k in range(4):
            pygame.draw.line(S, (255, 255, 240), (29 + k * 2, hy + 3), (29 + k * 2, hy + 5))
    elif kind != 'r':
        pygame.draw.line(S, dark, (28, hy + 5), (36, hy + 5), 2)
    return outline(S)


def caco(pose):
    S = pygame.Surface((64, 64), pygame.SRCALPHA)
    oy = -2 if pose == 'walk1' else 0
    body, dark = (206, 44, 44), (120, 16, 16)
    for sg in (-1, 1):
        pygame.draw.polygon(S, (230, 220, 190), [(32 + sg * 14, 12 + oy), (32 + sg * 22, 0 + oy), (32 + sg * 20, 14 + oy)])
    pygame.draw.ellipse(S, dark, (6, 8 + oy, 52, 50))
    pygame.draw.ellipse(S, body, (8, 9 + oy, 48, 46))
    pygame.draw.ellipse(S, (240, 90, 80), (16, 12 + oy, 22, 14))
    if pose == 'pain':
        pygame.draw.line(S, (60, 0, 0), (24, 26 + oy), (40, 26 + oy), 3)
    else:
        pygame.draw.circle(S, (250, 250, 240), (32, 26 + oy), 9)
        pygame.draw.circle(S, (40, 200, 60), (32, 26 + oy), 6)
        pygame.draw.circle(S, (0, 0, 0), (32, 26 + oy), 3)
    mh = 12 if pose == 'attack' else 6
    pygame.draw.ellipse(S, (50, 0, 0), (17, 40 + oy - mh // 2, 30, mh + 4))
    for k in range(5):
        x = 20 + k * 6
        pygame.draw.polygon(S, (255, 255, 240), [(x, 39 + oy - mh // 2 + 2), (x + 4, 39 + oy - mh // 2 + 2), (x + 2, 45 + oy - mh // 2)])
    for k in range(4):
        pygame.draw.polygon(S, (230, 220, 190), [(14 + k * 12, 54 + oy), (18 + k * 12, 54 + oy), (16 + k * 12, 62 + oy)])
    return outline(S)


def lost(pose):
    # جمجمة مشتعلة سريعة (LOST SOUL)
    S = pygame.Surface((64, 64), pygame.SRCALPHA)
    oy = -3 if pose == 'walk1' else 0
    for i in range(8):
        fx = 32 + int(math.cos(i * 0.85) * 15)
        fy = 20 + oy + int(math.sin(i * 1.7) * 5)
        tipx = fx + (i % 3 - 1) * 3
        pygame.draw.polygon(S, (255, 110, 10), [(fx - 6, fy + 9), (fx + 6, fy + 9), (tipx, fy - 12 - (i % 2) * 5)])
        pygame.draw.polygon(S, (255, 215, 70), [(fx - 3, fy + 9), (fx + 3, fy + 9), (tipx, fy - 3)])
    pygame.draw.circle(S, (120, 108, 92), (32, 33 + oy), 19)
    pygame.draw.circle(S, (230, 224, 204), (32, 33 + oy), 18)
    pygame.draw.circle(S, (252, 250, 238), (27, 27 + oy), 8)
    for sg in (-1, 1):
        pygame.draw.circle(S, (30, 6, 6), (32 + sg * 7, 31 + oy), 5)
        pygame.draw.circle(S, (255, 60, 0), (32 + sg * 7, 31 + oy), 2)
    pygame.draw.polygon(S, (40, 10, 10), [(32, 36 + oy), (29, 41 + oy), (35, 41 + oy)])
    mh = 11 if pose == 'attack' else 4
    pygame.draw.rect(S, (70, 0, 0), (20, 44 + oy, 24, mh))
    for k in range(6):
        pygame.draw.line(S, (255, 255, 240), (22 + k * 4, 44 + oy), (22 + k * 4, 47 + oy), 2)
    return outline(S)


def place(src, cx=32, by=63):
    S = pygame.Surface((64, 64), pygame.SRCALPHA)
    try:
        src = src.subsurface(src.get_bounding_rect()).copy()
    except Exception:
        pass
    r = src.get_rect()
    r.midbottom = (cx, by)
    S.blit(src, r)
    return S


def blood_pool(S, w=26):
    pygame.draw.ellipse(S, (110, 8, 8), (32 - w, 56, w * 2, 8))
    pygame.draw.ellipse(S, (160, 14, 14), (32 - w + 6, 57, w * 2 - 12, 5))


def death_frames(base):
    f0 = place(pygame.transform.rotate(base, 22), 32, 63)
    f1 = pygame.Surface((64, 64), pygame.SRCALPHA)
    blood_pool(f1, 18)
    f1.blit(place(pygame.transform.rotate(base, 62), 32, 62), (0, 0))
    f2 = pygame.Surface((64, 64), pygame.SRCALPHA)
    blood_pool(f2, 28)
    flat = pygame.transform.rotate(base, 90)
    try:
        flat = flat.subsurface(flat.get_bounding_rect()).copy()
        flat = pygame.transform.scale(flat, (min(60, flat.get_width()), max(8, int(flat.get_height() * 0.55))))
    except Exception:
        pass
    f2.blit(place(flat, 32, 61), (0, 0))
    return f0, f1, f2


def caco_death(base):
    f0 = place(pygame.transform.rotate(base, 15), 32, 62)
    f1 = pygame.Surface((64, 64), pygame.SRCALPHA)
    blood_pool(f1, 20)
    f1.blit(place(pygame.transform.scale(base, (64, 40)), 32, 60), (0, 0))
    f2 = pygame.Surface((64, 64), pygame.SRCALPHA)
    blood_pool(f2, 28)
    sq2 = pygame.transform.scale(base, (60, 16))
    sq2.fill((150, 140, 140), special_flags=pygame.BLEND_RGB_MULT)
    f2.blit(place(sq2, 32, 60), (0, 0))
    return f0, f1, f2


def tint(S, rgb):
    T = S.copy()
    T.fill(rgb, special_flags=pygame.BLEND_RGB_ADD)
    return T


def shaded(S, f):
    T = S.copy()
    v = int(255 * f)
    T.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
    return T


SHADES = [1.0, 0.8, 0.62, 0.46, 0.32]
FR = {}
ITEM_IMG = {}
SHADOW = None
PK = {}
GRAD = None


def build_grad():
    # تدرج ضوئي لإعطاء الوحوش حجماً: أفتح من الأعلى واليسار، أغمق من الأسفل واليمين
    global GRAD
    GRAD = pygame.Surface((64, 64))
    for y in range(64):
        for x in range(64):
            v = int(255 - y * 1.1 - x * 0.45 + 22)
            v = clamp(v, 120, 255)
            GRAD.set_at((x, y), (v, v, v))
    GRAD = GRAD.convert()


def lit(img):
    T = img.copy()
    T.blit(GRAD, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return T


def build_sprites():
    build_grad()
    for kind in ('z', 'i', 'r', 'd', 'b', 'B', 'c', 'l'):
        poses = {}
        if kind == 'c':
            poses['walk0'] = caco('walk0')
            poses['walk1'] = caco('walk1')
            poses['attack'] = caco('attack')
            poses['pain'] = tint(caco('pain'), (90, 50, 50))
            poses['die0'], poses['die1'], poses['die2'] = caco_death(poses['walk0'])
        elif kind == 'l':
            poses['walk0'] = lost('walk0')
            poses['walk1'] = lost('walk1')
            poses['attack'] = lost('attack')
            poses['pain'] = tint(lost('pain'), (90, 50, 50))
            poses['die0'], poses['die1'], poses['die2'] = caco_death(poses['walk0'])
        else:
            poses['walk0'] = humanoid(kind, 'walk0')
            poses['walk1'] = humanoid(kind, 'walk1')
            poses['attack'] = humanoid(kind, 'attack')
            poses['pain'] = tint(humanoid(kind, 'pain'), (90, 50, 50))
            poses['die0'], poses['die1'], poses['die2'] = death_frames(humanoid(kind, 'pain'))
        FR[kind] = {}
        for pn, img in poses.items():
            base = lit(img.convert_alpha())
            FR[kind][pn] = [shaded(base, f) for f in SHADES]


def glow(colors, size=32):
    S = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    for i, col in enumerate(colors):
        r = int(c * (1 - i / len(colors)))
        pygame.draw.circle(S, col, (c, c), max(2, r))
    return S.convert_alpha()


def build_misc():
    global SHADOW
    PK['fire'] = dict(speed=4.6, z=0.3, size=0.42, bsize=0.3, col=(255, 150, 30), imgs=[
        glow([(255, 90, 0, 70), (255, 150, 0, 140), (255, 210, 40, 220), (255, 250, 200, 255)]),
        glow([(255, 60, 0, 70), (255, 130, 0, 150), (255, 190, 20, 230), (255, 255, 160, 255)], 28)])
    PK['plasma'] = dict(speed=6.0, z=0.3, size=0.42, bsize=0.3, col=(80, 170, 255), imgs=[
        glow([(0, 80, 255, 70), (40, 140, 255, 150), (120, 210, 255, 230), (255, 255, 255, 255)]),
        glow([(0, 60, 255, 70), (20, 120, 255, 150), (100, 190, 255, 230), (230, 250, 255, 255)], 28)])
    PK['green'] = dict(speed=5.2, z=0.3, size=0.5, bsize=0.35, col=(80, 255, 90), imgs=[
        glow([(0, 200, 40, 70), (40, 240, 70, 150), (150, 255, 150, 230), (255, 255, 240, 255)]),
        glow([(0, 180, 30, 70), (30, 220, 60, 150), (130, 250, 130, 230), (240, 255, 230, 255)], 28)])
    PK['bullet'] = dict(speed=10.0, z=0.4, size=0.14, bsize=0.25, col=(255, 230, 90), imgs=[
        glow([(255, 200, 40, 120), (255, 250, 160, 255)], 16)] * 2)
    PK['boss'] = dict(speed=5.4, z=0.35, size=0.7, bsize=0.45, col=(255, 90, 40), imgs=[
        glow([(255, 40, 0, 70), (255, 100, 0, 140), (255, 180, 30, 220), (255, 255, 200, 255)], 40),
        glow([(255, 20, 0, 70), (255, 80, 0, 150), (255, 160, 20, 230), (255, 250, 180, 255)], 36)])
    PK['rocket'] = dict(speed=9.0, z=0.4, size=0.24, bsize=0.2, col=(255, 190, 70), imgs=[
        glow([(255, 120, 0, 90), (255, 190, 60, 200), (255, 255, 210, 255)], 24),
        glow([(255, 90, 0, 90), (255, 170, 40, 200), (255, 250, 190, 255)], 20)])
    h = pygame.Surface((32, 32), pygame.SRCALPHA)
    pygame.draw.rect(h, (235, 235, 235), (3, 8, 26, 20), border_radius=3)
    pygame.draw.rect(h, (120, 120, 120), (3, 8, 26, 20), 2, border_radius=3)
    pygame.draw.rect(h, (210, 20, 20), (13, 11, 6, 14))
    pygame.draw.rect(h, (210, 20, 20), (8, 16, 16, 5))
    ITEM_IMG['h'] = h.convert_alpha()
    a = pygame.Surface((32, 32), pygame.SRCALPHA)
    pygame.draw.rect(a, (90, 80, 40), (4, 14, 24, 14), border_radius=2)
    for i in range(5):
        pygame.draw.rect(a, (240, 200, 60), (6 + i * 4, 6, 3, 10))
        pygame.draw.rect(a, (170, 120, 40), (6 + i * 4, 6, 3, 3))
    ITEM_IMG['a'] = a.convert_alpha()
    s = pygame.Surface((32, 32), pygame.SRCALPHA)
    for i in range(3):
        x = 5 + i * 8
        pygame.draw.rect(s, (200, 30, 30), (x, 8, 6, 16))
        pygame.draw.rect(s, (230, 190, 60), (x, 22, 6, 6))
        pygame.draw.rect(s, (255, 90, 90), (x, 8, 2, 16))
    ITEM_IMG['s'] = s.convert_alpha()
    k = pygame.Surface((32, 32), pygame.SRCALPHA)
    pygame.draw.rect(k, (60, 70, 50), (3, 12, 26, 16), border_radius=2)
    pygame.draw.rect(k, (110, 125, 90), (3, 12, 26, 16), 2, border_radius=2)
    pygame.draw.polygon(k, (210, 40, 30), [(8, 12), (14, 2), (20, 12)])
    pygame.draw.polygon(k, (210, 40, 30), [(14, 12), (20, 2), (26, 12)])
    pygame.draw.rect(k, (240, 200, 60), (6, 18, 20, 4))
    ITEM_IMG['k'] = k.convert_alpha()
    v = pygame.Surface((32, 32), pygame.SRCALPHA)
    pygame.draw.polygon(v, (40, 90, 190), [(6, 6), (13, 4), (16, 7), (19, 4), (26, 6), (24, 24), (16, 29), (8, 24)])
    pygame.draw.polygon(v, (110, 170, 255), [(9, 8), (14, 7), (14, 24), (10, 22)])
    pygame.draw.polygon(v, (20, 40, 110), [(6, 6), (13, 4), (16, 7), (19, 4), (26, 6), (24, 24), (16, 29), (8, 24)], 2)
    ITEM_IMG['v'] = v.convert_alpha()
    SHADOW = pygame.Surface((32, 10), pygame.SRCALPHA)
    pygame.draw.ellipse(SHADOW, (0, 0, 0, 120), (0, 0, 32, 10))
    pygame.draw.ellipse(SHADOW, (0, 0, 0, 90), (4, 2, 24, 6))
    SHADOW = SHADOW.convert_alpha()


# ==============================================================
#  تعريف الوحوش والأسلحة
# ==============================================================
#  z جندي | i عفريت | r هيكل | d شيطان | c كاكو عائم | l روح ضائعة
#  b بارون الجحيم | B الزعيم السايبر
ET = {
    'z': dict(name='ZOMBIE', hp=2, speed=1.3, ranged=True, mdmg=5, mrange=0.9, cool=1.2, rad=0.27, z0=0.0, hgt=0.8, pd=5, proj='bullet', stop=4.5, pain=0.25, burst=1),
    'i': dict(name='IMP', hp=3, speed=1.4, ranged=True, mdmg=8, mrange=1.0, cool=1.8, rad=0.28, z0=0.0, hgt=0.8, pd=9, proj='fire', stop=3.0, pain=0.22, burst=1),
    'r': dict(name='REVENANT', hp=5, speed=2.0, ranged=True, mdmg=10, mrange=1.0, cool=1.3, rad=0.28, z0=0.0, hgt=0.85, pd=11, proj='fire', stop=3.5, pain=0.18, burst=1),
    'd': dict(name='DEMON', hp=8, speed=2.4, ranged=False, mdmg=15, mrange=1.0, cool=0.9, rad=0.34, z0=0.0, hgt=0.95, pd=0, proj=None, stop=0.85, pain=0.2, burst=1),
    'c': dict(name='CACODEMON', hp=7, speed=0.9, ranged=True, mdmg=10, mrange=1.2, cool=2.2, rad=0.36, z0=0.12, hgt=0.8, pd=14, proj='plasma', stop=3.5, pain=0.2, burst=1),
    'l': dict(name='LOST SOUL', hp=2, speed=3.5, ranged=False, mdmg=8, mrange=0.9, cool=0.7, rad=0.25, z0=0.2, hgt=0.6, pd=0, proj=None, stop=0.7, pain=0.1, burst=1),
    'b': dict(name='BARON OF HELL', hp=22, speed=1.5, ranged=True, mdmg=25, mrange=1.3, cool=1.6, rad=0.45, z0=0.0, hgt=1.15, pd=16, proj='green', stop=3.0, pain=0.08, burst=1),
    'B': dict(name='CYBER LORD', hp=60, speed=1.2, ranged=True, mdmg=35, mrange=1.5, cool=1.7, rad=0.6, z0=0.0, hgt=1.5, pd=13, proj='boss', stop=3.5, pain=0.0, burst=3),
}

WEAPONS = [
    dict(name="PISTOL", cd=0.32, dmg=1.0, pellets=1, spread=0.012, ammo='bul', snd='pistol'),
    dict(name="SHOTGUN", cd=0.95, dmg=1.0, pellets=7, spread=0.09, ammo='shl', snd='shotgun'),
    dict(name="CHAINGUN", cd=0.11, dmg=0.8, pellets=1, spread=0.04, ammo='bul', snd='chain'),
    dict(name="ROCKET", cd=0.95, dmg=0.0, pellets=0, spread=0.0, ammo='rkt', snd='rocket', rocket=True),
]

DIFFS = [("EASY", 0.7, 0.7), ("NORMAL", 1.0, 1.0), ("HARD", 1.4, 1.35)]

MONSTER_CH = 'zirdclbB'
ITEM_CH = 'haskv'


# ==============================================================
#  المراحل: 3 يدوية + 3 تُولَّد برمجياً
#  الجدران 1-7 | P لاعب | وحوش | h صحة | a رصاص | s خراطيش | k صواريخ
# ==============================================================
def gen_map(seed, size, texs, counts, items):
    rnd = random.Random(seed)
    for attempt in range(300):
        grid = [['#'] * size for _ in range(size)]
        rooms = []
        for _ in range(500):
            rw, rh = rnd.randint(4, 8), rnd.randint(4, 8)
            x, y = rnd.randint(1, size - rw - 2), rnd.randint(1, size - rh - 2)
            if any(x < r[0] + r[2] + 2 and x + rw + 2 > r[0] and y < r[1] + r[3] + 2 and y + rh + 2 > r[1] for r in rooms):
                continue
            rooms.append((x, y, rw, rh))
            if len(rooms) >= 9:
                break
        if len(rooms) < 6:
            continue
        rooms.sort(key=lambda r: (r[0] + r[2] // 2) + (r[1] + r[3] // 2))
        for (x, y, rw, rh) in rooms:
            for yy in range(y, y + rh):
                for xx in range(x, x + rw):
                    grid[yy][xx] = '.'
        cents = [(r[0] + r[2] // 2, r[1] + r[3] // 2) for r in rooms]

        def link(a, b):
            (x0, y0), (x1, y1) = a, b
            if rnd.random() < 0.5:
                for x in range(min(x0, x1), max(x0, x1) + 1):
                    grid[y0][x] = '.'
                for y in range(min(y0, y1), max(y0, y1) + 1):
                    grid[y][x1] = '.'
            else:
                for y in range(min(y0, y1), max(y0, y1) + 1):
                    grid[y][x0] = '.'
                for x in range(min(x0, x1), max(x0, x1) + 1):
                    grid[y1][x] = '.'

        for i in range(len(rooms) - 1):
            link(cents[i], cents[i + 1])
        link(cents[1], cents[-2])
        for i, (x, y, rw, rh) in enumerate(rooms):
            if i > 0 and rw >= 6 and rh >= 6:
                for (px_, py_) in ((x + 2, y + 2), (x + rw - 3, y + rh - 3)):
                    if (px_, py_) != cents[i] and rnd.random() < 0.8:
                        grid[py_][px_] = '#'
        out = []
        for yy in range(size):
            row = []
            for xx in range(size):
                if grid[yy][xx] == '#':
                    bi = min(range(len(cents)), key=lambda i: (cents[i][0] - xx) ** 2 + (cents[i][1] - yy) ** 2)
                    row.append(str(texs[bi % len(texs)]))
                else:
                    row.append('.')
            out.append(row)
        sx, sy = cents[0]
        out[sy][sx] = 'P'
        used = {(sx, sy)}
        opens = [(xx, yy) for yy in range(size) for xx in range(size) if out[yy][xx] == '.']
        far = [c for c in opens if math.hypot(c[0] - sx, c[1] - sy) >= 7]
        for ch, n in counts.items():
            for _ in range(n):
                if ch == 'B':
                    pool = [cents[-1]] + [c for c in far if math.hypot(c[0] - cents[-1][0], c[1] - cents[-1][1]) < 3]
                else:
                    pool = far
                pool = [c for c in pool if c not in used and out[c[1]][c[0]] == '.']
                if not pool:
                    continue
                c = pool[0] if ch == 'B' else rnd.choice(pool)
                used.add(c)
                out[c[1]][c[0]] = ch
        for ch, n in items.items():
            for _ in range(n):
                pool = [c for c in opens if c not in used and math.hypot(c[0] - sx, c[1] - sy) >= 2 and out[c[1]][c[0]] == '.']
                if pool:
                    c = rnd.choice(pool)
                    used.add(c)
                    out[c[1]][c[0]] = ch
        rows = [''.join(r) for r in out]
        seen = {(sx, sy)}
        q = [(sx, sy)]
        while q:
            cx_, cy_ = q.pop()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx_ + dx, cy_ + dy
                if 0 <= nx < size and 0 <= ny < size and (nx, ny) not in seen and rows[ny][nx] not in '1234567':
                    seen.add((nx, ny))
                    q.append((nx, ny))
        if all((xx, yy) in seen for yy in range(size) for xx in range(size) if rows[yy][xx] in MONSTER_CH + ITEM_CH):
            return rows
    raise RuntimeError("map generation failed")


LEVELS = [
    dict(name="TECH BASE", intro="ZOMBIES AND IMPS", ceil=((14, 18, 30), (40, 50, 70)), floor=((20, 20, 24), (78, 70, 64)), map=[
        "33333333333333333333",
        "3P.....3.........z.3",
        "3......3....1111...3",
        "3..h...3....1..1...3",
        "3......3....1..1...3",
        "3..i...............3",
        "3......333....11...3",
        "3..........z..1....3",
        "33333..........11113",
        "3...3..111.........3",
        "3...3..1.1....d....3",
        "3.a.3..1.1.........3",
        "3...3..111..55.55..3",
        "3...3...........s..3",
        "3...333333....5.5..3",
        "3.........i...5h5..3",
        "3..d...........5...3",
        "3......a....v......3",
        "3................c.3",
        "33333333333333333333",
    ]),
    dict(name="HELL KEEP", intro="NEW: REVENANTS AND LOST SOULS", ceil=((30, 6, 8), (80, 20, 20)), floor=((20, 8, 6), (70, 34, 24)), map=[
        "44444444444444444444",
        "4P...4.............4",
        "4....4..22222222...4",
        "4.z..4..2......2...4",
        "4....4..2..d...2.h.4",
        "4....4..2......2...4",
        "4.......22.22222...4",
        "4.........v........4",
        "4444...444444...z..4",
        "4......4....4......4",
        "4..a...4.c..4..44..4",
        "4......4....4..44..4",
        "4......44..44..l...4",
        "4..r...............4",
        "4..........d.......4",
        "4....22.22....h....4",
        "4....2...2.....s...4",
        "4..r.2.c.2......i..4",
        "4....22222....a....4",
        "44444444444444444444",
    ]),
    dict(name="MARBLE HALL", intro="NEW: BARONS OF HELL - ROCKET LAUNCHER FOUND", ceil=((8, 22, 14), (30, 66, 44)), floor=((12, 18, 14), (56, 70, 56)), map=[
        "55555555555555555555",
        "5P.................5",
        "5..44444....44444..5",
        "5..4...4....4...4..5",
        "5..4.i.4....4.d.4..5",
        "5..4...4....4...4..5",
        "5..44.44....44.44..5",
        "5..................5",
        "5.....b......c.....5",
        "5.....l......l.....5",
        "5..33.33....33.33..5",
        "5..3..i3....3d.3...5",
        "5..3...3....3...3..5",
        "5..3.a.3....3.h.3..5",
        "5..333.3....3.333..5",
        "5.........s..k.....5",
        "5.d...r........r.d.5",
        "5..h..........a...b5",
        "5........v.........5",
        "55555555555555555555",
    ]),
    dict(name="THE LABS", intro="NO MORE MERCY - EVERYTHING AT ONCE", ceil=((8, 14, 24), (30, 50, 80)), floor=((16, 18, 22), (70, 78, 90)), gen=dict(
        seed=11, size=26, texs=[6, 3, 2, 6], counts=dict(z=4, i=4, r=4, c=3, d=3, b=2, l=3), items=dict(h=4, a=4, s=3, k=2, v=2))),
    dict(name="LAVA PITS", intro="THE HEAT IS ON - BARONS EVERYWHERE", ceil=((36, 8, 2), (110, 34, 8)), floor=((26, 10, 4), (96, 46, 22)), gen=dict(
        seed=23, size=28, texs=[7, 4, 1, 7], counts=dict(z=3, i=4, r=5, c=4, d=4, b=4, l=4), items=dict(h=5, a=4, s=4, k=3, v=2))),
    dict(name="FINAL ABYSS", intro="BOSS: THE CYBER LORD AWAITS", ceil=((20, 0, 12), (70, 10, 40)), floor=((10, 6, 8), (60, 32, 40)), gen=dict(
        seed=37, size=30, texs=[4, 7, 2, 4, 6], counts=dict(z=3, i=3, r=5, c=4, d=4, b=4, l=4, B=1), items=dict(h=6, a=5, s=5, k=4, v=3))),
]


# ==============================================================
#  الحالة العامة + الحفظ
# ==============================================================
G = dict(state='menu', kills=0, total=0, level=0, t=0.0, banner=0.0, diff=1, qual=1, hpm=1.0, dmgm=1.0,
         spawn=(1.5, 1.5), fl=0, fl_t=0.0, lt=0.0, rt=0.0, clear_t=0.0, best={}, new_best=False, quit=False,
         menu_t=0.0, intro='', start=0, unlocked=0, sound=True, sel=0, psel=0, end_at=-9.0)
GRID = []
MW = MH = 0
E = []
ITEMS = []
PROJ = []
PART = []
PL = []
VPS = []
MENU_VP = None
fingers = {}
touch_seen = False
EMBERS = [[random.random(), random.random(), random.uniform(0.05, 0.2), random.randint(1, 3)] for _ in range(50)]

try:
    SAVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tarzi_save.json')
except Exception:
    SAVE_PATH = 'tarzi_save.json'


def load_save():
    try:
        with open(SAVE_PATH, 'r') as f:
            d = json.load(f)
        G['diff'] = int(clamp(d.get('diff', 1), 0, len(DIFFS) - 1))
        G['qual'] = int(clamp(d.get('qual', 1), 0, len(QUALS) - 1))
        G['best'] = dict(d.get('best', {}))
        G['unlocked'] = int(clamp(d.get('unlocked', 0), 0, len(LEVELS) - 1))
        G['sound'] = bool(d.get('sound', True))
        G['start'] = G['unlocked']
    except Exception:
        pass


def save_game():
    try:
        with open(SAVE_PATH, 'w') as f:
            json.dump(dict(diff=G['diff'], qual=G['qual'], best=G['best'], unlocked=G['unlocked'], sound=G['sound']), f)
    except Exception:
        pass


def new_player():
    return dict(idx=0, x=1.5, y=1.5, a=0.0, hp=100, arm=0, alive=True, bul=60, shl=10, rkt=0, w=0, cd=0.0, ft=9.0,
                kills=0, hurt=0.0, bonus=0.0, muzzle=0.0, angry=0.0, bob=0.0, spin=0.0, shake=0.0,
                hdir=0.0, hdt=0.0, has=[True, True, False, False])


# ==============================================================
#  نافذة العرض (Viewport)
# ==============================================================
class VP(object):
    pass


_vig_cache = {}


def get_vig(vw, vh):
    key = (vw, vh)
    if key in _vig_cache:
        return _vig_cache[key]
    v = pygame.Surface((vw, vh))
    for y in range(vh):
        for x in range(vw):
            dx = (x - vw / 2) / (vw / 2)
            dy = (y - vh / 2) / (vh / 2)
            d = min(1.0, math.sqrt(dx * dx * 0.6 + dy * dy * 0.9))
            c = int(255 * (1 - 0.55 * d ** 2.2))
            v.set_at((x, y), (c, c, c))
    v = v.convert()
    _vig_cache[key] = v
    return v


def make_vp(rect, vw):
    vp = VP()
    vp.rect = rect
    x0, y0, w, h = rect
    vp.vw = vw
    vp.vh = max(48, min(300, int(vw * h / w)))
    vp.half = vp.vh // 2
    vp.hz = vp.half
    vp.surf = pygame.Surface((vp.vw, vp.vh)).convert()
    vp.zbuf = [0.0] * vp.vw
    vp.camx = [2.0 * c / vp.vw - 1.0 for c in range(vp.vw)]
    vp.bg = None
    vp.vig = get_vig(vp.vw, vp.vh)
    vp.mini = None
    vp.mcs = 3
    vp.dest_ok = True
    try:
        vp.dest = screen.subsurface(rect)
    except Exception:
        vp.dest = None
        vp.dest_ok = False
    return vp


def quality_width():
    return QUALS[G['qual']][1]


def build_bg(vp, lv):
    bh = vp.vh + 12
    hrz = vp.half + 6
    vp.bg = pygame.Surface((vp.vw, bh)).convert()
    for y in range(hrz):
        t = 1 - y / max(1, hrz)
        vp.bg.fill(lerp(lv['ceil'][0], lv['ceil'][1], t * t), (0, y, vp.vw, 1))
    for y in range(hrz, bh):
        t = (y - hrz) / max(1, bh - hrz)
        c = lerp(lv['floor'][0], lv['floor'][1], t)
        if (y // 3) % 2 == 0:
            c = tuple(max(0, v - 5) for v in c)
        vp.bg.fill(c, (0, y, vp.vw, 1))


def build_mini(vp):
    x0, y0, w, h = vp.rect
    u = min(w, h)
    vp.mcs = max(2, int(u * 0.24 / max(MW, MH)))
    cs = vp.mcs
    m = pygame.Surface((MW * cs, MH * cs))
    m.fill((10, 10, 14))
    for y in range(MH):
        for x in range(MW):
            if GRID[y][x]:
                pygame.draw.rect(m, WALLCOL[GRID[y][x]], (x * cs, y * cs, cs, cs))
    m.set_alpha(190)
    vp.mini = m


def apply_quality():
    global VPS, MENU_VP
    lv = LEVELS[G['level']]
    MENU_VP = make_vp((0, 0, W, H), quality_width())
    if G['state'] == 'menu':
        VPS = [MENU_VP]
    else:
        VPS = [make_vp((0, 0, W, H), quality_width())]
    for vp in VPS:
        build_bg(vp, lv)
        build_mini(vp)


# ==============================================================
#  تحميل المرحلة
# ==============================================================
def level_rows(n):
    lv = LEVELS[n]
    if 'map' not in lv:
        g = lv['gen']
        lv['map'] = gen_map(g['seed'], g['size'], g['texs'], g['counts'], g['items'])
    return lv['map']


def solid(x, y):
    xi, yi = int(x), int(y)
    if x < 0 or y < 0 or xi >= MW or yi >= MH:
        return True
    return GRID[yi][xi] != 0


def free(x, y, r=0.22):
    return not (solid(x - r, y - r) or solid(x + r, y - r) or solid(x - r, y + r) or solid(x + r, y + r))


def los(x0, y0, x1, y1):
    d = math.hypot(x1 - x0, y1 - y0)
    n = int(d / 0.12) + 1
    for i in range(1, n):
        t = i / n
        if solid(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t):
            return False
    return True


def load_level(n, vps=None):
    global GRID, MW, MH
    lv = LEVELS[n]
    rows = level_rows(n)
    MH = len(rows)
    MW = len(rows[0])
    GRID = [[0] * MW for _ in range(MH)]
    E.clear()
    ITEMS.clear()
    PROJ.clear()
    PART.clear()
    fingers.clear()
    diff = DIFFS[G['diff']]
    G['hpm'] = (1 + 0.2 * n) * diff[1]
    G['dmgm'] = (1 + 0.08 * n) * diff[2]
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            cx, cy = x + 0.5, y + 0.5
            if ch in '1234567':
                GRID[y][x] = int(ch)
            elif ch == 'P':
                G['spawn'] = (cx, cy)
            elif ch in ET:
                T = ET[ch]
                E.append(dict(k=ch, x=cx, y=cy, hp=max(1.0, T['hp'] * G['hpm']), state='idle', t=0.0,
                              anim=random.random() * 3, pain=0.0, atk=0.0, cool=random.uniform(0.5, 1.5),
                              vis=False, vt=random.random() * 0.2))
            elif ch in ITEM_CH:
                ITEMS.append(dict(k=ch, x=cx, y=cy))
    G['total'] = len(E)
    G['kills'] = 0
    G['level'] = n
    G['banner'] = 3.0
    G['lt'] = 0.0
    G['intro'] = lv['name'] + "  -  " + lv['intro']
    for vp in (vps if vps is not None else VPS):
        build_bg(vp, lv)
        build_mini(vp)
    place_players()


def place_players():
    sx, sy = G['spawn']
    best, bd = 0.0, -1
    for k in range(8):
        a = k * math.pi / 4
        d = 0.0
        while d < 12 and not solid(sx + math.cos(a) * d, sy + math.sin(a) * d):
            d += 0.25
        if d > bd:
            bd, best = d, a
    for p in PL:
        p['x'], p['y'], p['a'] = sx, sy, best
        p['cd'] = 0.0
        p['ft'] = 9.0
        p['has'][2] = G['level'] >= 1
        if p['hp'] <= 0 or not p['alive']:
            p['alive'] = True
            p['hp'] = 50


def start_game(n=0):
    global PL, VPS
    PL = [new_player()]
    VPS = [make_vp((0, 0, W, H), quality_width())]
    G['state'] = 'play'
    G['rt'] = 0.0
    G['new_best'] = False
    load_level(n)
    p = PL[0]
    if n >= 1:
        p['bul'] = 100
        p['shl'] = 16
    if n >= 2:
        p['has'][3] = True
        p['rkt'] = 5


def go_menu():
    global PL, VPS, MENU_VP
    PL = []
    MENU_VP = MENU_VP or make_vp((0, 0, W, H), quality_width())
    VPS = [MENU_VP]
    G['state'] = 'menu'
    G['menu_t'] = 0.0
    load_level(0, [MENU_VP])
    fingers.clear()


# ==============================================================
#  المؤثرات (جزيئات)
# ==============================================================
def burst(x, y, z, n, color, spd=1.5, life=0.6):
    for _ in range(n):
        a = random.uniform(0, PI2)
        s = random.uniform(0.3, spd)
        PART.append([x, y, z, math.cos(a) * s, math.sin(a) * s, random.uniform(0.5, 2.2), life * random.uniform(0.6, 1), color])


def update_particles(dt):
    for p in PART:
        p[0] += p[3] * dt
        p[1] += p[4] * dt
        p[2] += p[5] * dt
        p[5] -= 5.0 * dt
        p[6] -= dt
        if p[2] < 0:
            p[2] = 0
            p[3] *= 0.3
            p[4] *= 0.3
            p[5] = 0
    PART[:] = [p for p in PART if p[6] > 0]
    if len(PART) > 400:
        del PART[:len(PART) - 400]


# ==============================================================
#  اللاعب والأسلحة
# ==============================================================
def hurt_player(p, dmg, src=None):
    if G['state'] != 'play' or not p['alive']:
        return
    if p['arm'] > 0:
        ab = min(p['arm'], dmg * 0.5)
        p['arm'] -= ab
        dmg -= ab
    p['hp'] -= dmg
    p['hurt'] = 0.35
    p['shake'] = max(p['shake'], min(0.6, 0.2 + dmg / 60.0))
    if src is not None:
        p['hdir'] = math.atan2(src[1] - p['y'], src[0] - p['x'])
        p['hdt'] = 1.0
    play('hurt')
    if p['hp'] <= 0:
        p['hp'] = 0
        p['alive'] = False
        burst(p['x'], p['y'], 0.3, 10, (150, 10, 10), 1.5, 0.7)
        if not any(q['alive'] for q in PL):
            G['state'] = 'over'
            G['end_at'] = G['t']


def kill_enemy(e, p):
    e['state'] = 'dead'
    e['t'] = 0.0
    G['kills'] += 1
    if p:
        p['kills'] += 1
    T = ET[e['k']]
    play('roar' if e['k'] in 'bB' else 'edie')
    burst(e['x'], e['y'], 0.4, 14 + int(T['hgt'] * 8), (170, 10, 10), 2.0, 0.8)
    r = random.random()
    big_e = e['k'] in 'bB'
    if big_e:
        for k in ('h', 's', 'a'):
            ITEMS.append(dict(k=k, x=e['x'] + random.uniform(-0.4, 0.4), y=e['y'] + random.uniform(-0.4, 0.4)))
        if random.random() < 0.5:
            ITEMS.append(dict(k='k', x=e['x'] + random.uniform(-0.4, 0.4), y=e['y'] + random.uniform(-0.4, 0.4)))
    elif r < 0.28:
        ITEMS.append(dict(k='a', x=e['x'], y=e['y']))
    elif r < 0.42:
        ITEMS.append(dict(k='h', x=e['x'], y=e['y']))
    elif r < 0.52:
        ITEMS.append(dict(k='s', x=e['x'], y=e['y']))
    elif r < 0.56 and G['level'] >= 2:
        ITEMS.append(dict(k='k', x=e['x'], y=e['y']))
    elif r < 0.62:
        ITEMS.append(dict(k='v', x=e['x'], y=e['y']))


def damage_enemy(e, dmg, p):
    T = ET[e['k']]
    e['hp'] -= dmg
    if T['pain'] > 0:
        e['pain'] = T['pain']
        e['atk'] = 0.0
    if e['state'] == 'idle':
        e['state'] = 'chase'
    burst(e['x'], e['y'], 0.45, 5, (190, 20, 20), 1.6, 0.5)
    if e['hp'] <= 0 and e['state'] != 'dead':
        kill_enemy(e, p)


def hitscan(p, w):
    ang = p['a'] + random.uniform(-w['spread'], w['spread'])
    best, bd = None, 1e9
    for e in E:
        if e['state'] == 'dead':
            continue
        T = ET[e['k']]
        dx, dy = e['x'] - p['x'], e['y'] - p['y']
        d = math.hypot(dx, dy)
        if d < 0.05:
            continue
        da = norm(math.atan2(dy, dx) - ang)
        # مساعدة بسيطة على التصويب
        if abs(da) < math.atan2(T['rad'] * 1.3, d) and d < bd and los(p['x'], p['y'], e['x'], e['y']):
            best, bd = e, d
    cx, cy = math.cos(ang), math.sin(ang)
    dist = 0.0
    lim = bd if best else 30.0
    while dist < lim:
        dist += 0.1
        if solid(p['x'] + cx * dist, p['y'] + cy * dist):
            burst(p['x'] + cx * (dist - 0.1), p['y'] + cy * (dist - 0.1), random.uniform(0.3, 0.6), 4, (255, 210, 90), 0.8, 0.3)
            break
    if best:
        play('ehit')
        damage_enemy(best, w['dmg'], p)


def explode(x, y, owner):
    R = 2.4
    play('boom')
    burst(x, y, 0.4, 34, (255, 150, 30), 3.2, 0.7)
    burst(x, y, 0.4, 16, (255, 240, 150), 2.0, 0.4)
    burst(x, y, 0.3, 12, (60, 50, 50), 1.6, 0.9)
    for e in E:
        if e['state'] == 'dead':
            continue
        d = math.hypot(e['x'] - x, e['y'] - y)
        if d < R + ET[e['k']]['rad']:
            damage_enemy(e, 9.0 * (1 - min(1.0, d / (R + 0.3))) + 1.5, owner)
    if owner and owner['alive']:
        d = math.hypot(owner['x'] - x, owner['y'] - y)
        if d < 1.7:
            hurt_player(owner, 28 * (1 - d / 1.7) + 3, (x, y))
        owner['shake'] = max(owner['shake'], 0.6 if d < 5 else 0.3)


def fire_weapon(p):
    w = WEAPONS[p['w']]
    if p[w['ammo']] <= 0:
        play('click')
        p['cd'] = 0.3
        swap_weapon(p)
        return
    p[w['ammo']] -= 1
    p['cd'] = w['cd']
    p['ft'] = 0.0
    p['muzzle'] = 0.09
    p['angry'] = 0.6
    play(w['snd'])
    if w.get('rocket'):
        ca, sa = math.cos(p['a']), math.sin(p['a'])
        K = PK['rocket']
        PROJ.append(dict(x=p['x'] + ca * 0.4, y=p['y'] + sa * 0.4, vx=ca * K['speed'], vy=sa * K['speed'],
                         k='rocket', dmg=0, life=4.0, a=0.0, own=p))
        p['shake'] = max(p['shake'], 0.3)
    else:
        for _ in range(w['pellets']):
            hitscan(p, w)
        if w['pellets'] >= 7:
            p['shake'] = max(p['shake'], 0.28)
    for e in E:
        if e['state'] == 'idle' and math.hypot(e['x'] - p['x'], e['y'] - p['y']) < 12:
            e['state'] = 'chase'


def swap_weapon(p):
    n = len(WEAPONS)
    for k in range(1, n + 1):
        nw = (p['w'] + k) % n
        if p['has'][nw] and p[WEAPONS[nw]['ammo']] > 0:
            p['w'] = nw
            p['ft'] = 9.0
            return


def update_items(p):
    for it in ITEMS[:]:
        if math.hypot(it['x'] - p['x'], it['y'] - p['y']) < 0.55:
            k = it['k']
            if k == 'h':
                if p['hp'] >= 100:
                    continue
                p['hp'] = min(100, p['hp'] + 25)
            elif k == 'a':
                p['bul'] += 20
            elif k == 's':
                p['shl'] += 5
            elif k == 'v':
                if p['arm'] >= 100:
                    continue
                p['arm'] = min(100, p['arm'] + 50)
            else:
                first = not p['has'][3]
                p['has'][3] = True
                p['rkt'] += 3
                if first:
                    p['w'] = 3
                    p['ft'] = 9.0
            p['bonus'] = 0.3
            play('pick')
            ITEMS.remove(it)


# ==============================================================
#  الأعداء والمقذوفات
# ==============================================================
def spawn_proj(e, T, target, off=0.0):
    dx, dy = target['x'] - e['x'], target['y'] - e['y']
    ang = math.atan2(dy, dx) + off
    K = PK[T['proj']]
    PROJ.append(dict(x=e['x'] + math.cos(ang) * 0.3, y=e['y'] + math.sin(ang) * 0.3,
                     vx=math.cos(ang) * K['speed'], vy=math.sin(ang) * K['speed'], k=T['proj'],
                     dmg=T['pd'] * G['dmgm'], life=5.0, a=0.0))


def update_enemies(dt):
    alive_pl = [p for p in PL if p['alive']]
    for e in E:
        if e['state'] == 'dead':
            e['t'] += dt
    if not alive_pl:
        return
    for e in E:
        if e['state'] == 'dead':
            continue
        T = ET[e['k']]
        e['anim'] += dt
        e['cool'] = max(0.0, e['cool'] - dt)
        tp = min(alive_pl, key=lambda p: (p['x'] - e['x']) ** 2 + (p['y'] - e['y']) ** 2)
        dx, dy = tp['x'] - e['x'], tp['y'] - e['y']
        d = math.hypot(dx, dy) + 1e-6
        if e['pain'] > 0:
            e['pain'] -= dt
            continue
        e['vt'] -= dt
        if e['vt'] <= 0:
            e['vt'] = 0.2
            e['vis'] = d < 14 and los(e['x'], e['y'], tp['x'], tp['y'])
        vis = e['vis']
        if e['state'] == 'idle':
            if d < 11 and vis:
                e['state'] = 'chase'
            continue
        if e['atk'] > 0:
            e['atk'] -= dt
            if e['atk'] <= 0:
                e['cool'] = T['cool']
                if T['ranged'] and d > T['mrange'] + 0.3:
                    n = T['burst']
                    for k in range(n):
                        spawn_proj(e, T, tp, (k - (n - 1) / 2.0) * 0.2)
                    play('roar' if e['k'] == 'B' else 'fire')
                elif d < T['mrange'] + 0.5:
                    hurt_player(tp, T['mdmg'] * G['dmgm'], (e['x'], e['y']))
            continue
        if e['cool'] <= 0 and vis:
            if d <= T['mrange']:
                e['atk'] = 0.35
                continue
            if T['ranged'] and d < 11:
                e['atk'] = 0.7 if e['k'] == 'B' else 0.5
                continue
        if d > T['stop']:
            sp = T['speed'] * dt
            mvx, mvy = dx / d * sp, dy / d * sp
            if free(e['x'] + mvx, e['y'], T['rad']):
                e['x'] += mvx
            if free(e['x'], e['y'] + mvy, T['rad']):
                e['y'] += mvy
    alive = [e for e in E if e['state'] != 'dead']
    for i in range(len(alive)):
        for j in range(i + 1, len(alive)):
            a, b = alive[i], alive[j]
            dx, dy = b['x'] - a['x'], b['y'] - a['y']
            if abs(dx) > 0.8 or abs(dy) > 0.8:
                continue
            d = math.hypot(dx, dy)
            if 0 < d < 0.6:
                push = (0.6 - d) * 0.5
                ux, uy = dx / d * push, dy / d * push
                if free(b['x'] + ux, b['y'] + uy, 0.2):
                    b['x'] += ux
                    b['y'] += uy
                if free(a['x'] - ux, a['y'] - uy, 0.2):
                    a['x'] -= ux
                    a['y'] -= uy


def update_proj(dt):
    for pr in PROJ[:]:
        K = PK[pr['k']]
        pr['x'] += pr['vx'] * dt
        pr['y'] += pr['vy'] * dt
        pr['life'] -= dt
        pr['a'] += dt
        if random.random() < 0.5 and pr['k'] != 'bullet':
            burst(pr['x'], pr['y'], 0.45, 1, K['col'], 0.4, 0.25)
        own = pr.get('own')
        wall = solid(pr['x'], pr['y']) or pr['life'] <= 0
        if own is not None:
            hit = False
            if not wall:
                for e in E:
                    if e['state'] != 'dead' and math.hypot(e['x'] - pr['x'], e['y'] - pr['y']) < ET[e['k']]['rad'] + 0.18:
                        hit = True
                        break
            if wall or hit:
                PROJ.remove(pr)
                explode(pr['x'] - pr['vx'] * dt, pr['y'] - pr['vy'] * dt, own)
            continue
        if wall:
            burst(pr['x'], pr['y'], 0.45, 8, K['col'], 1.5, 0.4)
            PROJ.remove(pr)
            continue
        for p in PL:
            if p['alive'] and math.hypot(pr['x'] - p['x'], pr['y'] - p['y']) < (0.3 if pr['k'] == 'bullet' else 0.42):
                hurt_player(p, pr['dmg'], (pr['x'] - pr['vx'], pr['y'] - pr['vy']))
                burst(p['x'], p['y'], 0.4, 6, K['col'], 1.2, 0.3)
                PROJ.remove(pr)
                break


# ==============================================================
#  محرك العرض (Raycasting مع أنسجة)
# ==============================================================
def cast(vp, px, py, dx_, dy_, plx, ply, off, lfl):
    surf = vp.surf
    surf.blit(vp.bg, (0, off - 6))
    scale = pygame.transform.scale
    hz = vp.hz
    vh = vp.vh
    zb = vp.zbuf
    for col in range(vp.vw):
        cx = vp.camx[col]
        rdx = dx_ + plx * cx
        rdy = dy_ + ply * cx
        mx, my = int(px), int(py)
        ddx = abs(1.0 / rdx) if rdx else 1e30
        ddy = abs(1.0 / rdy) if rdy else 1e30
        if rdx < 0:
            sx = -1
            sdx = (px - mx) * ddx
        else:
            sx = 1
            sdx = (mx + 1 - px) * ddx
        if rdy < 0:
            sy = -1
            sdy = (py - my) * ddy
        else:
            sy = 1
            sdy = (my + 1 - py) * ddy
        side = 0
        tile = 0
        for _ in range(64):
            if sdx < sdy:
                sdx += ddx
                mx += sx
                side = 0
            else:
                sdy += ddy
                my += sy
                side = 1
            if mx < 0 or my < 0 or mx >= MW or my >= MH:
                tile = 1
                break
            tile = GRID[my][mx]
            if tile:
                break
        else:
            tile = 1
        perp = (sdx - ddx) if side == 0 else (sdy - ddy)
        if perp < 0.0001:
            perp = 0.0001
        zb[col] = perp
        if side == 0:
            wx = py + perp * rdy
        else:
            wx = px + perp * rdx
        wx -= math.floor(wx)
        tx = int(wx * TS)
        if (side == 0 and rdx > 0) or (side == 1 and rdy < 0):
            tx = TS - 1 - tx
        lvl = int(perp * 1.15) + (2 if side else 0) + lfl
        if lvl >= NSH:
            lvl = NSH - 1
        elif lvl < 0:
            lvl = 0
        src = TEXCOLS[tile][lvl][tx]
        lh = int(vh / perp)
        top = hz - lh // 2
        if lh <= vh:
            surf.blit(scale(src, (1, lh if lh > 0 else 1)), (col, top))
        else:
            t0 = int(-top * TS / lh)
            t1 = int((vh - top) * TS / lh) + 1
            if t0 < 0:
                t0 = 0
            if t1 > TS:
                t1 = TS
            if t1 <= t0:
                t1 = t0 + 1
            surf.blit(scale(src.subsurface((0, t0, 1, t1 - t0)), (1, vh)), (col, 0))


def blit_depth(vp, spr, left, top, wpx, hpx, depth):
    c0, c1 = max(0, left), min(vp.vw, left + wpx)
    run = None
    zb = vp.zbuf
    surf = vp.surf
    for c in range(c0, c1):
        if depth < zb[c]:
            if run is None:
                run = c
        elif run is not None:
            surf.blit(spr, (run, top), (run - left, 0, c - run, hpx))
            run = None
    if run is not None:
        surf.blit(spr, (run, top), (run - left, 0, c1 - run, hpx))


def sscale(img, size):
    try:
        return pygame.transform.smoothscale(img, size)
    except Exception:
        return pygame.transform.scale(img, size)


def draw_billboard(vp, img, depth, camx, z0, hgt, shadow=False, smooth=True):
    vh = vp.vh
    hp = int(hgt * vh / depth)
    if hp < 2 or hp > vh * 4:
        return
    sxc = int(vp.vw / 2 * (1 + camx))
    left = sxc - hp // 2
    if left >= vp.vw or left + hp <= 0:
        return
    if shadow:
        fy = int(vp.hz + 0.5 * vh / depth)
        sw = max(2, int(hp * 0.7))
        sh = max(2, int(hp * 0.16))
        sspr = pygame.transform.scale(SHADOW, (sw, sh))
        blit_depth(vp, sspr, sxc - sw // 2, fy - sh // 2, sw, sh, depth)
    top = int(vp.hz + (0.5 - (z0 + hgt)) * vh / depth)
    spr = sscale(img, (hp, hp)) if (smooth and hp < 130) else pygame.transform.scale(img, (hp, hp))
    blit_depth(vp, spr, left, top, hp, hp, depth)


def shade_idx(depth):
    return 0 if depth < 3 else 1 if depth < 5 else 2 if depth < 7 else 3 if depth < 9 else 4


def enemy_pose(e):
    if e['state'] == 'dead':
        return 'die0' if e['t'] < 0.15 else 'die1' if e['t'] < 0.32 else 'die2'
    if e['pain'] > 0:
        return 'pain'
    if e['atk'] > 0:
        return 'attack'
    if e['state'] == 'idle':
        return 'walk0'
    return 'walk0' if int(e['anim'] * 4) % 2 == 0 else 'walk1'


def draw_world(vp, c):
    px, py, pa = c['x'], c['y'], c['a']
    sk = c.get('shake', 0.0)
    off = int(math.sin(c.get('bob', 0.0)) * vp.vh * 0.012)
    if sk > 0:
        off += int(random.uniform(-1, 1) * sk * vp.vh * 0.05)
        pa += random.uniform(-1, 1) * sk * 0.03
    off = max(-5, min(5, off))
    vp.hz = vp.half + off
    dx_, dy_ = math.cos(pa), math.sin(pa)
    plx, ply = -dy_ * FOV_T, dx_ * FOV_T
    lfl = -1 if c.get('muzzle', 0) > 0 else G['fl']
    cast(vp, px, py, dx_, dy_, plx, ply, off, lfl)
    det = dx_ * ply - dy_ * plx
    if abs(det) < 1e-9:
        return
    idet = 1.0 / det
    objs = []

    def proj(x, y):
        sx, sy = x - px, y - py
        a = (sx * ply - sy * plx) * idet
        if a <= 0.2:
            return None
        b = (dx_ * sy - dy_ * sx) * idet
        return a, b / a

    for e in E:
        r = proj(e['x'], e['y'])
        if r:
            objs.append((r[0], 0, e, r[1]))
    for it in ITEMS:
        r = proj(it['x'], it['y'])
        if r:
            objs.append((r[0], 1, it, r[1]))
    for pr in PROJ:
        r = proj(pr['x'], pr['y'])
        if r:
            objs.append((r[0], 2, pr, r[1]))
    objs.sort(key=lambda o: -o[0])
    for depth, kind, o, camx in objs:
        if kind == 0:
            T = ET[o['k']]
            dead = o['state'] == 'dead'
            img = FR[o['k']][enemy_pose(o)][shade_idx(depth)]
            hover = math.sin(o['anim'] * 3) * 0.04 if (o['k'] in 'cl' and not dead) else 0
            z0 = 0.0 if dead else T['z0'] + hover
            draw_billboard(vp, img, depth, camx, z0, 0.7 if dead else T['hgt'], shadow=not dead)
        elif kind == 1:
            draw_billboard(vp, ITEM_IMG[o['k']], depth, camx, 0.0, 0.38 + math.sin(G['t'] * 4 + o['x']) * 0.02)
        else:
            K = PK[o['k']]
            draw_billboard(vp, K['imgs'][int(o['a'] * 12) % 2], depth, camx, K['z'], K['size'], smooth=False)
    for p in PART:
        r = proj(p[0], p[1])
        if not r:
            continue
        depth, camx = r
        sxp = int(vp.vw / 2 * (1 + camx))
        if 0 <= sxp < vp.vw and depth < vp.zbuf[sxp]:
            syp = int(vp.hz + (0.5 - p[2]) * vp.vh / depth)
            sz = max(1, int(0.05 * vp.vh / depth))
            vp.surf.fill(p[7], (sxp, syp, sz, sz))
    vp.surf.blit(vp.vig, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    if c.get('muzzle', 0) > 0:
        vp.surf.fill((60, 40, 15), special_flags=pygame.BLEND_RGB_ADD)
    if c.get('hurt', 0) > 0:
        v = int(130 * c['hurt'] / 0.35)
        vp.surf.fill((v, 0, 0), special_flags=pygame.BLEND_RGB_ADD)
    if c.get('bonus', 0) > 0:
        v = int(70 * c['bonus'] / 0.3)
        vp.surf.fill((v, v, 0), special_flags=pygame.BLEND_RGB_ADD)
    if c.get('alive', True) is False:
        vp.surf.fill((70, 0, 0), special_flags=pygame.BLEND_RGB_ADD)


def present(vp):
    w, h = vp.rect[2], vp.rect[3]
    if vp.dest_ok and vp.dest is not None:
        try:
            pygame.transform.scale(vp.surf, (w, h), vp.dest)
            return
        except Exception:
            vp.dest_ok = False
    screen.blit(pygame.transform.scale(vp.surf, (w, h)), (vp.rect[0], vp.rect[1]))


# ==============================================================
#  الواجهة: الأسلحة والوجه والمؤشرات
# ==============================================================
def rrect(surf, col, rect, width=0, radius=12):
    try:
        pygame.draw.rect(surf, col, rect, width, border_radius=radius)
    except Exception:
        pygame.draw.rect(surf, col, rect, width)


_tcache = {}


def ptext_surf(s, col, k):
    key = (s, col, k)
    im = _tcache.get(key)
    if im is None:
        raw = PBASE.render(s, False, col)
        im = pygame.transform.scale(raw, (raw.get_width() * k, raw.get_height() * k))
        if len(_tcache) > 500:
            _tcache.clear()
        _tcache[key] = im
    return im


def fit_k(s, maxw, kmax):
    w1 = max(1, ptext_surf(s, (255, 255, 255), 1).get_width())
    k = kmax
    while k > 1 and w1 * k > maxw:
        k -= 1
    return k


def ptext_k(s, pos, col, k, center=True, shadow=True):
    im = ptext_surf(s, col, k)
    r = im.get_rect()
    if center:
        r.center = pos
    else:
        r.topleft = pos
    if shadow:
        screen.blit(ptext_surf(s, (10, 0, 0), k), (r.x + k, r.y + k))
    screen.blit(im, r)


def text(s, pos, col=(255, 255, 255), f=None, center=False):
    f = f or font
    k = fit_k(s, int(W * 0.96), f.k)
    ptext_k(s, pos, col, k, center)


def draw_weapon(p, vp):
    x0, y0, w, h = vp.rect
    u = min(w, h)
    bob_x = int(math.sin(p['bob']) * u * 0.02)
    bob_y = int(abs(math.cos(p['bob'])) * u * 0.02)
    ft = p['ft']
    cx = x0 + w // 2 + bob_x + int(u * 0.12)
    wid = p['w']
    recoil = int(max(0, 1 - ft / (0.18 if wid != 2 else 0.08)) * u * (0.07 if wid != 2 else 0.03))
    by = y0 + h + bob_y + recoil + int(u * 0.02)
    skin, skin_d = (214, 160, 120), (150, 100, 70)
    if wid == 0:
        gw, gh = int(u * 0.16), int(u * 0.34)
        pygame.draw.rect(screen, skin, (cx - gw // 2 - 4, int(by - gh * 0.45), gw + 8, gh))
        pygame.draw.rect(screen, skin_d, (cx - gw // 2 - 4, int(by - gh * 0.45), gw + 8, gh), 3)
        pygame.draw.polygon(screen, (70, 72, 80), [(cx - gw // 2, by - gh * 0.45), (cx - gw // 3, by - gh * 1.15), (cx + gw // 3, by - gh * 1.15), (cx + gw // 2, by - gh * 0.45)])
        pygame.draw.polygon(screen, (116, 120, 134), [(cx - gw // 3, by - gh * 1.15), (cx - gw // 8, by - gh * 1.15), (cx - gw // 8, by - gh * 0.5), (cx - gw // 2 + 4, by - gh * 0.5)])
        pygame.draw.rect(screen, (30, 30, 36), (cx - gw // 6, int(by - gh * 1.22), gw // 3, int(gh * 0.12)))
        tip = (cx, int(by - gh * 1.25))
    elif wid == 1:
        gw, gh = int(u * 0.2), int(u * 0.5)
        pump = 0
        if 0.25 < ft < 0.7:
            pump = int(math.sin((ft - 0.25) / 0.45 * math.pi) * u * 0.07)
        for sg in (-1, 1):
            bx = cx + sg * gw // 5
            pygame.draw.rect(screen, (44, 46, 54), (bx - gw // 6, by - gh, gw // 3, gh))
            pygame.draw.rect(screen, (104, 108, 120), (bx - gw // 6, by - gh, gw // 8, gh))
            pygame.draw.ellipse(screen, (12, 12, 16), (bx - gw // 6, by - gh - 4, gw // 3, 10))
        pygame.draw.rect(screen, (122, 76, 38), (cx - gw // 2, int(by - gh * 0.62 + pump), gw, int(gh * 0.2)))
        pygame.draw.rect(screen, (80, 46, 20), (cx - gw // 2, int(by - gh * 0.62 + pump), gw, int(gh * 0.2)), 3)
        pygame.draw.rect(screen, (96, 58, 28), (cx - gw // 3, int(by - gh * 0.3), int(gw * 0.66), int(gh * 0.35)))
        pygame.draw.rect(screen, skin, (cx - gw // 2 - 6, int(by - gh * 0.25), gw + 12, int(gh * 0.3)))
        tip = (cx, int(by - gh - 6))
    elif wid == 2:
        gw, gh = int(u * 0.22), int(u * 0.46)
        pygame.draw.rect(screen, (60, 62, 70), (cx - gw // 2, int(by - gh * 0.5), gw, int(gh * 0.5)))
        pygame.draw.rect(screen, (100, 104, 116), (cx - gw // 2, int(by - gh * 0.5), gw // 5, int(gh * 0.5)))
        for i in range(3):
            a = p['spin'] + i * PI2 / 3
            ox = int(math.cos(a) * gw * 0.22)
            shade = 70 + int(60 * (math.sin(a) + 1) / 2)
            pygame.draw.rect(screen, (shade, shade, shade + 8), (cx + ox - gw // 9, int(by - gh), int(gw / 4.5), int(gh * 0.55)))
            pygame.draw.ellipse(screen, (12, 12, 16), (cx + ox - gw // 9, int(by - gh - 3), int(gw / 4.5), 8))
        pygame.draw.rect(screen, skin, (cx - gw // 2 - 4, int(by - gh * 0.22), gw + 8, int(gh * 0.26)))
        tip = (cx, int(by - gh - 4))
    else:
        gw, gh = int(u * 0.26), int(u * 0.5)
        pygame.draw.rect(screen, (58, 70, 52), (cx - gw // 2, int(by - gh), gw, gh))
        pygame.draw.rect(screen, (110, 126, 96), (cx - gw // 2, int(by - gh), gw // 5, gh))
        pygame.draw.rect(screen, (30, 36, 28), (cx - gw // 2, int(by - gh), gw, gh), 3)
        pygame.draw.ellipse(screen, (10, 10, 12), (cx - gw // 2, int(by - gh - 6), gw, 14))
        pygame.draw.ellipse(screen, (120, 60, 20), (cx - gw // 3, int(by - gh - 3), int(gw * 0.66), 8))
        pygame.draw.rect(screen, (210, 40, 30), (cx - gw // 2, int(by - gh * 0.72), gw, int(gh * 0.08)))
        pygame.draw.rect(screen, (240, 200, 60), (cx - gw // 2, int(by - gh * 0.58), gw, int(gh * 0.05)))
        pygame.draw.rect(screen, skin, (cx - gw // 2 - 6, int(by - gh * 0.3), gw + 12, int(gh * 0.3)))
        tip = (cx, int(by - gh - 6))
    if p['muzzle'] > 0:
        r = int(u * (0.09 if wid != 1 else 0.15))
        pts = []
        for i in range(12):
            rr = r if i % 2 == 0 else r // 2
            a = i * math.pi / 6
            pts.append((tip[0] + math.cos(a) * rr, tip[1] + math.sin(a) * rr))
        pygame.draw.polygon(screen, (255, 140, 0), pts)
        pygame.draw.circle(screen, (255, 240, 120), tip, r // 2)


def draw_face(p, cx, cy, r):
    hp = p['hp']
    skin = (226, 170, 132) if hp > 35 else (204, 132, 112)
    pygame.draw.circle(screen, (20, 14, 10), (cx, cy), r + 3)
    pygame.draw.circle(screen, skin, (cx, cy), r)
    pygame.draw.ellipse(screen, (96, 58, 30), (cx - r + 2, cy - r, 2 * r - 4, r))
    ey = cy - r // 6
    angry = p['angry'] > 0 or hp < 35
    for sg in (-1, 1):
        ex = cx + sg * r // 3
        pygame.draw.ellipse(screen, (250, 250, 250), (ex - r // 5, ey - r // 8, int(r / 2.5), r // 4))
        pygame.draw.circle(screen, (30, 70, 150), (ex, ey), max(2, r // 9))
        if angry:
            pygame.draw.line(screen, (60, 34, 18), (ex + sg * r // 5, ey - r // 3), (ex - sg * r // 5, ey - r // 8), 3)
        else:
            pygame.draw.line(screen, (60, 34, 18), (ex - r // 5, ey - r // 4), (ex + r // 5, ey - r // 4), 2)
    my = cy + r // 2
    if hp > 60:
        pygame.draw.arc(screen, (90, 30, 20), (cx - r // 3, my - r // 6, 2 * r // 3, r // 3), math.pi, PI2, 2)
    elif hp > 30:
        pygame.draw.line(screen, (90, 30, 20), (cx - r // 4, my), (cx + r // 4, my), 3)
    else:
        pygame.draw.rect(screen, (60, 10, 10), (cx - r // 4, my - r // 8, r // 2, r // 4))
        pygame.draw.line(screen, (240, 240, 230), (cx - r // 4, my - r // 8), (cx + r // 4, my - r // 8), 2)
    if hp < 70:
        pygame.draw.line(screen, (190, 20, 20), (cx - r // 2, cy - r // 3), (cx - r // 4, cy + r // 8), 3)
    if hp < 40:
        pygame.draw.line(screen, (190, 20, 20), (cx + r // 3, cy + r // 6), (cx + r // 2, cy + r // 2), 3)
        pygame.draw.circle(screen, (190, 20, 20), (cx + r // 5, cy - r // 2), r // 8)


def controls(vp):
    x0, y0, w, h = vp.rect
    u = min(w, h)
    return dict(fire=(int(x0 + w * 0.84), int(y0 + h * 0.74)), fire_r=int(u * 0.13),
                swap=(int(x0 + w * 0.84), int(y0 + h * 0.46)), swap_r=int(u * 0.075),
                stick_r=int(u * 0.16), home=(int(x0 + w * 0.16), int(y0 + h * 0.72)))


def menu_btn_pos():
    return (int(SU * 0.06), H - int(SU * 0.06)), int(SU * 0.045)


def draw_hud(p, vp):
    x0, y0, w, h = vp.rect
    u = min(w, h)
    pad = int(u * 0.02)
    cs = controls(vp)
    x = x0 + pad
    bw, bh = int(min(u * 0.5, w * 0.34)), int(u * 0.055)
    pygame.draw.rect(screen, (50, 0, 0), (x, y0 + pad, bw, bh))
    hc = (60, 210, 60) if p['hp'] > 50 else (230, 190, 30) if p['hp'] > 25 else (230, 40, 30)
    pygame.draw.rect(screen, hc, (x, y0 + pad, int(bw * max(0, p['hp']) / 100), bh))
    if p['arm'] > 0:
        pygame.draw.rect(screen, (70, 150, 255), (x, y0 + pad + bh - bh // 3, int(bw * p['arm'] / 100), bh // 3))
    pygame.draw.rect(screen, (255, 255, 255), (x, y0 + pad, bw, bh), 2)
    hp_s = "HP %d" % p['hp']
    if p['arm'] > 0:
        hp_s += "  AR %d" % p['arm']
    text(hp_s, (x + 6, y0 + pad + 2), (255, 255, 255), font_s)
    wp = WEAPONS[p['w']]
    text("%s  %d" % (wp['name'], p[wp['ammo']]), (x0 + pad, y0 + pad + bh + 6), (255, 220, 120), font_s)
    text("KILLS %d/%d   %s" % (G['kills'], G['total'], LEVELS[G['level']]['name']),
         (x0 + pad, y0 + pad + bh + 6 + int(u * 0.045)), (230, 230, 230), font_s)
    am = "BUL %d  SHL %d" % (p['bul'], p['shl'])
    if p['has'][3]:
        am += "  RKT %d" % p['rkt']
    text(am, (x0 + pad, y0 + pad + bh + 6 + int(u * 0.09)), (170, 170, 170), font_s)
    fr = int(u * 0.06)
    draw_face(p, x0 + w // 2, y0 + pad + fr + 4, fr)
    # شريط صحة الزعيم
    boss = None
    for e in E:
        if e['k'] in 'bB' and e['state'] not in ('dead', 'idle'):
            boss = e
            break
    if boss is not None:
        T = ET[boss['k']]
        bwid = int(w * 0.45)
        bx = x0 + w // 2 - bwid // 2
        by_ = y0 + pad + fr * 2 + int(u * 0.06)
        frac = max(0.0, boss['hp'] / max(1.0, T['hp'] * G['hpm']))
        text(T['name'], (x0 + w // 2, by_ - int(u * 0.025)), (255, 150, 120), font_s, True)
        pygame.draw.rect(screen, (40, 0, 0), (bx, by_, bwid, int(u * 0.035)))
        pygame.draw.rect(screen, (220, 40, 30), (bx, by_, int(bwid * frac), int(u * 0.035)))
        pygame.draw.rect(screen, (255, 255, 255), (bx, by_, bwid, int(u * 0.035)), 2)
    # مؤشر اتجاه الضرر
    if p['hdt'] > 0:
        rel = norm(p['hdir'] - p['a'])
        ccx, ccy = x0 + w // 2, y0 + h // 2
        R = u * 0.32
        dxv, dyv = math.sin(rel), -math.cos(rel)
        nx, ny = math.cos(rel), math.sin(rel)
        pts = [(ccx + dxv * (R + u * 0.06), ccy + dyv * (R + u * 0.06)),
               (ccx + dxv * R + nx * u * 0.035, ccy + dyv * R + ny * u * 0.035),
               (ccx + dxv * R - nx * u * 0.035, ccy + dyv * R - ny * u * 0.035)]
        pygame.draw.polygon(screen, (int(clamp(255 * p['hdt'])), 20, 20), pts)
    # الخريطة المصغرة
    if vp.mini is not None:
        mw = vp.mini.get_width()
        mx0, my0 = x0 + w - mw - pad, y0 + pad
        screen.blit(vp.mini, (mx0, my0))
        c = vp.mcs
        for e in E:
            if e['state'] != 'dead':
                pygame.draw.rect(screen, (255, 40, 40), (mx0 + int(e['x'] * c) - 1, my0 + int(e['y'] * c) - 1, 3, 3))
        for it in ITEMS:
            pygame.draw.rect(screen, (60, 230, 90), (mx0 + int(it['x'] * c) - 1, my0 + int(it['y'] * c) - 1, 2, 2))
        if p['alive']:
            ppx, ppy = mx0 + int(p['x'] * c), my0 + int(p['y'] * c)
            pygame.draw.circle(screen, (255, 255, 255), (ppx, ppy), 3)
            pygame.draw.line(screen, (255, 255, 0), (ppx, ppy), (ppx + int(math.cos(p['a']) * 8), ppy + int(math.sin(p['a']) * 8)), 2)
    if p['alive']:
        cc = (x0 + w // 2, y0 + h // 2)
        for (a1, a2) in (((-9, 0), (-3, 0)), ((3, 0), (9, 0)), ((0, -9), (0, -3)), ((0, 3), (0, 9))):
            pygame.draw.line(screen, (255, 255, 255), (cc[0] + a1[0], cc[1] + a1[1]), (cc[0] + a2[0], cc[1] + a2[1]), 2)
        pygame.draw.circle(screen, (220, 50, 50), cs['fire'], cs['fire_r'], 4)
        pygame.draw.circle(screen, (120, 20, 20), cs['fire'], cs['fire_r'] - 8, 2)
        text("FIRE", cs['fire'], (255, 140, 140), font, True)
        pygame.draw.circle(screen, (90, 160, 230), cs['swap'], cs['swap_r'], 3)
        text("SWAP", cs['swap'], (170, 210, 255), font_s, True)
        drawn = False
        for f in fingers.values():
            if f['role'] == 'stick':
                drawn = True
                pygame.draw.circle(screen, (210, 210, 210), (int(f['bx']), int(f['by'])), cs['stick_r'], 3)
                vx = max(-cs['stick_r'], min(cs['stick_r'], f['x'] - f['bx']))
                vy = max(-cs['stick_r'], min(cs['stick_r'], f['y'] - f['by']))
                pygame.draw.circle(screen, (235, 235, 235), (int(f['bx'] + vx), int(f['by'] + vy)), cs['stick_r'] // 3)
        if not drawn:
            pygame.draw.circle(screen, (100, 100, 100), cs['home'], cs['stick_r'], 2)


# ==============================================================
#  القوائم
# ==============================================================
MENU_BTNS = []
PAUSE_BTNS = []


MENU_LAYOUT = dict(tx=0, ty=0, tw=0)
_dark = None
_scan = None


def snap(v):
    return int(v) // PX * PX


def build_menu_buttons():
    MENU_BTNS.clear()
    PAUSE_BTNS.clear()
    land = W > H * 1.2
    if land:
        bw = snap(W * 0.44)
        x = snap(W * 0.52)
        bh = max(6 * PX, snap(H * 0.115))
        gap = max(PX, snap(H * 0.025))
        y0 = snap((H - (6 * bh + 5 * gap)) / 2)
        py0 = snap(H * 0.34)
        MENU_LAYOUT.update(tx=int(W * 0.26), ty=int(H * 0.36), tw=int(W * 0.46))
    else:
        bw = snap(min(W * 0.84, SU * 1.15))
        x = snap((W - bw) / 2)
        bh = max(6 * PX, snap(SU * 0.085))
        gap = max(PX, snap(SU * 0.022))
        y0 = snap(H * 0.40)
        py0 = snap(H * 0.36)
        MENU_LAYOUT.update(tx=W // 2, ty=int(H * 0.2), tw=int(W * 0.9))
    y = y0
    for label, act in (("PLAY", 'play'), ("LEVEL", 'level'), ("DIFFICULTY", 'diff'),
                       ("GRAPHICS", 'qual'), ("SOUND", 'sound'), ("QUIT", 'quit')):
        MENU_BTNS.append([label, (x, y, bw, bh), act])
        y += bh + gap
    y = py0
    for label, act in (("RESUME", 'resume'), ("MAIN MENU", 'menu')):
        PAUSE_BTNS.append([label, (x, y, bw, bh), act])
        y += bh + gap


def cross(col, x, y, w, h, c):
    pygame.draw.rect(screen, col, (x + c, y, w - 2 * c, h))
    pygame.draw.rect(screen, col, (x, y + c, w, h - 2 * c))


def pbtn(x, y, w, h, sel):
    u = PX
    edge = (255, 225, 120) if sel else (170, 70, 34)
    body = (200, 52, 28) if sel else (112, 22, 14)
    hi = (240, 100, 56) if sel else (160, 40, 22)
    lo = (70, 8, 6)
    cross((16, 3, 3), x + u, y + u, w, h, u)
    cross(edge, x, y, w, h, u)
    cross(body, x + u, y + u, w - 2 * u, h - 2 * u, u)
    pygame.draw.rect(screen, hi, (x + 2 * u, y + u, w - 4 * u, 2 * u))
    pygame.draw.rect(screen, lo, (x + 2 * u, y + h - 3 * u, w - 4 * u, 2 * u))


def button_label(label, act):
    if act == 'diff':
        return "DIFFICULTY: " + DIFFS[G['diff']][0]
    if act == 'qual':
        return "GRAPHICS: " + QUALS[G['qual']][0]
    if act == 'sound':
        return "SOUND: " + ("ON" if G['sound'] else "OFF")
    if act == 'level':
        return "LEVEL %d: %s" % (G['start'] + 1, LEVELS[G['start']]['name'])
    return label


def draw_buttons(btns, sel=-1):
    for i, (label, (x, y, bw, bh), act) in enumerate(btns):
        pbtn(x, y, bw, bh, i == sel)
        s = button_label(label, act)
        kmax = max(1, int(bh * 0.55 / PBH))
        k = fit_k(s, int(bw * 0.78), kmax)
        col = (255, 250, 200) if i == sel else (255, 225, 190)
        ptext_k(s, (x + bw // 2, y + bh // 2 - PX // 2), col, k)
        if i == sel:
            ak = max(1, k)
            ptext_k(">", (x + bh // 2, y + bh // 2 - PX // 2), (255, 225, 120), ak)
            ptext_k("<", (x + bw - bh // 2, y + bh // 2 - PX // 2), (255, 225, 120), ak)


def draw_menu():
    global _dark, _scan
    G['menu_t'] += 1 / 30.0
    t = G['menu_t']
    cam = dict(x=2.5 + 7.5 * (1 + math.sin(t * 0.25)), y=5.5, a=math.sin(t * 0.5) * 1.3 + 0.2, bob=t * 2)
    draw_world(MENU_VP, cam)
    present(MENU_VP)
    if _dark is None:
        _dark = pygame.Surface((W, H))
        _dark.set_alpha(110)
        _scan = pygame.Surface((W, H), pygame.SRCALPHA)
        for yy in range(0, H, PX * 2):
            pygame.draw.rect(_scan, (0, 0, 0, 55), (0, yy, W, PX))
    screen.blit(_dark, (0, 0))
    screen.blit(_scan, (0, 0))
    tx, ty, tw = MENU_LAYOUT['tx'], MENU_LAYOUT['ty'], MENU_LAYOUT['tw']
    tk = fit_k("TARZI", tw, title_f.k)
    for i, col in enumerate(((60, 0, 0), (140, 10, 0), (220, 60, 0), (255, 170, 30))):
        off = (3 - i) * PX
        im = ptext_surf("TARZI", col, tk)
        r = im.get_rect()
        r.center = (tx + off, ty + off)
        screen.blit(im, r)
    sub = "RETRO FPS  -  SURVIVE HELL"
    sk = fit_k(sub, tw, font_s.k)
    ptext_k(sub, (tx, ty + PBH * tk // 2 + 5 * PX + PBH * sk // 2), (255, 220, 150), sk)
    draw_buttons(MENU_BTNS, G['sel'])
    bst = G['best'].get(str(G['diff']))
    if bst:
        text("BEST TIME (%s): %s" % (DIFFS[G['diff']][0], fmt_time(bst)), (W // 2, H - int(SU * 0.1)), (255, 215, 90), font_s, True)
    text("TAP OR USE ARROWS + ENTER", (W // 2, H - int(SU * 0.05)), (200, 200, 200), font_s, True)
    for em in EMBERS:
        em[1] -= em[2] * 0.03
        em[0] += math.sin(t + em[3]) * 0.0015
        if em[1] < -0.02:
            em[1] = 1.02
            em[0] = random.random()
        c = (255, 120 + em[3] * 30, 20)
        sz = PX * (1 + em[3] // 2)
        pygame.draw.rect(screen, c, (int(em[0] * W) // PX * PX, int(em[1] * H) // PX * PX, sz, sz))


# ==============================================================
#  اللمس
# ==============================================================
def hit_btn(btns, x, y):
    for label, (bx, by, bw, bh), act in btns:
        if bx <= x <= bx + bw and by <= y <= by + bh:
            return act
    return None


def touch_down(fid, x, y):
    st = G['state']
    if st == 'menu':
        for i, (label, (bx, by, bw, bh), act) in enumerate(MENU_BTNS):
            if bx <= x <= bx + bw and by <= y <= by + bh:
                G['sel'] = i
                menu_action(act)
                break
        return
    if st == 'pause':
        for i, (label, (bx, by, bw, bh), act) in enumerate(PAUSE_BTNS):
            if bx <= x <= bx + bw and by <= y <= by + bh:
                G['psel'] = i
                pause_action(act)
                break
        return
    if st in ('over', 'clear', 'win') and G['t'] - G['end_at'] < 1.0:
        return
    if st == 'over' or st == 'win':
        go_menu()
        return
    if st == 'clear':
        for p in PL:
            if not p['alive']:
                p['alive'] = True
                p['hp'] = 50
            else:
                p['hp'] = min(100, p['hp'] + 25)
        G['state'] = 'play'
        load_level(G['level'] + 1)
        return
    (mx, my), mr = menu_btn_pos()
    if math.hypot(x - mx, y - my) <= mr * 1.5:
        G['state'] = 'pause'
        G['psel'] = 0
        fingers.clear()
        return
    p = PL[0]
    if not p['alive']:
        return
    vp = VPS[0]
    cs = controls(vp)
    r = vp.rect
    if math.hypot(x - cs['fire'][0], y - cs['fire'][1]) <= cs['fire_r'] * 1.25:
        fingers[fid] = {'role': 'fire', 'p': 0}
    elif math.hypot(x - cs['swap'][0], y - cs['swap'][1]) <= cs['swap_r'] * 1.4:
        swap_weapon(p)
        fingers[fid] = {'role': 'none', 'p': 0}
    elif x < r[0] + r[2] * 0.5:
        fingers[fid] = {'role': 'stick', 'bx': x, 'by': y, 'x': x, 'y': y, 'p': 0}
    else:
        fingers[fid] = {'role': 'look', 'p': 0}


def touch_move(fid, x, y, dxpx):
    f = fingers.get(fid)
    if not f or not PL:
        return
    if f['role'] == 'stick':
        f['x'], f['y'] = x, y
    elif f['role'] == 'look':
        p = PL[0]
        p['a'] = norm(p['a'] + dxpx / max(1, VPS[0].rect[2]) * 4.5)


def touch_up(fid):
    fingers.pop(fid, None)


def gather_input(p):
    fwd = strafe = turn = 0.0
    firing = False
    for f in fingers.values():
        if f['role'] == 'stick':
            sr = controls(VPS[0])['stick_r']
            vx = max(-1, min(1, (f['x'] - f['bx']) / sr))
            vy = max(-1, min(1, (f['y'] - f['by']) / sr))
            if abs(vx) > 0.15:
                strafe = vx
            if abs(vy) > 0.15:
                fwd = -vy
        elif f['role'] == 'fire':
            firing = True
    k = pygame.key.get_pressed()
    if k[pygame.K_w] or k[pygame.K_UP]:
        fwd = 1.0
    if k[pygame.K_s] or k[pygame.K_DOWN]:
        fwd = -1.0
    if k[pygame.K_a]:
        strafe = -1.0
    if k[pygame.K_d]:
        strafe = 1.0
    if k[pygame.K_LEFT]:
        turn = -1.0
    if k[pygame.K_RIGHT]:
        turn = 1.0
    if k[pygame.K_SPACE]:
        firing = True
    return fwd, strafe, turn, firing


TIMERS = ('hurt', 'bonus', 'muzzle', 'angry', 'shake', 'hdt')


def tick_timers(p, dt):
    for k in TIMERS:
        p[k] = max(0.0, p[k] - dt * (1.3 if k == 'hdt' else 1.0))


def update_player(p, dt):
    tick_timers(p, dt)
    p['ft'] += dt
    if not p['alive']:
        return
    fwd, strafe, turn, firing = gather_input(p)
    p['a'] = norm(p['a'] + turn * 2.4 * dt)
    ca, sa = math.cos(p['a']), math.sin(p['a'])
    kk = pygame.key.get_pressed()
    run = 1.5 if (kk[pygame.K_LSHIFT] or kk[pygame.K_RSHIFT]) else 1.0
    mvx = (ca * fwd - sa * strafe) * 3.1 * run * dt
    mvy = (sa * fwd + ca * strafe) * 3.1 * run * dt
    if free(p['x'] + mvx, p['y']):
        p['x'] += mvx
    if free(p['x'], p['y'] + mvy):
        p['y'] += mvy
    if abs(fwd) + abs(strafe) > 0.1:
        p['bob'] += dt * 9
    p['cd'] = max(0.0, p['cd'] - dt)
    if firing and p['cd'] <= 0:
        fire_weapon(p)
    if p['ft'] < 0.4:
        p['spin'] += dt * 25
    update_items(p)


def menu_action(act):
    play('menu')
    if act == 'play':
        start_game(G['start'])
    elif act == 'level':
        G['start'] = (G['start'] + 1) % (G['unlocked'] + 1)
    elif act == 'diff':
        G['diff'] = (G['diff'] + 1) % len(DIFFS)
        save_game()
    elif act == 'qual':
        G['qual'] = (G['qual'] + 1) % len(QUALS)
        apply_quality()
        save_game()
    elif act == 'sound':
        set_sound(not G['sound'])
        save_game()
    elif act == 'quit':
        G['quit'] = True


def pause_action(act):
    play('menu')
    if act == 'resume':
        G['state'] = 'play'
        fingers.clear()
    elif act == 'menu':
        go_menu()


def cycle_weapon(p, d):
    n = len(WEAPONS)
    for k in range(1, n + 1):
        nw = (p['w'] + d * k) % n
        if p['has'][nw] and p[WEAPONS[nw]['ammo']] > 0:
            p['w'] = nw
            p['ft'] = 9.0
            return


KEYS_OK = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)


def handle_key(key):
    st = G['state']
    if st == 'menu':
        n = len(MENU_BTNS)
        if key in (pygame.K_UP, pygame.K_w):
            G['sel'] = (G['sel'] - 1) % n
            play('click')
        elif key in (pygame.K_DOWN, pygame.K_s):
            G['sel'] = (G['sel'] + 1) % n
            play('click')
        elif key in KEYS_OK:
            menu_action(MENU_BTNS[G['sel']][2])
        elif key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
            act = MENU_BTNS[G['sel']][2]
            if act in ('level', 'diff', 'qual', 'sound'):
                menu_action(act)
        elif key == pygame.K_ESCAPE:
            G['quit'] = True
        return
    if st == 'pause':
        n = len(PAUSE_BTNS)
        if key in (pygame.K_UP, pygame.K_w):
            G['psel'] = (G['psel'] - 1) % n
            play('click')
        elif key in (pygame.K_DOWN, pygame.K_s):
            G['psel'] = (G['psel'] + 1) % n
            play('click')
        elif key in KEYS_OK:
            pause_action(PAUSE_BTNS[G['psel']][2])
        elif key in (pygame.K_ESCAPE, pygame.K_p):
            pause_action('resume')
        return
    if st == 'play':
        p = PL[0]
        if key in (pygame.K_ESCAPE, pygame.K_p):
            G['state'] = 'pause'
            G['psel'] = 0
            fingers.clear()
        elif key == pygame.K_1:
            p['w'] = 0
        elif key == pygame.K_2 and p['shl'] > 0:
            p['w'] = 1
        elif key == pygame.K_3 and p['has'][2] and p['bul'] > 0:
            p['w'] = 2
        elif key == pygame.K_4 and p['has'][3] and p['rkt'] > 0:
            p['w'] = 3
        elif key == pygame.K_q:
            cycle_weapon(p, -1)
        elif key in (pygame.K_e, pygame.K_TAB):
            cycle_weapon(p, 1)
        elif key == pygame.K_m:
            set_sound(not G['sound'])
            save_game()
        return
    if key == pygame.K_ESCAPE:
        go_menu()
    elif key in KEYS_OK:
        touch_down(-2, 0, 0)


def update_flicker(dt):
    G['fl_t'] -= dt
    if G['level'] in (1, 4, 5) and G['fl_t'] <= -0.2 and random.random() < 0.04:
        G['fl_t'] = 0.12
    G['fl'] = 1 if G['fl_t'] > 0 else 0


# ==============================================================
#  البداية
# ==============================================================
async def main():
    global touch_seen
    load_save()
    if sys.platform == 'emscripten':
        G['qual'] = 0
    build_textures()
    build_sprites()
    build_misc()
    build_menu_buttons()
    go_menu()
    if not (sys.platform == 'emscripten'):
        start_music()
    running = True

    while running:
        dt = min(clock.tick(30) / 1000.0, 0.06)

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                handle_key(ev.key)
            elif ev.type == pygame.MOUSEWHEEL:
                if G['state'] == 'play':
                    cycle_weapon(PL[0], 1 if ev.y < 0 else -1)
            elif ev.type == pygame.FINGERDOWN:
                touch_seen = True
                touch_down(ev.finger_id, ev.x * W, ev.y * H)
            elif ev.type == pygame.FINGERMOTION:
                touch_seen = True
                touch_move(ev.finger_id, ev.x * W, ev.y * H, ev.dx * W)
            elif ev.type == pygame.FINGERUP:
                touch_up(ev.finger_id)
            elif not touch_seen and ev.type == pygame.MOUSEBUTTONDOWN:
                touch_down(-1, ev.pos[0], ev.pos[1])
            elif not touch_seen and ev.type == pygame.MOUSEMOTION and ev.buttons[0]:
                touch_move(-1, ev.pos[0], ev.pos[1], ev.rel[0])
            elif not touch_seen and ev.type == pygame.MOUSEBUTTONUP:
                touch_up(-1)

        if G['quit']:
            running = False
            continue

        G['t'] += dt
        G['banner'] = max(0.0, G['banner'] - dt)
        st = G['state']

        if st == 'menu':
            draw_menu()
        else:
            p = PL[0]
            if st == 'play':
                update_flicker(dt)
                G['lt'] += dt
                G['rt'] += dt
                update_player(p, dt)
                update_enemies(dt)
                update_proj(dt)
                update_particles(dt)
                if G['state'] == 'play' and G['kills'] >= G['total']:
                    G['end_at'] = G['t']
                    if G['level'] + 1 < len(LEVELS):
                        G['state'] = 'clear'
                        if G['level'] + 1 > G['unlocked']:
                            G['unlocked'] = G['level'] + 1
                            save_game()
                    else:
                        G['state'] = 'win'
                        key = str(G['diff'])
                        old = G['best'].get(key)
                        if old is None or G['rt'] < old:
                            G['best'][key] = G['rt']
                            G['new_best'] = True
                            save_game()
            elif st != 'pause':
                tick_timers(p, dt)
                update_particles(dt)
                update_enemies(dt)

            vp = VPS[0]
            draw_world(vp, p)
            present(vp)
            try:
                screen.set_clip(vp.rect)
            except Exception:
                pass
            if p['alive']:
                draw_weapon(p, vp)
            draw_hud(p, vp)
            try:
                screen.set_clip(None)
            except Exception:
                pass
            (mx, my), mr = menu_btn_pos()
            pygame.draw.circle(screen, (30, 30, 36), (mx, my), mr)
            pygame.draw.circle(screen, (200, 200, 210), (mx, my), mr, 2)
            text("II", (mx, my), (230, 230, 240), font_s, True)
            text("FPS %d" % clock.get_fps(), (W - int(SU * 0.2), H - int(SU * 0.05)), (150, 150, 150), font_s)

            if G['banner'] > 0 and st == 'play':
                text(G['intro'], (W // 2, int(H * 0.5) - int(SU * 0.2)), (255, 230, 120), font_m, True)
            if st == 'pause':
                dark = pygame.Surface((W, H))
                dark.set_alpha(150)
                screen.blit(dark, (0, 0))
                text("PAUSED", (W // 2, int(H * 0.2)), (255, 220, 150), big, True)
                draw_buttons(PAUSE_BTNS, G['psel'])
            elif st == 'over':
                text("GAME OVER", (W // 2, H // 2 - int(SU * 0.05)), (230, 20, 20), big, True)
                text("KILLS %d   TIME %s" % (p['kills'], fmt_time(G['rt'])), (W // 2, H // 2 + int(SU * 0.08)), (255, 200, 200), font, True)
                text("Tap to return to menu", (W // 2, H // 2 + int(SU * 0.17)), (255, 255, 255), font, True)
            elif st == 'clear':
                text("LEVEL CLEAR!", (W // 2, H // 2 - int(SU * 0.08)), (60, 230, 90), big, True)
                text("KILLS %d/%d   TIME %s" % (G['kills'], G['total'], fmt_time(G['lt'])), (W // 2, H // 2 + int(SU * 0.05)), (230, 255, 230), font, True)
                text("Tap for next level", (W // 2, H // 2 + int(SU * 0.14)), (255, 255, 255), font, True)
            elif st == 'win':
                text("VICTORY!", (W // 2, H // 2 - int(SU * 0.08)), (255, 215, 60), big, True)
                line = "TOTAL TIME %s" % fmt_time(G['rt'])
                if G['new_best']:
                    line += "   NEW RECORD!"
                text(line, (W // 2, H // 2 + int(SU * 0.05)), (255, 235, 150), font, True)
                text("Hell is cleared - tap for menu", (W // 2, H // 2 + int(SU * 0.14)), (255, 255, 255), font, True)

        pygame.display.flip()
        await asyncio.sleep(0)

    pygame.quit()


asyncio.run(main())
