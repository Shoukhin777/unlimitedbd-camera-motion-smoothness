"""Pure, offline audit logic. No external service calls."""
from datetime import datetime, timezone
import math,statistics

def integer(v, low=0, high=10**12):
    if type(v) is not int or not low<=v<=high: raise ValueError("invalid integer")
    return v

def number(v, low, high):
    if type(v) not in (int,float) or not low<=v<=high or not math.isfinite(v): raise ValueError("invalid number")
    return v

def sequence(v, limit=10000):
    if not isinstance(v,list) or len(v)>limit: raise ValueError("invalid list")
    return v

def label(v):
    if not isinstance(v,str) or not v.strip() or len(v)>256: raise ValueError("invalid identifier")
    return v

def digest(v):
    if not isinstance(v,str) or len(v)!=64 or any(c not in "0123456789abcdef" for c in v): raise ValueError("invalid SHA256")
    return v

def instant(v):
    if not isinstance(v,str): raise ValueError("invalid timestamp")
    t=datetime.fromisoformat(v.replace("Z","+00:00"))
    if t.tzinfo is None: raise ValueError("timezone required")
    return t.astimezone(timezone.utc)


def frame_rows(rows, size=None, limit=1800):
    rows=sequence(rows,limit)
    if not rows: raise ValueError("empty frames")
    if not isinstance(rows[0],list): raise ValueError("invalid frame")
    n=len(rows[0]) if size is None else size
    if not 1<=n<=65536: raise ValueError("invalid frame size")
    if n*len(rows)>2000000: raise ValueError("too many pixels")
    for f in rows:
        if not isinstance(f,list) or len(f)!=n or any(type(x) is not int or not 0<=x<=255 for x in f):
            raise ValueError("invalid pixels")
    return rows

def pcm(s):
    if not isinstance(s,list) or not 1<=len(s)<=1440000 or any(type(x) is not int or not -32768<=x<=32767 for x in s):
        raise ValueError("invalid PCM")
    return s
def audit(d):
    w=integer(d["width"],8,64); h=integer(d["height"],8,64)
    r=integer(d.get("radius",2),1,min(5,(min(w,h)-2)//2))
    cap=number(d.get("max_acceleration",2),0,20)
    frames=frame_rows(d["frames"],w*h,300)
    vectors=[]; flags=[]; previous=None
    for k,(a,b) in enumerate(zip(frames,frames[1:]),1):
        points=[(x,y) for y in range(r,h-r,2) for x in range(r,w-r,2)]
        scores=[]
        for dy in range(-r,r+1):
            for dx in range(-r,r+1):
                err=statistics.fmean(abs(a[y*w+x]-b[(y+dy)*w+x+dx]) for x,y in points)
                scores.append((err,dx,dy))
        scores.sort()
        best,dx,dy=scores[0]
        # Skip scene cuts and ambiguous texture instead of guessing motion.
        if best>25 or scores[1][0]-best<1:
            vectors.append(None); previous=None; continue
        v=[dx,dy]; vectors.append(v)
        if previous is not None and math.dist(previous,v)>cap: flags.append(k)
        previous=v
    return {"needs_review":bool(flags),"candidate_frames":flags,"translations":vectors,
            "reliable_pairs":sum(v is not None for v in vectors)}

from media_io import decode_frames,decode_audio,probe,ffjson,local_file

def from_media(path,reference=None):
    return {"frames":decode_frames(path,24,24,fps=10,max_frames=300),"width":24,"height":24,"radius":2,"max_acceleration":2}
