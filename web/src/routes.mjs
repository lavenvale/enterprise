import {stateFromHash} from "./model.mjs";

export const DEFAULT_FIGURE = "enterprises-annual";
export const DEFAULT_NETWORK_CADENCE = "year";
const figureIds=new Set([DEFAULT_FIGURE,"enterprises-monthly","enterprise-firms","enterprise-cluster","group-enterprises"]);
const slug=/^[a-z0-9][a-z0-9-]{0,110}$/;
export const PLOT_VIEW_KEYS=Object.freeze(["frame","option","hidden","fit","speed","entity","relation","metric","rotation","shading"]);
export const REGISTRY_VIEW_KEYS=Object.freeze(["state","report","page","ownership"]);
export const ENTERPRISE_VIEW_KEYS=Object.freeze(["rings","fit","speed","names","detail","relation","metric","rotation","shading","fitEvidence","sigma","sigmaLimit","layout","mixGlyph","issuer","issuerQuery","reviewed"]);
const clean=(value)=>typeof value==="string"?value.slice(0,200):"";
export function groupPath(group){
  return "group-"+group.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g,"").replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"");
}
export function figurePath(value){
  if(value?.startsWith("all:"))value=groupPath(value.slice(4));
  return figureIds.has(value)?value:DEFAULT_FIGURE;
}
export function routeState({pathname,search,hash},bounds){
  const legacy=new URLSearchParams((hash??"").replace(/^#/,""));
  let tab="enterprises",figure,workspace="network";
  const path=(pathname??"/").split("/").filter(Boolean);
  const legacyRoute=legacy.has("tab")&&!path.length;
  const query=legacyRoute?legacy:new URLSearchParams(search??"");
  if(legacyRoute){
    tab=["studies","sources"].includes(legacy.get("tab"))?legacy.get("tab"):"enterprises";figure=legacy.get("figure");
    if(tab==="enterprises"&&["issuers","registries"].includes(legacy.get("workspace")))workspace=legacy.get("workspace");
  }else if(["studies","enterprises","sources"].includes(path[0])){
    tab=path[0];
    figure=path[1];
    if(tab==="enterprises"&&["issuers","registries"].includes(path[1]))workspace=path[1];
  }
  if(tab==="studies"&&!figure&&query.get("cadence")==="month")figure="enterprises-monthly";
  const core=new URLSearchParams(query);core.set("tab",tab);
  if(tab==="studies"&&figure)core.set("figure",figure);
  const state=stateFromHash("#"+core.toString(),tab==="enterprises"?bounds:undefined);
  if(state.tab==="studies"){
    state.figure=figurePath(figure);
    state.plots={};
    if(state.figure.startsWith("group-")){
      for(const [key,value] of query){
        const parts=/^p\.([a-z0-9][a-z0-9-]{0,110})\.([a-z]+)$/.exec(key);
        if(parts&&PLOT_VIEW_KEYS.includes(parts[2]))(state.plots[parts[1]]??={})[parts[2]]=clean(value);
      }
    }else{
      state.plots[state.figure]=Object.fromEntries(PLOT_VIEW_KEYS.filter(key=>query.has(key)).map(key=>[key,clean(query.get(key))]));
    }
  }
  if(state.tab==="enterprises"){
    state.workspace=workspace;
    if(workspace!=="registries")state.cadence=query.get("cadence")==="month"?"month":DEFAULT_NETWORK_CADENCE;
    for(const key of workspace==="registries"?REGISTRY_VIEW_KEYS:ENTERPRISE_VIEW_KEYS)if(query.has(key))state[key]=clean(query.get(key));
  }
  return state;
}
export function viewPath(state){
  const q=new URLSearchParams();
  const set=(key,value)=>{if(value!==undefined&&value!==null&&value!=="")q.set(key,String(value));};
  if(state.tab==="studies"){
    const id=figurePath(state.figure);
    set("day",state.day);
    if(state.cadence==="year")set("cadence","year");
    if(id.startsWith("group-")){
      for(const plot of Object.keys(state.plots??{}).sort()){
        if(!slug.test(plot))continue;
        for(const key of PLOT_VIEW_KEYS)set("p."+plot+"."+key,state.plots[plot]?.[key]);
      }
    }else for(const key of PLOT_VIEW_KEYS)set(key,state.plots?.[id]?.[key]);
    return "/studies/"+id+"/"+(q.size?"?"+q.toString():"");
  }
  if(state.tab==="enterprises"&&state.workspace==="registries"){
    for(const key of REGISTRY_VIEW_KEYS)set(key,state[key]);
    return "/enterprises/registries/"+(q.size?"?"+q.toString():"");
  }
  if(state.tab==="enterprises"){
    set("day",state.day);if(state.cadence==="month")set("cadence","month");
    set("entity",state.selected);set("q",state.query);
    if(state.scope==="connected")set("scope","connected");
    for(const key of ENTERPRISE_VIEW_KEYS)set(key,state[key]);
    return "/enterprises/"+(state.workspace==="issuers"?"issuers":"network")+"/"+(q.size?"?"+q.toString():"");
  }
  return state.tab==="sources"?"/sources/":"/";
}
export const playbackRate=(value)=>[.5,1,1.5,2].includes(Number(value))?Number(value):1;
export function recordedFrame(frames,view,day){
  const exact=frames.findIndex(value=>String(value)===view?.frame);
  if(exact!==-1)return exact;
  if(/^\d{4}-\d{2}-\d{2}$/.test(day??"")&&frames.every(value=>/^\d{4}-\d{2}-\d{2}$/.test(String(value)))){
    const next=frames.findIndex(value=>value>day);
    return next===-1?Math.max(0,frames.length-1):Math.max(0,next-1);
  }
  return Math.max(0,frames.length-1);
}
