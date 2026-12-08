import {readFileSync,mkdirSync,writeFileSync} from "node:fs";
import {join} from "node:path";
import {describePublicPages,publicSitemap,renderLanding} from "./seo.mjs";

// GitHub Pages serves only declared landing pages directly, without an SPA/404 redirect.
const dist="dist",html=readFileSync(join(dist,"index.html"),"utf8");
const manifest=JSON.parse(readFileSync(join(dist,"gallery","index.json"),"utf8"));
const pages=describePublicPages(manifest);
for(const page of pages){
  const directory=join(dist,page.path);
  mkdirSync(directory,{recursive:true});
  writeFileSync(join(directory,"index.html"),renderLanding(html,page,pages));
}
writeFileSync(join(dist,"sitemap.xml"),publicSitemap(pages));
console.log("Wrote "+pages.length+" direct view routes and a canonical sitemap");
