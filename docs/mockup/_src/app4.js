/* ===================== ORGANOGRAM (office hierarchy → roles → users) ===================== */
const ORG={scale:1,x:0,y:0,zone:'all',sel:null};
const LV=[{k:'hq',bn:'সদর দপ্তর',en:'Head Quarter',h:150,bg:'#E3F4E6',tab:'#F59E0B'},{k:'ce',bn:'প্রধান প্রকৌশলী',en:'Chief Engineer',h:96,bg:'#DDF6F0',tab:'#2F7FC1'},
 {k:'den',bn:'বিভাগীয় প্রকৌশলী (DEN)',en:'Divisional Engineer',h:118,bg:'#EFF8EE',tab:'#F0A36B'},{k:'saen',bn:'SAEN',en:'SAEN',h:92,bg:'#F2F8FD',tab:'#5DBB7D'},
 {k:'aen',bn:'AEN',en:'AEN',h:92,bg:'#FDF2F8',tab:'#8B95A1'},{k:'ssae',bn:'SSAE/WAY (পি-ওয়ে)',en:'SSAE/WAY (P-Way)',h:330,bg:'#EAF6EC',tab:'#5AA9E6'}];
const NC={hq:['#0D3B66','#fff'],ce:['#2F7FC1','#fff'],den:['#FCD9BD','#3B2A1A'],saen:['#CDEFD8','#113A22'],aen:['#DADDE1','#1F2937'],ssae:['#BFE3FA','#0B2A40']};
function orgLayout(){
 const CW=150,GAP=12,X0=86,nodes=[],links=[];let col=0;const bandY={};let y=0;LV.forEach(l=>{bandY[l.k]=y;y+=l.h});
 const zones=DEMO.org.zones.filter(z=>ORG.zone==='all'||z.code===ORG.zone);
 const W=128,H=50;
 const add=(k,id,lbl,code,x,yy,extra={})=>{const n={k,id,lbl,code,x,y:yy,w:W,h:extra.h||H,...extra};nodes.push(n);return n};
 zones.forEach(z=>{const zx0=X0+col*(CW+GAP);const denN=[];
  z.dens.forEach(d=>{const c0=col;const subN=[];
   if(!d.subs.length){col++}
   d.subs.forEach(s=>{const cx=X0+col*(CW+GAP);
    const sa=add('saen','A:'+s.code,'SAEN '+nm(s),s.code,cx,bandY.saen+20,{prop:s.prop,ref:s});
    const ae=add('aen','A:'+s.code,'AEN '+nm(s),s.code==='CGD'?'CHT':s.code,cx,bandY.aen+20,{prop:s.prop,ref:s});
    links.push(['v',sa,ae]);subN.push(sa);
    const kids=s.ssae.map((x,i)=>add('ssae','O:'+x[0],'SSAE/WAY '+(STATE.lang==='bn'?x[2]:x[1]),x[0],cx+16,bandY.ssae+18+i*64,{w:W-8,prop:x[3]==='P',pilot:x[3]==='L',ref:ssaeByCode(x[0])}));
    links.push(['stack',ae,kids]);col++});
   const dx=X0+((c0+col-1)/2)*(CW+GAP);const dn=add('den','D:'+d.code,nm(d),d.code.replace(/^DEN\d?-?/,'').replace('DEN',''),dx,bandY.den+22,{h:66,prop:d.prop,ref:d});denN.push(dn);
   if(subN.length)links.push(['bus',dn,subN])});
  const cx=(denN[0].x+denN[denN.length-1].x)/2;const ce=add('ce','Z:'+z.code,nm(z),z.code,cx,bandY.ce+22,{ref:z});links.push(['bus',ce,denN]);z._n=ce});
 const ces=zones.map(z=>z._n),mid=(ces[0].x+ces[ces.length-1].x)/2;
 const dg=add('hq','H:DG',T('মহাপরিচালক (DG)','Director General (DG)'),'DG',mid,bandY.hq+14,{w:190,h:44});
 const adg=add('hq','H:ADG',T('অতিরিক্ত মহাপরিচালক (অবকাঠামো)','Addl. DG (Infrastructure)'),'ADG',mid,bandY.hq+80,{w:230,h:48});
 links.push(['v',dg,adg]);links.push(['bus',adg,ces]);
 return {nodes,links,W:X0+col*(CW+GAP)+20,H:y,bandY}}
