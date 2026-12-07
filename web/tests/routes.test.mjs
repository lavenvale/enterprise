import assert from "node:assert/strict";
import {test} from "node:test";
import {DEFAULT_FIGURE,routeState,viewPath} from "../src/routes.mjs";

const parse=(address,bounds)=>routeState(new URL(address,"https://enterprise.lavenvale.com"),bounds);
const archive={start:"1776-01-01",cutoff:"2026-12-07"};

test("homepage and old enterprise links choose the corporate network",()=>{
  assert.equal(viewPath(parse("/",archive)),"/enterprises/network/?day=2026-12-07");
  const view=parse("/#tab=enterprises&day=1901-12-31&entity=carnegie-steel&rings=linear&speed=1.5",archive);
  assert.equal(viewPath(view),"/enterprises/network/?day=1901-12-31&entity=carnegie-steel&rings=linear&speed=1.5");
});

test("study paths select only the corporate library and preserve their state",()=>{
  assert.equal(parse("/studies/").figure,DEFAULT_FIGURE);
  assert.equal(parse("/#tab=studies&cadence=month").figure,"enterprises-monthly");
  assert.equal(parse("/studies/state-history/").figure,DEFAULT_FIGURE);
  const path="/studies/group-enterprises/?p.enterprises-monthly.frame=1901-12-31&p.enterprises-monthly.speed=2";
  assert.equal(viewPath(parse(path)),path);
});

test("issuer routes preserve directory queries and scoped settings",()=>{
  const path="/enterprises/issuers/?issuer=cik-15&issuerQuery=Natural+Gas&reviewed=yes";
  assert.equal(viewPath(parse(path)),path);
});

test("registry coverage has a static direct link",()=>{
  assert.equal(viewPath(parse("/enterprises/registries/")),"/enterprises/registries/");
  assert.equal(viewPath(parse("/#tab=enterprises&workspace=registries")),"/enterprises/registries/");
});

test("registry state, report, page, and ownership visibility round trip without network controls",()=>{
  const path="/enterprises/registries/?state=OH&report=mergers-consolidations&page=2&ownership=show";
  assert.equal(viewPath(parse(path)),path);
  assert.equal(viewPath(parse(path+"&day=2026-12-07&rings=linear",archive)),path);
});
