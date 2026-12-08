import {expect,test} from "@playwright/test";

for(const route of ["/","/registries/"]){
  test(`header and footer share their content width on ${route}`,async({page})=>{
    for(const width of [1440,375]){
      await page.setViewportSize({width,height:900});
      await page.goto(route);
      const header=page.locator(".site-header__inner");
      const footer=page.locator(".lavenvale-footer__inner");
      await expect(header.getByRole("navigation",{name:"Main views"})).toBeVisible();
      await expect(footer).toBeVisible();
      const [top,bottom,topBand,bottomBand]=await Promise.all([header.boundingBox(),footer.boundingBox(),page.locator(".site-header").boundingBox(),page.locator(".lavenvale-footer").boundingBox()]);
      expect(top.x).toBeCloseTo(bottom.x,1);
      expect(top.x+top.width).toBeCloseTo(bottom.x+bottom.width,1);
      for(const band of [topBand,bottomBand]){
        expect(band.x).toBe(0);
        expect(band.width).toBe(width);
      }
      const nav=await header.getByRole("navigation",{name:"Main views"}).boundingBox();
      expect(nav.x+nav.width).toBeLessThanOrEqual(width);
    }
  });
}
