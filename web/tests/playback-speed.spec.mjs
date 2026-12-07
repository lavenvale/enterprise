import {expect,test} from "@playwright/test";

async function assertRates(selector){
  await expect(selector).toHaveValue("1");
  await expect(selector.locator("option")).toHaveText(["0.5×","1×","1.5×","2×"]);
  for(const rate of ["0.5","1.5","2","1"]) {
    await selector.selectOption(rate);
    await expect(selector).toHaveValue(rate);
  }
}

test("enterprise player exposes the four selectable speeds and advances",async({page})=>{
  await page.goto("/#tab=enterprises&day=2026-09-01&cadence=month");
  const timeline=page.getByRole("region",{name:"Historical timeline"});
  await expect(timeline).toBeVisible();
  const speed=timeline.getByLabel("Playback speed");
  await assertRates(speed);
  await speed.selectOption("2");
  const date=timeline.locator("#date");
  const start=await date.inputValue();
  await timeline.getByRole("button",{name:"Play",exact:true}).click();
  await expect.poll(()=>date.inputValue()).not.toBe(start);
  await timeline.getByRole("button",{name:"Pause",exact:true}).click();
  await expect(timeline.getByRole("button",{name:"Play",exact:true})).toBeVisible();
});

test("animated studies expose independent speed controls",async({page})=>{
  await page.goto("/#tab=studies&figure=enterprises-monthly");
  const plot=page.getByRole("article",{name:"Month by month",exact:true});
  const speed=plot.getByLabel("Playback speed");
  await assertRates(speed);
  await speed.selectOption("1.5");
  await plot.getByRole("button",{name:"Play observations"}).click();
  await expect(plot.getByRole("slider",{name:"Select recorded observation"})).not.toHaveValue("0");
  await expect(plot.getByRole("button",{name:"Pause",exact:true})).toBeVisible();
  await plot.getByRole("button",{name:"Pause",exact:true}).click();
  await expect(plot.getByRole("button",{name:"Play observations"})).toBeVisible();
});
