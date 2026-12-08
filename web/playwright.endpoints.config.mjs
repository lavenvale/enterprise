import {defineConfig,devices} from "@playwright/test";

const chrome=process.env.PLAYWRIGHT_CHROME_EXECUTABLE;
const launchOptions=chrome?{executablePath:chrome}:undefined;
const phone=devices["Pixel 7"];
export default defineConfig({
  testDir:"./tests",testMatch:"**/public-surface.e2e.mjs",timeout:45_000,globalTimeout:720_000,workers:2,
  use:{baseURL:"http://127.0.0.1:4174",headless:true},
  webServer:{
    command:"npm run preview -- --mode endpoint-test --host 127.0.0.1 --port 4174 --strictPort",
    url:"http://127.0.0.1:4174",reuseExistingServer:false,
  },
  projects:[
    {name:"chrome-desktop",use:{...devices["Desktop Chrome"],userAgent:undefined,channel:"chrome",launchOptions}},
    {name:"chrome-phone",use:{...phone,userAgent:undefined,channel:"chrome",launchOptions}},
    {name:"firefox-desktop",use:{...devices["Desktop Firefox"],userAgent:undefined}},
    // Gecko does not support Playwright's isMobile option. Verify its real
    // responsive layout at the same CSS dimensions without claiming device emulation.
    {name:"firefox-phone",use:{...devices["Desktop Firefox"],viewport:phone.viewport,
      screen:phone.screen,deviceScaleFactor:phone.deviceScaleFactor,userAgent:undefined}},
  ],
});
