#!/usr/bin/env python3
"""
Build a single static index.html from the Chile blackout tutorial command reference markdown.

No local toolchain is required to *publish* the result: GitHub Pages serves the
generated index.html as-is (a .nojekyll file disables Jekyll processing). This
script only needs to be re-run if you edit the markdown.

    python build.py
"""
import html
import re
from pathlib import Path

import markdown

HERE = Path(__file__).parent
SRC = HERE / "Chile_Blackout_Tutorial_Command_Reference.md"
OUT = HERE / "index.html"

# ---- presentation-only normalisation -------------------------------------
# Strip stray 3-space indentation that would otherwise be copied as leading
# whitespace inside command blocks. Idempotent: a no-op on already-clean text.
def normalize(text: str) -> str:
    fixed = []
    for line in text.split("\n"):
        if line[:3] == "   " and (len(line) < 4 or line[3] != " "):
            line = line[3:]
        fixed.append(line)
    return "\n".join(fixed)


def main() -> None:
    raw = normalize(SRC.read_text(encoding="utf-8"))

    md = markdown.Markdown(
        extensions=["extra", "toc", "sane_lists", "smarty"],
        extension_configs={
            "toc": {"permalink": False},
            # keep em-dashes/quotes already present in the source; smarty only
            # tidies straight ASCII quotes that the author didn't use.
            "smarty": {"smart_dashes": False, "smart_quotes": False, "smart_angled_quotes": False},
        },
    )
    body = md.convert(raw)
    body = body.replace('<blockquote>\n<p><strong>You should see', '<blockquote class="see">\n<p><strong>You should see')

    # Collect headings (h1/h2/h3, in document order) for the sidebar.
    heads = re.findall(r'<h([123]) id="([^"]+)">(.*?)</h\1>', body, flags=re.S)

    def plain(s: str) -> str:
        return re.sub(r"<[^>]+>", "", s).strip()

    # The first h1 is the page title -> shown in the header, removed from body.
    page_title = plain(heads[0][2]) if heads else "Rebuild the Chilean Blackout with Free Tools"
    body = re.sub(r'<h1 id="[^"]+">.*?</h1>', "", body, count=1, flags=re.S)

    nav_items = "".join(
        f'<li class="lvl-{lvl}"><a href="#{hid}">{plain(txt)}</a></li>'
        for lvl, hid, txt in heads[1:]
    )

    out = TEMPLATE.format(
        title=html.escape(page_title),
        nav=nav_items,
        body=body,
    )
    OUT.write_text(out, encoding="utf-8", newline="\n")
    print(f"wrote {OUT}  ({len(out):,} bytes, {len(heads)} headings, "
          f"{body.count('<pre>')} code blocks)")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>{title} - Ni8towl</title>
<meta name="description" content="Companion command reference for the Ni8towl follow along video: rebuild the Chilean blackout of 25 February 2025 with RelaySimTest, PowSyBl and Dynawo. Every command, copy and paste ready.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{{
  --bg:#F6F7F9; --panel:#FFFFFF; --panel-2:#EEF1F5; --text:#27303F;
  --heading:#0B1220; --accent:#0E7490; --accent-dim:#0e7d92; --muted:#5B6578;
  --border:#D9DEE7; --warn:#B45309; --warn-bg:#FFF7E6;
  --hdr:#0A0E1A; --hdr-text:#FFFFFF; --hdr-accent:#06B6D4; --hdr-muted:#9AA4BD;
  --mono:ui-monospace,"Cascadia Code","JetBrains Mono","Fira Code",Consolas,"SFMono-Regular",Menlo,monospace;
  --sans:"Inter",system-ui,-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
}}
*{{box-sizing:border-box}}
html{{scroll-behavior:smooth}}
body{{
  margin:0;background:var(--bg);color:var(--text);
  font-family:var(--sans);font-size:16px;line-height:1.7;
  -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility;
}}
a{{color:var(--accent);text-decoration:none}}
a:hover{{text-decoration:underline}}

/* ---- header ---- */
.site-header{{
  position:sticky;top:0;z-index:50;background:rgba(10,14,26,.96);
  backdrop-filter:saturate(140%) blur(8px);
  border-bottom:1px solid var(--border);
}}
.header-inner{{max-width:1200px;margin:0 auto;padding:14px 24px;
  display:flex;align-items:center;gap:20px;flex-wrap:wrap}}
