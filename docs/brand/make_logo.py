# Draws the Enjambre logo files. Usage: python make_logo.py <output folder>
import math, sys
out = sys.argv[1]
ORANGE, INK = '#FF4500', '#0A0A0A'
# shield outline sampled as polygon (viewBox 0 0 128 128)
def shield_pts():
    # symmetric shield: flat-ish top with a small peak, straight sides, full curve down to the tip
    right=[(64,12),(108,20),(108,66)]
    for i in range(1,25):
        t=i/24; right.append((108-44*(t**2.2), 66+52*t))   # ends at the tip (64,118)
    left=[(128-x,y) for x,y in reversed(right[1:-1])]       # mirror image, tip and top not repeated
    return right+left
SH=shield_pts()
INNER=[(64+(x-64)*0.80, 66+(y-66)*0.80) for x,y in SH]
def inside(p,poly=SH):
    x,y=p; c=False; n=len(poly)
    for i in range(n):
        x1,y1=poly[i]; x2,y2=poly[(i+1)%n]
        if (y1>y)!=(y2>y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1: c=not c
    return c
def hexpts(cx,cy,r):  # pointy-top
    return [(cx+r*math.cos(math.radians(60*k-30)), cy+r*math.sin(math.radians(60*k-30))) for k in range(6)]
def hexpath(cx,cy,r): 
    p=hexpts(cx,cy,r); return 'M'+' L'.join(f'{x:.2f},{y:.2f}' for x,y in p)+'Z'
R=8.4; W=math.sqrt(3)*R; H=1.5*R
cells=[]
for row in range(-1,20):
    for col in range(-1,16):
        cx=10+col*W+(W/2 if row%2 else 0); cy=16+row*H
        if all(inside(q,INNER) for q in hexpts(cx,cy,R*0.98)): cells.append((cx,cy))
cells.sort(key=lambda c:(c[1],c[0]))
# orange: the cell closest to the upper-right edge = the breach being probed
tr=max(cells,key=lambda c:c[0]-c[1]*1.2)
def mark(ink, orange, hole='#FFFFFF'):
    # solid badge: the shield is filled, the cells are cut out of it
    s=[f'<path d="M'+' L'.join(f'{x:.2f},{y:.2f}' for x,y in SH)+f'Z" fill="{ink}" stroke="{ink}" stroke-width="7" stroke-linejoin="round"/>']
    for (cx,cy) in cells:
        col = orange if (cx,cy)==tr else hole
        s.append(f'<path d="{hexpath(cx,cy,R-1.6)}" fill="{col}"/>')
    # swarm leaving / probing: three small hexes past the corner
    for (dx,dy,r,o) in [(19,-17,7,1),(32,-28,5.4,.85),(42,-37,4,.7)]:
        s.append(f'<path d="{hexpath(tr[0]+dx,tr[1]+dy,r)}" fill="{orange}" opacity="{o}"/>')
    return '\n  '.join(s)
print(len(cells),'cells', tr)
def svg(w,h,vb,body,bg=None):
    b=f'<rect width="100%" height="100%" fill="{bg}"/>' if bg else ''
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{vb}">\n  {b}{body}\n</svg>\n'
open(out+'/enjambre-mark.svg','w',encoding='utf-8').write(svg(128,128,'0 0 128 128',mark(INK,ORANGE)))
open(out+'/enjambre-mark-dark.svg','w',encoding='utf-8').write(svg(128,128,'0 0 128 128',mark('#FFFFFF',ORANGE,'#0A0A0A')))
FONT="font-family=\"'JetBrains Mono','Space Grotesk',Consolas,monospace\""
def lockup(ink,orange,sub,hole):
    return (f'<g>{mark(ink,orange,hole)}</g>'
            f'<text x="150" y="76" {FONT} font-size="60" font-weight="800" letter-spacing="1" fill="{ink}">enjambre</text>'
            f'<rect x="152" y="90" width="34" height="7" fill="{orange}"/>'
            f'<text x="194" y="98" {FONT} font-size="14" font-weight="600" fill="{sub}">AI agent swarm · cybersecurity tabletop</text>')
open(out+'/enjambre-logo.svg','w',encoding='utf-8').write(svg(520,128,'0 0 520 128',lockup(INK,ORANGE,'#333','#FFFFFF')))
open(out+'/enjambre-logo-dark.svg','w',encoding='utf-8').write(svg(520,128,'0 0 520 128',lockup('#FFFFFF',ORANGE,'#DDD','#0A0A0A')))

# favicon: shield, three big cells, one orange
def fav(ink,orange,hole='#FFFFFF'):
    sh='M'+' L'.join(f'{x:.2f},{y:.2f}' for x,y in SH)+'Z'
    cs=[(64,42,orange),(47,71,hole),(81,71,hole)]   # a small hive: one on top, two below
    body=f'<path d="{sh}" fill="{ink}" stroke="{ink}" stroke-width="8" stroke-linejoin="round"/>'
    body+=''.join(f'<path d="{hexpath(x,y,15.5)}" fill="{c}"/>' for x,y,c in cs)
    return body
open(out+'/enjambre-favicon.svg','w',encoding='utf-8').write(svg(128,128,'0 0 128 128',fav(INK,ORANGE)))
open(out+'/enjambre-favicon-dark.svg','w',encoding='utf-8').write(svg(128,128,'0 0 128 128',fav('#FFFFFF',ORANGE,'#0A0A0A')))
