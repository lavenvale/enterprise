import {readFileSync} from "node:fs";
import test from "node:test";
import assert from "node:assert/strict";
import {buildOpenAPI} from "../scripts/openapi.mjs";
import {publicPageRoutes} from "../scripts/public-surface.mjs";

const figures=JSON.parse(readFileSync(new URL("../scripts/gallery-sources.json",import.meta.url))).figures
  .map(figure=>({...figure,data:"data/"+figure.id+".json",kind:figure.id==="enterprise-cluster"?"scatter":figure.id==="enterprise-firms"?"series":"network"}));
const gallery={version:2,figures};
const registry={states:[
  {state:"AK",sources:[]},{state:"OH",sources:[{key:"first"},{key:"coverage-only"}]},
],pages:{"OH:first":["oh-first-000.json"]}};
const publicData=[
  ["/data/archive.json","archive"],["/gallery/index.json","gallery"],["/data/registry/index.json","registry-index"],
  ["/data/registry/oh-first-000.json","registry-page"],["/data/lineage/directory.json","issuer-index"],
  ["/data/lineage/records-01.json","issuer-shard"],...figures.map(({data})=>["/gallery/"+data,"study"]),
];
const inputs={surface:{gallery,registry,endpoints:publicData},archive:{start:"1776-01-01",cutoff:"2026-12-08",revision:"a".repeat(64)},
  studyData:new Map(figures.map(({id,kind})=>[id,{kind,frames:kind==="network"?["1776-12-31","2026-12-08"]:[]} ])),media:[]};
const doc=buildOpenAPI(inputs);
const parameters=path=>Object.fromEntries(doc.paths[path].get.parameters.map(parameter=>[parameter.name,parameter]));

test("the release offers only allowed read operations and exact fragment names",()=>{
  assert.equal(doc.openapi,"3.1.0");
  assert.deepEqual(doc.servers,[{url:"https://enterprise.lavenvale.com"}]);
  assert(doc.paths["/openapi.json"]);
  for(const path of publicPageRoutes(gallery))assert(doc.paths[path].get["x-lavenvale-view-state-only"]===true);
  const ids=Object.values(doc.paths).map(path=>{
    assert.deepEqual(Object.keys(path),["get"]);
    assert(path.get.operationId.startsWith("enterprise"));
    return path.get.operationId;
  });
  assert.equal(new Set(ids).size,ids.length);
  assert.deepEqual(parameters("/data/registry/{registryPage}.json").registryPage.schema.enum,["oh-first-000"]);
  assert.deepEqual(parameters("/data/lineage/{issuerShard}.json").issuerShard.schema.enum,["records-01"]);
  assert.deepEqual(parameters("/gallery/data/{study}.json").study.schema.enum,figures.map(f=>f.id).sort());
  assert.throws(()=>buildOpenAPI({...inputs,surface:{...inputs.surface,endpoints:[...publicData,["/data/registry/../private.json","registry-page"]]}}),
    /Not an allowlisted public filename/);
  assert.equal(doc.paths["/data/archive.json"].get.parameters,undefined);
  assert.equal(doc.paths["/data/registry/index.json"].get["x-lavenvale-traversal"].field,"/pages/{STATE:report}/*");
  assert.equal(doc.paths["/data/registry/{registryPage}.json"].get.parameters[0].in,"path");
  assert(!Object.keys(doc.paths).some(path=>path.includes("?")||/\.sqlite|\.csv|\/raw\//.test(path)));
});

test("interactive HTML parameters describe the actual browser domains and defaults",()=>{
  const net=parameters("/enterprises/network/");
  assert.deepEqual(net.cadence.schema.enum,["month","year"]);
  assert.equal(net.cadence.schema.default,"year");
  assert.equal(net.day.schema.default,"2026-12-08");
  assert.equal(net.day.schema["x-lavenvale-start-date"],"1776-01-01");
  assert.deepEqual(net.scope.schema.enum,["all","connected"]);
  assert.deepEqual(net.metric.schema.enum,["revenue","profit","marketCap","pe"]);
  assert.equal(net.rings.schema.default,"sqrt");
  assert.equal(net.sigmaLimit.schema.default,3);
  assert.deepEqual(parameters("/enterprises/registries/").report["x-lavenvale-valid-values-by-state"],{AK:[],OH:["first"]});
  assert.equal(parameters("/enterprises/registries/").page.schema.default,1);
  assert(parameters("/enterprises/issuers/").issuer);
  assert(parameters("/studies/group-enterprises/")["p.enterprises-monthly.frame"]);
  assert.equal(parameters("/studies/").cadence.schema.default,"year");
  assert.equal(doc.paths["/enterprises/network/"].get["x-lavenvale-canonical"],"/");
});
