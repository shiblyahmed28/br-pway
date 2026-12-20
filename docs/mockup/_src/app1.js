/* ===================== state & derived data ===================== */
const STATE={lang:'bn',role:'ssae',route:'dash',pick:null,fs:15};
const ST={};DEMO.stations.forEach(s=>ST[s[0]]={code:s[0],en:s[1],bn:s[2],lat:s[3],lon:s[4],type:s[5]});
const SSAE=[],SUBS=[],DENS=[];
DEMO.org.zones.forEach(z=>z.dens.forEach(d=>{d.zone=z;DENS.push(d);d.subs.forEach(s=>{s.den=d;s.zone=z;SUBS.push(s);
 s.ssae.forEach(x=>{const o={code:x[0],en:x[1],bn:x[2],status:x[3],sub:s,den:d,zone:z,st:ST[x[0]]};SSAE.push(o)})})}));
SEED=11;SSAE.forEach(o=>{const big=o.status==='P'?.15:(o.code==='DA'?1.4:.5+rnd());
 o.items=Math.round((o.status==='P'?60:380+rnd()*240));o.value=Math.round(big*(2.2e7+rnd()*3.5e7));
 o.below=Math.round(rnd()*14)+(o.status==='P'?0:1);o.out=Math.round(rnd()*5);
 o.issues=Math.round(40+rnd()*220);o.receipts=Math.round(20+rnd()*140);
 o.ret=o.status==='P'?'na':(rnd()<.72?'sub':(rnd()<.6?'draft':'late'));o.pending=Math.round(rnd()*6);});
const ssaeByCode=c=>SSAE.find(s=>s.code===c);
const CML=ssaeByCode('CML');CML.ret='draft';
const ROLES={
 hq:{bn:'সদর দপ্তর (DG / ADG / CE)',en:'Headquarters (DG / ADG / CE)',user:'প্রকৌ. নাসির উদ্দিন',useren:'Engr. Nasir Uddin',post:'CE-East',scope:()=>SSAE,office:T=>T('রেল ভবন, ঢাকা','Rail Bhaban, Dhaka')},
 den:{bn:'DEN-1 চট্টগ্রাম',en:'DEN-1 Chattogram',user:'প্রকৌ. এ কে এম জাহিদ',useren:'Engr. A K M Zahid',post:'DEN1-CTG',scope:()=>SSAE.filter(s=>s.den.code==='DEN1-CTG'),office:T=>T('বিভাগীয় প্রকৌশলী-১, চট্টগ্রাম','Divisional Engineer-1, Chattogram')},
 aen:{bn:'AEN / SAEN কুমিল্লা',en:'AEN / SAEN Cumilla',user:'প্রকৌ. তানভীর আহমেদ',useren:'Engr. Tanvir Ahmed',post:'AEN-CML',scope:()=>SSAE.filter(s=>s.sub.code==='CML'||s.sub.code==='FNI'),office:T=>T('AEN/SAEN কার্যালয়, কুমিল্লা','AEN/SAEN Office, Cumilla')},
 ssae:{bn:'SSAE-কুমিল্লা (স্টোর ইনচার্জ)',en:'SSAE-Cumilla (Store In-Charge)',user:'মোঃ রফিকুল ইসলাম',useren:'Md. Rafiqul Islam',post:'SSAE-CML',scope:()=>[CML],office:T=>T('SSAE/WAY কুমিল্লা','SSAE/WAY Cumilla')},
 sk:{bn:'স্টোর কিপার-কুমিল্লা',en:'Store Keeper-Cumilla',user:'শাহানা পারভীন',useren:'Shahana Parvin',post:'SK-CML',scope:()=>[CML],office:T=>T('SSAE/WAY কুমিল্লা','SSAE/WAY Cumilla')},
 admin:{bn:'সিস্টেম অ্যাডমিন',en:'System Admin',user:'সিস্টেম অ্যাডমিন',useren:'System Admin',post:'ADMIN',scope:()=>SSAE,office:T=>T('আইটি সেল, রেল ভবন','IT Cell, Rail Bhaban')}
};
function scope(){return STATE.pick||ROLES[STATE.role].scope()}
const nm=o=>STATE.lang==='bn'?o.bn:o.en;
const sname=o=>'SSAE/WAY '+nm(o);

/* ===================== logo (placeholder until official files are added) ===================== */
function logo(size=46){
 return `<span class="logo" style="width:${size}px;height:${size}px"><img src="../images/br-logo.png" alt="BR logo" onerror="this.outerHTML=LOGO_FALLBACK"></span>`}
