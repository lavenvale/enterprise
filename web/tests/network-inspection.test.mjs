import test from "node:test";
import assert from "node:assert/strict";
import {inspectAt,relationKey,segmentDistance} from "../src/network-inspection.mjs";
import {routeState,viewPath} from "../src/routes.mjs";

const old={source:"a",target:"b",date:"2010-01-01",kind:"merger"};
const recent={...old,date:"2015-02-01",kind:"acquisition"};
const view={nodes:[{id:"a",x:10,y:20},{id:"b",x:110,y:20}],edges:[old,recent]};
test("entire displayed segment is selectable, endpoints prefer their nodes",()=>{
  assert.equal(segmentDistance(40,24,view.nodes[0],view.nodes[1]),4);
  assert.deepEqual(inspectAt(view,n=>n,40,24),{edge:recent});
  assert.deepEqual(inspectAt(view,n=>n,105,20),{node:"b"});
  assert.equal(inspectAt(view,n=>n,45,40),null);
  assert.deepEqual(inspectAt(view,n=>({x:n.x*2,y:n.y*2}),150,43),{edge:recent});
});
test("share links preserve a particular directed observation",()=>{
  const state={tab:"enterprises",day:"2020-01-01",selected:"a",detail:"connections",relation:relationKey(recent)};
  const url=new URL(viewPath(state),"https://enterprise.lavenvale.com");
  assert.equal(routeState(url).relation,state.relation);
  assert.notEqual(relationKey(recent),relationKey({...recent,source:"b",target:"a"}));
});
