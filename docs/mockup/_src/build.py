import base64,pathlib,json,sys
B=pathlib.Path('/home/claude/build'); S=B/'src'
F=B/'node_modules/@fontsource/hind-siliguri/files'
def ff(w):
    out=''
    for sub,rng in [('bengali','U+0951-0952,U+0964-0965,U+0980-09FE,U+1CD0,U+1CD2,U+1CD5-1CD6,U+1CD8,U+1CE1,U+1CEA,U+1CED,U+1CF2,U+1CF5-1CF7,U+200C-200D,U+20B9,U+25CC,U+A8F1'),('latin','U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD')]:
        d=base64.b64encode((F/f'hind-siliguri-{sub}-{w}-normal.woff2').read_bytes()).decode()
        out+=f"@font-face{{font-family:'Hind Siliguri';font-style:normal;font-weight:{w};font-display:swap;src:url(data:font/woff2;base64,{d}) format('woff2');unicode-range:{rng}}}\n"
    return out
fonts=''.join(ff(w) for w in (400,500,600,700))
def page(title,css_extra,scripts,body=''):
    return f"""<!DOCTYPE html>
<html lang="bn"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<!-- P-Way MMS mockup. Theme source of truth for all agents: see docs/mockup/README.md -->
<style>{fonts}{(S/'styles.css').read_text()}{css_extra}</style></head>
<body>{body}<script>{scripts}</script></body></html>"""
geo='const GEO='+(B/'geo.json').read_text()+';'
js=geo+''.join((S/f).read_text() for f in ['data.js','ui.js','app1.js','app2.js','app3.js','app4.js','app5.js','app6.js'])
out=pathlib.Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
(out/'theme.html').write_text(page('P-Way MMS — UI mockup (Bangladesh Railway)','',js))
if (S/'mobile.js').exists():
    (out/'mobile.html').write_text(page('P-Way MMS — Mobile app mockup',(S/'mobile.css').read_text(),geo+''.join((S/f).read_text() for f in ['data.js','ui.js','mobile.js'])))
print('ok',(out/'theme.html').stat().st_size)