const LOGO_FALLBACK=`<svg viewBox="0 0 48 48" width="100%" height="100%" aria-label="Logo placeholder"><circle cx="24" cy="24" r="23" fill="#006A4E"/><circle cx="24" cy="24" r="18.5" fill="none" stroke="#fff" stroke-opacity=".35"/><path d="M18 13l-4 22M30 13l4 22M16.6 19h14.8M15.8 24h16.4M15 29h18" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/><circle cx="24" cy="10" r="3" fill="#D7263D"/></svg>`;

/* ===================== navigation per role ===================== */
function navFor(role){
 const N=(r,i,bnT,enT,b)=>({r,i,t:T(bnT,enT),b});
 const common=[N('dash','home','ড্যাশবোর্ড','Dashboard'),N('map','map','রেল ম্যাপ','Rail Map')];
 const store=[ {h:T('দৈনন্দিন কাজ','Daily work')},
  N('out','out','সরাসরি স্টক আউট','Direct Stock Out'),N('in','in','স্টক ইন','Stock In'),
  N('reqs','req','চাহিদাপত্র','Requisitions',role==='ssae'?4:2),N('transfer','swap','স্টোর টু স্টোর স্থানান্তর','Store-to-Store Transfer',1),
  N('returns','ret','ফেরত, ক্ষতি ও উদ্ধার','Return, Damage & Recovered'),N('pr','cart','ক্রয় চাহিদা','Purchase Requisition'),
  N('audit','audit','মজুদ যাচাই','Physical Audit'),
  {h:T('মজুদ ও রিপোর্ট','Stock & reports')},N('stock','box','বর্তমান মজুদ','Current Stock'),
  N('monthly','cal','মাসিক রিটার্ন','Monthly Return',1),N('reports','report','রিপোর্ট','Reports'),N('opening','grid','প্রারম্ভিক মজুদ','Opening Stock')];
 const mon=[{h:T('তদারকি','Monitoring')},N('approvals','shield','অনুমোদন','Approvals',role==='hq'?0:3),N('transfer','swap','স্টোর টু স্টোর স্থানান্তর','Store-to-Store Transfer',role==='aen'?1:0),
  N('pr','cart','ক্রয় চাহিদা','Purchase Requisition',role==='den'?2:0),N('stock','box','মজুদ অনুসন্ধান','Stock Search'),N('monthly','cal','মাসিক রিটার্ন','Monthly Returns'),N('reports','report','রিপোর্ট','Reports'),N('org','org','অর্গানোগ্রাম','Organogram')];
 const adm=[{h:T('প্রশাসন','Administration')},N('org','org','অর্গানোগ্রাম ও অফিস','Organogram & Offices'),N('users','users','ব্যবহারকারী ও রোল','Users & Roles'),
  N('items','box','আইটেম মাস্টার','Item Master'),N('settings','cog','মাস্টার সেটিংস','Master Settings'),N('stock','grid','মজুদ অনুসন্ধান','Stock Search'),N('reports','report','রিপোর্ট','Reports')];
 if(role==='ssae'||role==='sk')return [...common,...store];
 if(role==='admin')return [...common,...adm];
 return [...common,...mon];
}

