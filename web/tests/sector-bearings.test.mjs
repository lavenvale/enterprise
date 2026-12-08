import assert from "node:assert/strict";
import {test} from "node:test";
import {readFileSync} from "node:fs";
import {companyBearing,sectorLayout} from "../src/sector-bearings.mjs";

const data=JSON.parse(readFileSync(new URL("../../studies/enterprises/sectors/sector-bearings.json",import.meta.url)));
const day="2026-12-01";
const node=id=>({id,x:3,y:4});

test("the pinned published BEA table has 15 normalized buyer profiles and a fixed anchor",()=>{
  assert.equal(data.version,"bea-use-sector-2025-2026-09-30-v1");
  assert.equal(data.source.url,"https://apps.bea.gov/industry/release/zip/SUPPLY-USE.zip");
  assert.equal(data.source.publication,"2026-09-30");
  assert.equal(data.source.year,2025);
  assert.match(data.source.workbookSha256,/^[a-f0-9]{64}$/);
  assert.equal(data.order[0],"11");
  assert.equal(data.order.length,15);
  assert.deepEqual([...new Set(data.order)].sort(),Object.keys(data.sectors).sort());
  for(const [index,id] of data.order.entries()){
    const {buyers,angle,buyerAmountsMillionsUSD}=data.sectors[id];
    assert.ok(Math.abs(angle-2*Math.PI*index/15)<1e-8);
    assert.ok(Math.abs(Object.values(buyers).reduce((sum,x)=>sum+x,0)-1)<1e-8);
    assert.deepEqual(Object.keys(buyers).sort(),Object.keys(data.buyerLabels).sort());
    assert.ok(Object.values(buyerAmountsMillionsUSD).every(x=>x===null||x>=0));
  }
  assert.equal(data.sectors["11"].buyerAmountsMillionsUSD["31G"],428086);
  assert.equal(data.sectors["44RT"].buyerAmountsMillionsUSD["11"],null);
});

test("company bearings remain unknown before the dated filing; after filing expose the evidence",()=>{
  for(const [id,records] of Object.entries(data.companies)){
    assert.equal(companyBearing(node(id),data,"1900-12-31").status,"unknown");
    const evidence=companyBearing(node(id),data,records[0].from);
    assert.equal(evidence.source,records[0].source);
    assert.match(evidence.source,/^https:\/\/www\.sec\.gov\//);
  }
  const bank=companyBearing(node("jpmorgan-chase"),data,day);
  assert.equal(bank.status,"estimated");
  assert.equal(bank.sector,"FIRE");
  assert.equal(bank.from,"2026-02-13");
  assert.equal(companyBearing(node("chevron"),data,day).status,"mixed");
  assert.equal(companyBearing(node("not-in-snapshot"),data,day).angle,null);
});

test("Amazon's sector estimates use the filed revenue by activity, not total scale or buyer labels",()=>{
  const a=companyBearing(node("amazon"),data,day);
  assert.equal(a.basis,"segment-revenue");
  assert.equal(a.from,"2026-02-06");
  assert.equal(a.status,"estimated");
  assert.ok(Math.abs(a.coverage-(716924-5935)/716924)<1e-12);
  assert.ok(Math.abs(a.sectorRevenueShares["44RT"]-464010/716924)<1e-12);
  assert.ok(Math.abs(a.sectorRevenueShares["51"]-178344/716924)<1e-12);
  assert.notEqual(a.angle,data.sectors["44RT"].angle);
  const [resized,unmapped]=sectorLayout([node("amazon"),node("missing")],data,day,()=>15);
  assert.ok(Math.abs(Math.hypot(resized.x,resized.y)-15)<1e-12);
  assert.equal(resized.sectorBearing.angle,a.angle);
  assert.deepEqual([unmapped.x,unmapped.y],[3,4]);
});

test("circular weights wrap correctly; antipodal, incomplete and expired mixes remain unresolved",()=>{
  const catalogs=(angles,revenues,ul)=>({schema:1,sectors:Object.fromEntries(angles.map((angle,i)=>[i,{angle}])),
    companies:{example:[{from:"2024-01-01",until:ul,segments:revenues.map((revenue,sector)=>({revenue,sector}))}]}});
  const a=companyBearing(node("example"),catalogs([Math.PI/12,2*Math.PI-Math.PI/12],[100,100]),day);
  assert.equal(a.status,"estimated");
  assert.ok(Math.min(a.angle,2*Math.PI-a.angle)<1e-9);
  assert.equal(companyBearing(node("example"),catalogs([0,Math.PI],[100,100]),day).status,"mixed");
  assert.equal(companyBearing(node("example"),catalogs([0],[85,15]),day).status,"mixed");
  assert.equal(companyBearing(node("example"),catalogs([0],[100],"2026-12-01"),day).status,"unknown");
  assert.equal(sectorLayout([node("example")],catalogs([0],[100]),day,()=>NaN)[0].sectorBearing.basis,"missing-radius");
});
