import assert from "node:assert/strict";
import {test} from "node:test";
import {distinctNodeNames} from "../src/network-labels.mjs";

test("same ID is labeled once, but independently sourced namesakes stay distinct",()=>{
  const nodes=[{id:"a",name:"Acme",state:"NY"},{id:"a",name:"Acme",state:"NY"},
    {id:"b",name:"ACME",state:"DE"},{id:"c",name:"ACME",state:"DE"},
    {id:"unique",name:"Whole Foods Market",state:"TX"}];
  assert.deepEqual([...distinctNodeNames(nodes)],[
    ["a","Acme · NY"],["b","ACME · b"],["c","ACME · c"],["unique","Whole Foods Market"],
  ]);
});