function orgScreen(){
 const admin=STATE.role==='admin';
 return demoBar()+head(T('প্রশাসন / অর্গানোগ্রাম','Administration / Organogram'),T('অফিস কাঠামো (অর্গানোগ্রাম)','Office hierarchy (Organogram)'),T('অফিসে ক্লিক করুন — রোল ও দায়িত্বপ্রাপ্ত ব্যবহারকারী দেখুন। অ্যাডমিন নতুন অফিস, রোল ও ব্যবহারকারী যোগ করতে পারেন।','Click an office to see its roles and users. Admin can add offices, roles and users.'),
 `<span class="seg">${[['all',T('সব','All')],['CE-E',T('পূর্বাঞ্চল','East')],['CE-W',T('পশ্চিমাঞ্চল','West')]].map(z=>`<button class="${ORG.zone===z[0]?'on':''}" onclick="ORG.zone='${z[0]}';render()">${z[1]}</button>`).join('')}</span><button class="btn">${ic('dl',17)} PDF / PNG</button>${admin?`<button class="btn pri" onclick="officeForm()">${ic('plus',17)} ${T('নতুন অফিস','New office')}</button>`:''}`)+
 `<div class="orgwrap" id="orgwrap"><div class="orgcanvas" id="orgc"></div>
  <div class="orgtools"><button class="iconbtn" onclick="orgZoom(1.2)">${ic('plus',17)}</button><button class="iconbtn" onclick="orgZoom(1/1.2)">${ic('minus',17)}</button><button class="iconbtn" onclick="orgFit()">${ic('fit',17)}</button></div>
  <div class="orglegend"><span><i style="background:#BFE3FA"></i>${T('বিদ্যমান','Existing')} SSAE/WAY: ${fmt(45)}</span><span><i style="background:#F59E0B"></i>${T('প্রস্তাবিত','Proposed')}: ${fmt(4)}</span><span><i style="background:#D7263D"></i>${T('পাইলট','Piloted')}: ${T('কমলাপুর','Kamalapur')}</span><span class="muted">${T('মাউস চাকা দিয়ে জুম, টেনে সরান','Wheel to zoom, drag to move')}</span></div></div>`}
SCREENS.org=orgScreen;
SCREENS.org.after=()=>{drawOrg();orgStart();const w=$('#orgwrap');let d=null;
 w.addEventListener('mousedown',e=>{if(e.target.closest('.onode,.orgtools'))return;d={x:e.clientX,y:e.clientY,ox:ORG.x,oy:ORG.y}});
 window.onmousemove=e=>{if(!d)return;ORG.x=d.ox+e.clientX-d.x;ORG.y=d.oy+e.clientY-d.y;orgApply()};window.onmouseup=()=>d=null;
 w.addEventListener('wheel',e=>{e.preventDefault();const r=w.getBoundingClientRect(),f=e.deltaY>0?1/1.12:1.12,mx=e.clientX-r.left,my=e.clientY-r.top;ORG.x=mx-(mx-ORG.x)*f;ORG.y=my-(my-ORG.y)*f;ORG.scale*=f;orgApply()},{passive:false})};
