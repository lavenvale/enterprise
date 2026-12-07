const hues=["#315d78","#76508f","#49633f","#8b5947","#685589","#266e73","#74521f"];
const label=(v)=>String(v??"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"})[c]);
const grouped=(list,key)=>[...Map.groupBy(list,key)];
const unique=(v)=>[...new Set(v)];
const shades=["#303a49","#f3d697","#a7b5c3"];
const status=["Not yet admitted","Admitted, source data missing","Not applicable"];
const palette=["#315d78","#f7f0fa","#763541"];
const axis=(name)=>name?{title:{text:name,standoff:12}}:{};
const points=(x,y,text,name,i=0)=>({type:"scatter",mode:"markers",x,y,text:text?.map(label),name:label(name),
  marker:{color:hues[i%hues.length],size:8,line:{color:"#fff",width:.4}},
  hovertemplate:"%{text}<br>x: %{x}<br>y: %{y}<extra>%{fullData.name}</extra>"});
const bars=(x,y,name,i=0,extra={})=>({type:"bar",x,y,name:label(name),marker:{color:hues[i%hues.length]},...extra});
const MAX_CATS=26;
const frameLabels=(v)=>v.map(f=>Array.isArray(f)?f[0]:f);
export function framesOf(s){
  if(s.kind==="series"&&s.rows)return s.rows.map(r=>String(r[0]));
  if(s.kind==="flowGraph"||s.kind==="judicialGraph"||s.kind==="flows")return [];
  return s.frames?.length>1?frameLabels(s.frames):[];
}
export function optionsOf(spec,frame){
  switch(spec.kind){
    case "matrix":return spec.metrics;
    case "scatterFrame":return Object.keys(spec.y);
    case "congress":return ["House","Senate"];
    case "benchmark":return spec.metrics;
    case "partyRank":return unique(spec.rows.map(r=>r[0]));
    case "series":{
      const data=spec.frames?.[0]?.[1]??[];
      return spec.select?unique(data.map(r=>r[4])).sort():[];
    }
    case "frameBarMulti":
      return spec.select?unique((spec.frames[frame]?.[1]??[]).map(r=>r[4])).sort():[];
    default:return [];
  }
}
function matrix(spec,index,option){
  const frame=spec.frames[index], lookup=frame[2][spec.metrics.indexOf(option)===-1?0:spec.metrics.indexOf(option)];
  const values=lookup.map(r=>lookup.map(c=>r[0]===3&&c[0]===3?Math.log2(r[1]/c[1]):null));
  const mask=lookup.map(r=>lookup.map(c=>r[0]===3&&c[0]===3?null:Math.min(r[0],c[0])));
  const invalid=mask.map(r=>r.map(v=>v===null?"":status[v]));
  const common={type:"heatmap",x:spec.states,y:spec.states,xgap:.2,ygap:.2};
  return {traces:[
    {...common,z:mask,zmin:0,zmax:2,showscale:false,
      colorscale:[[0,shades[0]],[.249999,shades[0]],[.25,shades[1]],[.749999,shades[1]],[.75,shades[2]],[1,shades[2]]],
      text:invalid,hovertemplate:"%{y} ÷ %{x}<br>%{text}<extra></extra>"},
    {...common,z:values,zmin:-7,zmax:7,zmid:0,colorscale:[[0,palette[0]],[.5,palette[1]],[1,palette[2]]],
      colorbar:{title:{text:"log₂ ratio"}},hoverongaps:false,hovertemplate:"%{y} ÷ %{x}<br>log₂ ratio %{z:.3f}<extra></extra>"}],
    layout:{xaxis:{title:{text:"Column state"},tickangle:-90,nticks:26},yaxis:{title:{text:"Row state"},autorange:"reversed",nticks:26}},
    note:frame[1],details:"Dark: not admitted. Gold: missing records. Slate: chamber not applicable. All 50 states keep their original population order."};
}
function nativeSeries(s,index,disabled){
  const selected=s.rows[index], terms=s.rows.map(r=>r[0]);
  const traces=s.columns.flatMap((name,i)=>disabled.includes(i)?[]:[
    points(terms,s.rows.map(r=>r[i+1]),terms,name,i),
    {type:"scatter",mode:"markers",x:[selected[0]],y:[selected[i+1]],name:label(name),showlegend:false,
      marker:{size:14,symbol:"circle-open",color:hues[i%hues.length],line:{width:2}},hoverinfo:"skip"}
  ]);
  return {traces,layout:{xaxis:axis(s.axis==="year"?"Observed year":s.axis),yaxis:axis("Reported value"),
    shapes:[{type:"line",x0:selected[0],x1:selected[0],yref:"paper",y0:0,y1:1,line:{dash:"dot",width:1,color:"#76508f"}}]},
    exact:s.columns.map((c,i)=>[c,selected[i+1]]).filter((_,i)=>!disabled.includes(i))};
}
function estimateCorrelation(rows){
  if(rows.length<3)return null;
  const average=(v)=>v.reduce((a,b)=>a+b,0)/v.length;
  const mx=average(rows.map(r=>r[0])),my=average(rows.map(r=>r[1]));
  let x2=0,y2=0,xy=0;
  for(const [x,y] of rows){x2+=(x-mx)**2;y2+=(y-my)**2;xy+=(x-mx)*(y-my);}
  return x2&&y2?xy/Math.sqrt(x2*y2):null;
}
function scatterFrame(s,frame,option){
  const metric=Math.max(0,Object.keys(s.y).indexOf(option)),frames=s.frames;
  const current=frames[frame][1].map(r=>[r[0],r[1][metric],r[2]]).filter(r=>r[1]!==null&&r[1]>0);
  const all=frames.flatMap(([,rows])=>rows.map(r=>[r[0],r[1][metric]]).filter(r=>r[1]!==null&&r[1]>0));
  const trails=[]; 
  if(s.trail){
    const append=(a,b)=>{trails.push([a[0],a[1][metric]],[b[0],b[1][metric]],[null,null]);};
    for(let i=s.quarterly?frame:1;i<=frame;i++){
      if(i<1)continue;
      if(!s.quarterly&&Number(frames[i][0])-Number(frames[i-1][0])!==(s.step??1))continue;
      const prior=new Map(frames[i-1][1].map(r=>[r[2],r]));
      for(const b of frames[i][1]){const a=prior.get(b[2]); if(a&&a[1][metric]>0&&b[1][metric]>0)append(a,b);}
    }
  }
  const correlation=estimateCorrelation(current);
  const upper=Math.max(...all.map(r=>r[0]));
  const ylog=all.length?[Math.log10(Math.min(...all.map(r=>r[1]))/1.25),Math.log10(Math.max(...all.map(r=>r[1]))*1.27)]:undefined;
  return {traces:[{type:"scatter",mode:"lines",x:trails.map(r=>r[0]),y:trails.map(r=>r[1]),hoverinfo:"skip",
      showlegend:false,line:{width:1,color:"rgba(49,93,120,.22)"}},
    points(current.map(r=>r[0]),current.map(r=>r[1]),current.map(r=>r[2]),option)],
    layout:{xaxis:{...axis(s.xTitle),range:[0,upper*1.04]},yaxis:{...axis(s.yTitle),type:"log",range:ylog}},
    exact:[["Documented states",current.length],["Pearson r",correlation]]};
}
function networkFlows(rows){
  const left=unique(rows.map(r=>r[0])).sort(),right=unique(rows.map(r=>r[1])).sort();
  const x=[],y=[],text=[];
  for(const r of rows){
    const l=left.indexOf(r[0]),q=right.indexOf(r[1]);
    if(l<0||q<0)continue;
    x.push(0,1,null); y.push(l/(Math.max(1,left.length-1)),q/(Math.max(1,right.length-1)),null);
    text.push(label(r[2]+": "+r[3]),label(r[2]+": "+r[3]),"");
  }
  return {traces:[
    {type:"scatter",mode:"lines",x,y,text,line:{color:"rgba(118,80,143,.35)",width:1.4},hovertemplate:"%{text}<extra></extra>",name:"Documented edges"},
    {type:"scatter",mode:"markers+text",x:left.map(()=>0),y:left.map((_,i)=>i/Math.max(1,left.length-1)),text:left.map(label),
      textposition:"middle left",marker:{color:hues[0],size:8},name:"Source"},
    {type:"scatter",mode:"markers+text",x:right.map(()=>1),y:right.map((_,i)=>i/Math.max(1,right.length-1)),text:right.map(label),
      textposition:"middle right",marker:{color:hues[1],size:8},name:"Target"}
  ],layout:{showlegend:false,xaxis:{visible:false,range:[-.42,1.42]},yaxis:{visible:false,range:[-.08,1.08]}},
    details:"Axes place entities by role for readability, not geography or time. Links reproduce the underlying recorded amounts or counts.",records:rows};
}

