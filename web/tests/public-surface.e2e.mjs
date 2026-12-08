import {expect,test} from "@playwright/test";
import {readPublicSurface} from "../scripts/public-surface.mjs";
import {describePublicPages,origin} from "../scripts/seo.mjs";
import {routeState,viewPath} from "../src/routes.mjs";

const {routes,endpoints,gallery,registry}=readPublicSurface();
const metadata=new Map(describePublicPages(gallery).map(entry=>[entry.path,entry]));

test("project launches the named browser",async({page},info)=>{
  await page.goto("/robots.txt");
  const {brands,ua,width,touch}=await page.evaluate(()=>({
    brands:navigator.userAgentData?.brands,ua:navigator.userAgent,width:innerWidth,touch:navigator.maxTouchPoints,
  }));
  if(info.project.name.startsWith("chrome-"))expect(brands?.map(b=>b.brand)).toContain("Google Chrome");
  else expect(ua).toMatch(/Firefox\//);
  // robots.txt has no viewport meta; verify the configured context viewport
  // independently from HTML layout tests below.
  if(info.project.name.endsWith("-phone")){
    expect(page.viewportSize().width).toBeLessThan(500);
    if(info.project.name==="chrome-phone")expect(touch).toBeGreaterThan(0);
  }else expect(width).toBeGreaterThan(1000);
});

for(const path of routes){
  test("direct page renders: "+path,async({page},info)=>{
    const errors=[];
    page.on("pageerror",error=>errors.push(error.message));
    const response=await page.goto(path);
    expect(response?.status()).toBe(200);
    expect(response?.headers()["content-type"]).toContain("text/html");
    const canonical=origin+metadata.get(path).canonical;
    const html=await response?.text();
    expect(html).toContain('rel="canonical" href="'+canonical+'"');
    expect(html).toContain('property="og:url" content="'+canonical+'"');
    const state=routeState(new URL(path,origin));
    expect(routeState(new URL(viewPath(state),origin))).toEqual(state);

    if(state.tab==="sources"){
      await expect(page.getByRole("heading",{level:1,name:"Sources and boundaries"})).toBeVisible();
      await expect(page.getByRole("heading",{name:"SEC EDGAR",exact:true})).toBeVisible();
    }else if(state.workspace==="registries"){
      await expect(page.getByRole("heading",{level:1,name:"State business registries"})).toBeVisible();
      await expect(page.getByLabel("Registry state")).toHaveValue(registry.states.some(s=>s.state==="OH")?"OH":registry.states[0].state);
    }else if(state.tab==="studies"){
      await expect(page.getByRole("heading",{name:"Explore the figures"})).toBeVisible();
      const figure=gallery.figures.find(f=>f.id===state.figure);
      if(figure){
        await expect(page.getByLabel("Study figure")).toHaveValue(figure.id);
        await expect(page.getByRole("heading",{name:figure.title})).toBeVisible();
        if(figure.data)await expect(page.locator(".js-plotly-plot .main-svg").first()).toBeAttached();
      }else await expect(page.getByRole("link",{name:"Open this plot"}).first()).toBeVisible();
    }else{
      await expect(page.getByRole("heading",{level:1,name:"Enterprise lineages"})).toBeVisible();
      await expect(page.getByTestId("network-plot").locator(".main-svg").first()).toBeAttached();
      if(state.workspace==="issuers"){
        await expect(page.locator("#issuer-index")).toBeVisible();
        await expect(page.locator("#issuer-index li").first()).toBeVisible();
      }
    }
    if(info.project.name.endsWith("-phone")){
      await expect.poll(async()=>await page.evaluate(()=>{
        const root=document.documentElement;
        const width=root.clientWidth;
        const outside=[...document.querySelectorAll(
          "header nav a,.timeline .controls :is(button,select),.graph-options :is(button,select),"+
          ".gallery-controls :is(button,select),.figure-selection select,.registry-pagination button,.registry-source-block select",
        )].filter(control=>{
          const rect=control.getBoundingClientRect();
          return rect.width>0&&(rect.left < -1||rect.right > width+1);
        }).map(control=>control.getAttribute("aria-label")||control.textContent.trim().slice(0,45));
        return {overflow:Math.max(0,root.scrollWidth-width-1),outside};
      }),{message:"Phone layout must fit the viewport while data tables may scroll inside their containers"}).toEqual({overflow:0,outside:[]});
    }
    expect(errors).toEqual([]);
  });
}

test("the built sitemap and route metadata are useful without JavaScript",async({browser,request,baseURL})=>{
  const sitemap=await request.get("/sitemap.xml");
  expect(sitemap.ok()).toBe(true);
  expect((await sitemap.text()).match(/<loc>([^<]+)<\/loc>/g)).toEqual(
    [...metadata.values()].filter(row=>row.path===row.canonical).map(row=>"<loc>"+origin+row.path+"</loc>"),
  );
  const context=await browser.newContext({javaScriptEnabled:false,baseURL});
  try{
    const page=await context.newPage();
    await page.goto("/studies/enterprises-monthly/?frame=1901-12-31");
    await expect(page).toHaveTitle("Month by month | Lavenvale Enterprise");
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute("href",origin+"/studies/enterprises-monthly/");
    await expect(page.getByRole("heading",{level:1,name:"Month by month"})).toBeVisible();
    await expect(page.getByRole("link",{name:"Year and event frames"})).toHaveAttribute("href","/studies/enterprises-annual/");
    await page.getByRole("link",{name:"Enterprise sources and coverage"}).click();
    await expect(page.getByRole("heading",{level:1,name:"Enterprise sources and coverage"})).toBeVisible();
  }finally{
    await context.close();
  }
});

test("the published OpenAPI describes the actual public data surface",async({request})=>{
  const response=await request.get("/openapi.json");
  expect(response.ok()).toBe(true);
  expect(response.headers()["content-type"]).toContain("application/json");
  const spec=await response.json();
  expect(spec.openapi).toBe("3.1.0");
  expect(spec.servers).toEqual([{url:origin}]);
  const observed=spec.paths["/data/archive.json"].get;
  expect(observed.responses["200"].content["application/json"].schema.$ref).toBe("#/components/schemas/EnterpriseArchive");
  expect(observed.parameters).toBeUndefined();
  expect(spec.paths["/enterprises/network/"].get["x-lavenvale-view-state-only"]).toBe(true);
  for(const [root,template,name,prefix] of [
    ["/gallery/index.json","/gallery/data/{study}.json","study","/gallery/data/"],
    ["/data/registry/index.json","/data/registry/{registryPage}.json","registryPage","/data/registry/"],
    ["/data/lineage/directory.json","/data/lineage/{issuerShard}.json","issuerShard","/data/lineage/"],
  ]){
    const operation=spec.paths[template].get;
    expect(spec.paths[root].get["x-lavenvale-traversal"].operationId).toBe(operation.operationId);
    const values=operation.parameters.find(p=>p.name===name).schema.enum;
    for(const value of values)expect(endpoints.some(([path])=>path===prefix+value+".json")).toBe(true);
    expect((await request.get(prefix+values[0]+".json")).ok()).toBe(true);
  }
});

test("generated historical, study and registry links open selected records",async({page})=>{
  await page.goto(viewPath({tab:"enterprises",workspace:"network",day:"1901-12-31",query:"Carnegie",rings:"log"}));
  await expect(page.locator("#date")).toHaveValue("1901-12-31");
  await expect(page.getByRole("searchbox",{name:"Search enterprises"})).toHaveValue("Carnegie");
  await expect(page.getByLabel("Radius scale")).toHaveValue("log");
  const figure="enterprises-monthly";
  await page.goto(viewPath({tab:"studies",figure,plots:{[figure]:{frame:"1900-12-31",speed:"2"}}}));
  await expect(page.getByLabel("Study figure")).toHaveValue(figure);
  await expect(page.getByLabel("Playback speed")).toHaveValue("2");
  const entry=Object.entries(registry.pages).find(([key,pages])=>key.startsWith("OH:")&&pages.length>1);
  expect(entry,"Expected a published paginated Ohio report").toBeTruthy();
  const [state,report]=entry[0].split(":");
  await page.goto(viewPath({tab:"enterprises",workspace:"registries",state,report,page:"2",ownership:"show"}));
  await expect(page.getByLabel("Registry state")).toHaveValue(state);
  await expect(page.getByLabel("Filing report")).toHaveValue(report);
  await expect(page.getByText(/^Page 2 of /)).toBeVisible();
  await expect(page.getByRole("table",{name:"State filing observations"})).toBeVisible();
  await expect(page.getByRole("table",{name:"Reviewed dated corporate ownership"})).toBeVisible();
});

test("Chrome phone taps playback and pinches the graph without zooming the document",async({page,context},info)=>{
  test.skip(info.project.name!=="chrome-phone","Native Chromium touch-input probe; every public endpoint still runs in all projects");
  await page.goto("/enterprises/network/?day=1901-12-31");
  const toolbar=page.getByRole("region",{name:"Historical timeline"});
  await toolbar.getByRole("button",{name:"Monthly",exact:true}).tap();
  await expect(toolbar.getByRole("button",{name:"Monthly",exact:true})).toHaveAttribute("aria-pressed","true");

  const plot=page.getByTestId("network-plot"), drag=plot.locator(".nsewdrag").first();
  await drag.scrollIntoViewIfNeeded();
  const box=await drag.boundingBox();
  const x=Math.round(box.x+box.width/2),y=Math.round(box.y+box.height/2);
  const camera=()=>plot.evaluate(el=>{
    const range=el._fullLayout.xaxis.range;
    return {span:Math.abs(range[1]-range[0]),viewport:visualViewport.scale};
  });
  const before=await camera(), client=await context.newCDPSession(page);
  const touch=(type,offsets=[])=>client.send("Input.dispatchTouchEvent",
    {type,touchPoints:offsets.map((offset,i)=>({x:x+offset,y,id:i+1}))});
  try{
    await touch("touchStart",[-24]);
    await touch("touchStart",[-24,24]);
    await touch("touchMove",[-55,55]);
    await touch("touchMove",[-70,70]);
    await touch("touchEnd");
    await expect.poll(async()=>(await camera()).span).toBeLessThan(before.span*.7);
    expect((await camera()).viewport).toBe(before.viewport);
  }finally{
    await client.detach();
  }
});

const batchSize=60;
for(let i=0;i<endpoints.length;i+=batchSize){
  const batch=endpoints.slice(i,i+batchSize);
  test("browser validates JSON endpoints "+(i+1)+"–"+(i+batch.length),async({page})=>{
    await page.goto("/robots.txt"); // Same origin without booting the app or visiting evidence links.
    const failures=await page.evaluate(async records=>{
      const found=[];
      let next=0;
      const object=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
      function good(kind,x){
        switch(kind){
          case "gallery":return x?.version===2&&x.figures.length>0&&x.figures.every(f=>typeof f.id==="string");
          case "archive":return x?.schema===1&&Array.isArray(x.nodes)&&Array.isArray(x.edges)&&typeof x.cutoff==="string";
          case "population":return object(x)&&"first_observations_per_day" in x;
          case "concentration":return [1,2].includes(x?.schema)&&typeof x.revision==="string";
          case "bearings":return x?.schema===1&&object(x.sectors)&&Object.keys(x.sectors).length>0;
          case "registry-index":return x?.schema===1&&x.states.length===50&&object(x.pages)&&Number.isInteger(x.browsable_count);
          case "ownership":return object(x)&&Array.isArray(x.claims)&&"entities" in x&&"sources" in x;
          case "issuer-index":return Array.isArray(x?.entries)&&x.entries.length>0&&x.entries.every(e=>typeof e.shard==="string");
          case "study":return object(x)&&typeof x.kind==="string"&&(Array.isArray(x.frames)||Array.isArray(x.rows));
          case "registry-page":return Array.isArray(x)&&x.length>0&&x.every(r=>object(r)&&typeof r.state==="string"&&typeof r.source==="string");
          case "issuer-shard":return object(x)&&Object.keys(x).length>0&&Object.values(x).every(r=>object(r)&&typeof r.name==="string");
          default:return false;
        }
      }
      async function worker(){
        for(let i=next++;i<records.length;i=next++){
          const [path,kind]=records[i];
          try{
            const r=await fetch(path,{signal:AbortSignal.timeout(15_000)});
            if(!r.ok||!r.headers.get("content-type")?.includes("application/json"))throw Error("HTTP "+r.status+" "+r.headers.get("content-type"));
            if(!good(kind,await r.json()))throw Error("unexpected "+kind+" shape");
          }catch(error){found.push(path+": "+error.message);}
        }
      }
      await Promise.all(Array.from({length:Math.min(6,records.length)},worker));
      return found.sort();
    },batch);
    expect(failures).toEqual([]);
  });
}

test("unmaterialized pages and JSON endpoints return genuine 404s",async({page})=>{
  await page.goto("/robots.txt");
  const statuses=await page.evaluate(async()=>await Promise.all([
    "/enterprises/not-a-published-view/","/studies/not-a-declared-plot/","/data/registry/not-a-published-shard.json",
  ].map(async url=>(await fetch(url)).status)));
  expect(statuses).toEqual([404,404,404]);
});