function orgApply(){$('#orgc').style.transform=`translate(${ORG.x}px,${ORG.y}px) scale(${ORG.scale})`}
function orgZoom(f){const w=$('#orgwrap'),mx=w.clientWidth/2,my=w.clientHeight/2;ORG.x=mx-(mx-ORG.x)*f;ORG.y=my-(my-ORG.y)*f;ORG.scale*=f;orgApply()}
function orgStart(){const w=$('#orgwrap'),L=ORG.L;ORG.scale=Math.min(1,(w.clientHeight-10)/L.H);ORG.y=0;const dg=L.nodes.find(n=>n.id==='H:DG');ORG.x=w.clientWidth/2-(dg.x+dg.w/2)*ORG.scale;if(L.W*ORG.scale<w.clientWidth)ORG.x=(w.clientWidth-L.W*ORG.scale)/2;orgApply()}
function orgFit(){const w=$('#orgwrap'),L=ORG.L;ORG.scale=Math.min(w.clientWidth/L.W,w.clientHeight/L.H);ORG.x=(w.clientWidth-L.W*ORG.scale)/2;ORG.y=0;orgApply()}
function drawOrg(){
 const L=orgLayout();ORG.L=L;let h='';
 LV.forEach(l=>{h+=`<div class="band" style="top:${L.bandY[l.k]}px;height:${l.h}px;width:${L.W}px;background:${l.bg};border-bottom:1px solid #fff"></div><div class="bandlbl" style="top:${L.bandY[l.k]+4}px;height:${l.h-8}px;background:${l.tab}">${T(l.bn,l.en)}</div>`});
 let s='';const cx=n=>n.x+n.w/2;
 L.links.forEach(k=>{if(k[0]==='v')s+=`<path d="M${cx(k[1])},${k[1].y+k[1].h}V${k[2].y}" />`;
  if(k[0]==='bus'){const p=k[1],kids=k[2],by=kids[0].y-14;s+=`<path d="M${cx(p)},${p.y+p.h}V${by}"/>`;if(kids.length>1)s+=`<path d="M${cx(kids[0])},${by}H${cx(kids[kids.length-1])}"/>`;kids.forEach(c=>s+=`<path d="M${cx(c)},${by}V${c.y}"/>`)}
  if(k[0]==='stack'){const p=k[1],kids=k[2];if(!kids.length)return;const x=p.x+6;s+=`<path d="M${x},${p.y+p.h}V${kids[kids.length-1].y+kids[kids.length-1].h/2}"/>`;kids.forEach(c=>s+=`<path d="M${x},${c.y+c.h/2}H${c.x}"/><path d="M${c.x-5},${c.y+c.h/2-4}l5,4l-5,4" fill="none"/>`)}});
 h+=`<svg width="${L.W}" height="${L.H}" style="position:absolute;left:0;top:0;pointer-events:none" fill="none" stroke="#5B6573" stroke-width="1.3">${s}</svg>`;
 L.nodes.forEach(n=>{const c=NC[n.k];const users=n.k==='ssae'?`<div class="ou">👤 ${fmt(2)} ${T('জন','users')}</div>`:'';
  h+=`<div class="onode ${n.prop?'prop':''} ${n.pilot?'pilot':''} ${ORG.sel===n.id+n.k?'sel':''}" style="left:${n.x}px;top:${n.y}px;width:${n.w}px;min-height:${n.h}px;background:${c[0]};color:${c[1]}" onclick="officeDrawer('${n.k}','${n.id}')"><b>${n.lbl}</b>${n.k!=='hq'?`<span class="oc">(${n.code})${n.prop?' '+T('প্রস্তাবিত','Proposed'):''}</span>`:''}${users}</div>`});
 $('#orgc').innerHTML=h;$('#orgc').style.width=L.W+'px';$('#orgc').style.height=L.H+'px'}
