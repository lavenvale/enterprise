import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {RING_METRICS,ringLabel,ringMaximum,ringRadius} from "../src/rings.mjs";
import {financial,valuation} from "../src/model.mjs";

const archive=JSON.parse(readFileSync(new URL("../public/data/archive.json",import.meta.url)));
const [revenue,profit,pe]=RING_METRICS;

test("default sqrt and optional linear and log use consistent archive bounds",()=>{
  const maximum=ringMaximum(archive.scale,revenue);
  assert.equal(ringRadius(0,maximum,revenue),revenue.min);
  assert.equal(ringRadius(maximum,maximum,revenue),revenue.max);
  const a=ringRadius(1e9,maximum,revenue),b=ringRadius(2e9,maximum,revenue);
  const c=ringRadius(1e11,maximum,revenue),d=ringRadius(1.01e11,maximum,revenue);
  assert.ok(b-a>d-c && d>c && c>b && b>a);
  assert.equal(ringRadius(1e9,maximum,revenue),a);
  const quarter=maximum/4, band=revenue.max-revenue.min;
  assert.equal(ringRadius(quarter,maximum,revenue,"sqrt"),revenue.min+.5*band);
  assert.equal(ringRadius(quarter,maximum,revenue,"linear"),revenue.min+.25*band);
  assert.ok(ringRadius(quarter,maximum,revenue,"log")>ringRadius(quarter,maximum,revenue,"linear"));
  for (const scale of ["linear","sqrt","log"])
    assert.equal(ringRadius(maximum,maximum,revenue,scale),revenue.max);
  assert.equal(ringLabel(100e9,revenue),"$100B");
  assert.equal(ringLabel(30,pe),"30×");
});

test("normal, signed, absent and inapplicable records remain distinct",()=>{
  const cap=ringMaximum(archive.scale,profit);
  assert.equal(ringRadius(-5e9,cap,profit),ringRadius(5e9,cap,profit));
  for(const value of [null,undefined,"","   ",NaN,Infinity,"bad",false]){
    assert.equal(ringRadius(value,cap,profit),null);
  }
  assert.equal(ringRadius(0,cap,profit),profit.min);
  assert.equal(ringRadius(-1,ringMaximum(archive.scale,pe),pe),null);
});

test("actual ledger ring coordinates stay separated across metrics and nodes",()=>{
  assert.ok(profit.max<revenue.min && revenue.max<pe.min);
  const ringed=archive.nodes.filter(n=>n.annual.length||n.pe.length);
  for(let i=0;i<ringed.length;i++)for(let j=i+1;j<ringed.length;j++){
    const a=ringed[i],b=ringed[j];
    assert.ok(Math.hypot(a.x-b.x,a.y-b.y)>2*pe.max,a.id+" and "+b.id+" overlap at widest reference radii");
  }
  assert.ok(financial(archive.nodes.find(n=>n.id==="amazon"),"2023-02-03").profit<0);
  assert.ok(valuation(archive.nodes.find(n=>n.id==="meta"),archive.cutoff).pe_ratio>0);
});
