import test from "node:test";
import assert from "node:assert/strict";
import {adjust,transform,centroid,motionTracker} from "../src/components/Common/solidGestures.ts";
const v={angle:355,tilt:25,zoom:100},p=(x,y=0)=>({x,y});
test("clamp zoom, tilt and wrap across zero",()=>{
 assert.deepEqual(adjust(v,20,80,5),{angle:15,tilt:80,zoom:300});
 assert.deepEqual(adjust(v,-360,-50,0.1),{angle:355,tilt:0,zoom:40});
});
test("drag and pinch",()=>{
 assert.equal(transform(v,[p(0)],[p(20)]).angle,8);
 assert.equal(transform(v,[p(0),p(20)],[p(0),p(30)]).zoom,150);
});
test("reject tiny motions, bad input and pointer transitions",()=>{
 for (const points of [[],[p(2)],[p(NaN)],[p(2),p(3)]])assert.deepEqual(transform(v,[p(0)],points),v);
 assert.equal(transform(v,[p(0),p(2)],[p(0),p(70)]),v);
});
test("camera rejects static, global and low contrast changes",()=>{
 const a=new Uint8ClampedArray(12288),b=a.slice();
 for(const x of [0,20,255])assert.equal(centroid(a,b.fill(x),35),null);
 b.fill(0);for(let y=0;y<8;y++)b.fill(255,y*256,y*256+32);
 assert.deepEqual(centroid(a,b,35),p(59.5,3.5));
});
test("swipe requires consecutive samples and enters cooldown",()=>{
 const step=motionTracker();
 const run=t=>[0,7,14,21].map((x,i)=>step(p(x),t+i*80));
 assert.deepEqual(run(0),[null,null,null,{dx:20,dy:0}]);
 assert.deepEqual(run(300),[null,null,null,null]);
 assert.deepEqual(run(1300).at(-1),{dx:20,dy:0});
});
test("diagonal movement, missed frames and slow drift rejected",()=>{
 const step=motionTracker();
 for(let i=0;i<8;i++)assert.equal(step(p(i*7,i*7),i*80),null);
 for(let i=0;i<8;i++)assert.equal(step(p(i*7),1500+i*300),null);
});