/* ===================== shell ===================== */
function renderShell(){
 const R=ROLES[STATE.role];
 document.body.innerHTML=`
 <div class="govbar"><span>${T('গণপ্রজাতন্ত্রী বাংলাদেশ সরকার','Government of the People\'s Republic of Bangladesh')}</span><span>·</span><span>${T('রেলপথ মন্ত্রণালয় · বাংলাদেশ রেলওয়ে','Ministry of Railways · Bangladesh Railway')}</span><span class="sp"></span>
  <span>${T('বৃহস্পতিবার, ১৭ ডিসেম্বর ২০২৬','Thursday, 17 December 2026')}</span><span>${T('লেখার আকার','Text size')}</span><button onclick="fsz(-1)">A-</button><button onclick="fsz(0)">A</button><button onclick="fsz(1)">A+</button></div>
 <header class="header">
  <div class="brand">${logo()}<div><div class="t1">${T('পি-ওয়ে মালামাল ব্যবস্থাপনা','P-Way Material Management')}</div><div class="t2">${T('বাংলাদেশ রেলওয়ে · অবকাঠামো বিভাগ','Bangladesh Railway · Infrastructure')}</div></div></div>
  <div class="hsearch">${ic('search',17)}<input placeholder="${T('আইটেম, চালান নং, চাহিদাপত্র বা SSAE/WAY খুঁজুন…','Search item, challan no, requisition or SSAE/WAY…')}"></div>
  <div class="hright">
   <div class="lang"><button class="${STATE.lang==='bn'?'on':''}" onclick="setLang('bn')">বাংলা</button><button class="${STATE.lang==='en'?'on':''}" onclick="setLang('en')">EN</button></div>
   <button class="iconbtn" onclick="showNotifs()" title="${T('নোটিফিকেশন','Notifications')}">${ic('bell',19)}<span class="dot">${fmt(5)}</span></button>
   <div class="userchip" onclick="go('login')" title="${T('লগআউট','Log out')}"><span class="avatar">${R.user.replace(/^(প্রকৌ\. |মোঃ )/,'').slice(0,1)}</span><div><div class="n">${T(R.user,R.useren)}</div><div class="r">${R.post}</div></div>${ic('chevd',16)}</div>
  </div>
 </header>
 <div class="shell">
  <aside class="side">
   <div class="office"><div class="k">${T('আপনার অফিস','Your office')}</div><div class="v">${R.office(T)}</div><div class="k" style="margin-top:4px">${T('দেখার অনুমতি','Access')}: ${fmt(R.scope().length)} SSAE/WAY</div></div>
   <nav class="nav">${navFor(STATE.role).map(n=>n.h?`<div class="nav-h">${n.h}</div>`:`<a href="#${n.r}" class="${STATE.route===n.r?'on':''}">${ic(n.i,19)}<span>${n.t}</span>${n.b?`<span class="badge">${fmt(n.b)}</span>`:''}</a>`).join('')}</nav>
   <div class="nav-h">${T('সহায়তা','Help')}</div>
   <nav class="nav"><a href="#help">${ic('info',19)}<span>${T('ব্যবহার নির্দেশিকা','User guide')}</span></a><a href="mobile.html">${ic('phone',19)}<span>${T('মোবাইল অ্যাপ (নকশা)','Mobile app (mockup)')}</span></a></nav>
  </aside>
  <main class="main" id="main"></main>
 </div>
 <div class="scrim" id="scrim" onclick="closeAll()"></div><div class="drawer" id="drawer"></div>
 <div class="modal" id="otpModal"></div><div class="modal" id="genModal"></div>
 <div class="toast" id="toast"></div>`;
}
function demoBar(){
 const btn=(k)=>`<button class="${STATE.role===k?'on':''}" onclick="setRole('${k}')">${T(ROLES[k].bn,ROLES[k].en)}</button>`;
 return `<div class="demobar noprint">${ic('eye',18)}<b>${T('ডেমো:','Demo:')}</b> ${T('যে ভূমিকা থেকে দেখতে চান তা বাছাই করুন','View the system as')} <span class="seg">${['hq','den','aen','ssae','sk','admin'].map(btn).join('')}</span></div>`}
function head(crumb,title,sub,act=''){return `<div class="crumb">${crumb}</div><div class="ptitle"><div><h1>${title}</h1>${sub?`<div class="sub">${sub}</div>`:''}</div><div class="act">${act}</div></div>`}

/* ===================== router ===================== */
const SCREENS={};
function go(r){location.hash=r}
function setLang(l){STATE.lang=l;document.documentElement.lang=l;render()}
function setRole(r){STATE.role=r;STATE.pick=null;const okr=navFor(r).filter(n=>n.r).map(n=>n.r);if(!okr.includes(STATE.route))STATE.route='dash';location.hash=STATE.route;render()}
function fsz(d){STATE.fs=d===0?15:Math.min(19,Math.max(13,STATE.fs+d));document.documentElement.style.setProperty('--fs',STATE.fs+'px')}
function render(){
 const r=(location.hash||'#login').slice(1);STATE.route=r;
 if(r==='login'){SCREENS.login();return}
 renderShell();const f=SCREENS[r]||SCREENS.dash;$('#main').innerHTML=f();if(f.after)f.after();window.scrollTo(0,0)}
window.addEventListener('hashchange',render);