export function buildPlot(s,frame,option,extra,disabled=[]){
  const pointLayout={xaxis:axis(s.xTitle),yaxis:axis(s.yTitle)};
  switch(s.kind){
    case "matrix":return matrix(s,frame,option);
    case "series": {
      if(s.rows)return nativeSeries(s,frame,disabled);
      const computed=(s.frames[0]?.[1]??[]).filter(r=>!s.select||r[4]===option);
      return {traces:grouped(computed,r=>r[3]).flatMap(([name,values],i)=>Object.keys(s.y).map((col,j)=>
        points(values.map(r=>r[0]),values.map(r=>r[1][j]),values.map(r=>r[0]),name||col,i+j))),
        layout:{xaxis:axis("Observed year"),yaxis:axis(s.yTitle)}};
    }
    case "scatterFrame":return scatterFrame(s,frame,option);
    case "scatter":
      return {traces:grouped(s.rows,r=>r[3]).map(([name,values],i)=>points(
        values.map(r=>r[0]),values.map(r=>r[1]),values.map(r=>r[2]),name,i)),
        layout:{...pointLayout,xaxis:{...pointLayout.xaxis,type:s.xType}}};
    case "bar":
    case "frameBarMulti": {
      const frameSet=s.frames[frame]?.[1]??[];
      const rows=frameSet.filter(r=>!s.select||r[4]===option);
      return {traces:Object.keys(s.y).map((name,j)=>bars(rows.map(r=>r[0]),rows.map(r=>r[1][j]),rows[0]?.[5]?.[j]||name,j)),
        layout:pointLayout};
    }
    case "congress":{
      if(!extra)return null;
      const report=extra.chambers[option||"House"]??Object.values(extra.chambers)[0];
      return {traces:grouped(report.points,r=>r[1]).map(([cluster,values],i)=>points(
        values.map(r=>r[2]),values.map(r=>r[3]),values.map(r=>r[0]),"Cluster "+cluster,i)),
        layout:{xaxis:axis("PC1 · selected Congress and chamber"),yaxis:axis("PC2 · selected Congress and chamber")},
        exact:[["Eligible members",report.meta.eligible],["Recorded roll calls",report.meta.rollcalls],["Clusters",report.meta.clusters]],
        details:"Principal-component coordinates are recalculated per Congress and chamber; distances are not comparable across terms.",
        events:extra.events};
    }
    case "committee":{
      const rows=[...s.rows].reverse();
      return {traces:[bars(rows.map(r=>r[1]),rows.map(r=>label(r[0])),"Documented links",0,{orientation:"h"})],
        layout:{xaxis:axis("Documented membership links"),yaxis:{automargin:true}},records:s.rows,
        details:!rows.length?"No documented committee links in this snapshot. Blank is not zero.":null,upstream:s.snapshot};
    }
    case "courtMatrix":{
      const x=s.rows.map(r=>r[0]),y=s.columns,z=y.map((_,i)=>s.rows.map(r=>r[i+1]));
      return {traces:[{type:"heatmap",x,y,z,colorscale:[[0,"#f8f4fc"],[1,"#4b2f66"]],hoverongaps:false,
          hovertemplate:"Term %{x}<br>%{y}: %{z} recorded cases<extra></extra>"}],
        layout:{xaxis:axis("Court term"),yaxis:{automargin:true}},details:"Blank terms have no coded observation in this source."};
    }
    case "categoryMatrix":{
      const x=unique(s.rows.map(r=>r[0])).sort(),y=unique(s.rows.map(r=>r[1])).sort();
      const map=new Map(s.rows.map(r=>[r[0]+"|"+r[1],r[2]])),values=unique(s.rows.map(r=>r[2]));
      const text=y.map(j=>x.map(i=>map.get(i+"|"+j)??""));
      return {traces:[{type:"heatmap",x,y,text,z:text.map(r=>r.map(v=>v?values.indexOf(v):null)),
        colorscale:[[0,"#4b2f66"],[1,"#b4c1aa"]],showscale:false,hoverongaps:false,hovertemplate:"%{x}<br>%{y}: %{text}<extra></extra>"}],
        layout:{xaxis:axis(s.xTitle),yaxis:{...axis(s.yTitle),automargin:true}}};
    }
    case "coverage":{
      const traces=grouped(s.rows,r=>r[1]).map(([name,r],i)=>{
        if(name==="snapshot")return points(r.map(v=>v[2]),r.map(v=>v[0]),r.map(v=>v[4]),name,i);
        return {type:"scatter",mode:"lines+markers",x:r.flatMap(v=>[v[2],v[3],null]),y:r.flatMap(v=>[v[0],v[0],null]),
          text:r.flatMap(v=>[label(v[4]),label(v[4]),null]),hovertemplate:"%{y}<br>%{x}<br>%{text}<extra></extra>",name,
          line:{color:hues[i%hues.length],width:3},marker:{size:4}};
      });
      return {traces,layout:{xaxis:{...axis("Record coverage"),type:"date"},yaxis:{automargin:true},height:630}};
    }
    case "evidence": {
      const years=unique(s.rows.map(r=>r[0])).sort();
      const layers=unique(s.rows.map(r=>r[1])).sort();
      const counts=new Map();
      for(const r of s.rows){const key=r[0]+"|"+r[1];counts.set(key,(counts.get(key)??0)+1);}
      return {traces:[{type:"heatmap",x:years,y:layers,z:layers.map(l=>years.map(y=>counts.get(y+"|"+l)??null)),
        colorscale:[[0,"#eee5f6"],[1,"#4b2f66"]],hoverongaps:false,
        hovertemplate:"%{x} · %{y}<br>%{z} ledger rows<extra></extra>"}],
        layout:{xaxis:axis("Evidence year"),yaxis:{automargin:true}},
        details:"Cells count ledger evidence rows, not events in the world. Missing periods are not zero."};
    }
    case "flowGraph": case "flows": case "judicialGraph": return networkFlows(s.rows);
    case "partyRank":{
      const rows=s.rows.filter(r=>r[0]===option).slice(0,s.top??MAX_CATS).reverse();
      return {traces:[bars(rows.map(r=>r[2]),rows.map(r=>label(r[1]+(r[5]?" *":""))),"Absolute documented change",0,{orientation:"h",customdata:rows.map(r=>r[4]),hovertemplate:"%{y}<br>Absolute change: %{x}<br>Latest scored votes: %{customdata}<extra></extra>"})],
        layout:{xaxis:axis("Absolute change in observed party disagreement"),yaxis:{automargin:true},height:590},
        details:"Asterisk: multiple source party codes were observed; this does not establish ideological change."};
    }
    case "disposition":{
      const traces=grouped(s.rows,r=>r[3]).map(([component,values],i)=>points(values.map(r=>r[2]),values.map(r=>r[0]),values.map(r=>r[1]),component,i));
      return {traces,layout:{xaxis:axis("Decision date"),yaxis:{automargin:true}},records:s.rows};
    }
    case "benchmark":{
      const i=Math.max(0,s.metrics.indexOf(option))+2;
      const r=s.rows.filter(r=>r[i]!=null);
      if(s.chart==="population-seats")return {traces:[points(r.map(v=>v[1]/1e6),r.map(v=>v[i]),r.map(v=>v[0]),option)],
        layout:{xaxis:axis("Population (millions of residents)"),yaxis:axis("Authorized seats")}};
      const order=[...r].sort((a,b)=>a[i]-b[i]);
      return {traces:[bars(order.map(v=>v[i]),order.map(v=>label(v[0])),option,0,{orientation:"h"})],
        layout:{xaxis:axis("Resident base per seat"),yaxis:{automargin:true},height:820}};
    }
    case "sponsorship":{
      const r=s.values;
      return {traces:[bars(r.map(v=>v.congress),r.map(v=>v.bipartisan_measures),"Bipartisan measures"),
        bars(r.map(v=>v.congress),r.map(v=>v.scored),"Scored measures",1)],
        layout:{xaxis:axis("Congress"),yaxis:axis("Measures")},
        details:"The bipartisan count is a subset of scored measures, so bars are not additive."};
    }
    case "roster":{
      const v=s.values.counts;
      return {traces:[bars(["U.S. House","U.S. Senate","Executive / SCOTUS"],[v.house,v.senate,v.executive_scotus],"Federal directory roles"),
        bars(["FJC active services","FJC senior services"],[v.fjc_active,v.fjc_senior],"Separately dated Article III services",1)],
        layout:{xaxis:{tickangle:-20,automargin:true},yaxis:axis("Recorded roles or services")},
        details:s.values.scope+ " · collected "+s.values.retrieved_at+"."};
    }
    case "snapshot":{
      const v=s.values;
      return {traces:[
        bars(["House","Senate"],[v.house.called_democratic,v.senate.reported_democratic],"Democratic calls / reported",0),
        bars(["House","Senate"],[v.house.called_republican,v.senate.reported_republican],"Republican calls / reported",1),
        bars(["House","Senate"],[v.house.unresolved.length,v.senate.reported_independent_caucusing_with_democrats],"House unresolved / Senate independent",2)],
        layout:{barmode:"stack",yaxis:axis("Authorized seats by recorded status")},
        details:"Only an election-call snapshot. No new Congress vote data are represented."};
    }
    default:return null;
  }
}
