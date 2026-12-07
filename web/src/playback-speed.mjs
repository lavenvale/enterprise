// Scale the advancing frames, not the separately specified five-second end hold.
export const PLAYBACK_SPEEDS=[0.5,1,1.5,2];

export function playbackDelay({last=false,kind,cadence,speed=1}={}){
  if(last)return 5000;
  const base=kind==="congress"?1000:cadence==="month"?250:500;
  return Math.round(base/(PLAYBACK_SPEEDS.includes(speed)?speed:1));
}
