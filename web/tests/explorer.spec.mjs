import {expect,test} from "@playwright/test";
import {readFileSync} from "node:fs";
const archive=JSON.parse(readFileSync(new URL("../public/data/archive.json",import.meta.url)));
test("latest, early archive, dated selections, and sources use the deployed entry point",async({page,request})=>{
  const errors=[];page.on("pageerror",e=>errors.push(e.message));
  await page.goto("/#tab=enterprises");
  await expect(page.getByRole("heading",{level:1,name:"Enterprise lineages"})).toBeVisible();
  await expect(page.getByLabel("Timeline position")).toHaveAttribute("min","0");
  await expect(page.locator("#date")).toHaveAttribute("min","1776-01-01");
  await expect(page.locator("#date")).toHaveValue(archive.cutoff);
  await expect(page.getByTestId("count-sec")).toHaveCount(0);
  await expect(page.locator(".js-plotly-plot .main-svg").first()).toBeAttached();
  await expect.poll(async()=>await page.evaluate(()=>{
    const rects=[...document.querySelectorAll(".scatterlayer .textpoint text")].filter(e=>getComputedStyle(e).visibility==="visible")
      .map(e=>e.getBoundingClientRect());
    return rects.length>4&&!rects.some((a,i)=>rects.slice(i+1).some(b=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top));
  })).toBeTruthy();
  const widths=await page.evaluate(()=>[document.documentElement.scrollWidth,window.innerWidth]);
  expect(widths[0]).toBeLessThanOrEqual(widths[1]);
  await expect(page.getByRole("button",{name:"Fit graph"})).toBeVisible();
  await page.getByRole("button",{name:"Fit graph"}).click();
  await page.locator("#date").fill("1901-12-31");
  await expect(page.getByTestId("count-yale")).toHaveText(/^[1-9][\d,]*$/);
  await page.getByRole("searchbox",{name:"Search enterprises"}).fill("Carnegie");
  await page.getByRole("button",{name:/Carnegie Steel/}).click();
  const details=page.getByRole("region",{name:"Enterprise evidence"});
  await expect(details.getByRole("heading",{name:/Carnegie Steel/})).toBeVisible();
  await details.getByRole("button",{name:"Connections"}).click();
  await expect(details.getByRole("link",{name:"Original source"}).first()).toHaveAttribute("href",/^https:\/\//);
  const pageUrl=page.url();
  await page.reload();
  await expect(page.getByRole("searchbox",{name:"Search enterprises"})).toHaveValue("Carnegie");
  expect(page.url()).toBe(pageUrl);
  await page.getByRole("link",{name:"Sources",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Sources and boundaries"})).toBeVisible();
  await expect(page.getByRole("heading",{name:"SEC EDGAR",exact:true})).toBeVisible();
  await page.goBack();
  await expect(page.getByRole("searchbox",{name:"Search enterprises"})).toHaveValue("Carnegie");
  await page.getByRole("link",{name:"Studies",exact:true}).click();
  await expect(page.getByRole("combobox",{name:"Study figure"})).toBeVisible();
  await expect(page.getByRole("link",{name:"Monthly animation"})).toHaveCount(0);
  const robot=await request.get("/robots.txt");
  expect(robot.ok()).toBeTruthy();
  const policy=await robot.text();
  expect(policy).toContain("Disallow: /data/");
  expect(policy).toContain("User-agent: GPTBot");
  expect(policy).toContain("Content-Signal: search=yes, ai-train=no, ai-input=no");
  const spans=await page.evaluate(()=>[document.documentElement.scrollWidth,window.innerWidth]);
  expect(spans[0]).toBeLessThanOrEqual(spans[1]);
  expect(errors).toEqual([]);
});

test("homepage playback advances yearly and preserves intentional monthly links",async({page})=>{
  await page.goto("/");
  const timeline=page.getByRole("region",{name:"Historical timeline"});
  const yearly=timeline.getByRole("button",{name:"Yearly",exact:true});
  const monthly=timeline.getByRole("button",{name:"Monthly",exact:true});
  const date=timeline.locator("#date");
  await expect(yearly).toHaveAttribute("aria-pressed","true");
  await timeline.getByLabel("Playback speed").selectOption("0.5");
  await date.fill("1776-01-01");
  await timeline.getByRole("button",{name:"Play",exact:true}).click();
  await expect(date).toHaveValue("1776-12-31");
  await timeline.getByRole("button",{name:"Pause",exact:true}).click();

  await monthly.click();
  await expect(page).toHaveURL(/[?&]cadence=month(?:&|$)/);
  await page.reload();
  await expect(monthly).toHaveAttribute("aria-pressed","true");
  await date.fill("1776-01-01");
  await timeline.getByRole("button",{name:"Play",exact:true}).click();
  await expect(date).toHaveValue("1776-01-31");
  await timeline.getByRole("button",{name:"Pause",exact:true}).click();

  await page.goto("/studies/enterprises-monthly/");
  await page.getByRole("link",{name:"Network",exact:true}).click();
  await expect(yearly).toHaveAttribute("aria-pressed","true");
});

test("monthly and yearly change the same date-driven graph; calendar gap stays visible",async({page})=>{
  await page.goto("/#tab=enterprises&day=1776-01-01&cadence=month");
  await expect(page.getByTestId("count-yale")).toHaveText("Outside coverage");
  await page.getByRole("button",{name:"Play",exact:true}).click();
  await expect.poll(async()=>await page.locator("#date").inputValue()).not.toBe("1776-01-01");
  await page.getByRole("button",{name:"Pause"}).click();
  await page.locator("#date").fill("1925-12-31");
  await expect(page.getByTestId("count-yale")).toHaveText(/^[1-9][\d,]*$/);
  await page.getByRole("button",{name:"Yearly"}).click();
  await page.getByRole("button",{name:"Play",exact:true}).click();
  await expect(page.getByTestId("count-yale")).toHaveText("Outside coverage");
  await page.getByRole("button",{name:"Pause"}).click();
  await page.getByRole("button",{name:"Latest",exact:true}).click();
  await expect(page.locator("#date")).toHaveValue(archive.cutoff);
  await expect(page.getByTestId("count-sec")).toHaveCount(0);
});

test("studies draw from native records, never image or video assets",async({page})=>{
  const seen=[];
  page.on("request",r=>seen.push(r.url()));
  await page.goto("/#tab=studies");
  await expect(page.getByRole("heading",{name:"Explore the figures"})).toBeVisible();
  const gallery=page.getByRole("region",{name:"Explore the figures"});
  const selector=gallery.getByRole("combobox",{name:"Study figure"});
  await expect(selector).toHaveValue("enterprises-annual");
  await selector.selectOption("enterprises-annual");
  await expect(gallery.getByTestId("network-plot").locator(".main-svg").first()).toBeAttached();
  await selector.selectOption("enterprises-monthly");
  const slider=gallery.getByRole("slider",{name:"Select recorded observation"});
  await expect(slider).toHaveAttribute("aria-valuetext",archive.cutoff);
  await slider.focus();await slider.press("Home");
  await expect(slider).toHaveAttribute("aria-valuetext","1776-01-31");
  await slider.press("ArrowRight");
  await expect(slider).toHaveAttribute("aria-valuetext","1776-02-29");

  await selector.selectOption("enterprise-firms");
  await expect(gallery.getByTestId("native-study-plot").locator(".main-svg").first()).toBeAttached();
  await selector.selectOption("enterprise-cluster");
  await expect(gallery.getByTestId("native-study-plot").locator(".main-svg").first()).toBeAttached();
  await expect(gallery.getByRole("link",{name:"Original study evidence"})).toHaveAttribute("href",/^https:\/\/github\.com\/lavenvale\/enterprise\/blob\/[0-9a-f]{40}(?:[0-9a-f]{24})?\//);
  expect(seen.filter(u=>u.includes("/gallery/")).some(u=>/\.(png|gif|mp4|webm|svg)(\?|$)/.test(u))).toBe(false);
});

test("the homepage links Government only in the footer and real files serve sharing links",async({page,request})=>{
  await page.goto("/");
  await expect(page.getByRole("heading",{level:1,name:"Enterprise lineages"})).toBeVisible();
  const nav=page.getByRole("navigation",{name:"Main views"});
  await expect(nav.getByRole("link",{name:"Network"})).toHaveAttribute("aria-current","page");
  await expect(nav.getByRole("link",{name:"Government"})).toHaveCount(0);
  const footer=page.getByRole("contentinfo");
  const government=footer.getByRole("navigation",{name:"Lavenvale sites"}).getByRole("link",{name:"Government",exact:true});
  await expect(government).toBeVisible();
  await expect(government).toHaveAttribute("href","https://government.lavenvale.com/");
  await expect(page.locator('a[href^="https://government.lavenvale.com"]')).toHaveCount(1);
  await expect(footer.getByRole("navigation",{name:"Lavenvale sites"}).getByRole("link",{name:"Enterprise"})).toHaveAttribute("aria-current","page");
  await expect(footer.locator(".lavenvale-footer__brand img")).toHaveAttribute("src","/lavenvale-organization-mark.png");
  const archive=await request.get("/gallery/index.json");
  expect((await archive.json()).figures.map(record=>record.id)).toEqual(["enterprises-annual","enterprises-monthly","enterprise-firms","enterprise-cluster"]);
  const direct=await request.get("/studies/enterprises-monthly/index.html");
  expect(direct.ok()).toBeTruthy();
  expect(await direct.text()).toContain('rel="canonical" href="https://enterprise.lavenvale.com/studies/enterprises-monthly/"');
  await page.goto("/#tab=studies&figure=enterprises-monthly&day=1776-01-31");
  await expect(page.getByRole("slider",{name:"Select recorded observation"})).toHaveAttribute("aria-valuetext","1776-01-31");
  expect(new URL(page.url()).pathname).toBe("/studies/enterprises-monthly/");
  await page.reload();
  await expect(page.getByRole("slider",{name:"Select recorded observation"})).toHaveAttribute("aria-valuetext","1776-01-31");
  await page.goto("/enterprises/issuers/");
  await expect(page.getByRole("searchbox",{name:"Search by company, ticker, or CIK"})).toBeVisible();
});

test("comparison grid preserves individual share links and icon playback controls",async({page,isMobile})=>{
  await page.goto("/studies/group-enterprises/");
  const group=page.getByRole("region",{name:"All Enterprises plots"});
  await expect(group.getByRole("link",{name:"Open this plot"})).toHaveCount(4);
  const first=group.getByRole("link",{name:"Open this plot"}).first();
  await expect(first).toHaveAttribute("href","/studies/enterprises-annual/");
  await first.click();
  const gallery=page.getByRole("region",{name:"Explore the figures"});
  await expect(gallery.getByRole("button",{name:"Previous observation"})).toBeVisible();
  await expect(gallery.getByRole("button",{name:"Next observation"})).toBeVisible();
  await expect(gallery.getByRole("button",{name:"Previous observation"})).toHaveText("");
  if(!isMobile){
    const widths=await page.locator(".studies-library").evaluate(library=>
      [".study-copy",".gallery-panel"].map(selector=>getComputedStyle(library.querySelector(selector)).width));
    expect(parseFloat(widths[1])/parseFloat(widths[0])).toBeCloseTo(80/60,1);
  }
});

test("plot typography is shared and playback targets stay usable",async({page})=>{
  await page.goto("/studies/enterprises-monthly/");
  const gallery=page.locator(".gallery");
  const selector=gallery.locator("select").first();
  const play=gallery.locator(".gallery-controls button").first();
  await expect(selector).toBeVisible();
  await expect(play).toBeVisible();
  const size=await selector.evaluate(el=>getComputedStyle(el).fontSize);
  expect(size).toBe("16px");
  expect(await play.evaluate(el=>getComputedStyle(el).fontSize)).toBe(size);
  const coarse=await page.evaluate(()=>matchMedia("(pointer: coarse), (max-width: 680px)").matches);
  expect((await play.boundingBox()).height).toBeGreaterThanOrEqual(coarse?44:32);
  const icon=play.locator("svg");
  await expect(icon).toBeVisible();
  if(await icon.count())expect((await icon.boundingBox()).width).toBe(14);
});
