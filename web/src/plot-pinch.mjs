// Plotly's scrollZoom handles wheel events, not a two-touch gesture on iOS.
export function attachPlotPinch(plot, getPlotly) {
  let gesture, queued, frame = 0, running = false, disposed = false;
  function pump() {
    frame = 0;
    const p = getPlotly();
    if (disposed || running || !p || !queued) return;
    const patch = queued;
    queued = null;
    running = true;
    Promise.resolve().then(() => !disposed && p.relayout(plot, patch)).catch(() => {
      // A concurrent figure change can remove the axes during a gesture.
    }).finally(() => {
      running = false;
      if (!disposed && queued && !frame) frame = requestAnimationFrame(pump);
    });
  }
  function geometry(a, b) {
    return {x:(a.clientX+b.clientX)/2, y:(a.clientY+b.clientY)/2,
      distance:Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY)};
  }
  function begin(event) {
    if (event.touches.length === 1 && event.target.closest?.(".nsewdrag")) {
      // Do not let Plotly seize the first touch as a drag before the
      // second arrives. Leave the default intact for page scroll and taps.
      event.stopImmediatePropagation();
      return;
    }
    if (event.touches.length !== 2 || !getPlotly()) return;
    const [a,b] = event.touches;
    const rect = plot.getBoundingClientRect(), initial = geometry(a,b);
    if (initial.distance < 8) return;
    const f = plot._fullLayout;
    if (!f) return;
    const axes = [["xaxis","x",rect.left],["yaxis","y",rect.top]].flatMap(([key,dim,edge]) => {
      const axis = f[key];
      if (!axis || axis.fixedrange || !axis.range || !axis._length) return [];
      const date = axis.type === "date";
      const [low,high] = axis.range.map(value => date ? axis.r2l(value) : Number(value));
      const fraction = point => {
        const t = (point[dim] - edge - axis._offset) / axis._length;
        return dim === "x" ? t : 1-t;
      };
      const at = fraction(initial);
      return Number.isFinite(low) && Number.isFinite(high) && high !== low && at>=0 && at<=1
        ? [{key,axis,date,low,high,fraction,at}] : [];
    });
    if (!axes.length) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    gesture = {ids:[a.identifier,b.identifier],initial,axes};
  }
  function move(event) {
    if (!gesture) {
      begin(event);
      return;
    }
    if (event.touches.length !== 2) {gesture = null;return;}
    const [a,b] = gesture.ids.map(id=>Array.from(event.touches).find(t=>t.identifier===id));
    if (!a || !b) {gesture = null;return;}
    event.preventDefault();
    event.stopImmediatePropagation();
    const point = geometry(a,b);
    const scale = Math.min(16,Math.max(1/16,gesture.initial.distance/Math.max(8,point.distance)));
    const patch = {};
    for (const {key,axis,date,low,high,fraction,at} of gesture.axes) {
      const span = (high-low)*scale;
      const first = low+(high-low)*at-span*fraction(point);
      const next = [first,first+span];
      patch[key+".range"] = date ? next.map(value=>axis.l2r(value)) : next;
    }
    queued = patch;
    if (!frame && !running) frame = requestAnimationFrame(pump);
  }
  function end(event) {
    if (!gesture) return;
    gesture = null;
    if (event.cancelable) event.preventDefault();
    event.stopImmediatePropagation();
  }
  const events = {touchstart:begin,touchmove:move,touchend:end,touchcancel:end};
  for (const [name,handler] of Object.entries(events)) plot.addEventListener(name,handler,{capture:true,passive:false});
  return () => {
    disposed = true;
    if (frame) cancelAnimationFrame(frame);
    for (const [name,handler] of Object.entries(events)) plot.removeEventListener(name,handler,true);
  };
}
