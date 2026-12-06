"""Dependency-free, offline, self-contained HTML reports."""
import html
import json

from .sizing import GIB

STYLE = """
:root{--ink:#152629;--paper:#f4f5ed;--line:#d5dbcf;--muted:#52615b;--green:#dcff78}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,-apple-system,sans-serif}
main{max-width:1100px;margin:auto;padding:36px 28px 60px}nav{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--line);padding-bottom:22px}
.brand{font-size:22px;font-weight:800;letter-spacing:-1px}.tag{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
h1{font-size:clamp(36px,6vw,66px);letter-spacing:-.055em;line-height:1.05;margin:14px 0}h2{font-size:22px;letter-spacing:-.025em}
.hero{padding:44px 0 30px}.hero p{max-width:680px;color:var(--muted);font-size:18px}.stamp{border:1px solid var(--line);padding:5px 12px;border-radius:30px;font-size:12px}
.meta{display:flex;gap:20px;flex-wrap:wrap;font-size:13px;color:var(--muted)}.metrics{display:grid;grid-template-columns:repeat(3,1fr);border:1px solid var(--line);border-radius:16px;overflow:hidden;background:white}
.metric{padding:24px;border-right:1px solid var(--line)}.metric:last-child{border:0}.metric b{display:block;font-size:30px;letter-spacing:-.04em}.metric span{color:var(--muted);font-size:13px}
.scenario{display:flex;justify-content:space-between;gap:24px;align-items:center;padding:30px 0 12px}.control{display:flex;align-items:center;gap:12px}input[type=number]{width:85px;padding:10px;border:1px solid var(--line);border-radius:8px;background:white;color:var(--ink);font:inherit}
input[type=range]{accent-color:var(--ink);width:150px}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:20px 0}
.card{border:1px solid var(--line);border-radius:16px;padding:26px;background:white}.card.preferred{background:var(--ink);color:white;border-color:var(--ink)}.card.preferred .eyebrow{color:var(--green)}
.eyebrow{font-size:11px;letter-spacing:.1em;text-transform:uppercase}.size{font-size:35px;line-height:1.2;letter-spacing:-.05em;font-weight:700;margin:24px 0 6px}.card p{font-size:13px;opacity:.8;min-height:42px}
.charts{display:grid;grid-template-columns:1fr 1fr;gap:22px}.panel{background:white;border:1px solid var(--line);border-radius:16px;padding:24px}
svg{width:100%;height:140px;overflow:visible}svg polyline{fill:none;stroke:var(--ink);stroke-width:2.5;vector-effect:non-scaling-stroke}.axis{display:flex;justify-content:space-between;color:var(--muted);font-size:12px}
.note{font-size:13px;color:var(--muted)}ul{padding-left:20px}.warning{background:#fff3d6;border:1px solid #e6d6ac;border-radius:14px;padding:18px 24px;margin:24px 0}.warning h2{font-size:17px;margin:0}.warning ul{font-size:13px;margin-bottom:0}
details{border-top:1px solid var(--line);padding:20px 0}summary{cursor:pointer;font-weight:650}button{border:0;border-radius:30px;background:var(--ink);color:white;padding:12px 20px;font:inherit;cursor:pointer}
button:focus-visible,input:focus-visible,summary:focus-visible{outline:3px solid #699500;outline-offset:3px}
footer{border-top:1px solid var(--line);margin-top:36px;padding-top:20px;display:flex;justify-content:space-between;gap:20px;font-size:12px;color:var(--muted)}a{color:inherit}
@media(max-width:700px){main{padding:24px 18px}.metrics,.cards,.charts{grid-template-columns:1fr}.metric{border-right:0;border-bottom:1px solid var(--line)}.scenario{align-items:flex-start;flex-direction:column}.control{flex-wrap:wrap}.card p{min-height:0}footer{flex-direction:column}.tag{font-size:10px}}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}
"""

