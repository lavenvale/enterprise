import React from "react";
import "./plot-controls.css";

const paths={
  play:"M8 5l12 7-12 7z",
  pause:"M9 5v14m6-14v14",
  back:"M14 5l-7 7 7 7",
  forward:"M10 5l7 7-7 7",
  latest:"M5 5l8 7-8 7m13-14v14",
  fit:"M8 4H4v4m12-4h4v4M4 16v4h4m12-4v4h-4",
  share:"M12 15V3m-4 4 4-4 4 4M8 10H5v11h14V10h-3",
};
export default function PlotIcon({name,label,onClick,disabled,className=""}){
  return <button type="button" className={"plot-icon "+className} aria-label={label} title={label} onClick={onClick} disabled={disabled}>
    <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} fill={name==="play"?"currentColor":"none"}/>
    </svg>
  </button>;
}
