"""Sixteen colour cards redrawn from the project's earlier artwork. Same coordinates as art.py."""
import math
from art import (INK, CREAM, RED, GOLD, MINT, PINK, SKIN, NIGHT, W, H, dot, box, poly, line, text, ground, sign)

def rot(x, y, a):
    a = math.radians(a); return x*math.cos(a)-y*math.sin(a), x*math.sin(a)+y*math.cos(a)

def spark(c, x, y, r, col):
    poly(c, [(x-r,y),(x-r*.2,y+r*.2),(x,y+r),(x+r*.2,y+r*.2),(x+r,y),(x+r*.2,y-r*.2),(x,y-r),(x-r*.2,y-r*.2)], col)

def burst(c, x, y, r0, r1, n, w, cols, off=0):
    for k in range(n):
        a = math.tau*k/n+off
        line(c, [(x+r0*math.cos(a),y+r0*math.sin(a)),(x+r1*math.cos(a),y+r1*math.sin(a))], w, cols[k%len(cols)])

def curve(c, pts, col):          # pts: start, then cubic segments
    from reportlab.lib.colors import HexColor
    p = c.beginPath(); p.moveTo(*pts[0])
    for s in pts[1:]: p.curveTo(*s)
    p.close(); c.setFillColor(HexColor(col)); c.drawPath(p, fill=1, stroke=0)

def bird(c, x, y, s, wing=0, d=1):
    c.saveState(); c.translate(x,y); c.scale(s*d,s)
    poly(c, [(-9,0),(-18,5),(-16,-4)], INK); dot(c,0,0,12,RED,8.5); dot(c,9,6,6.6,RED)
    poly(c, [(14.5,8.5),(21,5.5),(14.5,3.5)], GOLD); dot(c,10.5,7.5,1.7,INK)
    poly(c, [(4,2),[(-8,-4),(-10,16),(-12,5)][wing],(-5,-2)], '#A81F3D'); c.restoreState()

def camera(c, x, y, s, press=0, body=CREAM):
    c.saveState(); c.translate(x,y); c.scale(s,s)
    box(c,-24,20,15,8-press*3,INK,1); box(c,-22.5,20,12,6.5-press*3,RED,1)
    box(c,-34,-22,68,44,INK,5); box(c,-31.5,-19.5,63,39,body,3.5); box(c,-31.5,-19.5,63,15,'#2A6F85',3)
    box(c,17,10,11,6,INK,1)
    for k,col in enumerate((RED,GOLD,MINT)): box(c,-28+k*3.6,-17,3.6,14,col)
    dot(c,0,0,17,INK); dot(c,0,0,14.6,MINT); dot(c,0,0,11.5,INK); c.restoreState()


