import { useId, useLayoutEffect, useRef } from "react";
import { bodyCanvas } from "./paint.js";

/*
 * The cast. Every caller is something to eat: a softly shaded body (painted in paint.js) inside a thick ink line,
 * with a live face drawn on top as SVG, so they can blink, look at your finger, talk with the real voice
 * and lose their temper.
 *
 * A caller with no entry here is not a problem: castOf() makes one up from their id (see newcomer below).
 * To draw one by hand, add an entry to CAST under the id used in backend/scenarios.py.
 * All numbers are in the character's own units: w wide, and as tall as you like (the shape runs off the bottom).
 */

export const INK = "#170a3d";
const CREAM = "#fff4d9";

const oval = (cx, cy, rx, ry, deg = 0) => {
  const a = (deg * Math.PI) / 180, X = rx * Math.cos(a), Y = rx * Math.sin(a);
  return `M${cx - X} ${cy - Y}A${rx} ${ry} ${deg} 1 1 ${cx + X} ${cy + Y}A${rx} ${ry} ${deg} 1 1 ${cx - X} ${cy - Y}Z`;
};
const Ink = ({ d, w = 8, colour = INK, ...rest }) => <path d={d} stroke={colour} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" fill="none" {...rest} />;
/** A filled piece with the same ink line as the body: a leaf, a lid, a hat. */
const Part = ({ d, fill, w = 10, ...rest }) => <path d={d} fill={fill} stroke={INK} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" {...rest} />;
const Bindi = ({ x, y, r = 10, colour = "#d1102f" }) => <circle cx={x} cy={y} r={r} fill={colour} />;
const Cheeks = ({ x, y, gap, colour, rx = 22, ry = 13 }) => <g fill={colour} opacity=".7"><ellipse cx={x - gap} cy={y} rx={rx} ry={ry} /><ellipse cx={x + gap} cy={y} rx={rx} ry={ry} /></g>;

/* Screen colours. bg fills the screen behind a caller, fg is the text on it. */
const SCREEN = {
  blue: { bg: "#2a22e8", fg: CREAM }, gold: { bg: "#ffb400", fg: INK }, mint: { bg: "#19c58b", fg: INK }, cream: { bg: CREAM, fg: INK },
  rani: { bg: "#e8115b", fg: CREAM }, ink: { bg: INK, fg: CREAM }, sky: { bg: "#8fd0ff", fg: INK }, tang: { bg: "#ff6a1f", fg: INK }, lilac: { bg: "#c9b9ff", fg: INK },
};
/** CSS variables for a screen in one of the colours above. The card is the dark panel that sits on it. */
export function tones(name) {
  const { bg, fg } = SCREEN[name] || SCREEN.blue, dark = name === "ink";
  return { "--bg": bg, "--fg": fg, "--card": dark ? CREAM : INK, "--card-fg": dark ? INK : CREAM, "--pop": dark ? "#e8115b" : "#ffb400" };
}

