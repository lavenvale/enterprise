// The published snapshot contract, not the private ingestion or database schema.
export const ref=name=>({$ref:"#/components/schemas/Enterprise"+name});
export const str={type:"string"};
export const day={type:"string",format:"date",pattern:"^\\d{4}-\\d{2}-\\d{2}$"};
export const count={type:"integer",minimum:0};
export const arr=items=>({type:"array",items});
export const obj=(properties,required=Object.keys(properties))=>({type:"object",properties,required});
export const map=additionalProperties=>({type:"object",additionalProperties});
const num={type:"number"}, bool={type:"boolean"}, loose={type:"object"};
const maybeText={type:["string","null"]};
const fileToken={type:"string",pattern:"^[a-z0-9][a-z0-9._-]*[a-z0-9]$"};
const hex={type:"string",pattern:"^(?:[0-9a-f]{40}|[0-9a-f]{64})$"};
const sha256={type:"string",pattern:"^[0-9a-f]{64}$"};
const tuple=(...prefixItems)=>({type:"array",prefixItems,items:false,minItems:prefixItems.length});
const metricSeries=()=>obj(Object.fromEntries(["marketCap","revenue","pe","profit"].map(key=>[key,arr(ref("ConcentrationFrame"))])));
const calendar=obj({month:metricSeries(),year:metricSeries()});

const components={
  OpenAPI:obj({openapi:{const:"3.1.0"},info:loose,servers:arr(loose),paths:loose,components:loose}),
  Gallery:obj({version:{const:2},figures:arr(ref("GalleryFigure"))}),
  GalleryFigure:obj({id:str,group:str,title:str,source:str,caption:str,
    data:{type:"string",pattern:"^data/[a-z0-9-]+\\.json$"},kind:{enum:["network","series","scatter"]}}),
  Archive:obj({schema:{const:1},start:day,cutoff:day,revision:hex,
    coverage:loose,preview:bool,source:str,nodes:arr(ref("CompanyNode")),edges:arr(ref("Relationship")),scale:loose}),
  CompanyNode:obj({id:str,name:str,source_url:str,x:num,y:num,label_x:num,label_y:num,
    history:arr(obj({date:day,event:str,source_url:str,notes:str},["date","event"])),
    annual:arr(obj({as_of:day,period_end:day,currency:str,revenue:maybeText,profit:maybeText,revenue_source:maybeText,profit_source:maybeText},
      ["as_of","period_end"])),
    market_caps:arr(obj({as_of:day,market_date:day,market_cap:maybeText,market_basis:str,market_source:str,currency:str},
      ["as_of","market_date","market_cap"])),
    pe:arr(obj({date:day,pe_ratio:maybeText,source:str,symbol:str,ttm_eps:maybeText},["date","pe_ratio"])),
    earnings:arr(day),antitrust:arr(obj({date:day,outcome:str,case:str,case_id:str,source_url:str,notes:str},
      ["date","outcome"])),
  },["id","name","x","y","history","annual","pe","earnings"]),
  Relationship:obj({source:str,target:str,date:day,kind:str,source_url:str,notes:str},["source","target","date","kind"]),
  Population:obj({first_observations_per_day:map(map(map(count))),acquired_input_sha256:map({anyOf:[sha256,map(sha256),{type:"null"}]}),sec_forms:arr(str)}),
  Concentration:obj({schema:{enum:[1,2]},revision:hex,metrics:metricSeries(),
    calendar,estimatedCalendar:calendar,companyCoverage:map(loose),sectorLayout:ref("Concentration")},
    ["schema","revision","metrics","calendar"]),
  ConcentrationFrame:obj({day,count,total:count,fit:{anyOf:[ref("GaussianFit"),{type:"null"}]},reason:maybeText,
    period:str,partial:bool},["day","count","total","fit"]),
  GaussianFit:obj({x:num,y:num,major:num,minor:num,angle:num,count}),
  SectorBearings:obj({schema:{const:1},version:str,anchor:str,source:loose,order:arr(str),buyerLabels:map(str),
    sectors:map(obj({angle:num,buyerAmountsMillionsUSD:map({type:["number","null"]}),buyers:map(num),name:str},["angle","buyers","name"])),
    companies:map(arr(loose))}),
  RegistryIndex:obj({schema:{const:1},snapshot_date:day,states:arr(ref("RegistryState")),observed_count:count,browsable_count:count,
    pages:map(arr({type:"string",pattern:"^[a-z0-9-]+\\.json$"})),claims:count,completeness:loose,limitation:str},
    ["schema","snapshot_date","states","observed_count","browsable_count","pages"]),
  RegistryState:obj({state:{type:"string",pattern:"^[A-Z]{2}$"},name:str,count,directory:str,sources:arr(loose),catalog:arr(loose)}),
  RegistryPage:arr(ref("FilingObservation")),
  FilingObservation:obj({state:{type:"string",pattern:"^[A-Z]{2}$"},source:str,record:str,charter:str,name:str,type:str,
    date:str,filing:str,date_basis:str,status:str,other_charter:str},["state","source","record","charter","name"]),
  Ownership:obj({roots:arr(str),entities:map(str),sources:map(str),claims:arr(tuple(str,str,str,day,{type:["number","null"]},str,str))}),
  IssuerDirectory:obj({summary:loose,entries:arr(ref("IssuerPointer")),sectors:arr(loose)}),
  IssuerPointer:obj({id:str,name:str,cik:str,tickers:arr(str),reviewed:bool,shard:fileToken}),
  IssuerShard:map(ref("IssuerHistory")),
  IssuerHistory:obj({id:str,name:str,cik:str,tickers:arr(tuple(str,str)),ancestors:arr(tuple(str,count)),successors:arr(str),evidence:map({type:"array"}),
    gates:loose,roles:arr(str),todo:arr(str)},["id","name"]),
  Study:{oneOf:[ref("NetworkStudy"),ref("SeriesStudy"),ref("ScatterStudy")]},
  NetworkStudy:obj({kind:{const:"network"},column:str,cadence:{enum:["month","year + event"]},frames:arr(day),inputSha256:sha256}),
  SeriesStudy:obj({kind:{const:"series"},x:str,y:map(str),select:str,group:str,yTitle:str,
    frames:arr(tuple(str,arr(tuple({type:["number","string"]},arr({type:["number","null"]}),str,str,str,arr(str))))),
    inputSha256:sha256}),
  ScatterStudy:obj({kind:{const:"scatter"},x:str,y:str,label:str,group:str,xType:str,xTitle:str,yTitle:str,
    rows:arr(tuple(num,num,str,str)),inputSha256:sha256}),
};
export const schemas=Object.fromEntries(Object.entries(components).map(([key,value])=>["Enterprise"+key,value]));
