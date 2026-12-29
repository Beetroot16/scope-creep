import { useEffect, useRef, useState } from "react";
import { castOf, sceneOf } from "../cast.jsx";
import { together } from "../format.js";
import { Arrow, Check, Cross, Share } from "../ui.jsx";
import { shareFile, storyImage, storyLine } from "../story.js";
import "../story.css";

function Camera() {
  return <span className="ig-story-camera" aria-hidden="true">
    <svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <rect x="2.5" y="2.5" width="19" height="19" rx="5.5"/>
      <circle cx="12" cy="12" r="4.5"/><circle cx="18" cy="6.5" r="1.2" fill="currentColor" stroke="none"/>
    </svg>
  </span>;
}

function Preview({ scenario, score, won, deal, portrait, link, onClose }) {
  const dialog = useRef(null);
  const tagline = storyLine(scenario, won, deal);
  const [image, setImage] = useState(null);
  const [failed, setFailed] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [error, setError] = useState("");
  const [copy, setCopy] = useState("");

  useEffect(() => {
    const modal = dialog.current;
    modal.showModal();
    let url, closed = false;
    storyImage({ scenario, score, won, tagline, portraitRoot: portrait.current, castOf, background: sceneOf(scenario)["--bg"] })
      .then(blob => {
        if (closed) return;
        // A file name can give away the subject of a personal call.
        const name = `scope-creep-${score}.png`;
        url = URL.createObjectURL(blob);
        setImage({ url, name, file: shareFile(navigator, blob, name) });
      })
      .catch(() => { if (!closed) setFailed(true); });
    return () => {
      closed = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [scenario, score, won, tagline, portrait]);

  async function share() {
    // Have the file ready *before* this tap so the share sheet has user activation.
    setSharing(true);
    setError("");
    try {
      await navigator.share({ files: [image.file] });
    } catch (error) {
      if (error.name !== "AbortError") setError("Sharing didn’t open. Save the image and add it from your gallery.");
    } finally {
      setSharing(false);
    }
  }

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(link);
      setCopy("done");
    } catch {
      setCopy("manual");
    }
  }

  return <dialog ref={dialog} className="ig-story-sheet" aria-labelledby="ig-story-title" onClose={onClose}
    onClick={event => { if (event.target === dialog.current) dialog.current.close(); }}>
    <div className="ig-story-inner">
      <button className="round ig-story-close" aria-label="Close story preview" onClick={() => dialog.current.close()}><Cross size={22}/></button>
      <h2 className="display" id="ig-story-title">Instagram Story</h2>
      <div className="ig-story-art">
        {image ? <img src={image.url} alt={`Scope Creep with ${together(scenario)}, ${score} points. ${won ? "Won" : "Lost"}. ${tagline}`}/> :
          <p role="status">{failed ? "Couldn’t make the image. Try reopening the preview or share the link below." : "Making your Story…"}</p>}
      </div>
      <div className="ig-story-actions">
        {image && <p>{image.file ? "Choose Instagram, then Stories. If it’s missing, save the image and add it from your gallery." :
          "Save the image, then add it to your Story in Instagram."}</p>}
        {image?.file && <button className="soft ig-story-primary" disabled={sharing} onClick={share}><Share/>Share image</button>}
        {image && <a className={`soft ${image.file ? "" : "ig-story-primary"}`} href={image.url} download={image.name}>
          <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/></svg>
          Save image
        </a>}
        {error && <p role="alert">{error}</p>}
        <button className="ig-story-copy" onClick={copyLink} aria-live="polite">{copy === "done" && <Check/>}{copy === "done" ? "Copied for your Link sticker" : "Copy challenge link"}</button>
        {copy === "manual" && <input aria-label="Challenge link" readOnly value={link} onFocus={event => event.target.select()} />}
      </div>
    </div>
  </dialog>;
}

export default function StoryShare(props) {
  const [open, setOpen] = useState(false);
  return <>
    <button className="ig-story-trigger" aria-haspopup="dialog" onClick={() => setOpen(true)}>
      <Camera/>Share to Instagram Stories <Arrow size={19}/>
    </button>
    {open && <Preview {...props} onClose={() => setOpen(false)}/>}
  </>;
}
