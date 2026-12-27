import { useId } from "react";

// A continuous skyline behind the cast. All scenery is decorative.
const windows = Array.from({ length: 9 }, (_, i) => i);
function Skyline() {
  return Array.from({ length: 22 }, (_, i) => {
    const y = 182 + (i * 137) % 147;
    return <g key={i} transform={`translate(${i * 58 - 16} ${y})`}>
      <path fill={i % 2 ? "#382353" : "#582956"} d="M0 400V0h12v-9h24v9h24v400Z"/>
      {windows.map(j => <rect key={j} x={8 + (j % 3) * 17} y={13 + Math.floor(j / 3) * 26} width="9" height="15"
        fill={(j * 19 + i) % 5 < 2 ? "#ffcf77" : "#241b43"} opacity=".65"/>)}
    </g>;
  });
}

function ChaiStand() {
  return <>
    <path d="M1012 0v460h210V0" fill="#552043"/>
    <path fill="#291633" d="M1032 120h180v350h-180z"/>
    {[232,320,408].map(y => <g key={y} transform={`translate(1040 ${y})`}>
      <rect y="-10" width="180" height="14" fill="#b64c3d"/>
      {[0,1,2,3].map(i => <g key={i} transform={`translate(${i*44} -66)`}>
        <rect width="34" height="53" rx="7" fill={["#d67636","#9d454b","#e9924b","#ffb14d"][i]}/>
        <path d="M0 0h34M7 9v12" stroke="#ffce7d" strokeWidth="5" strokeLinecap="round"/>
        <path d="M0 27h34v14H0" fill="#6e273a"/>
      </g>)}
    </g>)}
    <path d="M969 0h260v132H951Z" fill="#321937"/>
    {[0,1,2,3,4,5].map(i => <path key={i} transform={`translate(${935+i*52} 0)`}
      d="M65 0h52L52 128v10q-26 38-52 0v-10Z" fill={i%2 ? "#ffd085" : "#d63542"} stroke="#6c2337" strokeWidth="3"/>)}
    <path d="M609 468h626v138H609z" fill="#421833"/>
    <path d="M609 462h626" stroke="#ff9561" strokeWidth="11"/>
    {[0,1].map(i => <g key={i} transform={`translate(${1020+i*66} 377)`}>
      <path d="M0 0h54l-6 80H8Z" fill="#f7b18a" stroke="#281234" strokeWidth="4"/>
      <path d="M3 11h48l-5 61H10Z" fill="#b74d23"/>
      <path d="M8 4l6 50" stroke="#ffe9b0" strokeWidth="5" strokeLinecap="round"/>
      <path className="chai-steam" d="M26 -12c-25-27 23-32 1-66" fill="none" stroke="#ffedbf" strokeWidth="6" strokeLinecap="round"/>
    </g>)}
  </>;
}

function Interior({ office }) {
  return <>
    <path d="M480 100h720M570 0v500M954 0v500M480 390h720" stroke="#261735" strokeWidth="18"/>
    <path d="M960 0h240v560H960Z" fill={office ? "#383464" : "#a43851"}/>
    <path d="M996 119h158v186H996Z" stroke="#301839" strokeWidth="12" fill="#ffd885"/>
    <circle cx="1075" cy="195" r="35" fill="#f57031"/>
    <path d="M1003 259l55-39 91 55v24h-146Z" fill="#863657"/>
    <path d="M1003 278l89-38 57 28v31h-146Z" fill="#432858"/>
    {office ? <g transform="translate(915 351)">
      <rect width="320" height="180" rx="16" fill="#211535" stroke="#6863a8" strokeWidth="6" transform="skewX(-8)"/>
      <circle cx="145" cy="82" r="17" fill="#9084cc"/>
    </g> : <g fill="#143147">
      {[0,1,2,3,4].map(i => <ellipse key={i} cx="1060" cy="405" rx="24" ry="95" transform={`rotate(${i*32-64} 1060 490)`}/>)}
      <path d="M985 450h150l-24 132h-102Z" fill="#ee7545"/>
    </g>}
    <path d="M655 0v120" stroke="#24142d" strokeWidth="5"/>
    <ellipse cx="655" cy="155" rx="24" ry="22" fill="#fff7ae"/>
    <path d="M594 156q61-117 122 0Z" fill="#1c1233"/>
  </>;
}

