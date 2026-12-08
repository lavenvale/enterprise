import {expect,test} from "@playwright/test";

test("enterprise tray dividers open, close, and resize without reloading the plot",async({page},info)=>{
  await page.goto("/");
  const left=page.getByRole("separator",{name:"Directory divider"});
  const right=page.getByRole("separator",{name:"Evidence divider"});
  const directory=page.getByRole("complementary",{name:"Enterprise directory"});
  const evidence=page.getByRole("region",{name:"Enterprise evidence"});
  const plot=page.getByTestId("network-plot");
  await expect.poll(()=>plot.evaluate(el=>Boolean(el._fullLayout?.xaxis))).toBe(true);
  const url=page.url();
  if(info.project.name==="mobile"){
    await expect(left).toBeHidden();
    await expect(right).toBeHidden();
    await expect(directory).toBeVisible();
    await expect(evidence).toBeVisible();
    return;
  }
  await expect(left).toBeVisible();
  await expect(right).toBeVisible();
  const plotWidth=()=>plot.evaluate(el=>el._fullLayout.width);
  const initial=await plotWidth();
  await left.focus();
  await left.press("Enter");
  await expect(left).toBeFocused();
  await expect(directory).toBeHidden();
  await expect.poll(plotWidth).toBeGreaterThan(initial+200);
  await left.hover();
  await expect(directory).toBeVisible();
  await left.press("End");
  await expect(left).toHaveAttribute("aria-valuenow","324");
  await left.press("ArrowLeft");
  await expect(left).toHaveAttribute("aria-valuenow","316");
  await left.press("Home");
  await expect(left).toHaveAttribute("aria-valuenow","162");
  await right.scrollIntoViewIfNeeded();
  const grip=await right.boundingBox();
  const y=Math.max(5,grip.y+25),x=grip.x+grip.width/2;
  await page.mouse.move(x,y);
  await page.mouse.down();
  await page.mouse.move(x+44,y,{steps:5});
  await page.mouse.up();
  await expect(right).toHaveAttribute("aria-valuenow","244");
  await right.focus();
  await right.press("Escape");
  await expect(evidence).toBeHidden();
  await right.press("Space");
  await expect(evidence).toBeVisible();
  await expect(right).toHaveAttribute("aria-valuenow","244");
  await expect(page).toHaveURL(url);
});

test("opening a company restores the evidence tray after collapse",async({page},info)=>{
  test.skip(info.project.name==="mobile","The evidence tray is inline on the mobile layout");
  await page.goto("/");
  const right=page.getByRole("separator",{name:"Evidence divider"});
  const evidence=page.getByRole("region",{name:"Enterprise evidence"});
  await right.click();
  await expect(evidence).toBeHidden();
  const company=page.getByRole("complementary",{name:"Enterprise directory"}).locator("li button").first();
  await expect(company).toBeVisible();
  const name=(await company.textContent()).trim();
  await company.click();
  await expect(evidence).toBeVisible();
  expect(name).toContain(await evidence.getByRole("heading",{level:2}).textContent());
});
