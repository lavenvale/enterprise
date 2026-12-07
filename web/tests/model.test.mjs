import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {clampDay,hashFromState,moveDate,observed,populationAt,stateFromHash,usableLink} from "../src/model.mjs";
const archive=JSON.parse(readFileSync(new URL("../public/data/archive.json",import.meta.url)));
const population=JSON.parse(readFileSync(new URL("../public/data/enterprise-population.json",import.meta.url)));

test("first, partial, and last timeline dates are valid",()=>{
  assert.equal(clampDay("1770-01-01",archive),"1776-01-01");
  assert.equal(moveDate(archive.start,"month",archive),"1776-01-31");
  assert.equal(moveDate("1776-01-31","month",archive),"1776-02-29");
  assert.equal(moveDate(archive.start,"year",archive),"1776-12-31");
  assert.equal(moveDate(archive.cutoff,"month",archive),archive.cutoff);
  assert.equal(clampDay("1876-02-31",archive),archive.cutoff);
});
test("coverage gaps, calendar resets and positive historical populations",()=>{
  assert.equal(populationAt(population,"1776-12-31","yale"),null);
  assert.ok(populationAt(population,"1901-12-31","yale")>0);
  assert.equal(populationAt(population,"1940-12-31","wiki"),null);
  assert.ok(populationAt(population,"2017-12-31","wiki")>2000);
  assert.equal(populationAt(population,"2019-01-01","wiki"),null);
  assert.ok(populationAt(population,archive.cutoff,"sec")>5000);
});
test("filter applies to named nodes, not source populations",()=>{
  const view=observed(archive,"1905-12-31",{query:"Carnegie"});
  assert.equal(view.nodes.length,1);
  assert.match(view.nodes[0].name,/Carnegie/);
  const closedAfter=observed(archive,"1920-12-31");
  assert.ok(!closedAfter.nodes.some(n=>n.id==="first-bank-of-us"));
  assert.ok(observed(archive,"1810-12-31").nodes.some(n=>n.id==="first-bank-of-us"));
});
test("view can be shared safely; unsafe URL schemes are rejected",()=>{
  const state={tab:"enterprises",day:"1901-05-01",query:"steel & iron",selected:"carnegie-steel",scope:"connected",cadence:"year"};
  assert.deepEqual(stateFromHash(hashFromState(state),archive),state);
  assert.equal(usableLink("javascript:alert(1)"),null);
  assert.equal(usableLink("https://www.sec.gov/"),"https://www.sec.gov/");
});

test("the corporate network is the default without changing explicit workspace links",()=>{
  assert.equal(stateFromHash("",archive).tab,"enterprises");
  assert.equal(stateFromHash("#tab=unknown",archive).tab,"enterprises");
  const study=stateFromHash("#tab=studies&figure=enterprises-monthly");
  assert.equal(study.day,null);
  assert.equal(new URLSearchParams(hashFromState(study).slice(1)).get("figure"),"enterprises-monthly");
  for(const tab of ["studies","enterprises","sources"]){
    assert.equal(stateFromHash("#tab="+tab,archive).tab,tab);
  }
});