export const CAST = {
  /* Mehta, product manager: a samosa, permanently in hot oil. Crimped down one side, sweating, still in a tie. */
  pm: {
    food: "Samosa", w: 380, screen: "blue", colours: ["#f2a43c", "#b55f16", "#ffe3a6"],
    shape: "M0 1300V600C0 540 10 470 30 400C60 290 120 170 150 96C164 44 220 44 232 96" + "q49 20 22 65".repeat(6) + "C380 520 380 550 380 580V1300Z",
    face: { x: 188, y: 286, gap: 46, rx: 31, ry: 37, mouth: 372, m: 30 },
    inside: () => <>
      <Ink w={5} colour="#8f4a12" d="M254 161l-20 6M276 226l-20 6M298 291l-20 6M320 356l-20 6M342 421l-20 6M364 486l-20 6" />
      <g fill="#c9771f" opacity=".55"><circle cx="160" cy="176" r="9" /><circle cx="84" cy="430" r="12" /><circle cx="262" cy="452" r="8" /><circle cx="70" cy="560" r="8" /><circle cx="300" cy="600" r="11" /></g>
    </>,
    extras: () => <>
      <Ink w={9} colour="#fff" opacity=".65" d="M146 150L118 224" />
      <path className="sweat" d="M326 150c12 20 20 30 20 42a20 20 0 0 1-40 0c0-12 8-22 20-42z" fill="#8fd0ff" stroke={INK} strokeWidth="5" />
      <Part w={6} fill={CREAM} d="M126 446l62 40 62-40 14 34-76 44-76-44z" />
      <Part w={6} fill="#2a22e8" d="M188 484l26 34-18 150-8 14-8-14-18-150z" />
      <Part w={6} fill="#4caf3a" d="M292 528c18-14 44-6 46 14s-18 30-38 26s-24-28-8-40z" />
    </>,
  },
  /* Vikram, the founder: half an avocado. Good for you, he says. Thick skin, big seed, permanent smirk. */
  founder: {
    food: "Avocado", w: 380, screen: "gold", colours: ["#d3e56c", "#93b83a", "#f6fac4"],
    shape: "M0 1300V520C0 400 40 330 70 250C90 190 84 130 100 90C116 44 150 20 190 20S264 44 280 90C296 130 290 190 310 250C340 330 380 400 380 520V1300Z",
    face: { x: 190, y: 204, gap: 48, rx: 31, ry: 36, mouth: 288, m: 27 },
    calm: { mouth: "smirk", cock: true },
    inside: () => <>
      {/* the skin: the same outline, drawn thick and cut off at the edge */}
      <path d="M0 1300V520C0 400 40 330 70 250C90 190 84 130 100 90C116 44 150 20 190 20S264 44 280 90C296 130 290 190 310 250C340 330 380 400 380 520V1300Z" fill="none" stroke="#3f7d2c" strokeWidth="48" strokeLinejoin="round" />
      <circle cx="190" cy="486" r="116" fill="#eef5a8" opacity=".8" />
      <circle cx="190" cy="486" r="98" fill="#8a5a2e" stroke={INK} strokeWidth="9" />
      <Ink w={9} colour="#fff" opacity=".45" d="M134 452q14-36 48-44" />
      <Ink w={8} colour="#fff" opacity=".7" d="M124 124q6-30 28-46" />
    </>,
    extras: () => <Part w={7} fill="#6b4423" d="M176 26c-2-18 30-18 28 0z" />,
  },
  /* Mrs. Kapoor, the client: a cupcake. Three tiers of pink frosting, a cherry on top, pearls on the wrapper. */
  client: {
    food: "Cupcake", w: 440, screen: "mint", colours: ["#ff5c98", "#c21e63", "#ffd3e2"],
    shape: "M34 1300V392C6 384 0 350 0 330C0 290 28 268 60 262C44 232 60 196 104 186C100 150 136 118 180 122C190 96 250 96 260 122C304 118 340 150 336 186C380 196 396 232 380 262C412 268 440 290 440 330C440 350 434 384 406 392V1300Z",
    face: { x: 220, y: 238, gap: 72, rx: 37, ry: 42, mouth: 324, m: 32, lash: true },
    inside: () => <>
      <path d={"M-6 398" + "q28 34 56.5 0".repeat(8) + "V1300H-6Z"} fill="#ffc94d" stroke={INK} strokeWidth="8" strokeLinejoin="round" />
      <Ink w={6} colour="#d1941a" d="M70 446l14 860M130 452l10 860M190 454l4 860M250 454l-4 860M310 452l-10 860M370 446l-14 860" />
      <Ink w={6} colour="#c21e63" d="M58 270q26 18 50 20M382 270q-26 18-50 20" />
      <Ink w={9} colour="#ffe45c" d="M150 138l10 8M40 326l12 6M352 220l8-10" />
      <Ink w={9} colour="#7ee0ff" d="M288 136l-10 8M84 222l8 10M398 322l-12 8" />
      <Ink w={9} colour="#fff" d="M120 364l12-6M318 362l12 6" />
    </>,
    extras: () => <>
      <circle cx="220" cy="68" r="36" fill="#d1102f" stroke={INK} strokeWidth="9" />
      <Ink w={6} d="M224 34q10-24 34-26" /><Ink w={7} colour="#fff" opacity=".8" d="M200 58q6-12 18-14" />
      <Bindi x={220} y={156} r={10} colour="#7a0530" />
      <Cheeks x={220} y={298} gap={138} colour="#ffd0df" />
      <g fill={CREAM} stroke={INK} strokeWidth="4">{[-4, -3, -2, -1, 0, 1, 2, 3, 4].map(i => <circle key={i} cx={220 + i * 32} cy={476 - i * i * 3.2} r="12" />)}</g>
    </>,
  },
  /* Pandey ji, IT: a jalebi. Sweet, sticky, and he sends you round in circles. Half-shut eyes, a walrus moustache, an ID card. */
  it: {
    food: "Jalebi", w: 520, screen: "lilac", colours: ["#ff8a1f", "#cf4a08", "#ffd58a"], line: 9,
    // A stack of coils, one every 340 down, each piped a little unevenly; then the gaps between the loops, cut right through.
    shape: "M90 1500" + "a140 140 0 0 1 -62 -108a140 140 0 0 1 0 -124a140 140 0 0 1 62 -108".repeat(4) + "a140 140 0 0 1 108 -62a140 140 0 0 1 124 0a140 140 0 0 1 108 62" + "a140 140 0 0 1 62 108a140 140 0 0 1 0 124a140 140 0 0 1 -62 108".repeat(4) + "Z"
      + [0, 340, 680].map(d => `M326 ${450 + d}a155 155 0 0 0 61 -229a15 15 0 0 0 -25 17a125 125 0 0 1 -49 185a15 15 0 0 0 13 27zM106 ${324 + d}a155 155 0 0 0 154 141a15 15 0 0 0 0 -30a125 125 0 0 1 -125 -114a15 15 0 0 0 -29 3zM334 ${512 + d}a215 215 0 0 0 138 -239a14 14 0 0 0 -28 5a187 187 0 0 1 -120 208a14 14 0 0 0 10 26zM52 ${366 + d}a215 215 0 0 0 189 158a14 14 0 0 0 3 -28a187 187 0 0 1 -165 -138a14 14 0 0 0 -27 8zM74 ${202 + d}a215 215 0 0 0 -28 89a14 14 0 0 0 28 3a187 187 0 0 1 24 -78a14 14 0 0 0 -24 -14z`).join("")
      + "M338 176a155 155 0 0 0 -224 81a15 15 0 0 0 29 10a125 125 0 0 1 179 -65a15 15 0 0 0 16 -26zM446 202a215 215 0 0 0 -318 -61a14 14 0 0 0 17 22a187 187 0 0 1 277 53a14 14 0 0 0 24 -14z",
    face: { x: 260, y: 296, gap: 66, rx: 34, ry: 34, mouth: 378, m: 30, lid: 0.42, moustache: "walrus" },
    calm: { mouth: "none", tilt: 0, arch: 2, lift: 10 },
    inside: () => <>
      {[680, 340, 0].map(d => <g key={d} transform={`translate(0 ${d})`}>
        <Ink w={6} colour="#cf4a08" d={d ? "M370 224A140 140 0 1 1 150 224M430 203A201 201 0 1 1 90 203" : "M400 310A140 140 0 1 1 400 309M461 310A201 201 0 1 1 461 309"} />
        <Ink w={9} d="M426 488A243 243 0 0 1 94 488" />
      </g>)}
      <Ink w={11} colour="#fff" opacity=".8" d="M46 219A233 233 0 0 1 137 112M101 246A171 171 0 0 1 137 191" /><circle cx="169" cy="96" r="6" fill="#fff" opacity=".8" />
    </>,
    extras: () => <>
      <Ink w={6} d="M104 488l156 128 156-128" />
      <rect x="216" y="610" width="88" height="112" rx="12" fill={CREAM} stroke={INK} strokeWidth="6" />
      <circle cx="260" cy="650" r="16" fill="#ff8a1f" /><Ink w={5} d="M236 690h48M244 706h32" />
    </>,
  },
  /* Rohit, sales: a softy cone. A mango swirl on a waffle cone, a headset and a grin that never melts. */
  rep: {
    food: "Softy", w: 400, screen: "rani", colours: ["#ffd257", "#e0941a", "#fff6cf"],
    shape: "M200 1300L52 470V436C20 430 6 400 10 366C14 326 40 300 76 290C56 262 62 220 96 196C114 182 126 176 140 172C122 140 134 100 166 82C186 70 196 50 190 24C230 30 258 60 262 100C276 110 284 140 262 172C276 176 290 184 306 196C340 220 346 262 326 290C362 300 388 326 392 366C396 400 380 430 348 436V470Z",
    face: { x: 200, y: 262, gap: 48, rx: 32, ry: 37, mouth: 344, m: 36 },
    calm: { mouth: "grin" },
    inside: () => <>
      <path d="M0 438H400V1300H0Z" fill="#dc9a4e" />
      {[0, 1, 2, 3, 4, 5, 6, 7, 8].map(i => <Ink key={i} w={5} colour="#a8641f" d={`M${-180 + i * 70} 478l420 420M${580 - i * 70} 478l-420 420`} />)}
      <path d="M0 438H400V480H0Z" fill="#ecb672" /><Ink w={7} d="M30 480H370M30 438H370" />
      <Ink w={6} colour="#e0941a" d="M70 298q22 14 40 14M330 298q-22 14-40 14M152 178q48 14 96 0" />
      <Ink w={8} colour="#fff" opacity=".75" d="M196 46q12 8 20 22M90 232q4-14 14-22" />
    </>,
    extras: () => <>
      <Ink w={11} d="M62 250C62 110 338 110 338 250" />
      <rect x="40" y="226" width="34" height="76" rx="15" fill={INK} /><rect x="326" y="226" width="34" height="76" rx="15" fill={INK} />
      <Ink w={7} d="M56 296c-6 62 26 86 62 82" /><circle cx="124" cy="378" r="12" fill={INK} />
    </>,
  },
  /* Priya, telecaller: an ice lolly. Cool, sweet, already has one bite taken out of her, still on script. */
  agent: {
    food: "Ice lolly", w: 360, screen: "ink", colours: ["#6cc4ff", "#2a78d8", "#e6f6ff"],
    shape: "M146 1300V770H60C36 770 20 754 20 730V140C20 66 76 24 160 24H238A40 40 0 0 0 284 66A44 44 0 0 0 340 118V730C340 754 324 770 300 770H214V1300Z",
    face: { x: 180, y: 252, gap: 56, rx: 34, ry: 40, mouth: 342, m: 28, lash: true },
    inside: () => <>
      <path d={"M370 -10V152" + "q-47 36 -95 0".repeat(4) + "V-10Z"} fill="#ff7fae" stroke={INK} strokeWidth="8" strokeLinejoin="round" />
      <path d="M130 772H230V1310H130Z" fill="#f0d9a8" /><Ink w={7} d="M146 772H214" />
      <Ink w={11} colour="#fff" opacity=".6" d="M52 206v92" /><circle cx="52" cy="324" r="6" fill="#fff" opacity=".6" />
    </>,
    extras: () => <>
      <Cheeks x={180} y={308} gap={112} colour="#ff9db8" rx={18} ry={11} />
      <Ink w={10} d="M34 216C34 72 326 72 326 216" />
      <rect x="8" y="186" width="32" height="70" rx="14" fill={INK} /><circle cx="326" cy="218" r="11" fill={INK} />
      <Ink w={7} d="M24 252c-4 62 34 86 82 78" /><circle cx="112" cy="330" r="12" fill={INK} />
    </>,
  },
  /* Bua ji: cotton candy, buddhi ke baal. A huge pink cloud on a paper cone. Too sweet, and there is always more of it. */
  bua: {
    food: "Cotton candy", w: 480, screen: "sky", colours: ["#ff7ac8", "#c23f9e", "#ffdcf1"],
    shape: "M240 1300L150 640A75 75 0 0 1 70 560A80 80 0 0 1 48 430A85 85 0 0 1 60 290A85 85 0 0 1 120 170A76 76 0 0 1 210 84A58 58 0 0 1 300 76A68 68 0 0 1 384 150A86 86 0 0 1 432 280A90 90 0 0 1 436 430A88 88 0 0 1 400 570A66 66 0 0 1 330 640Z",
    face: { x: 240, y: 312, gap: 76, rx: 40, ry: 46, mouth: 404, m: 40, lash: true },
    calm: { mouth: "grin" },
    inside: () => <>
      <path d="M150 650L240 1300L330 650Z" fill={CREAM} />
      <Ink w={11} colour="#e8115b" d="M166 716l140 64M184 820l100 46M202 924l64 30" />
      <Ink w={7} colour="#e04fae" d="M84 236q18-30 48-28M354 196q30 8 42 34M70 520q-8-32 14-54M398 536q24-18 24-48M212 136q30-18 62-4M150 588q30 22 62 14M330 590q-28 20-60 10" />
    </>,
    extras: () => <>
      <Bindi x={240} y={234} r={14} />
      <Cheeks x={240} y={374} gap={160} colour="#ffe1f2" />
      <g className="dangle"><circle cx="26" cy="418" r="18" fill="#ffb400" stroke={INK} strokeWidth="5" /><circle cx="454" cy="418" r="18" fill="#ffb400" stroke={INK} strokeWidth="5" /></g>
      <circle cx="272" cy="364" r="8" fill="none" stroke="#ffb400" strokeWidth="5" />
    </>,
  },
  /* Mummy: a kairi, a raw green mango. Khatti. Says nothing, raises one eyebrow. */
  mummy: {
    food: "Kairi", w: 380, screen: "tang", colours: ["#7cc044", "#3c8726", "#dbf4a0"],
    shape: "M8 1300V380C8 200 40 84 130 52C166 40 196 44 214 58C240 48 268 56 292 78C350 128 372 230 372 400V1300Z",
    face: { x: 192, y: 202, gap: 58, rx: 34, ry: 38, mouth: 286, m: 26 },
    calm: { mouth: "flat", cock: true, tilt: 4, arch: 2, lift: 8 },
    inside: () => <>
      <ellipse cx="360" cy="500" rx="120" ry="200" fill="#f3d44c" opacity=".22" />
      <g fill="#e6f7b4" opacity=".9"><circle cx="60" cy="300" r="5" /><circle cx="86" cy="372" r="4" /><circle cx="44" cy="420" r="5" /><circle cx="322" cy="300" r="5" /><circle cx="300" cy="380" r="4" /><circle cx="338" cy="232" r="4" /><circle cx="120" cy="450" r="5" /><circle cx="250" cy="470" r="4" /><circle cx="280" cy="120" r="4" /></g>
      <Ink w={10} colour="#fff" opacity=".7" d="M58 178q12-44 50-66" />
    </>,
    extras: () => <>
      <Part w={7} fill="#2f8f3a" d="M224 36C256 6 320 6 350 32C320 62 260 64 224 36Z" /><Ink w={4} d="M234 36q54-12 106-4" />
      <Part w={6} fill="#6b4423" d="M204 60c-2-18 2-34 8-46l16 6c-6 12-8 26-6 42z" />
      <Bindi x={192} y={130} r={9} />
    </>,
  },
  /* Papa: a coconut. Hard and hairy on the outside, soft on the inside, and you only find that out after a crack. */
  papa: {
    food: "Coconut", w: 400, screen: "sky", colours: ["#9b6539", "#5b3315", "#dcab7e"],
    shape: "M0 1300V300C0 124 70 40 200 40S400 124 400 300V1300Z",
    face: { x: 200, y: 204, gap: 66, rx: 34, ry: 34, mouth: 318, m: 28, moustache: "neat", glasses: true, brow: 13 },
    calm: { mouth: "flat", tilt: 8, arch: 0, lift: 14 },
    inside: () => <>
      <Ink w={5} colour="#5b3315" opacity=".85" d="M40 236q-6 30 0 60M72 146q-14 22-18 48M330 190q16 20 22 46M364 290q6 30 0 62M122 96q-16 10-26 26M60 388q-4 40 2 80M342 410q6 40 0 80M150 440q-4 30 2 60M252 452q4 30-2 60M96 520q-4 30 2 60M300 540q4 30-2 60" />
      <Part w={7} fill="#fffaf0" d="M256 20L280 84L306 72L320 124L350 114L360 168L440 164V20Z" />
      <Ink w={5} d="M320 124l-14 14 10 8" />
    </>,
    extras: () => <Part w={7} fill="#7a4a22" d="M162 54l-8-36 26 22 8-34 14 34 26-24-6 40q-30-8-60-2z" />,
  },
  /* Kulkarni ma'am, maths professor: a tall slab with a tight bun, glasses low on the nose and a red pen. */
  teacher: {
    w: 300, screen: "gold", colours: ["#9a4fa0", "#4b1650", "#f0c9f0"],
    shape: "M0 1300V160Q0 76 84 76H216Q300 76 300 160V1300Z" + oval(150, 52, 46, 42),
    face: { x: 150, y: 200, gap: 52, rx: 29, ry: 33, mouth: 292, m: 24 },
    calm: { mouth: "flat", cock: true, tilt: 5, arch: 1, lift: 10 },
    extras: () => <>
      <Ink w={5} d="M150 96V122M126 44q24 -22 50 -2" />
      <g transform="rotate(-6 150 50)"><rect x="68" y="43" width="38" height="14" rx="5" fill="#e2132b" stroke={INK} strokeWidth="5" /><rect x="194" y="43" width="36" height="14" rx="3" fill="#e2132b" stroke={INK} strokeWidth="5" /><path d="M231 42v16l19 -8z" fill={INK} /></g>
      <Bindi x={150} y={142} r={8} />
      <g fill="none" stroke={INK} strokeWidth="7"><circle cx="98" cy="210" r="41" /><circle cx="202" cy="210" r="41" /><path d="M139 208q11 -9 22 0" /></g>
    </>,
  },
  /* Arya, your crush: soft and round, with a wave of hair and big bright eyes. */
  crush: {
    w: 380, screen: "mint", colours: ["#ff8577", "#c2362f", "#ffe1d8"],
    shape: "M0 1300V310C0 150 80 62 190 62S380 150 380 310V1300Z" + oval(236, 78, 104, 50, 14) + oval(112, 84, 62, 38, -24),
    face: { x: 190, y: 240, gap: 62, rx: 38, ry: 45, mouth: 334, m: 30 },
    extras: () => <>
      <Ink w={6} d="M150 60q60 -26 128 8M96 96q30 -24 66 -18" colour="#c2362f" />
      <Cheeks x={190} y={302} gap={106} colour="#ff4f6e" rx={21} ry={12} />
      <path d="M262 452c-14 -20 -44 -6 -34 20c6 16 22 26 36 38c12 -14 28 -26 32 -42c6 -26 -24 -38 -34 -16z" fill="#ff2e63" stroke={INK} strokeWidth="5" strokeLinejoin="round" />
    </>,
  },
  /* Sharma ji, the colleague who never leaves: a pear with a comb-over and a chai that is always full. */
  hoverer: {
    w: 440, screen: "blue", colours: ["#a9b534", "#56610b", "#eff4b8"],
    shape: "M0 1300V570C0 440 60 388 96 306C112 266 110 224 116 174C124 84 160 32 220 32S316 84 324 174C330 224 328 266 344 306C380 388 440 440 440 570V1300Z",
    face: { x: 220, y: 190, gap: 48, rx: 32, ry: 37, mouth: 276, m: 30 },
    calm: { mouth: "grin" },
    extras: () => <>
      <Ink w={6} d="M166 62q54 -24 112 0M156 84q64 -28 130 0" />
      <g className="steam" fill="none" stroke="#fff" strokeWidth="7" strokeLinecap="round"><path d="M316 416q-12 -14 0 -28t0 -28" /><path d="M346 416q12 -14 0 -28t0 -28" /></g>
      <path d="M296 436h70l-9 92q-2 12 -14 12h-24q-12 0 -14 -12z" fill="#fff4d9" stroke={INK} strokeWidth="6" strokeLinejoin="round" />
      <path d="M303 462h56l-6 62q-1 8 -9 8h-26q-8 0 -9 -8z" fill="#b5651d" />
    </>,
  },
  /* Rajesh, about to be let go: thin, wobbly, hopeful, and one tear away from a scene. */
  employee: {
    w: 300, screen: "tang", colours: ["#9db8ea", "#4763a6", "#f1f6ff"],
    shape: "M30 1300V640C30 540 10 450 24 340C36 240 30 196 44 146C60 76 104 36 160 36S262 76 272 156C282 236 268 306 276 406C284 506 270 566 270 646V1300Z",
    face: { x: 156, y: 186, gap: 49, rx: 35, ry: 42, mouth: 276, m: 24 },
    extras: () => <>
      <Ink w={6} d="M160 38c-4 -24 8 -36 26 -30" />
      <path className="sweat" d="M252 230c9 15 15 22 15 31a15 15 0 0 1 -30 0c0 -9 6 -16 15 -31z" fill="#8fd0ff" stroke={INK} strokeWidth="5" />
      <Ink w={6} d="M70 420l84 100 84 -100" />
      <g transform="rotate(-8 154 560)"><rect x="116" y="512" width="76" height="98" rx="10" fill="#fff4d9" stroke={INK} strokeWidth="6" /><circle cx="154" cy="546" r="14" fill="#9db8ea" /><Ink w={5} d="M132 582h44M138 596h32" /></g>
    </>,
  },
  /* Tanya, who runs the cool table: a sharp bob, sunglasses on her head, gold hoops, and a look. */
  queen: {
    w: 360, screen: "rani", colours: ["#d3b6ff", "#7a4fd1", "#f6eeff"],
    shape: "M0 1300V210C0 96 62 40 180 40S360 96 360 210V318L330 372V1300H30V372L0 318Z",
    face: { x: 180, y: 226, gap: 54, rx: 32, ry: 37, mouth: 316, m: 26, lash: true },
    calm: { mouth: "smirk", cock: true },
    inside: () => <path d="M-10 0H370V390L296 372V214C296 172 250 150 180 150S64 172 64 214V372L-10 390Z" fill={INK} />,
    extras: () => <>
      <g stroke="#ffb400" strokeWidth="6"><rect x="88" y="78" width="80" height="42" rx="18" fill="#3a2a66" /><rect x="192" y="78" width="80" height="42" rx="18" fill="#3a2a66" /><path d="M168 96h24" fill="none" /></g>
      <g fill="none" stroke="#ffb400" strokeWidth="7"><circle cx="40" cy="322" r="22" /><circle cx="320" cy="322" r="22" /></g>
    </>,
  },
  /* Kabir, your best friend: a beanbag in a backwards cap, with headphones and no plans to move. */
  friend: {
    w: 480, screen: "ink", colours: ["#a8d936", "#4d8a0a", "#f1fbc2"],
    shape: "M0 1300V440C0 270 110 170 240 170S480 270 480 440V1300Z" + oval(240, 190, 152, 78) + oval(404, 222, 78, 24, 10),
    face: { x: 240, y: 318, gap: 72, rx: 35, ry: 37, mouth: 404, m: 28, lid: 0.44 },
    calm: { mouth: "flat", tilt: 0, arch: 2, lift: 8 },
    inside: () => <>
      <path d={"M60 244C80 150 160 104 240 104S400 150 420 244Z" + oval(404, 222, 80, 26, 10)} fill="#ff6a1f" />
      <path d="M60 244H420" stroke={INK} strokeWidth="7" strokeLinecap="round" /><circle cx="240" cy="116" r="11" fill={INK} />
    </>,
    extras: () => <>
      <Ink w={25} d="M28 296C28 34 452 34 452 296" /><Ink w={12} d="M28 296C28 34 452 34 452 296" colour="#fff4d9" />
      <g fill="#fff4d9" stroke={INK} strokeWidth="7"><rect x="4" y="284" width="50" height="112" rx="23" /><rect x="426" y="284" width="50" height="112" rx="23" /></g>
    </>,
  },
  /* Jatin, host at a Bandra café on Christmas evening: a Santa hat, a bow tie and very little patience left. */
  host: {
    w: 340, screen: "sky", colours: ["#23855a", "#0b4029", "#bdf0d2"],
    shape: "M0 1300V200Q0 110 90 110H250Q340 110 340 200V1300Z",
    face: { x: 170, y: 238, gap: 56, rx: 32, ry: 36, mouth: 324, m: 26, lid: 0.24 },
    extras: () => <>
      <path d="M52 100C58 42 110 8 176 12C246 16 300 60 318 134C300 112 282 102 268 100Z" fill="#e2132b" stroke={INK} strokeWidth="6" strokeLinejoin="round" />
      <rect x="34" y="86" width="272" height="44" rx="22" fill="#fff" stroke={INK} strokeWidth="6" />
      <circle cx="318" cy="142" r="20" fill="#fff" stroke={INK} strokeWidth="6" />
      <path d="M170 420l-60 -32v64zM170 420l60 -32v64z" fill="#e2132b" stroke={INK} strokeWidth="6" strokeLinejoin="round" /><circle cx="170" cy="420" r="14" fill={INK} />
    </>,
  },
  /* Mr. Iyer, bank loan manager: a wide block with flat hair, half-rim glasses, a tie and a rate he likes. */
  banker: {
    w: 460, screen: "gold", colours: ["#7f9cbd", "#34506e", "#e5eff9"],
    shape: "M0 1300V124Q0 40 84 40H376Q460 40 460 124V1300Z",
    face: { x: 230, y: 232, gap: 76, rx: 35, ry: 35, mouth: 334, m: 28 },
    calm: { mouth: "flat", tilt: 3, arch: 0, lift: 24 },
    inside: () => <path d="M-10 0H470V100H250L236 118L222 100H-10Z" fill={INK} />,
    extras: () => <>
      <g stroke="#e5eff9" strokeWidth="5" strokeLinecap="round"><path d="M184 128h92M184 140h92M184 152h92" /></g><circle cx="230" cy="140" r="8" fill="#d1102f" />
      <Ink w={13} d="M106 196h96M258 196h96" /><Ink w={7} d="M202 200q28 -12 56 0" />
      <Ink w={5} d="M110 200v32q0 40 44 40t44 -40v-32M262 200v32q0 40 44 40t44 -40v-32" />
      <path d="M158 452l72 44 72 -44 16 38 -88 50 -88 -50z" fill="#fff4d9" />
      <path d="M230 496l30 38 -20 170 -10 16 -10 -16 -20 -170z" fill="#8a1740" />
    </>,
  },
  /* Deshmukh sir, exam invigilator: a tall bald pillar with bushy brows, a whistle and your chit in his hand. */
  invigilator: {
    w: 280, screen: "ink", colours: ["#c9a868", "#7a5a1f", "#f7edd0"],
    shape: "M0 1300V150C0 62 56 14 140 14S280 62 280 150V1300Z",
    face: { x: 140, y: 168, gap: 48, rx: 29, ry: 31, mouth: 264, m: 24, moustache: "neat", brow: 15 },
    calm: { mouth: "flat", tilt: 8, arch: 0, lift: 8 },
    inside: () => <g fill={INK}><ellipse cx="0" cy="172" rx="18" ry="40" /><ellipse cx="280" cy="172" rx="18" ry="40" /></g>,
    extras: () => <>
      <Ink w={7} d="M78 50q22 -18 50 -20" colour="#fff" />
      <Ink w={5} d="M48 336l92 96 92 -96" />
      <rect x="116" y="422" width="52" height="30" rx="10" fill="#ffb400" stroke={INK} strokeWidth="5" /><circle cx="168" cy="437" r="15" fill="#ffb400" stroke={INK} strokeWidth="5" />
      <g transform="rotate(12 222 540)"><rect x="192" y="504" width="60" height="70" rx="5" fill="#fff" stroke={INK} strokeWidth="5" /><Ink w={4} d="M204 522h36M204 537h36M204 552h22" /></g>
    </>,
  },
  /* Noor, your partner: long hair, a steady voice, and every message already read. */
  partner: {
    w: 420, screen: "lilac", colours: ["#3f8fd6", "#174a8a", "#d6e8fb"],
    shape: "M74 1300V690C30 690 0 650 0 600V370C0 160 90 46 210 46S420 160 420 370V600C420 650 390 690 346 690V1300Z",
    face: { x: 210, y: 262, gap: 62, rx: 34, ry: 38, mouth: 350, m: 26 },
    calm: { mouth: "flat", tilt: -8, arch: 3, lift: 10 },
    inside: () => <path d="M-10 0H430V700H346V336C346 232 312 142 252 110C150 130 74 214 74 336V700H-10Z" fill="#12234f" />,
    extras: () => <>
      <Ink w={5} d="M240 92C160 104 70 170 38 300V590M382 300V590" colour="#3556a8" />
      <g fill="#ffb400" stroke={INK} strokeWidth="4"><circle cx="72" cy="350" r="11" /><circle cx="348" cy="350" r="11" /></g>
    </>,
  },
};

