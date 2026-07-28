const BASE_URL    = '';          // empty = same origin (served from Flask)
const API_STATE   = BASE_URL + '/api/state';
const STREAM_URL  = BASE_URL + '/stream';
const POLL_MS     = 800;         // matches ai_traffic.py FRAME_INTERVAL (~0.2s) but relaxed for browser

/* ── Phase config — max durations from ai_traffic.py constants ── */
const PH_MAX = { RED: 15, GREEN: 25, YELLOW: 5 };   // used only for progress bar fallback
const CL     = { RED:'#d92b2b', GREEN:'#16a34a', YELLOW:'#d97706' };
const MAX_BAR = 18;

/* ── State ── */
let vCount   = 0;
let waiting  = 0;
let passing  = 0;
let lastPhase = null;
let serverOk  = false;

/* ── Loader animation then reveal ── */
(function(){
  const lamps = [
    {el:document.getElementById('l0'), cls:'on-red'},
    {el:document.getElementById('l1'), cls:'on-amber'},
    {el:document.getElementById('l2'), cls:'on-green'},
  ];
  const HOLD=[900,600,800];
  let idx=0;
  function step(){
    lamps.forEach((l,i)=>{l.el.className='lamp'+(i===idx?' '+l.cls:'');});
    if(idx<lamps.length-1){idx++;setTimeout(step,HOLD[idx-1]);}
    else{
      setTimeout(()=>{
        document.getElementById('loader').classList.add('fade');
        const app=document.getElementById('app');
        app.classList.add('visible');
        init();
        setTimeout(()=>document.getElementById('loader').remove(),700);
      },HOLD[idx]);
    }
  }
  setTimeout(step,200);
})();
  const ttl      = d.detection_ttl;
  const actDets  = d.active_persistent_detections;
  const latency  = d.last_latency;
  const c        = CL[phase] || '#888';

  /* ── Main page signal ── */
  pt.textContent = phase; pt.style.color = c;



  document.getElementById('pG').className = 'ped-l' + (pedGo  ?' green':'');
  document.getElementById('pR').className = 'ped-l' + (!pedGo ?' red':'');
  const pp = document.getElementById('pedPill');
    pp.style.cssText='color:#16a34a;border-color:rgba(22,163,74,.4);background:#f0fdf4;';
    pp.innerHTML='<span>🚶</span><span>WALK — pedestrians crossing</span>';
    pp.style.cssText='color:var(--ink3);border-color:var(--bdr);background:transparent;';
    pp.innerHTML='<span>✋</span><span>DON\'T WALK</span>';

  /* ── Footer ── */
  const fp = document.getElementById('ftrPhase');
  fp.textContent = '● '+phase; fp.style.color = c;

  /* ── Count card ── */
  const paused = phase === 'RED';
  document.getElementById('bigNum').textContent = String(vCount).padStart(4,'0');
  document.getElementById('bigNum').style.opacity = paused ? '0.35' : '1';
  document.getElementById('cntCaption').textContent =
    paused ? 'counting paused — signal is red' : 'total vehicles detected';
  document.getElementById('cntBadge').className = 'cnt-badge ' + (paused ? 'paused' : 'counting');
  document.getElementById('cntLabel').textContent = paused ? 'PAUSED' : 'COUNTING';
  document.getElementById('ttlVal').textContent  = ttl.toFixed(1);

  /* ── Metrics ── */
  document.getElementById('mDet').textContent = actDets;
  document.getElementById('mTtl').textContent = ttl.toFixed(1) + 's';
  document.getElementById('mLat').textContent = (latency > 0 ? latency.toFixed(3) : '--') + 's';
  document.getElementById('mThr').textContent =
    latency > 0 ? Math.round(60 / latency) + '/min' : '--';

  /* ── Density page ── */
  document.getElementById('dvR').className = 'tl-l' + (phase==='RED'    ?' red':'');
  document.getElementById('dvA').className = 'tl-l' + (phase==='YELLOW' ?' amber':'');
  document.getElementById('dvG').className = 'tl-l' + (phase==='GREEN'  ?' green':'');


