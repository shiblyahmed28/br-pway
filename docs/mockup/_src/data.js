/* ==========================================================================
   P-Way MMS — MOCKUP DEMO DATA (illustrative only, not BR data)
   Station coordinates and line shapes are APPROXIMATE, for layout only.
   ========================================================================== */
const DEMO = {};

/* ---------- Stations: code, English, Bangla, lat, lon, type (J=junction, R=regular, B=border/terminal) ---------- */
DEMO.stations = [
 ["DA","Dhaka Kamalapur","ঢাকা কমলাপুর",23.732,90.426,"J"],["TJN","Tejgaon","তেজগাঁও",23.758,90.394,"R"],
 ["DABB","Dhaka Airport","ঢাকা বিমানবন্দর",23.852,90.408,"R"],["TGI","Tongi","টঙ্গী",23.898,90.405,"J"],
 ["JYR","Joydebpur","জয়দেবপুর",23.997,90.418,"J"],["NJ","Narayanganj","নারায়ণগঞ্জ",23.618,90.500,"B"],
 ["GRS","Ghorasal","ঘোড়াশাল",23.935,90.62,"R"],["NRC","Narsingdi","নরসিংদী",23.921,90.716,"R"],
 ["BCI","Bhairab Bazar","ভৈরব বাজার",24.050,90.978,"J"],["BBA","Brahmanbaria","ব্রাহ্মণবাড়িয়া",23.957,91.113,"R"],
 ["AKA","Akhaura","আখাউড়া",23.866,91.208,"J"],["CML","Cumilla","কুমিল্লা",23.462,91.180,"R"],
 ["LKM","Laksam","লাকসাম",23.245,91.128,"J"],["CHP","Chandpur","চাঁদপুর",23.228,90.655,"B"],
 ["NKL","Noakhali","নোয়াখালী",22.870,91.097,"B"],["FNI","Feni","ফেনী",23.010,91.397,"J"],
 ["CNKA","Chinki Astana","চিনকী আস্তানা",22.780,91.535,"R"],["SKD","Sitakunda","সীতাকুণ্ড",22.620,91.660,"R"],
 ["CTG","Chattogram","চট্টগ্রাম",22.334,91.820,"J"],["SLHR","Sholashahar","ষোলশহর",22.372,91.826,"J"],
 ["CGD","Chattogram Goods (CGD)","চট্টগ্রাম গুডস (সিজিডি)",22.318,91.800,"B"],
 ["DHZ","Dohazari","দোহাজারী",22.160,92.070,"R"],["CHKRA","Chakaria","চকরিয়া",21.770,92.075,"R"],
 ["CXBZR","Cox's Bazar","কক্সবাজার",21.440,92.010,"B"],
 ["SSJ","Shaistaganj","শায়েস্তাগঞ্জ",24.285,91.455,"J"],["SRG","Sreemangal","শ্রীমঙ্গল",24.307,91.730,"R"],
 ["KRF","Kulaura","কুলাউড়া",24.510,92.033,"J"],["SYT","Sylhet","সিলেট",24.885,91.870,"B"],
 ["KFJ","Kishoreganj","কিশোরগঞ্জ",24.433,90.780,"R"],["GFN","Gafargaon","গফরগাঁও",24.430,90.555,"R"],
 ["MYM","Mymensingh","ময়মনসিংহ",24.750,90.410,"J"],["KYTO","Kewatkhali","কেওয়াটখালী",24.775,90.385,"J"],
 ["SZG","Shyamganj","শ্যামগঞ্জ",24.840,90.610,"J"],["NTK","Netrokona","নেত্রকোনা",24.880,90.725,"R"],
 ["MHG","Mohanganj","মোহনগঞ্জ",24.870,90.970,"B"],["JLX","Jamalpur","জামালপুর",24.920,89.950,"J"],
 ["DWB","Dewanganj Bazar","দেওয়ানগঞ্জ বাজার",25.135,89.770,"B"],["TKND","Tarakandi","তারাকান্দি",24.830,89.800,"B"],
 ["TNG","Tangail","টাঙ্গাইল",24.250,89.920,"R"],["BBE","BB Setu East","বঙ্গবন্ধু সেতু পূর্ব",24.390,89.810,"J"],
 ["BBW","BB Setu West","বঙ্গবন্ধু সেতু পশ্চিম",24.385,89.690,"J"],["SJYB","Sirajganj Bazar","সিরাজগঞ্জ বাজার",24.455,89.705,"B"],
 ["ULP","Ullapara","উল্লাপাড়া",24.315,89.570,"R"],["ISD","Ishwardi","ঈশ্বরদী",24.130,89.070,"J"],
 ["PEY","Paksey","পাকশী",24.065,89.040,"R"],["BYM","Bheramara","ভেড়ামারা",24.020,88.985,"R"],
 ["PDH","Poradah","পোড়াদহ",23.855,89.065,"J"],["KST","Kushtia","কুষ্টিয়া",23.905,89.125,"R"],
 ["RB","Rajbari","রাজবাড়ী",23.760,89.645,"J"],["FDP","Faridpur","ফরিদপুর",23.605,89.840,"R"],
 ["BGA","Bhanga","ভাঙ্গা",23.385,89.985,"J"],["MWA","Mawa","মাওয়া",23.470,90.260,"R"],
 ["KLKH","Kalukhali","কালুখালী",23.670,89.480,"J"],["KSNI","Kashiani","কাশিয়ানী",23.200,89.780,"R"],
 ["GPG","Gopalganj","গোপালগঞ্জ",23.005,89.825,"B"],["NRL","Narail","নড়াইল",23.170,89.500,"R"],
 ["CO","Chuadanga","চুয়াডাঙ্গা",23.640,88.840,"R"],["DSA","Darshana","দর্শনা",23.530,88.800,"B"],
 ["MBRG","Mobarakganj","মোবারকগঞ্জ",23.420,89.100,"R"],["JS","Jashore","যশোর",23.170,89.210,"J"],
 ["NWP","Noapara","নওয়াপাড়া",23.010,89.415,"R"],["KLN","Khulna","খুলনা",22.820,89.560,"J"],
 ["MOGA","Mongla","মোংলা",22.490,89.600,"B"],["ABD","Abdulpur","আব্দুলপুর",24.270,88.965,"J"],
 ["RJHI","Rajshahi","রাজশাহী",24.370,88.600,"J"],["AUA","Amnura","আমনূরা",24.630,88.400,"J"],
 ["CPN","Chapai Nawabganj","চাঁপাইনবাবগঞ্জ",24.595,88.270,"B"],["NTR","Natore","নাটোর",24.420,89.000,"R"],
 ["STU","Santahar","সান্তাহার",24.805,88.990,"J"],["JPH","Joypurhat","জয়পুরহাট",25.100,89.020,"R"],
 ["HL","Hili","হিলি",25.280,89.010,"R"],["PBT","Parbatipur","পার্বতীপুর",25.660,88.920,"J"],
 ["DGP","Dinajpur","দিনাজপুর",25.630,88.640,"R"],["THRD","Thakurgaon","ঠাকুরগাঁও",26.030,88.460,"R"],
 ["PCG","Panchagarh","পঞ্চগড়",26.335,88.555,"B"],["SDP","Saidpur","সৈয়দপুর",25.780,88.900,"R"],
 ["CLH","Chilahati","চিলাহাটি",26.250,88.840,"B"],["RNP","Rangpur","রংপুর",25.750,89.250,"R"],
 ["KAU","Kaunia","কাউনিয়া",25.775,89.420,"J"],["TTA","Teesta","তিস্তা",25.840,89.470,"J"],
 ["LMH","Lalmonirhat","লালমনিরহাট",25.920,89.450,"J"],["BRM","Burimari","বুড়িমারী",26.410,88.950,"B"],
 ["BGC","Bogura","বগুড়া",24.850,89.370,"R"],["BNPR2","Bonarpara","বোনারপাড়া",25.130,89.550,"J"],
 ["GBD","Gaibandha","গাইবান্ধা",25.330,89.535,"R"],["BMV","Bamondanga","বামনডাঙ্গা",25.520,89.560,"R"]
];

