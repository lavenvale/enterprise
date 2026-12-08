import ConcentrationControls from "./ConcentrationControls.jsx";
import {concentrationView} from "./concentration.mjs";
import TrayDivider from "./TrayDivider.jsx";
import "./explorer-trays.css";
import {relationKey} from "./network-inspection.mjs";
import "./lavenvale-footer.css";
import {ANTITRUST_LABELS,antitrustAt} from "./antitrust.mjs";
import {RegistryEvidence} from "./RegistryEvidence.jsx";
import {LineageDirectory} from "./LineageDirectory.jsx";
import {sectorFrame} from "./sector-layout.mjs";
import RingGuide from "./RingGuide.jsx";
import {RADIUS_SCALES} from "./rings.mjs";
import PlotIcon from "./PlotIcon.jsx";
import PlaybackSpeed from "./PlaybackSpeed.jsx";
import {playbackDelay} from "./playback-speed.mjs";
import React,{useEffect,useMemo,useRef,useState,lazy,Suspense} from "react";
import {clampDay,financial,formatDay,iso,moveDate,numLabel,observed,populationAt,usableLink,utc,valuation} from "./model.mjs";
import {sources} from "./studies.mjs";
import {DEFAULT_FIGURE,DEFAULT_NETWORK_CADENCE,playbackRate,routeState,viewPath} from "./routes.mjs";


const Network=lazy(()=>import("./Network.jsx"));
const Gallery=lazy(()=>import("./Gallery.jsx"));
const repo="https://github.com/lavenvale/enterprise";
const normal=new Intl.NumberFormat("en-US");
const cash=new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",notation:"compact",maximumFractionDigits:1});
const DAY=86400000;

