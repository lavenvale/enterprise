import {readFileSync,mkdirSync,writeFileSync} from "node:fs";
import {join} from "node:path";
import {DEFAULT_FIGURE,figurePath,groupPath} from "../src/routes.mjs";

// GitHub Pages serves each shared view directly without an SPA/404 redirect.
const dist="dist",html=readFileSync(join(dist,"index.html"),"utf8");
const manifest=JSON.parse(readFileSync(join(dist,"gallery","index.json"),"utf8"));
if(!manifest.figures.some(({id})=>id===DEFAULT_FIGURE))throw Error("Missing default linked study");
const paths=new Set(["studies","enterprises","enterprises/network","enterprises/issuers","enterprises/registries","sources"]);
for(const {id,group} of manifest.figures){
  if(figurePath(id)!==id)throw Error("Invalid plot path: "+id);
  paths.add("studies/"+id);
  paths.add("studies/"+groupPath(group));
}
for(const path of paths){
  const directory=join(dist,path);
  mkdirSync(directory,{recursive:true});
  writeFileSync(join(directory,"index.html"),html.replace(
    'rel="canonical" href="https://enterprise.lavenvale.com/"',
    'rel="canonical" href="https://enterprise.lavenvale.com/'+path+'/"',
  ));
}
console.log("Wrote "+paths.size+" direct view routes");
