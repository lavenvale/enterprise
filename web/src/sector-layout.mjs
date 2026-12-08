import {financial} from "./model.mjs";
import {sectorLayout} from "./sector-bearings.mjs";

// Fixed distance transform (graph units): financial rings keep their own scale.
export function sectorRadius(node,day){
  const report=financial(node,day);
  const usd=report?.currency==="USD"?Number(report.revenue):NaN;
  return Number.isFinite(usd)&&usd>0?2+30/(1+Math.log10(1+usd/1e6)):NaN;
}
export function sectorFrame(view,bearings,day){
  const available=bearings?.source?.publication<=day?bearings:null;
  const all=sectorLayout(view.nodes,available,day,node=>sectorRadius(node,day));
  const nodes=all.filter(node=>node.sectorBearing.status==="estimated");
  const ids=new Set(nodes.map(node=>node.id));
  const mixed=all.filter(node=>node.sectorBearing.status==="mixed").length;
  return {...view,nodes,mixed,unknown:all.length-nodes.length-mixed,
    edges:view.edges.filter(edge=>ids.has(edge.source)&&ids.has(edge.target))};
}
export function sectorSpokes(node,sectors,color){
  return Object.entries(node.sectorBearing?.sectorRevenueShares??{}).flatMap(([id,share])=>{
    const angle=sectors?.[id]?.angle;
    if(!Number.isFinite(angle)||!(share>0&&share<=1))return [];
    const length=2.7*share;
    return [{type:"line",x0:node.x,y0:node.y,x1:node.x+length*Math.cos(angle),y1:node.y+length*Math.sin(angle),
      opacity:.55,line:{color,width:2},layer:"below"}];
  });
}
