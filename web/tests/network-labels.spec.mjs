import {expect,test} from "@playwright/test";

const entity="whole-foods-market";
const label=`text[data-entity-id="${entity}"]`;

async function marker(plot,id){
  return plot.evaluate((el,key)=>{
    const trace=el.data.find(t=>t.customdata?.includes(key));
    const i=trace.customdata.indexOf(key), box=el.getBoundingClientRect();
    const {xaxis:x,yaxis:y}=el._fullLayout;
    return {x:box.left+x._offset+x.d2p(trace.x[i]),y:box.top+y._offset+y.d2p(trace.y[i])};
  },id);
}

test("all visible labels stay next to their unique company marker",async({page})=>{
  await page.goto("/#tab=enterprises&entity=whole-foods-market");
  const plot=page.getByTestId("network-plot");
  await expect(plot.locator(label)).toHaveCount(1);
  await expect(plot.locator(label)).toHaveAttribute("data-label-placed","true");
  const metrics=async()=>plot.evaluate(el=>{
    const trace=el.data.find(t=>t.meta?.kind==="network-labels");
    const markers=el.data.find(t=>t.customdata?.includes("whole-foods-market"));
    const xy=new Map(markers.customdata.map((id,i)=>[id,[markers.x[i],markers.y[i]]]));
    const {xaxis:x,yaxis:y}=el._fullLayout, b=el.getBoundingClientRect();
    const labelRects=[...el.querySelectorAll('[data-label-placed="true"]')].map(t=>{
      const i=trace.meta.ids.indexOf(t.dataset.entityId), coord=xy.get(t.dataset.entityId);
      const cx=b.left+x._offset+x.d2p(coord[0]),cy=b.top+y._offset+y.d2p(coord[1]), box=t.getBoundingClientRect();
      const distance=Math.min(Math.max(box.left-cx,0,cx-box.right),Math.max(box.top-cy,0,cy-box.bottom));
      const gap=Math.max(Math.max(box.left-cx,0,cx-box.right),Math.max(box.top-cy,0,cy-box.bottom));
      const allowed=trace.meta.radii[i]*Math.max(Math.abs(x.d2p(1)-x.d2p(0)),Math.abs(y.d2p(1)-y.d2p(0)));
      return {box,id:t.dataset.entityId,aligned:trace.x[i]===coord[0]&&trace.y[i]===coord[1]&&distance<1&&(gap<=Math.max(trace.meta.markerRadii[i],allowed)+5.5||t.previousElementSibling?.classList.contains("network-label-leader"))};
    });
    const overlap=labelRects.some(({box:a},i)=>labelRects.slice(i+1).some(({box:b})=>
      a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top));
    return {count:labelRects.length,allAligned:labelRects.every(row=>row.aligned),
      unique:new Set(labelRects.map(row=>row.id)).size===labelRects.length,overlap};
  });
  await expect.poll(metrics).toMatchObject({allAligned:true,unique:true,overlap:false});
  expect((await metrics()).count).toBeGreaterThan(4);
});

test("hovering Whole Foods swaps the persistent name for one tooltip",async({page,isMobile})=>{
  test.skip(isMobile,"Mouse hover on desktop; touch layout covered separately");
  await page.goto("/#tab=enterprises&entity=whole-foods-market");
  const plot=page.getByTestId("network-plot");
  await expect(plot.locator(label)).toHaveCount(1);
  await expect(plot.locator(label)).toHaveAttribute("data-label-placed","true");
  await plot.scrollIntoViewIfNeeded();
  const {x,y}=await marker(plot,entity);
  await page.mouse.move(x,y);
  await expect(plot.locator(".hoverlayer .hovertext").getByText("Whole Foods Market")).toBeVisible();
  await expect(plot.locator(label)).toHaveCSS("visibility","hidden");
  await page.mouse.move(5,5);
  await expect(plot.locator(label)).toHaveCSS("visibility","visible");
});