function Link({url,children}){
  const link=usableLink(url);
  return link?<a href={link} target="_blank" rel="noopener noreferrer">{children}</a>:null;
}
function Dots({value,lane}){
  const ref=useRef(null);
  useEffect(()=>{
    const canvas=ref.current;
    if(!canvas)return;
    const ctx=canvas.getContext("2d");
    ctx.clearRect(0,0,canvas.width,canvas.height);
    if(!value)return;
    const cols=value>4000?132:value>1200?100:value>380?68:46;
    const pitchX=(canvas.width-4)/cols;
    const rows=Math.ceil(value/cols);
    const pitchY=Math.min(pitchX,(canvas.height-4)/rows);
    ctx.fillStyle=getComputedStyle(canvas).getPropertyValue("--population-"+lane).trim();
    for(let i=0;i<value;i++){const x=2+i%cols*pitchX,y=2+Math.floor(i/cols)*pitchY;ctx.fillRect(x,y,Math.max(1,Math.min(3.2,pitchY*.68)),Math.max(1,Math.min(3.2,pitchY*.68)));}
  },[value,lane]);
  return value>0?<canvas className="dots" ref={ref} width="420" height="188" aria-hidden="true"/>:null;
}
function Populations({population,day,coverage}){
  return <section className="population" aria-label="Observed populations">
    <p className="eyebrow">Source counts</p><h3>Beyond the named graph</h3>
    <p className="hint">One dot per distinct source ID observed since Jan. 1. These sets overlap and cannot be added.</p>
    {sources.filter(source=>source.id!=="sec").map(source=>{
      const value=populationAt(population,day,source.id);
      return <div className="lane" key={source.id}>
        <div className="lane-title"><span>{source.name}</span><strong data-testid={"count-"+source.id}>{value>0?numLabel(value):value===0?"No observations yet":"Outside coverage"}</strong></div>
        {value>0&&<div className="lane-unit">{source.unit}</div>}
        {value>0&&day>coverage[source.id].through&&<p className="lane-unit">Through {coverage[source.id].through.length===10?formatDay(coverage[source.id].through):coverage[source.id].through}</p>}
        <Dots value={value} lane={source.id}/>
      </div>;
    })}
  </section>;
}
function Details({entity,archive,day,setEntity,tab,setTab,relation,setRelation,detailsRef}){
  const byId=useMemo(()=>new Map(archive.nodes.map(n=>[n.id,n])),[archive]);
  if(!entity)return <section id="enterprise-evidence" className="details placeholder" aria-label="Enterprise evidence"><p className="eyebrow">Evidence</p><h2>Select an enterprise</h2><p>Select a node or a directory entry to read its sources, timeline, and documented connections.</p></section>;
  const annual=financial(entity,day),pe=valuation(entity,day),antitrust=antitrustAt(entity,day);
  const relations=archive.edges.filter(e=>e.date<=day&&(e.source===entity.id||e.target===entity.id)).slice().reverse();
  const selectedRelation=relations.find(edge=>relationKey(edge)===relation);
  const history=entity.history.filter(h=>h.date<=day).slice().reverse();
  return <section id="enterprise-evidence" className="details" aria-label="Enterprise evidence" tabIndex={-1} ref={detailsRef}>
    <p className="eyebrow">Enterprise evidence</p><h2>{entity.name}</h2>{entity.state_basis&&<p className="hint">{entity.state_basis}</p>}
    {!!antitrust.length&&<section className="antitrust-evidence" aria-label="Documented antitrust outcomes">
      <h3>Documented antitrust outcomes</h3><ul>{antitrust.map(event=><li key={event.case_id}>
        <strong>{ANTITRUST_LABELS[event.outcome]}</strong> · <time dateTime={event.date}>{formatDay(event.date)}</time>
        <p>{event.notes}</p><Link url={event.source_url}>{event.case}</Link>
      </li>)}</ul>
    </section>}
    <div className="detail-tabs" aria-label="Evidence views">
      {[["timeline","Timeline"],["connections","Connections"],["financials","Financials"]].map(([id,label])=>
        <button className={tab===id?"current":""} aria-pressed={tab===id} onClick={()=>setTab(id)} key={id}>{label}</button>)}
    </div>
    {tab==="timeline"&&<><ol className="events">
      {history.map((h,i)=><li key={h.date+"-"+i}><time dateTime={h.date}>{formatDay(h.date)}</time>
        <strong>{h.event.replaceAll("-"," ")}</strong>{h.notes&&<p>{h.notes}</p>}<Link url={h.source_url}>Original source</Link></li>)}</ol>
      {!history.length&&<p>No separate lifecycle record is available by this date.</p>}
    </>}
    {tab==="connections"&&<>{selectedRelation&&<section className="selected-relation" aria-label="Relationship evidence">
      <p className="eyebrow">Relationship evidence</p>
      <h3>{byId.get(selectedRelation.source)?.name} → {byId.get(selectedRelation.target)?.name}</h3>
      <p><strong>{selectedRelation.kind.replaceAll("-"," ")}</strong> · <time dateTime={selectedRelation.date}>{formatDay(selectedRelation.date)}</time></p>
      {selectedRelation.notes&&<p>{selectedRelation.notes}</p>}
      <Link url={selectedRelation.source_url}>Original relationship source</Link>
    </section>}<ol className="events">{relations.map((h,i)=>{
      const other=byId.get(h.source===entity.id?h.target:h.source);
      return <li key={h.date+"-"+i}><time dateTime={h.date}>{formatDay(h.date)}</time>
        <button type="button" className="text-button" aria-pressed={relation===relationKey(h)} onClick={()=>setRelation(h)}>{h.kind.replaceAll("-"," ")} details</button>
        <button className="text-button" onClick={()=>setEntity(other.id)}>{other.name}</button>
        {h.notes&&<p>{h.notes}</p>}<Link url={h.source_url}>Original source</Link></li>;
    })}</ol>{!relations.length&&<p>No dated links to show.</p>}</>}
    {tab==="financials"&&<dl className="finance">
      <dt>Annual revenue</dt><dd>{annual?.revenue?cash.format(+annual.revenue):"Not documented"} {annual?.revenue&&<Link url={annual.revenue_source}>Source</Link>}</dd>
      <dt>Annual net income</dt><dd>{annual?.profit?cash.format(+annual.profit):"Not documented"} {annual?.profit&&<Link url={annual.profit_source}>Source</Link>}</dd>
      <dt>Trailing P/E</dt><dd>{pe?Number(pe.pe_ratio).toFixed(2)+"×":"No supported close this month"} {pe&&<Link url={pe.source}>Source</Link>}</dd>
      {annual&&<><dt>Fiscal period end</dt><dd>{formatDay(annual.period_end)}</dd><dt>Publicly reported</dt><dd>{formatDay(annual.as_of)}</dd></>}
    </dl>}
    {entity.source_url&&<p className="entity-source"><Link url={entity.source_url}>Record identifying this enterprise</Link></p>}
  </section>;
}
const assetBase=import.meta.env.BASE_URL;
async function loadAtlasJSON(path){
  const response=await fetch(assetBase+path);
  if(!response.ok)throw new Error("HTTP "+response.status);
  return response.json();
}

