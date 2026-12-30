/**
 * Watch for the browser pausing the sound, as phones do when the microphone opens or another app takes over. Any state but
 * "running" is a pause, Safari's "interrupted" too. We try to resume by ourselves; only a tap is sure to work.
 *
 * onChange(running) is told at once, and first how it is now. onStuck(true) comes when it stays paused for patience() ms,
 * and onStuck(false) when it runs again. Returns a function that stops watching.
 */
export function watchSound(context, { onChange, onStuck, patience }) {
  let running = null, timer;
  const look = () => {
    const now = context.state === "running";
    if (!now) context.resume().catch(() => {});
    if (now === running) return;
    running = now;
    clearTimeout(timer);
    if (now) onStuck(false);
    else timer = setTimeout(() => onStuck(true), patience());
    onChange(now);
  };
  context.addEventListener("statechange", look);
  look();
  return () => { clearTimeout(timer); context.removeEventListener("statechange", look); };
}
