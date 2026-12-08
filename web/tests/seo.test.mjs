import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {describePublicPages,origin,publicSitemap,renderLanding} from "../scripts/seo.mjs";

const figures=JSON.parse(readFileSync(new URL("../scripts/gallery-sources.json",import.meta.url))).figures;
const pages=describePublicPages({version:2,figures});
const template=readFileSync(new URL("../index.html",import.meta.url),"utf8");

test("the sitemap contains only canonical HTML landing pages",()=>{
  const sitemap=publicSitemap(pages),links=[...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map(row=>row[1]);
  assert.deepEqual(links,[
    "/","/enterprises/issuers/","/enterprises/registries/","/sources/","/studies/enterprise-cluster/",
    "/studies/enterprise-firms/","/studies/enterprises-annual/","/studies/enterprises-monthly/","/studies/group-enterprises/",
  ].map(path=>origin+path));
  assert(!links.some(url=>/[?#]/.test(url)||/\/(?:data|raw|gallery)\//.test(url)||/\.(?:db|sqlite|csv|json)$/.test(url)));
  assert.equal(pages.find(page=>page.path==="/enterprises/network/").canonical,"/");
  assert.equal(pages.find(page=>page.path==="/enterprises/").canonical,"/");
  assert.equal(pages.find(page=>page.path==="/studies/").canonical,"/studies/enterprises-annual/");
});

test("declared plots expose distinct titles, description, social metadata and crawlable links",()=>{
  const page=pages.find(page=>page.path==="/studies/enterprises-monthly/");
  const html=renderLanding(template,page,pages);
  assert.match(html,/<title>Month by month \| Lavenvale Enterprise<\/title>/);
  assert.match(html,/<h1>Month by month<\/h1>/);
  assert.match(html,/<meta name="description" content="January 1776 to the archive cutoff\./);
  assert(html.includes('<meta property="og:url" content="'+origin+page.path+'">'));
  assert(html.includes('<link rel="canonical" href="'+origin+page.path+'">'));
  assert.match(html,/<a href="\/studies\/enterprises-annual\/">Year and event frames<\/a>/);
  assert.match(html,/<a href="\/sources\/">Enterprise sources and coverage<\/a>/);
  assert.doesNotMatch(html,/<a href="[^"]*(?:\/data\/|\/raw\/|\/gallery\/|\?)/);
  assert.doesNotMatch(html,/<!-- (?:SEO|LANDING) /);
  const special=renderLanding(template,{...page,heading:'R&D <sample>',description:'A "quoted" claim & context'},pages);
  assert.match(special, /<h1>R&amp;D &lt;sample&gt;<\/h1>/);
  assert.match(special, /content="A &quot;quoted&quot; claim &amp; context"/);
});

test("ordinary search is not blocked and AI crawlers have separate denial rules",()=>{
  const read=path=>readFileSync(new URL("../public/"+path,import.meta.url),"utf8");
  const robots=read("robots.txt");
  const [ordinary,ai]=robots.split(/\n\n/);
  assert.match(ordinary,/^User-agent: \*$/m);
  assert.doesNotMatch(ordinary,/^Disallow: \/$/m);
  for(const path of ["/data/","/raw/","/gallery/","/*.sqlite","/*.csv"])assert(ordinary.includes("Disallow: "+path));
  assert.match(ordinary,/Content-Signal: search=yes, ai-train=no, ai-input=no/);
  for(const name of ["GPTBot","OAI-SearchBot","ClaudeBot","Google-Extended"])assert(ai.includes("User-agent: "+name));
  assert.match(ai,/^Disallow: \/$/m);
  assert(robots.includes("Sitemap: "+origin+"/sitemap.xml"));
  assert.doesNotMatch(read("_headers").split("/data/*")[0],/noindex|nofollow/);
  assert.match(read("llms.txt"),/AI training and AI input are not permitted/);
});