def train(c, i):                 # E235: silver body, whole green doors, black face fading to green in dots
    GREEN, STEEL, SHADE, GLASS = '#86CC2E', '#DCE3E4', '#BAC6CB', '#1D3047'
    at = lambda X, Y, z: (-30+X/z, 50+Y/z)                       # one vanishing point, face at z = 1
    ground(c, '#8FE0DA')
    dot(c, 88, 86, 12, CREAM)
    for k in range(-1, 8):                                      # far city slides left
        x = 27*k-9*i
        box(c, x, 30, 15, 50, '#63BFC2'); box(c, x+15, 30, 12, 39, '#4DAAB3')
        for a in range(2):
            for b in range(6): box(c, x+3+a*6, 40+b*6.4, 3, 3.2, CREAM)
    poly(c, [(0,0),(0,38),(145,38),(145,0)], '#776F8A')
    for z0 in range(16, 0, -1):                                 # sleepers run away from us on both tracks
        z = .42+.24*(z0+i/3); t = .1
        for X0, X1 in ((20,77),(98,157)):
            poly(c, [at(X0,-33,z),at(X1,-33,z),at(X1,-33,z+t),at(X0,-33,z+t)], '#D9C3A0')
    for X in (36, 60, 108, 146):
        poly(c, [at(X-1.3,-32,.45),at(X+1.3,-32,.45),at(X+1.3,-32,6),at(X-1.3,-32,6)], INK)
    for k in range(5, -1, -1):                                  # masts beyond the train
        z = 1.02+.5*(k+i/3); w = 6/z
        (x, y) = at(196, -33, z); top = 50+62/z
        box(c, x-w/2, y, w, top-y, INK); line(c, [(x,top-9/z),(x-34/z,top-3/z)], 2.2/z, INK)
    line(c, [at(162,59,1), at(162,59,6)], 1, INK)
    # side
    L, T, B = 102, 34, -18
    D = lambda m: 1+m/12                                        # metres back from the face
    side = lambda a, b, lo, hi, col: poly(c, [at(L,lo,D(a)),at(L,hi,D(a)),at(L,hi,D(b)),at(L,lo,D(b))], col)
    under = lambda X, a, b, lo, hi, col: poly(c, [at(X,lo,D(a)),at(X,hi,D(a)),at(X,hi,D(b)),at(X,lo,D(b))], col)
    wheel = lambda X, m, rad, col: poly(c, [at(X, -24.5+rad*math.sin(math.tau*q/40), D(m+rad/17.5*math.cos(math.tau*q/40))) for q in range(40)], col)
    poly(c, [at(103,-32.6,1),at(152,-32.6,1),at(152,-32.6,6),at(103,-32.6,6)], '#453F5E')    # shade under the floor
    for X in (108, 146): poly(c, [at(X-1.3,-32,1),at(X+1.3,-32,1),at(X+1.3,-32,6),at(X-1.3,-32,6)], '#A9BAC4')
    under(146, 0, 60, -24, -15, INK)
    for m in (25.2, 23.1, 17.7, 15.6, 5.3, 3.2): wheel(146, m, 7.5, INK)
    for a in (23.1, 15.6, 3.2):                                 # bogies: wheels stand on the near rail
        for m in (a+2.1, a):
            wheel(110.5, m, 7.5, INK); wheel(108, m, 7.5, '#C3D0D6'); wheel(108, m, 5.7, '#77879A')
        under(105, a-.62, a+2.72, -25.6, -19, INK)              # one side frame ties both axles together
        under(105, a-.5, a+2.6, -24.6, -20, '#56657D')
        for m in (a, a+2.1): under(104, m-.27, m+.27, -27.4, -20, INK); under(104, m-.16, m+.16, -26.4, -20, '#C3D0D6')
    for a, b in ((7, 9.6), (10.1, 13.9), (27, 31)): under(103, a, b, -27, -17, INK)
    side(0, 1.3, -30, -15, INK); side(0, 60, -21.4, -15, INK)
    side(0, 60, B-1.2, T+1.6, INK)
    for m in (7, 27.4): side(m, m+5.6, T, T+6.4, INK); side(m+.3, m+5.3, T+1.6, T+5.2, '#A9BAC4')
    for car in range(3):
        s = 20.4*car; f = car == 0
        side(s, s+19.9, B, T, STEEL); side(s, s+19.9, B, 2, SHADE); side(s, s+19.9, T-4, T, '#F6F8F4')
        doors = (3.0, 7.7, 12.4, 17.1) if f else (1.6, 6.6, 11.6, 16.6)
        doors = [s+d for d in doors]
        for d in doors:
            side(d-.14, d+1.64, B, T-3.4, INK); side(d, d+1.5, B+.6, T-4.2, GREEN)
            side(d+.7, d+.8, B+.6, T-4.2, INK)
            for u in (d+.16, d+.96): side(u, u+.4, 3, 23, GLASS)
        gaps = [(a+2.0, b-.5) for a, b in zip(doors, doors[1:])]
        for a, b in gaps: side(a, b, 4, 23, INK); side(a+.14, b-.14, 5.2, 21.8, GLASS)
        if f: side(1.0, 2.3, 5, 23, INK); side(1.15, 2.15, 6.2, 21.8, GLASS)
    # face
    x0, y0, w, h = 72, 32, 52, 53.5
    box(c, x0+5, 85, 42, 3.4, INK, 1.6)
    box(c, x0-.8, 19.5, w+1.6, 18, INK, 3); box(c, x0+6, 22, w-12, 4, '#3B4663', 1.5)
    box(c, x0+w/2-5, 25.5, 10, 6, '#7D8A9C', 1)
    box(c, x0-1.2, y0-1.2, w+2.4, h+2.4, INK, 9.4)
    box(c, x0, y0, w, h, GREEN, 8.4)
    c.saveState(); p = c.beginPath(); p.roundRect(x0+2.4, y0+2.4, w-4.8, h-4.8, 6.4); c.clipPath(p, stroke=0)
    box(c, x0, 42, w, 50, '#0B1020')
    for r in range(6):                                          # halftone: green dots shrink upwards
        for q in range(-1, 15):
            dot(c, x0+4*q+2*(r%2), 40.2+r*2.35, 2.35-.31*r, GREEN)
    c.restoreState()
    box(c, x0+5, 55, w-10, 19.6, '#2B4C66', 1.6)                # windscreen, driver and reflections
    poly(c, [(x0+30,55),(x0+39,74.6),(x0+43,74.6),(x0+34,55)], '#4F8298')
    dot(c, x0+15, 65.2, 3.5, SKIN); box(c, x0+9, 55, 12, 7.2, '#16264A', 1.6)
    box(c, x0+11.2, 66.6, 7.6, 2.8, '#16264A', 1); box(c, x0+11, 66.3, 9.4, 1, INK); box(c, x0+14, 58.6, 2, 3.6, '#FFFFFF')
    line(c, [(x0+24,55.6),(x0+15,57.6)], .7, INK); line(c, [(x0+40,55.6),(x0+31,57.6)], .7, INK)
    for x in (x0+8, x0+w-8): dot(c, x, 79, 3.1, '#FFE9A0'); dot(c, x, 79, 1.9, '#FFFFFF')
    text(c, x0+w/2, 77.6, '上野・池袋', 5.1, '#FFFFFF', .2); box(c, x0+w/2-12.5, 75.9, 25, .7, GREEN)
    # line sign
    box(c, 7, 78, 55, 20, INK, 2.6); box(c, 7.9, 78.9, 53.2, 18.2, '#FFFFFF', 1.8)
    box(c, 9.6, 80.8, 14.4, 14.4, GREEN, 2.4); box(c, 11.4, 82.6, 10.8, 10.8, '#FFFFFF', 1); text(c, 16.8, 85.4, 'JY', 7.4, INK, .4)
    text(c, 42.6, 86.8, '山手線', 11, INK, .4); text(c, 42.6, 81, 'Yamanote Line', 4.6, INK, .1)

