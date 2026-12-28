/* ===================== icons (24px stroke icons) ===================== */
const IC = {
 home:'<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
 grid:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
 box:'<path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/><path d="M12 13v8"/>',
 in:'<path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M4 17v3h16v-3"/>',
 out:'<path d="M12 15V3"/><path d="M7 8l5-5 5 5"/><path d="M4 17v3h16v-3"/>',
 req:'<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h3"/>',
 swap:'<path d="M7 4L3 8l4 4"/><path d="M3 8h14"/><path d="M17 20l4-4-4-4"/><path d="M21 16H7"/>',
 ret:'<path d="M9 14L4 9l5-5"/><path d="M4 9h11a5 5 0 010 10h-3"/>',
 dmg:'<path d="M12 3l10 18H2L12 3z"/><path d="M12 10v5M12 18h.01"/>',
 cart:'<circle cx="9" cy="20" r="1.5"/><circle cx="18" cy="20" r="1.5"/><path d="M2 3h3l2.5 12h12L22 7H6"/>',
 audit:'<path d="M9 11l2 2 4-4"/><rect x="4" y="3" width="16" height="18" rx="2"/>',
 cal:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
 report:'<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
 file:'<path d="M14 3H6a2 2 0 00-2 2v14a2 2 0 002 2h12a2 2 0 002-2V9z"/><path d="M14 3v6h6"/>',
 map:'<path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2-6-2z"/><path d="M9 4v14M15 6v14"/>',
 org:'<rect x="9" y="2" width="6" height="5" rx="1"/><rect x="2" y="17" width="6" height="5" rx="1"/><rect x="16" y="17" width="6" height="5" rx="1"/><rect x="9" y="17" width="6" height="5" rx="1"/><path d="M12 7v5M5 17v-5h14v5M12 12v5"/>',
 users:'<circle cx="9" cy="8" r="3.5"/><path d="M2 21a7 7 0 0114 0"/><circle cx="17" cy="9" r="2.5"/><path d="M17 14a5 5 0 015 5"/>',
 shield:'<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
 cog:'<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z"/>',
 bell:'<path d="M18 8a6 6 0 10-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 01-3.4 0"/>',
 search:'<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
 check:'<path d="M20 6L9 17l-5-5"/>', x:'<path d="M18 6L6 18M6 6l12 12"/>',
 clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/>',
 print:'<path d="M6 9V3h12v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M6 14h12v7H6z"/>',
 dl:'<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>', up:'<path d="M12 21V9M7 14l5-5 5 5M4 4h16"/>',
 plus:'<path d="M12 5v14M5 12h14"/>', minus:'<path d="M5 12h14"/>',
 chev:'<path d="M9 6l6 6-6 6"/>', chevd:'<path d="M6 9l6 6 6-6"/>',
 alert:'<circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16h.01"/>',
 info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
 phone:'<rect x="6" y="2" width="12" height="20" rx="3"/><path d="M11 18h2"/>',
 lock:'<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 018 0v4"/>',
 eye:'<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
 edit:'<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4z"/>',
 filter:'<path d="M3 4h18l-7 9v6l-4 2v-8z"/>',
 layers:'<path d="M12 2l10 6-10 6L2 8z"/><path d="M2 14l10 6 10-6"/>',
 rail:'<path d="M7 3L5 21M17 3l2 18M6 7h12M5.6 11h12.8M5.2 15h13.6M4.8 19h14.4"/>',
 train:'<rect x="5" y="3" width="14" height="14" rx="3"/><path d="M5 11h14M9 21l-2-3M15 21l2-3"/><circle cx="9" cy="14" r="1"/><circle cx="15" cy="14" r="1"/>',
 pin:'<path d="M12 21s-7-6.5-7-12a7 7 0 0114 0c0 5.5-7 12-7 12z"/><circle cx="12" cy="9" r="2.5"/>',
 barcode:'<path d="M4 5v14M7 5v14M11 5v14M14 5v14M17 5v14M20 5v14"/>',
 attach:'<path d="M21 11l-8.5 8.5a5 5 0 01-7-7L14 4a3.5 3.5 0 015 5l-8.5 8.5a2 2 0 01-3-3L15 7"/>',
 logout:'<path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4"/><path d="M16 17l5-5-5-5M21 12H9"/>',
 trend:'<path d="M3 17l6-6 4 4 8-8"/><path d="M14 7h7v7"/>',
 money:'<rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="3"/>',
 gate:'<path d="M3 21V5l9-2 9 2v16"/><path d="M8 21v-9h8v9"/>',
 send:'<path d="M22 2L11 13"/><path d="M22 2l-7 20-4-9-9-4z"/>',
 menu:'<path d="M3 6h18M3 12h18M3 18h18"/>', back:'<path d="M15 18l-6-6 6-6"/>',
 star:'<path d="M12 3l2.8 5.8 6.2.9-4.5 4.4 1 6.2L12 17.4 6.5 20.3l1-6.2L3 9.7l6.2-.9z"/>',
 scan:'<path d="M3 7V5a2 2 0 012-2h2M17 3h2a2 2 0 012 2v2M21 17v2a2 2 0 01-2 2h-2M7 21H5a2 2 0 01-2-2v-2M7 12h10"/>',
 bolt:'<path d="M13 2L3 14h9l-1 8 10-12h-9z"/>', fit:'<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>'
};
function ic(n,s=20,sw=2){return `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round">${IC[n]||''}</svg>`}

