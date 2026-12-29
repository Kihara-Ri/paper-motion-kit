"""Twelve original three-frame scenes. Millimetres, origin at bottom left of a 145 x 105 card."""
import math
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

W, H, P = 145, 105, 1.768
INK, CREAM, RED, GOLD, MINT, NIGHT = '#0E1833', '#FFF4D6', '#FF513A', '#FFC43D', '#78DCD2', '#141B45'
BLUE, PINK, SKIN = '#0044CF', '#FF9DB0', '#FFD09A'
pdfmetrics.registerFont(TTFont('AU', '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'))


def dot(c, x, y, r, col, ry=None):
    c.setFillColor(HexColor(col))
    c.ellipse(x-r, y-(ry or r), x+r, y+(ry or r), fill=1, stroke=0)

def box(c, x, y, w, h, col, r=0):
    c.setFillColor(HexColor(col))
    c.roundRect(x, y, w, h, r, fill=1, stroke=0)

def poly(c, pts, col):
    p = c.beginPath(); p.moveTo(*pts[0])
    for q in pts[1:]: p.lineTo(*q)
    p.close(); c.setFillColor(HexColor(col)); c.drawPath(p, fill=1, stroke=0)

def line(c, pts, w, col, cap=1):
    p = c.beginPath(); p.moveTo(*pts[0])
    for q in pts[1:]: p.lineTo(*q)
    c.setLineCap(cap); c.setLineJoin(1); c.setLineWidth(w); c.setStrokeColor(HexColor(col))
    c.drawPath(p, fill=0, stroke=1)

def text(c, x, y, s, size, col, bold=0):
    t = c.beginText(); t.setFont('AU', size)
    t.setTextOrigin(x-pdfmetrics.stringWidth(s, 'AU', size)/2, y)
    t.setFillColor(HexColor(col)); t.setStrokeColor(HexColor(col))
    c.setLineWidth(bold); t.setTextRenderMode(2 if bold else 0); t.textOut(s); c.drawText(t)

def ground(c, col):
    p = c.beginPath(); p.roundRect(3, 3, 139, 99, 5); c.clipPath(p, stroke=0)
    box(c, 0, 0, W, H, col)

def hills(c, far='#4B628C', near='#0A1026'):
    poly(c, [(0,0),(0,25),(24,37),(48,26),(74,35),(100,25),(124,36),(145,28),(145,0)], far)
    poly(c, [(0,0),(0,16),(30,25),(62,15),(92,24),(120,16),(145,22),(145,0)], near)


# --- long exposure: the bare print is the exposure, the film is the shutter
def stars(c, i):
    ground(c, NIGHT)
    cx, cy = 72, 50
    for r, n, off, col in [(11,2,20,CREAM),(20,3,70,MINT),(30,4,0,GOLD),(41,5,40,PINK),(53,6,10,CREAM),(66,8,25,MINT)]:
        step = 360/n
        for k in range(n):
            a = off+step*(k+i/3)
            q = [(cx+r*math.cos(math.radians(a+step*.36*t/14)), cy+r*math.sin(math.radians(a+step*.36*t/14))) for t in range(15)]
            line(c, q, 2.6, col)
            dot(c, *q[-1], 2.7, '#FFFFFF')
    dot(c, cx, cy, 2.4, '#FFFFFF')
    hills(c)
    line(c, [(112,20),(118,33),(124,20)], 1.8, CREAM); line(c, [(118,33),(118,20)], 1.8, CREAM)
    c.saveState(); c.translate(118,35); c.rotate(145); box(c,-5,-3,11,7,CREAM,1); box(c,6,-2,5,5,RED,.8); c.restoreState()