/* ---------- Rail lines: [id, name, gauge(MG|BG|DG), track(S|D), traction, mps, station sequence] ---------- */
DEMO.lines = [
 ["L01","Dhaka – Tongi – Joydebpur","DG","D","Diesel",80,["DA","TJN","DABB","TGI","JYR"]],
 ["L02","Dhaka – Narayanganj","DG","D","Diesel",50,["DA","NJ"]],
 ["L03","Tongi – Bhairab – Akhaura","MG","D","Diesel",80,["TGI","GRS","NRC","BCI","BBA","AKA"]],
 ["L04","Akhaura – Laksam – Chattogram","MG","D","Diesel",80,["AKA","CML","LKM","FNI","CNKA","SKD","CTG"]],
 ["L05","Chattogram – Sholashahar","MG","S","Diesel",40,["CTG","SLHR"]],
 ["L06","Chattogram – CGD","MG","S","Diesel",25,["CTG","CGD"]],
 ["L07","Chattogram – Cox's Bazar","DG","S","Diesel",100,["CTG","DHZ","CHKRA","CXBZR"]],
 ["L08","Laksam – Chandpur","MG","S","Diesel",60,["LKM","CHP"]],
 ["L09","Laksam – Noakhali","MG","S","Diesel",60,["LKM","NKL"]],
 ["L10","Akhaura – Sylhet","MG","S","Diesel",70,["AKA","SSJ","SRG","KRF","SYT"]],
 ["L11","Bhairab – Kishoreganj – Mymensingh","MG","S","Diesel",60,["BCI","KFJ","MYM"]],
 ["L12","Joydebpur – Mymensingh – Jamalpur","MG","S","Diesel",70,["JYR","GFN","MYM","KYTO","JLX","DWB"]],
 ["L13","Kewatkhali – Mohanganj","MG","S","Diesel",50,["KYTO","SZG","NTK","MHG"]],
 ["L14","Jamalpur – Tarakandi","MG","S","Diesel",50,["JLX","TKND"]],
 ["L15","Joydebpur – Bangabandhu Setu – Ishwardi","DG","S","Diesel",80,["JYR","TNG","BBE","BBW","ULP","ISD"]],
 ["L16","BB Setu West – Sirajganj Bazar","BG","S","Diesel",50,["BBW","SJYB"]],
 ["L17","Ishwardi – Poradah – Darshana","BG","D","Diesel",90,["ISD","PEY","BYM","PDH","CO","DSA"]],
 ["L18","Darshana – Jashore – Khulna","BG","S","Diesel",90,["DSA","MBRG","JS","NWP","KLN"]],
 ["L19","Khulna – Mongla","BG","S","Diesel",80,["KLN","MOGA"]],
 ["L20","Poradah – Rajbari – Bhanga","BG","S","Diesel",70,["PDH","KST","KLKH","RB","FDP","BGA"]],
 ["L21","Kalukhali – Gopalganj","BG","S","Diesel",60,["KLKH","KSNI","GPG"]],
 ["L22","Dhaka – Mawa – Bhanga – Jashore (Padma Link)","BG","S","Diesel",120,["DA","MWA","BGA","NRL","JS"]],
 ["L23","Ishwardi – Abdulpur – Rajshahi","BG","D","Diesel",90,["ISD","ABD","RJHI","AUA","CPN"]],
 ["L24","Abdulpur – Santahar – Parbatipur","BG","S","Diesel",90,["ABD","NTR","STU","JPH","HL","PBT"]],
 ["L25","Parbatipur – Dinajpur – Panchagarh","DG","S","Diesel",70,["PBT","DGP","THRD","PCG"]],
 ["L26","Parbatipur – Saidpur – Chilahati","BG","S","Diesel",70,["PBT","SDP","CLH"]],
 ["L27","Parbatipur – Rangpur – Kaunia – Lalmonirhat","MG","S","Diesel",60,["PBT","RNP","KAU","TTA","LMH"]],
 ["L28","Lalmonirhat – Burimari","MG","S","Diesel",50,["LMH","BRM"]],
 ["L29","Santahar – Bogura – Bonarpara – Kaunia","MG","S","Diesel",60,["STU","BGC","BNPR2","GBD","BMV","KAU"]]
];

