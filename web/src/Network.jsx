import {antitrustAt} from "./antitrust.mjs";
import React,{useEffect,useMemo,useRef,useState} from "react";
import {financial,formatDay,valuation} from "./model.mjs";
import {RING_METRICS,ringMaximum,ringRadius} from "./rings.mjs";

import PlotIcon from "./PlotIcon.jsx";
import {followNetwork} from "./playback-camera.mjs";
import {attachPlotPinch} from "./plot-pinch.mjs";
import {distinctNodeNames,positionNetworkLabels,suppressHoveredLabel} from "./network-labels.mjs";

import {CONCENTRATION_METRICS,concentrationAt,gaussianShapes} from "./concentration.mjs";

let plotly;
function loadPlotly(){return plotly ??= import("plotly.js-basic-dist-min").then(mod=>mod.default);}
function chartColors(el){
  const css=getComputedStyle(el);
  const token=(name)=>css.getPropertyValue(name).trim();
  return {ink:token("--ink"),muted:token("--muted"),paper:token("--chart-paper"),
    edge:token("--chart-relationships"),selected:token("--chart-selected"),antitrust:token("--chart-antitrust"),
    ring:Object.fromEntries(RING_METRICS.map(metric=>[metric.id,token("--chart-"+metric.id)]))};
}
const esc=(s)=>s.replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"})[c]);
export default function Network({data,view,day,selected,onSelect,showNames,ringScale="sqrt",onPlotScale,follow=false,viewOptions={},onViewOptions}){
  const host=useRef(null),select=useRef(onSelect),ready=useRef(null),[error,setError]=useState(null);
  const concentrationVisible=viewOptions.shading!=="off";
  const rotation=Math.max(-90,Math.min(90,Number(viewOptions.rotation)||0));
  const concentrationMetric=Object.hasOwn(CONCENTRATION_METRICS,viewOptions.metric)?viewOptions.metric:"revenue";
  const setConcentrationVisible=checked=>onViewOptions?.({shading:checked?"":"off"});
  const setRotation=value=>onViewOptions?.({rotation:value?String(value):""},true);
  const setConcentrationMetric=metric=>onViewOptions?.({metric});
  const reconstructed=viewOptions.fitEvidence==="reconstructed";
  const contours=viewOptions.sigma==="show";
  const cadence=viewOptions.cadence==="year"?"year":"month";
  const archiveFit=data.concentration;
  const calendar=archiveFit?.[reconstructed?"estimatedCalendar":"calendar"]?.[cadence]?.[concentrationMetric];
  const eventFit=concentrationAt(archiveFit?.metrics?.[concentrationMetric],day);
  const periodFit=concentrationAt(calendar,day);
  const snapshot=reconstructed?periodFit:periodFit?.day===day?periodFit:eventFit;
  const concentration=snapshot?.fit;
  const concentrationLayer=useMemo(()=>concentrationVisible?gaussianShapes(concentration,rotation,contours):[],
    [concentrationVisible,concentration,rotation,contours]);
  select.current=onSelect;
  const reportScale=useRef(onPlotScale),hovered=useRef(null);
  reportScale.current=onPlotScale;
  useEffect(()=>{
    const el=host.current;
    if(!el)return;
    const click=e=>{const id=e.points?.find(point=>point.customdata)?.customdata;if(id)select.current(id);};
    let alive=true;
    const detach=attachPlotPinch(el,()=>ready.current);
    loadPlotly().then(P=>{if(!alive)return;el.addEventListener("gvmt-cleanup",()=>P.purge(el),{once:true});
      return P.newPlot(el,[],{},{responsive:true,displaylogo:false}).then(()=>{if(alive){
        ready.current=P;
        el.on("plotly_click",click);
        el.on("plotly_hover",event=>{
          hovered.current=event.points?.find(point=>point.customdata)?.customdata??null;
          suppressHoveredLabel(el,hovered.current);
        });
        el.on("plotly_unhover",()=>{
          hovered.current=null;
          suppressHoveredLabel(el,null);
        });
        el.on("plotly_afterplot",()=>requestAnimationFrame(()=>{
          if(!alive)return;
          positionNetworkLabels(el,hovered.current);
          const axis=el._fullLayout?.xaxis;
          const pixelsPerUnit=axis?Math.abs(axis._length/(axis.range[1]-axis.range[0])):0;
          if(Number.isFinite(pixelsPerUnit)&&pixelsPerUnit>0)reportScale.current?.(pixelsPerUnit);
        }));
      }else P.purge(el);});
    }).catch(e=>alive&&setError(e.message));
    return()=>{alive=false;ready.current=null;detach();el.dispatchEvent(new Event("gvmt-cleanup"));};
  },[]);
  useEffect(()=>{
    let alive=true;
    const el=host.current;
    if(!el)return;
    loadPlotly().then(P=>{
      if(!alive)return;
      const color=chartColors(el);
      const focus=new Map(view.nodes.map(v=>[v.id,v]));
      const traces=[],x=[],y=[],arrX=[],arrY=[],arrAngle=[];
      for(const edge of view.edges){
        const a=focus.get(edge.source),b=focus.get(edge.target);
        x.push(a.x,b.x,null);y.push(a.y,b.y,null);
        arrX.push(a.x+(b.x-a.x)*.76);arrY.push(a.y+(b.y-a.y)*.76);
        arrAngle.push(90-180*Math.atan2(b.y-a.y,b.x-a.x)/Math.PI);
      }
      traces.push({type:"scatter",mode:"lines",x,y,hoverinfo:"skip",line:{color:color.edge,width:1}});
      traces.push({type:"scatter",mode:"markers",x:arrX,y:arrY,hoverinfo:"skip",
        marker:{symbol:"triangle-up",size:5,angle:arrAngle,color:color.edge}});
      const shape=[],extents=new Map();
      for(const n of view.nodes){
        const f=financial(n,day),p=valuation(n,day);
        const amounts={revenue:f?.revenue,profit:f?.profit,pe:p?.pe_ratio};
        for(const metric of RING_METRICS){
          const value=amounts[metric.id];
          const r=ringRadius(value,ringMaximum(data.scale,metric),metric,ringScale);
          if(r===null)continue;
          extents.set(n.id,Math.max(r,extents.get(n.id)??0));
          shape.push({type:"circle",x0:n.x-r,x1:n.x+r,y0:n.y-r,y1:n.y+r,
            line:{color:color.ring[metric.id],width:1,dash:metric.id==="profit"&&+value<0?"dash":"solid"},layer:"below"});
        }
      }
      const names=distinctNodeNames(view.nodes);
      const affected=new Set(view.nodes.filter(node=>antitrustAt(node,day).length).map(node=>node.id));
      traces.push({type:"scatter",mode:"markers",x:view.nodes.map(v=>v.x),y:view.nodes.map(v=>v.y),
        text:view.nodes.map(v=>esc(names.get(v.id))),customdata:view.nodes.map(v=>v.id),
        hovertemplate:view.nodes.map(v=>affected.has(v.id)?"%{text}<br>Documented antitrust outcome<extra></extra>":"%{text}<extra></extra>"),
        marker:{
          size:view.nodes.map(v=>v.id===selected?11:affected.has(v.id)?8:6),
          symbol:view.nodes.map(v=>affected.has(v.id)?"diamond":"circle"),
          color:view.nodes.map(v=>affected.has(v.id)?color.antitrust:v.id===selected?color.selected:color.ink),
          line:{color:color.selected,width:view.nodes.map(v=>v.id===selected&&affected.has(v.id)?1.5:0)},
        }});
      if(showNames){
        const labels=[...focus.values()].sort((a,b)=>Number(b.id===selected)-Number(a.id===selected)
          ||Math.hypot(a.x,a.y)-Math.hypot(b.x,b.y)||a.id.localeCompare(b.id));
        traces.push({type:"scatter",mode:"text",x:labels.map(v=>v.x),y:labels.map(v=>v.y),
          text:labels.map(v=>esc(names.get(v.id))),textposition:"middle center",
          meta:{kind:"network-labels",selected,ids:labels.map(v=>v.id),radii:labels.map(v=>extents.get(v.id)??0),
            markerRadii:labels.map(v=>v.id===selected?5.5:affected.has(v.id)?4:3)},
          textfont:{family:"EB Garamond, serif",size:13,color:color.ink},hoverinfo:"skip"});
      }
      const xs=data.nodes.map(v=>v.x),ys=data.nodes.map(v=>v.y);
      const xr=[Math.min(...xs)-4,Math.max(...xs)+4],yr=[Math.min(...ys)-3,Math.max(...ys)+3];
      const camera=follow?followNetwork(view.nodes,shape,el._fullLayout,
        matchMedia("(prefers-reduced-motion: reduce)").matches):{};
      return P.react(el,traces,{uirevision:"fixed-lineage-layout",showlegend:false,dragmode:"pan",hovermode:"closest",
        paper_bgcolor:color.paper,plot_bgcolor:color.paper,margin:{l:4,r:4,t:28,b:0},
        xaxis:{visible:false,range:xr,...camera.xaxis},yaxis:{visible:false,range:yr,scaleanchor:"x",scaleratio:1,...camera.yaxis},shapes:[...concentrationLayer,...shape],
        annotations:view.nodes.length?[]:[{xref:"paper",yref:"paper",x:.5,y:.5,text:"No matching named records at this date",showarrow:false,font:{color:color.muted,size:16}}]},
        {responsive:true,scrollZoom:true,displaylogo:false,modeBarButtonsToRemove:["select2d","lasso2d","zoomIn2d","zoomOut2d","toImage","autoScale2d"]}).then(()=>requestAnimationFrame(()=>{if(alive)positionNetworkLabels(el,hovered.current);}));
    }).catch(e=>alive&&setError(e.message));
    return()=>{alive=false;};
  },[data,view,day,selected,showNames,ringScale,follow,concentrationLayer]);
  function fit(){loadPlotly().then(P=>host.current&&P.relayout(host.current,{"xaxis.autorange":true,"yaxis.autorange":true})).catch(e=>setError(e.message));}
  return <div className="plot-shell">
    <div className="plot-tools"><PlotIcon name="fit" label="Fit graph" onClick={fit}/><span>Drag to pan · Scroll or pinch to zoom</span></div>
    <p className="antitrust-key"><span aria-hidden="true">◆</span> Documented antitrust ruling or court-ordered remedy</p>
    <details className="concentration-controls">
      <summary>Gaussian fit · {CONCENTRATION_METRICS[concentrationMetric]} concentration{snapshot?` · ${snapshot.count} of ${snapshot.total} named companies`:""}</summary>
      <label>Fit metric <select value={concentrationMetric} onChange={e=>setConcentrationMetric(e.target.value)}>
        {Object.entries(CONCENTRATION_METRICS).map(([key,name])=><option key={key} value={key}>{name}</option>)}
      </select></label>
      <label>Fit evidence <select value={reconstructed?"reconstructed":"observed"}
        onChange={e=>onViewOptions?.({fitEvidence:e.target.value==="reconstructed"?"reconstructed":""})}>
        <option value="observed">Documented as of this date</option>
        <option value="reconstructed">Include interpolated estimates</option>
      </select></label>
      {reconstructed&&<p className="hint">Reconstructed at {cadence==="year"?"year":"month"} ends. Estimates use later evidence only between comparable dates for the same company. Nothing is extrapolated.</p>}
      {snapshot&&reconstructed&&<p className="hint"><time dateTime={snapshot.day}>{formatDay(snapshot.day)}</time>{snapshot.partial?" (partial period)":""} · {snapshot.observedCount} documented, {snapshot.estimatedCount} estimated</p>}
      {concentration&&<p className="hint" aria-label="Fitted standard deviations">
        Major σ {concentration.major.toFixed(2)} · Minor σ {concentration.minor.toFixed(2)} · Fitted angle {(concentration.angle*180/Math.PI).toFixed(1)}° (graph units)
      </p>}
      <p className="hint">{concentration
        ? "Fits the full graph for the selected date. Shading describes the layout, not geography or economy-wide concentration."
        : concentrationMetric==="marketCap"?"Not enough verified market-cap observations at this date. No other metric is substituted."
        :concentrationMetric==="pe"?"Not enough eligible P/E observations at this date. No other metric is substituted."
        :snapshot?.reason==="degenerate_geometry"?"The eligible companies do not span two dimensions at this date."
        :"Not enough comparable records at this date to fit an ellipse."}
        {concentrationMetric==="profit"&&" Positive profits only; losses are not weights."}
        {concentrationMetric==="pe"&&" Positive trailing multiples only; this is not a measure of wealth."}</p>
      <label><input type="checkbox" checked={concentrationVisible} onChange={e=>setConcentrationVisible(e.target.checked)}/> Show shading</label>
      {" · "}
      <label><input type="checkbox" checked={contours} onChange={e=>onViewOptions?.({sigma:e.target.checked?"show":""})}/> Show 1σ, 2σ, 3σ contours</label>
      {" · "}
      <label>Display rotation <input type="range" min="-90" max="90" step="1" value={rotation}
        disabled={!concentration||!concentrationVisible} onChange={e=>setRotation(Number(e.target.value))}/> {rotation}°</label>
      {" "}<button type="button" className="text-button" disabled={!rotation} onClick={()=>setRotation(0)}>Reset to fitted angle</button>
      {rotation!==0&&<p className="hint">Rotated for display. Reset to see the fitted orientation.</p>}
    </details>
    {error&&<p role="status">The plot could not load. Use the enterprise directory to read the same records.</p>}
    <div ref={host} className="plot" data-testid="network-plot" aria-label="Interactive enterprise relationship graph. The directory provides equivalent selection."/>
  </div>;
}
