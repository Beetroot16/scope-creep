import { useCallback, useEffect, useRef, useState } from "react";
import { Hints } from "./hints.js";
import { Playback } from "./playback.js";
import { openCallSocket } from "./api.js";
import { token } from "./auth.js";
import { spokenTo, themOf } from "./me.js";
import { openMic } from "./mic.js";
import { watchSound } from "./sound.js";

// Before pickup: idle, asking or blocked. Then connecting, talking, listening (your turn), sending (you pressed send), thinking, missed (your turn again).
const QUIET = { phase: "", status: "", speaker: "", who: "", caption: "", heard: "", nudge: "", problem: "", game: null, seconds: 0, muted: false, paused: false };
/** A call that has not begun: who is calling, and the meter and the number it opens with. */
const quiet = scenario => ({ ...QUIET, speaker: scenario.cast[0].name, who: scenario.cast[0].id, game: { meter: scenario.meter_start, offer: scenario.open ?? null } });

/**
 * One voice call with the game server.
 *
 * Once a turn is validated the server sends its lines followed by PCM chunks.
 * Starting, interrupting and finishing playback have separate acknowledgements.
 *
 * How loud the caller and the player are changes every frame, so it does not go through React:
 * attach `stage` to an element and it gets --v (the caller's voice) and --l (the player's), both 0 to 1.
 *
 * onResult also gets the call's turns: [{ said, before, after, reply }], the meter before and after each thing the player said.
 */
