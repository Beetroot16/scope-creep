import { Character } from "../cast.jsx";
import { Arrow, Back } from "../ui.jsx";
import "../profile.css";

export function AccountNav({ page, onBack, onSignOut }) {
  const detail = page === "detail";
  return <nav className="account-nav" aria-label="Navigation">
    <a className="catalog-logo display" href="#">Scope Creep</a>
    <button aria-label={detail ? "Back to my profile" : "Back to all calls"} onClick={onBack}><Back/>{detail ? "My profile" : "Calls"}</button>
    <a href={page === "leaderboard" ? "#profile" : "#leaderboard"}>{page === "leaderboard" ? "My profile" : "Leaderboard"}</a>
    {onSignOut && <button className="logout" onClick={onSignOut}>Sign out</button>}
  </nav>;
}

function AccountArt({ board }) {
  return <div className={board ? "account-art podium" : "account-art deck"} aria-hidden="true">
    {(board ? ["chaiwala","client","founder"] : ["pm","papa","mummy"]).map((id, i) =>
      <div className="portrait" key={id}>
        <Character id={id} size={board ? 136 : 174} tall={324} eyes={board ? 92 : 117}/>
        {board && <b className="display">{[2,1,3][i]}</b>}
      </div>)}
    {board && <svg viewBox="0 0 90 64" fill="currentColor"><path d="M11 55 0 9 28 27 44 0 62 27 90 9 77 55Z"/><path d="M11 59H77V64H11Z"/></svg>}
  </div>;
}

export function AccountGate({ page, account, notice, onSignIn, onBack }) {
  const board = page === "leaderboard";
  return <main className="screen scroll profile account-gate">
    <AccountNav page={page} onBack={onBack}/>
    <div className="gate-body">
      <div>
        <h1 className="display">{board ? "Leaderboard" : "My profile"}</h1>
        <p>{board ? "See where you rank. Your best score on each call counts toward your total. Custom calls don’t count." :
          "Revisit your calls, see where the conversation turned and try your coach’s advice next time."}</p>
        {notice && <p className="notice" role="alert">{notice}</p>}
        {account.checked ? account.needed
          ? <button className="account-action" onClick={onSignIn}>Sign in with Google <Arrow/></button>
          : <p>Accounts are unavailable in this version.</p>
          : !notice && <p role="status">Checking sign-in…</p>}
        <button className="gate-browse" onClick={onBack}>Browse calls</button>
      </div>
      <AccountArt board={board}/>
    </div>
  </main>;
}