def sumo(c, i):
    ground(c, GOLD); dot(c, 72, 52, 47, '#FF7A48')
    j = 3 if i == 2 else 0
    c.saveState(); c.translate(0, j)
    box(c, 10, 14, 125, 48, '#A0463C')
    for x in (26, 119):
        dot(c, x, 42, 13, CREAM); box(c, x-13, 14, 26, 28, CREAM); dot(c, x, 42, 10.6, INK); box(c, x-10.6, 14, 21.2, 28, INK)
        line(c, [(x,15),(x,52)], 1.4, '#C9694F')
    poly(c, [(2,60),(22,76),(123,76),(143,60)], INK)
    box(c, 45, 77, 55, 21, CREAM, 2); box(c, 45, 83.8, 55, 1.8, GOLD); text(c, 72.5, 87.2, '両 国 駅', 9, INK, .35); text(c, 72.5, 78.8, 'RYOGOKU', 3.6, INK, .1)
    c.restoreState()
    box(c, 0, 0, W, 16, CREAM); dot(c, 72.5, 13, 62, '#D9704B', 9); dot(c, 72.5, 13, 57, '#F0B77C', 7)
    # crouch, high leg, stamp
    lean, by = (0, 13, 0)[i], (34, 38, 31)[i]
    right = [[(9,-6),(25,-7),(22,-19)], [(9,-5),(28,-3),(43,5)], [(9,-6),(30,-5),(29,-16)]][i]
    c.saveState(); c.translate(72.5-(4 if i==1 else 0), by); c.rotate(lean)
    a, b = rot(-24, -7, -lean), rot(-21, 14.5-by, -lean)
    arms = [[(16,13),(29,4),(24,-4)], [(16,16),(31,22),(32,34)], [(16,15),(31,20),(33,31)]][i]
    left = [[(-16,13),(-29,4),(-24,-4)], [(-16,15),(-30,12),(-33,1)], [(-16,15),(-31,20),(-33,31)]][i]
    for col, g in ((INK,3.4),(SKIN,0)):
        line(c, [(-9,-6),a,b], 12+g, col); line(c, right, 12+g, col)
        line(c, arms, 8.5+g, col); line(c, left, 8.5+g, col)
        dot(c, 0, 8, 22+g/2, col, 18+g/2)
    dot(c, 0, 30, 12.6, INK, 11.6); dot(c, 0, 28, 10.6, SKIN, 9.6); dot(c, 0, 41, 4.6, INK, 3)
    for s in (-1,1):
        line(c, [(s*6.4,32.6),(s*2.6,31.4 if i==2 else 32.6)], 1.5, INK); dot(c, s*4.2, 28.6, 1.25, INK)
        dot(c, s*7, 25, 2, PINK, 1.3)
    if i == 2: dot(c, 0, 23, 2.6, INK, 2)
    else: line(c, [(-2,23.6),(2,23.6)], 1.3, INK)
    box(c, -21, -10, 42, 9, INK, 3); box(c, -19, -8.4, 38, 5.6, RED, 2); poly(c, [(-7,-5),(7,-5),(3.5,-16),(-3.5,-16)], RED)
    c.restoreState()
    if i == 2:
        for s in (-1,1):
            for k in range(3): dot(c, 72.5+s*(43+8*k), 13+5*k%7, 4.6-k, CREAM)
            line(c, [(72.5+s*40,26),(72.5+s*49,33)], 2.6, INK); line(c, [(72.5+s*43,20),(72.5+s*55,23)], 2.6, INK)

def snow(c, i):
    ground(c, '#6CC3CE'); dot(c, 108, 80, 14, RED)
    poly(c, [(0,46),(0,70),(20,82),(46,62),(88,71),(115,59),(145,81),(145,46)], '#2F7D99')
    poly(c, [(0,46),(23,64),(34,62),(61,95),(72,80),(77,82),(105,57),(121,66),(145,52),(145,46)], '#FFFEF1')
    poly(c, [(61,95),(55,75),(62,78),(47,55),(74,64),(71,59),(94,54),(77,79),(71,77)], '#8FD0E0')
    box(c, 0, 0, W, 44, '#0D2542')
    for x, h in [(6,27),(17,20),(128,20),(139,29)]: poly(c, [(x-9,44),(x,44+h),(x+9,44)], '#0D2542')
    for x in (20, 55, 90, 125): box(c, x, 38, 5, 14, '#24476B')
    box(c, 0, 49, W, 3.6, INK)
    for k in range(-1, 6):
        x = 30*k+10*i
        box(c, x, 52.6, 28.6, 12.5, RED, 2.5); box(c, x+1, 61.5, 26.6, 2.2, CREAM, 1)
        for u in range(3): box(c, x+3.4+8*u, 55, 5.4, 4.8, INK, .8)
        line(c, [(x+27,55),(x+32,55)], 1.6, INK)
        box(c, x+2, 31, 24, 5, '#8E3140', 2)
    for r,(y,w,col) in enumerate([(26,20,MINT),(19,26,CREAM),(12,18,MINT),(6,24,CREAM)]):
        for k in range(-1, 5): d = 1 if r%2 else -1; box(c, 42*k+r*11+d*14*i, y, w, 2.6, col, 1.3)
    for k in range(9):
        for j in range(-1, 5): dot(c, 8+16.4*k+(j%2)*7, 101-14*(j+i/3)-(k%3)*4, 1.5, '#FFFFFF')

