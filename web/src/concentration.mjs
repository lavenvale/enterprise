// The graph's x/y values are layout coordinates, not geography.
export const CONCENTRATION_STEPS=16;

export function fitConcentration(points){
  const usable=points.filter(({x,y,weight})=>Number.isFinite(x)&&Number.isFinite(y)&&Number.isFinite(weight)&&weight>0);
  if(usable.length<3)return null;
  const scale=usable.reduce((m,p)=>Math.max(m,p.weight),0);
  const mass=usable.reduce((sum,p)=>sum+p.weight/scale,0);
  const mean=key=>usable.reduce((sum,p)=>sum+p[key]*(p.weight/scale)/mass,0);
  const x=mean("x"),y=mean("y");
  let xx=0,xy=0,yy=0;
  for(const p of usable){
    const w=(p.weight/scale)/mass,dx=p.x-x,dy=p.y-y;
    xx+=w*dx*dx; xy+=w*dx*dy; yy+=w*dy*dy;
  }
  const spread=Math.hypot(xx-yy,2*xy);
  const high=(xx+yy+spread)/2,low=(xx+yy-spread)/2;
  if(!Number.isFinite(high)||low<=0||low<high*1e-8)return null;
  return {x,y,major:Math.sqrt(high),minor:Math.sqrt(low),angle:Math.atan2(2*xy,xx-yy)/2,count:usable.length};
}

export const CONCENTRATION_METRICS={revenue:"Revenue",profit:"Profit",marketCap:"Market cap",pe:"P/E"};

export function concentrationAt(series,day){
  if(!day||!series?.length)return null;
  let first=0,last=series.length;
  while(first<last){
    const mid=(first+last)>>>1;
    if(series[mid].day<=day)first=mid+1;
    else last=mid;
  }
  return series[first-1]??null;
}

export const DEFAULT_SIGMA_LIMIT=3;
export const MAX_SIGMA_LIMIT=4;
export function displaySigmaLimit(value){
  return /^[1-4]$/.test(String(value))?Number(value):DEFAULT_SIGMA_LIMIT;
}

function overlayGeometry(fit,offsetDegrees,sigmaLimit){
  const angle=fit.angle+offsetDegrees*Math.PI/180;
  const cos=Math.cos(angle),sin=Math.sin(angle),limit=displaySigmaLimit(sigmaLimit);
  return {cos,sin,limit,point:(u,v)=>[fit.x+u*cos-v*sin,fit.y+u*sin+v*cos]};
}

export function gaussianBounds(fit,offsetDegrees=0,sigmaLimit=DEFAULT_SIGMA_LIMIT){
  if(!fit)return null;
  const {cos,sin,limit}=overlayGeometry(fit,offsetDegrees,sigmaLimit);
  const rx=Math.max(limit*Math.hypot(fit.major*cos,fit.minor*sin),
    (limit+.26)*Math.abs(fit.major*cos),(limit+.26)*Math.abs(fit.minor*sin));
  const ry=Math.max(limit*Math.hypot(fit.major*sin,fit.minor*cos),
    (limit+.26)*Math.abs(fit.major*sin),(limit+.26)*Math.abs(fit.minor*cos));
  return {x0:fit.x-rx,x1:fit.x+rx,y0:fit.y-ry,y1:fit.y+ry};
}