SCRIPT = """
const receipt=JSON.parse(document.getElementById('receipt').textContent);
const observed=receipt.workload.observed_concurrency;
const target=document.getElementById('target'),slider=document.getElementById('slider');
function ramTier(n){return n<=1?Math.max(.25,Math.ceil(n*4)/4):2**Math.ceil(Math.log2(n));}
function update(){
 const n=Number(target.value); if(!Number.isInteger(n)||n<1||n>100000){target.setCustomValidity('Use a whole number from 1 to 100000.');return;}
 target.setCustomValidity('');slider.value=Math.min(128,n);
 const r=n/observed,m=receipt.metrics,ram=m.peak_rss_bytes/1073741824*r,cpu=m.p95_cpu_cores*r,peak=((m.cpu_intervals>=20?(m.p99_cpu_cores??m.p95_cpu_cores):m.p95_cpu_cores))*r;
 const levels=[[cpu/.9,ram*1.1+.25],[cpu/.65,ram*1.35+.25],[Math.max(cpu,peak)/.5,ram*1.75+.25]];
 ['minimum','comfortable','burst'].forEach((key,i)=>{
  const spec={vcpu:Math.max(1,Math.ceil(levels[i][0])),memory_gib:ramTier(levels[i][1])};
  receipt.recommendations[key]=spec;
  document.getElementById(key+'-cpu').textContent=spec.vcpu+' vCPU';
  document.getElementById(key+'-ram').textContent=spec.memory_gib+' GiB RAM';
 });
 receipt.workload.target_concurrency=n;
 const warning='Concurrency is a linear what-if estimate, not a measured load test.';
 receipt.warnings=receipt.warnings.filter(x=>x!==warning);
 if(n!==observed) receipt.warnings.push(warning);
 document.getElementById('scenario-note').textContent=n===observed?'Suggestions for the captured load. Validate on the proposed machine.':'Linear what-if: '+n+' jobs vs '+observed+' observed. This is not a load test.';
}
target.addEventListener('input',update);slider.addEventListener('input',()=>{target.value=slider.value;update();});
document.getElementById('download').addEventListener('click',()=>{
 if(!target.reportValidity())return;
 const url=URL.createObjectURL(new Blob([JSON.stringify(receipt,null,2)],{type:'application/json'}));
 const a=document.createElement('a');a.href=url;a.download='runvelope-scenario.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
update();
"""


def chart(samples, key, title, unit, scale=1):
    points = [(s["seconds"], s[key] / scale) for s in samples if s[key] is not None]
    max_t = max((t for t, _ in points), default=1) or 1
    max_y = max((v for _, v in points), default=1) or 1
    coords = " ".join(f"{t / max_t * 600:.2f},{125 - v / max_y * 115:.2f}" for t, v in points)
    return f'<section class="panel"><h2>{title}</h2><svg viewBox="0 0 600 140" role="img" aria-label="{title} over the measured capture; peak {max_y:.2f} {unit}"><line x1="0" y1="125" x2="600" y2="125" stroke="#d5dbcf"/><polyline points="{coords}"/></svg><div class="axis"><span>0s</span><span>Peak {max_y:.2f} {unit}</span><span>{max_t:.1f}s</span></div></section>'