/*
 * Callers nobody has drawn yet. Add a call in backend/scenarios.py and its cast shows up here on its own:
 * the id picks a body, a coat, a screen colour, hair and a few features, and picks the same ones every time.
 * Draw them properly later by adding an entry to CAST above.
 */
const BODIES = [
  { w: 340, shape: "M0 1300V190C0 70 70 20 170 20S340 70 340 190V1300Z", face: { x: 170, y: 190, gap: 56, rx: 34, ry: 38, mouth: 280, m: 28 } },
  { w: 400, shape: "M0 1300V110Q0 24 84 24H316Q400 24 400 110V1300Z", face: { x: 200, y: 190, gap: 64, rx: 35, ry: 36, mouth: 294, m: 28 } },
  { w: 440, shape: "M0 1300V350C0 170 90 60 220 60S440 170 440 350V1300Z", face: { x: 220, y: 240, gap: 72, rx: 37, ry: 42, mouth: 334, m: 32 } },
  { w: 360, shape: "M0 1300V470C0 380 26 300 44 170C58 60 100 8 180 8S302 60 316 170C334 300 360 380 360 470V1300Z", face: { x: 180, y: 172, gap: 50, rx: 36, ry: 42, mouth: 264, m: 30 } },
  { w: 420, shape: "M0 1300V180Q0 30 150 30H270Q420 30 420 180V1300Z", face: { x: 210, y: 200, gap: 68, rx: 36, ry: 40, mouth: 300, m: 30 } },
  { w: 400, shape: "M0 1300V540C0 450 40 390 70 310L128 118C146 54 170 16 200 16S254 54 272 118L330 310C360 390 400 450 400 540V1300Z", face: { x: 200, y: 252, gap: 45, rx: 32, ry: 38, mouth: 340, m: 34 } },
];
const COATS = [       // body colours, then the screens they stand out on
  [["#ff7a2e", "#bf3207", "#ffd6b0"], ["blue", "ink", "mint", "sky"]],
  [["#8f6bff", "#3d1bbf", "#e4dbff"], ["gold", "mint", "tang", "sky"]],
  [["#f0387a", "#a00840", "#ffc6da"], ["mint", "sky", "gold", "ink"]],
  [["#16a39a", "#065a60", "#b9f1e8"], ["lilac", "gold", "tang", "rani"]],
  [["#ffbf1f", "#cc6d00", "#fff3c4"], ["rani", "blue", "ink", "lilac"]],
  [["#7cc6ff", "#2462cf", "#e6f5ff"], ["ink", "rani", "tang", "blue"]],
  [["#3cb86a", "#126e38", "#cbf5d8"], ["tang", "lilac", "gold", "ink"]],
  [["#3d49dc", "#141a80", "#c3c9ff"], ["tang", "gold", "mint", "sky"]],
  [["#c64be0", "#6d1298", "#f5d2ff"], ["sky", "gold", "mint", "ink"]],
];
const MOUTHS = ["smile", "smile", "grin", "smirk", "flat"];

