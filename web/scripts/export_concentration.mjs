import {readFileSync,writeFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {CONCENTRATION_METRICS,fitConcentration} from "../src/concentration.mjs";
import {financial,iso,marketCapitalization,observed,utc} from "../src/model.mjs";

const DAY=86_400_000;
const nextMonth=day=>iso(Date.UTC(+day.slice(0,4),+day.slice(5,7),1));

export function buildConcentration(archive){
  const dates=new Set([archive.start,archive.cutoff]);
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
  const metrics=Object.fromEntries(Object.keys(CONCENTRATION_METRICS).map(key=>[key,[]]));
  for(const day of [...dates].filter(day=>day>=archive.start&&day<=archive.cutoff).sort()){
    const {nodes}=observed(archive,day), records=nodes.map(node=>({
      node,annual:financial(node,day),cap:marketCapitalization(node,day),
    }));
    for(const [key,series] of Object.entries(metrics)){
      const points=records.flatMap(({node,annual,cap})=>{
        const row=key==="marketCap"?cap:annual,weight=Number(row?.[key==="marketCap"?"market_cap":key]);
        return row?.currency==="USD"&&Number.isFinite(weight)&&weight>0?[{x:node.x,y:node.y,weight}]:[];
      });
      const result={count:points.length,total:nodes.length,fit:fitConcentration(points)};
      const previous=series.at(-1);
      if(!previous||JSON.stringify(result)!==JSON.stringify({count:previous.count,total:previous.total,fit:previous.fit})){
        series.push({...result,day});
      }
    }
  }
  return {schema:1,revision:archive.revision,metrics};
}

if(process.argv[1]===fileURLToPath(import.meta.url)){
  const input=new URL("../public/data/archive.json",import.meta.url);
  const output=new URL("../public/data/concentration.json",import.meta.url);
  writeFileSync(output,JSON.stringify(buildConcentration(JSON.parse(readFileSync(input,"utf8"))))+"\n");
}
