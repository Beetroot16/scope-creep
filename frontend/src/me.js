// How callers should speak to the player, and who the either-or characters are. Hindi needs to know: "kar rahe ho" or
// "kar rahi ho". The player says so once; it is never guessed from a name or a voice. Kept in this browser.
let AS, THEM;
export function setPreferenceOwner(owner) {
  AS = "scopecreep.as." + (owner || "signed-out");
  THEM = "scopecreep.them." + (owner || "signed-out");
}
setPreferenceOwner(null);

export const WAYS = [["f", "A woman", "ma'am, kar rahi ho"], ["m", "A man", "sir, kar rahe ho"], ["n", "Keep it neutral", "aap, no sir or ma'am"]];
export const wayName = as => ({ f: "a woman", m: "a man" })[as];

const held = {};      // private windows can refuse to store it: then it lasts until the page closes
const read = key => { try { return localStorage.getItem(key) ?? held[key] ?? ""; } catch { return held[key] || ""; } };
const write = (key, value) => { held[key] = value; try { localStorage.setItem(key, value); } catch { /* kept in memory */ } };

/** "f", "m", "n", or "" if they have not said. */
export const spokenTo = () => (WAYS.some(([id]) => id === read(AS)) ? read(AS) : "");
export const setSpokenTo = as => write(AS, as);

function people() { try { return JSON.parse(read(THEM) || "{}") || {}; } catch { return {}; } }
/** The character on this call who can be a woman or a man, if there is one. */
export const eitherOf = scenario => scenario.cast.find(c => c.either);
/** "f" or "m" for that character, or "" if the player has not said. */
export const themOf = scenario => { const c = eitherOf(scenario), them = c && people()[c.id]; return them === "f" || them === "m" ? them : ""; };
export const setThem = (scenario, them) => write(THEM, JSON.stringify({ ...people(), [eitherOf(scenario).id]: them }));
