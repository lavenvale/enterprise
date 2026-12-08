import {relationKey} from "./network-inspection.mjs";
import React,{lazy,Suspense,useEffect,useMemo,useRef,useState} from "react";
import {buildPlot,framesOf,optionsOf} from "./gallery-plots.mjs";
import {observed,usableLink} from "./model.mjs";
import "./gallery.css";
import PlotIcon from "./PlotIcon.jsx";
import PlaybackSpeed from "./PlaybackSpeed.jsx";
import {playbackDelay} from "./playback-speed.mjs";
import {followRanges} from "./playback-camera.mjs";
import {attachPlotPinch} from "./plot-pinch.mjs";
import {DEFAULT_FIGURE,figurePath,groupPath,playbackRate,recordedFrame,viewPath} from "./routes.mjs";

const Network=lazy(()=>import("./Network.jsx"));
const base=import.meta.env.BASE_URL;
const galleryPath=(file)=>base+"gallery/"+file;
const display=(n)=>n==null?"Not reported":typeof n==="number"?new Intl.NumberFormat("en-US",{maximumFractionDigits:6}).format(n):n;
let plotly;
const getPlotly=()=>plotly??=import("plotly.js-cartesian-dist-min").then(m=>m.default);
const fetched=new Map();

function useJSON(path){
  const [state,set]=useState({path:null,body:null,error:false});
  useEffect(()=>{
    if(!path)return;
    let active=true;
    if(!fetched.has(path)){
      const request=fetch(path).then(r=>{
        if(!r.ok)throw new Error("No study data at "+path);
        return r.json();
      });
      fetched.set(path,request);
      request.catch(()=>fetched.delete(path));
    }
    fetched.get(path).then(body=>active&&set({path,body,error:false}))
       .catch(()=>active&&set({path,body:null,error:true}));
    return()=>{active=false;};
  },[path]);
  return path===state.path?state:{body:null,error:false};
}