def flight(c, i):
    ground(c, '#FFE9BE')
    dot(c, 112, 78, 13, '#FFC98F')
    for y, d, off in [(72,1,0),(38,-1,12)]:
        for k in range(-1, 4):
            c.saveState()
            x = off+72*k+24*i
            c.translate(x if d == 1 else W-x, y); c.scale(d*1.05, 1.05)
            poly(c, [(-8,0),(-13,4),(-12,-2)], INK)
            dot(c, 0, 0, 9, RED, 4.6); dot(c, 7.5, 3, 3.9, RED)
            poly(c, [(10.5,4.5),(15,2.5),(10.5,1.5)], GOLD); dot(c, 8.4, 3.8, .95, INK)
            tip = [(-7,19),(-10,3),(-5,-14)][i]
            poly(c, [(4,1.5),tip,(-5,.5)], '#A81F3D')
            c.restoreState()
    line(c, [(3,12),(142,12)], 1.2, INK)
    for x in range(12, 142, 12): line(c, [(x,12),(x,17 if x%36==0 else 15)], 1.2, INK)

def heart(c, i):
    ground(c, '#10163A')
    pts = []
    for t in range(91):
        a = math.tau*t/90
        pts.append((72.5+2.35*16*math.sin(a)**3, 59+2.35*(13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a))))
    seg = pts[30*i:30*i+31]
    for w, col in [(9,'#4A2350'),(6,'#C93B62'),(3,'#FFE3D2')]: line(c, seg, w, col)
    hx, hy = seg[-1]
    dot(c, hx, hy, 5, GOLD); dot(c, hx, hy, 3, '#FFFFFF')
    box(c, 0, 0, W, 13, '#070B1E')
    for x, col in [(24,MINT),(121,GOLD)]:
        dot(c, x, 32, 5, SKIN); box(c, x-5, 11, 10, 16, col, 3)
        for s in (-1, 1): line(c, [(x+s*4,24),(x+s*(9 if (i+(s>0))%3 else 11),(20,27,34)[(i+(s>0))%3])], 2.6, col)
        line(c, [(x-2.5,12),(x-2.5,8)], 2.8, CREAM); line(c, [(x+2.5,12),(x+2.5,8)], 2.8, CREAM)


# --- three stops, three answers
def hand(c, kind, x, y, s=1, d=1, sleeve=RED):
    c.saveState(); c.translate(x, y); c.scale(s*d, s)
    box(c, -10, -34, 20, 18, INK, 2); box(c, -8.5, -32.5, 17, 15, sleeve, 1)
    up = {'paper': [(-9,6,-15,27),(-3.5,8,-5,33),(3,8,5,33),(9,5,14,26)], 'scissors': [(-3,8,-10,33),(3,8,10,33)], 'rock': []}[kind]
    thumb = [(9,-8,20,5)] if kind == 'paper' else []
    for grow, col in [(2.8,INK),(0,SKIN)]:
        for a,b,e,f in up+thumb: line(c, [(a,b),(e,f)], 6.4+grow, col)
        g = grow/2; box(c, -12.5-g, -17-g, 25+grow, 28+grow, col, 7)
    if kind != 'paper':
        for fx in ([-9,-3,3,9] if kind == 'rock' else [6.2,0]):
            top = 10 if kind == 'rock' else 2
            line(c, [(fx,top),(fx,top-9)], 7.6, INK); line(c, [(fx,top),(fx,top-9)], 5.4, SKIN)
        line(c, [(-10,-9),(5,-6)], 8.6, INK); line(c, [(-10,-9),(5,-6)], 6.2, SKIN)
    else:
        line(c, [(-7,-4),(0,-6),(5,-12)], 1.1, '#D98A5B')
    c.restoreState()

KINDS = ('rock', 'scissors', 'paper')
def janken(c, i):
    ground(c, (MINT, GOLD, PINK)[i])
    for k in range(12):
        a, b = math.tau*k/12, math.tau*(k+.5)/12
        poly(c, [(72.5,50),(72.5+110*math.cos(a),50+110*math.sin(a)),(72.5+110*math.cos(b),50+110*math.sin(b))], ('#A6ECE4','#FFD877','#FFBFCB')[i])
    hand(c, KINDS[i], 72.5, 50, 1.25)

