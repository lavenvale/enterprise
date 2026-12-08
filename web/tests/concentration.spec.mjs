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
  const fitOptions=page.getByRole("group",{name:"Plot configuration"});
  const maxSigma=fitOptions.getByRole("slider",{name:/Maximum displayed standard deviations/});
  await expect(controls).not.toHaveAttribute("open","");
  await expect(maxSigma).toBeVisible();
  await expect(fitOptions.getByLabel("Fit metric")).toBeVisible();
  await controls.locator("summary").click();
  await expect(controls.getByLabel("Fitted standard deviations")).toContainText("Major σ");
  const sigma=controls.getByLabel("Show inner standard-deviation contours");
  await expect(sigma).toBeChecked();
  await expect.poll(()=>plot.evaluate(el=>(el.layout?.shapes??[]).filter(s=>s.name?.endsWith("concentration contour")).length)).toBe(5);
  const fitted=await controls.getByLabel("Fitted standard deviations").textContent();
  await expect(maxSigma).toHaveValue("3");
  await expect(maxSigma).toHaveAttribute("min","1");
  await expect(maxSigma).toHaveAttribute("max","4");
  await maxSigma.focus();
  await maxSigma.press("ArrowRight");
  await expect(maxSigma).toHaveValue("4");
  await expect.poll(()=>plot.evaluate(el=>(el.layout?.shapes??[]).filter(s=>s.name?.endsWith("concentration contour")).length)).toBe(7);
  await expect.poll(async()=> (await layers(plot))[0]).not.toBe(baseline);
  await expect(controls.getByLabel("Fitted standard deviations")).toHaveText(fitted);
  await expect(page).toHaveURL(/sigmaLimit=4/);
  await page.reload();
  await controls.locator("summary").click();
  await expect(maxSigma).toHaveValue("4");
  await maxSigma.fill("2");
  await expect.poll(()=>plot.evaluate(el=>(el.layout?.shapes??[]).filter(s=>s.name?.endsWith("concentration contour")).length)).toBe(3);
  await maxSigma.fill("3");
  await expect.poll(async()=> (await layers(plot))[0]).toBe(baseline);
  await sigma.uncheck();
  await expect(page).toHaveURL(/sigma=off/);
  await expect.poll(()=>plot.evaluate(el=>(el.layout?.shapes??[]).filter(s=>s.name?.endsWith("concentration contour")).length)).toBe(0);
  const axisGuides=()=>plot.evaluate(el=>el.layout.shapes.filter(s=>s.name?.endsWith(" concentration axis")));
  const originalAxes=await axisGuides();
  expect(originalAxes.length).toBeGreaterThan(0);
  await expect.poll(()=>plot.evaluate(el=>el.layout.shapes.some(s=>s.name==="Concentration cutoff"))).toBe(true);
  await controls.getByRole("slider",{name:"Display rotation"}).fill("35");
  await expect.poll(axisGuides).not.toEqual(originalAxes);
  await page.getByRole("button",{name:"Fit graph",exact:true}).click();
  await expect.poll(()=>plot.evaluate(el=>{
    const {xaxis:x,yaxis:y}=el._fullLayout;
    const ratio=Math.abs(x._length/(x.range[1]-x.range[0])/(y._length/(y.range[1]-y.range[0])));
    const cutoff=el.layout.shapes.find(s=>s.name==="Concentration cutoff");
    const inside=cutoff.path.match(/-?\d+\.\d+,-?\d+\.\d+/g).every(pair=>{
      const [xx,yy]=pair.split(",").map(Number);
      return xx>x.range[0]&&xx<x.range[1]&&yy>y.range[0]&&yy<y.range[1];
    });
    return Math.abs(ratio-1)<.001&&inside;
  })).toBe(true);
  await page.reload();
  await controls.locator("summary").click();
  await expect(sigma).not.toBeChecked();
  const rotation=controls.getByRole("slider",{name:"Display rotation"});
  await rotation.fill("35");
  await expect.poll(async()=> (await layers(plot))[0]).not.toBe(baseline);
  await controls.getByRole("button",{name:"Reset to fitted angle"}).click();
  await expect.poll(async()=> (await layers(plot))[0]).toBe(baseline);

  const metric=fitOptions.getByLabel("Fit metric");
  await metric.selectOption("profit");
  await expect(controls.locator("summary")).toContainText("Profit concentration");
  await expect.poll(async()=> (await layers(plot))[0]).not.toBe(baseline);
  await metric.selectOption("marketCap");
  await expect(controls).toContainText("Not enough verified market-cap observations");
  await expect.poll(async()=> (await layers(plot)).length).toBe(0);
  await expect(rotation).toBeDisabled();
  await expect(maxSigma).toBeDisabled();
  await expect(maxSigma).toHaveAccessibleDescription(/No fit is available for this metric and date/);

  await metric.selectOption("pe");
  await expect(controls).toContainText("Not enough eligible P/E observations");
  await metric.selectOption("revenue");
  await expect.poll(async()=> (await layers(plot))[0]).toBe(baseline);
  await controls.getByLabel("Fit evidence").selectOption("reconstructed");
  await expect(controls).toContainText("Estimates");
  await expect(controls).toContainText(/\d+ documented, \d+ estimated/);
  await expect(page).toHaveURL(/fitEvidence=reconstructed/);
  await controls.getByLabel("Show shading").uncheck();
  await expect.poll(async()=> (await layers(plot)).length).toBe(0);
});

