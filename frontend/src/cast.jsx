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
  /* Mehta, product manager: a stressed gumdrop in a tie. */
  pm: {
    w: 360, screen: "blue", colours: ["#ff7a2e", "#bf3207", "#ffd6b0"],
    shape: "M0 1300V470C0 380 26 300 44 170C58 60 100 8 180 8S302 60 316 170C334 300 360 380 360 470V1300Z",
    face: { x: 180, y: 172, gap: 50, rx: 36, ry: 42, mouth: 264, m: 30 },
    extras: () => <>
      <Ink w={6} d="M132 24q40-14 82 2M118 44q56-22 118 0" />
      <path className="sweat" d="M300 96c12 20 20 30 20 42a20 20 0 0 1-40 0c0-12 8-22 20-42z" fill="#8fd0ff" stroke={INK} strokeWidth="5" />
      <path d="M118 392l62 40 62-40 14 34-76 44-76-44z" fill={CREAM} />
      <path d="M180 430l26 34-18 150-8 14-8-14-18-150z" fill="#2a22e8" />
    </>,
  },
  /* Vikram, the founder: a tall capsule with a quiff and a hoodie. */
  founder: {
    w: 300, screen: "gold", colours: ["#8f6bff", "#3d1bbf", "#e4dbff"],
    shape: "M0 1300V190C0 84 60 40 150 40S300 84 300 190V1300Z" + oval(186, 52, 78, 36, -16),
    face: { x: 150, y: 190, gap: 56, rx: 33, ry: 38, mouth: 278, m: 30 },
    calm: { mouth: "smirk", cock: true },
    extras: () => <>
      <Ink w={7} d="M60 398q90 54 180 0" />
      <Ink w={6} d="M118 420v96M182 420v116" />
      <g fill={CREAM}><rect x="111" y="512" width="14" height="26" rx="5" /><rect x="175" y="532" width="14" height="26" rx="5" /></g>
    </>,
  },
  /* Mrs. Kapoor, the client: a wide dome with a bun, a bindi and pearls. */
  client: {
    w: 440, screen: "mint", colours: ["#f0387a", "#a00840", "#ffc6da"],
    shape: "M0 1300V350C0 190 90 112 220 112S440 190 440 350V1300Z" + oval(220, 88, 62, 62),
    face: { x: 220, y: 274, gap: 74, rx: 38, ry: 44, mouth: 362, m: 34, lash: true },
    extras: f => <>
      <Bindi x={220} y={204} r={11} colour="#7a0530" />
      <Cheeks x={220} y={330} gap={150} colour="#ffd0df" />
      <g fill={CREAM} stroke={INK} strokeWidth="3">{[-4, -3, -2, -1, 0, 1, 2, 3, 4].map(i => <circle key={i} cx={220 + i * 32} cy={470 - i * i * 3.2} r="12" />)}</g>
    </>,
  },
  /* Pandey ji, IT: a slow, wide mound with a walrus moustache and an ID card. */
  it: {
    w: 460, screen: "lilac", colours: ["#16a39a", "#065a60", "#b9f1e8"],
    shape: "M0 1300V430C0 200 96 64 230 64S460 200 460 430V1300Z",
    face: { x: 230, y: 256, gap: 70, rx: 35, ry: 35, mouth: 352, m: 30, lid: 0.42, moustache: "walrus" },
    calm: { mouth: "none", tilt: 0, arch: 2, lift: 10 },
    extras: () => <>
      <Ink w={6} d="M176 84q54-16 108 0" />
      <Ink w={6} d="M120 440l110 120 110-120" />
      <rect x="186" y="552" width="88" height="112" rx="12" fill={CREAM} stroke={INK} strokeWidth="6" />
      <circle cx="230" cy="592" r="16" fill="#16a39a" /><Ink w={5} d="M206 632h48M214 648h32" />
    </>,
  },
  /* Rohit, sales: a cone with a headset and a grin that never drops. */
  rep: {
    w: 400, screen: "rani", colours: ["#ffbf1f", "#cc6d00", "#fff3c4"],
    shape: "M0 1300V540C0 450 40 390 70 310L128 118C146 54 170 16 200 16S254 54 272 118L330 310C360 390 400 450 400 540V1300Z",
    face: { x: 200, y: 252, gap: 45, rx: 32, ry: 38, mouth: 340, m: 38 },
    calm: { mouth: "grin" },
    extras: () => <>
      <Ink w={11} d="M104 262C96 90 304 90 296 262" />
      <rect x="78" y="232" width="34" height="74" rx="15" fill={INK} /><rect x="288" y="232" width="34" height="74" rx="15" fill={INK} />
      <Ink w={7} d="M94 300c-6 66 30 92 70 86" /><circle cx="170" cy="386" r="12" fill={INK} />
    </>,
  },
  /* Priya, telecaller: an egg with a ponytail, lashes and a headset. */
  agent: {
    w: 400, screen: "ink", colours: ["#7cc6ff", "#2462cf", "#e6f5ff"],
    shape: "M10 1300V256C10 106 80 20 180 20S350 106 350 256V1300Z" + oval(352, 190, 40, 96, 14),
    face: { x: 180, y: 196, gap: 56, rx: 34, ry: 40, mouth: 286, m: 28, lash: true },
    extras: () => <>
      <Cheeks x={180} y={250} gap={112} colour="#ff9db8" rx={18} ry={11} />
      <Ink w={10} d="M30 214C26 40 334 40 330 214" />
      <rect x="6" y="184" width="32" height="70" rx="14" fill={INK} />
      <Ink w={7} d="M22 250c-4 62 34 86 82 78" /><circle cx="110" cy="328" r="12" fill={INK} />
    </>,
  },
  /* Bua ji: big hair, big bindi, big earrings, bigger opinions. */
  bua: {
    w: 460, screen: "sky", colours: ["#c64be0", "#6d1298", "#f5d2ff"],
    shape: "M0 1300V360C0 220 100 130 230 130S460 220 460 360V1300Z" + oval(118, 138, 70, 70) + oval(230, 96, 80, 80) + oval(342, 138, 70, 70),
    face: { x: 230, y: 286, gap: 76, rx: 40, ry: 46, mouth: 378, m: 40, lash: true },
    calm: { mouth: "grin" },
    extras: () => <>
      <Bindi x={230} y={212} r={14} />
      <Cheeks x={230} y={346} gap={158} colour="#ffb3d1" />
      <g className="dangle"><circle cx="20" cy="372" r="18" fill="#ffb400" stroke={INK} strokeWidth="5" /><circle cx="440" cy="372" r="18" fill="#ffb400" stroke={INK} strokeWidth="5" /></g>
      <circle cx="262" cy="336" r="8" fill="none" stroke="#ffb400" strokeWidth="5" />
    </>,
  },
  /* Mummy: says nothing, raises one eyebrow. */
  mummy: {
    w: 370, screen: "tang", colours: ["#3cb86a", "#126e38", "#cbf5d8"],
    shape: "M20 1300V210C20 80 70 28 195 28S370 80 370 210V1300Z" + oval(40, 150, 40, 50),
    face: { x: 196, y: 186, gap: 58, rx: 34, ry: 38, mouth: 270, m: 26 },
    calm: { mouth: "flat", cock: true, tilt: 4, arch: 2, lift: 8 },
    inside: () => <path d="M-20 300L420 560V700L-20 430Z" fill="#ffe08a" opacity=".5" />,
    extras: () => <Bindi x={196} y={122} r={9} />,
  },
  /* Papa: a block with square glasses, a moustache and the news on in the background. */
  papa: {
    w: 400, screen: "tang", colours: ["#3d49dc", "#141a80", "#c3c9ff"],
    shape: "M0 1300V110Q0 24 84 24H316Q400 24 400 110V1300Z",
    face: { x: 200, y: 190, gap: 66, rx: 34, ry: 34, mouth: 304, m: 28, moustache: "neat", glasses: true, brow: 13 },
    calm: { mouth: "flat", tilt: 8, arch: 0, lift: 14 },
    inside: () => <path d="M-10 0H410V118C330 62 210 66 126 96C84 110 36 112 -10 136Z" fill={INK} />,
    extras: () => null,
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

function newcomer(id) {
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
  const lash = roll(3) === 0;
  const face = { ...f, lash, glasses: roll(4) === 0, moustache: !lash && roll(3) === 0 ? "neat" : undefined };
  const bindi = lash && roll(2) === 0, cheeks = roll(2) === 0;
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
