/** Fixed archive-wide radius calibration in graph coordinates, not pixels. */
export const RING_METRICS=Object.freeze([
  Object.freeze({id:"revenue", title:"Revenue", band:"Middle", unit:1e9, min:.26, max:.37, examples:Object.freeze([1e9,1e10,1e11])}),
  Object.freeze({id:"profit", title:"Net income", band:"Inner", unit:1e9, min:.15, max:.24, examples:Object.freeze([1e8,1e9,1e10])}),
  Object.freeze({id:"pe", scaleKey:"pe_ratio", title:"Dated P/E", band:"Outer", unit:1, min:.40, max:.53, examples:Object.freeze([5,15,30])}),
]);

export const RADIUS_SCALES=Object.freeze([
  Object.freeze({id:"sqrt",label:"Square root"}),
  Object.freeze({id:"linear",label:"Linear"}),
  Object.freeze({id:"log",label:"Logarithmic"}),
]);

export function ringRadius(value, maximum, metric, scale="sqrt"){
  if(value===null||value===undefined||typeof value==="boolean"||(typeof value==="string"&&!value.trim()))return null;
  const n=Number(value), cap=Number(maximum);
  if(!Number.isFinite(n)||!Number.isFinite(cap)||cap<=0||(metric.id==="pe"&&n<=0))return null;
  const magnitude=Math.min(Math.abs(n),cap);
  const fraction=magnitude/cap;
  const proportion=scale==="linear"?fraction:scale==="log"
    ?Math.log1p(magnitude/metric.unit)/Math.log1p(cap/metric.unit):Math.sqrt(fraction);
  return metric.min+(metric.max-metric.min)*proportion;
}

const amount=new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",notation:"compact",maximumFractionDigits:3});
const multiplier=new Intl.NumberFormat("en-US",{maximumFractionDigits:6});
export function ringLabel(value,metric){
  return metric.id==="pe"?multiplier.format(value)+"×":amount.format(value);
}
export const ringMaximum = (scale,metric) => scale[metric.scaleKey||metric.id];
