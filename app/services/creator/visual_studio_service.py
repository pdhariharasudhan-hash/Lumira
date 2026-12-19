"""Local, bounded original geometric art and silent animation."""
from __future__ import annotations
import math
import struct
import subprocess
import zlib
from threading import BoundedSemaphore
from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.resources.resource_budget_service import ResourceBudgetService

PALETTES = {
    "ocean": ((12,35,62),(32,181,201),(255,207,110)),
    "sunset": ((49,28,64),(244,116,104),(255,211,125)),
    "forest": ((24,55,48),(104,192,137),(239,219,143)),
}
SCENES = {"orbit","waves","geometric"}

def render(scene, palette, width, height, frame=0, frames=1):
    if scene not in SCENES or palette not in PALETTES:
        raise ValueError("Unknown scene or palette")
    bg, a, b = PALETTES[palette]
    canvas = bytearray()
    phase = 2*math.pi*frame/max(1,frames)
    for y in range(height):
        for x in range(width):
            u,v=x/width,y/height
            if scene=="orbit":
                cx=.5+.24*math.cos(phase); cy=.5+.24*math.sin(phase)
                d=math.hypot(u-.5,(v-.5)*height/width)
                q=math.hypot(u-cx,(v-cy)*height/width)
                color=b if q<.045 else a if d<.09 or abs(d-.24)<.009 else bg
            elif scene=="waves":
                edge=.5+.14*math.sin(u*math.pi*4+phase)
                color=b if abs(v-edge)<.025 else a if v>edge else bg
            else:
                angle=phase+math.pi/4
                dx,dy=u-.5,(v-.5)*height/width
                r=abs(dx*math.cos(angle)-dy*math.sin(angle))+abs(dx*math.sin(angle)+dy*math.cos(angle))
                color=b if r<.11 else a if r<.23 else bg
            canvas.extend(color)
    return bytes(canvas)

def png(rgb,width,height):
    def chunk(kind, payload):
        return struct.pack(">I",len(payload))+kind+payload+struct.pack(">I",zlib.crc32(kind+payload)&0xffffffff)
    rows=b"".join(b"\x00"+rgb[y*width*3:(y+1)*width*3] for y in range(height))
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(rows,6))+chunk(b"IEND",b"")

class VisualStudio:
    _slot = BoundedSemaphore(1)
    def image(self,scene,palette):
        width,height=640,360
        content=png(render(scene,palette,width,height),width,height)
        artifact=ArtifactManagerService().create_binary_artifact("images",content,"local_geometric_illustration","png")
        return {"success":True,"artifact":artifact,"format":"png","width":width,"height":height,"scope":"original procedural geometric art"}
    def video(self,scene,palette,seconds):
        if type(seconds) is not int or not 1<=seconds<=3:
            raise ValueError("Choose 1 to 3 seconds")
        if ResourceBudgetService().execution_guidance().get("resource_pressure")!="normal":
            raise ValueError("Animation deferred until memory pressure is normal")
        import imageio_ffmpeg
        if not self._slot.acquire(blocking=False):
            raise ValueError("Another animation is rendering")
        try:
            return self._video(scene,palette,seconds,imageio_ffmpeg.get_ffmpeg_exe())
        finally:
            self._slot.release()
    def _video(self,scene,palette,seconds,encoder):
        width,height,fps=320,180,12
        count=seconds*fps
        raw=b"".join(render(scene,palette,width,height,i,count) for i in range(count))
        result=subprocess.run([encoder,"-hide_banner","-loglevel","error","-nostdin",
            "-f","rawvideo","-pix_fmt","rgb24","-s",f"{width}x{height}","-r",str(fps),"-i","pipe:0",
            "-an","-c:v","libx264","-threads","1","-preset","ultrafast","-pix_fmt","yuv420p",
            "-movflags","frag_keyframe+empty_moov","-f","mp4","pipe:1"],input=raw,capture_output=True,
            timeout=30,check=False,shell=False)
        if result.returncode or not result.stdout or len(result.stdout)>25_000_000:
            raise ValueError("Local animation encoding failed")
        artifact=ArtifactManagerService().create_binary_artifact("video",result.stdout,"local_geometric_animation","mp4")
        return {"success":True,"artifact":artifact,"format":"mp4","width":width,"height":height,"frames":count,"fps":fps,"duration_seconds":seconds,"scope":"silent procedural geometric animation"}
