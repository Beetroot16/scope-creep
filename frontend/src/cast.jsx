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
  /* Kulkarni ma'am, maths professor: a baingan. Glossy, firm, glasses low on the nose and a red pen through her cap. */
  teacher: {
    food: "Baingan", w: 330, screen: "gold", colours: ["#7a35a6", "#3a1158", "#c79be8"],
    shape: "M0 1300V400C0 276 30 204 64 150C92 106 124 78 165 78S238 106 266 150C300 204 330 276 330 400V1300Z",
    face: { x: 165, y: 216, gap: 56, rx: 31, ry: 35, mouth: 292, m: 25 },
    calm: { mouth: "flat", cock: true, tilt: 5, arch: 1, lift: 10 },
    extras: () => <>
      <g transform="rotate(-6 165 70)"><rect x="12" y="62" width="264" height="15" rx="5" fill="#e2132b" stroke={INK} strokeWidth="5" /><path d="M276 60v19l24 -9.5z" fill={INK} /></g>
      <Part fill="#2f8f46" w={7} d="M155 38C151 22 157 10 171 2L191 12C181 20 179 28 179 38Z" />
      <Part fill="#46b35a" w={8} d="M57 112C63 62 110 30 165 30S267 62 273 112L236 136L209 102L165 142L121 102L94 136Z" />
      <Ink w={5} colour="#1f6a32" d="M165 46V90M124 60q-18 12 -24 32M206 60q18 12 24 32" />
      <Ink w={9} colour="#fff" opacity=".5" d="M50 226q-14 44 -10 98" />
      <Bindi x={165} y={164} r={8} />
      <g fill="none" stroke={INK} strokeWidth="7"><circle cx="109" cy="226" r="44" /><circle cx="221" cy="226" r="44" /><path d="M153 224q12 -9 24 0" /></g>
    </>,
  },
  /* Arya, your crush: a strawberry. Sweet, bright-eyed, and not as easy to pick as it looks. */
  crush: {
    food: "Strawberry", w: 380, screen: "mint", colours: ["#ff6b7c", "#c2274a", "#ffd3d3"],
    shape: "M44 1300V682C14 582 0 462 0 312C0 162 72 66 190 66S380 162 380 312C380 462 366 582 336 682V1300Z",
    face: { x: 190, y: 236, gap: 62, rx: 38, ry: 45, mouth: 316, m: 30 },
    inside: () => <g fill="#ffe9a6" stroke={INK} strokeWidth="3">
      {[[52, 202], [30, 296], [70, 374], [328, 202], [350, 296], [310, 374], [130, 418], [250, 418], [190, 468], [72, 486], [308, 486], [130, 546], [250, 546], [190, 606]].map(([x, y]) => <ellipse key={x + "-" + y} cx={x} cy={y} rx="6" ry="10" />)}
    </g>,
    extras: () => {
      const leaf = (deg, long = 128, wide = 34) => <Part key={deg} fill="#3fae4f" w={8} transform={`rotate(${deg})`} d={`M0 0Q${long * 0.45} ${-wide} ${long} 0Q${long * 0.45} ${wide} 0 0Z`} />;
      return <>
        <g transform="translate(190 72)">
          {leaf(124, 78, 26)}{leaf(56, 78, 26)}{leaf(160, 136)}{leaf(20, 136)}{leaf(202, 118)}{leaf(-22, 118)}
          <Part fill="#2f8f46" w={7} d="M-12 4C-14 -24 -8 -46 4 -64L24 -54C16 -42 14 -24 14 4Z" />
        </g>
        <Ink w={9} colour="#fff" opacity=".6" d="M56 166q-22 36 -24 80" />
        <Cheeks x={190} y={296} gap={112} colour="#ffc4cf" rx={21} ry={12} />
      </>;
    },
  },
  /* Sharma ji, the colleague who never leaves: a cutting chai. Always full, always warm, always "ek aur baat". */
  hoverer: {
    food: "Cutting chai", w: 440, screen: "blue", colours: ["#cf7a2c", "#84400e", "#f6cf96"],
    shape: "M34 1300L2 126Q0 92 34 92H406Q440 92 438 126L406 1300Z",
    face: { x: 220, y: 282, gap: 62, rx: 36, ry: 40, mouth: 372, m: 34 },
    calm: { mouth: "grin" },
    inside: () => <>
      <Ink w={22} colour="#f3d9a8" d="M-20 190Q50 208 110 190Q170 172 220 190Q270 208 330 190Q390 172 460 190" />
      <Part fill="#e8f3f5" w={6} d="M-20 -20H460V178Q390 160 330 178Q270 196 220 178Q170 160 110 178Q50 196 -20 178Z" />
      <g stroke="#84400e" strokeWidth="6" strokeLinecap="round" opacity=".45"><path d="M84 480L98 1300M152 490L160 1300M220 494V1300M288 490L280 1300M356 480L342 1300" /></g>
      <Ink w={10} colour="#fff" opacity=".55" d="M46 214L58 430" />
    </>,
    extras: () => <>
      <g className="steam" fill="none" stroke="#fff" strokeWidth="8" strokeLinecap="round"><path d="M176 72q-14 -16 0 -32t0 -32" /><path d="M254 72q14 -16 0 -32t0 -32" /></g>
      <Ink w={6} d="M166 126q54 -22 112 0M156 148q64 -26 130 0" />
    </>,
  },
  /* Rajesh, about to be let go: an onion. Hopeful, layered, and one tear away from making everybody cry. */
  employee: {
    food: "Onion", w: 360, screen: "tang", colours: ["#c95fa6", "#7a1f5e", "#f8d2ea"],
    shape: "M0 1300V420C0 268 66 190 130 138C150 120 164 88 180 52C196 88 210 120 230 138C294 190 360 268 360 420V1300Z",
    face: { x: 180, y: 236, gap: 54, rx: 37, ry: 44, mouth: 316, m: 24 },
    inside: () => <g fill="none" stroke="#7a1f5e" strokeWidth="6" strokeLinecap="round" opacity=".5">
      <path d="M180 58C116 136 36 216 32 420V1300" /><path d="M180 58C244 136 324 216 328 420V1300" />
    </g>,
    extras: () => <>
      <Part fill="#5cc24a" w={7} d="M170 62C162 38 164 20 152 2C180 12 192 36 190 62Z" />
      <Part fill="#7bd45f" w={7} d="M188 64C194 40 206 26 226 16C224 40 214 54 202 68Z" />
      <Ink w={9} colour="#fff" opacity=".55" d="M108 180q-32 34 -44 86" />
      <path className="sweat" d="M294 278c9 15 15 22 15 31a15 15 0 0 1 -30 0c0 -9 6 -16 15 -31z" fill="#8fd0ff" stroke={INK} strokeWidth="5" />
      <path d="M64 292c6 10 10 15 10 21a10 10 0 0 1 -20 0c0 -6 4 -11 10 -21z" fill="#8fd0ff" stroke={INK} strokeWidth="4" />
      <Ink w={6} d="M90 436l90 100 90 -100" />
      <g transform="rotate(-8 180 576)"><rect x="142" y="528" width="76" height="98" rx="10" fill="#fff4d9" stroke={INK} strokeWidth="6" /><circle cx="180" cy="562" r="14" fill="#c95fa6" /><Ink w={5} d="M158 598h44M164 612h32" /></g>
    </>,
  },
  /* Tanya, who runs the cool table: a taro bubble tea. Sunglasses on the lid, gold hoops, and too cool to be stirred. */
  queen: {
    food: "Bubble tea", w: 360, screen: "rani", colours: ["#c7a6ff", "#7446cf", "#f4ecff"],
    shape: "M30 1300L2 160Q0 138 22 138H338Q360 138 358 160L330 1300Z",
    face: { x: 180, y: 240, gap: 54, rx: 32, ry: 37, mouth: 314, m: 26, lash: true },
    calm: { mouth: "smirk", cock: true },
    inside: () => <>
      <g fill="#2b1838" stroke={INK} strokeWidth="4">
        {[[58, 452], [118, 478], [180, 456], [240, 482], [300, 452], [84, 532], [146, 548], [208, 530], [270, 552], [52, 604], [114, 620], [178, 604], [240, 626], [298, 606], [84, 688], [150, 700], [214, 686], [276, 704]].map(([x, y]) => <circle key={x + "-" + y} cx={x} cy={y} r="22" />)}
      </g>
      <g fill="#fff" opacity=".5">{[[50, 444], [110, 470], [172, 448], [232, 474], [292, 444], [76, 524], [138, 540], [200, 522], [262, 544]].map(([x, y]) => <circle key={x + "-" + y} cx={x} cy={y} r="5" />)}</g>
      <Ink w={9} colour="#fff" opacity=".55" d="M34 188L44 388" />
    </>,
    extras: () => <>
      <Part fill="#ff7ab0" w={7} d="M210 130L246 2L278 10L242 138Z" />
      <Part fill="#f7f1ff" fillOpacity=".82" w={8} d="M12 138C12 70 84 36 180 36S348 70 348 138Z" />
      <rect x="-6" y="126" width="372" height="30" rx="14" fill="#fff" stroke={INK} strokeWidth="8" />
      <Ink w={8} colour="#fff" d="M44 106q12 -30 44 -44" />
      <g stroke={INK} strokeWidth="14" fill="none"><rect x="94" y="72" width="76" height="40" rx="17" /><rect x="190" y="72" width="76" height="40" rx="17" /></g>
      <g stroke="#ffb400" strokeWidth="6"><rect x="94" y="72" width="76" height="40" rx="17" fill="#3a2a66" /><rect x="190" y="72" width="76" height="40" rx="17" fill="#3a2a66" /><path d="M170 90h20" fill="none" /></g>
      <g className="dangle" fill="none"><g stroke={INK} strokeWidth="13"><circle cx="4" cy="286" r="22" /><circle cx="356" cy="286" r="22" /></g><g stroke="#ffb400" strokeWidth="6"><circle cx="4" cy="286" r="22" /><circle cx="356" cy="286" r="22" /></g></g>
    </>,
  },
  /* Reeva, queen of the table: a macaron tower. Perfect shell, pearls, gold leaf, and she cracks nobody a real smile. */
  reeva: {
    food: "Macaron", w: 420, screen: "lilac", colours: ["#4fc7b4", "#17796c", "#d2fff5"],
    shape: "M0 330C0 150 90 56 210 56S420 150 420 330Q424 366 398 378V424Q424 436 420 474V730Q424 766 398 778V824Q424 836 420 874V2400H0V874Q-4 836 22 824V778Q-4 766 0 730V474Q-4 436 22 424V378Q-4 366 0 330Z",
    face: { x: 210, y: 208, gap: 68, rx: 35, ry: 37, mouth: 292, m: 28, lid: 0.3, lash: true },
    calm: { mouth: "smirk", cock: true },
    inside: () => <>
      {[0, 400, 800, 1200].map(d => <g key={d} transform={`translate(0 ${d})`}>
        <rect x="-10" y="372" width="440" height="58" fill={CREAM} />
        <path d={"M-14 348" + "q14 30 28 0".repeat(16) + "V322H-14Z"} fill="#2fa392" stroke={INK} strokeWidth="6" strokeLinejoin="round" />
        <path d={"M-14 454" + "q14 -30 28 0".repeat(16) + "V480H-14Z"} fill="#2fa392" stroke={INK} strokeWidth="6" strokeLinejoin="round" />
      </g>)}
      <Ink w={11} colour="#fff" opacity=".6" d="M48 214q20 -70 78 -102" />
    </>,
    extras: () => <>
      <g fill="#ffc21a" stroke={INK} strokeWidth="5" strokeLinejoin="round"><path d="M270 82l26 -14 20 18 -14 22 -30 -4z" /><path d="M330 116l16 -4 8 16 -16 8z" /><path d="M248 104l12 -2 2 12 -12 2z" /></g>
      <g fill="#fff" stroke={INK} strokeWidth="5">{[-4, -3, -2, -1, 0, 1, 2, 3, 4].map(i => <circle key={i} cx={210 + i * 38} cy={556 - i * i * 4} r="17" />)}</g>
      <g className="dangle" fill="#fff" stroke={INK} strokeWidth="6"><circle cx="16" cy="268" r="17" /><circle cx="404" cy="268" r="17" /></g>
    </>,
  },
  /* Gunjan, second in command: a tub of popcorn. So full of secrets that they keep popping out of the top. */
  gunjan: {
    food: "Popcorn", w: 400, screen: "blue", colours: ["#ffe28a", "#d99a1c", "#fff8dc"],
    shape: "M54 2400L6 214C-14 176 14 132 56 134C50 82 108 54 146 80C160 28 236 26 254 78C296 50 352 84 344 134C388 132 414 176 394 214L346 2400Z",
    face: { x: 200, y: 316, gap: 64, rx: 36, ry: 41, mouth: 406, m: 28, lash: true },
    calm: { mouth: "grin", tilt: -12, lift: 18 },
    inside: () => <>
      <path d="M-10 214H410V2400H-10Z" fill={CREAM} />
      <g fill="#35b8e8">{[20, 134, 248, 362].map(x => <path key={x} d={`M${x} 214h50l${(200 - x - 25) * 0.25} 2190h-38z`} />)}</g>
      <Ink w={6} colour="#d99a1c" d="M60 140q24 6 32 28M150 86q-8 30 14 46M250 84q10 28 -12 48M340 140q-26 2 -34 26M196 128q10 18 0 36M112 124q14 4 18 18M288 124q-14 4 -18 18" />
      <Ink w={9} d="M-10 214H410" />
    </>,
    extras: () => <>
      <Part fill="#fff3c0" w={7} d="M306 40c-14 -20 12 -40 26 -22c18 -14 40 8 26 26c10 20 -16 34 -28 18c-18 10 -36 -8 -24 -22z" />
      <Part fill="#fff3c0" w={7} d="M62 66c-12 -16 8 -34 22 -20c16 -12 34 8 22 22c8 18 -14 28 -24 16c-16 8 -30 -6 -20 -18z" />
      <Cheeks x={200} y={376} gap={126} colour="#ffb08a" />
      <g className="dangle" fill="none"><g stroke={INK} strokeWidth="13"><circle cx="14" cy="372" r="20" /><circle cx="386" cy="372" r="20" /></g><g stroke="#ffb400" strokeWidth="6"><circle cx="14" cy="372" r="20" /><circle cx="386" cy="372" r="20" /></g></g>
    </>,
  },
  /* Kuhu: a marshmallow. Soft all the way through, and looking at something nobody else can see. */
  kuhu: {
    food: "Marshmallow", w: 390, screen: "blue", colours: ["#ffd3e6", "#e08fb8", "#ffffff"],
    shape: "M0 2400V140C0 60 60 34 195 34S390 60 390 140V2400Z",
    face: { x: 195, y: 210, gap: 70, rx: 39, ry: 45, mouth: 306, m: 26, lash: true },
    calm: { mouth: "smile", tilt: -9, arch: 10, lift: 20, look: [7, -13] },
    inside: () => <>
      <g fill="none" stroke="#fff" strokeWidth="34" opacity=".75">{[430, 580, 730, 880, 1030, 1180, 1330, 1480, 1630].map(y => <path key={y} d={`M-20 ${y + 60}Q195 ${y + 70} 410 ${y - 40}`} />)}</g>
      <Ink w={6} colour="#e08fb8" opacity=".7" d="M20 116Q195 168 370 116" />
      <Ink w={11} colour="#fff" opacity=".9" d="M36 250V176" />
    </>,
    extras: () => <>
      <Cheeks x={195} y={278} gap={132} colour="#ff9cc4" rx={26} ry={16} />
      <g transform="translate(306 74)" stroke={INK} strokeWidth="6">{[0, 72, 144, 216, 288].map(a => <ellipse key={a} cx="0" cy="-24" rx="15" ry="20" fill="#fff" transform={`rotate(${a})`} />)}<circle r="13" fill="#ffc21a" /></g>
    </>,
  },
  /* Kabir, your best friend: a potato. A couch potato, in a backwards cap, with headphones and no plans to move. */
  friend: {
    food: "Potato", w: 480, screen: "ink", colours: ["#cfa15c", "#85561c", "#f4dfae"],
    shape: "M22 1300V720C4 650 0 560 6 480C12 396 30 344 58 296C90 240 134 196 196 180C252 166 318 168 368 196C420 226 450 284 462 338C474 392 480 440 478 510C472 590 480 650 458 720V1300Z",
    face: { x: 240, y: 342, gap: 72, rx: 37, ry: 39, mouth: 430, m: 30, lid: 0.44 },
    calm: { mouth: "flat", tilt: 0, arch: 2, lift: 8 },
    inside: () => <>
      <g fill="#9c6a2c" stroke="#6b4415" strokeWidth="3"><ellipse cx="100" cy="292" rx="15" ry="9" /><ellipse cx="398" cy="304" rx="13" ry="8" /><ellipse cx="88" cy="452" rx="17" ry="10" /><ellipse cx="392" cy="470" rx="15" ry="9" /><ellipse cx="150" cy="520" rx="13" ry="8" /><ellipse cx="338" cy="548" rx="17" ry="10" /><ellipse cx="236" cy="604" rx="13" ry="8" /><ellipse cx="70" cy="612" rx="14" ry="9" /><ellipse cx="412" cy="640" rx="13" ry="8" /></g>
      <g fill="#85561c" opacity=".7"><circle cx="150" cy="420" r="4" /><circle cx="168" cy="436" r="3" /><circle cx="330" cy="418" r="4" /><circle cx="312" cy="438" r="3" /><circle cx="240" cy="500" r="4" /><circle cx="60" cy="372" r="4" /><circle cx="424" cy="398" r="4" /></g>
      <Ink w={10} colour="#fff" opacity=".5" d="M70 330q-22 44 -24 100" />
    </>,
    extras: () => <>
      <g transform="rotate(-7 246 230)">
        <Part fill="#ff6a1f" w={8} d={oval(396, 228, 54, 19, 8)} />
        <Part fill="#ff6a1f" w={8} d="M118 240C128 156 184 116 246 116S364 156 374 240Z" />
        <Ink w={5} opacity=".35" d="M246 126V234M186 140q-18 42 -20 94M306 140q18 42 20 94" />
        <circle cx="246" cy="120" r="10" fill={INK} />
      </g>
      <Ink w={25} d="M30 322C30 48 450 48 450 322" /><Ink w={12} d="M30 322C30 48 450 48 450 322" colour="#fff4d9" />
      <g fill="#fff4d9" stroke={INK} strokeWidth="7"><rect x="4" y="306" width="50" height="112" rx="23" /><rect x="426" y="306" width="50" height="112" rx="23" /></g>
    </>,
  },
  /* Jatin, host at a Bandra café on Christmas evening: a slice of plum cake in a small Santa hat, with very little patience left. */
  host: {
    food: "Plum cake", w: 340, screen: "sky", colours: ["#8a4a26", "#45200c", "#d49a66"],
    shape: "M0 1300V118Q0 64 54 64H286Q340 64 340 118V1300Z",
    face: { x: 170, y: 220, gap: 56, rx: 32, ry: 34, mouth: 298, m: 26, lid: 0.24 },
    inside: () => <>
      <g stroke={INK} strokeWidth="3">
        <circle cx="32" cy="236" r="11" fill="#e2132b" /><circle cx="312" cy="252" r="10" fill="#3fae4f" /><circle cx="44" cy="330" r="9" fill="#ffb400" /><circle cx="302" cy="348" r="11" fill="#e2132b" />
        <circle cx="96" cy="372" r="9" fill="#3fae4f" /><circle cx="250" cy="388" r="9" fill="#ffb400" /><circle cx="40" cy="452" r="11" fill="#e2132b" /><circle cx="298" cy="470" r="10" fill="#3fae4f" /><circle cx="170" cy="520" r="11" fill="#ffb400" /><circle cx="92" cy="566" r="10" fill="#e2132b" /><circle cx="252" cy="580" r="10" fill="#e2132b" />
        <g fill="#2b1108"><ellipse cx="66" cy="280" rx="9" ry="6" /><ellipse cx="282" cy="298" rx="9" ry="6" /><ellipse cx="270" cy="434" rx="9" ry="6" /><ellipse cx="70" cy="402" rx="9" ry="6" /><ellipse cx="136" cy="476" rx="9" ry="6" /><ellipse cx="214" cy="560" rx="9" ry="6" /></g>
      </g>
      <Part fill="#fffaf0" w={6} d="M-10 -10H350V112H330V152A17 17 0 0 1 296 152V112H272V118A14 14 0 0 1 244 118V112H228V114A12 12 0 0 1 204 114V112H190V138A19 19 0 0 1 152 138V112H136V114A12 12 0 0 1 112 114V112H96V120A14 14 0 0 1 68 120V112H44V150A17 17 0 0 1 10 150V112H-10Z" />
    </>,
    extras: () => <>
      <g transform="rotate(-8 170 60)">
        <Part fill="#e2132b" w={6} d="M98 60C102 22 140 2 178 6C216 10 242 32 252 62Z" />
        <rect x="86" y="46" width="176" height="30" rx="15" fill="#fff" stroke={INK} strokeWidth="6" />
        <circle cx="262" cy="42" r="15" fill="#fff" stroke={INK} strokeWidth="6" />
      </g>
      <path d="M170 404l-60 -32v64zM170 404l60 -32v64z" fill="#e2132b" stroke={INK} strokeWidth="6" strokeLinejoin="round" /><circle cx="170" cy="404" r="14" fill={INK} />
    </>,
  },
  /* Mr. Iyer, bank loan manager: an idli. Soft, steamed, perfectly round, and he will not move on the rate. */
  banker: {
    food: "Idli", w: 460, screen: "gold", colours: ["#f8f2e4", "#cdbb98", "#ffffff"],
    shape: "M12 1300V650C12 596 24 552 24 524C6 492 0 424 0 352C0 202 100 100 230 100S460 202 460 352C460 424 454 492 436 524C436 552 448 596 448 650V1300Z",
    face: { x: 230, y: 290, gap: 76, rx: 35, ry: 35, mouth: 392, m: 28 },
    calm: { mouth: "flat", tilt: 3, arch: 0, lift: 24 },
    inside: () => <>
      <g fill="#d6cab0" opacity=".8"><ellipse cx="60" cy="300" rx="7" ry="5" /><ellipse cx="84" cy="372" rx="6" ry="4" /><ellipse cx="46" cy="420" rx="7" ry="5" /><ellipse cx="404" cy="296" rx="7" ry="5" /><ellipse cx="382" cy="380" rx="6" ry="4" /><ellipse cx="420" cy="430" rx="7" ry="5" /><ellipse cx="150" cy="452" rx="6" ry="4" /><ellipse cx="318" cy="460" rx="6" ry="4" /><ellipse cx="96" cy="212" rx="6" ry="4" /><ellipse cx="372" cy="226" rx="6" ry="4" /><ellipse cx="120" cy="620" rx="7" ry="5" /><ellipse cx="330" cy="640" rx="7" ry="5" /></g>
      <Ink w={7} opacity=".45" d="M20 522Q230 604 440 522" />
      <Ink w={12} colour="#fff" d="M62 236q-26 50 -24 112" />
    </>,
    extras: () => <>
      <Part fill="#ee7a1c" w={8} d="M150 122C180 92 280 86 330 108C366 124 392 152 388 184C386 204 366 204 362 186C358 168 344 156 322 152C290 146 250 146 214 150C196 152 192 172 178 172C162 172 164 150 152 144C142 138 140 130 150 122Z" />
      <Ink w={6} colour="#ffc27a" d="M196 116q40 -12 88 -6" />
      <Part fill="#3f9a3d" w={5} d="M262 132Q286 108 318 122Q292 144 262 132Z" />
      <g fill={INK}><circle cx="222" cy="130" r="5" /><circle cx="240" cy="122" r="4" /><circle cx="342" cy="150" r="5" /></g>
      <g stroke="#bdb4a2" strokeWidth="6" strokeLinecap="round"><path d="M184 180h92M184 192h92M184 204h92" /></g><circle cx="230" cy="192" r="8" fill="#d1102f" />
      <g fill="#cfe6f5" opacity=".85"><path d="M106 258v30q0 44 48 44t48 -44v-30Z" /><path d="M258 258v30q0 44 48 44t48 -44v-30Z" /></g>
      <Ink w={13} d="M102 254h104M254 254h104" /><Ink w={7} d="M206 258q24 -12 48 0" />
      <Ink w={5} d="M106 258v30q0 44 48 44t48 -44v-30M258 258v30q0 44 48 44t48 -44v-30" />
    </>,
  },
  /* Naina, a stranger in a café: a croissant. Flaky layers, a warm middle once you get there, and headphones on. */
  stranger: {
    food: "Croissant", w: 420, screen: "lilac", colours: ["#f0b45c", "#a8641c", "#ffe9b8"],
    shape: "M0 1300V470C0 400 14 340 34 292C58 160 122 74 210 74S362 160 386 292C406 340 420 400 420 470V1300Z",
    face: { x: 210, y: 262, gap: 66, rx: 35, ry: 41, mouth: 350, m: 27, lash: true },
    calm: { mouth: "smirk", cock: true },
    inside: () => <>
      <g fill="none" stroke="#a8641c" strokeWidth="7" strokeLinecap="round" opacity=".6">
        <path d="M84 172Q210 118 336 172" /><path d="M-10 440Q210 372 430 440" /><path d="M-10 520Q210 452 430 520" /><path d="M-10 606Q210 538 430 606" /><path d="M-10 698Q210 630 430 698" />
      </g>
      <Ink w={10} colour="#fff" opacity=".55" d="M66 262q14 -62 50 -98" />
      <g fill="#fff4d9" opacity=".8"><ellipse cx="96" cy="414" rx="9" ry="5" /><ellipse cx="322" cy="420" rx="8" ry="5" /><ellipse cx="150" cy="494" rx="8" ry="5" /><ellipse cx="292" cy="506" rx="9" ry="5" /></g>
    </>,
    extras: () => <>
      <Ink w={34} d="M26 250C26 100 104 34 210 34S394 100 394 250" /><Ink w={18} colour="#19c58b" d="M26 250C26 100 104 34 210 34S394 100 394 250" />
      <g fill="#19c58b" stroke={INK} strokeWidth="8"><rect x="-6" y="216" width="50" height="104" rx="24" /><rect x="376" y="216" width="50" height="104" rx="24" /></g>
      <Cheeks x={210} y={326} gap={118} colour="#ff9d6e" rx={20} ry={12} />
    </>,
  },
  /* Deshmukh sir, exam invigilator: a boiled egg. Bald, hard, thirty years on the boil, with a whistle round his neck. */
  invigilator: {
    food: "Boiled egg", w: 320, screen: "ink", colours: ["#f6dcbb", "#b98a52", "#fffbf4"],
    shape: "M0 1300V440C0 210 66 28 160 28S320 210 320 440V1300Z",
    face: { x: 160, y: 192, gap: 52, rx: 30, ry: 32, mouth: 286, m: 24, moustache: "neat", brow: 15 },
    calm: { mouth: "flat", tilt: 8, arch: 0, lift: 8 },
    inside: () => <g fill="#c79a62" opacity=".75"><circle cx="52" cy="306" r="5" /><circle cx="70" cy="334" r="4" /><circle cx="266" cy="312" r="5" /><circle cx="248" cy="342" r="4" /><circle cx="166" cy="92" r="4" /><circle cx="200" cy="78" r="3" /><circle cx="40" cy="470" r="5" /><circle cx="282" cy="490" r="5" /></g>,
    extras: () => <>
      <Ink w={10} colour="#fff" d="M90 104q16 -40 54 -52" /><Ink w={8} colour="#fff" d="M76 142q-4 12 -5 22" />
      <Ink w={5} d="M34 372l126 84 126 -84" />
      <rect x="134" y="444" width="56" height="32" rx="10" fill="#ffb400" stroke={INK} strokeWidth="6" /><circle cx="192" cy="460" r="17" fill="#ffb400" stroke={INK} strokeWidth="6" /><rect x="148" y="452" width="20" height="8" rx="3" fill={INK} />
    </>,
  },
  /* Noor, your partner: a bar of dark chocolate, half unwrapped. Bittersweet, a steady voice, and every message already read. */
  partner: {
    food: "Dark chocolate", w: 380, screen: "lilac", colours: ["#3f8fd6", "#174a8a", "#d6e8fb"],
    shape: "M0 1300V92Q0 50 42 50H286A30 30 0 0 0 322 86A30 30 0 0 0 362 120Q380 124 380 140V1300Z",
    face: { x: 190, y: 254, gap: 62, rx: 34, ry: 38, mouth: 336, m: 26 },
    calm: { mouth: "flat", tilt: -8, arch: 3, lift: 10 },
    inside: () => <>
      <path d="M-10 0H390V150H-10Z" fill="#5c2f1b" />
      <g stroke="#2e140a" strokeWidth="7" strokeLinecap="round"><path d="M95 44V150M190 44V150M285 44V150" /></g>
      <g stroke="#93593a" strokeWidth="6" strokeLinecap="round"><path d="M24 76H68M118 76H164M213 76H258" /></g>
      <Part fill="#ffcf40" w={6} d="M-10 150L18 130L48 152L80 132L114 154L150 132L190 152L228 132L264 154L300 132L334 152L362 134L390 150V184H-10Z" />
      <Ink w={4} colour="#b8860b" d="M-10 172H390" />
      <Ink w={4} opacity=".3" d="M26 214l12 70M354 220l-10 64M40 520l8 60M340 540l-8 56" />
      <rect x="106" y="470" width="168" height="76" rx="12" fill="#d6e8fb" stroke={INK} strokeWidth="6" /><Ink w={5} d="M132 498h116M150 520h80" />
    </>,
    extras: () => <g fill="#ffb400" stroke={INK} strokeWidth="4"><circle cx="4" cy="306" r="12" /><circle cx="376" cy="306" r="12" /></g>,
  },
};

