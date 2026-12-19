export type View = {angle:number; tilt:number; zoom:number};
export type Point = {x:number; y:number};
export function adjust(view:View, dx:number, dy:number, ratio=1):View {
  if (![dx,dy,ratio].every(Number.isFinite)||ratio<=0) return view;
  return {
    angle: ((Math.round(view.angle+dx)%360)+360)%360,
    tilt: Math.min(80,Math.max(0,Math.round(view.tilt+dy))),
    zoom: Math.min(300,Math.max(40,Math.round(view.zoom*ratio)))
  };
}
export function transform(view:View, start:Point[], current:Point[]):View {
  if (!start.length || start.length!==current.length || start.length>2) return view;
  if (start.length===2) {
    const span=(p:Point[])=>Math.hypot(p[0].x-p[1].x,p[0].y-p[1].y);
    const initial=span(start);
    if (initial<12 || Math.abs(span(current)-initial)<4) return view;
    return adjust(view,0,0,span(current)/initial);
  }
  const dx=current[0].x-start[0].x,dy=current[0].y-start[0].y;
  return Math.hypot(dx,dy)<5 ? view : adjust(view,dx*0.65,dy*0.5);
}

// Motion centroid in mirrored preview coordinates. Reject noise and global lighting changes.
export function centroid(previous:Uint8ClampedArray, next:Uint8ClampedArray, threshold:number) {
  if (previous.length!==64*48*4 || previous.length!==next.length) return null;
  let n=0,x=0,y=0;
  for(let i=0;i<64*48;i++){
    const j=i*4;
    const change=Math.abs(previous[j]-next[j])+Math.abs(previous[j+1]-next[j+1])+Math.abs(previous[j+2]-next[j+2]);
    if(change>threshold*3){n++;x+=63-i%64;y+=Math.floor(i/64);}
  }
  if(n<28||n>850)return null;
  return {x:x/n,y:y/n};
}
export function motionTracker(){
  let start:Point|null=null, since=0, count=0, cooldown=0, last=0;
  return (point:Point|null, now:number)=>{
    if (!point || now<cooldown){start=null;return null;}
    if (!start||now-since>850||now-last>220) {
      start=point;since=last=now;count=1;return null;
    }
    count++;last=now;
    const dx=point.x-start.x,dy=point.y-start.y;
    if(count<4||now-since<160)return null;
    const horizontal=Math.abs(dx)>=20&&Math.abs(dy)<8;
    const vertical=Math.abs(dy)>=16&&Math.abs(dx)<8;
    if(!horizontal&&!vertical)return null;
    cooldown=now+900;start=null;
    return horizontal?{dx:Math.sign(dx)*20,dy:0}:{dx:0,dy:Math.sign(dy)*10};
  };
}
