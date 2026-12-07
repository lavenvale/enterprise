import assert from "node:assert/strict";
import {test} from "node:test";
import {antitrustAt} from "../src/antitrust.mjs";

test("adverse outcomes are dated, never inherited, and stop on vacatur",()=>{
  const decision={case_id:"judgment",date:"2002-11-12",outcome:"consent-decree",vacated_on:"2003-05-01"};
  const entity={antitrust:[{date:"1998-05-18",outcome:"complaint"},decision]};
  assert.deepEqual(antitrustAt(entity,"2002-11-11"),[]);
  assert.deepEqual(antitrustAt(entity,"2002-11-12"),[decision]);
  assert.deepEqual(antitrustAt(entity,"2003-05-01"),[]);
  assert.deepEqual(antitrustAt({id:"successor"},"2026-12-07"),[]);
});


test("appellate decisions are recognized without changing a defendant's other cases",()=>{
  const first={case_id:"licensing",date:"1995-08-21",outcome:"consent-decree"};
  const second={case_id:"appeal",date:"2001-06-28",outcome:"appellate-ruling"};
  const entity={antitrust:[first,second]};
  assert.deepEqual(antitrustAt(entity,"2001-06-27"),[first]);
  assert.deepEqual(antitrustAt(entity,"2001-06-28"),[second,first]);
});