/*
 * Callers nobody has drawn yet. Add a call in backend/scenarios.py and its cast shows up here on its own:
 * the id picks something from the pantry, a screen colour and a few features, and picks the same ones every time.
 * Draw them properly later by adding an entry to CAST above.
 */
const BODIES = [
  { w: 340, top: 20, shape: "M0 1300V190C0 70 70 20 170 20S340 70 340 190V1300Z", face: { x: 170, y: 190, gap: 56, rx: 34, ry: 38, mouth: 280, m: 28 } },
  { w: 400, top: 24, shape: "M0 1300V110Q0 24 84 24H316Q400 24 400 110V1300Z", face: { x: 200, y: 190, gap: 64, rx: 35, ry: 36, mouth: 294, m: 28 } },
  { w: 440, top: 60, shape: "M0 1300V350C0 170 90 60 220 60S440 170 440 350V1300Z", face: { x: 220, y: 240, gap: 72, rx: 37, ry: 42, mouth: 334, m: 32 } },
  { w: 360, top: 8, shape: "M0 1300V470C0 380 26 300 44 170C58 60 100 8 180 8S302 60 316 170C334 300 360 380 360 470V1300Z", face: { x: 180, y: 172, gap: 50, rx: 36, ry: 42, mouth: 264, m: 30 } },
  { w: 420, top: 30, shape: "M0 1300V180Q0 30 150 30H270Q420 30 420 180V1300Z", face: { x: 210, y: 200, gap: 68, rx: 36, ry: 40, mouth: 300, m: 30 } },
  { w: 400, top: 16, shape: "M0 1300V540C0 450 40 390 70 310L128 118C146 54 170 16 200 16S254 54 272 118L330 310C360 390 400 450 400 540V1300Z", face: { x: 200, y: 252, gap: 45, rx: 32, ry: 38, mouth: 340, m: 34 } },
];
/* What is in the pantry: a body from the list above, its colours, what sits on top, and the screens it stands out on.
   Nothing red: a caller turns red from the feet up as they lose patience, and that has to show. */
