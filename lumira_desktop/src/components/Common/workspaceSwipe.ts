export function swipeDirection(dx:number,dy:number,threshold:number){
 if(!Number.isFinite(dx)||!Number.isFinite(dy)||!Number.isFinite(threshold)||threshold<60||threshold>160||Math.abs(dx)<threshold||Math.abs(dx)<2*Math.abs(dy))return 0;
 return dx<0?1:-1;
}
