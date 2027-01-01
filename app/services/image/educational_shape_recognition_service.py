"""Read-only recognition of basic solid-color educational shapes in selected images.
No camera capture, face recognition, real-world object tracking or robot control.
"""
from io import BytesIO
from collections import deque
import math

def recognize_shapes(content):
    from PIL import Image,UnidentifiedImageError
    if not isinstance(content,bytes) or not 1<=len(content)<=2_000_000:
        raise ValueError("Select a PNG image no larger than 2 MB")
    try:
        with Image.open(BytesIO(content)) as image:
            if image.format!="PNG" or getattr(image,"n_frames",1)!=1:
                raise ValueError("Use a single PNG image")
            width,height=image.size
            if not 16<=width<=512 or not 16<=height<=512:
                raise ValueError("Use a 16 to 512 pixel image")
            # Composite transparencies onto white; only high-contrast marks on a white background.
            rgba=image.convert("RGBA")
            base=Image.new("RGBA",rgba.size,"white")
            base.alpha_composite(rgba)
            rgb=base.convert("RGB")
            pixels=list(rgb.getdata())
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError) as exc:
        raise ValueError("Invalid PNG image") from exc
    if any(min(pixels[i])<240 for i in [0,width-1,(height-1)*width,width*height-1]):
        raise ValueError("Use a white background with separate filled shapes")
    mask=bytearray(min(p)<190 for p in pixels)
    found=[]
    for start in range(len(mask)):
        if not mask[start]:continue
        mask[start]=0
        pending=deque([start])
        points=[]
        while pending:
            i=pending.popleft()
            points.append((i%width,i//width))
            x,y=i%width,i//width
            neighbors=[]
            if x:neighbors.append(i-1)
            if x+1<width:neighbors.append(i+1)
            if y:neighbors.append(i-width)
            if y+1<height:neighbors.append(i+width)
            for j in neighbors:
                if mask[j]:
                    mask[j]=0;pending.append(j)
        if len(points)<36:continue
        if len(found)>=30:raise ValueError("Use at most 30 separate shapes")
        xs,ys=zip(*points)
        left,right,top,bottom=min(xs),max(xs),min(ys),max(ys)
        w,h=right-left+1,bottom-top+1
        area=len(points)
        if w<6 or h<6:kind="unknown"
        else:
            fill=area/(w*h)
            occupied=set(points)
            perimeter=sum((x+1,y) not in occupied for x,y in points)+sum((x-1,y) not in occupied for x,y in points)+sum((x,y+1) not in occupied for x,y in points)+sum((x,y-1) not in occupied for x,y in points)
            # Compare the actual filled mask to geometric templates, rather than
            # guessing from the bounding box or using color as a class label.
            actual={(x-left,y-top) for x,y in occupied}
            templates={}
            for name in ("rectangle","ellipse","triangle_up","triangle_down","triangle_left","triangle_right"):
                expected=set()
                for y in range(h):
                    for x in range(w):
                        u=(x+.5)/w;v=(y+.5)/h
                        match=(name=="rectangle" or
                            name=="ellipse" and (2*u-1)**2+(2*v-1)**2<=1 or
                            name=="triangle_up" and abs(2*u-1)<=v or
                            name=="triangle_down" and abs(2*u-1)<=1-v or
                            name=="triangle_left" and abs(2*v-1)<=u or
                            name=="triangle_right" and abs(2*v-1)<=1-u)
                        if match:expected.add((x,y))
                templates[name]=len(expected&actual)/max(1,len(expected|actual))
            best=max(templates,key=templates.get)
            score=templates[best]
            kind="unknown"
            if score>=.88:
                if best=="rectangle":kind="square" if .90<=w/h<=1.10 else "rectangle"
                elif best=="ellipse":kind="circle" if .90<=w/h<=1.10 else "ellipse"
                else:kind="triangle"
        found.append({"kind":kind,"box":{"x":left,"y":top,"width":w,"height":h},"pixels":area})
    return {"success":True,"width":width,"height":height,"objects":found,
            "scope":"basic filled geometric shapes on white PNG background; unknown shapes are not classified; no tracking or camera access"}