/* ---------- Organisation (from BR organogram v7 + Cumilla). status: E existing, P proposed, L piloted ---------- */
DEMO.org = {
 hq:{code:"HQ",en:"Rail Bhaban HQ",bn:"রেল ভবন (সদর দপ্তর)",roles:["DG","ADG (Infrastructure)"],lat:23.735,lon:90.405},
 zones:[
  {code:"CE-E",en:"Chief Engineer East",bn:"প্রধান প্রকৌশলী (পূর্ব)",lat:22.36,lon:91.80,dens:[
   {code:"DEN1-DA",en:"DEN-1 Dhaka",bn:"বিভাগীয় প্রকৌশলী-১ ঢাকা",st:"DA",subs:[
    {code:"DA",en:"Dhaka",bn:"ঢাকা",st:"DA",ssae:[["DA","Kamalapur","কমলাপুর","L"],["TGI","Tongi","টঙ্গী","E"]]},
    {code:"JLX",en:"Jamalpur",bn:"জামালপুর",st:"JLX",ssae:[["DWB","Dewanganj","দেওয়ানগঞ্জ","E"],["JLX","Jamalpur","জামালপুর","E"],["TKND","Tarakandi","তারাকান্দি","P"]]},
    {code:"MYM",en:"Mymensingh",bn:"ময়মনসিংহ",st:"MYM",ssae:[["SZG","Shyamganj","শ্যামগঞ্জ","E"],["KYTO","Kewatkhali","কেওয়াটখালী","E"],["GFN","Gafargaon","গফরগাঁও","E"]]}]},
   {code:"DEN2-DA",en:"DEN-2 Dhaka",bn:"বিভাগীয় প্রকৌশলী-২ ঢাকা",st:"DA",subs:[
    {code:"AKA",en:"Akhaura",bn:"আখাউড়া",st:"AKA",ssae:[["AKA","Akhaura","আখাউড়া","E"],["SSJ","Shaistaganj","শায়েস্তাগঞ্জ","E"]]},
    {code:"BCI",en:"Bhairab Bazar",bn:"ভৈরব বাজার",st:"BCI",ssae:[["KFJ","Kishoreganj","কিশোরগঞ্জ","E"],["NRC","Narsingdi","নরসিংদী","E"]]},
    {code:"SYT",en:"Sylhet",bn:"সিলেট",st:"SYT",ssae:[["SRG","Sreemangal","শ্রীমঙ্গল","E"],["KRF","Kulaura","কুলাউড়া","E"],["SYT","Sylhet","সিলেট","E"]]}]},
   {code:"DEN3-DA",en:"DEN-3 Dhaka",bn:"বিভাগীয় প্রকৌশলী-৩ ঢাকা",st:"DA",subs:[]},
   {code:"DEN1-CTG",en:"DEN-1 Chattogram",bn:"বিভাগীয় প্রকৌশলী-১ চট্টগ্রাম",st:"CTG",subs:[
    {code:"CTG",en:"Chattogram",bn:"চট্টগ্রাম",st:"CTG",ssae:[["SLHR","Sholashahar","ষোলশহর","E"],["CTG","Chattogram","চট্টগ্রাম","E"]]},
    {code:"FNI",en:"Feni",bn:"ফেনী",st:"FNI",ssae:[["CNKA","Chinki Astana","চিনকী আস্তানা","E"],["FNI","Feni","ফেনী","E"]]},
    {code:"CML",en:"Cumilla",bn:"কুমিল্লা",st:"CML",ssae:[["LKM","Laksam","লাকসাম","E"],["CML","Cumilla","কুমিল্লা","E"]]}]},
   {code:"DEN2-CTG",en:"DEN-2 Chattogram",bn:"বিভাগীয় প্রকৌশলী-২ চট্টগ্রাম",st:"CTG",subs:[]},
   {code:"DEN3-CTG",en:"DEN-3 Chattogram",bn:"বিভাগীয় প্রকৌশলী-৩ চট্টগ্রাম",st:"CGD",subs:[
    {code:"CGD",en:"CGD Chattogram",bn:"সিজিডি চট্টগ্রাম",st:"CGD",ssae:[["CGD","CGD","সিজিডি","E"]]}]},
   {code:"DEN4-CXBZR",en:"DEN-4 Cox's Bazar",bn:"বিভাগীয় প্রকৌশলী-৪ কক্সবাজার",st:"CXBZR",prop:1,subs:[
    {code:"CXBZR",en:"Cox's Bazar",bn:"কক্সবাজার",st:"CXBZR",prop:1,ssae:[["CHKRA","Chakaria","চকরিয়া","P"]]}]}
  ]},
  {code:"CE-W",en:"Chief Engineer West",bn:"প্রধান প্রকৌশলী (পশ্চিম)",lat:22.82,lon:89.55,dens:[
   {code:"DEN1-PEY",en:"DEN-1 Paksey",bn:"বিভাগীয় প্রকৌশলী-১ পাকশী",st:"PEY",subs:[
    {code:"RB",en:"Rajbari",bn:"রাজবাড়ী",st:"RB",ssae:[["RB","Rajbari","রাজবাড়ী","E"],["KST","Kushtia","কুষ্টিয়া","E"],["KSNI","Kashiani","কাশিয়ানী","P"]]},
    {code:"JS",en:"Jashore",bn:"যশোর",st:"JS",ssae:[["JS","Jashore","যশোর","E"],["KLN","Khulna","খুলনা","E"],["MOGA","Mongla","মোংলা","P"]]},
    {code:"CO",en:"Chuadanga",bn:"চুয়াডাঙ্গা",st:"CO",ssae:[["CO","Chuadanga","চুয়াডাঙ্গা","E"],["BYM","Bheramara","ভেড়ামারা","E"],["MBRG","Mobarakganj","মোবারকগঞ্জ","E"]]}]},
   {code:"DEN2-PEY",en:"DEN-2 Paksey",bn:"বিভাগীয় প্রকৌশলী-২ পাকশী",st:"PEY",subs:[
    {code:"PEY",en:"Paksey",bn:"পাকশী",st:"PEY",ssae:[["ISD","Ishwardi","ঈশ্বরদী","E"],["SJYB","Sirajganj Bazar","সিরাজগঞ্জ বাজার","E"]]},
    {code:"RJHI",en:"Rajshahi",bn:"রাজশাহী",st:"RJHI",ssae:[["RJHI","Rajshahi","রাজশাহী","E"],["STU","Santahar","সান্তাহার","E"],["AUA","Amnura","আমনূরা","E"]]},
    {code:"PBT",en:"Parbatipur",bn:"পার্বতীপুর",st:"PBT",ssae:[["SDP","Saidpur","সৈয়দপুর","E"],["PBT","Parbatipur","পার্বতীপুর","E"],["HL","Hili","হিলি","E"]]},
    {code:"JYR",en:"Joydebpur",bn:"জয়দেবপুর",st:"JYR",ssae:[["JYR","Joydebpur","জয়দেবপুর","E"]]}]},
   {code:"DEN-LMH",en:"DEN Lalmonirhat",bn:"বিভাগীয় প্রকৌশলী লালমনিরহাট",st:"LMH",subs:[
    {code:"LMH",en:"Lalmonirhat",bn:"লালমনিরহাট",st:"LMH",ssae:[["LMH","Lalmonirhat","লালমনিরহাট","E"],["TTA","Teesta","তিস্তা","E"],["BMV","Bamondanga","বামনডাঙ্গা","E"]]},
    {code:"DGP",en:"Dinajpur",bn:"দিনাজপুর",st:"DGP",ssae:[["RNP","Rangpur","রংপুর","E"],["DGP","Dinajpur","দিনাজপুর","E"],["THRD","Thakurgaon","ঠাকুরগাঁও","E"]]},
    {code:"BGC",en:"Bogura",bn:"বগুড়া",st:"BGC",ssae:[["BGC","Bogura","বগুড়া","E"],["BNPR2","Bonarpara","বোনারপাড়া","E"]]}]}
  ]}
 ]
};