const PANTRY = [
  { food: "Laddu", body: 2, colours: ["#ffb52e", "#c96a00", "#ffeab0"], top: "bits", screens: ["blue", "ink", "rani", "lilac"] },
  { food: "Orange", body: 2, colours: ["#ff8a1f", "#c04a00", "#ffd9a8"], top: "leaf", screens: ["blue", "ink", "mint", "sky"] },
  { food: "Green apple", body: 4, colours: ["#8fce3a", "#4f8a12", "#e3f7bf"], top: "leaf", screens: ["rani", "sky", "ink", "tang"] },
  { food: "Jamun", body: 0, colours: ["#5a4be0", "#241a8f", "#cfc9ff"], top: "crown", screens: ["gold", "tang", "mint", "sky"] },
  { food: "Kulfi", body: 1, colours: ["#bfe08a", "#6f9a34", "#f0f9d8"], top: "bits", screens: ["rani", "ink", "tang", "blue"] },
  { food: "Momo", body: 2, colours: ["#fff1dc", "#d3b184", "#ffffff"], top: "pleats", screens: ["rani", "blue", "ink", "tang"] },
  { food: "Mirchi", body: 3, colours: ["#3cb86a", "#126e38", "#cbf5d8"], top: "cap", screens: ["tang", "lilac", "gold", "ink"] },
  { food: "Carrot", body: 5, colours: ["#ff7a2e", "#bf3207", "#ffd6b0"], top: "greens", screens: ["blue", "ink", "sky", "lilac"] },
  { food: "Lemon", body: 0, colours: ["#ffd93b", "#c79a00", "#fff7c2"], top: "leaf", screens: ["rani", "blue", "ink", "lilac"] },
  { food: "Gulab jamun", body: 2, colours: ["#9a4420", "#541e0a", "#e0a57c"], top: "syrup", screens: ["gold", "sky", "mint", "lilac"] },
  { food: "Peda", body: 1, colours: ["#f3c98a", "#b47a34", "#fff0d2"], top: "bits", screens: ["blue", "rani", "ink", "mint"] },
];
const pantryKey = food => food.toLowerCase().replace(/[^a-z]+/g, "-");
/** What a player can choose from when they make their own call: [{ key, food }]. A caller with the id own-<key>-<number> is that food. */
export const PANTRY_FOODS = PANTRY.map(p => ({ key: pantryKey(p.food), food: p.food }));
const MOUTHS = ["smile", "smile", "grin", "smirk", "flat"];
const LEAF = "#3cb86a", STALK = "#7a4a1c";