// The Bandra café, seen from the pavement. Leave the middle free for Jatin.
function Cafe({ christmas }) {
  const bulbs = Array.from({length:22}, (_,i) => i);
  return <g>
    <path d="M0 0H1200V568H0Z" fill="#80334a"/>
    <path d="M0 100H1200V449H0Z" fill="#401934"/>
    <path d="M411 118H1200V430H411Z" fill="#f9ae5a"/>
    <path d="M572 112H1200V304H572Z" fill="#a74b3c"/>
    <path d="M591 121H1200V246H591Z" fill="#733044"/>
    {[0,1].map(row=><g key={row} transform={`translate(0 ${row*58})`}>
      {bulbs.map(i=><g key={i} transform={`translate(${598+i*29} 137)`}>
        <rect width="22" height="34" rx="6" fill={["#e87741","#ffc877","#a1cbb0","#e49267"][i%4]}/>
        <path d="M0 2h22" stroke="#432241" strokeWidth="5"/>
        <path d="M4 20h14" stroke="#67303d" strokeWidth="9"/>
      </g>)}
      <path d="M570 176H1200" stroke="#462032" strokeWidth="10"/>
    </g>)}
    <path d="M584 308h620v123H584Z" fill="#843741"/>
    <path d="M580 309h620" stroke="#552033" strokeWidth="15"/>
    <path d="M580 300h620" stroke="#ffd07d" strokeWidth="6"/>
    <g transform="translate(991 223)">
      <rect width="167" height="78" rx="7" stroke="#48213c" strokeWidth="7" fill="#563443"/>
      {[0,1].map(row=><g key={row} transform={`translate(0 ${row*34})`}>
        {[0,1,2,3,4].map(i=><g key={i} transform={`translate(${9+i*31} 9)`}>
          <path d="M1 11h26l-4 13H5Z" fill="#d9773c"/>
          <path d="M0 14Q-1 5 7 7Q12 -5 21 7Q30 6 27 14Z" fill={row ? "#fcac7c":"#fff1be"}/>
          <circle cx="14" cy="3" r="3.5" fill="#fa4f57"/>
        </g>)}
        <path d="M0 36h167" stroke="#d28c61" strokeWidth="4"/>
      </g>)}
      <path d="M6 72L55 3H92L40 72ZM52 72L105 3H114L60 72Z" fill="#fff3ca" opacity=".23"/>
    </g>
    {[619,772,1020,1132].map(x=><g key={x} className={x>1000 ? "cafe-lamp" : undefined} transform={`translate(${x} 0)`}>
      <path d="M0 0v156" stroke="#421831" strokeWidth="5"/>
      <circle cy="174" r="47" fill="#ffdc66" opacity=".21"/>
      <circle cy="177" r="15" fill="#ffef9c"/>
      <path d="M-34 174Q0 105 34 174Z" fill="#2f2035"/>
    </g>)}
    <path d="M564 0v441M708 0v441M968 0v441M1171 0v441M427 429h784" stroke="#39182e" strokeWidth="17"/>
    <path d="M0 0H1200V94H0Z" fill="#b93842"/>
    {Array.from({length:18},(_,i)=><path key={i} transform={`translate(${365+i*50} 0)`} d="M26 10h50L50 96v8q-25 30-50 0v-8Z" fill={i%2?"#c73542":"#ffda96"}/>)}
    <path d="M420 25H1200" stroke="#502139" strokeWidth="50"/>
    {christmas && bulbs.map(i=><g key={i} transform={`translate(${426+i*38} ${13+23*Math.abs(Math.sin(i*Math.PI/7))})`}>
      <ellipse rx="27" ry="13" fill={i%2?"#17554a":"#20705a"}/>
      <circle r="10" fill="#ffd359" opacity=".28"/><circle r="4.5" fill={i%3?"#ffef95":"#ff5957"}/>
    </g>)}
    <g className="cafe-sign" transform="translate(621 124) scale(.88)">
      <path d="M-56 0v-62M56 0v-62" stroke="#281628" strokeWidth="6"/>
      <rect x="-92" y="-29" width="184" height="135" rx="20" fill="#32182d" stroke="#ffb450" strokeWidth="5"/>
      <path d="M-31 10h54v8q0 24-25 24t-29-24ZM24 15q28-3 15 12l-18 4" fill="#ffdc94"/>
      <path d="M-28 45h55M-15 2q-8-6 0-14M-1 2q-9-7 0-17M13 2q-9-6 0-14" stroke="#ffdf99" strokeWidth="4" strokeLinecap="round" fill="none"/>
      <text textAnchor="middle" y="88" fill="#ffcf80" fontFamily="var(--display)" fontSize="42" letterSpacing="4">CAFÉ</text>
    </g>
    <path d="M0 436h1200v132H0Z" fill="#56223a"/>
    {[622,1088].map(x=><g key={x} transform={`translate(${x} 427)`}>
      <path d="M-80 114v-85q0-27 30-26v111M77 114v-85q0-27-30-26v111" fill="none" stroke="#251732" strokeWidth="12"/>
      <path d="M0 0v100m-33 0h66" stroke="#24132f" strokeWidth="14" strokeLinecap="round"/>
      <ellipse rx="85" ry="12" fill="#df7842" stroke="#431e34" strokeWidth="8"/>
      <path d="M-13-3l-5-30h33L11-3Z" fill="#fff5be"/>
      <path d="M-5-33q-8-11 4-21 14 13 3 21" fill="#ffbb36"/>
      <circle cy="-37" r="34" fill="#ffde65" opacity=".17"/>
    </g>)}
    {christmas && <g transform="translate(486 291)">
      <path fill="#103343" d="M0 0l59 81h-20l45 61H61l58 86h-238l58-86h-23l45-61h-20Z"/>
      <path d="M-40 69q45 21 80-8m-100 46q70 40 127 8m-155 67q82 34 169-7" stroke="#ffd67a" strokeWidth="5" fill="none"/>
      <path fill="#ffdb59" d="M0-31l9 21 23 1-18 14 6 24L0 14l-20 15 6-24-18-14 23-1Z"/>
      {[0,1,2,3,4,5,6].map(i=><circle key={i} cx={Math.sin(i*2.7)*i*12} cy={48+i*25} r="9" fill={i%2?"#ef3650":"#ffdb77"}/>)}
    </g>}
  </g>;
}