/* ===================== notifications drawer ===================== */
function showNotifs(){
 const n=[['red','dmg',T('রি-অর্ডার সতর্কতা','Reorder alert'),T('ইলাষ্টিক রেল ক্লিপ ৯০ পাঃ এ (পেটি স্টক, নতুন) মজুদ ১,৮৫০ টা — রি-অর্ডার লেভেল ৩,০০০ এর নিচে','Elastic Rail Clip 90 lb A (Petty, New) at 1,850 — below reorder level 3,000'),T('১০ মিনিট আগে','10 min ago')],
 ['gold','cal',T('মাসিক রিটার্ন জমা দিন','Submit monthly return'),T('নভেম্বর ২০২৬ এর রিটার্ন জমার শেষ তারিখ ২০ ডিসেম্বর। খসড়া প্রস্তুত।','November 2026 return is due on 20 December. Draft is ready.'),T('আজ','Today')],
 ['blue','swap',T('স্থানান্তর আদেশ','Transfer order'),T('AEN-CML: লাকসাম থেকে ৫০ টা ফিস প্লেট কুমিল্লায় স্থানান্তরের আদেশ','AEN-CML ordered 50 Fish Plates from Laksam to Cumilla'),T('গতকাল','Yesterday')],
 ['green','check',T('অনুমোদিত','Approved'),T('চাহিদাপত্র REQ/2026/12/14/0042 অনুমোদিত হয়েছে','Requisition REQ/2026/12/14/0042 approved'),T('২ দিন আগে','2 days ago')],
 ['violet','cart',T('ক্রয় চাহিদা','Purchase requisition'),T('PR/2026/0007 DEN-1 চট্টগ্রামে অনুমোদনের অপেক্ষায়','PR/2026/0007 awaiting DEN-1 Chattogram'),T('৩ দিন আগে','3 days ago')]];
 openDrawer(`<div class="dh"><div><h3>${T('নোটিফিকেশন','Notifications')}</h3><div class="small muted">${T('ইন-অ্যাপ · ইমেইল · এসএমএস — কোন ঘটনায় কী যাবে তা মাস্টার সেটিংসে ঠিক করা যায়','In-app · Email · SMS — set per event in Master Settings')}</div></div><button class="iconbtn right" onclick="closeAll()">${ic('x',18)}</button></div>
 <div class="db">${n.map(x=>`<div class="person"><span class="kpi" style="padding:0"><span class="ic c-${x[0]}" style="width:38px;height:38px">${ic(x[1],18)}</span></span><div style="flex:1"><div class="pn">${x[2]}</div><div class="small">${x[3]}</div><div class="pr">${x[4]}</div></div></div>`).join('')}</div>
 <div class="df"><button class="btn" onclick="closeAll()">${T('সব পড়া হয়েছে','Mark all read')}</button></div>`)}

/* ===================== LOGIN ===================== */
SCREENS.login=()=>{
 document.body.innerHTML=`<div class="login">
 <div class="art">${railArt()}<div style="position:absolute;inset:0;z-index:1;background:linear-gradient(0deg,rgba(0,40,28,.92) 0%,rgba(0,40,28,.55) 38%,rgba(0,40,28,0) 65%)"></div>
  <div style="position:relative;z-index:2" class="flex">${logo(58)}<div><div style="font-weight:700;font-size:1.2rem">${T('বাংলাদেশ রেলওয়ে','Bangladesh Railway')}</div><div style="opacity:.8;font-size:.9rem">${T('অবকাঠামো বিভাগ','Infrastructure Department')}</div></div></div>
  <div style="position:relative;z-index:2;margin-top:auto;max-width:520px">
   <div style="font-size:2.1rem;font-weight:700;line-height:1.25">${T('পি-ওয়ে মালামাল ব্যবস্থাপনা সিস্টেম','P-Way Material Management System')}</div>
   <div style="opacity:.85;margin-top:10px;font-size:1.05rem">${T('৪৯টি SSAE/WAY স্টোরের মজুদ, ইস্যু, স্থানান্তর ও মাসিক রিটার্ন — এক জায়গায়, রিয়েল টাইমে।','Stock, issues, transfers and monthly returns of 49 SSAE/WAY stores — in one place, in real time.')}</div>
   <div class="flex" style="gap:26px;margin-top:26px">${[['৪৯','49','SSAE/WAY'],['৮','8','DEN'],['২১','21','AEN / SAEN'],['২','2',T('জোন','Zones')]].map(x=>`<div><div style="font-size:1.7rem;font-weight:700">${T(x[0],x[1])}</div><div style="opacity:.75;font-size:.85rem">${x[2]}</div></div>`).join('')}</div>
  </div></div>
 <div class="form"><div class="box">
  <div class="flex" style="justify-content:space-between"><h2 style="font-size:1.35rem;color:var(--g-900)">${T('লগইন করুন','Sign in')}</h2><div class="lang"><button class="${STATE.lang==='bn'?'on':''}" onclick="STATE.lang='bn';SCREENS.login()">বাংলা</button><button class="${STATE.lang==='en'?'on':''}" onclick="STATE.lang='en';SCREENS.login()">EN</button></div></div>
  <div class="steps" style="margin-top:16px"><div class="step cur" id="ls1"><span class="n">${T('১','1')}</span><span class="l">${T('পাসওয়ার্ড','Password')}</span></div><div class="step" id="ls2"><span class="n">${T('২','2')}</span><span class="l">${T('ওটিপি যাচাই','Verify OTP')}</span></div></div>
  <div id="lstep1">
   <div class="field"><label>${T('মোবাইল নম্বর / ইউজার আইডি','Mobile number / User ID')}</label><input class="inp" value="01819-000456"></div>
   <div class="field"><label>${T('পাসওয়ার্ড','Password')}</label><input class="inp" type="password" value="password"><div class="hint" style="text-align:right"><a href="#">${T('পাসওয়ার্ড ভুলে গেছেন?','Forgot password?')}</a></div></div>
   <button class="btn pri lg" style="width:100%;justify-content:center" onclick="$('#lstep1').classList.add('hide');$('#lstep2').classList.remove('hide');$('#ls1').className='step done';$('#ls2').className='step cur'">${T('পরবর্তী','Next')} ${ic('chev',18)}</button>
  </div>
  <div id="lstep2" class="hide">
   <div class="alertbox info">${ic('phone',18)}<div>${T('আপনার মোবাইল ০১৮১৯-xxx৪৫৬ এবং ইমেইলে ৬ সংখ্যার কোড পাঠানো হয়েছে।','A 6-digit code was sent to 01819-xxx456 and your email.')}</div></div>
   <div class="otp">${[1,2,3,4,5,6].map(i=>`<input maxlength="1" value="${'482915'[i-1]}">`).join('')}</div>
   <div class="small muted" style="text-align:center;margin-bottom:14px">${T('কোড পাননি? ০০:৪৫ পর আবার পাঠান','Didn\'t get it? Resend in 00:45')}</div>
   <button class="btn pri lg" style="width:100%;justify-content:center" onclick="STATE.role='sk';go('dash')">${T('যাচাই করে প্রবেশ করুন','Verify & sign in')}</button>
  </div>
  <div class="sep"></div>
  <div class="small muted">${T('ডেমো প্রবেশ (শুধু নকশা দেখার জন্য):','Demo entry (mockup only):')}</div>
  <div class="flex wrap" style="margin-top:8px">${['hq','den','aen','ssae','sk','admin'].map(k=>`<button class="btn sm" onclick="STATE.role='${k}';go('dash')">${T(ROLES[k].bn,ROLES[k].en)}</button>`).join('')}</div>
 </div></div></div>`};
