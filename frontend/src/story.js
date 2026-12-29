import { amount, together } from "./format.js";
import { bodyCanvas } from "./paint.js";

export function challengeLink(origin, id, score) {
  return origin + "/?" + new URLSearchParams({ call: id, beat: score });
}

export function canShareResult(scenario, result) {
  return !result.practice && scenario.pack !== "Yours" && Number.isFinite(result.score)
    && !["harm", "unverified"].includes(result.reason);
}

export function shareFile(browser, blob, name) {
  try {
    const file = new File([blob], name, { type: blob.type });
    if (browser.share && browser.canShare?.({ files: [file] })) return file;
  } catch { /* A browser can still download the PNG without file sharing. */ }
  return null;
}

// Use only the game's settled terms. Free-form verdicts and call details stay private.
export function storyLine(scenario, won, deal) {
  if (scenario.gentle) return "I made the call.";
  if (!won || scenario.kind !== "number" || !Number.isFinite(deal)) return "Your turn. Pick up.";
  const value = amount(scenario, deal);
  switch (scenario.id) {
    case "guitar": return `A guitar for ${value}!`;
    case "chai": return `Chai for ${value}!`;
    case "leave": return `I got ${value} off!`;
    case "cafe": return `Just ${value} to wait!`;
    case "client": return `Only ${deal} extra feature${deal === 1 ? "" : "s"}!`;
    case "bank": return `I got the rate down to ${deal}%!`;
    default: return `I got ${value}. Your turn.`;
  }
}

// The same artwork as the result porthole, repainted at Story resolution.
// Export just the character's vector drawing, never the surrounding page.
async function portrait(svg, who, maxWidth, eyeLine) {
  // Leaves, hats and steam can extend outside the body's original viewBox.
  const bounds = svg.getBBox();
  const bleed = Math.ceil(Math.max(0, -bounds.y, -bounds.x, bounds.x + bounds.width - who.w) + who.w * .03);
  const width = Math.min(maxWidth, Math.floor((eyeLine - 620) * who.w / (who.face.y - bounds.y + who.w * .03)));
  const scale = width / who.w;
  const top = Math.round(eyeLine - who.face.y * scale);
  const rows = Math.ceil((1420 - top) / scale);
  const body = bodyCanvas(who, rows, width);
  const art = svg.cloneNode(true);
  const pad = Math.ceil(bleed * scale);
  art.setAttribute("width", width + pad * 2);
  art.setAttribute("height", body.height + pad);
  art.setAttribute("viewBox", `${-bleed} ${-bleed} ${who.w + bleed * 2} ${rows + bleed}`);
  art.querySelector(".lip")?.remove();
  for (const lid of art.querySelectorAll(".heavy")) lid.setAttribute("fill", who.colours[0]);
  const xml = new XMLSerializer().serializeToString(art);
  const src = URL.createObjectURL(new Blob([xml], { type: "image/svg+xml" }));
  try {
    const face = new Image();
    face.src = src;
    await face.decode();
    return { body, face, top, pad };
  } finally {
    URL.revokeObjectURL(src);
  }
}

const ink = "#170a3d", cream = "#fff4d9", gold = "#ffb400";
const display = '"Titan One", "Arial Black", system-ui, sans-serif';
const text = '"Anek Devanagari", system-ui, sans-serif';