test("documented market-cap fit appears only after the historical disclosure and expires",async({page})=>{
  const plot=page.getByTestId("network-plot");
  const controls=page.locator(".concentration-controls");
  for(const [day,degrees] of [["2007-12-04",0],["2007-12-05",16],["2007-12-31",16],["2008-01-01",0]]){
    await page.goto(`/#tab=enterprises&day=${day}&metric=marketCap`);
    await expect(controls.locator("summary")).toContainText("Market cap concentration");
    await expect.poll(()=>plot.evaluate(el=>Boolean(el._fullLayout?.xaxis))).toBe(true);
    await expect.poll(async()=> (await layers(plot)).length).toBe(degrees);
  }
});

test("the graph groups layout and fit settings with Names and Radius above the plot",async({page})=>{
  await page.goto("/");
  const config=page.getByRole("group",{name:"Plot configuration"});
  const plot=page.getByTestId("network-plot");
  const settings=[
    config.getByRole("checkbox",{name:"Names"}),
    config.getByRole("combobox",{name:"Radius scale"}),
    config.getByRole("combobox",{name:"Layout"}),
    config.getByRole("combobox",{name:"Fit metric"}),
    config.getByRole("slider",{name:"Maximum displayed standard deviations"}),
  ];
  await expect(plot).toBeVisible();
  const plotBox=await plot.boundingBox();
  for(const setting of settings){
    await expect(setting).toBeVisible();
    const box=await setting.boundingBox();
    expect(box.y+box.height).toBeLessThan(plotBox.y);
    expect(box.x+box.width).toBeLessThanOrEqual(page.viewportSize().width);
  }
  await expect(page.getByRole("slider",{name:"Maximum displayed standard deviations"})).toHaveCount(1);
  const cutoff=settings.at(-1);
  await cutoff.fill("4");
  await expect(page).toHaveURL(/sigmaLimit=4/);
  await page.reload();
  await expect(cutoff).toHaveValue("4");
  await settings[2].selectOption("sectors");
  await expect(config.getByRole("checkbox",{name:"Revenue mix"})).toBeVisible();
  await config.locator("summary").click();
  await expect(config.getByLabel("Fit evidence")).toBeVisible();
  await expect(config.getByLabel("Show shading")).toBeVisible();
  await expect(config.getByLabel("Show inner standard-deviation contours")).toBeVisible();
  await expect(config.getByLabel("Display rotation")).toBeVisible();
});