/* ---------- Stock categories & conditions (BR method) ---------- */
DEMO.categories = [
 {k:"IMP",bn:"ইমপ্রেস স্টক",en:"Imprest Stock",color:"#0F766E"},
 {k:"SAR",bn:"এস এ রিটার্ন স্টক",en:"S A Return Stock",color:"#7C3AED"},
 {k:"CON",bn:"কনজিউমেবল স্টক",en:"Consumable Stock",color:"#D97706"},
 {k:"PET",bn:"পেটি স্টক",en:"Petty Stock",color:"#2563EB"},
 {k:"RLF",bn:"রিলিফ ট্রেন স্টক",en:"Relief Train Stock",color:"#DC2626"}
];
DEMO.conditions = {NEW:{bn:"নতুন",en:"New"},SH:{bn:"পুরাতন ব্যবহারযোগ্য (S/H)",en:"Second-hand (S/H)"},US:{bn:"অকেজো (U/S)",en:"Unserviceable (U/S)"}};

/* ---------- Items (subset of the 526-item list; numbers are demo) ----------
   code, name bn, name en, unit, categories used, sanction scale, reorder level, rate(BDT) */
DEMO.items = [
 ["PW-RL-0001","রেল ৯০ পাঃ এ","Rail 90 lb A","ফুট",["PET","RLF"],1200,300,2850],
 ["PW-RL-0002","রেল ৭৫ পাঃ এ","Rail 75 lb A","ফুট",["IMP","PET","SAR"],900,250,2400],
 ["PW-FP-0001","ফিস প্লেট ৭৫ পাঃ এ","Fish Plate 75 lb A","টা",["IMP","PET","RLF"],144,40,1850],
 ["PW-FB-0001","ফিস বোল্টস ৭৫ পাঃ এ","Fish Bolts 75 lb A","টা",["IMP","PET","RLF"],500,120,145],
 ["PW-ER-0001","ইলাষ্টিক রেল ক্লিপ ৯০ পাঃ এ","Elastic Rail Clip 90 lb A","টা",["PET","RLF","SAR"],20000,3000,95],
 ["PW-ES-0001","ইলাষ্টিক স্পাইকস","Elastic Spikes","টা",["IMP","RLF","SAR"],8000,1500,60],
 ["PW-GF-0001","জি এফ এন লাইনার ৯০ পাঃ এ","GFN Liner 90 lb A","টা",["PET","RLF"],13000,2000,42],
 ["PW-RP-0001","গ্রুভড রাবার প্যাড ৯০ পাঃ এ","Grooved Rubber Pad 90 lb A","টা",["PET","RLF"],3500,800,55],
 ["PW-SL-0001","পিসি স্লিপার এমজি","PC Sleeper MG","টা",["PET","RLF","SAR"],600,120,4200],
 ["PW-SL-0002","উডেন স্লিপার এমজি","Wooden Sleeper MG","টা",["IMP","RLF"],300,60,3600],
 ["PW-PC-0001","পয়েন্টস এন্ড ক্রসিং ৭৫ পাঃ এ ১:১২","Points & Crossing 75 lb A 1:12","সেট",["IMP","PET","RLF"],4,1,685000],
 ["PW-TR-0001","টাং রেল ৭৫ পাঃ এ (R/H)","Tongue Rail 75 lb A (R/H)","টা",["IMP","RLF"],6,2,92000],
 ["PW-DS-0001","ডগ স্পাইকস এমজি","Dog Spikes MG","টা",["IMP","PET","RLF"],2500,500,38],
 ["PW-FS-0001","ফগ সিগন্যাল","Fog Signal","টা",["IMP","RLF"],200,50,120],
 ["PW-HF-0001","হাত ঝান্ডি লাল (১৮”x১৬”)","Hand Flag Red (18x16)","টা",["CON"],144,40,180],
 ["PW-HF-0002","হাত ঝান্ডি সবুজ (১৮”x১৬”)","Hand Flag Green (18x16)","টা",["CON"],144,40,180],
 ["PW-KO-0001","কেরোসিন তেল","Kerosene Oil","লিটার",["CON","RLF"],400,80,130],
 ["PW-WO-0001","ওয়াষ্ট অয়েল","Waste Oil","লিটার",["CON"],410,100,60],
 ["PW-BF-0001","ব্যানার ফ্ল্যাগ লাল (৬’x৩’)","Banner Flag Red (6x3)","টা",["CON"],144,30,650],
 ["PW-SB-0001","ষ্টোন ব্যালাষ্ট","Stone Ballast","ঘনফুট",["PET"],5000,1000,180]
];

