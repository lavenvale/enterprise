import {expect,test} from "@playwright/test";
import {readFileSync} from "node:fs";
const archive=JSON.parse(readFileSync(new URL("../public/data/archive.json",import.meta.url)));
test("ring legend shares calibration, scaling options, colors and dashed losses",async({page})=>{
  await page.goto("/#tab=enterprises&day="+archive.cutoff);
  const guide=page.getByRole("region",{name:"Financial ring guide"});
  await expect(guide.getByRole("heading",{name:"Financial ring sizes"})).toBeVisible();
  const config=page.getByRole("group",{name:"Plot configuration"});
  await expect(config.getByRole("checkbox",{name:"Names",exact:true})).toBeVisible();
  const scale=config.getByLabel("Radius scale");
  await expect(page.getByLabel("Radius scale")).toHaveCount(1);
  await expect(scale).toHaveValue("sqrt");
  await expect(guide.getByText(/Example diameters follow/)).toBeVisible();
  await expect(guide.getByRole("list",{name:"Revenue reference sizes"})).toContainText("$100B");
  await expect(guide.getByRole("list",{name:"Net income reference sizes"})).toContainText("$100M");
  await expect(guide.getByRole("list",{name:"Dated P/E reference sizes"})).toContainText("30×");
  await expect(guide.getByText(/Dashed net income means a loss/)).toBeVisible();
  const colors=async()=>await page.getByTestId("network-plot").evaluate(el=>Array.from(new Set((el.layout?.shapes??[])
    .filter(s=>s.type==="circle").map(s=>s.line.color.toLowerCase()))).sort());
  await expect.poll(colors).toEqual(["#315d78","#49633f","#634079"]);
  const radii=()=>guide.locator("circle").evaluateAll(circles=>circles.map(c=>Number(c.getAttribute("r"))));
  await expect.poll(async()=>(await radii())[0]).toBeGreaterThan(0);
  const examples=await radii();
  await page.locator("#date").fill("2023-02-03");
  await expect.poll(async()=>await page.getByTestId("network-plot").evaluate(el=>
    (el.layout?.shapes??[]).some(s=>s.type==="circle"&&s.line.color.toLowerCase()==="#49633f"&&s.line.dash==="dash"))).toBe(true);
  // The Gaussian extent may change the camera; numeric ring ratios stay calibrated.
  const nextExamples=await radii();
  for(const [i,value] of nextExamples.entries())expect(value/nextExamples[0]).toBeCloseTo(examples[i]/examples[0],8);
  const graph=page.getByTestId("network-plot");
  const shapeWidth=()=>graph.evaluate(el=>el.layout.shapes.find(s=>s.type==="circle"&&s.line.color.toLowerCase()==="#315d78").x1-
    el.layout.shapes.find(s=>s.type==="circle"&&s.line.color.toLowerCase()==="#315d78").x0);
  const sqrtWidth=await shapeWidth();
  await scale.selectOption("linear");
  await expect.poll(shapeWidth).toBeLessThan(sqrtWidth);
  await expect.poll(async()=>(await radii())[0]).toBeLessThan(nextExamples[0]);
  await scale.selectOption("log");
  await expect.poll(async()=>(await radii())[0]).toBeGreaterThan(nextExamples[0]);
  await expect(page).toHaveURL(/rings=log/);
  await page.reload();
  await expect(scale).toHaveValue("log");
  await page.locator("#date").fill("1776-01-01");
  await expect.poll(colors).toEqual([]);
});

test("issuer roster surfaces documented history without inventing P/E", async ({page}) => {
  await page.goto("/#tab=enterprises");
  await expect(page.getByRole("banner").getByRole("link",{name:"Repository",exact:true})).toHaveCount(0);
  await expect(page.getByRole("contentinfo").getByRole("link",{name:"Enterprise on GitHub"})).toHaveAttribute("href",/lavenvale\/enterprise/);
  await page.getByRole("button",{name:"Open issuer index"}).click();
  await page.getByRole("searchbox",{name:"Search by company, ticker, or CIK"}).fill("Valero");
  await page.getByRole("button",{name:/Valero Energy Corp/i}).first().click();
  const receipt=page.locator(".issuer-receipt");
  await expect(receipt.getByRole("heading",{name:/Valero Energy Corp/i})).toBeVisible();
  await expect(receipt.getByText(/documented backward paths/i)).toBeVisible();
  await expect(receipt.locator("dl").getByText("P/E",{exact:true}).locator("..")).toContainText("not checked");
  await page.getByRole("searchbox",{name:"Search by company, ticker, or CIK"}).fill("0000001750");
  await page.getByRole("button",{name:/AAR CORP/i}).first().click();
  await expect(receipt.getByRole("heading",{name:/AAR CORP/i})).toBeVisible();
  await expect(receipt.locator("dl").getByText("formation",{exact:true}).locator("..")).toContainText("not checked");
});