/** Only public characters and game results go into the PNG. */
export async function storyImage({ scenario, score, won, tagline, portraitRoot, castOf, background }) {
  const count = scenario.cast.length;
  const drawings = portraitRoot.querySelectorAll(".char svg");
  const actors = await Promise.all(scenario.cast.map(({ id }, i) => {
    const width = count === 1 ? 690 : count === 2 ? 520 : i ? 345 : 420;
    return portrait(drawings[i], castOf(id), width, count === 1 ? 1010 : i ? 964 : 1024);
  }));
  const canvas = document.createElement("canvas");
  canvas.width = 1080;
  canvas.height = 1920;
  const ctx = canvas.getContext("2d");
  ctx.lineJoin = "round";
  ctx.textAlign = "center";
  function label(words, x, y, size, colour, max = 940, bold = false, outline = 0) {
    ctx.font = bold ? `800 ${size}px ${text}` : `400 ${size}px ${display}`;
    const fit = Math.min(1, max / ctx.measureText(words).width);
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(fit, fit);
    const metrics = ctx.measureText(words);
    const base = (metrics.actualBoundingBoxAscent - metrics.actualBoundingBoxDescent) / 2;
    if (outline) {
      ctx.lineWidth = outline;
      ctx.strokeStyle = ink;
      ctx.strokeText(words, 0, base);
    }
    ctx.fillStyle = colour;
    ctx.fillText(words, 0, base);
    ctx.restore();
  }
  function sticker(x, y, w, h, tilt, colour, radius) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(tilt);
    ctx.beginPath();
    ctx.roundRect(-w / 2, -h / 2, w, h, radius);
    ctx.lineWidth = 10;
    ctx.strokeStyle = ink;
    ctx.fillStyle = colour;
    ctx.shadowOffsetY = 10;
    ctx.shadowColor = ink;
    ctx.fill();
    ctx.shadowOffsetY = 0;
    ctx.stroke();
  }

  // A burst behind the cast and a torn, tilted score slip below them.
  ctx.fillStyle = background;
  ctx.fillRect(0, 0, 1080, 1920);
  ctx.save();
  ctx.translate(540, 985);
  ctx.fillStyle = "#ffffff22";
  for (let i = 0; i < 20; i++) {
    ctx.rotate(Math.PI / 10);
    ctx.beginPath();
    ctx.moveTo(0, 0); ctx.lineTo(-90, -1300); ctx.lineTo(90, -1300); ctx.fill();
  }
  ctx.restore();
  for (const [x, y, scale] of [[132, 344, .86], [911, 226, .5], [951, 696, 1], [105, 755, .68]]) {
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(scale, scale);
    const star = new Path2D("M0 -70 Q6 -7 53 0 Q6 7 0 70 Q-6 7 -53 0 Q-6 -7 0 -70Z");
    ctx.fillStyle = gold;
    ctx.strokeStyle = ink;
    ctx.lineWidth = 8;
    ctx.fill(star); ctx.stroke(star);
    ctx.restore();
  }

  sticker(540, 268, 492, 108, -.04, cream, 60);
  ctx.fillStyle = ink;
  [25, 47, 65, 37, 19].forEach((h, i) => {
    ctx.beginPath();
    ctx.roundRect(-204 + i * 15, -h / 2, 10, h, 5);
    ctx.fill();
  });
  label("Scope Creep", 44, 0, 52, ink, 330);
  ctx.restore();
  label(scenario.gentle ? "ON THE LINE" : "ME VS.", 540, 391, 58, cream, 900, true, 12);
  label(together(scenario), 540, 517, 154, cream, 945, false, 19);

  const positions = count === 1 ? [540] : count === 2 ? [290, 790] : [540, 180, 900];
  for (let i = count - 1; i >= 0; i--) {
    const { body, face, top, pad } = actors[i];
    const x = Math.round(positions[i] - body.width / 2);
    ctx.drawImage(body, x, top);
    ctx.drawImage(face, x - pad, top - pad);
  }

  ctx.save();
  ctx.translate(540, 1256);
  ctx.rotate(-.046);
  ctx.beginPath();
  ctx.moveTo(-650, 520);
  for (let x = -650; x <= 650; x += 26) ctx.lineTo(x, x % 52 ? 0 : 16);
  ctx.lineTo(650, 520);
  ctx.closePath();
  ctx.fillStyle = cream; ctx.fill();
  ctx.strokeStyle = ink; ctx.lineWidth = 10; ctx.stroke();
  label(String(score), score < 10 ? -170 : -253, 154, 214, ink, 393);
  label(score === 1 ? "POINT" : "POINTS", score < 10 ? 42 : 88, 182, 59, ink, 225, true);
  const stamp = scenario.gentle ? (won ? "I did it" : "I tried") : (won ? "I won!" : "I lost!");
  sticker(321, 29, 336, 149, -.12, won ? "#19c58b" : "#e8115b", 39);
  label(stamp, 0, 0, 78, won ? ink : "#fff", 284);
  ctx.restore();
  ctx.fillStyle = ink;
  ctx.fillRect(-456, 290, 912, 6);
  label(tagline, 0, 379, 75, ink, 915);
  ctx.restore();
  return new Promise((resolve, reject) => {
    canvas.toBlob(blob => blob ? resolve(blob) : reject(new Error("PNG unavailable")), "image/png");
  });
}
