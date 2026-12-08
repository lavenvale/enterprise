import {existsSync,readFileSync,writeFileSync} from "node:fs";
import {join} from "node:path";
import Ajv2020 from "ajv/dist/2020.js";
import {buildOpenAPI,schemaForKind} from "./openapi.mjs";
import {readPublicSurface} from "./public-surface.mjs";

const dist="dist";
const json=path=>JSON.parse(readFileSync(join(dist,path),"utf8"));
const availableMedia=[
  ["/sitemap.xml","Sitemap","Public canonical page sitemap.","application/xml"],
  ["/robots.txt","Robots","Ordinary search and AI crawler directives.","text/plain"],
  ["/llms.txt","LlmPolicy","Publisher notice about automated AI use.","text/plain"],
  ["/enterprise-favicon.svg","Favicon","Enterprise symbol.","image/svg+xml"],
  ["/enterprise-logo.svg","Logo","Enterprise logo.","image/svg+xml"],
  ["/lavenvale-organization-mark.png","OrganizationMark","Lavenvale organization mark.","image/png",{type:"string",contentMediaType:"image/png"}],
].filter(([path])=>existsSync(join(dist,path)));
const surface=readPublicSurface(dist),archive=json("data/archive.json");
const studyData=new Map(surface.gallery.figures.map(({id,data})=>[id,json("gallery/"+data)]));
const spec=buildOpenAPI({surface,archive,studyData,media:availableMedia});
const ajv=new Ajv2020({strict:false,validateFormats:false});
const schemaId="urn:lavenvale:enterprise-openapi-schemas";
ajv.addSchema({$id:schemaId,components:spec.components});
for(const [path,kind] of surface.endpoints){
  const validate=ajv.getSchema(schemaId+"#/components/schemas/"+schemaForKind(kind));
  if(!validate||!validate(json(path)))throw Error(path+": "+ajv.errorsText(validate?.errors));
}
const output=join(dist,"openapi.json");
writeFileSync(output,JSON.stringify(spec,null,2)+"\n");
console.log("Validated "+surface.endpoints.length+" public JSON responses and wrote "+output);
