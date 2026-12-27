/** Hints and audio arrive independently. Keep at most the next turn in reserve. */
export class Hints {
  turn = 0;
  pending = null;
  current = "";
  seen = false;

  begin(turn) {
    this.turn = turn;
    this.current = this.pending?.turn === turn ? this.pending.text : "";
    this.pending = null;
    this.seen = false;
    return this.current;
  }

  receive(turn, text) {
    if (!text || !Number.isInteger(turn)) return "";
    if (turn === this.turn + 1) this.pending = { turn, text };
    if (turn !== this.turn || this.seen) return "";
    this.current = text;
    return text;
  }

  forTurn(turn) {
    return this.turn === turn ? this.current : "";
  }

  acknowledge(turn) {
    if (this.seen || !this.current || turn !== this.turn) return false;
    this.seen = true;
    return true;
  }
}