def duel(c, i):
    ground(c, CREAM); box(c, 0, 0, 72.5, H, '#FFB8A6'); box(c, 72.5, 0, 72.5, H, '#A9E3DE')
    left, right = KINDS[i], KINDS[2-i]
    hand(c, left, 37, 45, .95, 1, RED); hand(c, right, 108, 45, .95, -1, '#2A7C8C')
    win = {0: 108, 1: None, 2: 37}[i]
    if win:
        poly(c, [(win-10,84),(win-12,97),(win-5,91),(win,99),(win+5,91),(win+12,97),(win+10,84)], INK)
        poly(c, [(win-8.2,85.8),(win-9.4,93.2),(win-4.6,89),(win,95.6),(win+4.6,89),(win+9.4,93.2),(win+8.2,85.8)], GOLD)
    else:
        for y in (48, 56): box(c, 66, y, 13, 4, INK, 1)

def fortune(c, i):
    ground(c, '#D8332B')
    for k in range(7):
        for s in range(5): dot(c, 8+k*22+(s%2)*11, 8+s*22, 6, '#C5271F')
    box(c, 44, 7, 57, 91, INK, 2); box(c, 45.5, 8.5, 54, 88, CREAM, 1)
    text(c, 72.5, 85, '御 籤', 7, '#D8332B', .2); line(c, [(51,81.5),(94,81.5)], .8, '#D8332B')
    word = ('大吉','中吉','末吉')[i]
    text(c, 72.5, 53, word[0], 27, INK, 1); text(c, 72.5, 24, word[1], 27, INK, 1)
    # A cat reacts beside the slip.
    for x in (23, 122):
        lift = (7, 2, 0)[i]
        poly(c, [(x-11,37+lift),(x-10,52+lift),(x-3,44+lift)], CREAM); poly(c, [(x+11,37+lift),(x+10,52+lift),(x+3,44+lift)], CREAM)
        dot(c, x, 33+lift, 13, CREAM, 11.5); box(c, x-10.5, 8, 21, 23+lift, CREAM, 6)
        if i == 0:
            for s in (-1,1): line(c, [(x+s*5-2.3,34+lift),(x+s*5,36.5+lift),(x+s*5+2.3,34+lift)], 1.3, INK)
        elif i == 1:
            for s in (-1,1): dot(c, x+s*5, 35+lift, 1.7, INK)
        else:
            for s in (-1,1): line(c, [(x+s*7,34.2),(x+s*3,36)], 1.3, INK)
            dot(c, x+9, 40, 1.6, MINT, 2.6)
        line(c, [(x-3,29+lift+(1 if i==0 else -1 if i==2 else 0)),(x,28+lift),(x+3,29+lift+(1 if i==0 else -1 if i==2 else 0))], 1.2, INK)
        if i == 0:
            for s in (-1,1): line(c, [(x+s*8,24+lift),(x+s*14,42+lift)], 4.5, CREAM)


# --- deliberate tilt
def fan(c, x, y, s, phase, col, skin):
    c.saveState(); c.translate(x, y); c.scale(s, s)
    hop = (0, 3.2, 1.2)[phase]
    box(c, -3.6, -7+hop, 7.2, 10.5, col, 2.2)
    for d in (-1, 1):
        line(c, [(d*3,1.4+hop),(d*(5.6,5.2,7.6)[phase],(-4,9.5,2.6)[phase]+hop)], 2.3, col)
    dot(c, 0, 6.2+hop, 3.3, skin)
    dot(c, 0, 5.1+hop, .7, INK, (.3,1,.6)[phase])
    c.restoreState()

SHIRTS = (RED, GOLD, MINT, CREAM, PINK)
def crowd(c, i):
    ground(c, '#24336B')
    for r in range(6):
        y = 88-16*r
        box(c, 0, y-14, W, 7, ('#1A2654','#2E4080')[r%2])
        for k in range(10):
            x = 16+13.6*k+(r%2)*6.8
            if x < 136: fan(c, x, y, .8, i, SHIRTS[(k*2+r*3)%5], (SKIN,'#C98556','#8A5638')[(k+2*r)%3])
    phase_strip(c, i)