function newcomer(id) {
  let n = 2166136261;
  for (const ch of String(id)) n = Math.imul(n ^ ch.charCodeAt(0), 16777619) >>> 0;
  const roll = sides => {              // a fresh number each time, all of them decided by the id
    n = Math.imul(n ^ (n >>> 15), 2246822507) >>> 0;
    n = Math.imul(n ^ (n >>> 13), 3266489909) >>> 0;
    return ((n ^= n >>> 16) >>> 0) % sides;
  };
  const pick = list => list[roll(list.length)];
  const body = pick(BODIES), [colours, screens] = pick(COATS), f = body.face;
  const lash = roll(3) === 0, hair = roll(4), top = f.y - f.ry - 96;
  const face = { ...f, lash, glasses: roll(4) === 0, moustache: !lash && roll(3) === 0 ? "neat" : undefined };
  const bindi = lash && roll(2) === 0, cheeks = roll(2) === 0;
  return {
    w: body.w, colours, screen: pick(screens), face,
    shape: body.shape + (hair === 1 ? oval(f.x, Math.max(40, top + 30), 56, 56) : hair === 2 ? oval(f.x + 40, Math.max(34, top + 44), 74, 34, -16) : ""),
    calm: { mouth: pick(MOUTHS), cock: roll(5) === 0 },
    extras: () => <>
      {hair === 3 && <Ink w={6} d={`M${f.x - 46} ${top + 76}q46 -18 92 0M${f.x - 30} ${top + 56}q30 -12 60 0`} />}
      {bindi && <Bindi x={f.x} y={f.y - f.ry - 24} />}
      {cheeks && <Cheeks x={f.x} y={f.y + f.ry + 16} gap={f.gap + f.rx + 14} colour={colours[2]} rx={18} ry={11} />}
    </>,
  };
}

