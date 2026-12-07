import assert from "node:assert/strict";
import {test} from "node:test";
import {PLAYBACK_SPEEDS,playbackDelay} from "../src/playback-speed.mjs";

test("all rates retain their calendar cadence and the fixed last-frame hold",()=>{
  assert.deepEqual(PLAYBACK_SPEEDS,[0.5,1,1.5,2]);
  for(const [kind,cadence,base] of [["congress",undefined,1000],["network","month",250],["network","year",500],["matrix",undefined,500]]){
    assert.equal(playbackDelay({kind,cadence}),base);
    for(const speed of PLAYBACK_SPEEDS){
      assert.equal(playbackDelay({kind,cadence,speed}),Math.round(base/speed));
      assert.equal(playbackDelay({last:true,kind,cadence,speed}),5000);
    }
  }
  assert.equal(playbackDelay({cadence:"month",speed:3}),250);
});