def fox(c, i):
    ground(c, '#33276B')
    for k,(x,y) in enumerate([(14,88),(78,86),(104,92),(128,80),(120,20),(92,14),(133,30)]): spark(c, x, y, (6,4,2.6)[(i+k)%3], MINT)
    for y in (31, 66): line(c, [(80,y),(145,y)], 1.8, '#8B63B0')
    curve(c, [(26,16),(2,14,-2+4*i,40,10+3*i,56),(22,52,30,40,34,28),(34,22,30,16,26,16)], RED)
    poly(c, [(10+3*i,57),(4+2*i,42),(12+2*i,46),(16+2*i,40),(20+2*i,48)], CREAM)
    dot(c, 43, 30, 18, RED, 20); dot(c, 49, 27, 10, CREAM, 14)
    for x in (34, 54): box(c, x-8, 9, 18, 7, INK, 3.5)
    e = (0, 1.5, -2)[i]
    for x in (28, 54): poly(c, [(x-9,66),(x-6,94+e),(x+12,72)], RED); poly(c, [(x-4.5,70),(x-3.4,85+e),(x+6,73)], INK)
    dot(c, 44, 58, 23, RED, 21)
    low = (40, 32, 50)[i]
    if i < 2:
        poly(c, [(44,54),(74,56),(72,low+2),(50,low)], '#7A1530'); dot(c, 59, low+4, 8, PINK, 3)
        poly(c, [(40,54),(48,low-5),(72,low-3),(74,low+2),(52,low+3)], CREAM)
    else: poly(c, [(40,54),(50,44),(74,47),(75,52)], CREAM); dot(c, 48, 46, 7, CREAM, 6)
    poly(c, [(38,54),(77,53),(77,59),(58,64)], CREAM); dot(c, 77, 60, 4, INK)
    if i == 2: line(c, [(48,65),(52,68),(56,65)], 2.2, INK)
    else: dot(c, 52, 67, 3.8, INK); dot(c, 53.2, 68.4, 1.2, '#FFFFFF')
    dot(c, 39, 56, 4.6, '#FF9E7C', 3)
    for j in range(5):
        x = 92+27*j-9*i-9
        if (62,62,80)[i] < x < 150: dot(c, x, 48.5, 6.4, GOLD); dot(c, x-1.8, 50.6, 1.7, CREAM)
    if i == 2: burst(c, 77, 59, 9, 16, 4, 2.4, [GOLD], .1)

def cake(c, i):
    ground(c, (NIGHT, NIGHT, '#6A2C70')[i])
    if i == 2:
        for k in range(26):
            x, y = 8+(k*37)%131, 14+(k*53)%84
            c.saveState(); c.translate(x,y); c.rotate(k*47); box(c,-2.4,-1.1,4.8,2.2,(RED,GOLD,MINT,CREAM,PINK)[k%5]); c.restoreState()
        text(c, 72.5, 86.5, '生日快乐', 12, CREAM, .5)
    dot(c, 72.5, 15, 50, MINT, 5)
    box(c, 34, 16, 77, 24, RED, 4); box(c, 46, 38, 53, 19, PINK, 4)
    for x0, y, n, col in [(34,37,7,CREAM),(46,55,5,CREAM)]:
        box(c, x0, y-3, n*11 if n==7 else 53, 6, col, 3)
        for k in range(n): dot(c, x0+5.5+k*(10.6 if n==5 else 11), y-3, 4, col, 4.4)
    for k in range(6): dot(c, 41+12.6*k, 23, 2.4, GOLD)
    for k, x in enumerate((57, 72.5, 88)):
        box(c, x-2.4, 57, 4.8, 13, (MINT,GOLD,MINT)[k], 1)
        if i < 2:
            t = (0, 7)[i]
            dot(c, x+t*.4, 77, 10.5, '#4A3A63')
            curve(c, [(x-4,74),(x-4,79,x+t*.5-2,82,x+t,87-t*.5),(x+t*.6+4,81,x+4.5,78,x+4,74),(x+4,69,x-4,69,x-4,74)], GOLD)
            dot(c, x+t*.15, 74, 2, CREAM, 3)
        else: line(c, [(x,72),(x-2,74),(x+2,77),(x,80)], 1.8, CREAM)
    if i == 1:
        for y, w in [(80,20),(74,26),(68,18)]: line(c, [(10,y),(10+w,y)], 2.4, MINT)
    dot(c, 60, 47, 1.9, INK) if i < 2 else line(c, [(57.5,46),(60,48.5),(62.5,46)], 1.5, INK)
    dot(c, 85, 47, 1.9, INK) if i < 2 else line(c, [(82.5,46),(85,48.5),(87.5,46)], 1.5, INK)
    dot(c, 72.5, 44, (2,3,3.6)[i], INK, (1,3,2.6)[i])

