import {expect,test} from "@playwright/test";

const ranges=plot=>plot.evaluate(el=>[el._fullLayout.xaxis.range,el._fullLayout.yaxis.range]);
const plotReady=plot=>expect.poll(()=>plot.evaluate(el=>Boolean(el._fullLayout?.xaxis?.range))).toBe(true);

test("Enterprise title restores the opening graph URL and camera without reloading",async({page,context,isMobile})=>{
  const start="/enterprises/network/?day=1901-12-31&cadence=month&q=Carnegie&rings=log&speed=2&names=off&fit=off";
  await page.goto(start);
  const title=page.getByRole("link",{name:"Enterprise",exact:true}).first();
  const plot=page.locator(".js-plotly-plot").first();
  const date=page.locator("#date");
  const timeline=page.getByRole("region",{name:"Historical timeline"});
  await expect(date).toHaveValue("1901-12-31");
  await plotReady(plot);
  const opening=await ranges(plot);
  await page.evaluate(()=>{window.__documentSentinel="unchanged";});
  // Change URL options on the same plot; they must not become the opening state.
  await page.getByRole("searchbox",{name:"Search enterprises"}).fill("Standard");
  await page.getByLabel("Radius scale").selectOption("linear");
  await timeline.getByLabel("Playback speed").selectOption("1");
  await date.fill("1925-12-31");
  const drag=plot.locator(".nsewdrag").first();
  await drag.scrollIntoViewIfNeeded();
  const {x,y,width,height}=await drag.boundingBox();
  const cx=Math.round(x+width/2),cy=Math.round(y+height/2);
  const changed=await ranges(plot);
  if(isMobile){
    const client=await context.newCDPSession(page);
    const touch=(type,offsets=[])=>client.send("Input.dispatchTouchEvent",{type,touchPoints:offsets.map((offset,i)=>({x:cx+offset,y:cy,id:i+1}))});
    await touch("touchStart",[-24]);
    await touch("touchStart",[-24,24]);
    await touch("touchMove",[-54,54]);
    await touch("touchMove",[-70,70]);
    await touch("touchEnd");
    await client.detach();
  }else{
    await page.mouse.move(cx,cy);
    await page.mouse.wheel(0,-420);
  }
  await expect.poll(()=>ranges(plot)).not.toEqual(changed);
  await timeline.getByRole("button",{name:"Play",exact:true}).click();
  await expect(timeline.getByRole("button",{name:"Pause",exact:true})).toBeVisible();
  await expect(title).toHaveAttribute("href",start);
  if(isMobile)await title.tap();
  else await title.press("Enter");
  await expect(page).toHaveURL(start);
  await expect(date).toHaveValue("1901-12-31");
  await expect(page.getByRole("searchbox",{name:"Search enterprises"})).toHaveValue("Carnegie");
  await expect(page.getByLabel("Radius scale")).toHaveValue("log");
  await expect(timeline.getByLabel("Playback speed")).toHaveValue("2");
  await expect(timeline.getByRole("button",{name:"Monthly"})).toHaveAttribute("aria-pressed","true");
  await expect(page.getByRole("checkbox",{name:"Names",exact:true})).not.toBeChecked();
  await expect(timeline.getByRole("button",{name:"Play",exact:true})).toBeVisible();
  await plotReady(plot);
  await expect.poll(()=>ranges(plot)).toEqual(opening);
  expect(await page.evaluate(()=>window.__documentSentinel)).toBe("unchanged");
});

test("navigating to another plot starts a new reset baseline; Sources keeps its home link",async({page})=>{
  await page.goto("/enterprises/network/?day=1901-12-31");
  const title=page.getByRole("link",{name:"Enterprise",exact:true}).first();
  await page.getByRole("link",{name:"Studies",exact:true}).click();
  const chooser=page.getByRole("combobox",{name:"Study figure"});
  await chooser.selectOption("enterprises-monthly");
  const baseline=new URL(page.url());
  await expect(title).toHaveAttribute("href",baseline.pathname+baseline.search);
  const speed=page.getByLabel("Playback speed");
  await speed.selectOption("2");
  await expect(page).toHaveURL(/speed=2/);
  await title.click();
  await expect(page).toHaveURL(baseline.href);
  await expect(chooser).toHaveValue("enterprises-monthly");
  await expect(speed).toHaveValue("1");
  await page.getByRole("link",{name:"Sources",exact:true}).click();
  await expect(title).toHaveAttribute("href","/");
  await title.click();
  await expect(page).toHaveURL("/");
});
