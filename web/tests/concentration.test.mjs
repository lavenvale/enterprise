import assert from "node:assert/strict";
import {test} from "node:test";
import {buildConcentration} from "../scripts/export_concentration.mjs";
import {CONCENTRATION_STEPS,fitConcentration,gaussianShapes,gaussianBounds,concentrationAt,displaySigmaLimit} from "../src/concentration.mjs";

test("recovers the axes and angle of a rotated weighted cloud",()=>{
  const angle=Math.PI/6,translate=([u,v])=>({x:7+u*Math.cos(angle)-v*Math.sin(angle),y:-3+u*Math.sin(angle)+v*Math.cos(angle),weight:7});
  const points=[[6,0],[-6,0],[0,2],[0,-2]].map(translate);
  const fit=fitConcentration(points);
  for(const [a,b] of [[fit.x,7],[fit.y,-3],[fit.angle,angle],[fit.major,6/Math.SQRT2],[fit.minor,2/Math.SQRT2]]){
    assert.ok(Math.abs(a-b)<1e-10);
  }
  const base=gaussianShapes(fit).slice(0,CONCENTRATION_STEPS),rotated=gaussianShapes(fit,90).slice(0,CONCENTRATION_STEPS);
  assert.equal(base.length,CONCENTRATION_STEPS);
  assert.notEqual(base[0].path,rotated[0].path);
  assert.ok(base.every(s=>s.layer==="below"&&s.opacity>0));
  assert.ok(1-base.reduce((remain,s)=>remain*(1-s.opacity),1)<.14);
});

test("the display limit changes extent and contour count without changing the fit",()=>{
  const fit=Object.freeze({x:2,y:1,major:2,minor:1,angle:0,count:3});
  assert.equal(displaySigmaLimit(undefined),3);
  for(const invalid of ["","0","5","2.5","04","4x"])assert.equal(displaySigmaLimit(invalid),3);
  for(const limit of [1,2,3,4]){
    const shapes=gaussianShapes(fit,0,true,limit);
    const inner=shapes.filter(s=>s.name.endsWith("concentration contour"));
    assert.equal(inner.length,limit*2-1);
    assert.ok(inner.every((s,i)=>s.line.dash===(i%2?"solid":"dash")));
    const cutoff=shapes.find(s=>s.name==="Concentration cutoff");
    assert.match(shapes[0].path,new RegExp(`^M ${(2+2*limit).toFixed(5)},1.00000 `));
    assert.equal(cutoff.path,shapes[0].path);
    assert.ok(shapes[0].opacity>.025);
  }
  assert.deepEqual(gaussianShapes(fit),gaussianShapes(fit,0,true,3));
});

