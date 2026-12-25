// Paints a character's body: a flat shape, then grain. Dark specks gather on the side away from the light,
// pale specks on the side facing it. Done once per character and size, in the browser, so there are no image files.

const painted = new Map();          // "id:width:rows:colour" -> canvas
const KEEP = 28;

const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));

/**
 * How close each point of the body is to its edge, seen from one direction.
 * Works on a small copy of the shape: everything outside the body is 1, the picture is blurred, then read back shifted.
 * Left, right and above the canvas count as outside. Below it the body carries on.
 */
function edgeFinder(inside, width, height) {
  const q = Math.max(1, Math.round(width / 150));               // canvas pixels per cell of the small copy
  const gw = Math.ceil(width / q), gh = Math.ceil(height / q);
  const cell = (gx, gy) => inside[(Math.min(height - 1, gy * q) * width + Math.min(width - 1, gx * q)) * 4 + 3] / 255;

  return (dx, dy, blur) => {                                    // all three as a share of the body's width
    const sx = dx * gw, sy = dy * gw, sigma = blur * gw;
    const reach = Math.max(1, Math.round(Math.sqrt(4 * sigma * sigma + 1) / 2));    // three box blurs this wide make one soft blur
    const pad = reach * 3 + Math.ceil(Math.max(Math.abs(sx), Math.abs(sy))) + 2;
    const W = gw + pad * 2, H = gh + pad * 2;
    let a = new Float32Array(W * H), b = new Float32Array(W * H);
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        const gx = x - pad, gy = Math.min(gh - 1, y - pad);
        a[y * W + x] = gx < 0 || gx >= gw || gy < 0 ? 1 : 1 - cell(gx, gy);
      }
    }
    const span = reach * 2 + 1;
    for (let pass = 0; pass < 3; pass++) {
      for (let y = 0; y < H; y++) {                             // along each row
        let sum = 0;
        for (let i = -reach; i <= reach; i++) sum += a[y * W + Math.min(W - 1, Math.max(0, i))];
        for (let x = 0; x < W; x++) {
          b[y * W + x] = sum / span;
          sum += a[y * W + Math.min(W - 1, x + reach + 1)] - a[y * W + Math.max(0, x - reach)];
        }
      }
      for (let x = 0; x < W; x++) {                             // then down each column
        let sum = 0;
        for (let i = -reach; i <= reach; i++) sum += b[Math.min(H - 1, Math.max(0, i)) * W + x];
        for (let y = 0; y < H; y++) {
          a[y * W + x] = sum / span;
          sum += b[Math.min(H - 1, y + reach + 1) * W + x] - b[Math.max(0, y - reach) * W + x];
        }
      }
    }
    return (px, py) => {                                        // read at a canvas pixel, between cells
      const fx = Math.min(W - 1.001, Math.max(0, px / q + pad - sx)), fy = Math.min(H - 1.001, Math.max(0, py / q + pad - sy));
      const x = fx | 0, y = fy | 0, tx = fx - x, ty = fy - y, i = y * W + x;
      return (a[i] * (1 - tx) + a[i + 1] * tx) * (1 - ty) + (a[i + W] * (1 - tx) + a[i + W + 1] * tx) * ty;
    };
  };
}

/**
 * @param who     a cast entry: { id, w, shape, colours: [base, shade, light] }
 * @param rows    how much of the body to paint, in the character's own units, from the top
 * @param width   canvas width in pixels
 * @param ratio   canvas pixels per CSS pixel, so the grain is the same size on every screen
 * @param colours paint in these instead of the caller's own, for when they see red
 */
export function bodyCanvas(who, rows, width, ratio = 2, colours = who.colours) {
  const key = `${who.id}:${width}:${rows}:${colours[0]}`;
  if (painted.has(key)) return painted.get(key);

  const s = width / who.w, height = Math.ceil(rows * s);
  const canvas = document.createElement("canvas");
  canvas.width = width; canvas.height = height;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.setTransform(s, 0, 0, s, 0, 0);
  ctx.fill(new Path2D(who.shape));
  const image = ctx.getImageData(0, 0, width, height), out = image.data;      // the shape; its alpha is kept, its colour replaced

  const edge = edgeFinder(out, width, height);
  const shade = edge(-0.1, -0.09, 0.15), light = edge(0.055, 0.06, 0.085);    // the light comes from the top left
  const [base, dark, pale] = colours.map(rgb);

  let seed = 7;
  for (const ch of who.id) seed = (seed * 31 + ch.charCodeAt(0)) | 0;
  const random = () => {            // small, fast, and the same every time for the same character
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };

  const speck = Math.max(1, Math.round(ratio * 0.62));     // one speck, in canvas pixels
  for (let y = 0; y < height; y += speck) {
    for (let x = 0; x < width; x += speck) {
      if (!out[(y * width + x) * 4 + 3] && speck === 1) continue;         // outside the body
      const d = shade(x, y), l = light(x, y);
      const colour = d < 0.004 && l < 0.03 ? base                         // deep inside: no grain, so no dice
        : random() < d * Math.sqrt(d) ? dark : random() < l * l * 0.62 ? pale : base;
      for (let yy = y; yy < Math.min(y + speck, height); yy++) {
        for (let xx = x; xx < Math.min(x + speck, width); xx++) {
          const i = (yy * width + xx) * 4;
          if (out[i + 3]) { out[i] = colour[0]; out[i + 1] = colour[1]; out[i + 2] = colour[2]; }
        }
      }
    }
  }
  ctx.putImageData(image, 0, 0);

  if (painted.size >= KEEP) painted.delete(painted.keys().next().value);
  painted.set(key, canvas);
  return canvas;
}