function roleCard(name,typ,catColor,user,scopeTxt,perm){const admin=STATE.role==='admin';
 return `<div class="role"><div class="rh"><span class="rn">${name}</span><span class="chip ${catColor}">${typ}</span>${admin?`<button class="btn sm ghost right">${ic('edit',15)}</button>`:''}</div>
 <div class="small muted" style="margin:4px 0 6px">${T('দেখার অনুমতি','Access')}: ${scopeTxt}${perm?' · '+perm:''}</div>
 ${user?`<div class="person" style="padding:4px 0"><span class="avatar">${user[0].replace(/^(প্রকৌ\. |মোঃ )/,'').slice(0,1)}</span><div style="flex:1"><div class="pn">${user[0]}</div><div class="pr">${user[1]}</div></div>${admin?`<button class="btn sm">${T('পরিবর্তন','Change')}</button>`:''}</div>`:`<div class="flex"><span class="chip c-gold">${T('খালি — কাউকে দেওয়া হয়নি','Vacant')}</span>${admin?`<button class="btn sm right pri">${ic('plus',14)} ${T('ব্যবহারকারী দিন','Assign user')}</button>`:''}</div>`}</div>`}
function officeDrawer(k,id){ORG.sel=id+k;drawOrg();const admin=STATE.role==='admin';const code=id.split(':')[1];
 let title='',sub='',roles='',info='';
 if(k==='ssae'){const o=ssaeByCode(code);title=`SSAE/WAY ${nm(o)}`;sub=`${T('কোড','Code')}: SSAE/WAY ${o.code} · ${T('ধরন','Type')}: ${T('পি-ওয়ে স্টোর (SSAE/WAY)','P-Way store (SSAE/WAY)')}`;
  info=`<div class="kv"><span class="k">${T('ঊর্ধ্বতন অফিস','Parent office')}</span><span>AEN/SAEN ${nm(o.sub)} (${o.sub.code})</span><span class="k">DEN</span><span>${nm(o.den)}</span><span class="k">${T('জোন','Zone')}</span><span>${nm(o.zone)}</span><span class="k">${T('অবস্থা','Status')}</span><span>${o.status==='P'?`<span class="chip c-orange">${T('প্রস্তাবিত','Proposed')}</span>`:o.status==='L'?`<span class="chip c-red">${T('পাইলট','Piloted')}</span>`:`<span class="chip c-green">${T('সক্রিয়','Active')}</span>`}</span><span class="k">${T('ম্যাপে অবস্থান','Map location')}</span><span>${o.st.lat.toFixed(3)}, ${o.st.lon.toFixed(3)} (${nm(o.st)} ${T('স্টেশন','station')})</span><span class="k">${T('সেকশন ও গ্যাং','Sections & gangs')}</span><span>${fmt(2)} ${T('সেকশন','sections')} · ${fmt(4)} ${T('গ্যাং','gangs')}</span></div>`;
  roles=roleCard('SSAE-'+o.code,T('SSAE/WAY · স্টোর ইনচার্জ','SSAE/WAY · Store In-Charge'),'c-green',[T('মোঃ রফিকুল ইসলাম','Md. Rafiqul Islam'),'০১৭১১-০০০১২১ · rafiq.cml@railway.gov.bd'],T('শুধু এই অফিস','This office only'),T('অনুমোদন, ইস্যু, রিটার্ন জমা','approve, issue, submit return'))+
   roleCard('SK-'+o.code,T('SSAE/WAY · স্টোর কিপার','SSAE/WAY · Store Keeper'),'c-blue',[T('শাহানা পারভীন','Shahana Parvin'),T('কম্পিউটার অপারেটর','Computer Operator')+' · ০১৮১৯-০০০৪৫৬'],T('শুধু এই অফিস','This office only'),T('এন্ট্রি, খসড়া, চালান প্রিন্ট','entry, drafts, print challan'))}
 else if(k==='saen'||k==='aen'){const s=SUBS.find(x=>x.code===code);title=`AEN / SAEN ${nm(s)}`;sub=`${T('একটি অফিস, দুটি রোল','One office, two roles')} · ${T('কোড','Code')}: ${s.code}`;
  info=`<div class="kv"><span class="k">DEN</span><span>${nm(s.den)}</span><span class="k">${T('অধীন SSAE/WAY','SSAE/WAY under it')}</span><span>${s.ssae.map(x=>STATE.lang==='bn'?x[2]:x[1]).join(', ')}</span></div>`;
  roles=roleCard('SAEN-'+s.code,T('তদারকি','Monitoring'),'c-violet',[T('প্রকৌ. মাহমুদা খাতুন','Engr. Mahmuda Khatun'),'০১৭১৩-০০০৩৩২'],`${fmt(s.ssae.length)} SSAE/WAY (${s.ssae.map(x=>x[0]).join(', ')})`,T('অনুমোদন: ঊর্ধ্ব সীমার ইস্যু, স্থানান্তর, ক্রয় চাহিদা','approves over-limit issue, transfer, PR'))+
   roleCard('AEN-'+s.code,T('তদারকি','Monitoring'),'c-violet',[T('প্রকৌ. তানভীর আহমেদ','Engr. Tanvir Ahmed'),'০১৭১৫-০০০৭৮৯'],`${fmt(s.ssae.length)} SSAE/WAY`,T('একই অনুমোদন — মাস্টার সেটিংসে কে দেবেন তা ঠিক করা','same approvals — who approves is set in Master Settings'))}
 else if(k==='den'){const d=DENS.find(x=>x.code===code);title=nm(d);sub=`${T('কোড','Code')}: ${d.code}`;const n=d.subs.reduce((a,b)=>a+b.ssae.length,0);
  info=`<div class="kv"><span class="k">${T('জোন','Zone')}</span><span>${nm(d.zone)}</span><span class="k">AEN/SAEN</span><span>${d.subs.length?d.subs.map(nm).join(', '):T('নেই','None')}</span></div>`;
  roles=roleCard(d.code,T('তদারকি','Monitoring'),'c-violet',n?[T('প্রকৌ. এ কে এম জাহিদ','Engr. A K M Zahid'),'০১৭১১-০০০৯৯০']:null,`${fmt(n)} SSAE/WAY`,T('চূড়ান্ত অনুমোদন: ক্রয় চাহিদা','final approval: purchase requisition'))}
 else{title=k==='ce'?nm(DEMO.org.zones.find(z=>z.code===code)):T('সদর দপ্তর, রেল ভবন','Headquarters, Rail Bhaban');sub=T('তদারকি অফিস','Monitoring office');
  roles=k==='ce'?roleCard(code,T('তদারকি','Monitoring'),'c-violet',[T('প্রকৌ. নাসির উদ্দিন','Engr. Nasir Uddin'),'০১৭১১-০০০৫৫৫'],T('পুরো জোন','Whole zone')):roleCard('DG',T('তদারকি','Monitoring'),'c-violet',null,T('সব ৪৯ SSAE/WAY','All 49 SSAE/WAY'))+roleCard('ADG-INFRA',T('তদারকি','Monitoring'),'c-violet',null,T('সব ৪৯ SSAE/WAY','All 49 SSAE/WAY'))}
 openDrawer(`<div class="dh"><div><div class="small muted">${T('অফিস','OFFICE')}</div><h3 style="font-size:1.15rem">${title}</h3><div class="small muted">${sub}</div></div><button class="iconbtn right" onclick="closeAll();ORG.sel=null;drawOrg()">${ic('x',18)}</button></div>
 <div class="db">${info}<div class="sep"></div><div class="flex" style="margin-bottom:8px"><h4>${T('রোল ও ব্যবহারকারী','Roles & users')}</h4>${admin?`<button class="btn sm right" onclick="toast(T('রোল ফর্ম খুলবে','Role form opens'))">${ic('plus',14)} ${T('নতুন রোল','New role')}</button>`:''}</div>${roles}
 ${admin?`<div class="alertbox info small">${ic('info',17)}<div>${T('রোলের নাম অফিস কোড দিয়ে তৈরি হয় (যেমন SSAE-CML, AEN-CML) যাতে আলাদা অফিসের একই পদ আলাদা করা যায়। রোলের ধরন: “তদারকি” বা “SSAE/WAY (এন্ড ইউজার)”।','Role names include the office code (e.g. SSAE-CML, AEN-CML) so the same post in different offices stays distinct. Role type: “Monitoring” or “SSAE/WAY (end user)”.')}</div></div>`:''}</div>
 ${admin?`<div class="df"><button class="btn">${ic('plus',15)} ${T('অধীন অফিস','Child office')}</button><button class="btn" onclick="officeForm()">${ic('edit',15)} ${T('অফিস সম্পাদনা','Edit office')}</button><button class="btn red">${T('নিষ্ক্রিয়','Deactivate')}</button></div>`:''}`)}