const made = new Map();
export function castOf(id) {
  if (!made.has(id)) {
    const who = CAST[id] || newcomer(id);
    made.set(id, { blink: -([...String(id)].reduce((n, ch) => n + ch.charCodeAt(0), 0) % 50) / 10, ...who, id: String(id) });
  }
  return made.get(id);
}
/* The screen colour for a call is its first caller's, unless the call is named here. Papa and Mummy call a lot. */
const SCENES = { gf: "gold", pc: "mint", smoking: "sky", doodh: "sky", flight: "lilac", comingout: "gold", leave: "mint", toilet: "rani", genshin: "tang" };
export const sceneOf = scenario => tones(SCENES[scenario.id] || castOf(scenario.cast[0].id).screen);

/* How a face is set for each mood. tilt: brows slope in (angry) or out (worried). eye: how open. look: where the pupils rest. */
const MOODS = {
  calm:    { eye: 1,    tilt: -5,  arch: 7, lift: 12, look: [0, 2],  mouth: "smile" },
  wary:    { eye: 0.9,  tilt: 7,   arch: 1, lift: 7,  look: [5, 1],  mouth: "flat", cock: true },
  angry:   { eye: 0.76, tilt: 17,  arch: 0, lift: 1,  look: [0, 4],  mouth: "frown" },
  furious: { eye: 0.62, tilt: 27,  arch: 0, lift: -6, look: [0, 5],  mouth: "teeth" },
  smug:    { eye: 0.7,  tilt: -8,  arch: 9, lift: 14, look: [-5, 3], mouth: "smirk" },
  beaten:  { eye: 1,    tilt: -19, arch: 3, lift: 10, look: [0, 10], mouth: "wobble" },
  asleep:  { eye: 0,    tilt: -4,  arch: 5, lift: 10, look: [0, 0],  mouth: "flat" },
};
/** The mood a caller is in for a given meter, 100 to 0. On a gentle call nobody gets angry: they get worried. */
export const moodFor = (meter, gentle) => (meter >= 62 ? "calm" : meter >= 38 ? "wary" : gentle ? "beaten" : meter >= 18 ? "angry" : "furious");
/** How far the red has risen, 0 (not at all) to 1 (to the top of the head). */
export const heatFor = (meter, gentle) => (gentle ? 0 : Math.max(0, Math.min(1, (60 - meter) / 52)));
const SEEING_RED = ["#e2132b", "#86040f", "#ffb7a6"];

