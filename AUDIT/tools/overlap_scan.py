import json, sys, glob, os
def scan(root):
    n=0; bad=[]; small=[]; outside=[]
    for p in sorted(glob.glob(os.path.join(root,"render_meta","*.json"))):
        m=json.load(open(p)); n+=1
        ts=m["texts"]
        for i,a in enumerate(ts):
            ab=a["bbox"]
            if not (0<=ab[0]<ab[2]<=m["width"] and 0<=ab[1]<ab[3]<=m["height"]): outside.append((os.path.basename(p),a["text"]))
            for b in ts[i+1:]:
                bb=b["bbox"]
                ox=min(ab[2],bb[2])-max(ab[0],bb[0]); oy=min(ab[3],bb[3])-max(ab[1],bb[1])
                if ox>0.5 and oy>0.5: bad.append((os.path.basename(p),a["text"],b["text"],round(ox,2),round(oy,2)))
    return n,bad,outside
for root in sys.argv[1:]:
    n,bad,out=scan(root)
    print(root, "files",n,"overlapping text pairs",len(bad),"files affected",len({b[0] for b in bad}),"outside canvas",len(out))
    for b in bad[:8]: print("   ",b)
