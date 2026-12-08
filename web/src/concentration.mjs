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

export function gaussianShapes(fit,offsetDegrees=0,contours=false,sigmaLimit=DEFAULT_SIGMA_LIMIT){
  if(!fit)return [];
  const angle=fit.angle+offsetDegrees*Math.PI/180;
  const cos=Math.cos(angle),sin=Math.sin(angle),shapes=[];
  function ellipse(r){
    const path=[];
    for(let i=0;i<64;i++){
      const phase=2*Math.PI*i/64,u=r*fit.major*Math.cos(phase),v=r*fit.minor*Math.sin(phase);
      path.push((i?"L ":"M ")+(fit.x+u*cos-v*sin).toFixed(5)+","+(fit.y+u*sin+v*cos).toFixed(5));
    }
    return path.join(" ")+" Z";
  }
  // Contour fills approximate exp(-r²/2) opacity without a WebGL layer.
  const limit=displaySigmaLimit(sigmaLimit);
  let previous=0;
  for(let band=CONCENTRATION_STEPS;band>=1;band--){
    const r=band*limit/CONCENTRATION_STEPS;
    const opacity=.14*Math.exp(-r*r/2);
    shapes.push({type:"path",name:"Company concentration",path:ellipse(r),xref:"x",yref:"y",
      line:{width:0},layer:"below",fillcolor:"rgb(89,112,135)",opacity:(opacity-previous)/(1-previous)});
    previous=opacity;
  }
  if(contours)for(let sigma=1;sigma<=limit;sigma++){
    shapes.push({type:"path",name:`${sigma}σ concentration contour`,path:ellipse(sigma),xref:"x",yref:"y",
      line:{color:"rgba(70,89,110,.43)",width:1,dash:sigma===1?"solid":"dot"},layer:"below",fillcolor:"rgba(0,0,0,0)"});
  }
  return shapes;
}