/** What sits on top of a pantry item, and what is scattered over it. x is the middle, y the top of the body. */
function garnish(kind, x, y, w, f, [, dark, pale]) {
  const spots = [[-0.36, -0.3], [0.37, -0.24], [-0.41, 0.34], [0.4, 0.42], [-0.17, -0.5], [0.2, -0.54], [0.03, 0.78], [-0.3, 0.86], [0.33, 0.9]]
    .map(([dx, dy]) => [f.x + dx * w, f.y + dy * w * 0.62]);
  const stalk = <Part fill={STALK} w={8} d={`M${x - 9} ${y + 12}q4 -34 -8 -52l17 -7q14 26 9 59Z`} />;
  const leaf = (dx, dy, turn) => (
    <g transform={`translate(${x + dx} ${y + dy}) rotate(${turn})`}>
      <Part fill={LEAF} w={8} d="M0 0q44 -52 98 -24q-36 46 -98 24Z" /><Ink w={5} d="M12 -5q36 -18 70 -17" />
    </g>
  );
  if (kind === "leaf") return { extras: <>{stalk}{leaf(-2, -24, 0)}</> };
  if (kind === "greens") return { extras: <>{leaf(-6, 6, -122)}{leaf(0, 4, -86)}{leaf(6, 8, -48)}</> };
  if (kind === "cap") return { extras: <><Part fill={LEAF} w={8} d={`M${x - 62} ${y + 44}q62 -70 124 0q-30 22 -62 6q-32 16 -62 -6Z`} /><Ink w={12} colour={STALK} d={`M${x} ${y + 4}q-4 -32 20 -46`} /></> };
  if (kind === "crown") return { extras: <Part fill={LEAF} w={8} d={`M${x - 64} ${y + 22}l22 -30l20 24l22 -34l22 34l20 -24l22 30q-64 26 -128 0Z`} /> };
  if (kind === "pleats") return { inside: <Ink w={6} colour={dark} opacity=".8" d={[-70, -36, 0, 36, 70].map(dx => `M${x} ${y + 6}q${dx * 0.7} 30 ${dx} 76`).join("")} /> };
  if (kind === "syrup") return { inside: <><Ink w={12} colour="#fff" opacity=".55" d={`M${x - 96} ${y + 96}q22 -52 74 -70`} /><ellipse cx={x + 6} cy={y + 34} rx={22} ry={9} fill="#a9d86e" stroke={INK} strokeWidth={6} transform={`rotate(-18 ${x + 6} ${y + 34})`} /></> };
  return { inside: <g>{spots.map(([sx, sy], i) => <ellipse key={i} cx={sx} cy={sy} rx={i % 2 ? 9 : 12} ry={i % 2 ? 9 : 7} fill={i % 3 ? dark : pale} opacity={i % 3 ? 0.45 : 0.9} transform={`rotate(${i * 37} ${sx} ${sy})`} />)}</g> };
}

