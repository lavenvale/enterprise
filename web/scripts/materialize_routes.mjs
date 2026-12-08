import {readFileSync,mkdirSync,writeFileSync} from "node:fs";
import {join} from "node:path";
import {publicPageRoutes} from "./public-surface.mjs";

// GitHub Pages serves each shared view directly without an SPA/404 redirect.
const dist="dist",html=readFileSync(join(dist,"index.html"),"utf8");
const manifest=JSON.parse(readFileSync(join(dist,"gallery","index.json"),"utf8"));
const paths=publicPageRoutes(manifest).filter(path=>path!=="/");
for(const path of paths){
  const directory=join(dist,path);
  mkdirSync(directory,{recursive:true});
  writeFileSync(join(directory,"index.html"),html.replace(
    'rel="canonical" href="https://enterprise.lavenvale.com/"',
    'rel="canonical" href="https://enterprise.lavenvale.com'+path+'"',
  ));
}
console.log("Wrote "+paths.length+" direct view routes");
