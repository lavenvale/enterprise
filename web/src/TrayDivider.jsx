import React,{useEffect,useRef} from "react";

export const trayMinimum=162;
export const trayMaximum=324;
export const trayWidth=value=>Math.min(trayMaximum,Math.max(trayMinimum,Math.round(value)));

export default function TrayDivider({side,pane,width,collapsed,onOpen,onToggle,onResize}){
  const active=useRef(null),hover=useRef(null);
  const stopHover=()=>clearTimeout(hover.current);
  useEffect(()=>stopHover,[]);
  const direction=side==="left"?1:-1;
  return <div className={`tray-divider tray-divider--${side}`} role="separator" tabIndex={0}
    aria-label={`${pane.label} divider`} aria-controls={pane.id} aria-orientation="vertical"
    aria-valuemin={0} aria-valuemax={trayMaximum} aria-valuenow={collapsed?0:width}
    aria-valuetext={collapsed?"Collapsed":`${width} pixels; Enter to collapse`}
    title={collapsed?`Open ${pane.label.toLowerCase()}`:`Resize or collapse ${pane.label.toLowerCase()}`}
    onPointerEnter={event=>{
      if(collapsed&&event.pointerType==="mouse"&&!event.buttons)hover.current=setTimeout(onOpen,250);
    }}
    onPointerLeave={stopHover}
    onPointerDown={event=>{
      if(!event.isPrimary||event.button!==0)return;
      stopHover();
      active.current={x:event.clientX,width,collapsed,id:event.pointerId,moved:false};
      event.currentTarget.setPointerCapture(event.pointerId);
    }}
    onPointerMove={event=>{
      const drag=active.current;
      if(!drag||drag.id!==event.pointerId)return;
      const dx=event.clientX-drag.x;
      if(Math.abs(dx)>4)drag.moved=true;
      if(drag.moved&&!drag.collapsed)onResize(trayWidth(drag.width+dx*direction));
    }}
    onPointerCancel={()=>{active.current=null;}}
    onLostPointerCapture={()=>{active.current=null;}}
    onPointerUp={event=>{
      const drag=active.current;
      if(!drag||drag.id!==event.pointerId)return;
      active.current=null;
      if(!drag.moved)onToggle();
    }}
    onClick={event=>{if(event.detail===0)onToggle();}}
    onKeyDown={event=>{
      const key=event.key;
      if(!["Enter"," ","Escape","ArrowLeft","ArrowRight","Home","End"].includes(key))return;
      event.preventDefault();
      event.stopPropagation();
      if(key==="Enter"||key===" "){onToggle();return;}
      if(key==="Escape"){if(!collapsed)onToggle();return;}
      onOpen();
      const next=key==="Home"?trayMinimum:key==="End"?trayMaximum:
        trayWidth(width+(key==="ArrowRight"?1:-1)*direction*(event.shiftKey?32:8));
      onResize(next);
    }}><span aria-hidden="true"/></div>;
}
