import {CONCENTRATION_METRICS,DEFAULT_SIGMA_LIMIT,MAX_SIGMA_LIMIT} from "../src/concentration.mjs";
import {optionsOf,framesOf} from "../src/gallery-plots.mjs";
import {RADIUS_SCALES} from "../src/rings.mjs";
import {DEFAULT_FIGURE,DEFAULT_NETWORK_CADENCE,ENTERPRISE_VIEW_KEYS,PLOT_VIEW_KEYS,REGISTRY_VIEW_KEYS,groupPath,playbackRate} from "../src/routes.mjs";
import {describePublicPages,origin} from "./seo.mjs";
import {day,ref,schemas,str} from "./openapi-schemas.mjs";

const archivePath="/data/archive.json",galleryPath="/gallery/index.json";
const registryPath="/data/registry/index.json",issuerPath="/data/lineage/directory.json";
const json="application/json",html="text/html";
const doc="Published read-only URL. Query parameters on HTML open a browser view; static HTML does not apply them to JSON downloads.";
const missing={description:"No published resource at that path."};
const enumOf=(values,fallback,type="string")=>({type,enum:values,...(fallback===undefined?{}:{default:fallback})});
const optionalText={type:"string",maxLength:200};
const networkRoots=[archivePath,"/data/enterprise-population.json","/data/concentration.json","/data/sector-bearings.json"];
const slugTitle=s=>s.split(/[^a-z0-9]+/i).filter(Boolean).map(p=>p[0].toUpperCase()+p.slice(1)).join("");
const op=(name,summary,description,content)=>({operationId:"enterpriseGet"+name,summary,description,
  responses:{"200":{description:"Published resource.",content},"404":missing}});
const asJSON=(name,summary,description,schema)=>op(name,summary,description,{[json]:{schema:ref(schema)}});
const query=(name,description,schema)=>({name,in:"query",required:false,description,schema});
const off=(name,label)=>query(name,label+'; pass "off" to disable.',enumOf(["on","off"],"on"));
const paramSpeed=query("speed","Relative playback speed in the browser.",enumOf([0.5,1,1.5,2].map(playbackRate),playbackRate(null),"number"));
const paramFit=off("fit","Auto-fit during playback");
const paramMetric=query("metric","Weighting measure for the concentration fit.",enumOf(Object.keys(CONCENTRATION_METRICS),"revenue"));
const paramRotation=query("rotation","Degrees of display rotation, clamped to the browser range.",{type:"number",minimum:-90,maximum:90,default:0});
const paramEntity=query("entity","Selected company ID in the public archive /nodes collection.",str);
const paramRelation=query("relation","URL-encoded JSON.stringify([source, target, date, kind]) using one published archive edge.",optionalText);
const paramShading=off("shading","Concentration shading");
const dataDefs={
  "gallery":["Gallery","Study index","Read figures[].data relative to /gallery/ to locate the associated plot specification.","Gallery"],
  "archive":["Archive","Company graph archive","Dated company nodes, relationships and observed financial values. Use /nodes and /edges to filter locally.","Archive"],
  "population":["Population","Market and filing counts","Positive observation counts by source, year and day; not unique companies.","Population"],
  "concentration":["Concentration","Concentration fits","Precomputed distinct month/year calendars and documented or estimated fit observations.","Concentration"],
  "bearings":["SectorBearings","Sector bearings","Published sector weights, angles and dated company allocations. An estimate is not company reporting.","SectorBearings"],
  "registry-index":["RegistryIndex","State registry index","The pages object maps STATE:report keys to ordered, relative filenames. Index coverage and filing counts differ.","RegistryIndex"],
  "ownership":["Ownership","Reviewed ownership claims","Each claim is [owner, entity, kind, day, percent-or-null, source, locator]. IDs are local to this document.","Ownership"],
  "issuer-index":["IssuerDirectory","Issuer directory","For a matching entries[].id, take its shard, append .json under /data/lineage/, then read the object keyed by the exact issuer ID.","IssuerDirectory"],
};
const templates={
  "study":{name:"StudyData",summary:"Published study data",description:"Select the figure in /gallery/index.json and resolve its data member relative to /gallery/. This specification describes its published frames, series or rows; a network study uses the graph archive for nodes and edges.",
    path:"/gallery/data/{study}.json",prefix:"/gallery/data/",variable:"study",schema:"Study",manifest:galleryPath,field:"/figures/*/data",resolution:"Resolve each relative data value against /gallery/."},
  "registry-page":{name:"RegistryPage",summary:"One published state filing page",description:"Use an exact filename in /data/registry/index.json pages[STATE:report]. The HTML page query is one-based, but filenames must come from the index.",
    path:"/data/registry/{registryPage}.json",prefix:"/data/registry/",variable:"registryPage",schema:"RegistryPage",manifest:registryPath,field:"/pages/{STATE:report}/*",resolution:"Append the filename with its existing .json extension to /data/registry/."},
  "issuer-shard":{name:"IssuerShard",summary:"Published issuer history shard",description:"Use /data/lineage/directory.json entries[].shard, then select the returned record by its corresponding entries[].id.",
    path:"/data/lineage/{issuerShard}.json",prefix:"/data/lineage/",variable:"issuerShard",schema:"IssuerShard",manifest:issuerPath,field:"/entries/*/shard",resolution:"Append .json to the shard value and resolve against /data/lineage/."},
};
export function schemaForKind(kind){
  const schema=dataDefs[kind]?.[3]??templates[kind]?.schema;
  if(!schema)throw Error("Undocumented Enterprise data kind: "+kind);
  return "Enterprise"+schema;
}
const suffixFor=(value,prefix)=>{
  if(!value.startsWith(prefix)||!/^[-a-z0-9]+\.json$/.test(value.slice(prefix.length)))throw Error("Not an allowlisted public filename: "+value);
  return value.slice(prefix.length,-5);
};

