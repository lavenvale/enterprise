import {defineConfig} from "vite";
export default defineConfig(({mode})=>({base:"/",appType:mode==="endpoint-test"?"mpa":"spa",build:{target:"es2022",chunkSizeWarningLimit:1200}}));