function Library({state,set,share,shareStatus,resetVersion}){
  return <section className="library studies-library">
    <div className="study-copy">
      <p className="eyebrow">Research library</p><h1>Studies and figures</h1>
      <p>Explore documented observations and their original sources.</p>
      <PlotIcon name="share" label="Share" onClick={share}/>
      {shareStatus&&<span role="status" className="share-status">{shareStatus}</span>}
    </div>
    <Suspense fallback={<p className="study-copy hint" role="status">Loading study plots…</p>}>
      <Gallery key={resetVersion} state={state} setRoute={set}/>
    </Suspense>
  </section>;
}
function Provenance({archive}){
  return <section className="library"><p className="eyebrow">Evidence register</p><h1>Sources and boundaries</h1>
    <p>The timeline begins in 1776 whether or not a source exists for that year. Cutoff: <strong>{formatDay(archive.cutoff)}</strong>. A missing observation is not zero. A price record is not an issuer identity, and a relationship requires dated documentary evidence.</p>
    <ul className="source-list">{sources.map(s=><li key={s.id}><h2>{s.name}</h2><time>{archive.coverage[s.id].from} to {archive.coverage[s.id].through}</time><p>{s.about}</p><Link url={s.url}>Source archive</Link></li>)}</ul>
    <p><Link url={archive.source+"/price-history"}>Price provenance and reuse notes</Link><span className="separator"> · </span><Link url={archive.source+"/population"}>Population inputs and reconstruction</Link></p>
    <p className="hint">This website requests no automated access, indexing or AI reuse. Those signals do not block someone who can reach a public URL.</p>
  </section>;
}
// A figure selection is navigation; date, playback and configurations are not.
function routeIdentity({tab,workspace,figure}){
  return tab==="studies"?`studies:${figure}`:`${tab}:${workspace??""}`;
}
const currentPath=()=>location.pathname+location.search+location.hash;