function studyQuery(spec){
  const frames=spec?framesOf(spec):[],options=spec?optionsOf(spec,0):[];
  const option=options.length
    ? query("option","Series or cohort selected in the plot.",enumOf(options,options[0]))
    : query("option","Plot selector, where the figure advertises choices.",optionalText);
  const params={
    frame:query("frame","Exact observation label from the study data. If not supplied, day selects the latest frame at or before it; otherwise the latest observation is shown.",
      spec?.kind==="network"?day:optionalText),
    option,hidden:query("hidden","Comma-separated zero-based series indexes for figures that support toggling multiple plotted series.",{type:"string",pattern:"^\\d+(,\\d+)*$"}),
    fit:paramFit,speed:paramSpeed,entity:paramEntity,relation:paramRelation,metric:paramMetric,rotation:paramRotation,shading:paramShading,
  };
  return PLOT_VIEW_KEYS.map(key=>params[key]).filter(({name})=>{
    if(!spec)return true; // /studies/ can select either annual or monthly via cadence.
    if(spec.kind==="network")return ["frame","fit","speed","entity","relation","metric","rotation","shading"].includes(name);
    return (name==="option"&&options.length>0)||(frames.length>1&&["frame","fit","speed"].includes(name))
      ||(name==="hidden"&&spec.columns?.length>1);
  });
}

function networkQuery(dateParam,issuers){
  const params={
    rings:query("rings","Radius scaling applied to the financial rings.",enumOf(RADIUS_SCALES.map(scale=>scale.id),"sqrt")),
    fit:paramFit,speed:paramSpeed,names:off("names","Company names on the plot"),
    detail:query("detail","Side-panel section for the selected entity.",enumOf(["timeline","connections","financials"],"timeline")),
    relation:paramRelation,metric:paramMetric,rotation:paramRotation,shading:paramShading,
    fitEvidence:query("fitEvidence","Use only documented values, or use the separately labelled reconstructed series.",enumOf(["documented","reconstructed"],"documented")),
    sigma:off("sigma","Sigma contour rings"),
    sigmaLimit:query("sigmaLimit","Maximum displayed standard-deviation contour.",{type:"integer",minimum:1,maximum:MAX_SIGMA_LIMIT,default:DEFAULT_SIGMA_LIMIT}),
    layout:query("layout","Relationship layout or sector bearings.",enumOf(["relationships","sectors"],"relationships")),
    mixGlyph:query("mixGlyph","Show disclosed revenue mix on sector-bearing layouts.",enumOf(["off","on"],"off")),
    issuer:query("issuer","Entity ID from the public issuer directory.",optionalText),
    issuerQuery:query("issuerQuery","Local issuer directory name, CIK or ticker text filter.",optionalText),
    reviewed:query("reviewed",'Pass "yes" to limit the local issuer directory to individually researched entries.',enumOf(["yes"])),
  };
  return [dateParam,query("cadence","Timeline playback increment.",enumOf(["month","year"],DEFAULT_NETWORK_CADENCE)),
    paramEntity,query("q","Local company search by name, documented state or ID.",str),
    query("scope","Show all visible companies or only the selected company and its neighbors.",enumOf(["all","connected"],"all")),
    ...ENTERPRISE_VIEW_KEYS.filter(key=>issuers||!["issuer","issuerQuery","reviewed"].includes(key)).map(key=>params[key])];
}
function registryQuery(registry){
  const byState=Object.fromEntries(registry.states.map(s=>[s.state,s.sources.filter(({key})=>registry.pages[s.state+":"+key]?.length).map(({key})=>key)]));
  const states=Object.keys(byState),reports=[...new Set(Object.values(byState).flat())].sort();
  const params={
    state:query("state","Published two-letter state code; a known state may have no public filing samples.",enumOf(states,states.includes("OH")?"OH":states[0])),
    report:{...query("report","Report valid for the selected state; its first published report is the default.",reports.length?enumOf(reports):str),
      "x-lavenvale-valid-values-by-state":byState},
    page:query("page","One-based report page. Clamped to the number of filenames published for that state and report.",
      {type:"integer",minimum:1,maximum:99999999,default:1}),
    ownership:query("ownership",'Pass "show" to display the reviewed ownership evidence.',enumOf(["show"])),
  };
  return REGISTRY_VIEW_KEYS.map(key=>params[key]);
}

