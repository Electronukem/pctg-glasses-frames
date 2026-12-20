import struct, sys, glob, os
from collections import Counter
def load(p):
    d=open(p,'rb').read(); n=struct.unpack('<I',d[80:84])[0]; tris=[]
    for i in range(n):
        o=84+i*50; v=struct.unpack('<12f',d[o:o+48]); tris.append((v[3:6],v[6:9],v[9:12]))
    return tris
for p in sorted(glob.glob(sys.argv[1])):
    t=load(p); xs=[c[0] for tr in t for c in tr]; ys=[c[1] for tr in t for c in tr]; zs=[c[2] for tr in t for c in tr]
    def key(v): return tuple(round(c,5) for c in v)
    E=Counter()
    for a,b,c in t:
        for u,w in ((a,b),(b,c),(c,a)):
            E[(key(u),key(w))]+=1
    bad=sum(1 for (u,w),k in E.items() if E.get((w,u),0)!=k)
    vol=sum((a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6 for a,b,c in t)
    print(f"{os.path.basename(p):32s} tris={len(t):7d} size=({max(xs)-min(xs):6.1f},{max(ys)-min(ys):6.1f},{max(zs)-min(zs):6.1f}) zmin={min(zs):.3f} vol={vol/1000:6.2f}cm3 open_edges={bad}")