/* ===================== helpers ===================== */
const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
const BN='০১২৩৪৫৬৭৮৯';
function bn(n){return String(n).replace(/\d/g,d=>BN[d])}
function fmt(n,dec=0){const s=Number(n).toLocaleString('en-IN',{maximumFractionDigits:dec,minimumFractionDigits:dec});return STATE.lang==='bn'?bn(s):s}
function tk(n){ // BDT, Indian grouping, crore/lakh
 if(n>=1e7) return (STATE.lang==='bn'?'৳ ':'BDT ')+fmt(n/1e7,2)+(STATE.lang==='bn'?' কোটি':' Cr');
 if(n>=1e5) return (STATE.lang==='bn'?'৳ ':'BDT ')+fmt(n/1e5,2)+(STATE.lang==='bn'?' লক্ষ':' Lakh');
 return (STATE.lang==='bn'?'৳ ':'BDT ')+fmt(n)}
function T(b,e){return STATE.lang==='bn'?b:e}
let SEED=7;function rnd(){SEED=(SEED*16807)%2147483647;return SEED/2147483647}
function toast(msg){const t=$('#toast');t.innerHTML=ic('check',18)+msg;t.classList.add('on');clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('on'),2600)}
function openDrawer(html){$('#drawer').innerHTML=html;$('#drawer').classList.add('open');$('#scrim').classList.add('on')}
function closeAll(){$('#drawer').classList.remove('open');$$('.modal').forEach(m=>m.classList.remove('open'));$('#scrim').classList.remove('on')}
function openModal(id){$('#'+id).classList.add('open');$('#scrim').classList.add('on')}

/* ===================== mini charts (pure SVG) ===================== */
function lineChart(series,labels,{h=220,w=640,colors=['#0B7D5D','#E0610F']}={}){
 const pad={l:46,r:14,t:14,b:28},iw=w-pad.l-pad.r,ih=h-pad.t-pad.b;
 const max=Math.ceil(Math.max(...series.flat())*1.15/100)*100||10;
 const x=i=>pad.l+i*iw/(labels.length-1),y=v=>pad.t+ih-v/max*ih;
 let g='';for(let k=0;k<=4;k++){const v=max*k/4,yy=y(v);g+=`<line x1="${pad.l}" x2="${w-pad.r}" y1="${yy}" y2="${yy}" stroke="#EEF2EF"/><text x="${pad.l-8}" y="${yy+4}" text-anchor="end">${fmt(v)}</text>`}
 labels.forEach((l,i)=>g+=`<text x="${x(i)}" y="${h-8}" text-anchor="middle">${l}</text>`);
 series.forEach((s,si)=>{const c=colors[si];const p=s.map((v,i)=>`${x(i)},${y(v)}`).join(' ');
  g+=`<polygon points="${pad.l},${y(0)} ${p} ${x(s.length-1)},${y(0)}" fill="${c}" opacity=".08"/><polyline points="${p}" fill="none" stroke="${c}" stroke-width="2.6" stroke-linejoin="round"/>`;
  s.forEach((v,i)=>g+=`<circle cx="${x(i)}" cy="${y(v)}" r="3.2" fill="#fff" stroke="${c}" stroke-width="2"><title>${fmt(v)}</title></circle>`)});
 return `<svg class="chart" viewBox="0 0 ${w} ${h}" width="100%">${g}</svg>`}