.brand{{display:flex;flex-direction:column;line-height:1.15}}
.brand .name{{font-weight:700;color:var(--hdr-text);font-size:18px;letter-spacing:.2px}}
.brand .name b{{color:var(--hdr-accent)}}
.brand .tag{{font-size:12px;color:var(--hdr-muted)}}
.header-titles{{flex:1;min-width:220px}}
.header-titles h1{{font-size:16px;margin:0;color:var(--hdr-text);font-weight:600;line-height:1.3}}
.header-titles .subtitle{{font-size:13px;color:var(--hdr-muted);margin-top:2px}}
.yt-link{{
  display:inline-flex;align-items:center;gap:8px;white-space:nowrap;
  background:var(--hdr-accent);color:#04222a;font-weight:600;font-size:13px;
  padding:9px 14px;border-radius:8px;border:1px solid transparent;
}}
.yt-link:hover{{background:#22c9e6;text-decoration:none}}
.yt-link svg{{width:16px;height:16px;fill:currentColor}}

/* ---- layout ---- */
.layout{{max-width:1200px;margin:0 auto;display:grid;
  grid-template-columns:280px minmax(0,1fr);gap:40px;padding:0 24px}}
.sidebar{{position:sticky;top:74px;align-self:start;height:calc(100vh - 74px);
  overflow-y:auto;padding:24px 8px 40px 0}}
.sidebar .toc-title{{font-size:12px;text-transform:uppercase;letter-spacing:1.5px;
  color:var(--muted);font-weight:600;margin:0 0 10px 4px}}
.sidebar nav ul{{list-style:none;margin:0;padding:0}}
.sidebar nav li a{{display:block;padding:5px 10px;border-radius:6px;
  color:var(--text);font-size:13.5px;border-left:2px solid transparent;
  overflow:hidden;text-overflow:ellipsis}}
.sidebar nav li a:hover{{background:var(--panel);text-decoration:none;color:var(--heading)}}
.sidebar nav li.lvl-1 a{{font-weight:600;color:var(--heading);margin-top:10px}}
.sidebar nav li.lvl-2 a{{padding-left:18px}}
.sidebar nav li.lvl-3 a{{padding-left:28px;color:var(--text)}}
.sidebar nav li a.active{{border-left-color:var(--accent);background:var(--panel);color:var(--accent)}}

.content{{padding:28px 0 60px;min-width:0}}
.content h1,.content h2,.content h3{{color:var(--heading);line-height:1.25;scroll-margin-top:84px}}
.content h1{{font-size:30px;margin:48px 0 8px;padding-bottom:10px;border-bottom:1px solid var(--border)}}
.content h2{{font-size:23px;margin:40px 0 8px}}
.content h3{{font-size:18.5px;margin:34px 0 6px;color:var(--accent)}}
.content p{{margin:14px 0}}
.content strong{{color:var(--heading);font-weight:650}}
.content em{{color:var(--text)}}
.content hr{{border:0;border-top:1px solid var(--border);margin:38px 0}}
.content ul,.content ol{{padding-left:22px}}
.content li{{margin:6px 0}}
.content li::marker{{color:var(--accent)}}

/* ---- inline + block code ---- */
code{{font-family:var(--mono);font-size:.86em}}
:not(pre)>code{{background:#E8ECF2;color:#0B3B4A;padding:.12em .4em;
  border-radius:4px;border:1px solid var(--border)}}
pre{{position:relative;background:#0B1020;border:1px solid #0B1020;
  border-radius:10px;margin:22px 0 18px;padding:46px 18px 16px 18px;overflow:auto;
  box-shadow:0 4px 14px rgba(11,16,32,.25)}}
pre code{{font-size:15.5px;line-height:1.6;color:#F1F5F9;background:none;
  border:0;padding:0;display:block;white-space:pre}}
pre.lang-bash code::before,pre.lang-powershell code::before{{content:"$ ";color:#4ADE80;font-weight:700}}
pre.lang-powershell code::before{{content:"> ";color:#60A5FA}}
pre .lang-chip{{position:absolute;top:9px;left:14px;
  font-family:var(--sans);font-size:11.5px;font-weight:700;letter-spacing:.3px;
  color:#E2E8F0;background:#1E293B;
  padding:1px 8px;border:1px solid #334155;border-radius:20px}}
pre.lang-powershell{{border-left:5px solid #3B82F6}}
pre.lang-bash{{border-left:5px solid #22C55E}}
pre.lang-python{{border-left:5px solid #F59E0B}}

/* ---- copy button ---- */
.copy-btn{{position:absolute;top:7px;right:8px;display:inline-flex;align-items:center;
  gap:6px;font-family:var(--sans);font-size:12px;font-weight:600;cursor:pointer;
  color:#67E8F9;background:#1E293B;border:1px solid #334155;
  border-radius:7px;padding:5px 10px;opacity:.85;transition:opacity .12s,background .12s,color .12s}}
pre:hover .copy-btn,.copy-btn:focus-visible{{opacity:1}}
.copy-btn:hover{{background:#273449;color:#A5F3FC}}
.copy-btn:focus-visible{{outline:2px solid var(--accent);outline-offset:2px}}
.copy-btn svg{{width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:2;
  stroke-linecap:round;stroke-linejoin:round}}
.copy-btn.copied{{color:#22e69a;border-color:#1d5b43;background:#10241c}}

/* ---- tables ---- */
.content table{{border-collapse:collapse;width:100%;margin:18px 0;font-size:14px;
  display:block;overflow-x:auto}}
.content th,.content td{{border:1px solid var(--border);padding:9px 12px;
  text-align:left;vertical-align:top}}
.content thead th{{background:#E3E8EF;color:var(--heading);font-weight:650}}
.content tbody tr:nth-child(even){{background:#F1F4F8}}
.content tbody tr:nth-child(odd){{background:#FFFFFF}}
.content td code{{white-space:nowrap}}

/* ---- blockquote callouts ---- */
.stagemap{{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:18px 0 22px}}
.stagemap span{{background:var(--panel);border:1px solid var(--border);border-left:4px solid var(--accent);border-radius:8px;padding:6px 12px;font-size:13.5px;font-weight:600;color:var(--heading)}}
.stagemap span.end{{border-left-color:#E4572E}}
.stagemap i{{color:var(--accent);font-style:normal;font-weight:700}}
.content img{{max-width:100%;height:auto;border-radius:10px;border:1px solid var(--border);margin:10px 0;background:#fff}}
blockquote.see{{background:#ECFDF3!important;border-left-color:#16A34A!important}}
blockquote.see strong:first-child{{color:#166534}}
.content blockquote{{margin:18px 0;padding:12px 18px;background:#EAF6F9;
  border:1px solid var(--border);border-left:4px solid var(--accent);
  border-radius:8px;color:var(--text)}}
.content blockquote p{{margin:8px 0}}
.content blockquote p:first-child{{margin-top:0}}
.content blockquote p:last-child{{margin-bottom:0}}
.content blockquote.warn{{border-left-color:var(--warn);background:var(--warn-bg)}}
.content blockquote.warn strong{{color:#92400E}}

/* ---- footer ---- */
.site-footer{{border-top:1px solid var(--border);margin-top:30px}}
.footer-inner{{max-width:1200px;margin:0 auto;padding:26px 24px;
  display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;
  font-size:13.5px;color:var(--muted)}}
.footer-inner a{{color:var(--accent)}}

/* ---- responsive ---- */
@media (max-width:900px){{
  .layout{{grid-template-columns:1fr;gap:0}}
  .sidebar{{position:static;height:auto;overflow:visible;padding:18px 0;
    border-bottom:1px solid var(--border)}}
  .sidebar nav{{max-height:42vh;overflow-y:auto}}
  .header-titles h1{{font-size:15px}}
}}
</style>
</head>
<body>
<header class="site-header">
  <div class="header-inner">
    <div class="brand">
      <span class="name">Ni<b>8</b>towl</span>
      <span class="tag">Engineering the modern grid</span>
    </div>
    <div class="header-titles">
      <h1>{title}</h1>
      <div class="subtitle">Companion command reference for the Ni8towl video</div>
    </div>
    <a class="yt-link" href="https://www.youtube.com/@ni8towl" id="yt-link" target="_blank" rel="noopener">
      <svg viewBox="0 0 24 24"><path d="M23 12c0-3-.3-4.6-.5-5.4a2.8 2.8 0 0 0-2-2C18.7 4 12 4 12 4s-6.7 0-8.5.6a2.8 2.8 0 0 0-2 2C1.3 7.4 1 9 1 12s.3 4.6.5 5.4a2.8 2.8 0 0 0 2 2C5.3 20 12 20 12 20s6.7 0 8.5-.6a2.8 2.8 0 0 0 2-2c.2-.8.5-2.4.5-5.4z"/><path d="M10 15.5l5-3.5-5-3.5z" fill="#04222a" stroke="none"/></svg>
      Watch the video
    </a>
  </div>
</header>

<div class="layout">
  <aside class="sidebar">
    <p class="toc-title">On this page</p>
    <nav aria-label="Table of contents"><ul>{nav}</ul></nav>
  </aside>
  <main class="content">
{body}
  </main>
</div>

<footer class="site-footer">
  <div class="footer-inner">
    <span>Every command shown in the video. Notebook and helper: MIT licence.</span>
    <!-- TODO: replace # with your channel URL if different -->
    <a href="https://www.youtube.com/@ni8towl" target="_blank" rel="noopener">Ni8towl on YouTube &rarr;</a>
  </div>
</footer>

<script>
(function(){{
  var COPY_SVG='<svg viewBox="0 0 24 24"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h8"/></svg>';
  var CHECK_SVG='<svg viewBox="0 0 24 24"><path d="M20 6L9 17l-5-5"/></svg>';
  var LANG={{powershell:'Type in PowerShell (as administrator)',bash:'Type in the Ubuntu window',python:'Line in the helper file',text:'output'}};

  document.querySelectorAll('main pre').forEach(function(pre){{
    var code=pre.querySelector('code');
    if(!code) return;

    // language chip + accent
    var cls=(code.className||'').match(/language-([\w-]+)/);
    var lang=cls?cls[1]:'';
    if(lang){{
      pre.classList.add('lang-'+lang);
      var chip=document.createElement('span');
      chip.className='lang-chip';
      chip.textContent=LANG[lang]||lang;
      pre.appendChild(chip);
    }}

    // copy button (real <button>: Tab to focus, Enter/Space to activate)
    var btn=document.createElement('button');
    btn.type='button';
    btn.className='copy-btn';
    btn.setAttribute('aria-label','Copy command to clipboard');
    btn.innerHTML=COPY_SVG+'<span class="copy-label">Copy</span>';

    btn.addEventListener('click',function(){{
      var text=code.textContent.replace(/\n+$/,'');
      var done=function(){{
        btn.classList.add('copied');
        btn.setAttribute('aria-label','Copied to clipboard');
        btn.innerHTML=CHECK_SVG+'<span class="copy-label">Copied!</span>';
        setTimeout(function(){{
          btn.classList.remove('copied');
          btn.setAttribute('aria-label','Copy command to clipboard');
          btn.innerHTML=COPY_SVG+'<span class="copy-label">Copy</span>';
        }},1600);
      }};
      if(navigator.clipboard&&navigator.clipboard.writeText){{
        navigator.clipboard.writeText(text).then(done).catch(function(){{fallback(text,done);}});
      }} else {{ fallback(text,done); }}
    }});
    pre.appendChild(btn);
  }});

  function fallback(text,done){{
    var ta=document.createElement('textarea');
    ta.value=text;ta.style.position='fixed';ta.style.opacity='0';
    document.body.appendChild(ta);ta.focus();ta.select();
    try{{document.execCommand('copy');done();}}catch(e){{}}
    document.body.removeChild(ta);
  }}

  // mark warning callouts
  document.querySelectorAll('main blockquote').forEach(function(bq){{
    if(bq.textContent.indexOf('⚠')>-1) bq.classList.add('warn');
  }});

  // highlight the current section in the sidebar
  var links={{}};
  document.querySelectorAll('.sidebar nav a').forEach(function(a){{
    links[a.getAttribute('href').slice(1)]=a;
  }});
  var obs=new IntersectionObserver(function(entries){{
    entries.forEach(function(e){{
      if(e.isIntersecting){{
        Object.values(links).forEach(function(a){{a.classList.remove('active');}});
        var a=links[e.target.id];
        if(a){{a.classList.add('active');
          if(window.matchMedia('(min-width:901px)').matches) a.scrollIntoView({{block:'nearest'}});}}
      }}
    }});
  }},{{rootMargin:'-80px 0px -70% 0px'}});
  document.querySelectorAll('main h1[id],main h2[id],main h3[id]').forEach(function(h){{obs.observe(h);}});
}})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
