import React,{useEffect,useState} from "react";
import "./registry-evidence.css";
import PlotIcon from "./PlotIcon.jsx";

const root=import.meta.env.BASE_URL+"data/registry/";
const number=new Intl.NumberFormat("en-US");
const cache=new Map();
function useRegistry(file){
  const [state,setState]=useState({});
  useEffect(()=>{
    if(!file)return;
    let active=true;
    if(!cache.has(file)){
      const p=fetch(root+file).then(r=>{if(!r.ok)throw new Error("Registry file unavailable");return r.json();});
      cache.set(file,p);
      p.catch(()=>cache.delete(file));
    }
    cache.get(file).then(value=>active&&setState({file,value}),()=>active&&setState({file,error:true}));
    return()=>{active=false;};
  },[file]);
  return state.file===file?state:{};
}
function SourceAccess({sources}){
  return <details><summary>Official access routes ({sources.length})</summary>
    <ul>{sources.map((source,i)=><li key={source.link+i}>
      <a href={source.link} target="_blank" rel="noreferrer">{source.title}</a> · {source.access.replaceAll("_"," ")}
    </li>)}</ul>
  </details>;
}
function Ownership(){
  const {value:data,error}=useRegistry("ownership.json");
  if(error)return <p role="status">Reviewed ownership evidence is temporarily unavailable.</p>;
  if(!data)return <p role="status">Loading reviewed claims…</p>;
  return <div className="registry-table"><table aria-label="Reviewed dated corporate ownership">
    <thead><tr>{["Holder","Entity","Relationship","Observed date","Evidence"].map(text=><th key={text} scope="col">{text}</th>)}</tr></thead>
    <tbody>{data.claims.map(([owner,entity,kind,day,pct,source,locator],i)=><tr key={i}>
      <td>{data.entities[owner]}</td><td>{data.entities[entity]}</td><td>{kind.replaceAll("_"," ")}{pct==null?"":" · "+pct+"%"}</td>
      <td><time dateTime={day}>{day}</time></td><td><a href={data.sources[source]} target="_blank" rel="noreferrer">{locator}</a></td>
    </tr>)}</tbody>
  </table></div>;
}

export function RegistryEvidence({route,setRoute}){
  const {value:index,error}=useRegistry("index.json");
  const current=index?.states.find(s=>s.state===route.state)
    ??index?.states.find(s=>s.state==="OH")??index?.states[0];
  const state=current?.state;
  const options=current?.sources.filter(s=>index.pages[state+":"+s.key]?.length)??[];
  const report=options.some(s=>s.key===route.report)?route.report:options[0]?.key;
  const paths=report?index.pages[state+":"+report]:[];
  const rawPage=/^[1-9]\d{0,7}$/.test(route.page??"")?Number(route.page)-1:0;
  const page=Math.min(rawPage,Math.max(0,paths.length-1));
  const withOwnership=route.ownership==="show";
  const {value:rows,error:pageError}=useRegistry(paths[page]);
  return <section className="registry-evidence" aria-labelledby="registry-evidence-title">
    <p className="eyebrow">State filing sources</p>
    <h2 id="registry-evidence-title">Registry evidence</h2>
    <p>Browse official filing observations and see where state data has not been incorporated.</p>
    {error?<p role="status">The registry index is temporarily unavailable.</p>:!index?<p role="status">Loading registry coverage…</p>:!current?<p role="status">No registry coverage has been published.</p>:<>
      <p><strong>{number.format(index.observed_count)} imported records</strong> across {index.states.filter(item=>item.count).length} states.
        {" "}{number.format(index.browsable_count)} filed observations are browsable here. {index.limitation}</p>
      {index.completeness&&<p>
        <strong>Completeness audit:</strong> {number.format(index.completeness.source_registry_rows_read)} registry rows
        and {number.format(index.completeness.graph_nodes)} named graph nodes scanned on {index.completeness.as_of}.
        {" "}{index.completeness.complete?"All reviewed gates passed.":"Research coverage remains incomplete."}
      </p>}
      <label>State{" "}
        <select aria-label="Registry state" value={state} onChange={e=>setRoute({state:e.target.value,report:"",page:""})}>
          {index.states.map(item=><option key={item.state} value={item.state}>{item.name}</option>)}
        </select>
      </label>
      <div className="registry-source-block">
        <h3>{current.name}</h3>
        <a href={current.directory} target="_blank" rel="noreferrer">Official registry or data source</a>
        {current.sources.length?<ul>{current.sources.map(item=><li key={item.key}>
          <a href={item.citation} target="_blank" rel="noreferrer">{item.key.replaceAll("-"," ")}</a>
          {" · "}{number.format(item.rows)} records · {item.status}
          {item.evidence&&<>{" · "}<a href={item.evidence} target="_blank" rel="noreferrer">Capture evidence</a></>}
        </li>)}</ul>:<p>No records from this state are included in this release.</p>}
        {current.catalog.length>0&&<SourceAccess sources={current.catalog}/>}
      </div>
      {options.length?<div className="registry-source-block">
        <label>Filing report{" "}
          <select aria-label="Filing report" value={report} onChange={e=>setRoute({state,report:e.target.value,page:""})}>
            {options.map(item=><option key={item.key} value={item.key}>{item.key.replaceAll("-"," ")}</option>)}
          </select>
        </label>
        <div className="registry-pagination">
          <PlotIcon name="back" label="Previous filing page" disabled={page===0} onClick={()=>setRoute({state,report,page:String(page)})}/>
          <output>Page {page+1} of {paths.length}</output>
          <PlotIcon name="forward" label="Next filing page" disabled={page+1>=paths.length} onClick={()=>setRoute({state,report,page:String(page+2)})}/>
        </div>
        {pageError?<p role="status">This filing page is temporarily unavailable.</p>:!rows?<p role="status">Loading filing observations…</p>:
          <div className="registry-table"><table aria-label="State filing observations">
            <thead><tr>{["Company","Charter","Document","Reported effective date","Filing type","Other reported charter"].map(text=><th key={text} scope="col">{text}</th>)}</tr></thead>
            <tbody>{rows.map(row=><tr key={row.record}>
              <td>{row.name??"Not reported"}</td><td>{row.charter}</td><td>{row.filing??"Not reported"}</td>
              <td>{row.date?<time dateTime={row.date}>{row.date}</time>:"Not reported"}</td>
              <td>{row.type??"Not reported"}</td><td>{row.other_charter??"Not reported"}</td>
            </tr>)}</tbody>
          </table></div>}
        <p className="hint">Another charter is a filing lead, not proof of ownership or continuing control.</p>
      </div>:<p className="hint">Source coverage is listed above; row-level browsing is not included for this state yet.</p>}
      <button type="button" aria-expanded={withOwnership} onClick={()=>setRoute({ownership:withOwnership?"":"show"})}>Reviewed ownership claims ({index.claims})</button>
      {withOwnership&&<Ownership/>}
    </>}
  </section>;
}
