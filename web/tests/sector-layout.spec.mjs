import {test,expect} from "@playwright/test";

test("sector bearing layout shares its state and uses its own precomputed fit",async({page})=>{
  await page.goto("/enterprises/network/?day=2026-12-07");
  const layout=page.getByLabel("Layout",{exact:true});
  await expect(layout).toHaveValue("relationships");
  await expect(page.getByRole("slider",{name:"Maximum displayed standard deviations"})).toBeVisible();
  await layout.selectOption("sectors");
  const coverage=page.getByRole("region",{name:"Sector placement coverage"});
  await expect(coverage).toContainText(/[1-9][0-9]* of [1-9][0-9]* named companies placed/);
  await expect(coverage).toContainText(/2 mixed/);
  await expect(page.getByText("Fits the evidence-backed sector positions", {exact:false})).toHaveCount(1);
  await expect(page.getByRole("slider",{name:"Maximum displayed standard deviations"})).toBeEnabled();
  await expect(page.getByRole("link",{name:"2025 BEA buyer profiles"})).toHaveAttribute("href",/bea\.gov/);
  await page.getByRole("checkbox",{name:"Revenue mix"}).check();
  await expect(page).toHaveURL(/layout=sectors.*mixGlyph=on/);
  await expect(coverage).toContainText("not market share");
  await expect.poll(()=>page.getByTestId("network-plot").evaluate(el=>el.layout?.shapes?.filter(x=>x.type==="line").length??0)).toBeGreaterThan(0);
  await page.reload();
  await expect(page.getByLabel("Layout",{exact:true})).toHaveValue("sectors");
  await expect(page.getByRole("checkbox",{name:"Revenue mix"})).toBeChecked();
  await page.getByLabel("Layout",{exact:true}).selectOption("relationships");
  await expect(page.getByRole("slider",{name:"Maximum displayed standard deviations"})).toBeVisible();
});

test("historical view declines to backcast buyer profiles",async({page})=>{
  await page.goto("/enterprises/network/?day=2020-01-01&layout=sectors");
  await expect(page.getByRole("region",{name:"Sector placement coverage"})).toContainText(/0 of \d+ named companies placed/);
  await expect(page.getByText("No documented sector placement at this date",{exact:true})).toBeVisible();
  await expect(page.getByRole("slider",{name:"Maximum displayed standard deviations"})).toBeDisabled();
  await expect(page.getByRole("region",{name:"Sector placement coverage"})).toContainText("remain in the directory");
});
