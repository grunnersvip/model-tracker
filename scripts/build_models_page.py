#!/usr/bin/env python3
"""Build an easy-to-read HTML page from all providers' latest models snapshots.

Reads  ../snapshots/<pfx>models-latest.json   (<pfx> = "nous-" for nous, "" for openrouter)
Writes ../models.html  (one page, provider tabs, search box + :free filter)
Run after fetch_models.py (also wired into the daily cron wrappers).

Providers come from the PROVIDERS list below; adding one means an entry here
plus one in fetch_models.py — new snapshots get their own tab automatically.
"""
import json
import os
import sys

PROVIDERS = [
    {"key": "ollama", "prefix": "ollama-", "title": "Ollama"},
    {"key": "openrouter", "prefix": "openrouter-", "title": "OpenRouter"},
    {"key": "nousportal", "prefix": "nousportal-", "title": "Nous Portal"},
]

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .../models

# Distinct colors per modality pill (light background, dark text)
PILL_COLORS = {
    "text":  {"bg": "#dbeafe", "fg": "#1e40af"},   # blue
    "image": {"bg": "#dcfce7", "fg": "#166534"},   # green
    "video": {"bg": "#ffe4e6", "fg": "#9f1239"},   # rose
    "audio": {"bg": "#fef9c3", "fg": "#854d0e"},   # yellow
    "file":  {"bg": "#ede9fe", "fg": "#5b21b6"},   # violet
}

def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

def pill(m):
    if not m:
        return ""
    c = PILL_COLORS.get(m, {"bg": "#e5e7eb", "fg": "#374151"})
    return f'<span class="pill" style="background:{c["bg"]};color:{c["fg"]};">{esc(m)}</span>'

def per_1m(v):
    """Price string per token -> per 1M tokens, nicely formatted."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return "—"
    if x == 0:
        return "free"
    return f"${x * 1_000_000:,.2f}"

def fmt_ctx(n):
    if not n:
        return "—"
    if n >= 1_000_000:
        return f"{round(n / 1_000_000)}M"
    if n >= 1000:
        return f"{round(n / 1000)}k"
    return str(n)

def load_snapshot(pcfg):
    path = os.path.join(BASE, "snapshots", f"{pcfg['prefix']}models-latest.json")
    with open(path) as f:
        return json.load(f)

def table_rows(models):
    rows = []
    for m in sorted(models, key=lambda x: x.get("id", "").lower()):
        arch = m.get("architecture") or {}
        p = m.get("pricing") or {}
        ctx = m.get("context_length") or (m.get("top_provider") or {}).get("context_length")
        ins = "".join(pill(x) for x in (arch.get("input_modalities") or []))
        outs = "".join(pill(x) for x in (arch.get("output_modalities") or []))
        cache = p.get("input_cache_read") or p.get("input_cache_write") or ""
        free = "free" if m.get("id", "").endswith(":free") else ""
        rows.append(
            f'<tr data-free="{free}">'
            f'<td class="name"><span class="model-name">{esc(m.get("name") or m.get("id"))}</span>'
            f'<span class="model-id">{esc(m.get("id"))}</span></td>'
            f'<td class="num">{fmt_ctx(ctx)}</td>'
            f'<td class="num">{per_1m(p.get("prompt"))}</td>'
            f'<td class="num">{per_1m(p.get("completion"))}</td>'
            f'<td class="num">{per_1m(cache)}</td>'
            f'<td>{ins}</td>'
            f'<td>{outs}</td>'
            "</tr>"
        )
    return rows

def provider_section(pcfg, snap):
    models = snap["models"]
    gen = snap.get("generated_at", "?")
    nfree = sum(1 for m in models if m.get("id", "").endswith(":free"))
    rows = "\n".join(table_rows(models))
    return f"""