function barChart(rows,{w=420,color='#0B7D5D',unit=''}={}){ // rows [label,value]
 const max=Math.max(...rows.map(r=>r[1])),rh=30,h=rows.length*rh+6,lw=170;
 let g='';rows.forEach((r,i)=>{const bw=(w-lw-60)*r[1]/max,yy=i*rh+4;
  g+=`<text x="${lw-8}" y="${yy+17}" text-anchor="end" style="fill:#3A4555;font-size:12px">${r[0]}</text><rect x="${lw}" y="${yy+5}" width="${w-lw-60}" height="16" rx="4" fill="#F0F3F1"/><rect x="${lw}" y="${yy+5}" width="${bw}" height="16" rx="4" fill="${r[2]||color}"/><text x="${lw+bw+6}" y="${yy+17}" style="fill:#1C2430;font-weight:600">${fmt(r[1])}${unit}</text>`});
 return `<svg class="chart" viewBox="0 0 ${w} ${h}" width="100%">${g}</svg>`}
function donut(parts,{size=170,label='',sub=''}={}){ // parts [label,value,color]
 const tot=parts.reduce((a,p)=>a+p[1],0),r=size/2-14,c=size/2,C=2*Math.PI*r;let off=0,g='';
 parts.forEach(p=>{const l=C*p[1]/tot;g+=`<circle cx="${c}" cy="${c}" r="${r}" fill="none" stroke="${p[2]}" stroke-width="24" stroke-dasharray="${l} ${C-l}" stroke-dashoffset="${-off}" transform="rotate(-90 ${c} ${c})"><title>${p[0]}: ${fmt(p[1])}</title></circle>`;off+=l});
 g+=`<text x="${c}" y="${c-2}" text-anchor="middle" style="font-size:17px;font-weight:700;fill:#1C2430">${label}</text><text x="${c}" y="${c+16}" text-anchor="middle">${sub}</text>`;
 return `<svg class="chart" viewBox="0 0 ${size} ${size}" width="${size}" height="${size}">${g}</svg>`}
function vbars(groups,labels,{w=640,h=220,colors=['#0B7D5D','#E0610F']}={}){
 const pad={l:46,r:10,t:10,b:28},iw=w-pad.l-pad.r,ih=h-pad.t-pad.b,max=Math.ceil(Math.max(...groups.flat())*1.15/100)*100;
 const gw=iw/labels.length,bw=Math.min(18,(gw-12)/groups.length);let g='';
 for(let k=0;k<=4;k++){const v=max*k/4,yy=pad.t+ih-v/max*ih;g+=`<line x1="${pad.l}" x2="${w-pad.r}" y1="${yy}" y2="${yy}" stroke="#EEF2EF"/><text x="${pad.l-8}" y="${yy+4}" text-anchor="end">${fmt(v)}</text>`}
 labels.forEach((l,i)=>{const x0=pad.l+i*gw+(gw-bw*groups.length-4*(groups.length-1))/2;
  groups.forEach((s,si)=>{const bh=s[i]/max*ih;g+=`<rect x="${x0+si*(bw+4)}" y="${pad.t+ih-bh}" width="${bw}" height="${bh}" rx="3" fill="${colors[si]}"><title>${fmt(s[i])}</title></rect>`});
  g+=`<text x="${pad.l+i*gw+gw/2}" y="${h-8}" text-anchor="middle">${l}</text>`});
 return `<svg class="chart" viewBox="0 0 ${w} ${h}" width="100%">${g}</svg>`}
function spark(vals,c='#0B7D5D',w=90,h=28){const max=Math.max(...vals),min=Math.min(...vals);const p=vals.map((v,i)=>`${i*w/(vals.length-1)},${h-2-(v-min)/(max-min||1)*(h-4)}`).join(' ');return `<svg width="${w}" height="${h}"><polyline points="${p}" fill="none" stroke="${c}" stroke-width="2"/></svg>`}
