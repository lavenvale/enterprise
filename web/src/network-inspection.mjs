export const relationKey=edge=>JSON.stringify([edge.source,edge.target,edge.date,edge.kind]);

const pointDistance=(x,y,a)=>Math.hypot(x-a.x,y-a.y);
export function segmentDistance(x,y,a,b){
  const dx=b.x-a.x,dy=b.y-a.y,length=dx*dx+dy*dy;
  const t=length?Math.max(0,Math.min(1,((x-a.x)*dx+(y-a.y)*dy)/length)):0;
  return pointDistance(x,y,{x:a.x+t*dx,y:a.y+t*dy});
}

export function inspectAt(view,project,x,y,{edgeRadius=7,nodeRadius=9}={}){
  const points=new Map(view.nodes.map(node=>[node.id,project(node)]));
  let bestNode=null,bestNodeDistance=nodeRadius;
  for(const [id,point] of points){
    const distance=pointDistance(x,y,point);
    if(distance<bestNodeDistance){bestNode=id;bestNodeDistance=distance;}
  }
  if(bestNode)return {node:bestNode};
  let bestEdge=null,bestEdgeDistance=edgeRadius;
  for(const edge of view.edges){
    const a=points.get(edge.source),b=points.get(edge.target);
    if(!a||!b)continue;
    const distance=segmentDistance(x,y,a,b);
    if(distance<bestEdgeDistance-1e-6||(bestEdge&&Math.abs(distance-bestEdgeDistance)<=1e-6&&edge.date>bestEdge.date)){
      bestEdge=edge;bestEdgeDistance=distance;
    }
  }
  return bestEdge?{edge:bestEdge}:null;
}
