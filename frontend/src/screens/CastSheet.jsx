import { CAST, Character, castOf, tones } from "../cast.jsx";
import { Back } from "../ui.jsx";

const MOODS = ["calm", "wary", "angry", "furious", "smug", "beaten", "asleep"];
/* Ids nobody has drawn, to see what the frontend makes of them. Add ?try=landlord,hr,boss to the address for your own. */
const NEW = (new URLSearchParams(window.location.search).get("try") || "landlord,hr,tc,chacha,boss,auto,dost,sharma").split(",").filter(Boolean);

/** Every caller in every mood, for whoever is drawing them. Open the page at #cast. */
export default function CastSheet({ onBack }) {
  return (
    <main className="screen scroll sheet-page" style={tones("cream")}>
      <div className="top"><button className="round" aria-label="Back to all calls" onClick={onBack}><Back /></button><span className="tag">The cast</span></div>
      {[...Object.keys(CAST), ...NEW].map(id => (
        <section key={id}>
          <h2 className="display">{id}{castOf(id).food && <small> {castOf(id).food}</small>}</h2>
          <div className="strip">
            {MOODS.map((mood, i) => (
              <figure key={mood} style={tones(castOf(id).screen)}>
                <Character id={id} size={150} tall={170} eyes={84} mood={mood} heat={mood === "wary" ? 0.3 : mood === "angry" ? 0.6 : mood === "furious" ? 1 : 0} speaking={false} />
                <figcaption>{mood}</figcaption>
              </figure>
            ))}
            <figure style={tones(castOf(id).screen)} className="talking">
              <Character id={id} size={150} tall={170} eyes={84} speaking />
              <figcaption>talking</figcaption>
            </figure>
          </div>
        </section>
      ))}
    </main>
  );
}