function Eye({ x, y, rx, ry, look, open, lid, lash, side }) {
  const id = useId();
  if (!open) return <Ink w={rx * 0.24} d={`M${x - rx * 0.8} ${y}q${rx * 0.8} ${ry * 0.5} ${rx * 1.6} 0`} />;
  return (
    <g className="squint" style={{ transform: `scaleY(${open})`, transformOrigin: `${x}px ${y}px` }}>
      <g className="lids" style={{ transformOrigin: `${x}px ${y}px` }}>
        <clipPath id={id}><ellipse cx={x} cy={y} rx={rx} ry={ry} /></clipPath>
        {lash && <Ink w={5} d={`M${x + side * rx * 0.62} ${y - ry * 0.78}l${side * 12} -13M${x + side * rx * 0.9} ${y - ry * 0.42}l${side * 15} -8`} />}
        <ellipse cx={x} cy={y} rx={rx} ry={ry} fill="#fff" />
        <g clipPath={`url(#${id})`}>
          <g className="pupil" style={{ "--r": rx }}>
            <ellipse cx={x + look[0]} cy={y + look[1]} rx={rx * 0.55} ry={ry * 0.55} fill={INK} />
            <circle cx={x + look[0] + rx * 0.18} cy={y + look[1] - ry * 0.2} r={rx * 0.15} fill="#fff" />
          </g>
          {lid > 0 && <rect className="heavy" x={x - rx - 2} y={y - ry - 2} width={rx * 2 + 4} height={ry * 2 * lid + 2} />}
        </g>
        {lid > 0 && <Ink w={6} d={`M${x - rx} ${y - ry + ry * 2 * lid}h${rx * 2}`} />}
      </g>
    </g>
  );
}