def wink(c, i):
    ground(c, PINK)
    if i == 2: burst(c, 72.5, 47, 50, 95, 18, 5, ['#FFC1CD'])
    camera(c, 72.5, 46, 1.5, press=(i==2)*1, body=RED)
    x, y = 72.5, 46
    dot(c, x, y, 24, INK); dot(c, x, y, 21.5, MINT); dot(c, x, y, 18.5, GOLD if i == 0 else CREAM)
    if i == 0:
        line(c, [(x-12,y+1),(x-6,y-4),(x,y-5.5),(x+6,y-4),(x+12,y+1)], 2.8, INK)
        for a in (-9,0,9): line(c, [(x+a,y-4+abs(a)*.25),(x+a*1.25,y-9.5+abs(a)*.25)], 2, INK)
    else:
        dot(c, x, y, 11.5, INK); dot(c, x, y, 8.5, '#2D8794'); dot(c, x, y, 5, INK); dot(c, x+4, y+4.5, 3, '#FFFFFF')
        if i == 1:
            pts = [(x+18.5*math.cos(math.radians(a)), y+18.5*math.sin(math.radians(a))) for a in range(0,181,9)]
            poly(c, pts, GOLD); line(c, [(x-18.5,y),(x+18.5,y)], 2.8, INK)
    if i == 2: spark(c, 116, 86, 15, GOLD); spark(c, 116, 86, 8, '#FFFFFF')

def balloon(c, i):
    ground(c, CREAM)
    for sx in (-1,1):
        for sy in (-1,1):
            x, y = 72.5+sx*62, 52.5+sy*42; line(c, [(x,y-sy*11),(x,y),(x-sx*11,y)], 3, INK)
    if i < 2:
        x, y, s = ((94,34,.85),(72.5,54,1.15))[i]
        line(c, [(x,y-21*s),(x+3,y-28*s),(x-2,y-34*s)], 1.6, INK)
        poly(c, [(x-4*s,y-24*s),(x+4*s,y-24*s),(x,y-18*s)], RED); dot(c, x, y, 17*s, RED, 21*s)
        dot(c, x-6*s, y+8*s, 3.4*s, '#FFB3A6', 5.4*s)
        if i:
            for sx in (-1,1):
                for sy in (-1,1): u, v = x+sx*29, y+sy*31; line(c, [(u,v-sy*8),(u,v),(u-sx*8,v)], 3, '#2BA58F')
        else:
            for k in range(3): line(c, [(x-14+14*k,y-26-3*(k%2)),(x-14+14*k,y-19-3*(k%2)) if k!=1 else (x,y-27)], 1.4, '#C9B98C')
    else:
        burst(c, 72.5, 52, 31, 41, 14, 4, [RED,GOLD,'#2BA58F'])
        for k in range(8):
            a = math.tau*k/8+.2; x, y = 72.5+50*math.cos(a), 52+36*math.sin(a)
            poly(c, [(x-4,y-2),(x+4,y-1),(x+1,y+4)], RED)
        text(c, 72.5, 53, '生日', 23, INK, 1); text(c, 72.5, 28, '快乐', 23, INK, 1)

def aperture(c, i):
    ground(c, MINT)
    for k,(x,y) in enumerate([(14,86),(131,86),(14,19),(131,19)]): spark(c, x, y, (8,5.5,3.5)[(i+k)%3], INK)
    cx, cy = 72.5, 52.5
    dot(c,cx,cy,47,INK); dot(c,cx,cy,44,CREAM); dot(c,cx,cy,41.5,INK)
    for k in range(24):
        a = math.tau*k/24; line(c, [(cx+42.7*math.cos(a),cy+42.7*math.sin(a)),(cx+43.6*math.cos(a),cy+43.6*math.sin(a))], .8, INK)
    dot(c,cx,cy,38,'#FFE3B8')
    for k in range(6):
        a = math.tau*k/6; dot(c, cx+11*math.cos(a), cy+11*math.sin(a), 8.6, RED)
    dot(c,cx,cy,7,GOLD)
    r, off = ((31,0),(17,25),(5,50))[i]
    v = [(cx+r*math.cos(math.radians(off+60*k)), cy+r*math.sin(math.radians(off+60*k))) for k in range(6)]
    o = lambda a: (cx+38*math.cos(math.radians(a)), cy+38*math.sin(math.radians(a)))
    for k in range(6):
        a = off+60*k
        poly(c, [v[k]]+[v[(k+1)%6]]+[o(a+60+t) for t in range(48,-13,-6)], ('#22365E','#35507F')[k%2])
        line(c, [v[k], o(a+48)], 1.3, MINT)

def sunset(c, i):
    ground(c, ('#7FDDEB','#FF9A62','#2B2160')[i])
    sun = ((106,80,15,GOLD),(106,45,19,CREAM),(106,78,12,CREAM))[i]
    if i == 2:
        for k,(x,y) in enumerate([(16,88),(40,78),(62,92),(80,72),(130,90),(133,62)]): spark(c, x, y, 4-(k%2), GOLD)
    dot(c, *sun[:3], sun[3])
    if i == 2: dot(c, 111, 81, 10.5, '#2B2160')
    if i == 0:
        for x,y in ((20,86),(60,92)): box(c, x, y, 20, 4.6, '#FFFFFF', 2.3); box(c, x+5, y+3, 10, 4.6, '#FFFFFF', 2.3)
    box(c, 0, 0, W, 42, ('#2C8EA6','#8B3F6B','#141B45')[i])
    for k in range(5):
        w = (30-5*k); d = (-3,3,0)[(k+i)%3]; box(c, 106-w/2+d, 35-7*k, w, 3, sun[3], 1.5)
    poly(c, [(0,0),(0,26),(34,24),(68,12),(80,0)], INK)
    for x in (22, 38, 54): line(c, [(38,48),(x,18)], 4, INK)
    c.saveState(); c.translate(38,56); c.rotate((9,-5,9)[i])
    box(c,-19,-8,34,20,INK,3); poly(c, [(15,-3),(27,-8),(27,12),(15,7)], INK); dot(c,-9,17,8,INK); dot(c,7,17,8,INK)
    for u in (-9,7):
        dot(c,u,17,5.4,(RED,GOLD,MINT)[i])
        for q in range(3): a = math.radians(40*i+120*q); line(c, [(u,17),(u+5*math.cos(a),17+5*math.sin(a))], 1.6, INK)
    dot(c,-13,2,2.6,RED if i != 1 else '#6B2230'); c.restoreState()