export default function App(){
  const [dataset,setDataset]=useState(null);
  const [ringPixelsPerUnit,setRingPixelsPerUnit]=useState(null);
  const {archive,population,error}=dataset??{};
  const [state,setState]=useState(()=>routeState(location));
  const ringScale=["linear","log","sqrt"].includes(state.rings)?state.rings:"sqrt";
  const followPlayback=state.fit!=="off",speed=playbackRate(state.speed),showNames=state.names!=="off";
  const [playing,setPlaying]=useState(false),[shareStatus,setShareStatus]=useState("");
  const stateRef=useRef(state);stateRef.current=state;
  const [resetVersion,setResetVersion]=useState(0);
  const entry=useRef(null);
  if(!entry.current)entry.current={identity:routeIdentity(state),path:currentPath()};
  const recordEntry=(next,path)=>{
    const identity=routeIdentity(next);
    if(entry.current.identity!==identity)entry.current={identity,path};
  };
  const set=(patch,replace=false)=>{
    const next={...stateRef.current,...(typeof patch==="function"?patch(stateRef.current):patch)};
    const path=viewPath(next);
    recordEntry(next,path);
    if(currentPath()!==path)history[replace?"replaceState":"pushState"]({}, "",path);
    stateRef.current=next;setState(next);
  };
  useEffect(()=>{
    const restore=()=>{
      const next=routeState(location,archive);
      recordEntry(next,currentPath());
      setPlaying(false);setShareStatus("");stateRef.current=next;setState(next);
    };
    window.addEventListener("hashchange",restore);window.addEventListener("popstate",restore);
    return()=>{window.removeEventListener("hashchange",restore);window.removeEventListener("popstate",restore);};
  },[archive]);
  useEffect(()=>{
    const canonical=document.querySelector('link[rel="canonical"]');
    if(canonical)canonical.href=new URL(location.pathname==="/"?"/":viewPath(state).split("?")[0],"https://enterprise.lavenvale.com").href;
  },[state.tab,state.figure,state.workspace]);
  const net=state.tab==="enterprises"&&state.workspace!=="registries";
  const sectorMode=state.layout==="sectors";
  const [bearings,setBearings]=useState(undefined);
  useEffect(()=>{
    if(!net||!sectorMode||bearings!==undefined)return;
    let active=true;
    loadAtlasJSON("data/sector-bearings.json").then(value=>active&&setBearings(value.schema===1?value:null))
      .catch(()=>active&&setBearings(null));
    return()=>{active=false;};
  },[net,sectorMode,bearings]);
  const needsArchive=net||state.tab==="sources";
  useEffect(()=>{
    if(!needsArchive||dataset)return;
    let active=true;
    Promise.all([loadAtlasJSON("data/archive.json"),loadAtlasJSON("data/enterprise-population.json"),
      loadAtlasJSON("data/concentration.json").catch(()=>null)]).then(([archive,population,concentration])=>{
      if(concentration?.revision===archive.revision&&[1,2].includes(concentration.schema))archive.concentration=concentration;
      if(archive.schema!==1||!Array.isArray(archive.nodes)||!Array.isArray(archive.edges)||!population.first_observations_per_day){
        throw new Error("Unexpected data schema");
      }
      if(active){
        setState(routeState(location,archive));
        setDataset({archive,population});
      }
    }).catch(()=>active&&setDataset({error:true}));
    return()=>{active=false;};
  },[needsArchive,dataset]);
  useEffect(()=>{
    if(new URLSearchParams(location.hash.slice(1)).has("tab"))
      history.replaceState(history.state,"",viewPath(routeState(location,archive)));
  },[archive,state.tab]);
  const frameDelay=playbackDelay({last:state.day===archive?.cutoff,cadence:state.cadence,speed});
  useEffect(()=>{
    if(!playing||!archive)return;
    const timer=setTimeout(()=>{
      if(stateRef.current.day===archive.cutoff){setPlaying(false);return;}
      set({day:moveDate(stateRef.current.day,stateRef.current.cadence,archive)},true);
    },frameDelay);
    return()=>clearTimeout(timer);
  },[archive,playing,state.day,frameDelay]);
  const view=useMemo(()=>archive&&net?observed(archive,state.day,state):null,[archive,net,state.day,state.query,state.scope,state.selected]);
  const sectorView=useMemo(()=>sectorMode&&view?sectorFrame(view,bearings,state.day):null,[sectorMode,view,bearings,state.day]);
  const fitSettings=archive&&net?concentrationView({data:archive,day:state.day,viewOptions:state,
    sectorMode,bearingVersion:bearings?.version}):null;
  const candidate=archive&&net&&archive.nodes.find(n=>n.id===state.selected);
  const entity=candidate&&(candidate.history.some(e=>e.date<=state.day)
    ||archive.edges.some(e=>e.date<=state.day&&(e.source===candidate.id||e.target===candidate.id))
    ||financial(candidate,state.day)||valuation(candidate,state.day))?candidate:null;
  const jump=(day)=>{setPlaying(false);set({day:clampDay(day,archive)});};
  const detailsRef=useRef(null), focusDetails=useRef(false);
  const [leftWidth,setLeftWidth]=useState(270),[rightWidth,setRightWidth]=useState(288);
  const [leftHeight,setLeftHeight]=useState(272),[rightHeight,setRightHeight]=useState(320);
  const [compactTrays,setCompactTrays]=useState(()=>matchMedia("(max-width:1200px)").matches);
  useEffect(()=>{
    const media=matchMedia("(max-width:1200px)");
    const sync=()=>setCompactTrays(media.matches);
    media.addEventListener("change",sync);sync();
    return()=>media.removeEventListener("change",sync);
  },[]);
  const [leftCollapsed,setLeftCollapsed]=useState(false),[rightCollapsed,setRightCollapsed]=useState(false);
  useEffect(()=>{
    if(focusDetails.current&&detailsRef.current){
      focusDetails.current=false;
      const destination=detailsRef.current;
      requestAnimationFrame(()=>{
        if(destination.isConnected){
          destination.focus({preventScroll:true});
          destination.scrollIntoView({block:"nearest"});
        }
      });
    }
  });
  const select=id=>{setRightCollapsed(false);set({selected:id,relation:""});};
  const inspectNode=id=>{setRightCollapsed(false);focusDetails.current=true;setPlaying(false);set({selected:id,relation:"",detail:"timeline"});};
  const inspectRelation=edge=>{setRightCollapsed(false);focusDetails.current=true;setPlaying(false);set({selected:edge.source,relation:relationKey(edge),detail:"connections"});};
  const selectRelation=edge=>set({relation:relationKey(edge),detail:"connections"});
  const share=async()=>{
    const url=new URL(viewPath(state),location.origin).href;
    setShareStatus("");
    if(typeof navigator.share==="function"){
      try{await navigator.share({title:state.tab==="studies"?"Lavenvale Enterprise: Studies":"Lavenvale Enterprise",url});return;}
      catch(error){if(error.name==="AbortError")return;}
    }
    try{await navigator.clipboard.writeText(url);setShareStatus("Link copied");}
    catch{setShareStatus("Could not copy the view link. You can copy it from the address bar.");}
  };
  const hasPlot=net||state.tab==="studies";
  const titlePath=hasPlot?entry.current.path:"/";
  const resetPlot=event=>{
    if(!hasPlot||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    event.preventDefault();
    const opening=new URL(entry.current.path,location.origin);
    const next=routeState(opening,archive);
    const path=entry.current.path;
    if(currentPath()!==path)history.pushState({},"",path);
    setPlaying(false);setShareStatus("");focusDetails.current=false;
    setLeftCollapsed(false);setRightCollapsed(false);
    setLeftWidth(270);setRightWidth(288);setLeftHeight(272);setRightHeight(320);
    setRingPixelsPerUnit(null);
    stateRef.current=next;setState(next);
    // A fresh plotting instance discards transient interaction state, not the page.
    setResetVersion(value=>value+1);
  };
  const navigate=(tab,figure=null,workspace="network")=>{
    const cadence=tab==="enterprises"&&!net?DEFAULT_NETWORK_CADENCE:state.cadence;
    return {
      href:viewPath({tab,workspace,figure:figure??DEFAULT_FIGURE,day:tab===state.tab?state.day:null,cadence}),
      onClick:event=>{
        if(event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
        event.preventDefault();setPlaying(false);setShareStatus("");set({tab,figure:figure??DEFAULT_FIGURE,workspace,cadence});
      },
    };
  };
  return <>
    <a className="skip" href="#main-content" onClick={event=>{
      event.preventDefault();document.getElementById("main-content").focus();
    }}>Skip to content</a>
    <header><div className="brand"><a href="/" aria-label="Enterprise home"><img className="enterprise-logo" src={assetBase+"enterprise-logo.svg"} width="36" height="36" alt=""/></a><div><p className="eyebrow">Lavenvale research</p><a className="wordmark" href={titlePath} onClick={hasPlot?resetPlot:undefined} title={hasPlot?"Reset this plot to its opening view":undefined}>Enterprise</a></div></div>
      <nav aria-label="Main views" className="view-links">{[["enterprises","Network"],["studies","Studies"],["sources","Sources"]].map(([id,label])=>
        <a key={id} {...navigate(id)} aria-current={state.tab===id&&!(id==="enterprises"&&state.workspace==="registries")?"page":undefined}>{label}</a>)}
        <a {...navigate("enterprises",null,"registries")} aria-current={state.tab==="enterprises"&&state.workspace==="registries"?"page":undefined}>Registries</a>
        <a href="https://government.lavenvale.com/">Government ↗</a>
      </nav>
    </header>
    <main id="main-content" tabIndex={-1}>
    {(state.tab==="sources")&&<div className="static-share">
      <PlotIcon name="share" label="Share" onClick={share}/>
      {shareStatus&&<span role="status" className="share-status">{shareStatus}</span>}
    </div>}
    {needsArchive&&!archive&&(error?
      <section className="library" role="alert"><h1>The archive could not load</h1><p>Reload to try again, or browse the source studies.</p><Link url={repo+"/tree/"+(archive?.revision??"HEAD")+"/studies/enterprises"}>Browse source studies</Link></section>:
      <p className="loading" role="status">Loading the archive…</p>)}
    {state.tab==="enterprises"&&state.workspace==="registries"&&<section className="library">
      <p className="eyebrow">Enterprise evidence · United States</p><h1>State business registries</h1>
      <p>Explore the coverage and source records for state business registries. A filing is not necessarily a current company or proof of ownership.</p>
      <PlotIcon name="share" label="Share" onClick={share}/>
      {shareStatus&&<span role="status" className="share-status">{shareStatus}</span>}
      <RegistryEvidence route={state} setRoute={set}/>
    </section>}
    {archive&&net&&<div className="main-layout">
      <section className="hero"><p className="eyebrow">Economic history · United States</p><h1>Enterprise lineages</h1><p>Follow documented companies, mergers and reorganizations alongside the much broader dated market and filing records.</p></section>
      <section className="timeline" aria-label="Historical timeline">
        <div className="timeline-head"><div><p className="eyebrow">Research timeline</p><label htmlFor="date"><time dateTime={state.day}>{formatDay(state.day)}</time></label></div>
          <div className="controls">
            <div className="cadence" aria-label="Playback cadence">{[["month","Monthly"],["year","Yearly"]].map(([id,l])=><button key={id} className={state.cadence===id?"current":""} aria-pressed={state.cadence===id} onClick={()=>set({cadence:id})}>{l}</button>)}</div>
            <PlotIcon className="action" name={playing?"pause":"play"} label={playing?"Pause":"Play"} onClick={()=>{if(!playing&&state.day===archive.cutoff)set({day:archive.start});setPlaying(!playing);}}/>
            <PlaybackSpeed speed={speed} onSpeed={n=>set({speed:String(n)})}/>
            <label><input type="checkbox" checked={followPlayback} onChange={e=>set({fit:e.target.checked?"":"off"})}/> Auto-fit during playback</label>
            <PlotIcon name="latest" label="Latest" onClick={()=>jump(archive.cutoff)}/>
            <PlotIcon name="share" label="Share" onClick={share}/>
            {shareStatus&&<span role="status" className="share-status">{shareStatus}</span>}
          </div>
        </div>
        <div className="date-line"><input aria-label="Timeline position" type="range" min={0} max={(utc(archive.cutoff)-utc(archive.start))/DAY} value={(utc(state.day)-utc(archive.start))/DAY}
          onChange={e=>{setPlaying(false);set({day:iso(utc(archive.start)+Number(e.target.value)*DAY)},true);}}/><input type="date" id="date" min={archive.start} max={archive.cutoff} value={state.day} onChange={e=>e.target.value&&jump(e.target.value)}/></div>
        <div className="date-labels" aria-hidden="true">{[[archive.start,"1776"],["1800-01-01","1800"],["1850-01-01","1850"],["1900-01-01","1900"],["1950-01-01","1950"],["2000-01-01","2000"],[archive.cutoff,archive.cutoff.slice(0,4)]].map(([position,text])=>
          <span key={position} style={{left:100*(utc(position)-utc(archive.start))/(utc(archive.cutoff)-utc(archive.start))+"%"}}>{text}</span>)}</div>
      </section>
      <div className="explorer explorer-trays" data-left-collapsed={leftCollapsed} data-right-collapsed={rightCollapsed}
        style={{"--left-tray-width":`${leftCollapsed?0:leftWidth}px`,"--right-tray-width":`${rightCollapsed?0:rightWidth}px`,
          "--left-tray-height":`${leftHeight}px`,"--right-tray-height":`${rightHeight}px`}}>
        <aside id="enterprise-directory" className="directory" aria-label="Enterprise directory">
          <p className="eyebrow">Directory</p><h2>Enterprises</h2>
          <label htmlFor="search" className="visually-hidden">Search enterprises</label>
          <input id="search" type="search" placeholder="Search name or state" value={state.query} onChange={e=>set({query:e.target.value},true)}/>
          <div className="directory-scope"><span>{normal.format(view.nodes.length)} of {normal.format(view.population)} named</span><button className="text-button" disabled={!state.selected} onClick={()=>set({scope:state.scope==="all"?"connected":"all"})}>{state.scope==="all"?"Show neighbors":"Show all"}</button></div>
          <ul>{view.nodes.map(n=><li key={n.id}><button aria-pressed={state.selected===n.id} onClick={()=>select(n.id)}>{n.name}{n.state&&<span>{n.state}</span>}</button></li>)}</ul>
          {view.nodes.length===0&&<p className="hint">No named entities match this date and filter.</p>}
        </aside>
        <TrayDivider side="left" pane={{id:"enterprise-directory",label:"Directory"}} size={compactTrays?leftHeight:leftWidth} compact={compactTrays} collapsed={leftCollapsed}
          onOpen={()=>setLeftCollapsed(false)} onToggle={()=>setLeftCollapsed(value=>!value)} onResize={compactTrays?setLeftHeight:setLeftWidth}/>
        <section className="figure-panel" aria-labelledby="figure-heading">
          <div className="figure-heading"><div><p className="eyebrow">History graph</p><h2 id="figure-heading">Recorded relationships</h2></div>
            <div className="graph-options" role="group" aria-label="Plot configuration">
              <ConcentrationControls fit={fitSettings} sectorMode={sectorMode} onViewOptions={set}>
              <label><input type="checkbox" checked={showNames} onChange={e=>set({names:e.target.checked?"":"off"})}/> Names</label>
              <label className="ring-scale-select">Radius scale
                <select value={ringScale} onChange={e=>set({rings:e.target.value})}>
                  {RADIUS_SCALES.map(option=><option key={option.id} value={option.id}>{option.label}</option>)}
                </select>
              </label>
              <label>Layout
                <select aria-label="Layout" value={sectorMode?"sectors":"relationships"} onChange={e=>set({layout:e.target.value==="sectors"?"sectors":""})}>
                  <option value="relationships">Relationships</option><option value="sectors">Sector bearings</option>
                </select>
              </label>
              {sectorMode&&<label><input type="checkbox" checked={state.mixGlyph==="on"}
                onChange={e=>set({mixGlyph:e.target.checked?"on":""})}/> Revenue mix</label>}
              </ConcentrationControls>
            </div></div>
          {sectorMode&&<section className="sector-layout-summary" aria-label="Sector placement coverage">
            {bearings===undefined?<p role="status">Loading sector evidence…</p>:bearings===null?<p>Sector evidence could not load. The Relationships layout is still available.</p>:<>
              <p className="hint">{sectorView.nodes.length} of {view.nodes.length} named companies placed · {sectorView.mixed} mixed · {sectorView.unknown} unplaced.
                Angles use the fixed <Link url={bearings.source.url}>2025 BEA buyer profiles</Link>. Higher reported annual USD revenue is closer to the center.</p>
              <p className="hint">Unplaced companies remain in the directory. Fits here use only the evidence-backed sector positions.
                {state.mixGlyph==="on"&&" Spokes show disclosed revenue share, not market share."}</p>
            </>}
          </section>}
          <div className="figure-body"><Suspense fallback={<p className="loading" role="status">Loading the plot…</p>}><Network key={resetVersion} data={archive} view={sectorView??view} sectorMode={sectorMode} bearingSectors={bearings?.sectors} bearingVersion={bearings?.version} externalFit={fitSettings} day={state.day} selected={state.selected} onInspect={inspectNode} onRelation={inspectRelation} onClear={()=>set({selected:"",relation:"",detail:""})} relation={state.relation} showNames={showNames} onPlotScale={setRingPixelsPerUnit} ringScale={ringScale} follow={playing&&followPlayback} viewOptions={state} onViewOptions={set}/></Suspense>
            <Populations population={population} day={state.day} coverage={archive.coverage}/></div>
          <RingGuide scale={archive.scale} pixelsPerUnit={ringPixelsPerUnit} mode={ringScale}/>
          <p className="hint figure-note">Named nodes and source populations answer different questions.</p>
        </section>
        <TrayDivider side="right" pane={{id:"enterprise-evidence",label:"Evidence"}} size={compactTrays?rightHeight:rightWidth} compact={compactTrays} collapsed={rightCollapsed}
          onOpen={()=>setRightCollapsed(false)} onToggle={()=>setRightCollapsed(value=>!value)} onResize={compactTrays?setRightHeight:setRightWidth}/>
        <Details detailsRef={detailsRef} relation={state.relation} setRelation={selectRelation} entity={entity} archive={archive} day={state.day} setEntity={select} tab={["connections","financials"].includes(state.detail)?state.detail:"timeline"} setTab={detail=>set({detail})}/>
      </div>
      <LineageDirectory state={state} setRoute={set}/>
    </div>}
    {state.tab==="studies"&&<Library resetVersion={resetVersion} state={state} set={set} share={share} shareStatus={shareStatus}/>}
    {archive&&state.tab==="sources"&&<Provenance archive={archive}/>}
    </main>
    <footer className="lavenvale-footer"><div className="lavenvale-footer__inner">
      <div><a className="lavenvale-footer__brand" href="https://lavenvale.com/" aria-label="Lavenvale home"><img src={import.meta.env.BASE_URL+"lavenvale-organization-mark.png"} alt="" width="44" height="44" loading="lazy" decoding="async" />Lavenvale</a><p className="lavenvale-footer__tagline">Independent research and analysis</p></div>
      <div className="lavenvale-footer__properties" role="navigation" aria-label="Lavenvale sites"><strong>Explore Lavenvale</strong><div role="list"><span role="listitem"><a href="https://government.lavenvale.com/">Government</a></span><span role="listitem"><a href="https://enterprise.lavenvale.com/" aria-current="page">Enterprise</a></span><span role="listitem"><a href="https://kinship.lavenvale.com/">Kinship</a></span></div></div>
      <div className="lavenvale-footer__meta"><span>Enterprise · A public-record research atlas</span>{archive&&<Link url={repo+"/tree/"+archive.revision}>{archive.preview?"Working preview · based on ":"Source revision "}{archive.revision.slice(0,7)}</Link>}<a className="github-footer" href={repo} aria-label="Enterprise on GitHub" target="_blank" rel="noopener noreferrer"><svg aria-hidden="true" viewBox="0 0 98 96" width="23" height="23" fill="currentColor"><path d="M41.4395 69.3848C28.8066 67.8535 19.9062 58.7617 19.9062 46.9902C19.9062 42.2051 21.6289 37.0371 24.5 33.5918C23.2559 30.4336 23.4473 23.7344 24.8828 20.959C28.7109 20.4805 33.8789 22.4902 36.9414 25.2656C40.5781 24.1172 44.4062 23.543 49.0957 23.543C53.7852 23.543 57.6133 24.1172 61.0586 25.1699C64.0254 22.4902 69.2891 20.4805 73.1172 20.959C74.457 23.543 74.6484 30.2422 73.4043 33.4961C76.4668 37.1328 78.0937 42.0137 78.0937 46.9902C78.0937 58.7617 69.1934 67.6621 56.3691 69.2891C59.623 71.3945 61.8242 75.9883 61.8242 81.252L61.8242 91.2051C61.8242 94.0762 64.2168 95.7031 67.0879 94.5547C84.4102 87.9512 98 70.6289 98 49.1914C98 22.1074 75.9883 6.69539e-07 48.9043 4.309e-07C21.8203 1.92261e-07 -1.9479e-07 22.1074 -4.3343e-07 49.1914C-6.20631e-07 70.4375 13.4941 88.0469 31.6777 94.6504C34.2617 95.6074 36.75 93.8848 36.75 91.3008L36.75 83.6445C35.4102 84.2188 33.6875 84.6016 32.1562 84.6016C25.8398 84.6016 22.1074 81.1563 19.4277 74.7441C18.375 72.1602 17.2266 70.6289 15.0254 70.3418C13.877 70.2461 13.4941 69.7676 13.4941 69.1934C13.4941 68.0449 15.4082 67.1836 17.3223 67.1836C20.0977 67.1836 22.4902 68.9063 24.9785 72.4473C26.8926 75.2227 28.9023 76.4668 31.2949 76.4668C33.6875 76.4668 35.2187 75.6055 37.4199 73.4043C39.0469 71.7773 40.291 70.3418 41.4395 69.3848Z"/></svg></a></div>
    </div></footer>
  </>;
}