function officeForm(){openDrawer(`<div class="dh"><div><h3>${T('অফিস যোগ / সম্পাদনা','Add / edit office')}</h3><div class="small muted">${T('শুধু অ্যাডমিন · সব পরিবর্তন অডিট লগে','Admin only · audited')}</div></div><button class="iconbtn right" onclick="closeAll()">${ic('x',18)}</button></div>
 <div class="db"><div class="field"><label>${T('অফিসের স্তর','Office level')} <span class="req">*</span></label><select class="inp"><option>SSAE/WAY (${T('পি-ওয়ে স্টোর','P-Way store')})</option><option>AEN / SAEN</option><option>DEN</option><option>${T('প্রধান প্রকৌশলী','Chief Engineer')}</option><option>${T('সদর দপ্তর','HQ')}</option></select><div class="hint">${T('স্তরগুলো মাস্টার সেটিংসে বদলানো/যোগ করা যায়','Levels can be changed in Master Settings')}</div></div>
 <div class="grid g2"><div class="field"><label>${T('নাম (বাংলা)','Name (Bangla)')} <span class="req">*</span></label><input class="inp" value="কুমিল্লা"></div><div class="field"><label>${T('নাম (ইংরেজি)','Name (English)')} <span class="req">*</span></label><input class="inp" value="Cumilla"></div>
 <div class="field"><label>${T('কোড','Code')} <span class="req">*</span></label><input class="inp" value="CML"><div class="hint">${T('প্রদর্শিত: SSAE/WAY CML · সিস্টেম কী: SSAE/WAY-CML','Shown: SSAE/WAY CML · key: SSAE/WAY-CML')}</div></div><div class="field"><label>${T('অবস্থা','Status')}</label><select class="inp"><option>${T('সক্রিয়','Active')}</option><option>${T('প্রস্তাবিত','Proposed')}</option><option>${T('পাইলট','Piloted')}</option></select></div></div>
 <div class="field"><label>${T('ঊর্ধ্বতন অফিস','Parent office')} <span class="req">*</span></label><select class="inp"><option>AEN / SAEN ${T('কুমিল্লা','Cumilla')} (CML)</option></select></div>
 <div class="field"><label>${T('ম্যাপে অবস্থান (স্টেশন)','Map location (station)')}</label><select class="inp"><option>${T('কুমিল্লা','Cumilla')} (CML)</option></select></div>
 <div class="field"><label>${T('ঠিকানা ও ফোন','Address & phone')}</label><input class="inp" value="${T('রেলওয়ে স্টেশন রোড, কুমিল্লা','Railway Station Road, Cumilla')}"></div>
 <label class="flex"><input type="checkbox" checked> ${T('স্বয়ংক্রিয়ভাবে দুটি রোল তৈরি করুন: SSAE-CML ও SK-CML','Create two roles automatically: SSAE-CML and SK-CML')}</label></div>
 <div class="df"><button class="btn" onclick="closeAll()">${T('বাতিল','Cancel')}</button><button class="btn pri" onclick="closeAll();toast(T('অফিস সংরক্ষিত','Office saved'))">${T('সংরক্ষণ','Save')}</button></div>`)}
