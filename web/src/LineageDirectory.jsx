import { useEffect, useMemo, useState } from "react";
import "./lineage-directory.css";

const base = import.meta.env.BASE_URL + "data/lineage/";
const formatter = new Intl.NumberFormat("en-US");
const showStatus = (value) => value.replaceAll("_", " ");
const shownUrl = (url) => typeof url === "string" && url.startsWith("https://") ? url : null;

export function LineageDirectory({state,setRoute}) {
  const open=state.workspace==="issuers",query=state.issuerQuery??"",focus=state.issuer??"",reviewed=state.reviewed==="yes";
  const setOpen=()=>setRoute({workspace:open?"network":"issuers"});
  const setQuery=issuerQuery=>setRoute({issuerQuery},true);
  const setFocus=issuer=>setRoute({issuer});
  const setReviewed=value=>setRoute({reviewed:value?"yes":""});
  const [catalog, setCatalog] = useState(null);
  const [record, setRecord] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!open || catalog) return;
    const controller = new AbortController();
    fetch(base + "directory.json", {signal:controller.signal}).then(r => {
      if (!r.ok) throw new Error("Could not load the published issuer index.");
      return r.json();
    }).then(setCatalog).catch(e => {if (e.name !== "AbortError") setError(e.message);});
    return () => controller.abort();
  }, [open, catalog]);
  const byId=useMemo(() => new Map((catalog?.entries ?? []).map(r=>[r.id,r])), [catalog]);
  useEffect(() => {
    if (!focus || !catalog) return;
    const item = byId.get(focus);
    if (!item){setRecord(null);return;}
    const controller = new AbortController();
    setRecord(null);
    setError("");
    fetch(base + item.shard + ".json", {signal:controller.signal}).then(r => {
      if (!r.ok) throw new Error("Could not load the published company evidence.");
      return r.json();
    }).then(rows => setRecord(rows[focus] ?? null)).catch(e => {if (e.name !== "AbortError") setError(e.message);});
    return () => controller.abort();
  }, [focus,catalog,byId]);
  const results=useMemo(() => {
    const words=query.trim().toLowerCase().split(/\s+/).filter(Boolean);
    return (catalog?.entries ?? []).filter(r => {
      const content=[r.name,r.cik,...r.tickers].join(" ").toLowerCase();
      return (!reviewed || r.reviewed) && words.every(w=>content.includes(w));
    });
  },[query,catalog,reviewed]);
  return <section className="lineage-index" aria-labelledby="lineage-index-title">
    <p className="eyebrow">Research frontier</p>
    <h2 id="lineage-index-title">Issuer and company histories</h2>
    <p>Open the complete starting index, including companies that have no verified relationship on the chart. Registry entries are leads, not proof of formation or continued operation.</p>
    <button type="button" className="quiet" onClick={setOpen} aria-expanded={open} aria-controls="issuer-index">{open?"Hide issuer index":"Open issuer index"}</button>
    {open&&<div id="issuer-index" className="lineage-index-body">
      {error&&<p role="status">{error}</p>}
      {!catalog&&!error&&<p role="status">Loading issuer index…</p>}
      {catalog&&<>
        <p><strong>{formatter.format(catalog.summary.validated_seed_ciks)}</strong> seed CIKs as of {catalog.summary.as_of}; <strong>{formatter.format(catalog.summary.nodes_with_documented_predecessors)}</strong> records with documented predecessor paths in this edition.</p>
        <label htmlFor="issuer-query">Search by company, ticker, or CIK</label>
        <input id="issuer-query" type="search" placeholder="For example, Valero" value={query} onChange={e=>setQuery(e.target.value)}/>
        <label className="issuer-filter"><input type="checkbox" checked={reviewed} onChange={e=>setReviewed(e.target.checked)}/> Only individually researched entities</label>
        <p className="hint" role="status">{formatter.format(results.length)} matching records. Showing up to 30.</p>
        <div className="issuer-index-grid">
          <ul aria-label="Issuer index results">{results.slice(0,30).map(r=><li key={r.id}><button type="button" className="text-button" aria-pressed={focus===r.id} onClick={()=>setFocus(r.id)}>{r.name}{r.tickers.length? <small> · {r.tickers.slice(0,3).join(", ")}</small>:null}</button></li>)}</ul>
          <div className="issuer-receipt" aria-live="polite">
            {focus&&byId.has(focus)&&!record&&!error&&<p>Loading company evidence…</p>}
            {record&&<>
              <h3>{record.name}</h3>
              {record.cik&&<p>SEC filer CIK {record.cik}</p>}
              {record.ancestors.length>0&&<div><h4>Documented backward paths</h4>
                <ul>{record.ancestors.map(([id,hops])=><li key={id}><button type="button" className="text-button" onClick={()=>setFocus(id)}>{byId.get(id)?.name??id}</button> · {hops} {hops===1?"step":"steps"}</li>)}</ul></div>}
              {record.successors.length>0&&<div><h4>Documented forward connections</h4><ul>{record.successors.map(id=><li key={id}><button type="button" className="text-button" onClick={()=>setFocus(id)}>{byId.get(id)?.name??id}</button></li>)}</ul></div>}
              <dl>{Object.entries(record.gates).map(([name,status])=><div key={name}><dt>{name==="pe"?"P/E":name}</dt><dd>{showStatus(status)}</dd></div>)}</dl>
              {[...new Set(Object.keys(record.evidence))].map(gate=><details key={gate}><summary>Evidence: {gate==="pe"?"P/E":gate}</summary>
                <ul>{record.evidence[gate].map((item,i)=><li key={item.url+i}><time>{item.date||"Date not specified"}</time> · {item.note} {shownUrl(item.url)&&<a href={item.url} target="_blank" rel="noopener noreferrer">Source</a>}</li>)}</ul>
              </details>)}
            </>}
          </div>
        </div>
        <details><summary>Sector coverage framework: all {catalog.sectors.length} official NAICS sectors</summary>
          <p>The Census taxonomy, SEC’s reported SIC classifications, and issuer coverage are separate. Listing a sector here is not proof the roster captures it.</p>
          <ul>{catalog.sectors.map(s=><li key={s.naics_2022_sector}>{s.naics_2022_sector} · {s.title}</li>)}</ul>
        </details>
      </>}
    </div>}
  </section>;
}