def reel(c, i):
    ground(c, GOLD); box(c, 0, 11, W, 83, INK)
    for y in (15, 83):
        for k in range(-1, 14): box(c, 12*k+4*i, y, 7, 7, CREAM, 1.4)
    for k in range(3):
        x = 5.5+46*k; q = (i+k) % 3
        box(c, x, 27, 42, 51, (MINT,PINK,'#FFB347')[k], 2.5); box(c, x, 27, 42, 11, ('#2C8E8C','#B44B6E','#C9572B')[k], 2.5)
        bx, by = x+20, 54+(0,5,2)[q]
        D = CREAM
        legs = [((-11,-13),(10,-13)),((-18,-7),(18,-7)),((-3,-13),(3,-13))][q]
        for lx, (ex, ey) in zip((-8,8), legs):
            for z in (0, 3): line(c, [(bx+lx,by-3),(bx+ex+z,by+ey)], 3, INK if z else D)
        line(c, [(bx-11,by+2),(bx-17,by+(9,5,12)[q])], 3, D)
        box(c, bx-12, by-5, 24, 10, D, 5); dot(c, bx+13, by+7, 6, D); box(c, bx+13, by+3, 8, 5.5, D, 2.5)
        poly(c, [(bx+8,by+10),(bx+(3,1,4)[q],by+(3,10,5)[q]),(bx+11,by+7)], RED); dot(c, bx+14.5, by+8.5, 1.2, INK); dot(c, bx+20.5, by+7, 1.4, INK)

def polaroid(c, i):
    ground(c, '#BDEEDD'); dot(c, 122, 84, 11, GOLD)
    line(c, [(84,34),(112,39),(145,50)], 5, '#33675F'); line(c, [(132,46),(138,58)], 3.4, '#33675F'); dot(c, 139, 61, 4.6, '#4FA66B', 3)
    if i:
        y = (52, 70)[i-1]
        c.saveState(); c.translate(43, y); c.rotate((0,6)[i-1])
        box(c, -21, -20, 42, 48, INK, 1.5); box(c, -19.5, -18.5, 39, 45, '#FFFDF2', 1); box(c, -15.5, -8, 31, 30, MINT if i==2 else '#6FA7A3')
        if i == 2: line(c, [(-15.5,-3),(15.5,1)], 2.2, '#33675F'); bird(c, -2, 7, .72, 1)
        c.restoreState()
    camera(c, 43, 31, 1.0, press=(i==1))
    dot(c, 43, 31, 8, '#2D8794'); dot(c, 40, 34, 2.8, '#FFFFFF')
    if i < 2: bird(c, 106, 49, 1.05, 0)
    else:
        for x, y, r in ((103,56,20),(113,66,-30)):
            c.saveState(); c.translate(x,y); c.rotate(r); dot(c,0,0,5,RED,1.9); line(c,[(-7,0),(4,0)],.8,'#A81F3D'); c.restoreState()
        text(c, 107, 74, '?', 15, INK, .7)
    if i == 1: burst(c, 69, 66, 7, 15, 10, 3, [GOLD]); dot(c, 69, 66, 6.5, '#FFFFFF')

def butterfly(c, i):
    ground(c, '#E4F3D8')
    for k,(x,h,col) in enumerate([(16,26,RED),(40,18,PINK),(107,20,GOLD),(130,28,RED)]):
        s = (-2.5,0,2.5)[(i+k)%3]
        line(c, [(x,0),(x,h*.5),(x+s,h)], 2.4, '#4FA66B')
        for q in range(5): a = math.tau*q/5+.3; dot(c, x+s+5*math.cos(a), h+5*math.sin(a), 3.9, col)
        dot(c, x+s, h, 3, CREAM)
    f = (1, .62, .24)[i]; cy = (54, 57, 61)[i]
    for d in (-1, 1):
        c.saveState(); c.translate(72.5, cy); c.scale(d*f, 1)
        curve(c, [(0,-2),(20,2,42,-4,40,-20),(38,-36,12,-34,0,-8)], INK)
        curve(c, [(4,-6),(18,-3,36,-7,35,-19),(32,-31,14,-28,4,-10)], '#FF7A48')
        curve(c, [(0,0),(8,24,34,44,56,38),(66,30,54,4,36,-2),(22,-6,8,-5,0,0)], INK)
        curve(c, [(5,3),(13,20,32,37,50,33),(56,26,46,8,33,3),(22,-1,12,0,5,3)], '#FF9F1C')
        curve(c, [(6,4),(14,14,24,23,36,25),(34,16,22,7,6,4)], GOLD)
        for a,b in ((50,30),(40,8)): line(c, [(4,3),(a,b)], 1.7, INK)
        for a,b,r in ((56,31,2),(54,23,2),(49,14,1.8),(43,7,1.6),(37,-22,1.9),(30,-29,1.7)): dot(c, a, b, r, CREAM)
        dot(c, 24, -18, 5, INK); dot(c, 24, -18, 2.6, MINT); c.restoreState()
        line(c, [(72.5,cy+14),(72.5+d*7,cy+24),(72.5+d*11,cy+25)], 1.3, INK); dot(c, 72.5+d*11, cy+25, 1.8, INK)
    box(c, 69.8, cy-22, 5.4, 36, INK, 2.7); dot(c, 72.5, cy+14, 4.4, INK)

