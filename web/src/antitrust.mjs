export const ANTITRUST_LABELS={
  "dissolution-order":"Dissolution order",
  "consent-decree":"Court-approved consent decree",
  "district-court-judgment":"District-court judgment",
  "appellate-ruling":"Appellate ruling",
};

export function antitrustAt(entity,day){
  return (entity.antitrust??[]).filter(event=>Object.hasOwn(ANTITRUST_LABELS,event.outcome)&&event.date<=day
    && (!event.vacated_on||day<event.vacated_on)).slice().reverse();
}
