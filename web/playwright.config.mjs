import {defineConfig, devices} from "@playwright/test";
const executablePath=process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE;
export default defineConfig({
  testDir:"./tests",
  testMatch:"*.spec.mjs",
  timeout:25000,
  use:{baseURL:"http://127.0.0.1:4173",headless:true,launchOptions:executablePath?{executablePath,args:["--no-sandbox"]}:{}},
  webServer:{command:"npm run preview -- --host 127.0.0.1 --port 4173 --strictPort",url:"http://127.0.0.1:4173",reuseExistingServer:!process.env.CI},
  projects:[{name:"desktop",use:{...devices["Desktop Chrome"]}},{name:"mobile",use:{...devices["Pixel 7"]}}],
});