def wave(c, i):
    ground(c, '#24336B')
    for r in range(3):
        y = 77-31*r
        box(c, 0, y-23, W, 12, ('#1A2654','#2E4080')[r%2])
        for k in range(8):
            fan(c, 14+16.8*k, y, 1.45, (i-k)%3, SHIRTS[(k*2+r*3)%5], (SKIN,'#C98556','#8A5638')[(k+2*r)%3])

def shoal(c, i):
    ground(c, '#0B4A78')
    for r in range(8):
        y = 95-12.4*r
        for k in range(-1, 7):
            x = 20+27*k+9*i
            col = (GOLD, RED, MINT, CREAM)[(r)%4]
            t = (-2.6, 0, 2.6)[i]
            poly(c, [(x-6,y),(x-12,y+4+t),(x-10.5,y+t*.6),(x-12,y-4+t)], col)
            dot(c, x, y, 7.6, col, 4); dot(c, x+4, y+1, 1, INK)
            line(c, [(x+.5,y+2.2),(x-.6,y),(x+.5,y-2.2)], .8, INK)
    phase_strip(c, i)

def phase_strip(c, i):
    box(c, 3, 3, 8, 99, ('#E72525', '#0076EA', '#FFCA00')[i])


# --- extras
def torch(c, i):
    ground(c, '#090D20')
    tx, ty = 72.5, 13
    ax = (25, 72.5, 120)[i]
    poly(c, [(tx-3,ty+7),(ax-22,72),(ax+22,72),(tx+3,ty+7)], '#FFE08A'); dot(c, ax, 72, 22, '#FFE08A')
    if i == 0:
        poly(c, [(12,60),(36,60),(36,72)], '#FF9F1C'); dot(c, 29, 63.5, 1.7, '#D97706'); dot(c, 23, 62, 1.1, '#D97706')
        dot(c, 24, 76, 7, '#7C8296', 5); dot(c, 31, 79, 4.3, '#7C8296'); dot(c, 29, 84, 3, '#7C8296'); dot(c, 33, 80, .9, INK); dot(c, 35.4, 78.3, .9, RED)
        line(c, [(17,75),(11,78),(9,73)], 1.2, '#7C8296')
    elif i == 1:
        poly(c, [(61,72),(60,91),(70,83)], INK); poly(c, [(84,72),(85,91),(75,83)], INK); dot(c, 72.5, 73, 13.5, INK, 12)
        for s in (-1,1): dot(c, 72.5+s*5.5, 75, 4, CREAM); dot(c, 72.5+s*5.5, 75, 1.2, INK)
        poly(c, [(70.5,70),(74.5,70),(72.5,67.5)], PINK)
    else:
        box(c, 109, 58, 22, 22, '#FFFFFF', 0); dot(c, 120, 79, 11, '#FFFFFF')
        for k in range(3): dot(c, 112.7+7.3*k, 58, 3.7, '#FFFFFF')
        for s in (-1,1): dot(c, 120+s*4, 79, 1.7, INK, 2.5)
        dot(c, 120, 71.5, 2.4, INK, 3.2)
    c.saveState(); c.translate(tx, ty); c.rotate((35,0,-35)[i]); box(c, -3.2, -8, 6.4, 13, RED, 1); box(c, -5, 4, 10, 5, CREAM, 1); c.restoreState()

def sign(c, x, y, jp, en):
    box(c, x-26, y, 52, 21, CREAM, 2); box(c, x-26, y+6.8, 52, 1.8, '#8DC63F')
    text(c, x, y+10.2, jp, 9, INK, .35); text(c, x, y+1.8, en, 3.6, INK, .1)