/* ---------- Demo people (fictional) ---------- */
DEMO.people = {
 "SSAE-CML":{name:"মোঃ রফিকুল ইসলাম",en:"Md. Rafiqul Islam",phone:"০১৭১১-০০০১২১"},
 "SK-CML":{name:"শাহানা পারভীন",en:"Shahana Parvin",phone:"০১৮১৯-০০০৪৫৬"},
 "AEN-CML":{name:"প্রকৌ. তানভীর আহমেদ",en:"Engr. Tanvir Ahmed",phone:"০১৭১৫-০০০৭৮৯"},
 "SAEN-CML":{name:"প্রকৌ. মাহমুদা খাতুন",en:"Engr. Mahmuda Khatun",phone:"০১৭১৩-০০০৩৩২"},
 "DEN1-CTG":{name:"প্রকৌ. এ কে এম জাহিদ",en:"Engr. A K M Zahid",phone:"০১৭১১-০০০৯৯০"},
 "CE-E":{name:"প্রকৌ. নাসির উদ্দিন",en:"Engr. Nasir Uddin",phone:"০১৭১১-০০০৫৫৫"}
};
DEMO.gangs = [
 {no:"৭৪",km:"২৯৮/১ – ৩০১/৯",section:"লাকসাম – কুমিল্লা",mate:1,key:1,way:9},
 {no:"৭৫",km:"৩০১/৯ – ৩০৫/৪",section:"লাকসাম – কুমিল্লা",mate:1,key:1,way:9},
 {no:"৭৬",km:"৩০৫/৪ – ৩০৯/২",section:"কুমিল্লা – ময়নামতি",mate:1,key:1,way:10},
 {no:"৭৭",km:"৩০৯/২ – ৩১৩/১",section:"কুমিল্লা – ময়নামতি",mate:1,key:1,way:12}
];