def render(receipt):
    e = lambda value: html.escape(str(value), quote=True)
    metrics = receipt["metrics"]
    cards = []
    descriptions = {
        "minimum": ("Minimum candidate", "A lean candidate to validate under your actual load."),
        "comfortable": ("Comfortable", "A starting point with breathing room for normal variation."),
        "burst": ("Burst headroom", "More room for the peaks seen in this capture."),
    }
    for key, (title, description) in descriptions.items():
        size = receipt["recommendations"][key]
        preferred = " preferred" if key == "comfortable" else ""
        cards.append(f'<article class="card{preferred}"><div class="eyebrow">{title}</div><div class="size" id="{key}-cpu">{e(size["vcpu"])} vCPU</div><div id="{key}-ram">{e(size["memory_gib"])} GiB RAM</div><p>{description}</p></article>')
    warnings = ""
    if receipt["warnings"]:
        items = "".join("<li>" + e(warning) + "</li>" for warning in receipt["warnings"])
        warnings = f'<aside class="warning"><h2>Read before choosing a machine</h2><ul>{items}</ul></aside>'
    # Escape HTML delimiters in JSON embedded in a script element, including user labels.
    data = json.dumps(receipt, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    target = receipt["workload"]["target_concurrency"]
    charts = chart(receipt["samples"], "rss_bytes", "Memory footprint", "GiB", GIB) + chart(receipt["samples"], "cpu_cores", "CPU demand", "cores")
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(receipt["label"])} — Runvelope machine receipt</title><meta name="description" content="Local CPU and RAM measurements, machine-sizing suggestions, and a concurrency scenario.">
<style>{STYLE}</style></head><body><main>
<nav><div class="brand">runvelope<span style="color:#719925">.</span></div><span class="tag">Machine receipt / by Clickdz.ai</span></nav>
<header class="hero"><span class="stamp">MEASURE FIRST. SIZE SECOND.</span><h1>Know what it<br>takes to run.</h1><p>{e(receipt["label"])}</p>
<div class="meta"><span>{e(receipt["duration_seconds"])} seconds captured</span><span>{e(receipt["host"]["os"])} / {e(receipt["host"]["architecture"])}</span><span>Status: {e(receipt["status"])}</span></div></header>
<section class="metrics" aria-label="Observed resource use"><div class="metric"><b>{metrics["peak_rss_bytes"]/GIB:.2f} GiB</b><span>Peak observed RAM</span></div><div class="metric"><b>{metrics["p95_cpu_cores"]:.2f} cores</b><span>95th percentile CPU demand</span></div><div class="metric"><b>{metrics["peak_processes"]}</b><span>Peak observed processes</span></div></section>
<section class="scenario"><div><h2>Find your starting size</h2><div class="note">Observed load: {e(receipt["workload"]["observed_concurrency"])} concurrent jobs.</div></div><div class="control"><label for="target">Target jobs</label><input id="target" type="number" min="1" max="100000" step="1" value="{e(target)}"><input id="slider" type="range" aria-label="Target concurrent jobs" min="1" max="128" value="{min(128,target)}"></div></section>
<div class="note" id="scenario-note">Estimates for the captured load.</div><section class="cards" aria-live="polite">{"".join(cards)}</section>
<p class="note">The target control assumes independent jobs scale linearly. A shared server, batching, caching, or remote API limits can behave differently. These are estimates, not proven minimum or maximum specifications.</p>
{warnings}<div class="charts">{charts}</div>
<details><summary>How were these sizes calculated?</summary><p class="note">CPU: p95 / 90% for minimum, p95 / 65% for comfortable, p99 / 50% for burst after 20 CPU intervals (otherwise provisional p95 / 50%). RAM: peak × 1.10 / 1.35 / 1.75 respectively, plus 0.25 GiB OS allowance. CPU rounds up to whole cores; RAM rounds up to allocation tiers. At a different target load, both measured CPU and RAM scale by target / observed concurrency.</p></details>
<details><summary>What was not measured?</summary><p class="note">{e(", ".join(receipt["not_measured"]))}. Short-lived processes and bursts can fall between samples. RSS may double-count shared pages. CPU performance differs across machines. The test host has {e(receipt["host"]["usable_cpu_cores"])} available CPU cores and {receipt["host"]["memory_bytes"]/GIB:.1f} GiB RAM.</p></details>
<button type="button" id="download">Download this scenario ↓</button><noscript><p>The saved suggestions and charts work without JavaScript. Enable it to adjust target jobs and export a scenario.</p></noscript>
<footer><span>Runvelope / experimental v{e(receipt["tool_version"])}</span><span>Created {e(receipt["created_at"])}</span><a href="https://clickdz.ai" rel="noreferrer">By Clickdz.ai</a></footer>
</main><script id="receipt" type="application/json">{data}</script><script>{SCRIPT}</script></body></html>'''
