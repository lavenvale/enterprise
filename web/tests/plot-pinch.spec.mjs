import {expect,test} from "@playwright/test";

async function exercisePinch(page, context, plot) {
  await expect(plot.locator(".nsewdrag").first()).toBeAttached();
  const drag = plot.locator(".nsewdrag").first();
  await drag.scrollIntoViewIfNeeded();
  const box = await drag.boundingBox();
  const x = Math.round(box.x + box.width/2), y = Math.round(box.y+box.height/2);
  const stage = () => plot.evaluate(el => {
    const axis = el._fullLayout.xaxis;
    return {span:Math.abs(axis.r2l(axis.range[1])-axis.r2l(axis.range[0])),
      viewport:window.visualViewport.scale, y:window.scrollY};
  });
  const client = await context.newCDPSession(page);
  const point = (offset,id) => ({x:x+offset,y,id});
  const touch = (type, touchPoints=[]) => client.send("Input.dispatchTouchEvent",{type,touchPoints});
  const before = await stage();
  expect(before.span).toBeGreaterThan(0);
  await touch("touchStart",[point(-24,1)]);
  await touch("touchStart",[point(-24,1),point(24,2)]);
  await touch("touchMove",[point(-54,1),point(54,2)]);
  await touch("touchMove",[point(-70,1),point(70,2)]);
  await touch("touchEnd");
  await expect.poll(async()=>(await stage()).span).toBeLessThan(before.span*.64);
  const zoomed = await stage();
  expect(zoomed.viewport).toBe(before.viewport);
  expect(zoomed.y).toBe(before.y);
  await touch("touchStart",[point(-65,3),point(65,4)]);
  await touch("touchMove",[point(-35,3),point(35,4)]);
  await touch("touchEnd");
  await expect.poll(async()=>(await stage()).span).toBeGreaterThan(zoomed.span*1.3);
  expect((await stage()).viewport).toBe(before.viewport);
  await touch("touchStart",[point(0,5)]);
  for(let i=1;i<=6;i++) await touch("touchMove",[{x,y:y-i*15,id:5}]);
  await touch("touchEnd");
  await expect.poll(async()=>(await stage()).y).toBeGreaterThan(before.y);
  await client.detach();
}

test("two fingers zoom the network and study charts without zooming the page",async({page,context,isMobile})=>{
  test.skip(!isMobile,"Mobile touch input only");
  await page.goto("/#tab=enterprises");
  await exercisePinch(page,context,page.getByTestId("network-plot"));
  await page.goto("/#tab=studies");
  await page.getByRole("combobox",{name:"Study figure"}).selectOption("enterprise-firms");
  await exercisePinch(page,context,page.getByTestId("native-study-plot"));
});
