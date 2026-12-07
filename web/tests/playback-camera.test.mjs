import test from "node:test";
import assert from "node:assert/strict";
import {followNetwork,followRanges} from "../src/playback-camera.mjs";

test("network camera eases inward, includes ring bounds and does not clip new points",()=>{
  const full={xaxis:{range:[-100,100]},yaxis:{range:[-100,100]}};
  const nodes=[{x:0,y:0},{x:2,y:4}], rings=[{x0:-1,x1:1,y0:-1,y1:1}];
  const immediate=followNetwork(nodes,rings,full,true);
  const stepped=followNetwork(nodes,rings,full);
  assert.ok(stepped.xaxis.range[0]>-100 && stepped.xaxis.range[0]<immediate.xaxis.range[0]);
  assert.ok(immediate.xaxis.range[0]<-1 && immediate.yaxis.range[1]>4);
  const next=followNetwork([...nodes,{x:300,y:5}],rings,stepped);
  assert.ok(next.xaxis.range[1]>300);
  assert.deepEqual(followNetwork([],[],full),{});
});

test("numeric and log axes fit measured marks while heatmap frames keep their common grid",()=>{
  const bar=followRanges([{type:"bar",x:["A","B"],y:[5,7]}],{},null,true);
  assert.ok(!bar.xaxis && bar.yaxis.range[0]<=0 && bar.yaxis.range[1]>7);
  const log=followRanges([{x:[1,2],y:[1,100,0,-1]}],{yaxis:{type:"log"}},null,true);
  assert.ok(log.yaxis.range[0]<0 && log.yaxis.range[1]>2);
  assert.deepEqual(followRanges([{type:"heatmap",x:[1,2],y:[1,2]}],{},null),{});
});
