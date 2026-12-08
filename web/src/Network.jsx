import {antitrustAt} from "./antitrust.mjs";
import React,{useEffect,useId,useMemo,useRef,useState} from "react";
import {financial,formatDay,valuation} from "./model.mjs";
import {RING_METRICS,ringMaximum,ringRadius} from "./rings.mjs";

import {inspectAt,relationKey} from "./network-inspection.mjs";
import PlotIcon from "./PlotIcon.jsx";
import {followNetwork} from "./playback-camera.mjs";
import {attachPlotPinch} from "./plot-pinch.mjs";
import {distinctNodeNames,positionNetworkLabels} from "./network-labels.mjs";

import {viewPath} from "./routes.mjs";

import {sectorSpokes} from "./sector-layout.mjs";
import {CONCENTRATION_METRICS,DEFAULT_SIGMA_LIMIT,MAX_SIGMA_LIMIT,concentrationAt,displaySigmaLimit,gaussianBounds,gaussianShapes} from "./concentration.mjs";

let plotly;
function loadPlotly(){return plotly ??= import("plotly.js-basic-dist-min").then(mod=>mod.default);}
function chartColors(el){
  const css=getComputedStyle(el);
  const token=(name)=>css.getPropertyValue(name).trim();
  return {ink:token("--ink"),muted:token("--muted"),paper:token("--chart-paper"),
    edge:token("--chart-relationships"),selected:token("--chart-selected"),antitrust:token("--chart-antitrust"),
    ring:Object.fromEntries(RING_METRICS.map(metric=>[metric.id,token("--chart-"+metric.id)]))};
}
const PREVIEW_GRACE_MS=900;
const esc=(s)=>s.replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"})[c]);
export default function Network({data,view,day,selected,onInspect,onRelation,onClear,relation,showNames,ringScale="sqrt",onPlotScale,follow=false,viewOptions={},onViewOptions,sectorMode=false,bearingSectors,bearingVersion}){
  const host=useRef(null),ready=useRef(null),[error,setError]=useState(null);
  const [preview,setPreview]=useState(null),pointer=useRef(null),release=useRef(null),clearCamera=useRef(null);
  const previewHost=useRef(null),hideTimer=useRef(null);
  const nodes=useMemo(()=>new Map(view.nodes.map(node=>[node.id,node])),[view.nodes]);
  const names=useMemo(()=>distinctNodeNames(view.nodes),[view.nodes]);
  const relations=useMemo(()=>{
    const counts=new Map();
    for(const {source,target} of view.edges){
      counts.set(source,(counts.get(source)??0)+1);
      if(source!==target)counts.set(target,(counts.get(target)??0)+1);
    }
    return counts;
  },[view.edges]);
  const previewNode=preview?.node?nodes.get(preview.node):null;
  const previewEdge=preview?.edge&&view.edges.includes(preview.edge)?preview.edge:null;
  const previewHref=previewNode||previewEdge?viewPath({...viewOptions,tab:"enterprises",day,
    selected:previewEdge?.source??previewNode?.id,relation:previewEdge?relationKey(previewEdge):"",
    detail:previewEdge?"connections":"timeline"}):null;
  function keepPreview(){
    clearTimeout(hideTimer.current);
    hideTimer.current=null;
  }
  function closePreview(){
    keepPreview();
    setPreview(null);
  }
  function delayPreviewClose(){
    if(hideTimer.current!==null||previewHost.current?.contains(document.activeElement))return;
    hideTimer.current=setTimeout(()=>{
      hideTimer.current=null;
      if(!previewHost.current?.contains(document.activeElement)&&!previewHost.current?.matches(":hover"))setPreview(null);
    },PREVIEW_GRACE_MS);
  }
  useEffect(()=>{
    const escape=event=>{if(event.key==="Escape"){closePreview();}};
    window.addEventListener("keydown",escape);
    return()=>{keepPreview();window.removeEventListener("keydown",escape);};
  },[]);
  useEffect(()=>{closePreview();},[view,day,selected,relation]);
  function hit(event,touch=false){
    const plot=host.current, axes=plot?._fullLayout;
    if(!axes?.xaxis?.l2p||!axes?.yaxis?.l2p||event.target.closest?.(".modebar"))return null;
    const box=plot.getBoundingClientRect(),x=event.clientX-box.left,y=event.clientY-box.top;
    const ax=axes.xaxis,ay=axes.yaxis;
    if(x<ax._offset||x>ax._offset+ax._length||y<ay._offset||y>ay._offset+ay._length)return null;
    const result=inspectAt(view,node=>({x:ax._offset+ax.l2p(node.x),y:ay._offset+ay.l2p(node.y)}),x,y,
      touch?{edgeRadius:14,nodeRadius:16}:undefined);
    return {...result,x,y,width:box.width,height:box.height};
  }
  function move(event){
    if(event.target.closest?.(".network-tooltip")||previewHost.current?.contains(document.activeElement)){
      keepPreview();
      return;
    }
    if(event.buttons||event.pointerType==="touch"){closePreview();return;}
    const target=hit(event);
    if(!target?.node&&!target?.edge){delayPreviewClose();return;}
    keepPreview();
    setPreview(current=>current?.node===target.node&&current?.edge===target.edge?current:target);
  }
  function down(event){
    if(!event.isPrimary||event.button!==0||event.target.closest?.(".modebar,.network-tooltip")){pointer.current=null;return;}
    pointer.current={id:event.pointerId,x:event.clientX,y:event.clientY};
    closePreview();
  }
  function clearSelection(){
    const axes=host.current?._fullLayout;
    if(!follow&&axes?.xaxis?.range&&axes?.yaxis?.range){
      clearCamera.current={xaxis:{range:[...axes.xaxis.range],autorange:false},
        yaxis:{range:[...axes.yaxis.range],autorange:false}};
    }
    onClear?.();
  }
  function up(event){
    const start=pointer.current;
    pointer.current=null;
    if(!start||start.id!==event.pointerId||Math.hypot(start.x-event.clientX,start.y-event.clientY)>6)return;
    const target=hit(event,event.pointerType==="touch");
    if(target?.edge)onRelation?.(target.edge);
    else if(target?.node)onInspect?.(target.node);
    else if(target&&(selected||relation))clearSelection();
  }
  release.current=up;
  useEffect(()=>{
    // Plotly's drag cover lives outside the graph, so a native capture listener
    // receives the release even when the plot retargets a mouse interaction.
    const onRelease=event=>release.current?.(event);
    const onCancel=()=>{pointer.current=null;};
    const onMovement=event=>{
      const start=pointer.current;
      if(start?.id===event.pointerId&&Math.hypot(start.x-event.clientX,start.y-event.clientY)>6)onCancel();
    };
    window.addEventListener("pointerup",onRelease,true);
    window.addEventListener("pointermove",onMovement,true);
    window.addEventListener("pointercancel",onCancel,true);
    return()=>{
      window.removeEventListener("pointerup",onRelease,true);
      window.removeEventListener("pointermove",onMovement,true);
      window.removeEventListener("pointercancel",onCancel,true);
    };
  },[]);
  const concentrationVisible=viewOptions.shading!=="off";
  const rotation=Math.max(-90,Math.min(90,Number(viewOptions.rotation)||0));
  const concentrationMetric=Object.hasOwn(CONCENTRATION_METRICS,viewOptions.metric)?viewOptions.metric:"revenue";
  const setConcentrationVisible=checked=>onViewOptions?.({shading:checked?"":"off"});
  const setRotation=value=>onViewOptions?.({rotation:value?String(value):""},true);
  const setConcentrationMetric=metric=>onViewOptions?.({metric});
  const reconstructed=viewOptions.fitEvidence==="reconstructed";
  const contours=viewOptions.sigma!=="off";
  const sigmaLimit=displaySigmaLimit(viewOptions.sigmaLimit);
  const cadence=viewOptions.cadence==="year"?"year":"month";
  const sectorFit=data.concentration?.sectorLayout;
  const archiveFit=sectorMode?bearingVersion&&sectorFit?.bearingVersion===bearingVersion?sectorFit:null:data.concentration;
  const calendar=archiveFit?.[reconstructed?"estimatedCalendar":"calendar"]?.[cadence]?.[concentrationMetric];
  const eventFit=concentrationAt(archiveFit?.metrics?.[concentrationMetric],day);
  const periodFit=concentrationAt(calendar,day);
  const snapshot=reconstructed?periodFit:periodFit?.day===day?periodFit:eventFit;
  const concentration=snapshot?.fit;
  const fitAvailability=useId();
  const concentrationLayer=useMemo(()=>concentrationVisible?gaussianShapes(concentration,rotation,contours,sigmaLimit,view.nodes):[],
    [concentrationVisible,concentration,rotation,contours,sigmaLimit,view.nodes]);
  const fitBounds=useMemo(()=>concentrationVisible?gaussianBounds(concentration,rotation,sigmaLimit):null,
    [concentrationVisible,concentration,rotation,sigmaLimit]);
  const reportScale=useRef(onPlotScale);
  reportScale.current=onPlotScale;
  useEffect(()=>{
    const el=host.current;
    if(!el)return;
    let alive=true;
    let resizeFrame=0;
    const observer=new ResizeObserver(entries=>{
      const width=Math.round(entries[0].contentRect.width);
      if(!width||!ready.current)return;
      cancelAnimationFrame(resizeFrame);
      resizeFrame=requestAnimationFrame(()=>{
        if(!alive||Math.abs((el._fullLayout?.width??width)-width)<2)return;
        ready.current.Plots.resize(el).catch(()=>{});
      });
    });
    observer.observe(el);
    const detach=attachPlotPinch(el,()=>ready.current);
    loadPlotly().then(P=>{if(!alive)return;el.addEventListener("gvmt-cleanup",()=>P.purge(el),{once:true});
      return P.newPlot(el,[],{},{responsive:true,displaylogo:false}).then(()=>{if(alive){
        ready.current=P;
        el.on("plotly_afterplot",()=>requestAnimationFrame(()=>{
          if(!alive)return;
          positionNetworkLabels(el);
          const axis=el._fullLayout?.xaxis;
          const pixelsPerUnit=axis?Math.abs(axis._length/(axis.range[1]-axis.range[0])):0;
          if(Number.isFinite(pixelsPerUnit)&&pixelsPerUnit>0)reportScale.current?.(pixelsPerUnit);
        }));
      }else P.purge(el);});
    }).catch(e=>alive&&setError(e.message));
    return()=>{alive=false;observer.disconnect();cancelAnimationFrame(resizeFrame);ready.current=null;detach();el.dispatchEvent(new Event("gvmt-cleanup"));};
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
      const selectedEdge=relation&&view.edges.find(edge=>relationKey(edge)===relation);
      if(selectedEdge){
        const a=focus.get(selectedEdge.source),b=focus.get(selectedEdge.target);
        traces.push({type:"scatter",mode:"lines",x:[a.x,b.x],y:[a.y,b.y],hoverinfo:"skip",
          line:{color:color.selected,width:3}});
      }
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
      if(sectorMode&&viewOptions.mixGlyph==="on")
        for(const n of view.nodes)shape.push(...sectorSpokes(n,bearingSectors,color.ink));
      const affected=new Set(view.nodes.filter(node=>antitrustAt(node,day).length).map(node=>node.id));
      traces.push({type:"scatter",mode:"markers",x:view.nodes.map(v=>v.x),y:view.nodes.map(v=>v.y),
        text:view.nodes.map(v=>esc(names.get(v.id))),customdata:view.nodes.map(v=>v.id),hoverinfo:"skip",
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
      const boundsNodes=sectorMode?view.nodes:data.nodes;
      const xs=boundsNodes.length?boundsNodes.map(v=>v.x):[-1,1],ys=boundsNodes.length?boundsNodes.map(v=>v.y):[-1,1];
      if(fitBounds){xs.push(fitBounds.x0,fitBounds.x1);ys.push(fitBounds.y0,fitBounds.y1);}
      const xr=[Math.min(...xs)-4,Math.max(...xs)+4],yr=[Math.min(...ys)-3,Math.max(...ys)+3];
      const preservedCamera=clearCamera.current;
      clearCamera.current=null;
      const camera=follow?followNetwork(view.nodes,fitBounds?[...shape,fitBounds]:shape,el._fullLayout,
        matchMedia("(prefers-reduced-motion: reduce)").matches):preservedCamera??{};
      return P.react(el,traces,{uirevision:sectorMode?"sector-bearings-layout":"fixed-lineage-layout",showlegend:false,dragmode:"pan",hovermode:"closest",
        paper_bgcolor:color.paper,plot_bgcolor:color.paper,margin:{l:4,r:4,t:28,b:0},
        xaxis:{visible:false,range:xr,...camera.xaxis},yaxis:{visible:false,range:yr,scaleanchor:"x",scaleratio:1,...camera.yaxis},shapes:[...concentrationLayer,...shape],
        annotations:view.nodes.length?[]:[{xref:"paper",yref:"paper",x:.5,y:.5,text:sectorMode?"No documented sector placement at this date":"No matching named records at this date",showarrow:false,font:{color:color.muted,size:16}}]},
        {responsive:true,scrollZoom:true,displaylogo:false,modeBarButtonsToRemove:["select2d","lasso2d","zoomIn2d","zoomOut2d","toImage","autoScale2d"]}).then(()=>requestAnimationFrame(()=>{if(alive)positionNetworkLabels(el);}));
    }).catch(e=>alive&&setError(e.message));
    return()=>{alive=false;};
  },[data,view,day,selected,showNames,ringScale,follow,concentrationLayer,fitBounds,relation,sectorMode,bearingSectors,viewOptions.mixGlyph]);
  function fit(){loadPlotly().then(P=>{
    if(!host.current)return;
    const el=host.current;
    if(!fitBounds||!view.nodes.length)return P.relayout(el,{"xaxis.autorange":true,"yaxis.autorange":true});
    const {xaxis,yaxis}=followNetwork(view.nodes,[...el.layout.shapes,fitBounds],null,true);
    return P.relayout(el,{"xaxis.autorange":false,"yaxis.autorange":false,"xaxis.range":xaxis.range,"yaxis.range":yaxis.range});
  }).catch(e=>setError(e.message));}
  return <div className="plot-shell">
    <div className="plot-tools"><PlotIcon name="fit" label="Fit graph" onClick={fit}/><span>Hover for a preview · Click or tap for evidence · Drag to pan</span></div>
    <p className="antitrust-key"><span aria-hidden="true">◆</span> Documented antitrust ruling or court-ordered remedy</p>
    <section className="concentration-settings" aria-label="Gaussian fit configuration">
      <div className="concentration-primary">
        <label>Fit metric <select value={concentrationMetric} onChange={e=>setConcentrationMetric(e.target.value)}>
          {Object.entries(CONCENTRATION_METRICS).map(([key,name])=><option key={key} value={key}>{name}</option>)}
        </select></label>
        <label>Max. standard deviations <input type="range" min="1" max={MAX_SIGMA_LIMIT} step="1"
          aria-label="Maximum displayed standard deviations" aria-valuetext={`${sigmaLimit} standard deviations`}
          aria-describedby={!concentration||!concentrationVisible?fitAvailability:undefined}
          value={sigmaLimit} disabled={!concentration||!concentrationVisible}
          onChange={e=>onViewOptions?.({sigmaLimit:Number(e.target.value)===DEFAULT_SIGMA_LIMIT?"":e.target.value})}/>
          <span aria-hidden="true">{sigmaLimit}σ</span>
        </label>
      </div>
      {(!concentration||!concentrationVisible)&&<p id={fitAvailability} className="hint">
        {!concentration?"No fit is available for this metric and date. Try another metric or date.":"Turn on shading in Gaussian fit options to adjust the cutoff."}
      </p>}
      <details className="concentration-controls">
      <summary>Gaussian fit options · {CONCENTRATION_METRICS[concentrationMetric]} concentration{snapshot?` · ${snapshot.count} of ${snapshot.total} named companies`:""}</summary>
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
        ? sectorMode?"Fits the evidence-backed sector positions for this date. Shading describes this layout, not economy-wide concentration."
          :"Fits the full graph for the selected date. Shading describes the layout, not geography or economy-wide concentration."
        : concentrationMetric==="marketCap"?"Not enough verified market-cap observations at this date. No other metric is substituted."
        :concentrationMetric==="pe"?"Not enough eligible P/E observations at this date. No other metric is substituted."
        :snapshot?.reason==="degenerate_geometry"?"The eligible companies do not span two dimensions at this date."
        :"Not enough comparable records at this date to fit an ellipse."}
        {concentrationMetric==="profit"&&" Positive profits only; losses are not weights."}
        {concentrationMetric==="pe"&&" Positive trailing multiples only; this is not a measure of wealth."}</p>
      <label><input type="checkbox" checked={concentrationVisible} onChange={e=>setConcentrationVisible(e.target.checked)}/> Show shading</label>
      {" · "}
      <label><input type="checkbox" checked={contours} onChange={e=>onViewOptions?.({sigma:e.target.checked?"":"off"})}/> Show inner standard-deviation contours</label>
      {" · "}
      <label>Display rotation <input type="range" min="-90" max="90" step="1" value={rotation}
        disabled={!concentration||!concentrationVisible} onChange={e=>setRotation(Number(e.target.value))}/> {rotation}°</label>
      {" "}<button type="button" className="text-button" disabled={!rotation} onClick={()=>setRotation(0)}>Reset to fitted angle</button>
      {rotation!==0&&<p className="hint">Rotated for display. Reset to see the fitted orientation.</p>}
      </details>
    </section>
    {error&&<p role="status">The plot could not load. Use the enterprise directory to read the same records.</p>}
    <div className="network-hit-area" tabIndex={0} onKeyDown={event=>{
        if(event.key!=="Escape")return;
        if(previewHref){
          event.stopPropagation();
          if(previewHost.current?.contains(document.activeElement))event.currentTarget.focus();
          closePreview();
        }else if(selected||relation){
          event.stopPropagation();
          clearSelection();
        }
      }} onPointerMoveCapture={move} onPointerDownCapture={down}
      onPointerLeave={delayPreviewClose} onPointerCancel={()=>{pointer.current=null;closePreview();}}>
      <div ref={host} className="plot" data-testid="network-plot" aria-label="Interactive enterprise relationship graph. The directory and Connections list provide keyboard access to evidence. Press Escape to close the preview or clear the selection."/>
      {previewHref&&<div ref={previewHost} className="network-tooltip" role="group" aria-label="Graph preview"
        onPointerEnter={keepPreview} onPointerLeave={delayPreviewClose}
        onFocus={keepPreview} onBlur={()=>queueMicrotask(delayPreviewClose)}
        style={{left:preview.x,top:preview.y,
          transform:`translate(${preview.x>preview.width/2?"calc(-100% - 10px)":"10px"}, ${preview.y>preview.height/2?"calc(-100% - 10px)":"10px"})`}}>
        {previewEdge?<><strong>{nodes.get(previewEdge.source)?.name} → {nodes.get(previewEdge.target)?.name}</strong>
          <span>{previewEdge.kind.replaceAll("-"," ")} · {formatDay(previewEdge.date)}</span></>:
          <><strong>{names.get(previewNode.id)}</strong>
            {previewNode.state&&<span>{previewNode.state}</span>}
            {previewNode.sectorBearing&&<span>
              {previewNode.sectorBearing.label} · {(previewNode.sectorBearing.angle*180/Math.PI).toFixed(1)}°
              {previewNode.sectorBearing.source&&<> · <a href={previewNode.sectorBearing.source} target="_blank" rel="noreferrer">Source filing</a></>}
            </span>}
            <span>{relations.get(previewNode.id)??0} visible relationship{relations.get(previewNode.id)===1?"":"s"}</span>
            {antitrustAt(previewNode,day).length>0&&<span>Documented antitrust outcome</span>}</>}
        <a href={previewHref} onClick={event=>{
          if(event.button!==0||event.metaKey||event.ctrlKey||event.altKey||event.shiftKey)return;
          const openEvidence=previewEdge?onRelation:onInspect;
          if(!openEvidence)return;
          event.preventDefault();
          closePreview();
          openEvidence(previewEdge??previewNode.id);
        }}>Read more</a>
      </div>}
    </div>
  </div>;
}