function Coast() {
  return <>
    <path d="M0 294H1200V568H0Z" fill="#187988"/>
    <path d="M0 300H1200M655 319h173m-140 14h130m-148 12h134m-91 16h97m-88 13h47" stroke="#ffc583" strokeWidth="6" strokeLinecap="round"/>
    <path d="M0 425Q630 310 1210 423V568H0Z" fill="#e49562"/>
    <path className="tide" d="M0 424Q403 343 785 372T1230 395" stroke="#ffe7bb" strokeWidth="14" fill="none"/>
    <path d="M0 511Q320 410 707 452T1200 465V568H0Z" fill="#a74959"/>
    <path d="M927 311h73l-13 10h-48Z M962 307v-57l-34 57Z M966 307v-45l29 45Z" fill="#402049"/>
    {[0,1].map(i=><g key={i} fill="#26163e" transform={i ? "translate(1050 133)" : "translate(579 209) scale(-.68 .68)"}>
      <path d="M0 0Q133 159 128 490H69Q96 144 0 0"/>
      {[-80,-44,0,43,85,126,172].map(a=><path key={a} transform={`rotate(${a})`} d="M0 0Q-99 -86 -182 31L-122 14L-125 5L-115 12L-87 5L-91 -4L-80 3Q-35 -5 0 0"/>)}
    </g>)}
    <path d="M546 128q12-7 28 6 7-14 24-15m23 30q11-5 17 5 6-10 14-8" fill="none" stroke="#472143" strokeWidth="4"/>
  </>;
}

function Classroom() {
  return <>
    <path d="M592 0h608v568H592Z" fill="#da996d"/>
    <path d="M633 85h527v289H633Z" fill="#195455" stroke="#663846" strokeWidth="16"/>
    <path d="M663 145l87-12m-87 21l50-6m-47 45h76m-76 12h47m333-31v88h79l-79-88m23 88v-22h-23m37-117h41m-17 9h10" fill="none" stroke="#f6eac4" strokeWidth="4" opacity=".8"/>
    <path d="M632 372h540" stroke="#fee1a2" strokeWidth="11"/>
    <circle cx="882" cy="52" r="36" fill="#fff0cf" stroke="#342542" strokeWidth="7"/>
    <path d="M882 27v24l19 8" stroke="#342542" strokeWidth="6" fill="none" strokeLinecap="round"/>
    {[0,1].map(i=><g key={i} transform={`translate(${506-i*80} ${415+i*90})`}>
      <path d="M0 0h850v115H0Z" fill="#57294a"/><path d="M0 0h850" stroke="#9d5550" strokeWidth="21"/>
      <path d="M44 -12v-64h173v64m250 0v-64h173v64" fill="#934a44" stroke="#723843" strokeWidth="8"/>
    </g>)}
  </>;
}

