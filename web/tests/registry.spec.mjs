import {expect,test} from "@playwright/test";

test("registry direct links reload state, filing report, page and reviewed ownership",async({page})=>{
  const citation="https://www.ohiosos.gov/businesses/";
  const report="mergers-consolidations";
  const ohio={state:"OH",name:"Ohio",directory:citation,count:2,sources:[
    {key:report,citation,rows:2,status:"official"},
  ],catalog:[]};
  const pennsylvania={state:"PA",name:"Pennsylvania",directory:"https://www.pa.gov/",count:0,sources:[],catalog:[]};
  const records={
    "index.json":{states:[ohio,pennsylvania],pages:{["OH:"+report]:["oh-01.json","oh-02.json"]},observed_count:2,browsable_count:2,claims:1,limitation:"Test observations."},
    "oh-01.json":[{record:"1",name:"First company",charter:"one"}],
    "oh-02.json":[{record:"2",name:"Second company",charter:"two"}],
    "ownership.json":{entities:["Parent","Subsidiary"],sources:[citation],claims:[[0,1,"ownership","2000-01-01",90,0,"Test source"]]},
  };
  await page.route("**/data/registry/*.json",async route=>{
    const name=new URL(route.request().url()).pathname.split("/").at(-1);
    await route.fulfill(records[name]?{json:records[name]}:{status:404});
  });
  await page.goto("/enterprises/registries/");
  await expect(page.getByRole("heading",{name:"State business registries"})).toBeVisible();
  const registry=page.getByRole("region",{name:"Registry evidence"});
  await expect(registry.getByRole("combobox",{name:"Registry state"})).toHaveValue("OH");
  await expect(registry.getByRole("table",{name:"State filing observations"})).toContainText("First company");
  await registry.getByRole("button",{name:"Next filing page"}).click();
  await registry.getByRole("button",{name:"Reviewed ownership claims"}).click();
  await expect(registry.getByRole("table",{name:"Reviewed dated corporate ownership"})).toContainText("Subsidiary");
  expect(new URL(page.url()).search).toBe("?state=OH&report=mergers-consolidations&page=2&ownership=show");
  await page.reload();
  await expect(registry.getByRole("table",{name:"State filing observations"})).toContainText("Second company");
  await expect(registry.getByRole("table",{name:"Reviewed dated corporate ownership"})).toBeVisible();
  await registry.getByRole("combobox",{name:"Registry state"}).selectOption("PA");
  await expect(registry.getByText(/row-level browsing is not included/)).toBeVisible();
});
