import { Fragment, useEffect, useState } from "react";

/* Small shared pieces: icons, text that animates in, and the pill button. */

const Icon = ({ children, size = 26, w = 2.3, fill = "none" }) => (
  <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill={fill} stroke="currentColor" strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{children}</svg>
);
const HANDSET = "M6.6 3.2l2.7-.6c.6-.1 1.200.2 1.400.8l1.200 3c.2.5 0 1.100-.4 1.400l-1.700 1.300a11.600 11.600 0 0 0 5.100 5.100l1.300-1.700c.3-.4.9-.6 1.400-.4l3 1.200c.6.2.9.8.8 1.400l-.6 2.700c-.1.6-.7 1-1.300 1C10.600 18.400 5.600 13.400 5.600 4.500c0-.6.4-1.200 1-1.300z";
export const Phone = ({ size }) => <Icon size={size} fill="currentColor" w={0}><path d={HANDSET} /></Icon>;
export const PhoneDown = ({ size }) => <Icon size={size} fill="currentColor" w={0}><path d={HANDSET} transform="rotate(135 12 12)" /></Icon>;
export const Arrow = ({ size }) => <Icon size={size}><path d="M5 12h14M13 6l6 6-6 6" /></Icon>;
export const Back = () => <Icon><path d="M19 12H5M11 6l-6 6 6 6" /></Icon>;
export const Find = ({ size = 22 }) => <Icon size={size} w={2.8}><circle cx="10.5" cy="10.5" r="6.5" /><path d="M15.500 15.500L21 21" /></Icon>;
export const Lock = ({ size = 18 }) => <Icon size={size} w={2.6}><rect x="5" y="11" width="14" height="10" rx="3" fill="currentColor" stroke="none" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></Icon>;
export const Check = ({ size = 18 }) => <Icon size={size} w={3.4}><path d="M5 12.5l5 5L19 7" /></Icon>;
export const Cross = ({ size = 18 }) => <Icon size={size} w={3.2}><path d="M6 6l12 12M18 6L6 18" /></Icon>;
export const Mic = ({ size = 22 }) => <Icon size={size}><rect x="8.5" y="2.5" width="7" height="12" rx="3.500" fill="currentColor" stroke="none" /><path d="M5 11.500a7 7 0 0 0 14 0M12 18.500v3" /></Icon>;
export const MicOff = ({ size = 22 }) => <Icon size={size}><path d="M8.500 6a3.500 3.500 0 0 1 7 0v5M8.500 9.500V11a3.500 3.500 0 0 0 5 3.150M5 11.500a7 7 0 0 0 10.800 5.900M19 11.500a7 7 0 0 1-.8 3.200M12 18.500v3M3.500 3.500l17 17" /></Icon>;
export const Send = ({ size = 24 }) => <Icon size={size} fill="currentColor" w={1.6}><path d="M3.500 4.300 21 12 3.500 19.700 6.200 13.200 14 12 6.200 10.800z" /></Icon>;
export const Quote = ({ size = 18 }) => <Icon size={size} fill="currentColor" w={0}><path d="M4 13c0-4 2-7 6-8l.8 1.800C8.600 7.600 7.800 9 7.700 10.400H10.500V17H4zm9.500 0c0-4 2-7 6-8l.8 1.800c-2.200.8-3 2.200-3.100 3.600H20V17h-6.500z" /></Icon>;
export const Again = ({ size }) => <Icon size={size}><path d="M4 12a8 8 0 1 0 2.600-5.900M4 4v5h5" /></Icon>;
export const Share = ({ size = 20 }) => <Icon size={size}><path d="M12 15V3M7 8l5-5 5 5M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6" /></Icon>;
export const Sound = ({ on }) => <Icon size={22}><path d="M4 10v4h4l5 4V6l-5 4z" fill="currentColor" />{on ? <path d="M16.500 9a4.500 4.500 0 0 1 0 6M19 6.500a8 8 0 0 1 0 11" /> : <path d="M17 9.500l5 5M22 9.500l-5 5" />}</Icon>;
export const Pause = ({ size = 18 }) => <Icon size={size} fill="currentColor" w={0}><rect x="6" y="5" width="4.500" height="14" rx="1.500" /><rect x="13.500" y="5" width="4.500" height="14" rx="1.500" /></Icon>;
export const Play = ({ size = 18 }) => <Icon size={size} fill="currentColor" w={0}><path d="M8 5.2v13.6c0 .8.9 1.300 1.600.8l10-6.800a1 1 0 0 0 0-1.600l-10-6.800C8.900 3.900 8 4.400 8 5.200z" /></Icon>;
export const Flag = ({ size = 16 }) => <Icon size={size} w={2.6}><path d="M6 21V4" /><path d="M6 4h11l-2.500 4L17 12H6z" fill="currentColor" /></Icon>;
export const Bulb = () => <Icon size={23} w={2}>
  <path d="M9 17c0-3-3-3-3-7a6 6 0 0 1 12 0c0 4-3 4-3 7Z" fill="var(--cream)" />
  <path d="M9.5 20h5M11 22.5h2M12 17v-5m-2-2 2 2 2-2" />
  <path className="rays" d="M12 1v.5M4 3l1 1M1 10h1.5M20 3l-1 1M23 10h-1.5" />