function Mouth({ kind, x, y, m }) {
  if (kind === "none") return null;
  if (kind === "smile") return <Ink d={`M${x - m} ${y}Q${x} ${y + m * 0.78} ${x + m} ${y}`} />;
  if (kind === "flat") return <Ink d={`M${x - m * 0.8} ${y + 3}L${x + m * 0.8} ${y - 2}`} />;
  if (kind === "frown") return <Ink d={`M${x - m} ${y + m * 0.42}Q${x} ${y - m * 0.46} ${x + m} ${y + m * 0.42}`} />;
  if (kind === "smirk") return <Ink d={`M${x - m} ${y + 2}Q${x + m * 0.3} ${y + m * 0.74} ${x + m} ${y - m * 0.36}`} />;
  if (kind === "wobble") return <Ink d={`M${x - m} ${y + 4}q${m * 0.25} ${-m * 0.34} ${m * 0.5} 0t${m * 0.5} 0t${m * 0.5} 0t${m * 0.5} 0`} />;
  if (kind === "grin") return <>
    <path d={`M${x - m} ${y - 4}Q${x} ${y + m * 0.22} ${x + m} ${y - 4}Q${x + m * 0.86} ${y + m * 0.98} ${x} ${y + m * 0.98}T${x - m} ${y - 4}Z`} fill="#fff" stroke={INK} strokeWidth="7" strokeLinejoin="round" />
    <Ink w={4} d={`M${x - m * 0.7} ${y + m * 0.42}Q${x} ${y + m * 0.62} ${x + m * 0.7} ${y + m * 0.42}`} />
  </>;
  // teeth: gritted
  return <g className="grit">
    <rect x={x - m * 1.1} y={y - m * 0.4} width={m * 2.2} height={m * 0.95} rx={m * 0.3} fill="#fff" stroke={INK} strokeWidth="7" />
    <Ink w={4} d={`M${x - m * 1.05} ${y + m * 0.08}h${m * 2.1}M${x - m * 0.55} ${y - m * 0.36}v${m * 0.86}M${x} ${y - m * 0.36}v${m * 0.86}M${x + m * 0.55} ${y - m * 0.36}v${m * 0.86}`} />
  </g>;
}

