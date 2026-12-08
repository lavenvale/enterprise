import test from "node:test";
import assert from "node:assert/strict";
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