function squareHeatmap(traces){
  return traces.length>0&&traces.every(({type,x,y,z})=>type==="heatmap"
    &&x?.length>1&&x.length===y?.length&&z?.length===y.length&&z.every(row=>row.length===x.length));
}
function matrixLayout(layout,traces){
  const {x,y}=traces[0];
  const style=(axis,values)=>({...axis,type:"category",categoryorder:"array",categoryarray:values,
    constrain:"domain",automargin:true,nticks:Math.min(axis?.nticks??12,12),tickfont:{size:11}});
  return {...layout,margin:{l:50,r:54,t:24,b:53},
    xaxis:style(layout?.xaxis,x),
    yaxis:{...style(layout?.yaxis,y),scaleanchor:"x",scaleratio:1}};
}
function NativePlot({model,title,reset,follow}){
  const slot=useRef(null);
  const [error,setError]=useState(false);
  const current=useRef(null);
  const square=squareHeatmap(model.traces);
  useEffect(()=>{
    const el=slot.current;
    let active=true;
    getPlotly().then(p=>{
      if(!active)return;
      current.current=p; 
      const traces=square?model.traces.map(trace=>trace.showscale===false?trace:{
        ...trace,colorbar:{...trace.colorbar,thickness:11,x:1.02,xpad:4,ypad:4,tickfont:{size:10},
          title:{...trace.colorbar?.title,side:"right",font:{size:10}}},
      }):model.traces;
      const axes=follow&&!square?followRanges(traces,model.layout??{},el._fullLayout,
        matchMedia("(prefers-reduced-motion: reduce)").matches):{};
      return p.react(el,traces,{
        margin:{l:57,r:20,t:24,b:57},paper_bgcolor:"#fff",plot_bgcolor:"#fff",
        font:{family:"EB Garamond, Georgia, serif",size:15,color:"#25172f"},
        legend:{orientation:"h",y:-.22},hovermode:"closest",barmode:"group",
        autosize:true,uirevision:reset,...(square?matrixLayout(model.layout,traces):model.layout),...axes,
      },{responsive:true,displaylogo:false,scrollZoom:false,
        modeBarButtonsToRemove:["toImage","select2d","lasso2d"]});
    }).catch(()=>active&&setError(true));
    return()=>{active=false;};
  },[model,reset,square,follow]);
  useEffect(()=>{
    const el=slot.current;
    const detach=attachPlotPinch(el,()=>current.current);
    return()=>{detach();current.current?.purge(el);};
  },[]);
  return <>
    {error&&<p role="status">The graphic could not render. The normalized source remains available.</p>}
    <div ref={slot} className={square?"native-plot native-plot-square":"native-plot"} role="img" aria-label={title+" data plot"} data-testid="native-study-plot"/>
  </>;
}
function FigureModel({model,title,reset,follow}){
  if(!model)return <p className="hint" role="status">Loading the archived observation…</p>;
  return <>
    {model.traces.some(t=>t.x?.length||t.y?.length)?<NativePlot model={model} title={title} reset={reset} follow={follow}/>:
      <p className="hint" role="status">No matching measured observations.</p>}
    {model.note&&<p className="hint">{model.note}</p>}
    {model.details&&<p className="hint">{model.details}</p>}
    {model.exact&&<dl className="gallery-values" aria-label="Exact selected values">
      {model.exact.map(([name,value])=><React.Fragment key={name}><dt>{name}</dt><dd>{display(value)}</dd></React.Fragment>)}
    </dl>}
    {model.events?.length>0&&<ul className="gallery-context">
      {model.events.map(event=><li key={event.date+event.event}><time dateTime={event.date}>{event.date}</time>{" "}
        <a href={usableLink(event.source_url)} target="_blank" rel="noopener noreferrer">{event.event}</a></li>)}
    </ul>}
    {model.records?.length>0&&<details className="native-records"><summary>Documented values ({model.records.length})</summary>
      <div className="native-records-table"><table aria-label={"Documented values for "+title}><tbody>
        {model.records.slice(0,100).map((row,i)=><tr key={i}>{row.map((v,j)=><td key={j}>{display(v)}</td>)}</tr>)}
      </tbody></table></div>
      {model.records.length>100&&<p className="hint">The first 100 rows are shown here; see the source file for the full set.</p>}
    </details>}
    {model.upstream&&<p><a href={usableLink(model.upstream)} target="_blank" rel="noopener noreferrer">Pinned committee inputs</a></p>}
  </>;
}
function EnterpriseFrame({day,follow,viewOptions,setView}){
  const {body:archive,error}=useJSON(base+"data/archive.json");
  const selected=viewOptions.entity??"",relation=viewOptions.relation??"";
  const select=entity=>setView({entity,relation:""});
  const selectRelation=edge=>setView({entity:edge.source,relation:relationKey(edge)});
  const clear=()=>setView({entity:"",relation:""});
  const view=useMemo(()=>archive?observed(archive,day):null,[archive,day]);
  const current=view?.nodes.find(n=>n.id===selected);
  const currentRelation=view?.edges.find(edge=>relationKey(edge)===relation);
  if(error)return <p role="status">The documented enterprise layer could not load.</p>;
  if(!archive||!view)return <p role="status" className="hint">Loading dated enterprise records…</p>;
  return <><Suspense fallback={<p role="status" className="hint">Loading native Plotly graph…</p>}>
    <Network data={archive} view={view} day={day} selected={selected} onInspect={select} onRelation={selectRelation} onClear={clear} relation={relation} showNames follow={follow} viewOptions={viewOptions} onViewOptions={setView}/>
  </Suspense>
  <p className="hint">{view.nodes.length} named nodes with documented records by this frame. The full Enterprises workspace includes an evidence sidebar and separate source-population lanes.</p>
  {currentRelation&&<p><strong>{currentRelation.kind.replaceAll("-"," ")}</strong>{" · "}{currentRelation.date}{" · "}
    {usableLink(currentRelation.source_url)&&<a href={usableLink(currentRelation.source_url)} target="_blank" rel="noopener noreferrer">Original relationship source</a>}</p>}
  {current&&<p><strong>{current.name}</strong>{" "}
    {usableLink(current.source_url)&&<a href={usableLink(current.source_url)} target="_blank" rel="noopener noreferrer">Original enterprise evidence</a>}</p>}
  </>;
}
function Controls({frames,index,jump,play,playing,follow,setFollow,speed,setSpeed}){
  if(frames.length<2)return null;
  const current=frames[index];
  return <>
    <div className="gallery-controls" aria-label="Observation playback controls">
      <PlotIcon className="action" name={playing?"pause":"play"} label={playing?"Pause":"Play observations"} onClick={play}/>
      <output className="hint" aria-label={`Observation ${index+1} of ${frames.length}`}>{index+1} / {frames.length.toLocaleString("en-US")}</output>
      <PlaybackSpeed speed={speed} onSpeed={setSpeed}/>
      {setFollow&&<label><input type="checkbox" checked={follow} onChange={e=>setFollow(e.target.checked)}/> Auto-fit during playback</label>}
    </div>
    <div className="gallery-range">
      <span>Recorded observation <strong>{current}</strong></span>
      <div className="gallery-scrubber">
        <PlotIcon name="back" label="Previous observation" onClick={()=>jump(index-1)} disabled={index===0}/>
        <input type="range" aria-label="Select recorded observation" aria-valuetext={String(current)}
          min={0} max={frames.length-1} step={1} value={index} onChange={event=>jump(Number(event.target.value),true)}/>
        <PlotIcon name="forward" label="Next observation" onClick={()=>jump(index+1)} disabled={index===frames.length-1}/>
      </div>
    </div>
  </>;
}
function PlotExplorer({spec,figure,view,day,setView,navigation}){
  const frames=useMemo(()=>framesOf(spec),[spec]);
  const index=recordedFrame(frames,view,day),[playing,setPlaying]=useState(false);
  const option=view.option??"",follow=view.fit!=="off",speed=playbackRate(view.speed);
  const disabled=useMemo(()=>String(view.hidden??"").split(",").filter(value=>/^\d+$/.test(value)).map(Number),[view.hidden]);
  const setIndex=(i,replace=false)=>setView({frame:String(frames[i])},replace);
  useEffect(()=>setPlaying(false),[navigation]);
  const options=optionsOf(spec,index);
  const selected=options.includes(option)?option:options[0];
  const current=frames[index];
  // While playback is running, wait until the pinned term dataset is present before advancing.
  const {body:extra,error}=useJSON(spec.kind==="congress"&&current?galleryPath("data/congress-"+current+".json"):null);
  const finish=index>=frames.length-1;
  const delay=playbackDelay({last:finish,kind:spec.kind,cadence:spec.cadence,speed});
  useEffect(()=>{
    if(!playing||(spec.kind==="congress"&&!extra))return;
    const timer=setTimeout(()=>{if(finish)setPlaying(false);else setIndex(index+1,true);},delay);
    return()=>clearTimeout(timer);
  },[delay,extra,finish,index,playing,spec.kind]);
  const computed=useMemo(()=>spec.kind!=="network"?buildPlot(spec,index,selected,extra,disabled):null,
    [spec,index,selected,extra,disabled]);
  const jump=(i,replace=false)=>{setPlaying(false);setIndex(i,replace);};
  const play=()=>{if(!playing&&index===frames.length-1)setIndex(0);setPlaying(!playing);};
  const selectionLabel=spec.kind==="matrix"||spec.kind==="scatterFrame"||spec.kind==="congress"?"Choose chamber / metric":"Series / cohort";
  return <figure className="study-figure">
    <div className="native-selections">
      {options.length>0&&<label className="figure-selection">{selectionLabel}
        <select value={selected} onChange={e=>setView({option:e.target.value})}>
          {options.map(value=><option key={value} value={value}>{value}</option>)}
        </select></label>}
      {spec.kind==="series"&&spec.columns?.length>1&&<fieldset className="gallery-series"><legend>Displayed series</legend>
        {spec.columns.map((col,i)=><label key={col}><input type="checkbox" checked={!disabled.includes(i)}
          onChange={()=>setView({hidden:(disabled.includes(i)?disabled.filter(k=>k!==i):[...disabled,i]).join(",")})}/>{col}</label>)}</fieldset>}
    </div>
    <Controls frames={frames} index={index} jump={jump} play={play} playing={playing} follow={follow} setFollow={spec.kind==="matrix"?null:v=>setView({fit:v?"":"off"})} speed={speed} setSpeed={v=>setView({speed:String(v)})}/>
    <div className="plot-screen">
      {error?<p role="status">The selected term could not load.</p>:spec.kind==="network"?
        <EnterpriseFrame day={current??spec.frames[0]} follow={playing&&follow} viewOptions={view} setView={setView}/>:<FigureModel model={computed} title={figure.title} reset={selected} follow={playing&&follow}/>}
    </div>
    <figcaption>{figure.caption}</figcaption>
  </figure>;
}
function PlotEntry({figure,onSwitch,view,day,setView,direct,navigation}){
  const {body,error}=useJSON(figure.data?galleryPath(figure.data):null);
  return <article aria-label={figure.title} className="gallery-panel">
    <div className="gallery-card-copy"><p className="eyebrow">{figure.group}</p><h3>{figure.title}</h3>{direct&&<a href={direct}>Open this plot</a>}</div>
    {!figure.data?<><p>{figure.caption}</p><p className="hint" role="status">{figure.note}</p>
      {figure.related&&<button onClick={()=>onSwitch(figure.related)}>Open related native observations</button>}</>:
      error?<p role="status">The archived numerical records could not load. No image is substituted.</p>:
      body?<PlotExplorer key={figure.id} spec={body} figure={figure} view={view} day={day} setView={setView} navigation={navigation}/>:<p className="hint" role="status">Loading native plot data…</p>}
    <p><a href={usableLink(figure.source)} target="_blank" rel="noopener noreferrer">Original study evidence</a></p>
  </article>;
}
function GridCard({figure,onSwitch,...props}){
  const slot=useRef(null);
  const [visible,setVisible]=useState(false);
  const [height,setHeight]=useState(0);
  useEffect(()=>{
    const element=slot.current;
    if(!("IntersectionObserver" in window)){
      setVisible(true);
      return;
    }
    const observer=new IntersectionObserver(([entry])=>{
      if(!entry.isIntersecting){
        const rendered=element.firstElementChild;
        if(rendered?.classList.contains("gallery-panel"))setHeight(rendered.getBoundingClientRect().height);
      }
      setVisible(entry.isIntersecting);
    },{rootMargin:"240px 0px"});
    observer.observe(element);
    return()=>observer.disconnect();
  },[]);
  return <div ref={slot} className="gallery-grid-slot" style={{minHeight:height||undefined}}>
    {visible||!figure.data?<PlotEntry figure={figure} onSwitch={onSwitch} {...props}/>:
      <article className="gallery-grid-placeholder" aria-label={figure.title}>
        <p className="eyebrow">{figure.group}</p><h3>{figure.title}</h3>
        <p className="hint">Plot loads as you scroll.</p><a href={props.direct}>Open this plot</a>
      </article>}
  </div>;
}
const groupPrefix="all:";
export default function Gallery({state,setRoute}){
  const {body:manifest,error}=useJSON(galleryPath("index.json"));
  const id=state.figure??DEFAULT_FIGURE;
  const [navigation,setNavigation]=useState(0);
  useEffect(()=>{
    const stop=()=>setNavigation(n=>n+1);
    window.addEventListener("popstate",stop);
    window.addEventListener("hashchange",stop);
    return()=>{window.removeEventListener("popstate",stop);window.removeEventListener("hashchange",stop);};
  },[]);
  const setId=value=>setRoute({figure:figurePath(value)});
  const propsFor=figure=>({
    view:state.plots?.[figure.id]??{},day:state.day,navigation,
    setView:(patch,replace=false)=>setRoute(prev=>({plots:{...prev.plots,[figure.id]:{...prev.plots?.[figure.id],...patch}}}),replace),
  });
  if(error||(manifest&&manifest.version!==2))return <p className="hint" role="status">The native study register is unavailable. See Sources for the research archive.</p>;
  if(!manifest)return <p className="hint" role="status">Loading the study register…</p>;
  const groups=Map.groupBy(manifest.figures,record=>record.group);
  const group=[...groups.keys()].find(label=>groupPath(label)===id);
  const selection=groups.get(group);
  const figure=manifest.figures.find(record=>record.id===id)||manifest.figures.find(record=>record.id===DEFAULT_FIGURE)||manifest.figures[0];
  const native=manifest.figures.filter(record=>record.data).length;
  return <section className="gallery" aria-labelledby="figures-heading">
    <div className="study-copy"><h2 id="figures-heading">Explore the figures</h2>
    <p>Explore documented records in the browser. The chart updates from the study’s data, not a saved image or video.</p>
    <label className="figure-selection">Study figure
      <select value={selection?groupPrefix+group:figure.id} onChange={e=>setId(e.target.value)}>
        {[...groups].map(([group,list])=><optgroup key={group} label={group}>
          <option value={groupPrefix+group}>All {group} plots</option>
          {list.map(f=><option key={f.id} value={f.id}>{f.title}{!f.data?" (source only)":""}</option>)}</optgroup>)}
      </select>
    </label>
    <p className="gallery-count hint">{native} native views in {groups.size} study groups. Playback starts only when requested.</p></div>
    {selection?<section aria-label={"All "+group+" plots"}>
      <p className="hint study-copy">{selection.length} figures. Charts load as you scroll; source-only figures are labeled.</p>
      <div className="gallery-grid">
        {selection.map(item=><GridCard key={item.id} figure={item} onSwitch={setId} direct={viewPath({...state,figure:item.id})} {...propsFor(item)}/>)}
      </div>
    </section>:<PlotEntry key={figure.id} figure={figure} onSwitch={setId} {...propsFor(figure)}/>}
  </section>;
}
