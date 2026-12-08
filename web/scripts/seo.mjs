import {DEFAULT_FIGURE,groupPath} from "../src/routes.mjs";
import {publicPageRoutes} from "./public-surface.mjs";

export const origin="https://enterprise.lavenvale.com";
const brand="Lavenvale Enterprise";
const image="/lavenvale-organization-mark.png";
const alias={
  "/enterprises/":"/",
  "/enterprises/network/":"/",
  "/studies/":"/studies/"+DEFAULT_FIGURE+"/",
};
const landings={
  "/":{
    heading:"U.S. enterprise history",
    description:"Explore a source-linked atlas of United States companies, ownership, mergers, antitrust and markets, from 1776 to the latest documented observations.",
    text:"The enterprise network shows where company identities and dated relationships are supported by records. A gap in coverage is not evidence that a company did not exist.",
  },
  "/enterprises/issuers/":{
    heading:"U.S. issuer directory",
    description:"Browse source-linked public-company profiles and recorded financial observations in the Enterprise issuer directory.",
    text:"Issuers and financial observations are identified by their supporting records, with dates and coverage visible in the interactive directory.",
  },
  "/enterprises/registries/":{
    heading:"State business registries",
    description:"Compare reviewed U.S. state business registry evidence, available filing reports, coverage and documented ownership.",
    text:"Registry reports describe the records collected from each state. A filing is not necessarily a unique company, and coverage varies by jurisdiction.",
  },
  "/sources/":{
    heading:"Enterprise sources and coverage",
    description:"Read the sources and coverage behind the Enterprise atlas, including company filings, state registries and historical records.",
    text:"The atlas distinguishes original source observations from estimates and records the scope and limits of its evidence.",
  },
};

function escape(value){
  return value.replace(/[&<>"']/g,character=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[character]);
}

export function describePublicPages(gallery){
  const routes=publicPageRoutes(gallery);
  const pages=new Map(Object.entries(landings));
  const groups=new Map();
  for(const figure of gallery.figures){
    if(!figure.title?.trim()||!figure.caption?.trim())throw Error("Missing editorial metadata for "+figure.id);
    pages.set("/studies/"+figure.id+"/",{
      heading:figure.title,
      description:figure.caption,
      text:"An interactive enterprise research figure. The source notes explain the observations and their coverage.",
    });
    const path="/studies/"+groupPath(figure.group)+"/";
    groups.set(path,figure.group);
  }
  for(const [path,group] of groups)pages.set(path,{
    heading:group+" studies",
    description:"Compare the "+group.toLowerCase()+" research figures together, with direct links to each study and its scope.",
    text:"Open an individual figure to explore its observations or compare the figures in the interactive study gallery.",
  });
  return routes.map(path=>{
    const canonical=alias[path]??path, page=pages.get(canonical);
    if(!page)throw Error("Public route is missing SEO metadata: "+path);
    return {path,canonical,...page};
  });
}

export function publicSitemap(pages){
  const entries=pages.filter(({path,canonical})=>path===canonical)
    .map(({path})=>"  <url><loc>"+escape(origin+path)+"</loc></url>");
  return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+entries.join("\n")+"\n</urlset>\n";
}

export function renderLanding(template,page,pages){
  const title=page.heading+" | "+brand;
  const canonical=origin+page.canonical;
  const menu=pages.filter(({path,canonical})=>path===canonical&&path!==page.canonical)
    .map(({path,heading})=>'<li><a href="'+escape(path)+'">'+escape(heading)+'</a></li>').join("");
  const head=[
    '<meta name="robots" content="index, follow, noai, noimageai">',
    '<meta name="description" content="'+escape(page.description)+'">',
    '<link rel="canonical" href="'+escape(canonical)+'">',
    '<title>'+escape(title)+'</title>',
    ...Object.entries({
      "og:type":"website","og:site_name":brand,"og:title":title,"og:description":page.description,
      "og:url":canonical,"og:image":origin+image,"og:image:alt":"Lavenvale organization mark",
    }).map(([property,content])=>'<meta property="'+property+'" content="'+escape(content)+'">'),
    '<meta name="twitter:card" content="summary">',
  ].join("\n  ");
  const landing='<main class="main-layout" id="main-content"><p class="eyebrow">'+brand+'</p><h1>'+
    escape(page.heading)+'</h1><p>'+escape(page.description)+'</p><p>'+escape(page.text)+'</p>'+
    '<noscript><p>Enable JavaScript to use the interactive charts and filters.</p></noscript>'+
    (page.path==="/sources/"?'<p><a href="/openapi.json">Enterprise OpenAPI specification</a></p>':"")+
    '<h2>Explore Enterprise</h2><ul>'+menu+'</ul></main>';
  // The dev template is independently useful; production replaces only the declared regions.
  const ranges=[["SEO",head],["LANDING",landing]];
  let html=template;
  for(const [region,value] of ranges){
    const start="<!-- "+region+" start -->",end="<!-- "+region+" end -->";
    const first=html.indexOf(start),last=html.indexOf(end);
    if(first<0||last<first)throw Error("Missing static landing template region: "+region);
    html=html.slice(0,first)+value+html.slice(last+end.length);
  }
  return html;
}