export function gaussianShapes(fit,offsetDegrees=0,contours=true,sigmaLimit=DEFAULT_SIGMA_LIMIT,obstacles=[]){
  if(!fit)return [];
  const {limit,point}=overlayGeometry(fit,offsetDegrees,sigmaLimit),shapes=[];
  function ellipse(r){
    const path=[];
    for(let i=0;i<64;i++){
      const phase=2*Math.PI*i/64,u=r*fit.major*Math.cos(phase),v=r*fit.minor*Math.sin(phase);
      path.push((i?"L ":"M ")+point(u,v).map(n=>n.toFixed(5)).join(","));
    }
    return path.join(" ")+" Z";
  }
  // Contour fills approximate exp(-r²/2) opacity without a WebGL layer.
  let previous=0;
  for(let band=CONCENTRATION_STEPS;band>=1;band--){
    const r=band*limit/CONCENTRATION_STEPS;
    const opacity=.028+.11*Math.exp(-r*r/2);
    shapes.push({type:"path",name:"Company concentration",path:ellipse(r),xref:"x",yref:"y",
      line:{width:0},layer:"below",fillcolor:"rgb(89,112,135)",opacity:(opacity-previous)/(1-previous)});
    previous=opacity;
  }
  const outline=(name,sigma,line)=>({type:"path",name,path:ellipse(sigma),xref:"x",yref:"y",
    line,layer:"below",fillcolor:"rgba(0,0,0,0)"});
  if(contours)for(let half=1;half<2*limit;half++){
    shapes.push(outline(`${half/2}σ concentration contour`,half/2,
      {color:"rgba(78,83,88,.38)",width:1,dash:half%2?"dash":"solid"}));
  }
  shapes.push(outline("Concentration cutoff",limit,{color:"rgba(78,83,88,.57)",width:1.2,dash:"solid"}));

  const line=(name,[x0,y0],[x1,y1],color,width)=>({type:"line",name,x0,y0,x1,y1,xref:"x",yref:"y",
    line:{color,width},layer:"below"});
  const clear=([x0,y0],[x1,y1])=>{
    const dx=x1-x0,dy=y1-y0;
    return !obstacles.some(({x,y})=>{
      const t=Math.max(0,Math.min(1,((x-x0)*dx+(y-y0)*dy)/(dx*dx+dy*dy)));
      return Math.hypot(x-x0-t*dx,y-y0-t*dy)<.24;
    });
  };
  // Equal-length center arms show orientation only, not the standard deviations.
  const arm=Math.min(.32,fit.minor*.35);
  const center=[[point(-arm,0),point(arm,0)],[point(0,-arm),point(0,arm)]];
  for(const [from,to] of center)shapes.push(line("Fitted mean outline",from,to,"rgba(255,255,255,.9)",3.3));
  for(const [from,to] of center)shapes.push(line("Fitted mean",from,to,"rgba(75,81,86,.65)",1.25));
  for(const [axis,scale] of [["Major",fit.major],["Minor",fit.minor]]){
    for(const sign of [-1,1]){
      const endpoint=r=>axis==="Major"?point(sign*scale*r,0):point(0,sign*scale*r);
      const from=endpoint(limit+.07),to=endpoint(limit+.26);
      if(clear(from,to))shapes.push(line(`${axis} concentration axis`,from,to,"rgba(75,81,86,.58)",1.25));
    }
  }
  return shapes;
}

// Resolve the same precomputed fit for both the settings and the plot renderer.
export function concentrationView({data,day,viewOptions={},sectorMode=false,bearingVersion}) {
  const concentrationVisible=viewOptions.shading!=="off";
  const rotation=Math.max(-90,Math.min(90,Number(viewOptions.rotation)||0));
  const concentrationMetric=Object.hasOwn(CONCENTRATION_METRICS,viewOptions.metric)?viewOptions.metric:"revenue";
  const reconstructed=viewOptions.fitEvidence==="reconstructed";
  const contours=viewOptions.sigma!=="off";
  const sigmaLimit=displaySigmaLimit(viewOptions.sigmaLimit);
  const cadence=viewOptions.cadence==="year"?"year":"month";
  const sectorFit=data.concentration?.sectorLayout;
  const archiveFit=sectorMode
    ? (bearingVersion&&sectorFit?.bearingVersion===bearingVersion?sectorFit:null)
    : data.concentration;
  const calendar=archiveFit?.[reconstructed?"estimatedCalendar":"calendar"]?.[cadence]?.[concentrationMetric];
  const eventFit=concentrationAt(archiveFit?.metrics?.[concentrationMetric],day);
  const periodFit=concentrationAt(calendar,day);
  const snapshot=reconstructed?periodFit:periodFit?.day===day?periodFit:eventFit;
  const concentration=snapshot?.fit;
  return {concentrationVisible,rotation,concentrationMetric,reconstructed,contours,
    sigmaLimit,cadence,snapshot,concentration};
}
