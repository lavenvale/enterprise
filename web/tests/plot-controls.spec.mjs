import {expect,test} from "@playwright/test";

test("the share icon opens native sharing or copies the current view",async({page})=>{
  await page.addInitScript(()=>{
    window.shareCalls=[];
    Object.defineProperty(navigator,"share",{configurable:true,value:async value=>window.shareCalls.push(value.url)});
    Object.defineProperty(navigator,"clipboard",{configurable:true,value:{writeText:async value=>window.shareCalls.push(value)}});
  });
  await page.goto("/#tab=enterprises&day=2024-09-09");
  const share=page.getByRole("button",{name:"Share",exact:true});
  await expect(share.locator("svg")).toBeVisible();
  await share.click();
  expect(await page.evaluate(()=>window.shareCalls[0])).toMatch(/\/enterprises\/network\/.*day=2024-09-09/);
  await page.evaluate(()=>Object.defineProperty(navigator,"share",{configurable:true,value:undefined}));
  await share.click();
  await expect(page.getByText("Link copied",{exact:true})).toBeVisible();
  expect(await page.evaluate(()=>window.shareCalls[1])).toMatch(/\/enterprises\/network\/.*day=2024-09-09/);
});

test("playback auto-fit eases into the enterprise graph and can be turned off",async({page})=>{
  await page.goto("/#tab=enterprises&day=1785-01-01");
  const graph=page.getByTestId("network-plot");
  await expect(graph.locator(".main-svg").first()).toBeAttached();
  const span=()=>graph.evaluate(el=>Math.abs(el._fullLayout.xaxis.range[1]-el._fullLayout.xaxis.range[0]));
  const original=await span();
  await page.getByRole("button",{name:"Play",exact:true}).click();
  await expect.poll(span).toBeLessThan(original*.9);
  await page.getByRole("button",{name:"Pause",exact:true}).click();
  await page.getByLabel("Auto-fit during playback").uncheck();
  const fixed=await span();
  await page.getByRole("button",{name:"Play",exact:true}).click();
  const date=page.locator("#date"), before=await date.inputValue();
  await expect.poll(()=>date.inputValue()).not.toBe(before);
  expect(await span()).toBeCloseTo(fixed);
});