export function useCall({ onResult, onCoach, onDropped, onLeft }) {
  const [view, setView] = useState(QUIET);
  const call = useRef(null);            // everything that belongs to the call in progress
  const stage = useRef(null);
  const handlers = useRef({});
  handlers.current = { onResult, onCoach, onDropped, onLeft };

  const stop = useCallback(() => {
    const c = call.current;
    if (!c) return;
    call.current = null;
    c.live = false;
    c.unwatch?.();
    c.running?.();
    clearInterval(c.ticker);
    clearTimeout(c.coachTimer);
    clearTimeout(c.leaveTimer);
    c.playback?.stop();
    cancelAnimationFrame(c.frame);
    clearInterval(c.watch);
    document.removeEventListener("visibilitychange", c.wake);
    c.socket?.close();
    c.stream?.getTracks().forEach(track => track.stop());
    if (c.context && c.context.state !== "closed") c.context.close().catch(() => {});
  }, []);

  useEffect(() => stop, [stop]);

  /** Show a call that is not being started yet: the screen is ready, and start() waits for the player. */
  const ready = useCallback(scenario => { stop(); setView(quiet(scenario)); }, [stop]);

  const start = useCallback(async (scenario, options = {}) => {
    stop();
    const c = { hints: new Hints(), live: true, speaking: true, finished: false, began: 0, loud: 0,
                turns: [], said: null, game: quiet(scenario).game,       // turns: what the player said and what it did to the meter
                leaving: false, muted: false, sent: false,      // sent: they pressed send, and the server has not answered yet
                spokeAt: 0, waited: null, frameAt: 0, mutedAt: performance.now(), retryAt: 0, reopening: false };      // when the player was last loud, how long the reply took, when the microphone last sent      // leaving: the player cut a scam call and is waiting for the result
    call.current = c;
    const patch = change => { if (c.live && call.current === c) setView(v => ({ ...v, ...change })); };
    setView({ ...quiet(scenario), phase: "asking", status: "Microphone" });

    const coach = note => {
      if (!c.live || !c.finished || c.coached) return;
      c.coached = true;
      clearTimeout(c.coachTimer);
      handlers.current.onCoach(note ?? null, c.result);
    };

    const drop = message => {
      if (!c.live) return;
      const finished = c.finished, leaving = c.leaving;
      if (finished) coach(null);
      stop();
      if (finished) return;
      if (leaving && !c.serverError) handlers.current.onLeft?.();      // they hung up, and there was nothing to score
      else handlers.current.onDropped(message);
    };

    try {
      c.context = new AudioContext();
      c.context.resume().catch(() => {});
      c.stream = await openMic();
      await c.context.audioWorklet.addModule("/mic-worklet.js");
    } catch (error) {
      // No microphone, or no sound. The player stays on the call's own screen, which says why and offers to try again.
      const live = c.live;      // false if they left, or started another call, while the browser was asking
      if (live) stop();
      c.stream?.getTracks().forEach(track => track.stop());
      if (c.context && c.context.state !== "closed") c.context.close().catch(() => {});
      if (live) setView({ ...quiet(scenario), phase: "blocked", status: "Could not start", problem: c.stream ? "The sound would not start. Check your connection, then try again." : error.message });
      return;
    }
    if (!c.live) {          // they left while the browser was asking: let go of what arrived afterwards
      c.stream.getTracks().forEach(track => track.stop());
      if (c.context.state !== "closed") c.context.close().catch(() => {});
      return;
    }
    patch({ phase: "connecting", status: "Connecting" });

    // The opening line needs the sound on, so do not call before it is. stop() ends the wait too.
    const tellSound = () => { if (c.greeted && c.socket.readyState === 1) c.socket.send(c.context.state === "running" ? "audio_running" : "audio_paused"); };
    await new Promise(resolve => {
      c.running = resolve;
      c.unwatch = watchSound(c.context, {
        onChange: running => { if (running) resolve(); tellSound(); },
        onStuck: paused => patch({ paused }),
        patience: () => (c.socket ? 600 : 1000),
      });
    });
    if (!c.live) return;

    // The caller's mouth and the microphone bars follow the sound itself.
    const voice = c.context.createAnalyser();
    voice.fftSize = 512;
    voice.connect(c.context.destination);
    const wave = new Uint8Array(voice.fftSize);
    let v = 0, l = 0;
    const levels = () => {
      if (!c.live) return;
      voice.getByteTimeDomainData(wave);
      let sum = 0;
      for (const sample of wave) sum += (sample - 128) * (sample - 128);
      const now = Math.min(1, Math.sqrt(sum / wave.length) / 128 * 4.5);
      v += (now - v) * (now > v ? 0.6 : 0.22);
      l += ((c.speaking || c.sent ? 0 : c.loud) - l) * 0.35;
      stage.current?.style.setProperty("--v", v.toFixed(3));
      stage.current?.style.setProperty("--l", l.toFixed(3));
      c.frame = requestAnimationFrame(levels);
    };
    levels();

    const mic = new AudioWorkletNode(c.context, "mic");
    c.input = c.context.createMediaStreamSource(c.stream);
    c.input.connect(mic);
    c.wake = () => { if (!document.hidden) c.context.resume().catch(() => {}); };
    document.addEventListener("visibilitychange", c.wake);
    // The player's turn, and the microphone is gone. A dead one goes on sending perfect silence, so ask it, and do not only
    // wait for the sound to stop.
    c.watch = setInterval(async () => {
      const track = c.stream.getAudioTracks()[0], now = performance.now();
      if (c.context.state !== "running") { c.frameAt = c.mutedAt = now; return; }      // paused, not gone
      if (!track?.muted) c.mutedAt = now;
      const gone = track?.readyState !== "live" || now - c.mutedAt > 2500 || now - c.frameAt > 2500;
      if (!c.live || c.speaking || c.reopening || document.hidden || !gone || now < c.retryAt) return;
      c.retryAt = now + 5000;
      c.reopening = true;
      try {
        c.context.resume().catch(() => {});
        const stream = await openMic();
        if (!c.live) return stream.getTracks().forEach(track => track.stop());
        c.input.disconnect();
        c.stream.getTracks().forEach(track => track.stop());
        c.stream = stream;
        c.input = c.context.createMediaStreamSource(stream);
        c.input.connect(mic);
      } catch (error) { console.error(error); }
      c.frameAt = performance.now();
      c.reopening = false;
    }, 1000);
    const socket = c.socket = openCallSocket();
    let why = "The call dropped. Pick up again.";
    socket.onopen = async () => {
      const proof = await token().catch(() => null);
      if (!proof) { why = "Sign in with Google again to play."; socket.close(); return; }
      if (!c.live || socket.readyState !== 1) return;
      socket.send(JSON.stringify({
        scenario: scenario.id, token: proof, page: __CODE__,
        as: spokenTo() || "n", them: themOf(scenario) || undefined, retry: options.retry, hard: options.hard, again: options.again, study: options.study,
      }));
      c.greeted = true;
      if (c.context.state !== "running") tellSound();
    };
    function exchange(game, lines) {
      if (c.said !== null) {
        c.turns.push({ said: c.said, before: c.game.meter, after: game.meter, offerBefore: c.game.offer,
          offerAfter: game.offer, elapsed: game.elapsed, lines, reply: lines.map(l => l.text).join(" "),
          from: lines.map(l => l.name).join(" & ") });
      }
      c.said = null;
      c.game = game;
      patch({ game });
    }

    function acknowledge(ok) {
      if (!c.live || c.finished || c.leaving || socket.readyState !== 1) return;
      c.interruptible = false;
      c.playback = null;
      socket.send(ok ? (c.waited === null ? "played" : "played " + c.waited) : "audio_error");
      c.waited = null;
      patch({ interruptible: false });
    }

    socket.onmessage = ({ data }) => {
      if (!c.live) return;
      if (typeof data !== "string") {
        if (c.leaving || !c.playback) return;
        try { c.playback.push(data, c.index); }
        catch { c.playback.stop(); acknowledge(false); }
        return;
      }
      const m = JSON.parse(data);
      if (m.t === "start") {
        c.game = m.game;
        c.turns = m.history || [];
        patch({ game: m.game });
      }
      if (m.t === "lines") {
        if (c.said === null && !c.turns.length) c.opening = m.lines;
        exchange(m.game, m.lines);
        patch({ nudge: c.hints.begin(m.game.turn) });
        if (c.leaving) return;
        c.speaking = true;
        c.interruptible = m.interruptible;
        c.index = 0;
        c.playback = new Playback(c.context, voice, m.rate, index => {
          const line = m.lines[index];
          if (c.spokeAt) { c.waited = Math.round(performance.now() - c.spokeAt); c.spokeAt = 0; }
          patch({ phase: "talking", speaker: line.name, who: line.who, caption: line.text,
            interruptible: c.interruptible, status: "Talking" });
        });
        if (c.context.state !== "running") c.context.resume().catch(() => {});
      }
      if (m.t === "nudge" && !c.leaving && !c.finished) {
        const nudge = c.hints.receive(m.turn, m.text);
        if (nudge && !c.sent) patch({ nudge });
      }
      if (m.t === "captions" && !c.leaving) patch({ caption: m.text, speaker: "Audio interrupted" });
      if (m.t === "next_line") c.index = m.index;
      if (m.t === "audio_end") c.playback?.finish(acknowledge);
      if (m.t === "listening" && !c.leaving) {
        if (!c.began) {
          c.began = performance.now();
          if (scenario.kind !== "stall") c.ticker = setInterval(() => patch({ seconds: (performance.now() - c.began) / 1000 }), 250);
        }
        c.game = m.game || c.game;
        if (c.game.elapsed != null && c.turns.length) c.turns.at(-1).elapsed = c.game.elapsed;
        c.frameAt = performance.now();
        c.speaking = c.sent = false;
        // A hint may have landed during playback while the previous answer was still marked sent.
        patch({ game: c.game, phase: "listening", status: "Your turn. Speak.", interruptible: false,
          nudge: c.hints.forTurn(c.game.turn) });
      }
      if (m.t === "heard") {
        c.said = m.text;
        c.sent = true;
        if (m.game) exchange(m.game, []);
        if (!c.leaving) patch({ phase: "thinking", heard: m.text, nudge: "", status: "Thinking" });
      }
      if (m.t === "again" && !c.leaving) {
        c.sent = false;
        patch({ phase: "missed", status: "Missed that. Say it again.", nudge: c.hints.forTurn(c.game.turn) });
      }
      if (m.t === "retry" && !c.leaving) {
        c.sent = true;
        patch({ phase: "retry", status: "Answer saved. Retry?" });
      }
      if (m.t === "result" && !c.finished) {
        c.finished = c.speaking = true;
        c.unwatch();
        patch({ paused: false });
        clearInterval(c.ticker);
        clearInterval(c.watch);
        clearTimeout(c.leaveTimer);
        cancelAnimationFrame(c.frame);
        c.playback?.stop();
        c.stream.getTracks().forEach(track => track.stop());
        c.result = { ...m.result, opening: c.opening, id: m.call_id, started_at: m.started_at };
        handlers.current.onResult(c.result, c.turns);
        c.coachTimer = setTimeout(() => { coach(null); socket.close(); }, 25000);
      }
      if (m.t === "debrief") coach(m.debrief);
      if (m.t === "end" && m.why) { c.serverError = true; why = m.why; }
    };
    socket.onclose = () => drop(why);
    mic.port.onmessage = ({ data }) => {
      c.frameAt = performance.now();
      if (c.speaking || c.sent || !c.live || socket.readyState !== 1) return;
      if (c.muted) data = new ArrayBuffer(data.byteLength);      // silence, not nothing: what they said before muting still ends as a turn
      socket.send(data);
      let peak = 0;
      for (const sample of new Int16Array(data)) peak = Math.max(peak, Math.abs(sample));
      c.loud = Math.min(1, peak / 12000);
      if (peak > 2500) c.spokeAt = performance.now();
    };
  }, [stop]);

  /**
   * Cut the call. Once the player has said something the call is scored and coached like any other: the server is told,
   * the result arrives as usual, and this returns true. Before that the call just ends and this returns false.
   */
  const hangUp = useCallback(() => {
    const c = call.current;
    if (c?.began && !c.finished && c.socket?.readyState === 1) {
      if (c.leaving) return true;
      c.leaving = c.speaking = true;
      c.unwatch();
      c.playback?.stop();
      c.playback = null;
      c.stream.getTracks().forEach(track => track.stop());
      c.socket.send("hangup");
      setView(v => ({ ...v, phase: "leaving", status: "Hanging up", heard: "", paused: false }));
      c.leaveTimer = setTimeout(() => {
        if (call.current === c && !c.finished) { stop(); handlers.current.onDropped("Could not confirm the last answer. Check My profile for the result."); }
      }, 23000);
      return true;
    }
    c?.socket?.close(1000, "hangup");      // for the server's log: pressed, not dropped
    stop();
    return false;
  }, [stop]);

  /** Stop or start sending the player's voice. The caller hears silence meanwhile. Lasts until it is pressed again. */
  const mute = useCallback(() => {
    const c = call.current;
    if (!c) return;
    c.muted = !c.muted;
    setView(v => ({ ...v, muted: c.muted }));
  }, []);

  /** "I have finished speaking." The server answers what it has heard so far, without waiting for a silence that a noisy room never gives. */
  const send = useCallback(() => {
    const c = call.current;
    if (!c?.live || c.speaking || c.sent || c.socket?.readyState !== 1) return;
    c.sent = true;
    c.spokeAt = performance.now();
    c.socket.send("send");
    setView(v => ({ ...v, phase: "sending", status: "Sending" }));
  }, []);

  const interrupt = useCallback(() => {
    const c = call.current;
    if (!c?.live || !c.interruptible || c.leaving || c.socket?.readyState !== 1) return;
    c.playback?.stop();
    c.playback = null;
    c.socket.send("interrupt");
    c.speaking = c.sent = c.interruptible = false;
    c.frameAt = performance.now();
    setView(v => ({ ...v, phase: "listening", interruptible: false, nudge: c.hints.forTurn(c.game.turn) }));
  }, []);

  const retry = useCallback(() => {
    const c = call.current;
    if (!c?.live || c.leaving || c.socket?.readyState !== 1) return;
    c.socket.send("retry");
    setView(v => ({ ...v, phase: "sending" }));
  }, []);

  /** The browser paused the sound, and lets it start again only from a tap. */
  const resume = useCallback(() => { call.current?.context?.resume().catch(() => {}); }, []);

  const sawHint = useCallback(turn => {
    const c = call.current;
    if (!c?.live || c.finished || c.leaving || c.speaking || c.sent || c.socket?.readyState !== 1) return;
    if (c.hints.acknowledge(turn)) c.socket.send("hint_seen " + turn);
  }, []);

  return { ...view, stage, start, ready, stop, hangUp, mute, send, interrupt, retry, resume, sawHint };
}
