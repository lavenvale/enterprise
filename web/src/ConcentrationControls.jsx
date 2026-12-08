import React,{useId} from "react";
import {formatDay} from "./model.mjs";
import {CONCENTRATION_METRICS,DEFAULT_SIGMA_LIMIT,MAX_SIGMA_LIMIT} from "./concentration.mjs";

export default function ConcentrationControls({fit,sectorMode=false,onViewOptions,children}){
  const {concentrationVisible,rotation,concentrationMetric,reconstructed,contours,sigmaLimit,cadence,snapshot,concentration}=fit;
  const fitAvailability=useId();
  const setConcentrationVisible=checked=>onViewOptions?.({shading:checked?"":"off"});
  const setRotation=value=>onViewOptions?.({rotation:value?String(value):""},true);
  const setConcentrationMetric=metric=>onViewOptions?.({metric});
  return (
    <section className="concentration-settings" aria-label={children?undefined:"Gaussian fit configuration"}>
      <div className="concentration-primary">
        {children}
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
  );
}
