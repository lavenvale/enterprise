// Layout labels in screen pixels around the real node, not at saved graph coordinates.
export function distinctNodeNames(nodes){
  const keyOf=node=>node.name.normalize("NFKC").trim().replace(/\s+/g," ").toLowerCase();
  const groups=Map.groupBy([...new Map(nodes.map(node=>[node.id,node])).values()],keyOf);
  return new Map([...groups.values()].flatMap(group=>group.map(node=>{
    if(group.length===1)return [node.id,node.name];
    const stateIsDistinct=node.state&&group.filter(peer=>peer.state===node.state).length===1;
    return [node.id,node.name+" · "+(stateIsDistinct?node.state:node.id)];
  })));
}

const overlaps=(a,b,gapX=0,gapY=0)=>
  a.left<b.right+gapX&&a.right>b.left-gapX&&a.top<b.bottom+gapY&&a.bottom>b.top-gapY;

function addLeader(label,cx,cy,box,marker){
  const matrix=label.getScreenCTM()?.inverse();
  if(!matrix)return;
  const endX=Math.max(box.left,Math.min(box.right,cx)),endY=Math.max(box.top,Math.min(box.bottom,cy));
  const d=Math.hypot(endX-cx,endY-cy);
  const a=new DOMPoint(cx+(endX-cx)*marker/d,cy+(endY-cy)*marker/d).matrixTransform(matrix);
  const b=new DOMPoint(endX,endY).matrixTransform(matrix);
  const line=document.createElementNS("http://www.w3.org/2000/svg","line");
  for(const [attr,value] of Object.entries({x1:a.x,y1:a.y,x2:b.x,y2:b.y,
    stroke:"currentColor","stroke-width":1,"pointer-events":"none","aria-hidden":"true"}))line.setAttribute(attr,value);
  line.classList.add("network-label-leader");
  label.before(line);
  return line;
}

export function positionNetworkLabels(plot,hoveredId){
  const trace=plot.data?.find(t=>t.meta?.kind==="network-labels");
  const layout=plot._fullLayout;
  if(!trace||!layout?.xaxis||!layout?.yaxis)return;
  const {xaxis,yaxis}=layout,bounds=plot.getBoundingClientRect();
  const area={left:bounds.left+xaxis._offset,right:bounds.left+xaxis._offset+xaxis._length,
    top:bounds.top+yaxis._offset,bottom:bounds.top+yaxis._offset+yaxis._length};
  const x=v=>area.left+xaxis.d2p(v),y=v=>area.top+yaxis.d2p(v);
  const xScale=Math.abs(x(1)-x(0)),yScale=Math.abs(y(1)-y(0));
  // Screening labels against the Gaussian's filled bounding box can hide
  // every label in a dense center. Only financial circles are obstacles.
  const rings=[...plot.querySelectorAll(".shapelayer path")].filter(path=>{
    const index=path.getAttribute("data-index")??path.closest(".shape-group")?.getAttribute("data-index");
    return index!=null&&layout.shapes?.[Number(index)]?.type==="circle";
  }).map(path=>path.getBoundingClientRect()).filter(r=>r.width&&r.height);
  const occupied=trace.meta.ids.map((_,i)=>{
    const cx=x(trace.x[i]),cy=y(trace.y[i]),r=trace.meta.markerRadii[i];
    return {left:cx-r,right:cx+r,top:cy-r,bottom:cy+r};
  });
  const labels=[...plot.querySelectorAll(".scatterlayer .textpoint text")];
  const kept=[];
  plot.querySelectorAll(".network-label-leader").forEach(line=>line.remove());
  // Reset all previous screen-space translations before measuring any candidate.
  for(const text of labels){
    text.removeAttribute("dx");
    text.removeAttribute("dy");
    text.style.visibility="hidden";
    text.dataset.labelPlaced="false";
  }
  const measurements=labels.map(text=>text.getBoundingClientRect());

  labels.forEach((text,index)=>{
    const i=text.__data__?.i??index, id=trace.meta.ids[i];
    if(!id)return;
    text.dataset.entityId=id;
    const cx=x(trace.x[i]),cy=y(trace.y[i]);
    const {width:w,height:h,left,top}=measurements[index];
    if(!(w>0&&h>0&&cx>=area.left&&cx<=area.right&&cy>=area.top&&cy<=area.bottom))return;
    const radius=trace.meta.radii[i], marker=trace.meta.markerRadii[i];
    const sx=Math.max(marker,radius*xScale)+5,sy=Math.max(marker,radius*yScale)+5;
    const aligns=[.5,.2,.8];
    const candidates=[];
    // In a dense region, a selected entity can use a longer, visibly tethered callout.
    for(const extra of id===trace.meta.selected?[0,4,8,12,18,24,32,40,48,60,74,90]:[0]){
      for(const a of aligns)candidates.push([cx+sx+extra,cy-h*a,extra],[cx-sx-w-extra,cy-h*a,extra]);
      for(const a of aligns)candidates.push([cx-w*a,cy-sy-h-extra,extra],[cx-w*a,cy+sy+extra,extra]);
    }
    for(const [tx,ty,extra] of candidates){
      const box={left:tx,right:tx+w,top:ty,bottom:ty+h};
      if(box.left<area.left+2||box.right>area.right-2||box.top<area.top+2||box.bottom>area.bottom-2)continue;
      if(occupied.some(r=>overlaps(box,r,2,2))||rings.some(r=>overlaps(box,r,2,2))||kept.some(r=>overlaps(box,r,5,2)))continue;
      text.setAttribute("dx",tx-left);
      text.setAttribute("dy",ty-top);
      text.dataset.labelPlaced="true";
      const visibility=id===hoveredId&&plot.querySelector(".hoverlayer .hovertext")?"hidden":"visible";
      const leader=extra>0?addLeader(text,cx,cy,box,marker):null;
      if(leader)leader.style.visibility=visibility;
      text.style.visibility=visibility;
      kept.push(box);
      break;
    }
  });
}

export function suppressHoveredLabel(plot,hoveredId){
  for(const label of plot.querySelectorAll('[data-label-placed="true"]')){
    const visibility=label.dataset.entityId===hoveredId?"hidden":"visible";
    label.style.visibility=visibility;
    const leader=label.previousElementSibling;
    if(leader?.classList.contains("network-label-leader"))leader.style.visibility=visibility;
  }
}