function railArt(){ // original illustration: perspective track at dusk, fields
 let sl='';for(let i=0;i<16;i++){const t=i/15,y=330+Math.pow(t,1.9)*330,w=40+t*520;sl+=`<rect x="${400-w/2}" y="${y}" width="${w}" height="${3+t*12}" rx="2" fill="#5B3A1E" opacity="${.5+t*.5}"/>`}
 return `<svg viewBox="0 0 800 700" preserveAspectRatio="xMidYMax slice" style="position:absolute;inset:0;width:100%;height:100%;z-index:1;opacity:.95">
 <defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0B5E45" stop-opacity="0"/><stop offset=".55" stop-color="#2E8B57" stop-opacity=".25"/><stop offset="1" stop-color="#F2C14E" stop-opacity=".35"/></linearGradient>
 <linearGradient id="fld" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2F7D4A"/><stop offset="1" stop-color="#14532D"/></linearGradient></defs>
 <rect width="800" height="700" fill="url(#sky)"/><circle cx="620" cy="300" r="46" fill="#F7D774" opacity=".55"/>
 <path d="M0 330 Q200 300 400 328 T800 318 V700 H0z" fill="url(#fld)"/>
 <path d="M0 345 Q120 330 230 338" stroke="#9BD38F" stroke-opacity=".25" stroke-width="6" fill="none"/>
 ${[60,130,700,760].map((x,i)=>`<g transform="translate(${x},${312+i%2*6})"><rect x="-2" y="0" width="4" height="22" fill="#14532D"/><circle cx="0" cy="-6" r="${14+i*2}" fill="#1E6B3D"/></g>`).join('')}
 ${sl}<path d="M394 330 L150 700 M406 330 L650 700" stroke="#C9D1D6" stroke-width="5"/><path d="M394 330 L150 700 M406 330 L650 700" stroke="#fff" stroke-opacity=".5" stroke-width="1.5"/>
 ${[0,1,2,3,4,5].map(i=>`<line x1="${80+i*130}" y1="250" x2="${80+i*130}" y2="330" stroke="#0E3B2B" stroke-width="3"/>`).join('')}<path d="M0 262 Q400 280 800 262" stroke="#0E3B2B" stroke-width="1.4" fill="none"/>
 </svg>`}
