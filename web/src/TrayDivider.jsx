import React,{useEffect,useRef} from "react";

export const trayMinimum=162;
export const trayMaximum=324;

const compactMinimum=104,compactMaximum=480;

export default function TrayDivider({side,pane,size,compact,collapsed,onOpen,onToggle,onResize}){
  const active=useRef(null),hover=useRef(null);
  const stopHover=()=>clearTimeout(hover.current);
  useEffect(()=>stopHover,[]);
  const direction=compact||side==="left"?1:-1;
  const minimum=compact?compactMinimum:trayMinimum;
  const maximum=compact?compactMaximum:trayMaximum;
  const clamp=value=>Math.min(maximum,Math.max(minimum,Math.round(value)));
  const position=event=>compact?event.clientY:event.clientX;
  const backward=compact?"ArrowUp":"ArrowLeft",forward=compact?"ArrowDown":"ArrowRight";
  return <div className={`tray-divider tray-divider--${side}`} role="separator" tabIndex={0}
    aria-label={`${pane.label} divider`} aria-controls={pane.id} aria-orientation={compact?"horizontal":"vertical"}
    aria-valuemin={0} aria-valuemax={maximum} aria-valuenow={collapsed?0:size}
    aria-valuetext={collapsed?"Collapsed":`${size} pixels; Enter to collapse`}
    title={collapsed?`Open ${pane.label.toLowerCase()}`:`Resize or collapse ${pane.label.toLowerCase()}`}
    onPointerEnter={event=>{
      if(collapsed&&event.pointerType==="mouse"&&!event.buttons)hover.current=setTimeout(onOpen,250);
    }}
    onPointerLeave={stopHover}
    onPointerDown={event=>{
      if(!event.isPrimary||event.button!==0)return;
      stopHover();
      active.current={start:position(event),size,collapsed,id:event.pointerId,moved:false};
      event.currentTarget.setPointerCapture(event.pointerId);
    }}
    onPointerMove={event=>{
      const drag=active.current;
      if(!drag||drag.id!==event.pointerId)return;
      const delta=position(event)-drag.start;
      if(Math.abs(delta)>4)drag.moved=true;
      if(drag.moved&&!drag.collapsed)onResize(clamp(drag.size+delta*direction));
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
      if(!["Enter"," ","Escape",backward,forward,"Home","End"].includes(key))return;
      event.preventDefault();
      event.stopPropagation();
      if(key==="Enter"||key===" "){onToggle();return;}
      if(key==="Escape"){if(!collapsed)onToggle();return;}
      onOpen();
      const next=key==="Home"?minimum:key==="End"?maximum:
        clamp(size+(key===forward?1:-1)*direction*(event.shiftKey?32:8));
      onResize(next);
    }}><span aria-hidden="true">{compact?pane.label:null}</span></div>;
}