def ueno(c, i):
    ground(c, '#FFC2CC')
    for x in (12, 27, 118, 133):
        line(c, [(x,20),(x,102)], 4.6, '#4FA66B', 0)
        for y in (38,58,78): line(c, [(x-2.3,y),(x+2.3,y)], 1, '#2B6B45', 0)
    sign(c, 72.5, 77, '上 野 駅', 'UENO')
    box(c, 0, 0, W, 21, '#5BB878')
    for k in range(-1, 9): line(c, [(24*k-8*i+10,12),(24*k-8*i+16,12)], 2, '#2B6B45')
    c.saveState(); c.translate(72.5, 46); c.rotate(-120*i)
    for s in (-1,1):
        dot(c, s*17, 15.5, 7, INK)
        dot(c, s*20, -9, 6.6, INK, 8.5); dot(c, s*10, -21, 7.5, INK, 6)
    dot(c, 0, 0, 25, INK); dot(c, 0, 0, 23.3, '#FFFDF6')
    for s in (-1,1):
        c.saveState(); c.translate(s*8.5, 5); c.rotate(-s*28); dot(c, 0, 0, 4.4, INK, 6); c.restoreState()
        dot(c, s*8, 6, 1.6, '#FFFFFF'); dot(c, s*14.5, -5, 3, PINK, 2)
    dot(c, 0, -1.5, 2.8, INK, 2)
    line(c, [(-4,-7),(-2,-8.6),(0,-6.5),(2,-8.6),(4,-7)], 1.2, INK)
    c.restoreState()

def shibuya(c, i):
    ground(c, '#3A2C78')
    for x,w,h,col in [(3,24,70,'#5A48A8'),(27,18,52,'#4C3B94'),(100,20,60,'#5A48A8'),(120,22,76,'#4C3B94')]:
        box(c, x, 20, w, h, col)
        for a in range(int(w//7)):
            for b in range(int(h//11)): box(c, x+3+a*7, 27+b*11, 3.6, 5, (GOLD,PINK,MINT)[(a+b+i)%3] if (a*3+b)%2 else '#2A1F5C')
    sign(c, 72.5, 78, '渋 谷 駅', 'SHIBUYA')
    box(c, 0, 0, W, 24, '#23233A')
    for k in range(9): poly(c, [(4+17*k,4),(13+17*k,4),(15+17*k,20),(7+17*k,20)], '#F2F2F2')
    for k in range(-1, 7):
        x = 30*k+10*i+5
        if 45 < x < 100: continue
        dot(c, x, 41, 3.4, INK); box(c, x-3.2, 25, 6.4, 13, (RED,MINT,GOLD)[k%3], 2)
        a = (3.6, 0, -3.6)[i]
        for s in (-1,1): line(c, [(x,26),(x+s*a,15)], 2.2, INK)
    box(c, 50, 9, 45, 12, '#8B8FA8', 1.5)
    D = '#E8A04C'
    line(c, [(60,26),(51,(33,41,47)[i]),((44,46,54)[i],(35,49,55)[i])], 5.6, D)
    dot(c, 69, 32, 12.5, D, 12.5); box(c, 72, 21, 12, 26, D, 5); box(c, 78, 21, 5, 18, CREAM, 2.5)
    poly(c, [(68,58),(68,70),(76,63)], D); poly(c, [(86,58),(87,70),(79,63)], D)
    dot(c, 77.5, 54, 11.5, D, 10.5); dot(c, 81, 50, 7, CREAM, 5.4); dot(c, 84.5, 52.5, 2.1, INK, 1.6)
    if i == 2: line(c, [(76,57.5),(77.8,59.2),(79.6,57.5)], 1.2, INK)
    else: dot(c, 78, 57.5, 1.4, INK)
    poly(c, [(80,47.5),(85,47.5),(82.5,43.5-(i==2)*2)], RED)
    line(c, [(68,42.5),(84,42.5)], 2.4, RED)

CARDS = [('01','stars','长曝光星轨',stars,0),('02','flight','连续摄影',flight,0),('03','heart','光绘爱心',heart,0),
 ('04','janken','石头剪刀布',janken,0),('05','duel','左右互搏',duel,0),('06','fortune','抽签',fortune,0),
 ('07','crowd','斜膜人浪',crowd,1),('08','wave','正膜人浪',wave,0),('09','shoal','斜膜鱼群',shoal,1),
 ('10','torch','手电筒',torch,0),('11','ueno','上野站',ueno,0),('12','shibuya','涩谷站',shibuya,0)]
