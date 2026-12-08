import test from "node:test";
import assert from "node:assert/strict";
import {buildConcentration} from "../scripts/export_concentration.mjs";
import {marketCapitalization} from "../src/model.mjs";

test("dated disclosures are usable only after publication and within their age window",()=>{
  const row={as_of:"2007-12-05",market_date:"2007-11-28",market_basis:"reported-rounded-millions"};
  const node={market_caps:[row]};
  for(const day of ["2007-11-30","2007-12-04","2008-01-01"]){
    assert.equal(marketCapitalization(node,day),undefined);
  }
  assert.equal(marketCapitalization(node,"2007-12-05"),row);
  assert.equal(marketCapitalization(node,"2007-12-31"),row);
  assert.equal(marketCapitalization({market_caps:[{...row,as_of:"2008-01-28"}]},"2008-01-28"),undefined);
  assert.equal(marketCapitalization({market_caps:[{as_of:"2007-12-05",market_date:"2007-11-28"}]},"2007-12-05"),undefined);
});

test("the exported fit expires at the start of the next disclosure month",()=>{
  const row={as_of:"2007-12-05",market_date:"2007-11-28",market_basis:"reported-rounded-millions",currency:"USD",market_cap:"100"};
  const archive={
    start:"2007-11-01",cutoff:"2008-02-01",revision:"test",edges:[],
    nodes:[[0,0],[1,0],[0,1]].map(([x,y],id)=>({
      id:String(id),x,y,annual:[],pe:[],earnings:[],market_caps:[row],history:[{date:"2007-11-01",event:"formation"}],
    })),
  };
  const {marketCap}=buildConcentration(archive).metrics;
  assert.equal(marketCap.find(r=>r.day==="2007-12-05").fit.count,3);
  assert.equal(marketCap.find(r=>r.day==="2008-01-01").fit,null);
});
