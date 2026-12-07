function limits(values,minSpan,pad) {
  let low=Infinity,high=-Infinity;
  for (const value of values) {
    if(!Number.isFinite(value))continue;
    low=Math.min(low,value);
    high=Math.max(high,value);
  }
  if (!Number.isFinite(low)) return null;
  const width=Math.max(high-low,minSpan);
  const margin=(width-high+low)/2+width*pad;
  return [low-margin,high+margin];
}
function ease(previous,target,reduced){
  if(!previous?.every(Number.isFinite)||reduced)return target;
  // Move gently inward; widen immediately only when required to avoid cropping a new observation.
  return [Math.min(target[0],previous[0]+.28*(target[0]-previous[0])),
    Math.max(target[1],previous[1]+.28*(target[1]-previous[1]))];
}
export function followRanges(traces,axes,full,reduced=false){
  if (traces.some(trace=>trace.type==="heatmap"))return {};
  const answer={};
  for (const dim of ["x","y"]){
    const key=dim+"axis", axis=axes[key]??{}, current=full?.[key];
    const type=axis.type??current?.type??"linear";
    if(axis.fixedrange||!["linear","log","date"].includes(type))continue;
    const from=value=>{
      if(value===null||value===undefined||value==="")return NaN;
      if(type==="date")return typeof value==="number"?value:Date.parse(value);
      if(typeof value!=="number")return NaN;
      return type==="log"?Math.log10(value):value;
    };
    const series=traces.filter(t=>t.visible!==false&&t.visible!=="legendonly").flatMap(t=>t[dim]??[]);
    if(dim==="y"&&type==="linear"&&traces.some(t=>t.type==="bar"))series.push(0);
    const target=limits(series.map(from),type==="date"?86400000:type==="log"?.1:1,.09);
    if(!target)continue;
    const previous=current?.range?.map(value=>type==="date"?from(value):Number(value));
    const step=ease(previous?.[0]<previous?.[1]?previous:null,target,reduced);
    answer[key]={...axis,autorange:false,range:type==="date"?step.map(value=>new Date(value).toISOString()):step};
  }
  return answer;
}
export function followNetwork(nodes,shapes,full,reduced=false){
  if(!nodes.length)return {};
  const x=limits([...nodes.map(n=>n.x),...shapes.flatMap(s=>[s.x0,s.x1])],2.8,.12);
  const y=limits([...nodes.map(n=>n.y),...shapes.flatMap(s=>[s.y0,s.y1])],2.8,.12);
  return {xaxis:{range:ease(full?.xaxis?.range,x,reduced)},
    yaxis:{range:ease(full?.yaxis?.range,y,reduced)}};
}
