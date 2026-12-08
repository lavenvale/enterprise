import {readFileSync,writeFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {sectorFrame} from "../src/sector-layout.mjs";
import {fitConcentration} from "../src/concentration.mjs";
import {financial,iso,marketCapitalization,observed,utc,valuation} from "../src/model.mjs";

const DAY=86_400_000;
const nextMonth=day=>iso(Date.UTC(+day.slice(0,4),+day.slice(5,7),1));
const metricKeys=["marketCap","revenue","pe","profit"];
const metricSeries=()=>Object.fromEntries(metricKeys.map(key=>[key,[]]));

function calendarFrames(start,cutoff){
  const months=new Map();
  for(let month=start.slice(0,7)+"-01";month<=cutoff;month=nextMonth(month)){
    const end=iso(utc(nextMonth(month))-DAY);
    months.set(end<=cutoff?end:cutoff,{period:month.slice(0,7),partial:end>cutoff||month<start});
  }
  const years=new Map();
  for(let year=+start.slice(0,4);year<=+cutoff.slice(0,4);year++){
    const end=year+"-12-31";
    years.set(end<=cutoff?end:cutoff,{period:String(year),partial:end>cutoff||year+"-01-01"<start});
  }
  return {month:months,year:years};
}

function metricWeight(metric,{annual,cap,pe}){
  const row=metric==="marketCap"?cap:metric==="pe"?pe:annual;
  if(!row||(metric!=="pe"&&row.currency!=="USD"))return null;
  const weight=Number(row[metric==="marketCap"?"market_cap":metric==="pe"?"pe_ratio":metric]);
  return Number.isFinite(weight)&&weight>0?weight:null;
}

function bracketLimit(day,months){
  const year=+day.slice(0,4),month=+day.slice(5,7)-1,date=+day.slice(8,10);
  const last=new Date(Date.UTC(year,month+months+1,0)).getUTCDate();
  return iso(Date.UTC(year,month+months,Math.min(date,last)));
}

function anchorSeries(node,cutoff){
  const observedByDay=(records,dateOf,visible,key)=>{
    const perDay=new Map();
    for(const row of records){
      const day=dateOf(row);
      if(!day||day>cutoff||!visible(row))continue;
      const previous=perDay.get(day);
      if(!previous||key(row)>=key(previous))perDay.set(day,row);
    }
    return [...perDay].sort(([a],[b])=>a.localeCompare(b));
  };
  const annual=observedByDay(node.annual,row=>row.as_of,()=>true,row=>row.period_end);
  return {
    revenue:annual,profit:annual,
    pe:observedByDay(node.pe,row=>row.date,()=>true,row=>row.date),
    marketCap:observedByDay(node.market_caps??[],row=>row.market_date,row=>row.as_of<=cutoff,row=>row.as_of),
  };
}

function interpolate(day,key,series,node){
  // Keep null/unusable observations in the bracket search. An intervening
  // unknown, currency mismatch, or negative valuation must not be skipped.
  let lo=0,hi=series.length;
  while(lo<hi){
    const mid=(lo+hi)>>>1;
    if(series[mid][0]<day)lo=mid+1;
    else hi=mid;
  }
  if(!lo||lo===series.length||series[lo][0]===day)return null;
  const [[before,a],[after,b]]=series.slice(lo-1,lo+1);
  const market=key==="marketCap"||key==="pe";
  if(after>bracketLimit(before,market?6:18))return null;
  if(!market&&a.period_end>=b.period_end)return null;
  if(key==="pe"&&(node.earnings.some(date=>date>before&&date<=after)||
    (a.ttm_eps!=null&&b.ttm_eps!=null&&Number(a.ttm_eps)!==Number(b.ttm_eps))))return null;
  const weight=row=>metricWeight(key,{annual:row,cap:row,pe:row});
  const left=weight(a),right=weight(b);
  if(left===null||right===null)return null;
  return left+(right-left)*(utc(day)-utc(before))/(utc(after)-utc(before));
}

function fitResult(points,total){
  const fit=fitConcentration(points);
  return {count:points.length,total,fit,reason:fit?null:points.length<3?"insufficient_observations":"degenerate_geometry"};
}

function estimatedResult(key,records,day,anchors,recordCoverage){
  let observedCount=0,estimatedCount=0;
  const points=[];
  for(const {node,...data} of records){
    if(!Number.isFinite(node.x)||!Number.isFinite(node.y))continue;
    const observed=metricWeight(key,data);
    const recentAnnual=(key==="revenue"||key==="profit")&&data.annual?.as_of.slice(0,7)===day.slice(0,7);
    const hasCurrentObservation=observed!==null&&(key==="marketCap"||key==="pe"||recentAnnual);
    const estimated=hasCurrentObservation?null:interpolate(day,key,anchors.get(node.id)[key],node);
    const weight=estimated??observed;
    recordCoverage(node.id,observed!==null,estimated!==null);
    if(weight===null)continue;
    if(estimated===null)observedCount++;
    else estimatedCount++;
    points.push({x:node.x,y:node.y,weight});
  }
  return {...fitResult(points,records.length),observedCount,estimatedCount};
}

export function buildConcentration(archive,bearings=null){
  const frames=calendarFrames(archive.start,archive.cutoff);
  const dates=new Set([archive.start,archive.cutoff,...frames.month.keys(),...frames.year.keys()]);
  if(bearings){
    dates.add(bearings.source.publication);
    for(const values of Object.values(bearings.companies))for(const row of values){
      dates.add(row.from);
      if(row.until)dates.add(row.until);
    }
  }
  for(const edge of archive.edges)dates.add(edge.date);
  for(const node of archive.nodes){
    for(const item of [...node.history,...node.pe])dates.add(item.date);
    for(const date of node.earnings)dates.add(date);
    for(const quote of node.pe)dates.add(nextMonth(quote.date));
    for(const annual of node.annual){
      dates.add(annual.as_of);
      dates.add(iso(utc(annual.period_end)+551*DAY));
    }
    for(const cap of node.market_caps??[]){
      dates.add(cap.as_of);
      dates.add(cap.market_date);
      dates.add(nextMonth(cap.market_date));
      if(cap.market_basis){dates.add(nextMonth(cap.as_of));dates.add(iso(utc(cap.market_date)+61*DAY));}
    }
  }
  const metrics=metricSeries(),calendar={month:metricSeries(),year:metricSeries()};
  const estimatedCalendar={month:metricSeries(),year:metricSeries()};
  const anchors=new Map(archive.nodes.map(node=>[node.id,anchorSeries(node,archive.cutoff)]));
  const companyCoverage=Object.fromEntries(archive.nodes.map(node=>[node.id,Object.fromEntries(metricKeys.map(key=>[
    key,{month:{inGraph:0,documented:0,interpolated:0},year:{inGraph:0,documented:0,interpolated:0}}
  ]))]));
  const signatures={};
  for(const day of [...dates].filter(day=>day>=archive.start&&day<=archive.cutoff).sort()){
    const view=observed(archive,day);
    const {nodes}=bearings?sectorFrame(view,bearings,day):view,records=nodes.map(node=>({
      node,annual:financial(node,day),cap:marketCapitalization(node,day),pe:valuation(node,day),
    }));
    for(const key of metricKeys){
      const points=records.flatMap(({node,...data})=>{
        const weight=metricWeight(key,data);
        return weight!==null&&Number.isFinite(node.x)&&Number.isFinite(node.y)?[{x:node.x,y:node.y,weight}]:[];
      });
      const result=fitResult(points,view.nodes.length);
      const signature=JSON.stringify(result);
      if(signature!==signatures[key]){
        metrics[key].push({...result,day});
        signatures[key]=signature;
      }
      const isMonthly=frames.month.has(day),isYearly=frames.year.has(day);
      const estimation=isMonthly||isYearly?estimatedResult(key,records,day,anchors,(id,hasReport,estimated)=>{
        for(const [cadence,active] of [["month",isMonthly],["year",isYearly]]){
          if(!active)continue;
          const coverage=companyCoverage[id][key][cadence];
          coverage.inGraph++;
          coverage.documented+=Number(hasReport);
          coverage.interpolated+=Number(estimated);
        }
      }):null;
      for(const cadence of ["month","year"]){
        const frame=frames[cadence].get(day);
        if(frame){
          calendar[cadence][key].push({...result,day,...frame});
          estimatedCalendar[cadence][key].push({...estimation,day,...frame});
        }
      }
    }
  }
  return {schema:2,revision:archive.revision,metrics,calendar,estimatedCalendar,companyCoverage,
    ...(bearings?{bearingVersion:bearings.version}:{})};
}

if(process.argv[1]===fileURLToPath(import.meta.url)){
  const input=new URL("../public/data/archive.json",import.meta.url);
  const output=new URL("../public/data/concentration.json",import.meta.url);
  const archive=JSON.parse(readFileSync(input,"utf8"));
  const data=buildConcentration(archive);
  // Read the exact snapshot the frontend uses, not an unpinned workbook/network response.
  const bearings=JSON.parse(readFileSync(new URL("../public/data/sector-bearings.json",import.meta.url),"utf8"));
  data.sectorLayout=buildConcentration(archive,bearings);
  writeFileSync(output,JSON.stringify(data)+"\n");
}