function Face({ who, mood }) {
  const f = who.face, set = { ...MOODS[mood], ...(mood === "calm" ? who.calm : null) };
  const L = f.rx * 0.98, slope = Math.tan((set.tilt * Math.PI) / 180) * L, bw = f.brow || f.rx * 0.27;
  const brow = side => {
    const ex = f.x + side * f.gap, raised = set.cock && side > 0;
    const y0 = f.y - f.ry - set.lift - (raised ? 15 : 0), k = raised ? -slope * 0.4 - 4 : slope;
    return `M${ex + side * L} ${y0 - k}Q${ex} ${y0 - set.arch * 2 - (raised ? 12 : 0)} ${ex - side * L} ${y0 + k}`;
  };
  const speakY = f.mouth + (f.moustache === "walrus" ? 20 : 4);
  return (
    <g className="face" key={mood}>
      {[-1, 1].map(side => <Eye key={side} side={side} x={f.x + side * f.gap} y={f.y} rx={f.rx} ry={f.ry} look={set.look} open={set.eye} lid={mood === "calm" ? f.lid || 0 : 0} lash={f.lash} />)}
      {f.glasses && <g fill="none" stroke={INK} strokeWidth="10" className="specs">
        <rect x={f.x - f.gap - 50} y={f.y - 46} width="100" height="92" rx="24" /><rect x={f.x + f.gap - 50} y={f.y - 46} width="100" height="92" rx="24" />
        <path d={`M${f.x - f.gap + 50} ${f.y - 6}q${f.gap - 50} -12 ${(f.gap - 50) * 2} 0`} />
      </g>}
      <g className="brows"><Ink w={bw} d={brow(-1)} /><Ink w={bw} d={brow(1)} /></g>
      <g className="shut"><Mouth kind={set.mouth} x={f.x} y={f.mouth} m={f.m} /></g>
      <g className="lip" style={{ transformOrigin: `${f.x}px ${speakY}px` }}>
        <ellipse cx={f.x} cy={speakY} rx={f.m * 0.8} ry={f.m * 0.7} fill={INK} />
        <ellipse cx={f.x} cy={speakY + f.m * 0.4} rx={f.m * 0.48} ry={f.m * 0.28} fill="#ff5d7e" />
      </g>
      {f.moustache === "walrus" && <path className="tache" d={`M${f.x - 84} ${f.mouth - 2}C${f.x - 76} ${f.mouth - 46} ${f.x - 20} ${f.mouth - 50} ${f.x} ${f.mouth - 28}C${f.x + 20} ${f.mouth - 50} ${f.x + 76} ${f.mouth - 46} ${f.x + 84} ${f.mouth - 2}C${f.x + 54} ${f.mouth - 14} ${f.x + 24} ${f.mouth - 10} ${f.x} ${f.mouth - 2}C${f.x - 24} ${f.mouth - 10} ${f.x - 54} ${f.mouth - 14} ${f.x - 84} ${f.mouth - 2}Z`} fill={INK} />}
      {f.moustache === "neat" && <path className="tache" d={`M${f.x - 52} ${f.mouth - 22}Q${f.x - 26} ${f.mouth - 46} ${f.x} ${f.mouth - 34}Q${f.x + 26} ${f.mouth - 46} ${f.x + 52} ${f.mouth - 22}Q${f.x + 26} ${f.mouth - 20} ${f.x} ${f.mouth - 22}Q${f.x - 26} ${f.mouth - 20} ${f.x - 52} ${f.mouth - 22}Z`} fill={INK} stroke={INK} strokeWidth="6" strokeLinejoin="round" />}
      {mood === "furious" && <g className="steam" fill="none" stroke="#fff" strokeWidth="9" strokeLinecap="round">
        <path d={`M${f.x - f.gap - f.rx - 30} ${f.y - f.ry - 50}q-16 -18 0 -36t0 -36`} /><path d={`M${f.x + f.gap + f.rx + 30} ${f.y - f.ry - 50}q16 -18 0 -36t0 -36`} />
      </g>}
      {mood === "asleep" && <text className="zzz" x={f.x + f.gap + f.rx} y={f.y - f.ry - 22} fill={INK}>z</text>}
    </g>
  );
}

export const u = n => `calc(var(--u) * ${n})`;

/**
 * One caller. size is the width on screen and tall is how far down the body is drawn, both in --u units.
 * eyes, if given, is where the eye line should sit from the top of the parent, unless that would push the head out of it.
 */
export function Character({ id, size = 300, tall = 520, mood = "calm", heat = 0, speaking = false, state = "idle", eyes, className = "", style }) {
  const who = castOf(id), canvas = useRef(null), red = useRef(null), clip = useId();
  const k = size / who.w, rows = Math.ceil(tall / k), hot = heat > 0;

  useLayoutEffect(() => {
    const paint = (el, colours) => {
      const wide = el.offsetWidth || size;
      const ratio = Math.min(window.devicePixelRatio || 1, wide > 380 ? 1.5 : 2);      // a caller filling a laptop screen needs fewer dots per pixel
      const body = bodyCanvas(who, rows, Math.max(48, Math.round(wide * ratio)), ratio, colours);
      el.width = body.width; el.height = body.height;
      el.getContext("2d").drawImage(body, 0, 0);
    };
    const all = () => {
      paint(canvas.current);
      if (hot) paint(red.current, SEEING_RED);    // the same body in red, which rises from the feet as patience runs out
    };
    // Bodies far down a long page are painted when the player scrolls near them.
    const el = canvas.current;
    if (el.getBoundingClientRect().top < window.innerHeight + 300 || !window.IntersectionObserver) return all();
    const watch = new IntersectionObserver(seen => { if (seen.some(s => s.isIntersecting)) { watch.disconnect(); all(); } }, { root: el.closest(".scroll"), rootMargin: "400px" });
    watch.observe(el);
    return () => watch.disconnect();
  }, [who, rows, size, hot]);

  return (
    <div className={`char ${className}`} aria-hidden="true" data-who={id} data-mood={mood} data-state={state} data-speaking={speaking ? "" : undefined}
         style={{ width: u(size), height: u(rows * k), "--blink": `${who.blink}s`, "--lid": who.colours[0], ...(eyes != null && { top: u(Math.max(2, eyes - who.face.y * k)) }), ...style }}>
      <div className="lean">
        <canvas ref={canvas} />
        {hot && <canvas ref={red} className="red" style={{ "--rise": `${Math.round(84 - heat * 100)}%` }} />}
        <svg viewBox={`0 0 ${who.w} ${rows}`} fill="none">
          <clipPath id={clip}><path d={who.shape} /></clipPath>
          <g clipPath={`url(#${clip})`}>
            {who.inside?.()}
          </g>
          <clipPath id={clip + "b"}><rect x={-who.w} y={-600} width={who.w * 3} height={rows + 600} /></clipPath>
          <path d={who.shape} clipPath={`url(#${clip}b)`} stroke={INK} strokeWidth={who.line ?? who.w * 0.024} strokeLinejoin="round" fill="none" />
          {who.extras?.(who.face)}
          <Face who={who} mood={mood} />
        </svg>
      </div>
    </div>
  );
}
