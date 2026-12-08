// The angle is a sector buyer-profile estimate; radial magnitude is a separate quantity.
const tau=2*Math.PI;
const canonical=angle=>(angle%tau+tau)%tau;

export function companyBearing(node,bearings,day){
  const unknown={status:"unknown",label:"No dated sector evidence",angle:null,basis:"unclassified"};
  if(bearings?.schema!==1||!day)return unknown;
  const records=bearings.companies?.[node.id]??[];
  const classification=records.findLast(record=>record.from<=day&&(!record.until||day<record.until));
  if(!classification)return unknown;
  const {source,sector,segments,reason}=classification;
  const sectors=bearings.sectors??{};
  if(segments?.length){
    let x=0,y=0,total=0,declared=0,invalid=false;
    for(const {sector,revenue} of segments){
      if(!Number.isFinite(revenue)||revenue<0){invalid=true;continue;}
      if(revenue===0)continue;
      declared+=revenue;
      if(!Object.hasOwn(sectors,sector))continue;
      x+=Math.cos(sectors[sector].angle)*revenue;
      y+=Math.sin(sectors[sector].angle)*revenue;
      total+=revenue;
    }
    const coherence=total?Math.hypot(x,y)/total:0;
    const coverage=declared?total/declared:0;
    if(invalid||coverage<.95||coherence<.25)return {status:"mixed",label:"Mixed sectors · no reliable single bearing",angle:null,basis:"segment-revenue",source,coherence,coverage,from:classification.from};
    const sectorsByRevenue={};
    for(const {sector,revenue} of segments)if(revenue>0&&Object.hasOwn(sectors,sector)){
      sectorsByRevenue[sector]=(sectorsByRevenue[sector]??0)+revenue/declared;
    }
    return {status:"estimated",label:"Revenue-weighted sector estimate",angle:canonical(Math.atan2(y,x)),
      basis:"segment-revenue",source,coherence,coverage,sectorRevenueShares:sectorsByRevenue,from:classification.from,note:classification.note};
  }
  if(Object.hasOwn(sectors,sector)){
    const {name,angle}=sectors[sector];
    return {status:"estimated",label:`${name} · sector estimate`,angle,basis:"industry-proxy",sector,source,from:classification.from,note:classification.note};
  }
  return {...unknown,...(reason==="mixed"?{status:"mixed",label:"Mixed sectors · revenue shares unavailable"}:{}),source,from:classification.from,note:classification.note};
}

export function sectorLayout(nodes,bearings,day,radiusFor=node=>Math.hypot(node.x,node.y)){
  return nodes.map(node=>{
    const sectorBearing=companyBearing(node,bearings,day);
    if(sectorBearing.angle===null)return {...node,sectorBearing};
    const radius=radiusFor(node);
    if(!Number.isFinite(radius)||radius<0)return {...node,sectorBearing:{...sectorBearing,status:"unknown",
      label:"Sector known · radial metric unavailable",angle:null,basis:"missing-radius"}};
    const {angle}=sectorBearing;
    return {...node,x:radius*Math.cos(angle),y:radius*Math.sin(angle),sectorBearing};
  });
}