function MusicShop() {
  return <g>
    <path d="M530 0H1200V568H530Z" fill="#692142"/>
    {[0,1,2,3].map(i=><g key={i} transform={`translate(${624+152*i} 92) rotate(${i%2?8:-8})`}>
      <path fill={["#eb7752","#ffb734","#a597f5","#ff895a"][i]} stroke="#311632" strokeWidth="7"
        d="M0 130C-73 99-34 180-49 201C-118 300 103 302 49 201C34 179 74 99 0 130Z"/>
      <path d="M-9 180V0l-7-25h32L9 0v180" fill="#391634"/>
      <circle cy="187" r="21" fill="#311632" stroke="#ffe9b7" strokeWidth="4"/>
      <path d="M-22 231h44" stroke="#401430" strokeWidth="11"/>
    </g>)}
    <path d="M530 429h670V568H530Z" fill="#301830"/>
  </g>;
}

function Monitors() {
  return <>
    <path d="M360 0H1200V568H360Z" fill="#19234a"/>
    {[0,1,2,3,4,5].map(i=><g key={i} transform={`translate(${477+240*(i%3)} ${100+181*Math.floor(i/3)})`}>
      <rect width="220" height="155" rx="10" fill="#112742" stroke="#080e2c" strokeWidth="10"/>
      <path d="M19 29h84m-84 17h55m-55 74h89" stroke="#5dbcc5" strokeWidth="6" opacity=".55"/>
      <path d="M18 96h51l10-28 14 35 12-15h92" stroke={i%2?"#ff5674":"#40efb8"} strokeWidth="4" fill="none"/>
      <circle cx="182" cy="32" r="7" fill="#ff4169"/>
    </g>)}
  </>;
}

const places = {
  chai:"stall", goa:"coast", guitar:"music", exam:"class", flight:"airport", bank:"office", insurance:"office",
  crush:"cafe", cafe:"cafe", stranger:"cafe", genshin:"screens", anime:"home",
};
const byPack = { Office:"office", Work:"office", Family:"home", Caught:"home", Marathi:"home", Campus:"class", Scams:"screens" };

export default function CallBackdrop({ scenario }) {
  const id = useId();
  const place = places[scenario.id] || byPack[scenario.pack] || "street";
  const office = place === "office";
  const coast = place === "coast";
  return (
    <svg className="call-backdrop" data-place={place} viewBox="0 0 1200 568" preserveAspectRatio="xMaxYMid slice" aria-hidden="true">
      <defs>
        <linearGradient id={id} x2="0" y2="1">
          <stop stopColor={office ? "#23205c" : coast ? "#544eb4" : "#802e66"}/>
          <stop offset=".48" stopColor={office ? "#a784f0" : coast ? "#ff9860" : "#ff8645"}/>
          <stop offset=".8" stopColor="#ffe49a"/>
        </linearGradient>
      </defs>
      <path fill={`url(#${id})`} d="M0 0h1200v568H0Z"/>
      <circle cx="741" cy="212" r="154" fill="#ffe7a0" opacity=".16"/>
      <circle cx="741" cy="212" r="118" fill="#fff0ab"/>
      <path d="M550 154h166m-120 11h87m153-20h155m-109-9h169" stroke="#ffdfab" strokeWidth="6" strokeLinecap="round" opacity=".7"/>
      {place === "cafe" ? <Cafe christmas={scenario.id === "cafe"}/> : coast ? <Coast/> : <>
        <g opacity=".68"><Skyline/></g>
        <path d="M0 337h605v-41h85v34h217v-47h52v43h170v282H0Z" fill="#2a193c"/>
        {(office || place === "home") && <Interior office={office}/>}
        {place === "class" && <Classroom/>}
        {place === "music" && <MusicShop/>}
        {place === "screens" && <Monitors/>}
        {place === "airport" && <g fill="#231934">
          <path d="M500 312h700M960 0v540M610 0v540" stroke="currentColor" strokeWidth="19"/>
          <path d="M775 154l108 9 73-71 23 2-44 70 81 5q43 8 12 18l-98 3 35 58-27 1-57-60-73-5Z" transform="rotate(-14 896 172)"/>
        </g>}
        {["stall","street"].includes(place) && <>
        <path d="M325 28Q693 214 1030 35M231 15Q640 292 1110 3" stroke="#371836" strokeWidth="4" fill="none"/>
        {[0,1,2,3,4,5,6].map(i => <g key={i} transform={`translate(${395+i*93} ${61+65*Math.sin(i*.49)})`}>
          <path d="M0 -8v25" stroke="#25122f" strokeWidth="5"/>
          <circle cy="25" r="22" fill="#ffe48c" opacity=".22"/><circle cy="25" r="9" fill="#fff5ad"/>
        </g>)}
        <path d="M517 171q14-7 23 7 6-15 20-16m41 30q10-4 16 5 6-9 14-8" stroke="#432245" strokeWidth="4" fill="none"/>
        {place === "stall" && <ChaiStand/>}
        </>}
      </>}
    </svg>
  );
}
