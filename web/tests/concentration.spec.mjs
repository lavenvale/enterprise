import {expect,test} from "@playwright/test";

const layers=plot=>plot.evaluate(el=>(el.layout?.shapes??[]).filter(s=>s.name==="Company concentration").map(s=>s.path));

test("the enterprise graph draws, rotates, and switches its precomputed backdrop",async({page})=>{
  await page.goto("/#tab=enterprises&day=2026-12-07");
  const plot=page.getByTestId("network-plot");
  const controls=page.locator(".concentration-controls");
  await expect(controls.locator("summary")).toContainText("Revenue concentration");
  await expect.poll(async()=> (await layers(plot)).length).toBe(16);
  await expect.poll(async()=>plot.locator(".shapelayer path").count()).toBeGreaterThanOrEqual(16);
  const baseline=(await layers(plot))[0];
  await controls.locator("summary").click();
  const rotation=controls.getByRole("slider",{name:"Display rotation"});
  await rotation.fill("35");
  await expect.poll(async()=> (await layers(plot))[0]).not.toBe(baseline);
  await controls.getByRole("button",{name:"Reset to fitted angle"}).click();
  await expect.poll(async()=> (await layers(plot))[0]).toBe(baseline);

  const metric=controls.getByLabel("Fit metric");
  await metric.selectOption("profit");
  await expect(controls.locator("summary")).toContainText("Profit concentration");
  await expect.poll(async()=> (await layers(plot))[0]).not.toBe(baseline);
  await metric.selectOption("marketCap");
  await expect(controls).toContainText("Not enough verified market-cap observations");
  await expect.poll(async()=> (await layers(plot)).length).toBe(0);
  await expect(rotation).toBeDisabled();

  await metric.selectOption("revenue");
  await expect.poll(async()=> (await layers(plot))[0]).toBe(baseline);
  await controls.getByLabel("Show shading").uncheck();
  await expect.poll(async()=> (await layers(plot)).length).toBe(0);
});