export function buildOpenAPI({surface,archive,studyData,media}){
  const {gallery,registry,endpoints}=surface;
  const paths={},byId=new Map(gallery.figures.map(figure=>[figure.id,figure]));
  const dateParam=query("day","ISO calendar day. Browser selection uses the release cutoff by default, and clamps to the documented timeline bounds.",
    {...day,default:archive.cutoff,"x-lavenvale-start-date":archive.start,"x-lavenvale-cutoff-date":archive.cutoff});
  for(const page of describePublicPages(gallery)){
    const slug=page.path.split("/").filter(Boolean).at(-1),figure=byId.get(slug);
    const operation=op("Page"+(slugTitle(page.path)||"Home"),page.heading,page.description+" "+doc,{[html]:{schema:str}});
    operation["x-lavenvale-canonical"]=page.canonical;
    operation["x-lavenvale-view-state-only"]=true;
    let data=[];
    if(page.path.startsWith("/studies/")){
      const group=gallery.figures.filter(f=>"/studies/"+groupPath(f.group)+"/"===page.path);
      const defaultStudy=byId.get(DEFAULT_FIGURE);
      const spec=figure?studyData.get(figure.id):undefined;
      operation.parameters=[query("day","Optional as-of day for studies with dated frames; defaults to the most recent published frame.",day)];
      if(group.length)operation.parameters.push(...group.flatMap(f=>studyQuery(studyData.get(f.id)).map(parameter=>({...parameter,name:"p."+f.id+"."+parameter.name}))));
      else operation.parameters.push(...studyQuery(spec));
      if(page.path==="/studies/")operation.parameters.push(query("cadence","Select the annual study by default, or use month to open the monthly study.",enumOf(["year","month"],"year")));
      const selected=group.length?group:figure?[figure]:[defaultStudy,byId.get("enterprises-monthly")].filter(Boolean);
      data=[galleryPath,...selected.map(f=>"/gallery/"+f.data),...(selected.some(f=>f.kind==="network")?networkRoots:[])];
    }else if(page.path==="/enterprises/registries/"){
      operation.parameters=registryQuery(registry);data=[registryPath,"/data/registry/ownership.json"];
    }else if(page.path==="/sources/"){
      data=[archivePath,registryPath,galleryPath];
    }else {
      const issuer=page.path==="/enterprises/issuers/";
      operation.parameters=networkQuery(dateParam,issuer);
      data=[...networkRoots,...(issuer?[issuerPath]:[])];
    }
    operation["x-lavenvale-plot-data"]=data;
    paths[page.path]={get:operation};
  }

  for(const [path,kind] of endpoints){
    const definition=dataDefs[kind];
    if(definition)paths[path]={get:asJSON(...definition)};
    else if(!templates[kind])throw Error("Unknown Enterprise public data kind: "+kind);
  }
  for(const [kind,config] of Object.entries(templates)){
    const values=endpoints.filter(([,type])=>type===kind).map(([path])=>suffixFor(path,config.prefix)).sort();
    if(!values.length)continue;
    const operation=asJSON(config.name,config.summary,config.description,config.schema);
    operation.parameters=[{name:config.variable,in:"path",required:true,
      description:"One filename stem declared in the published manifest, without the .json suffix.",schema:enumOf(values)}];
    paths[config.path]={get:operation};
    paths[config.manifest].get["x-lavenvale-traversal"]={
      field:config.field,operationId:operation.operationId,pathTemplate:config.path,resolution:config.resolution,
    };
  }
  for(const [path,key,description,mime,representation] of media){
    paths[path]={get:op(key,description,description,{[mime]:{schema:representation??str}})};
  }
  paths["/openapi.json"]={get:asJSON("OpenAPI","Enterprise OpenAPI contract","This OpenAPI 3.1 document.", "OpenAPI")};
  return {openapi:"3.1.0",info:{
    title:"Lavenvale Enterprise public atlas",version:"1.0.0",
    description:"Read-only contract for the released Enterprise atlas. JSON endpoints serve static public snapshots. Browser dates, filters and display controls are view state, not server-side API queries. No API writes, raw registries or private collection files are exposed by this contract.",
  },servers:[{url:origin}],paths:Object.fromEntries(Object.entries(paths).sort(([a],[b])=>a.localeCompare(b))),
  components:{schemas},"x-lavenvale-revision":archive.revision};
}