def fish(c, i):
    ground(c, '#0F6C8C')
    for r, y in enumerate((90, 80)):
        for k in range(-1, 6): box(c, 36*k+r*15-12*i, y, 18, 2.4, '#3C9DB5', 1.2)
    box(c, 0, 0, W, 10, '#E9C46A')
    for x, col in ((16,RED),(98,'#4FA66B'),(130,PINK)):
        for q in (-1,0,1): line(c, [(x+q*5,8),(x+q*6,17),(x+q*7+(-2.5,0,2.5)[(i+q)%3],27-abs(q)*4)], 3.6, col)
    y = 51; t = (-9, 0, 9)[i]
    poly(c, [(30,y),(6,y+18+t),(12,y+t*.5),(6,y-18+t)], '#FF9F1C')
    poly(c, [(40,y+18),(50,y+36),(68,y+18)], '#FF9F1C'); poly(c, [(44,y-18),(48,y-32),(62,y-20)], '#FF9F1C')
    dot(c, 51, y, 30, GOLD, 23)
    for x in (34, 44): box(c, x, y-17, 5, 34, RED, 2.5)
    lo = (9, 16, 0)[i]
    if lo: poly(c, [(60,y-2),(86,y-2+lo),(86,y-2-lo)], '#0F6C8C'); 
    else: line(c, [(68,y-3),(80,y-2)], 2.2, INK)
    if i == 2: line(c, [(60,y+9),(64,y+12),(68,y+9)], 2.4, INK)
    else: dot(c, 64, y+10, 6, CREAM); dot(c, 65.5, y+10, 3, INK)
    poly(c, [(48,y-2),(36,y-12+t*.4),(52,y-11)], '#FF9F1C')
    for k in range(4):
        x = 96+27*k-9*i-4
        if x > (72,72,88)[i]: dot(c, x, y-2, 6.4, '#FFFFFF'); dot(c, x+1, y-3, 4.8, '#CFEFF2'); dot(c, x-2, y, 1.7, '#FFFFFF')
    for k in range(3): dot(c, 84+2*(k%2), 68+10*k+3.3*i, 1.6+.4*k, MINT)

def knee(hx, hy, fx, fy, l=19.5):
    dx, dy = fx-hx, fy-hy; d = min(math.hypot(dx,dy), 2*l-.01); h = math.sqrt(l*l-d*d/4)
    return (hx+fx)/2-dy/d*h, (hy+fy)/2+dx/d*h

def bicycle(c, i):
    ground(c, '#FFE9BE'); dot(c, 118, 82, 12, '#FF9A62')
    for k in range(-1, 5): dot(c, 48*k-16*i+10, 18, 30, '#9CCB86', 22)
    for k in range(-1, 5):
        x = 48*k-16*i+30; box(c, x-1.5, 22, 3, 22, '#7A5238'); dot(c, x, 50, 9, '#4FA66B', 12)
    box(c, 0, 0, W, 22, '#3B4470')
    for k in range(-1, 6): box(c, 30*k-10*i, 7, 16, 2.6, CREAM, 1)
    B = '#138C83'; rear, front, bb, seat, bar = (40,34), (106,34), (70,35), (60,62), (96,66)
    for x, y in (rear, front):
        dot(c, x, y, 20, INK); dot(c, x, y, 16.8, CREAM)
        for q in range(3): a = math.radians(90-40*i+120*q); line(c, [(x,y),(x+16*math.cos(a),y+16*math.sin(a))], 4, RED)
        dot(c, x, y, 3.6, INK)
    def leg(off, col, shoe):
        a = math.radians(60-120*i+off); fx, fy = bb[0]+8.5*math.cos(a), bb[1]+8.5*math.sin(a)
        k = knee(62, 66, fx, fy+1); line(c, [bb,(fx,fy)], 2.4, INK); line(c, [(62,66),k,(fx,fy+2)], 6, col); line(c, [(fx-2,fy+1),(fx+5,fy+1)], 4, shoe)
    leg(180, '#8A5638', INK)
    line(c, [rear,seat,bb,rear], 3.4, B); line(c, [(63,58),(95,60),bb], 3.8, B); line(c, [front,bar], 3.6, B)
    line(c, [bar,(103,68),(105,63)], 2.6, INK); line(c, [(53,64),(67,64)], 3.4, INK); dot(c, *bb, 5, INK)
    leg(0, '#C98556', RED)
    line(c, [(61,69),(82,84)], 13, '#2D5BA8'); line(c, [(64,74),(78,84)], 2.4, GOLD); line(c, [(82,83),(90,72),(101,68)], 4.8, '#C98556')
    dot(c, 92, 90, 7, '#C98556'); poly(c, [(82,90),(85,98),(93,100),(100,96),(101,91)], RED); line(c, [(86,94),(97,95)], 1.4, CREAM); dot(c, 96, 88.5, 1, INK)