<section class="prov" data-prov="{pcfg['key']}" style="display:none;">
<h1>{esc(pcfg['title'])}</h1>
<div class="sub">Prices per 1M tokens · snapshot {esc(gen)} · {len(models)} models ({nfree} free)</div>
<table>
<thead><tr>
  <th data-k="0">Name</th>
  <th data-k="1" class="num">Context</th>
  <th data-k="2" class="num">In $/1M</th>
  <th data-k="3" class="num">Out $/1M</th>
  <th data-k="4" class="num">Cached $/1M</th>
  <th data-k="5">Input modalities</th>
  <th data-k="6">Output modalities</th>
</tr></thead>
<tbody>
{rows}
</tbody>
</table>
</section>"""

def main():
    sections, tabs, counts = [], [], []
    for pcfg in PROVIDERS:
        try:
            snap = load_snapshot(pcfg)
        except FileNotFoundError:
            print(f"warning: no snapshot for {pcfg['key']}, skipping its tab", file=sys.stderr)
            continue
        counts.append((pcfg["title"], len(snap["models"])))
        tabs.append(f'<button class="tab" data-prov="{pcfg["key"]}">{esc(pcfg["title"])} <span class="tabcount">{len(snap["models"])}</span></button>')
        sections.append(provider_section(pcfg, snap))
    if not sections:
        raise SystemExit("no snapshots found — run fetch_models.py first")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Model Trackers</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{ font: 14px/1.5 -apple-system, "Segoe UI", Roboto, sans-serif; margin: 0; padding: 24px; background: #f8fafc; color: #0f172a; }}
  .bar {{ display: flex; align-items: center; gap: 10px; margin-bottom: 16px; flex-wrap: wrap; }}
  .tab {{ padding: 7px 16px; border: 1px solid #cbd5e1; border-radius: 999px; background: #fff; color: #0f172a; font-size: 14px; cursor: pointer; }}
  .tab:hover {{ background: #e2e8f0; }}
  .tab.active {{ background: #0f172a; color: #fff; border-color: #0f172a; }}
  .tabcount {{ color: #94a3b8; font-size: 12px; }}
  .tab.active .tabcount {{ color: #cbd5e1; }}
  .search input {{ width: 280px; max-width: 100%; padding: 8px 12px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 14px; background: #fff; color: #0f172a; }}
  .freebtn {{ padding: 8px 14px; border: 1px solid #cbd5e1; border-radius: 999px; background: #fff; color: #0f172a; font-size: 13px; cursor: pointer; user-select: none; }}
  .freebtn.on {{ background: #166534; color: #fff; border-color: #166534; }}
  h1 {{ font-size: 20px; margin: 0 0 4px; }}
  .sub {{ color: #64748b; font-size: 13px; margin-bottom: 16px; }}
  table {{ border-collapse: collapse; width: 100%; max-width: 1200px; background: #fff; border-radius: 10px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
  th, td {{ padding: 8px 12px; text-align: left; border-bottom: 1px solid #e2e8f0; }}
  th {{ background: #f1f5f9; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; color: #475569; position: sticky; top: 0; white-space: nowrap; cursor: pointer; user-select: none; }}
  th:hover {{ background: #e2e8f0; }}
  tr:hover td {{ background: #f8fafc; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  .model-name {{ display: block; font-weight: 500; }}
  .model-id {{ display: block; font-size: 12px; color: #94a3b8; }}
  .pill {{ display: inline-block; padding: 1px 9px; margin: 1px 3px 1px 0; border-radius: 999px; font-size: 12px; font-weight: 500; }}
  .count {{ color: #64748b; font-size: 13px; }}
  @media (prefers-color-scheme: dark) {{
    body {{ background: #0f172a; color: #e2e8f0; }}
    .tab {{ background: #1e293b; border-color: #475569; color: #e2e8f0; }}
    .tab:hover {{ background: #334155; }}
    .tab.active {{ background: #e2e8f0; color: #0f172a; border-color: #e2e8f0; }}
    .tabcount {{ color: #64748b; }}
    .tab.active .tabcount {{ color: #475569; }}
    .search input {{ background: #1e293b; border-color: #475569; color: #e2e8f0; }}
    .freebtn {{ background: #1e293b; border-color: #475569; color: #e2e8f0; }}
    .freebtn.on {{ background: #22c55e; color: #052e16; border-color: #22c55e; }}
    table {{ background: #1e293b; box-shadow: none; }}
    th {{ background: #334155; color: #cbd5e1; }}
    th:hover {{ background: #475569; }}
    th, td {{ border-bottom-color: #334155; }}
    tr:hover td {{ background: #263449; }}
    .count {{ color: #94a3b8; }}
    .model-id {{ color: #64748b; }}
  }}
</style>
</head>
<body>
<div class="bar">
{''.join(tabs)}
<span class="search"><input id="q" type="search" placeholder="Filter models…" oninput="filter()"></span>
<button class="freebtn" id="freebtn" onclick="toggleFree()" title="Show only :free models">:free</button>
</div>
{''.join(sections)}
<div class="count" id="count"></div>
<script>
let curProv = '{PROVIDERS[0]["key"]}';
let freeOnly = false;
const sections = {{}};
for (const s of document.querySelectorAll('.prov')) sections[s.dataset.prov] = s;

function showProv(k) {{
  curProv = k;
  for (const [key, s] of Object.entries(sections)) s.style.display = key === k ? '' : 'none';
  for (const t of document.querySelectorAll('.tab')) t.classList.toggle('active', t.dataset.prov === k);
  filter();
}}

function filter() {{
  const q = document.getElementById('q').value.toLowerCase();
  const table = sections[curProv].querySelector('table');
  let n = 0, total = 0;
  for (const tr of table.querySelectorAll('tbody tr')) {{
    total++;
    const show = (!q || tr.textContent.toLowerCase().includes(q))
              && (!freeOnly || tr.dataset.free === 'free');
    tr.style.display = show ? '' : 'none';
    if (show) n++;
  }}
  document.getElementById('count').textContent = n + ' of ' + total + ' models shown';
}}

function toggleFree() {{
  freeOnly = !freeOnly;
  document.getElementById('freebtn').classList.toggle('on', freeOnly);
  filter();
}}

for (const t of document.querySelectorAll('.tab'))
  t.addEventListener('click', () => showProv(t.dataset.prov));

// column sorting (per table)
document.querySelectorAll('th').forEach(th => {{
  th.addEventListener('click', () => {{
    const table = th.closest('table');
    const k = +th.dataset.k, tbody = table.querySelector('tbody');
    const asc = th.dataset.asc !== '1';
    table.querySelectorAll('th').forEach(t => t.dataset.asc = '');
    th.dataset.asc = asc ? '1' : '0';
    [...tbody.querySelectorAll('tr')].sort((a, b) => {{
      let x = a.children[k].textContent.trim(), y = b.children[k].textContent.trim();
      const nx = parseFloat(x.replace(/[^0-9.]/g, '')), ny = parseFloat(y.replace(/[^0-9.]/g, ''));
      const numCols = [1,2,3,4];
      let c;
      if (numCols.includes(k) && !isNaN(nx) && !isNaN(ny)) c = nx - ny;
      else if (x === 'free' || x === '—') c = 1;
      else if (y === 'free' || y === '—') c = -1;
      else c = x.localeCompare(y);
      if (x === 'free' && numCols.includes(k)) c = -1;
      if (y === 'free' && numCols.includes(k)) c = 1;
      return asc ? c : -c;
    }}).forEach(tr => tbody.appendChild(tr));
  }});
}});

showProv(curProv);
</script>
</body>
</html>
"""
    out_path = os.path.join(BASE, "models.html")
    with open(out_path, "w") as f:
        f.write(html)
    summary = ", ".join(f"{t}: {c}" for t, c in counts)
    print(f"wrote {out_path} ({summary})")

if __name__ == "__main__":
    main()
