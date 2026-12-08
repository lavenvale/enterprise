const DAY=86_400_000;
export const iso = (ms) => new Date(ms).toISOString().slice(0,10);
export const utc = (day) => Date.parse(day+"T00:00:00Z");
export const formatDay = (day) => new Intl.DateTimeFormat("en-US",{year:"numeric",month:"short",day:"numeric",timeZone:"UTC"}).format(utc(day));
export const closure = (s) => /^(dissolution|dissolved|liquidation|legal-dissolution|issuer-cessation|legal-termination|dissolution-verified|cessation|expired-charter|dissolution-effective.*)$/.test(s);
export const formation = (s) => /^(formation|formed|incorporation|incorporated|founded|charter|chartered|government-charter|formation-verified|legal-formation|verified-founding|charter-.*|incorporat.*|founded-.*|issuer-formation.*)$/.test(s);
export const qualifyingNode = (n, day, linked) => {
  const ended=n.history.some(h=>closure(h.event)&&h.date<=day);
  const born=n.history.find(h=>formation(h.event));
  const dated=n.history.some(h=>!closure(h.event)&&h.date<=day);
  return !ended&&(!born||born.date<=day)&&(dated||linked.has(n.id)||!!financial(n,day)||!!valuation(n,day)||!!marketCapitalization(n,day));
};
export function financial(n, day){
  const past=n.annual.filter(r=>r.as_of<=day && (utc(day)-utc(r.period_end))/DAY<=550);
  return past.sort((a,b)=>a.period_end.localeCompare(b.period_end)||a.as_of.localeCompare(b.as_of)).at(-1);
}
export function valuation(n, day){
  return n.pe.filter(p=>p.date<=day && p.date.slice(0,7)===day.slice(0,7)
      && !n.earnings.some(e=>e>p.date && e<=day)).at(-1);
}
export function marketCapitalization(n,day){
  return n.market_caps?.filter(r=>{
    if(r.as_of>day||r.market_date>day)return false;
    // A reported snapshot can enter the documented view in its disclosure month,
    // never its earlier measurement month. Drop dated snapshots older than 60 days.
    if(r.market_basis)return r.as_of.slice(0,7)===day.slice(0,7)&&(utc(day)-utc(r.market_date))/DAY<=60;
    return r.market_date.slice(0,7)===day.slice(0,7);
  }).at(-1);
}
export function observed(archive,day,{query="",selected="",scope="all"}={}){
  const edges=archive.edges.filter(e=>e.date<=day);
  const linked=new Set(edges.flatMap(e=>[e.source,e.target]));
  const nodes=archive.nodes.filter(n=>qualifyingNode(n,day,linked));
  const ids=new Set(nodes.map(n=>n.id));
  const shown=edges.filter(e=>ids.has(e.source)&&ids.has(e.target));
  const neighbor=new Set([selected,...shown.flatMap(e=>e.source===selected?[e.target]:e.target===selected?[e.source]:[])]);
  const needle=query.trim().toLocaleLowerCase();
  const subset=nodes.filter(n=>(scope!=="connected"||!selected||neighbor.has(n.id))&&
    (!needle||[n.name,n.state,n.state_basis,n.id].filter(Boolean).join(" ").toLocaleLowerCase().includes(needle)));
  const subsetIds=new Set(subset.map(n=>n.id));
  return {nodes:subset,edges:shown.filter(e=>subsetIds.has(e.source)&&subsetIds.has(e.target)),population:nodes.length};
}
export function populationAt(data, day, lane){
  const values=data?.first_observations_per_day?.[lane]?.[day.slice(0,4)];
  return values ? Object.entries(values).filter(([date])=>date<=day).reduce((s,[,v])=>s+v,0) : null;
}
export function clampDay(candidate, archive){
  if(!/^\d{4}-\d{2}-\d{2}$/.test(candidate||"")||!Number.isFinite(utc(candidate))||iso(utc(candidate))!==candidate)return archive.cutoff;
  return candidate<archive.start?archive.start:candidate>archive.cutoff?archive.cutoff:candidate;
}
export function moveDate(day, interval, archive){
  const d=new Date(utc(day));
  const year=d.getUTCFullYear(),month=d.getUTCMonth();
  const boundary=interval==="year"?Date.UTC(year,11,31):Date.UTC(year,month+1,0);
  if(utc(day)<boundary)return clampDay(iso(boundary),archive);
  const next=interval==="year"?Date.UTC(year+1,11,31):Date.UTC(year,month+2,0);
  return clampDay(iso(next),archive);
}
export function stateFromHash(hash, bounds){
  const p=new URLSearchParams(hash.replace(/^#/,""));
  const wanted=p.get("tab");
  return {tab:["enterprises","studies","sources"].includes(wanted)?wanted:"enterprises",
    day:bounds?clampDay(p.get("day"),bounds):p.get("day"),selected:p.get("entity")||"",query:p.get("q")||"",
    scope:p.get("scope")==="connected"?"connected":"all", cadence:p.get("cadence")==="year"?"year":"month",
    ...(wanted==="studies"&&p.get("figure")?{figure:p.get("figure")}:{})};
}
export function hashFromState(state){
  const p=new URLSearchParams({tab:state.tab});
  if(state.day)p.set("day",state.day);
  p.set("cadence",state.cadence);
  if(state.tab==="studies"&&state.figure)p.set("figure",state.figure);
  if(state.selected)p.set("entity",state.selected);
  if(state.query)p.set("q",state.query);
  if(state.scope!=="all")p.set("scope",state.scope);
  return "#"+p.toString();
}
export function numLabel(n){return n===null?"No archive coverage":n.toLocaleString("en-US");}
export function usableLink(url){
  try{const parsed=new URL(url);return parsed.protocol==="https:"?parsed.href:null;}catch{return null;}
}
