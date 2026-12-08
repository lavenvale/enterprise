import {test,expect} from "@playwright/test";

async function positions(page){
  return page.getByTestId("network-plot").evaluate(el=>{
    const ax=el._fullLayout.xaxis,ay=el._fullLayout.yaxis,box=el.getBoundingClientRect();
    const xy=(x,y)=>[box.left+ax._offset+ax.l2p(x),box.top+ay._offset+ay.l2p(y)];
    const t=el.data.find(trace=>trace.customdata?.length);
    const nodes=t.x.map((x,i)=>({pos:xy(x,t.y[i]),name:t.text[i],id:t.customdata[i]}));
    const lines=el.data.find(trace=>trace.mode==="lines");
    const points=[];
    for(let i=0;i<lines.x.length;i+=3){
      const a=xy(lines.x[i],lines.y[i]),b=xy(lines.x[i+1],lines.y[i+1]);
      if(Math.hypot(a[0]-b[0],a[1]-b[1])<40)continue;
      const [x,y]=a.map((value,j)=>.35*value+.65*b[j]);
      if(nodes.every(n=>Math.hypot(x-n.pos[0],y-n.pos[1])>23))points.push([x,y]);
    }
    const within=([x,y])=>x>box.left+8&&x<box.right-8&&y>box.top+45&&y<box.bottom-8;
    return {edge:points.find(within),node:nodes.find(n=>within(n.pos)&&
      nodes.every(other=>other.id===n.id||Math.hypot(n.pos[0]-other.pos[0],n.pos[1]-other.pos[1])>15))};
  });
}
async function simpleArchive(page){
  await page.route("**/data/archive.json",async route=>{
    const response=await route.fetch(),archive=await response.json();
    const edge=archive.edges.find(edge=>edge.source!==edge.target&&edge.source_url);
    const nodes=archive.nodes.filter(node=>[edge.source,edge.target].includes(node.id))
      .map((node,i)=>({...node,x:i?6:-6,y:0}));
    await route.fulfill({json:{...archive,nodes,edges:[edge]}});
  });
}

test("companies and connections open dated evidence without a page reload",async({page},info)=>{
  await simpleArchive(page);
  await page.goto("/");
  const plot=page.getByTestId("network-plot");
  await plot.scrollIntoViewIfNeeded();
  await expect.poll(()=>plot.evaluate(el=>el.data?.some(t=>t.customdata?.length))).toBe(true);
  const touch=info.project.name==="mobile";
  const tap=(x,y)=>touch?page.touchscreen.tap(x,y):page.mouse.click(x,y);
  let {edge,node}=await positions(page);
  if(!touch){
    await page.mouse.move(...node.pos);
    await expect(page.getByRole("group",{name:"Graph preview"})).toContainText("visible relationship");
  }
  await tap(...node.pos);
  const panel=page.getByRole("region",{name:"Enterprise evidence"});
  if(touch)await expect(panel).toBeInViewport();
  else await expect(panel).toBeFocused();
  await expect(page.getByRole("region",{name:"Enterprise evidence"}).getByRole("heading",{level:2})).toHaveText(node.name);
  await plot.scrollIntoViewIfNeeded();
  if(touch){
    // The narrow layout stacks the evidence tray below the graph. Selecting
    // a company scrolls to that tray; align the next tap with the plot's
    // live hit coordinates rather than the bounding box of the entire plot.
    await expect.poll(async()=>{
      const candidate=(await positions(page)).edge;
      if(!candidate)return false;
      return plot.evaluate((el,[x,y])=>{
        const height=window.visualViewport?.height??window.innerHeight;
        if(y<40||y>height-40){
          window.scrollBy({top:y-height/2,behavior:"instant"});
          return false;
        }
        return el.contains(document.elementFromPoint(x,y));
      },candidate);
    }).toBe(true);
  }
  ({edge}=await positions(page));
  if(!touch){
    await page.mouse.move(...edge);
    await expect(page.getByRole("group",{name:"Graph preview"})).toContainText("→");
  }
  await tap(...edge);
  const evidence=page.getByRole("region",{name:"Relationship evidence"});
  await expect(evidence).toContainText("→");
  await expect(evidence.getByRole("link",{name:"Original relationship source"})).toHaveAttribute("href",/^https:\/\//);
  await expect(page).toHaveURL(/relation=/);
  await page.reload();
  await expect(evidence).toBeVisible();
  await expect.poll(()=>plot.evaluate(el=>el.data?.some(t=>t.customdata?.length))).toBe(true);
  const day=new URL(page.url()).searchParams.get("day");
  const blank=await blankPoint(plot,.25);
  const axes=()=>plot.evaluate(el=>[...el._fullLayout.xaxis.range,...el._fullLayout.yaxis.range]);
  if(!touch){
    const originalRange=await axes();
    await page.mouse.move(...blank);
    await page.mouse.down();
    await page.mouse.move(blank[0]+30,blank[1],{steps:4});
    await page.mouse.up();
    await expect.poll(axes).not.toEqual(originalRange);
    // Separate gestures beyond Plotly's native double-click/autofit window.
    const doubleClickDelay=await plot.evaluate(el=>el._context.doubleClickDelay);
    await page.waitForTimeout(doubleClickDelay+50);
    await expect(page).toHaveURL(/relation=/);
  }
  const range=await axes();
  await tap(...await blankPoint(plot));
  await expect(evidence).toHaveCount(0);
  await expect(page.getByRole("heading",{name:"Select an enterprise"})).toBeVisible();
  expect(new URL(page.url()).searchParams.has("entity")).toBe(false);
  expect(new URL(page.url()).searchParams.get("day")).toBe(day);
  await expect.poll(async()=>Math.max(...(await axes()).map((value,i)=>Math.abs(value-range[i])))).toBeLessThan(1e-5);
});

async function blankPoint(plot,horizontal=.5){
  await plot.scrollIntoViewIfNeeded();
  return plot.evaluate((el,horizontal)=>{
    const {xaxis,yaxis}=el._fullLayout,box=el.getBoundingClientRect();
    return [box.left+xaxis._offset+xaxis._length*horizontal,box.top+yaxis._offset+yaxis._length*.25];
  },horizontal);
}

test("the studies network can select and clear its own points",async({page},info)=>{
  await simpleArchive(page);
  await page.goto("/studies/enterprises-annual/");
  const plot=page.getByTestId("network-plot");
  await plot.scrollIntoViewIfNeeded();
  await expect.poll(()=>plot.evaluate(el=>el.data?.some(t=>t.customdata?.length))).toBe(true);
  const touch=info.project.name==="mobile";
  const tap=(x,y)=>touch?page.touchscreen.tap(x,y):page.mouse.click(x,y);
  const {node}=await positions(page);
  await tap(...node.pos);
  await expect(page.getByRole("link",{name:"Original enterprise evidence"})).toBeVisible();
  await expect(page).toHaveURL(/entity=/);
  if(touch)await tap(...await blankPoint(plot));
  else {
    await page.locator(".network-hit-area").press("Escape");
  }
  await expect(page.getByRole("link",{name:"Original enterprise evidence"})).toHaveCount(0);
  expect(new URL(page.url()).searchParams.has("entity")).toBe(false);
});