/* Pantry callers whose face is not left to the roll: Neha and Aai are women, so no moustache. */
const LOOKS = { fakebank: { lash: true, bindi: false }, aai: { lash: true, bindi: true } };

function newcomer(id) {
  const look = LOOKS[id] || {};
  let n = 2166136261;
  for (const ch of String(id)) n = Math.imul(n ^ ch.charCodeAt(0), 16777619) >>> 0;
  const roll = sides => {              // a fresh number each time, all of them decided by the id
    n = Math.imul(n ^ (n >>> 15), 2246822507) >>> 0;
    n = Math.imul(n ^ (n >>> 13), 3266489909) >>> 0;
    return ((n ^= n >>> 16) >>> 0) % sides;
  };
  const pick = list => list[roll(list.length)];
  // A player who makes their own call chooses the food: the id is then own-<food>-<number>.
  const chosen = /^own-([a-z-]+)-[0-9a-f]+$/.exec(String(id))?.[1];
  const rolled = pick(PANTRY), item = PANTRY.find(p => pantryKey(p.food) === chosen) || rolled, body = BODIES[item.body], f = body.face;
  const rolledLash = roll(3) === 0, lash = look.lash ?? rolledLash;
  const face = { ...f, lash, glasses: roll(4) === 0, moustache: !lash && roll(3) === 0 ? "neat" : undefined };
  const bindi = look.bindi ?? (lash && roll(2) === 0), cheeks = roll(2) === 0;
  const { inside, extras } = garnish(item.top, f.x, body.top, body.w, f, item.colours);
  return {
    food: item.food, w: body.w, shape: body.shape, colours: item.colours, screen: pick(item.screens), face,
    calm: { mouth: pick(MOUTHS), cock: roll(5) === 0 },
    inside: () => <>
      {inside}
      <Ink w={11} colour="#fff" opacity=".5" d={`M${body.w * 0.13} ${body.top + body.w * 0.36}q${body.w * 0.02} ${-body.w * 0.16} ${body.w * 0.15} ${-body.w * 0.25}`} />
    </>,
    extras: () => <>
      {extras}
      {bindi && <Bindi x={f.x} y={f.y - f.ry - 24} />}
      {cheeks && <Cheeks x={f.x} y={f.y + f.ry + 16} gap={f.gap + f.rx + 14} colour={item.colours[2]} rx={18} ry={11} />}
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

/** Where caller number i stands: alone, side by side, or three with the first one in the middle. The places are in styles.css. */
export const spot = (cast, i) => (cast.length === 1 ? "solo" : cast.length === 2 ? ["first", "second"][i] : ["lead", "left", "right"][i]);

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
