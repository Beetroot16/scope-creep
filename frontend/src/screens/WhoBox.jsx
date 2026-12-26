import { WAYS, eitherOf, setSpokenTo, setThem, spokenTo, themOf, wayName } from "../me.js";

/** What a call still needs to know: "as" (how to speak to the player), "them" (who Arya is), or "" when it can begin. */
export const unknown = scenario => (!spokenTo() ? "as" : eitherOf(scenario) && !themOf(scenario) ? "them" : "");

/** One question, one tap. It takes the place of "Pick up" until it is answered. */
export default function WhoBox({ scenario, ask, onAnswer, onCancel }) {
  const them = ask === "them", who = eitherOf(scenario);
  const choices = them ? [["f", "A woman"], ["m", "A man"]] : WAYS;
  const pick = id => { if (them) setThem(scenario, id); else setSpokenTo(id); onAnswer(); };
  return (
    <div className="whobox" role="group" aria-labelledby="whobox-ask">
      <p id="whobox-ask"><b>{them ? `Who is ${who.name}?` : "How should callers talk to you?"}</b>{!them && " You can change it later."}</p>
      <div className="whobox-pick">
        {choices.map(([id, name, how]) => <button type="button" key={id} onClick={() => pick(id)}><b>{name}</b>{how && <small>{how}</small>}</button>)}
      </div>
      <button type="button" className="whobox-later" onClick={onCancel}>Not now</button>
    </div>
  );
}

/** The answers, in a line, with a way to change each. */
export function WhoLine({ scenario, onChange }) {
  const as = spokenTo(), who = eitherOf(scenario);
  return (
    <span className="wholine">
      {" "}{as === "n" ? "Callers keep it neutral with you." : `Callers talk to you as ${wayName(as)}.`} <button type="button" onClick={() => onChange("as")}>Change</button>
      {who && <> {who.name} is {wayName(themOf(scenario))}. <button type="button" onClick={() => onChange("them")}>Change</button></>}
    </span>
  );
}
