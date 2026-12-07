import {PLAYBACK_SPEEDS} from "./playback-speed.mjs";

export default function PlaybackSpeed({speed,onSpeed}){
  return <label className="playback-speed">Playback speed
    <select value={speed} onChange={event=>onSpeed(Number(event.target.value))}>
      {PLAYBACK_SPEEDS.map(rate=><option key={rate} value={rate}>{rate}×</option>)}
    </select>
  </label>;
}
