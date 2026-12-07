import React from "react";
import {RADIUS_SCALES,RING_METRICS,ringLabel,ringMaximum,ringRadius} from "./rings.mjs";

import "./ring-guide-zoom.css";
const capMultiplier=new Intl.NumberFormat("en-US",{minimumFractionDigits:1,maximumFractionDigits:1});
function RingExample({value,cap,metric,pixelsPerUnit,mode}){
  const r=ringRadius(value,cap,metric,mode)*(pixelsPerUnit??0);
  return <li>
    <svg className="actual-scale-ring" aria-hidden="true">
      <circle cx="50%" cy="50%" r={r} fill="none" stroke="currentColor"
        strokeWidth="1.7" strokeDasharray={metric.id==="profit"&&value<0?"3.5 2.5":undefined}/>
    </svg>
    <span>{ringLabel(value,metric)}</span>
    {pixelsPerUnit&&<small className="ring-diameter">{(2*r).toFixed(1)} px</small>}
  </li>;
}
export default function RingGuide({scale,pixelsPerUnit,mode,setMode}){
  return <section className="ring-guide" aria-label="Financial ring guide">
    <div className="ring-guide-head"><h3>Financial ring sizes</h3>
      <label className="ring-scale-select">Radius scale
        <select value={mode} onChange={event=>setMode(event.target.value)}>
          {RADIUS_SCALES.map(option=><option key={option.id} value={option.id}>{option.label}</option>)}
        </select>
      </label>
    </div>
    <p className="hint">Example diameters follow the graph zoom. Large examples may extend beyond their swatches.</p>
    <div className="ring-guide-grid">
      {RING_METRICS.map(metric=>{
        const cap=ringMaximum(scale,metric);
        const examples=metric.examples.filter(n=>n<cap);
        if(examples.length<2&&cap>0)examples.push(cap/2);
        const unique=[...new Set(examples)].sort((a,b)=>a-b);
        const valid=Number.isFinite(cap)&&cap>0;
        return <div key={metric.id} className={"ring-guide-row ring-"+metric.id}>
          <h4>{metric.title} <span>· {metric.band} ring</span></h4>
          {valid?<><ul aria-label={metric.title+" reference sizes"}>{unique.map(value=>
            <RingExample key={value} value={value} cap={cap} metric={metric} pixelsPerUnit={pixelsPerUnit} mode={mode}/>)}</ul>
            <p className="hint">Archive maximum magnitude: {metric.id==="pe"?capMultiplier.format(cap)+"×":ringLabel(cap,metric)}.</p></>:
            <p className="hint">No archive scale is available.</p>}
        </div>;
      })}
    </div>
    <p className="ring-guide-note hint"><span className="loss-mark" aria-hidden="true"/>Dashed net income means a loss; the radius uses its magnitude. A reported dollar zero uses the minimum radius. No ring means no usable observation.</p>
    <p className="ring-guide-note hint">Compare sizes within each metric, not between metrics. At a given zoom, the same value always gives the same radius.</p>
  </section>;
}