def bloom(c, i):
    ground(c, '#CDE9F6'); box(c, 0, 0, W, 16, '#D99A6C')
    h = (43, 54, 66)[i]
    line(c, [(72.5,24),(70,h*.65),(72.5,h)], 4, '#3E9B5F')
    for d, y in ((-1,33),(1,40)):
        s = (.55,.8,1)[i]; curve(c, [(71.5,y),(71.5+d*8*s,y+14*s,71.5+d*24*s,y+14*s,71.5+d*28*s,y+7*s),(71.5+d*20*s,y-2,71.5+d*8*s,y-2,71.5,y)], '#4FB06E')
    V, D, L = '#8C6BD1', '#5B3FA0', '#C9B3F2'
    if i == 0: dot(c, 72.5, h+7, 7, V, 11); dot(c, 70, h+8, 2, L, 7); poly(c, [(65,h+2),(80,h+2),(72.5,h-6)], '#3E9B5F')
    elif i == 1:
        for a in (-38,38,0): c.saveState(); c.translate(72.5,h); c.rotate(a); dot(c,0,12,7.5,D if a else V,13); dot(c,0,13,3,L,8); c.restoreState()
        poly(c, [(65,h+3),(80,h+3),(72.5,h-6)], '#3E9B5F')
    else:
        for k in range(8): c.saveState(); c.translate(72.5,h+6); c.rotate(45*k); dot(c,0,17,7.6,(V,D)[k%2],13); dot(c,0,17,2.6,L,8); c.restoreState()
        dot(c, 72.5, h+6, 8.5, GOLD); dot(c, 69.6, h+8, 1.3, INK); dot(c, 75.4, h+8, 1.3, INK); line(c, [(70,h+3.6),(72.5,h+2.4),(75,h+3.6)], 1.2, INK)
    poly(c, [(55,28),(90,28),(85,6),(60,6)], RED); box(c, 52, 25, 41, 7, '#D63B28', 2)
    a = math.radians(200-120*i); x, y = 72.5+44*math.cos(a)*1.1, 66+24*math.sin(a)
    dot(c, x-1.5, y+6, 3.6, '#FFFFFF', 5.6); dot(c, x+4, y+6, 3.6, '#FFFFFF', 5.6); dot(c, x, y, 8, GOLD, 5.6)
    for u in (-3,1.6): box(c, x+u, y-5, 2.3, 10, INK)
    dot(c, x+6, y+1.4, 1, INK)

def sail(c, i):
    ground(c, '#FFC79A'); dot(c, 108, 72, 17, RED)
    for x, y in ((26,88),(44,80)):
        d = (3,0,-3)[i]; line(c, [(x-7,y+d),(x,y),(x+7,y+d)], 2, INK)
    def sea(base, amp, col, d, off=0):
        pts = [(x, base+amp*math.sin(math.tau*(x+off-d*16*i)/48)) for x in range(-2,148,2)]; poly(c, pts+[(147,0),(-2,0)], col)
    sea(41, 3.4, '#5DB7B9', -1, 10)
    y = 34+4*math.sin(math.tau*(62-16*i)/48); s = 8*math.cos(math.tau*(62-16*i)/48)
    c.saveState(); c.translate(62, y+4); c.rotate(s)
    line(c, [(0,0),(0,56)], 2.4, INK); poly(c, [(-3,9),(-3,54),(-27,9)], CREAM); poly(c, [(3,9),(3,48),(22,9)], GOLD)
    poly(c, [(-27,3),(-19,-10),(17,-10),(26,3)], INK); box(c, -26, 0, 51, 3, RED); poly(c, [(0,56),(11,53),(0,50)], RED); c.restoreState()
    sea(30, 4, '#2B8C9B', 1); sea(18, 3.4, '#1B6079', -1, 20); sea(8, 2.6, '#113F5C', 1, 5)
    for k in range(4): box(c, 108-(22-4*k)/2+(-3,3,0)[(k+i)%3], 37-8*k, 22-4*k, 2.8, '#FFB08A', 1.4)

CARDS = [('13','train','山手线',train,0),('14','sumo','两国站',sumo,0),('15','snow','北海道',snow,0),('16','fox','狐狸吃豆',fox,0),
 ('17','cake','吹蜡烛',cake,0),('18','wink','相机眨眼',wink,0),('19','balloon','气球惊喜',balloon,0),('20','aperture','光圈藏花',aperture,0),
 ('21','sunset','拍日落',sunset,0),('22','reel','胶片小狗',reel,0),('23','polaroid','小鸟拍立得',polaroid,0),('24','butterfly','蝴蝶展翅',butterfly,0),
 ('25','fish','小鱼吞珠',fish,0),('26','bicycle','向前骑行',bicycle,0),('27','bloom','花开',bloom,0),('28','sail','帆船潮水',sail,0)]