test("fitted axes rotate together, avoid nodes, and fit in computed camera bounds",()=>{
  const fit={x:2,y:1,major:2,minor:1,angle:Math.PI/6,count:3};
  const rotation=30,limit=4;
  const axis=shapes=>shapes.filter(s=>s.name.endsWith("concentration axis"));
  const shapes=gaussianShapes(fit,rotation,false,limit);
  const bounds=gaussianBounds(fit,rotation,limit);
  assert.equal(axis(shapes).length,4);
  const slope=s=>(s.y1-s.y0)/(s.x1-s.x0);
  assert.ok(Math.abs(slope(axis(shapes)[0])-Math.sqrt(3))<1e-9);
  assert.ok(Math.abs(slope(axis(shapes)[0])*slope(axis(shapes)[2])+1)<1e-9);
  const guide=shapes.filter(s=>s.type==="line");
  assert.equal(guide.filter(s=>s.name==="Fitted mean").length,2);
  for(const s of guide)for(const suffix of ["0","1"]){
    assert.ok(s["x"+suffix]>=bounds.x0-1e-9&&s["x"+suffix]<=bounds.x1+1e-9);
    assert.ok(s["y"+suffix]>=bounds.y0-1e-9&&s["y"+suffix]<=bounds.y1+1e-9);
  }
  const near=axis(shapes)[0];
  assert.equal(axis(gaussianShapes(fit,rotation,false,limit,[{x:near.x0,y:near.y0}])).length,3);
  assert.ok(shapes.some(s=>s.name==="Concentration cutoff"));
  assert.ok(!shapes.some(s=>s.name.endsWith("concentration contour")));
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

test("precomputes all monthly and yearly frames, with no market lookahead or silent gap filling",()=>{
  const nodes=[[0,0],[6,0],[0,4]].map(([x,y],i)=>({
    id:String(i),x,y,history:[{event:"formation",date:"2024-11-15"}],earnings:i?[]:["2025-02-20"],
    annual:[{as_of:"2025-01-15",period_end:"2024-12-31",revenue:12,profit:3,currency:"USD"}],
    pe:[{date:"2024-12-30",pe_ratio:12},{date:"2025-02-15",pe_ratio:10}],
    market_caps:[{market_date:"2025-01-30",as_of:"2025-02-01",market_cap:500,currency:"USD"}],
  }));
  const archive={nodes,edges:[],start:"2024-11-15",cutoff:"2025-03-10",revision:"test-snapshot"};
  const output=buildConcentration(archive),{calendar,metrics}=output;
  assert.deepEqual(output,buildConcentration(archive));
  assert.equal(output.schema,2);
  assert.equal(output.revision,"test-snapshot");
  const dates=["2024-11-30","2024-12-31","2025-01-31","2025-02-28","2025-03-10"];
  for(const key of ["revenue","profit","marketCap","pe"]){
    assert.deepEqual(calendar.month[key].map(r=>r.day),dates);
    assert.deepEqual(calendar.year[key].map(r=>r.day),["2024-12-31","2025-03-10"]);
    assert.deepEqual(calendar.month[key].map(({partial})=>partial),[true,false,false,false,true]);
    assert.ok(calendar.month[key].every(r=>r.total===3));
  }
  assert.equal(calendar.month.pe[1].fit.count,3);
  assert.equal(calendar.month.pe[1].reason,null);
  assert.equal(calendar.month.pe[2].fit,null);
  assert.equal(calendar.month.pe[3].count,2);
  assert.equal(calendar.month.pe[3].reason,"insufficient_observations");
  assert.equal(calendar.month.marketCap[2].count,0);
  assert.equal(calendar.month.marketCap[3].count,0);
  assert.equal(concentrationAt(metrics.pe,"2025-02-16").fit.count,3);
  assert.equal(concentrationAt(metrics.pe,"2025-02-20").fit,null);
  assert.equal(calendar.month.revenue[2].fit.count,3);
});

test("reconstruction is bounded, separate and keeps fresh values before interpolating",()=>{
  const nodes=[[0,0],[6,0],[0,4]].map(([x,y],i)=>({
    id:String(i),x,y,history:[{event:"formation",date:"2023-01-01"}],earnings:[],
    annual:[
      {as_of:"2024-01-15",period_end:"2023-12-31",revenue:3,profit:3,currency:"USD"},
      {as_of:"2025-01-15",period_end:"2024-12-31",revenue:i===0?300:3,profit:3,currency:i===2?"EUR":"USD"},
    ],
    market_caps:[{market_date:"2024-01-20",as_of:"2024-01-20",market_cap:500,currency:"USD"},
      {market_date:"2024-08-21",as_of:"2024-08-21",market_cap:600,currency:"USD"}],
    pe:[{date:"2023-12-20",pe_ratio:8},{date:"2024-02-20",pe_ratio:10},
      {date:"2024-03-10",pe_ratio:-1},{date:"2024-05-20",pe_ratio:13},{date:"2024-07-20",pe_ratio:12}],
  }));
  const {calendar,estimatedCalendar}=buildConcentration({nodes,edges:[],
    start:"2023-10-01",cutoff:"2025-03-01",revision:"reconstruction"});
  const at=(lanes,key,day)=>lanes.month[key].find(r=>r.day===day);
  assert.equal(at(calendar,"pe","2024-01-31").count,0);
  assert.equal(at(estimatedCalendar,"pe","2024-01-31").estimatedCount,3);
  assert.equal(at(estimatedCalendar,"pe","2024-02-29").observedCount,3);
  assert.equal(at(estimatedCalendar,"pe","2024-04-30").fit,null);
  assert.equal(at(estimatedCalendar,"pe","2024-06-30").estimatedCount,3);
  assert.equal(at(estimatedCalendar,"pe","2024-08-31").count,0);
  assert.equal(at(estimatedCalendar,"marketCap","2024-03-31").estimatedCount,0);
  assert.equal(at(estimatedCalendar,"revenue","2024-01-31").observedCount,3);
  const observed=at(calendar,"revenue","2024-07-31");
  const reconstructed=at(estimatedCalendar,"revenue","2024-07-31");
  assert.ok(reconstructed.fit.x<observed.fit.x);
  assert.equal(reconstructed.estimatedCount,2);
  assert.equal(reconstructed.observedCount,1);
  assert.equal(at(estimatedCalendar,"revenue","2025-03-01").estimatedCount,0);
  assert.ok(estimatedCalendar.year.revenue.some(r=>r.estimatedCount===2));
});
