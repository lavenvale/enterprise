import {expect,test} from "@playwright/test";

function markerFor(page,id){
  return page.getByTestId("network-plot").evaluate((el,key)=>{
    const t=el.data?.find(t=>t.customdata?.includes(key));
    if(!t)return null;
    const i=t.customdata.indexOf(key);
    return {shape:t.marker.symbol[i],color:t.marker.color[i]};
  },id);
}

test("a first documented outcome changes the defendant's marker on the ruling date",async({page})=>{
  await page.goto("/#tab=enterprises&day=1961-05-21&entity=dupont-historical&q=du%20pont");
  const panel=page.getByRole("region",{name:"Documented antitrust outcomes"});
  await expect.poll(()=>markerFor(page,"dupont-historical")).toMatchObject({shape:"circle"});
  await expect(panel).toHaveCount(0);
  await page.locator("#date").fill("1961-05-22");
  await expect.poll(()=>markerFor(page,"dupont-historical")).toEqual({shape:"diamond",color:"#a12c54"});
  await expect(panel).toContainText("Appellate ruling");
  await expect(panel.getByRole("link",{name:/du Pont/})).toHaveAttribute("href","https://www.govinfo.gov/content/pkg/USREPORTS-366/pdf/USREPORTS-366-316.pdf");
});

test("a new case joins the existing outcomes for a repeat defendant",async({page})=>{
  await page.goto("/#tab=enterprises&day=2025-12-04&entity=google&q=google");
  const panel=page.getByRole("region",{name:"Documented antitrust outcomes"});
  const search=panel.locator('a[href="https://www.justice.gov/atr/media/1421546/dl"]');
  await expect.poll(()=>markerFor(page,"google")).toMatchObject({shape:"diamond"});
  await expect(panel).toContainText("Epic Games");
  await expect(search).toHaveCount(0);
  await page.locator("#date").fill("2025-12-05");
  await expect(search).toBeVisible();
  await expect(panel).toContainText("Epic Games");
});
