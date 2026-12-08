import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,mkdirSync,writeFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {dirname,join} from "node:path";
import {publicPageRoutes,readPublicSurface} from "../scripts/public-surface.mjs";

const gallery={version:2,figures:[
  {id:"enterprises-annual",group:"Enterprises",data:"data/enterprises-annual.json"},
  {id:"enterprises-monthly",group:"Enterprises",data:"data/enterprises-monthly.json"},
]};
function fixture(path){
  const dist=mkdtempSync(join(tmpdir(),"enterprise-surface-"));
  const add=(relative,data)=>{
    const file=join(dist,relative);
    mkdirSync(dirname(file),{recursive:true});
    writeFileSync(file,JSON.stringify(data));
  };
  for(const [file,data] of [
    ["gallery/index.json",gallery],["data/registry/index.json",{pages:{"OH:first":["oh-first-001.json"]}}],
    ["data/lineage/directory.json",{entries:[{shard:"part-001"},{shard:"part-001"}]}],
    ...["archive","enterprise-population","concentration","sector-bearings","registry/ownership","registry/oh-first-001","lineage/part-001"].map(n=>["data/"+n+".json",{}]),
    ...gallery.figures.map(({data})=>["gallery/"+data,{}]),
    ...publicPageRoutes(gallery).map(route=>[route+"index.html",{}]),
  ])if(file!==path)add(file,data);
  return {dist,add};
}
test("one route inventory drives the aliases, studies and groups",()=>{
  const listed=publicPageRoutes(gallery);
  assert(listed.includes("/")&&listed.includes("/studies/group-enterprises/")&&listed.includes("/enterprises/registries/"));
  assert.equal(listed.filter(x=>x==="/studies/group-enterprises/").length,1);
  assert.throws(()=>publicPageRoutes({...gallery,figures:[...gallery.figures,{id:"unknown",group:"Enterprises"}]}),/Invalid public plot route/);
});
test("inventory deduplicates shared endpoints and refuses missing or unclassified output",()=>{
  const {dist,add}=fixture();
  assert.equal(readPublicSurface(dist).endpoints.filter(([p])=>p==="/data/lineage/part-001.json").length,1);
  add("data/unclassified.json",{});
  assert.throws(()=>readPublicSurface(dist),/no declared contract/);
  assert.throws(()=>readPublicSurface(fixture("data/registry/oh-first-001.json").dist),/Missing referenced data endpoint/);
  assert.throws(()=>readPublicSurface(fixture("/enterprises/registries/index.html").dist),/Missing materialized page/);
});
