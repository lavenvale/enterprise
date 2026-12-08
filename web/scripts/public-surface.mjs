import {existsSync,readdirSync,readFileSync} from "node:fs";
import {join,relative} from "node:path";
import {DEFAULT_FIGURE,figurePath,groupPath} from "../src/routes.mjs";

const read=(dist,path)=>JSON.parse(readFileSync(join(dist,path),"utf8"));

export function publicPageRoutes(gallery){
  if(gallery.version!==2||!gallery.figures.some(f=>f.id===DEFAULT_FIGURE))throw Error("Missing default linked study");
  const paths=new Set(["/","/studies/","/enterprises/","/enterprises/network/","/enterprises/issuers/","/enterprises/registries/","/sources/"]);
  for(const {id,group} of gallery.figures){
    const category=groupPath(group);
    if(figurePath(id)!==id||figurePath(category)!==category)throw Error("Invalid public plot route: "+id+" / "+category);
    paths.add("/studies/"+id+"/");
    paths.add("/studies/"+category+"/");
  }
  return [...paths].sort();
}

export function readPublicSurface(dist="dist"){
  const gallery=read(dist,"gallery/index.json"),registry=read(dist,"data/registry/index.json"),lineage=read(dist,"data/lineage/directory.json");
  const kinds=new Map([
    ["/gallery/index.json","gallery"],["/data/archive.json","archive"],["/data/enterprise-population.json","population"],
    ["/data/concentration.json","concentration"],["/data/sector-bearings.json","bearings"],
    ["/data/registry/index.json","registry-index"],["/data/registry/ownership.json","ownership"],
    ["/data/lineage/directory.json","issuer-index"],
  ]);
  for(const {data} of gallery.figures)if(data)kinds.set("/gallery/"+data,"study");
  for(const files of Object.values(registry.pages))for(const name of files)kinds.set("/data/registry/"+name,"registry-page");
  for(const {shard} of lineage.entries)kinds.set("/data/lineage/"+shard+".json","issuer-shard");
  for(const path of kinds.keys()){
    if(!/^\/(?:[\w.-]+\/)*[\w.-]+\.json$/.test(path)||path.split("/").some(p=>p===".."||p==="."))throw Error("Unsafe data path "+path);
    if(!existsSync(join(dist,path)))throw Error("Missing referenced data endpoint "+path);
  }
  for(const root of ["data","gallery"]){
    for(const entry of readdirSync(join(dist,root),{recursive:true,withFileTypes:true})){
      if(entry.isFile()&&entry.name.endsWith(".json")){
        const path="/"+relative(dist,join(entry.parentPath,entry.name)).replaceAll("\\","/");
        if(!kinds.has(path))throw Error("Published JSON has no declared contract: "+path);
      }
    }
  }
  const routes=publicPageRoutes(gallery);
  for(const path of routes)if(!existsSync(join(dist,path,"index.html")))throw Error("Missing materialized page "+path);
  return {routes,endpoints:[...kinds].sort(),gallery,registry};
}