</Icon>;

/** A headline whose letters drop in one by one. tilt is [degrees, pixels down] for each letter, for words that misbehave. */
/** Each word of a text with the position of its first letter. */
function words(text) {
  let at = 0;
  return text.split(" ").map(word => { const found = [word, at]; at += word.length + 1; return found; });
}

export function Letters({ text, from = 0, tilt = [] }) {
  return (
    <span className="drop">
      <span className="sr">{text}</span>
      {words(text).map(([word, at], w) => (      // a line may break between words, never inside one
        <Fragment key={w}>
          {w > 0 && " "}
          <span className="w" aria-hidden="true">
            {[...word].map((ch, i) => (
              <span key={i} style={{ "--i": from + at + i, "--rot": `${tilt[at + i]?.[0] ?? 0}deg`, "--dy": `${tilt[at + i]?.[1] ?? 0}px` }}>{ch}</span>
            ))}
          </span>
        </Fragment>
      ))}
    </span>
  );
}

/** Words that arrive the way they are spoken. */
export function Words({ text }) {
  return <span key={text}>{text.split(" ").map((word, i) => <span key={i}><span className="word" style={{ "--i": i }}>{word}</span>{" "}</span>)}</span>;
}

/** A number that counts up to its value. */
export function Count({ to, ms = 1100 }) {
  const [n, setN] = useState(0);
  useEffect(() => {
    if (!to || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return setN(to);
    let frame;
    const began = performance.now();
    const step = now => {
      const t = Math.min(1, (now - began) / ms);
      setN(Math.round(to * (1 - Math.pow(1 - t, 3))));
      if (t < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [to, ms]);
  return n;
}

/** How many calls the player can still make. null means no limit. */
export const Tokens = ({ left }) => <span className="tokens"><b>{left ?? "No limit"}</b>{left === null ? "" : left === 1 ? " token" : " tokens"}</span>;

/** The main action on a screen: a wide pill with an icon at the end. */
export function Go({ children, icon = <Arrow />, className = "", ...rest }) {
  return <button className={`go ${className}`} {...rest}><span>{children}</span>{icon}</button>;
}

/** Font size for a caller's name, so "Papa" is huge and "Reeva, Gunjan & Kuhu" still fits. In --u units. */
export const nameSize = (text, big = 84) => (text.length <= 5 ? big : text.length <= 8 ? big * 0.76 : text.length <= 11 ? big * 0.6 : text.length <= 13 ? big * 0.56 : big * 0.5);
