import assert from "node:assert/strict";
import {test} from "node:test";
import {buildConcentration} from "../scripts/export_concentration.mjs";
import {CONCENTRATION_STEPS,fitConcentration,gaussianShapes,concentrationAt} from "../src/concentration.mjs";

test("recovers the axes and angle of a rotated weighted cloud",()=>{
  const angle=Math.PI/6,translate=([u,v])=>({x:7+u*Math.cos(angle)-v*Math.sin(angle),y:-3+u*Math.sin(angle)+v*Math.cos(angle),weight:7});
  const points=[[6,0],[-6,0],[0,2],[0,-2]].map(translate);
  const fit=fitConcentration(points);
  for(const [a,b] of [[fit.x,7],[fit.y,-3],[fit.angle,angle],[fit.major,6/Math.SQRT2],[fit.minor,2/Math.SQRT2]]){
    assert.ok(Math.abs(a-b)<1e-10);
  }
  const base=gaussianShapes(fit),rotated=gaussianShapes(fit,90);
  assert.equal(base.length,CONCENTRATION_STEPS);
  assert.notEqual(base[0].path,rotated[0].path);
  assert.ok(base.every(s=>s.layer==="below"&&s.opacity>0));
  assert.ok(1-base.reduce((remain,s)=>remain*(1-s.opacity),1)<.14);
});

test("larger revenue pulls the center; missing and foreign-currency reports do not count",()=>{
  const point=(x,y,revenue,currency="USD",profit=revenue)=>({id:`${x},${y}`,x,y,history:[{event:"formation",date:"2025-01-01"}],
    annual:[{revenue,currency,profit,as_of:"2025-03-01",period_end:"2024-12-31"}],pe:[],earnings:[]});
  const nodes=[point(0,0,100,"USD",-4),point(10,0,1),point(0,10,1),point(30,30,1000,"EUR"),point(20,20)];
  nodes.slice(0,3).forEach((node,i)=>{
    node.market_caps=[{market_date:"2025-03-02",as_of:"2025-03-04",market_cap:i+1,currency:"USD"}];
  });
  const {metrics}=buildConcentration({nodes,edges:[],start:"2025-01-01",cutoff:"2027-01-01",revision:"example"});
  assert.equal(concentrationAt(metrics.revenue,"2025-02-28").fit,null);
  assert.equal(concentrationAt(metrics.profit,"2025-03-01").count,2);
  assert.equal(concentrationAt(metrics.marketCap,"2025-03-03").fit,null);
  assert.equal(concentrationAt(metrics.marketCap,"2025-03-04").fit.count,3);
  assert.equal(concentrationAt(metrics.marketCap,"2025-04-01").fit,null);
  assert.equal(concentrationAt(metrics.revenue,"2026-08-01").fit,null);
  const {fit}=concentrationAt(metrics.revenue,"2025-03-01");
  assert.equal(fit.count,3);
  assert.ok(fit.x<.1&&fit.y<.1);
});

test("does not draw a spurious ellipse for two observations or a singular cloud",()=>{
  const collinear=[0,1,2].map(x=>({x,y:x,weight:5}));
  assert.equal(fitConcentration(collinear),null);
  assert.equal(fitConcentration(collinear.slice(0,2)),null);
  assert.deepEqual(gaussianShapes(null),[]);
});