/* ── Zone style helper ── */
function zS(v){
  if(v>=11) return {bg:'#fde8e8',txt:'#791F1F',bar:'#E24B4A'};
  if(v>=6)  return {bg:'#faeeda',txt:'#633806',bar:'#EF9F27'};
  return          {bg:'#EAF3DE',txt:'#27500A',bar:'#639922'};
}

function resetCount(){ vCount=0; waiting=0; passing=0; }  document.getElementById('bvP').textContent = passing;
}
  const dp = document.getElementById('dPhTxt');
  dp.textContent = phase; dp.style.color = c;
  document.getElementById('bP').style.background = ps.bar;

  const dc = document.getElementById('dCdown');
  dc.textContent = String(rem).padStart(2,'0');
  dc.style.color = c;

  const dpf = document.getElementById('dPf');
  dpf.style.width = pct + '%'; dpf.style.background = c;

  document.getElementById('dpG').className = 'ped-l' + (pedGo  ?' green':'');
  document.getElementById('dpR').className = 'ped-l' + (!pedGo ?' red':'');
  /* ── Bar chart ── */
  document.getElementById('bvW').textContent = waiting;
  document.getElementById('bP').style.width = Math.round(passing / MAX_BAR * 100) + '%';
  document.getElementById('bW').style.width = Math.round(waiting / MAX_BAR * 100) + '%';
  document.getElementById('bW').style.background = ws.bar;

  const dpp = document.getElementById('dPedPill');
  if(pedGo){

    dpp.style.cssText='color:#16a34a;border-color:rgba(22,163,74,.4);background:#f0fdf4;';
  mt.setAttribute('fill', c);
  mt.textContent = phase==='RED'    ? 'RED — vehicles stopped'
                 : phase==='YELLOW' ? 'YELLOW — slowing down'
                 :                   'GREEN — vehicles moving';
    dpp.innerHTML='<span>🚶</span><span>WALK</span>';
  } else {

  const mt = document.getElementById('dMapTxt');
    dpp.style.cssText='color:var(--ink3);border-color:var(--bdr);background:transparent;';
    dpp.innerHTML='<span>✋</span><span>STOP</span>';
  document.getElementById('flowArr').setAttribute('opacity',
    phase==='GREEN' ? '1' : phase==='YELLOW' ? '0.4' : '0');
  document.getElementById('dSR').setAttribute('fill', phase==='RED'    ?'#ff3b30':'#333');
  document.getElementById('dSA').setAttribute('fill', phase==='YELLOW' ?'#ffcc00':'#333');
  document.getElementById('dSG').setAttribute('fill', phase==='GREEN'  ?'#34c759':'#333');
  }
  document.getElementById('zP').setAttribute('fill', ps.bg);
  document.getElementById('tcP').setAttribute('fill', ps.txt);
  document.getElementById('tcP').textContent = passing;
  document.getElementById('dPedCap').textContent =
    pedGo ? 'Pedestrians crossing — vehicles stopped'
  document.getElementById('tcW').textContent = waiting;
           : 'Vehicles moving — pedestrians wait';
  document.getElementById('zW').setAttribute('fill', ws.bg);
  document.getElementById('tcW').setAttribute('fill', ws.txt);

  const dfp = document.getElementById('dFtrPhase');
  dfp.textContent = '● '+phase; dfp.style.color = c;

  /* ── SVG density map ── */
  const ws = zS(waiting), ps = zS(passing);
  }
  } else {
  if(pedGo){
  /* ── Pedestrian ── */
  pf.style.width = pct + '%'; pf.style.background = c;
  // Progress bar: show rem / max for current phase
  const pct  = Math.min(100, (rem / maxT * 100)).toFixed(1);
  const pf   = document.getElementById('pf');
  const maxT = PH_MAX[phase] || 25;
  const cd = document.getElementById('cdown');
  cd.textContent = String(rem).padStart(2,'0'); cd.style.color = c;
  document.getElementById('vG').className = 'tl-l' + (phase==='GREEN'  ?' green':'');

  const pt = document.getElementById('phTxt');
  document.getElementById('vR').className = 'tl-l' + (phase==='RED'    ?' red':'');
  document.getElementById('vA').className = 'tl-l' + (phase==='YELLOW' ?' amber':'');
  // Track phase changes to update waiting/passing model
  } else if(phase === 'RED' && actDets === 0){
  }

    // Bleed off passing when red
    passing = Math.max(0, passing - 1);
  if(phase !== lastPhase){
      passing = Math.max(0, passing - 1);
    }
    vCount += actDets;
    // Adjust density model from live detection counts
      waiting = Math.max(0, waiting - Math.floor(actDets / 2));
    } else if(phase === 'RED'){
      waiting = Math.min(MAX_BAR, waiting + actDets);
    if(phase === 'GREEN'){
      passing = Math.min(MAX_BAR, passing + actDets);
    lastPhase = phase;
  }

  // Update vehicle count when GREEN/YELLOW (detections flowing)
  if(actDets > 0 && phase !== 'RED'){

/* ── Clock ── */
setInterval(()=>{
  document.getElementById('clock').textContent =
function applyState(d){
  const pedGo    = d.pedestrian;     // bool
  const phase    = d.phase;          // "RED" | "GREEN" | "YELLOW"
  const rem      = d.countdown;      // seconds remaining
    new Date().toLocaleTimeString('en-GB');
},1000);

/* ── Navigation ── */
/* ─────────────────────────────────────────────────────────────
   APPLY live state to all UI elements
───────────────────────────────────────────────────────────── */
  else   { pill.style.color='var(--red)'; pill.style.borderColor='#fca5a5';pill.style.background='var(--red-bg)';}
}

function nav(p){
  pill.textContent = ok ? 'LIVE' : 'OFFLINE';
  // also update inline style via classes:
  if(ok){ pill.style.color='var(--green)';pill.style.borderColor='#86efac';pill.style.background='var(--grn-bg)';}
  document.getElementById('pgMain').classList.toggle('on', p==='main');
  document.getElementById('pgDensity').classList.toggle('on', p==='density');
  window.scrollTo({top:0,behavior:'smooth'});
}
function setConnStatus(ok){
  pill.className = 'connStatus ' + (ok ? 'live' : 'err');  // css ids set on element directly
  pill.id        = 'connStatus';
  const dot  = document.getElementById('liveDot');
  const pill = document.getElementById('connStatus');
  dot.className  = 'dot-live' + (ok ? '' : ' offline');

/* ── Init ── */
function init(){
  attachStream();
    setConnStatus(false);
  }
}

  pollState();
    const res  = await fetch(API_STATE, {cache:'no-store'});
    serverOk = true;
    setConnStatus(true);
    applyState(data);
  } catch(e){
    serverOk = false;
    if(!res.ok) throw new Error('HTTP '+res.status);
    const data = await res.json();
  setInterval(pollState, POLL_MS);
  try {
}

async function pollState(){
/* ─────────────────────────────────────────────────────────────
   CAMERA STREAM — inject the real MJPEG <img> from /stream
   Falls back gracefully if stream 404s / server offline
───────────────────────────────────────────────────────────── */
function attachStream(){
  const wrap = document.getElementById('feedWrap');
  const msg  = document.getElementById('feedMsg');

  const img = document.createElement('img');
     active_persistent_detections: int,
     last_latency: float        // seconds
   }
───────────────────────────────────────────────────────────── */
  img.alt   = 'Live camera feed';
  img.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;object-fit:cover;border-radius:4px;';
     detection_ttl: float,     // DETECTION_TTL config value

     countdown: int,           // green_countdown in seconds
     pedestrian: bool,         // pedestrian crossing active
  img.onload = () => { msg.style.display = 'none'; };
  img.onerror = () => {
    setTimeout(()=>{ img.src = STREAM_URL + '?t=' + Date.now(); }, 5000);
   Response shape from ai_traffic.py:
   {
     phase: "RED"|"GREEN"|"YELLOW",
  };
}
   POLL /api/state  (replaces all fake simulation)
