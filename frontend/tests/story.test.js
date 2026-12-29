import { strict as assert } from "node:assert";
import test from "node:test";
import { canShareResult, challengeLink, shareFile, storyLine } from "../src/story.js";

const pm = { id: "pm", kind: "number", unit: "days", pack: "Office" };

test("a challenge carries the public call and raw score only, including zero", () => {
  assert.equal(challengeLink("https://game.example", "pm", 166), "https://game.example/?call=pm&beat=166");
  assert.equal(challengeLink("https://game.example", "a&b", 0), "https://game.example/?call=a%26b&beat=0");
});

test("only scored catalogue results can be shared", () => {
  assert.equal(canShareResult(pm, { score: 0, reason: "hung_up" }), true);
  assert.equal(canShareResult({ ...pm, pack: "Yours" }, { score: 20 }), false);
  for (const result of [{}, { score: 125, practice: true }, { score: 0, reason: "harm" }, { score: 0, reason: "unverified" }]) {
    assert.equal(canShareResult(pm, result), false);
  }
});

test("the story only claims a deal after a win and uses the call's units", () => {
  assert.equal(storyLine(pm, true, 40), "I got 40 days. Your turn.");
  assert.equal(storyLine(pm, false, 2), "Your turn. Pick up.");
  assert.equal(storyLine(pm, true, null), "Your turn. Pick up.");
  assert.equal(storyLine({ ...pm, id: "guitar", unit: "rupees" }, true, 27500), "A guitar for Rs 27,500!");
  assert.equal(storyLine({ ...pm, id: "client" }, true, 1), "Only 1 extra feature!");
  assert.equal(storyLine({ gentle: true }, false, null), "I made the call.");
});

test("preparing a story checks the actual PNG without opening a share sheet", async () => {
  const png = new Blob(["test image"], { type: "image/png" });
  let checked;
  const browser = {
    share: () => assert.fail("sharing must wait for a tap"),
    canShare: data => { checked = data; return true; },
  };
  const file = shareFile(browser, png, "scope-creep-pm.png");
  assert.deepEqual(checked, { files: [file] });
  assert.equal(file.type, "image/png");
  assert.equal(file.name, "scope-creep-pm.png");
  assert.equal(await file.text(), "test image");
  for (const fallback of [{}, { share: browser.share }, { ...browser, canShare: () => false },
                          { ...browser, canShare() { throw new Error("blocked"); } }]) {
    assert.equal(shareFile(fallback, png, file.name), null);
  }
});
