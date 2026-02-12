"""HTML reporter — premium self-contained HTML report.

Produces a single HTML file with SVG charts (donut, horizontal bar),
dark/light theme toggle, animated counters, search & sort, keyboard
shortcuts, and full call logs. Zero external dependencies — everything is inline.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from jinja2 import Environment, select_autoescape

from mcpsentinel.reporting.base import BaseReporter

if TYPE_CHECKING:
    from pathlib import Path

    from mcpsentinel.models.report import TestReport

logger = logging.getLogger(__name__)

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MCPSentinel Report</title>
<style>
/* ── Theme Variables ─────────────────────────────────────────── */
:root,[data-theme="dark"]{
  --pass:#4ade80; --pass-g:rgba(74,222,128,.15);
  --fail:#f87171; --fail-g:rgba(248,113,113,.15);
  --err:#fbbf24; --err-g:rgba(251,191,36,.15);
  --bg0:#0a0a0a; --bg1:#141414; --bg2:#1c1c1c;
  --card:#141414; --cb:rgba(255,255,255,.06);
  --tx:#f5f5f5; --tx2:#a3a3a3; --mu:#737373;
  --ac:#60a5fa; --ac2:#3b82f6;
  --r:10px; --rs:8px;
  --f:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
  --m:'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace;
  --hl:rgba(96,165,250,.15);
}
[data-theme="light"]{
  --pass:#16a34a; --pass-g:rgba(22,163,74,.1);
  --fail:#dc2626; --fail-g:rgba(220,38,38,.1);
  --err:#d97706; --err-g:rgba(217,119,6,.1);
  --bg0:#f8f8f8; --bg1:#ffffff; --bg2:#f0f0f0;
  --card:#ffffff; --cb:rgba(0,0,0,.08);
  --tx:#1a1a1a; --tx2:#525252; --mu:#a3a3a3;
  --ac:#2563eb; --ac2:#1d4ed8;
  --hl:rgba(37,99,235,.1);
}

*,*::before,*::after{margin:0;padding:0;box-sizing:border-box}
html{scroll-behavior:smooth}
body{font-family:var(--f);background:var(--bg0);color:var(--tx);line-height:1.6;min-height:100vh;transition:background .2s,color .2s}
.c{max-width:1200px;margin:0 auto;padding:2rem 1.5rem 3rem}

/* ── Sticky Nav ──────────────────────────────────────────────── */
.snav{position:fixed;top:0;left:0;right:0;z-index:100;background:var(--bg1);border-bottom:1px solid var(--cb);transform:translateY(-100%);transition:transform .25s ease;display:flex;align-items:center;padding:.5rem 1.5rem;gap:1rem;backdrop-filter:blur(8px)}
.snav.vis{transform:translateY(0)}
.snav-logo{font-weight:700;font-size:.85rem;color:var(--ac);white-space:nowrap}
.snav-rate{font-weight:700;font-size:.85rem;margin-left:auto;white-space:nowrap}
.spb{position:fixed;top:0;left:0;height:3px;background:var(--ac2);z-index:101;transition:width .1s linear;width:0}

/* ── Theme Toggle ────────────────────────────────────────────── */
.tt{background:var(--bg2);border:1px solid var(--cb);border-radius:6px;width:32px;height:32px;cursor:pointer;display:flex;align-items:center;justify-content:center;color:var(--mu);transition:all .15s;flex-shrink:0}
.tt:hover{color:var(--tx);border-color:var(--ac)}
.tt svg{width:16px;height:16px}

/* Header */
.hdr{margin-bottom:2rem}
.hdr-top{display:flex;align-items:center;gap:.75rem;margin-bottom:.4rem;flex-wrap:wrap}
.logo{display:inline-flex;align-items:center;gap:.5rem;font-size:1.4rem;font-weight:700;letter-spacing:-.01em;color:var(--tx)}
.logo svg{width:22px;height:22px;color:var(--ac)}
.bdg{font-size:.68rem;font-weight:600;padding:.2rem .6rem;border-radius:4px;text-transform:uppercase;letter-spacing:.05em}
.bdg-p{background:var(--pass-g);color:var(--pass)}
.bdg-f{background:var(--fail-g);color:var(--fail)}
.meta{display:flex;gap:1.5rem;flex-wrap:wrap;color:var(--mu);font-size:.82rem}
.mi{display:flex;align-items:center;gap:.35rem}
.mi svg{width:13px;height:13px;opacity:.5}

/* Hero */
.hero{display:grid;grid-template-columns:220px 1fr;gap:2rem;background:var(--card);border:1px solid var(--cb);border-radius:var(--r);padding:1.75rem;margin-bottom:1.5rem}
@media(max-width:768px){.hero{grid-template-columns:1fr}}
.donut-c{display:flex;flex-direction:column;align-items:center;justify-content:center}
.donut-l{font-size:.8rem;color:var(--mu);margin-top:.6rem}
.hero-g{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:.75rem;align-content:center}
.st{background:var(--bg2);border:1px solid var(--cb);border-radius:var(--rs);padding:.9rem 1rem}
.st-l{font-size:.65rem;color:var(--mu);text-transform:uppercase;letter-spacing:.08em;margin-bottom:.2rem}
.st-v{font-size:1.5rem;font-weight:700}
.st-v.p{color:var(--pass)}.st-v.f{color:var(--fail)}.st-v.e{color:var(--err)}

/* Section */
.sec{margin-bottom:1.5rem}
.sh{display:flex;align-items:center;gap:.5rem;font-size:1rem;font-weight:600;margin-bottom:.75rem;padding-bottom:.5rem;border-bottom:1px solid var(--cb);color:var(--tx)}
.sh svg{width:18px;height:18px;color:var(--mu)}

/* Mode */
.mg{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:.75rem}
.mc{background:var(--card);border:1px solid var(--cb);border-radius:var(--rs);padding:1.25rem;position:relative;overflow:hidden}
.mc::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:var(--ac2)}
.mn{font-weight:600;font-size:.95rem;text-transform:capitalize;margin-bottom:.6rem}
.mb{height:6px;border-radius:99px;background:rgba(255,255,255,.05);overflow:hidden;margin-bottom:.6rem}
[data-theme="light"] .mb{background:rgba(0,0,0,.06)}
.mb-f{height:100%;border-radius:99px;transition:width .8s ease}
.ms{display:flex;gap:1.25rem;font-size:.82rem;color:var(--tx2)}
.ms span{display:flex;align-items:center;gap:.25rem}

/* Chart */
.cw{background:var(--card);border:1px solid var(--cb);border-radius:var(--r);padding:1.25rem;overflow-x:auto}
.cw-leg{display:flex;gap:1.25rem;margin-top:.6rem;justify-content:center;font-size:.72rem;color:var(--mu)}
.cw-dot{display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:.3rem;vertical-align:middle}

/* Toolbar: filter + search + sort + expand */
.tbar{display:flex;gap:.35rem;margin-bottom:.75rem;flex-wrap:wrap;align-items:center}
.fb{background:var(--bg2);color:var(--tx2);border:1px solid var(--cb);border-radius:6px;padding:.35rem .85rem;font-size:.78rem;font-family:var(--f);cursor:pointer;transition:all .15s}
.fb:hover{color:var(--tx);border-color:rgba(255,255,255,.12)}
[data-theme="light"] .fb:hover{border-color:rgba(0,0,0,.2)}
.fb.active{background:var(--ac2);color:#fff;border-color:var(--ac2)}
.search{background:var(--bg2);color:var(--tx);border:1px solid var(--cb);border-radius:6px;padding:.35rem .75rem;font-size:.78rem;font-family:var(--f);outline:none;width:180px;transition:all .15s}
.search:focus{border-color:var(--ac);box-shadow:0 0 0 2px var(--hl)}
.search::placeholder{color:var(--mu)}
.sort-sel{background:var(--bg2);color:var(--tx2);border:1px solid var(--cb);border-radius:6px;padding:.35rem .6rem;font-size:.78rem;font-family:var(--f);cursor:pointer;outline:none;appearance:none;-webkit-appearance:none;padding-right:1.5rem;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M0 0l5 6 5-6z' fill='%23737373'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right .5rem center}
.sort-sel:focus{border-color:var(--ac)}
.sep{width:1px;height:24px;background:var(--cb);margin:0 .25rem;flex-shrink:0}

/* Tool card */
.tc{background:var(--card);border:1px solid var(--cb);border-radius:var(--rs);margin-bottom:.5rem;overflow:hidden;transition:border-color .15s,box-shadow .3s}
.tc:hover{border-color:rgba(255,255,255,.1)}
[data-theme="light"] .tc:hover{border-color:rgba(0,0,0,.15)}
.tc[open]{border-color:var(--ac2)}
.tc.hl{box-shadow:0 0 0 2px var(--ac),0 0 20px var(--hl);border-color:var(--ac)}
.ts{padding:.8rem 1rem;cursor:pointer;display:flex;align-items:center;gap:.6rem;font-size:.85rem;user-select:none;list-style:none}
.ts::-webkit-details-marker{display:none}
.ts::before{content:'';width:0;height:0;border-left:5px solid var(--mu);border-top:3.5px solid transparent;border-bottom:3.5px solid transparent;transition:transform .15s;flex-shrink:0}
.tc[open] .ts::before{transform:rotate(90deg)}
.chip{font-size:.62rem;font-weight:700;padding:.15rem .5rem;border-radius:3px;text-transform:uppercase;letter-spacing:.04em;flex-shrink:0}
.chip-p{background:var(--pass-g);color:var(--pass)}.chip-f{background:var(--fail-g);color:var(--fail)}.chip-e{background:var(--err-g);color:var(--err)}
.tn{font-weight:600;font-family:var(--m);font-size:.84rem}
.td{color:var(--mu);font-size:.78rem;margin-left:auto;max-width:40%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tcnt{color:var(--tx2);font-size:.78rem;font-variant-numeric:tabular-nums;white-space:nowrap}
.tmb{width:70px;height:5px;border-radius:99px;background:rgba(255,255,255,.05);overflow:hidden;flex-shrink:0}
[data-theme="light"] .tmb{background:rgba(0,0,0,.06)}
.tmb-f{height:100%;border-radius:99px}

/* Test entry */
.tb{padding:0 1rem 1rem}
.tr{background:var(--bg1);border-radius:var(--rs);padding:.75rem .85rem;margin-bottom:.4rem;font-size:.8rem;border-left:3px solid transparent}
.tr.is-f{border-left-color:var(--fail)}.tr.is-e{border-left-color:var(--err)}.tr.is-p{border-left-color:var(--pass)}
.tr-h{display:flex;align-items:center;gap:.5rem;margin-bottom:.35rem}
.tr-s{font-weight:700;font-size:.68rem;text-transform:uppercase;letter-spacing:.04em}
.tr-id{font-family:var(--m);color:var(--tx2);font-size:.75rem}
.tr-d{margin-left:auto;color:var(--mu);font-size:.72rem;font-variant-numeric:tabular-nums}
.tf{display:grid;grid-template-columns:60px 1fr;gap:.2rem .6rem}
.tf .l{color:var(--mu);font-size:.72rem;text-transform:uppercase;letter-spacing:.04em}
pre.cd{background:rgba(0,0,0,.4);padding:.5rem .7rem;border-radius:5px;font-family:var(--m);font-size:.75rem;overflow-x:auto;white-space:pre-wrap;word-break:break-all;color:var(--tx2);border:1px solid rgba(255,255,255,.04);max-height:140px;overflow-y:auto;position:relative}
[data-theme="light"] pre.cd{background:rgba(0,0,0,.04);border-color:rgba(0,0,0,.08)}
.ck{display:flex;flex-wrap:wrap;gap:.35rem;margin-top:.25rem}
.ct{font-size:.68rem;padding:.12rem .45rem;border-radius:3px;display:inline-flex;align-items:center;gap:.2rem}
.ct.ok{background:rgba(74,222,128,.08);color:var(--pass)}.ct.nk{background:rgba(248,113,113,.08);color:var(--fail)}

/* Copy button */
.cp{position:absolute;top:4px;right:4px;background:var(--bg2);border:1px solid var(--cb);border-radius:4px;padding:2px 6px;font-size:.65rem;color:var(--mu);cursor:pointer;opacity:0;transition:opacity .15s}
pre.cd:hover .cp{opacity:1}
.cp:hover{color:var(--tx);border-color:var(--ac)}
.cp.ok{color:var(--pass);border-color:var(--pass)}

/* Failure */
.fe{background:var(--bg1);border-left:3px solid var(--fail);border-radius:var(--rs);padding:.75rem .85rem;margin-bottom:.4rem;font-size:.8rem;cursor:pointer;transition:background .15s}
.fe:hover{background:var(--bg2)}
.fe-link{color:var(--ac);font-size:.7rem;margin-left:auto;text-decoration:none;opacity:.6;transition:opacity .15s}
.fe:hover .fe-link{opacity:1}

/* Scroll to top */
.stt{position:fixed;bottom:1.5rem;right:1.5rem;width:40px;height:40px;border-radius:50%;background:var(--ac2);color:#fff;border:none;cursor:pointer;display:flex;align-items:center;justify-content:center;opacity:0;transform:translateY(10px);transition:all .2s;z-index:99;box-shadow:0 2px 8px rgba(0,0,0,.3)}
.stt.vis{opacity:1;transform:translateY(0)}
.stt:hover{background:var(--ac);transform:translateY(-2px)}
.stt svg{width:18px;height:18px}

/* Keyboard hint */
.kbd{position:fixed;bottom:1.5rem;left:1.5rem;background:var(--bg1);border:1px solid var(--cb);border-radius:var(--rs);padding:.5rem .75rem;font-size:.7rem;color:var(--mu);z-index:99;opacity:0;transition:opacity .2s;pointer-events:none}
.kbd.vis{opacity:1;pointer-events:auto}
.kbd kbd{background:var(--bg2);border:1px solid var(--cb);border-radius:3px;padding:0 4px;font-family:var(--m);font-size:.65rem;color:var(--tx2)}

/* Footer */
.ft{text-align:center;color:var(--mu);font-size:.75rem;margin-top:2.5rem;padding-top:1.25rem;border-top:1px solid var(--cb)}
.ft a{color:var(--ac);text-decoration:none}.ft a:hover{text-decoration:underline}

/* Animations */
@keyframes fo{from{opacity:0}to{opacity:1}}
.hero,.mc,.cw,.tc{animation:fo .3s ease both}
@keyframes dd{from{stroke-dashoffset:var(--circ)}}
.dr{animation:dd 1s ease forwards}
@keyframes bg{from{width:0}}
.br{animation:bg .6s ease forwards}

/* ── Print Styles ────────────────────────────────────────────── */
@media print{
  .snav,.spb,.stt,.kbd,.tt,.tbar,.search,.sort-sel,.fe-link{display:none!important}
  body{background:#fff;color:#000;font-size:10pt}
  .c{max-width:100%;padding:0}
  .hero,.mc,.cw,.tc,.st,.tr,.fe{break-inside:avoid;box-shadow:none;border:1px solid #ddd}
  .hero{grid-template-columns:180px 1fr}
  .tc{page-break-inside:avoid}
  details.tc{open:true}
  .tc[open] .tb{display:block}
  pre.cd{max-height:none;white-space:pre-wrap}
  .cp{display:none}
  :root{--bg0:#fff;--bg1:#f8f8f8;--bg2:#f0f0f0;--card:#fff;--cb:#ddd;--tx:#000;--tx2:#333;--mu:#999}
}
</style>
</head>
<body>

<!-- Scroll progress bar -->
<div class="spb" id="spb"></div>

<!-- Sticky nav -->
<div class="snav" id="snav">
  <span class="snav-logo"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" style="width:14px;height:14px;vertical-align:middle;margin-right:4px"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>MCPSentinel</span>
  <span style="color:var(--mu);font-size:.78rem">{{ report.server_info.get("server_name", "MCP Server") }}</span>
  <span class="snav-rate" style="color:{% if report.summary.pass_rate >= 90 %}var(--pass){% elif report.summary.pass_rate >= 70 %}var(--err){% else %}var(--fail){% endif %}">{{ "%.1f"|format(report.summary.pass_rate) }}% pass</span>
  <button class="tt" id="snav-tt" title="Toggle theme" aria-label="Toggle theme">
    <svg id="ico-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="5"/><path d="M12 1v2m0 18v2M4.22 4.22l1.42 1.42m12.73 12.73l1.42 1.42M1 12h2m18 0h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/></svg>
  </button>
</div>

<div class="c">

  <div class="hdr">
    <div class="hdr-top">
      <span class="logo">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>
        MCPSentinel
      </span>
      {% if report.summary.total_failed == 0 and report.summary.total_errored == 0 %}
        <span class="bdg bdg-p">All Passed</span>
      {% else %}
        <span class="bdg bdg-f">{{ report.summary.total_failed + report.summary.total_errored }} Issue{{ 's' if (report.summary.total_failed + report.summary.total_errored) != 1 }}</span>
      {% endif %}
      <button class="tt" id="theme-btn" title="Toggle theme (T)" aria-label="Toggle theme" style="margin-left:auto">
        <svg class="t-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="5"/><path d="M12 1v2m0 18v2M4.22 4.22l1.42 1.42m12.73 12.73l1.42 1.42M1 12h2m18 0h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/></svg>
      </button>
    </div>
    <div class="meta">
      <span class="mi"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8m-4-4v4"/></svg>{{ report.server_info.get("server_name", "MCP Server") }}{% if report.server_info.get("server_version") and report.server_info.get("server_version") != "unknown" %} v{{ report.server_info.get("server_version") }}{% endif %}</span>
      <span class="mi"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v20m-7-7l7 7 7-7"/></svg>{{ report.transport }}</span>
      <span class="mi"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>{{ report.timestamp[:19].replace('T', ' ') }}</span>
      <span class="mi"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" y1="22" x2="4" y2="15"/></svg>v{{ report.mcpsentinel_version }}</span>
    </div>
  </div>

  <!-- Hero -->
  <div class="hero">
    <div class="donut-c">
      {% set pct = report.summary.pass_rate %}{% set r = 72 %}{% set circ = 2 * 3.14159 * r %}{% set off = circ - (pct / 100) * circ %}
      <svg width="180" height="180" viewBox="0 0 180 180">
        <circle cx="90" cy="90" r="{{ r }}" fill="none" stroke="rgba(255,255,255,.05)" stroke-width="12"/>
        <circle class="dr" cx="90" cy="90" r="{{ r }}" fill="none" stroke="{% if pct >= 90 %}var(--pass){% elif pct >= 70 %}var(--err){% else %}var(--fail){% endif %}" stroke-width="12" stroke-linecap="round" stroke-dasharray="{{ circ }}" stroke-dashoffset="{{ off }}" style="--circ:{{ circ }}" transform="rotate(-90 90 90)"/>
        <text x="90" y="84" text-anchor="middle" fill="var(--tx)" font-size="32" font-weight="700" font-family="var(--f)" class="ac" data-to="{{ "%.1f"|format(pct) }}">0</text>
        <text x="90" y="104" text-anchor="middle" fill="var(--mu)" font-size="12" font-family="var(--f)">pass rate</text>
      </svg>
      <span class="donut-l">{{ "{:,}".format(report.summary.total_test_cases) }} tests &middot; {{ report.summary.total_tools_tested }} tools</span>
    </div>
    <div class="hero-g">
      <div class="st"><div class="st-l">Tools Tested</div><div class="st-v"><span class="ac" data-to="{{ report.summary.total_tools_tested }}">0</span><span style="color:var(--mu);font-size:.85rem;font-weight:400">/{{ report.summary.total_tools_on_server }}</span></div></div>
      <div class="st"><div class="st-l">Total Cases</div><div class="st-v"><span class="ac" data-to="{{ report.summary.total_test_cases }}">0</span></div></div>
      <div class="st"><div class="st-l">Passed</div><div class="st-v p"><span class="ac" data-to="{{ report.summary.total_passed }}">0</span></div></div>
      <div class="st"><div class="st-l">Failed</div><div class="st-v f"><span class="ac" data-to="{{ report.summary.total_failed }}">0</span></div></div>
      <div class="st"><div class="st-l">Errored</div><div class="st-v e"><span class="ac" data-to="{{ report.summary.total_errored }}">0</span></div></div>
      <div class="st"><div class="st-l">Duration</div><div class="st-v"><span class="ac" data-to="{{ "%.1f"|format(report.summary.duration_seconds) }}">0</span><span style="color:var(--mu);font-size:.85rem;font-weight:400">s</span></div></div>
    </div>
  </div>

  <!-- Mode Breakdown -->
  {% if report.summary.mode_summaries | length > 0 %}
  <div class="sec">
    <div class="sh"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/></svg>Test Modes</div>
    <div class="mg">
      {% for ms in report.summary.mode_summaries %}{% set mpct = (ms.passed / ms.total * 100) if ms.total > 0 else 0 %}
      <div class="mc">
        <div class="mn">{{ ms.mode.value }}</div>
        <div class="mb"><div class="mb-f" style="width:{{ mpct }}%;background:{% if mpct >= 90 %}var(--pass){% elif mpct >= 70 %}var(--err){% else %}var(--fail){% endif %}"></div></div>
        <div class="ms"><span>{{ ms.total }} total</span><span style="color:var(--pass)">{{ ms.passed }} passed</span>{% if ms.failed > 0 %}<span style="color:var(--fail)">{{ ms.failed }} failed</span>{% endif %}{% if ms.errored > 0 %}<span style="color:var(--err)">{{ ms.errored }} errored</span>{% endif %}</div>
      </div>
      {% endfor %}
    </div>
  </div>
  {% endif %}

  <!-- Bar Chart -->
  <div class="sec">
    <div class="sh"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="18" y="3" width="4" height="18" rx="1"/><rect x="10" y="8" width="4" height="13" rx="1"/><rect x="2" y="13" width="4" height="8" rx="1"/></svg>Results by Tool</div>
    <div class="cw">
      {% set ns = namespace(mx=1) %}{% for tr in report.tool_reports %}{% if tr.total_tests > ns.mx %}{% set ns.mx = tr.total_tests %}{% endif %}{% endfor %}
      {% set bh = 24 %}{% set gap = 5 %}{% set lw = 180 %}{% set cw = 650 %}{% set th = (bh + gap) * report.tool_reports|length + 10 %}
      <svg width="100%" viewBox="0 0 {{ lw + cw + 80 }} {{ th }}" style="min-width:580px">
        {% for tr in report.tool_reports %}{% set y = loop.index0 * (bh + gap) + 5 %}{% set pw = (tr.passed / ns.mx * cw) if ns.mx > 0 else 0 %}{% set fw = (tr.failed / ns.mx * cw) if ns.mx > 0 else 0 %}{% set ew = (tr.errored / ns.mx * cw) if ns.mx > 0 else 0 %}
        <text x="{{ lw - 8 }}" y="{{ y + bh/2 + 4 }}" text-anchor="end" fill="var(--tx2)" font-size="11" font-family="var(--m)">{{ tr.tool_name }}</text>
        <rect x="{{ lw }}" y="{{ y }}" width="{{ cw }}" height="{{ bh }}" rx="3" fill="rgba(255,255,255,.03)"/>
        {% if pw > 0 %}<rect class="br" x="{{ lw }}" y="{{ y }}" width="{{ pw }}" height="{{ bh }}" rx="3" fill="var(--pass)" opacity=".8"/>{% endif %}
        {% if fw > 0 %}<rect class="br" x="{{ lw + pw }}" y="{{ y }}" width="{{ fw }}" height="{{ bh }}" rx="3" fill="var(--fail)" opacity=".8"/>{% endif %}
        {% if ew > 0 %}<rect class="br" x="{{ lw + pw + fw }}" y="{{ y }}" width="{{ ew }}" height="{{ bh }}" rx="3" fill="var(--err)" opacity=".8"/>{% endif %}
        <text x="{{ lw + cw + 8 }}" y="{{ y + bh/2 + 4 }}" fill="var(--mu)" font-size="10" font-family="var(--f)">{{ tr.passed }}/{{ tr.total_tests }}</text>
        {% endfor %}
      </svg>
      <div class="cw-leg"><span><span class="cw-dot" style="background:var(--pass)"></span>Passed</span><span><span class="cw-dot" style="background:var(--fail)"></span>Failed</span><span><span class="cw-dot" style="background:var(--err)"></span>Errored</span></div>
    </div>
  </div>

  <!-- Tool Details -->
  <div class="sec" id="tools-sec">
    <div class="sh" style="border-bottom:0;margin-bottom:.5rem"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>Tool Details</div>
    <div class="tbar">
      <button class="fb active" data-filter="all">All ({{ report.tool_reports|length }})</button>
      <button class="fb" data-filter="pass">Passed ({{ report.tool_reports|selectattr('failed','equalto',0)|selectattr('errored','equalto',0)|list|length }})</button>
      <button class="fb" data-filter="fail">Failed ({{ report.tool_reports|length - report.tool_reports|selectattr('failed','equalto',0)|selectattr('errored','equalto',0)|list|length }})</button>
      <span class="sep"></span>
      <input class="search" type="text" id="tool-search" placeholder="Search tools... (/)" aria-label="Search tools">
      <select class="sort-sel" id="tool-sort" aria-label="Sort tools">
        <option value="default">Default order</option>
        <option value="name">Name A-Z</option>
        <option value="name-desc">Name Z-A</option>
        <option value="rate">Pass rate ↑</option>
        <option value="rate-desc">Pass rate ↓</option>
        <option value="tests">Test count ↑</option>
        <option value="tests-desc">Test count ↓</option>
      </select>
      <span class="sep"></span>
      <button class="fb" id="expand-all" title="Expand all (E)">Expand All</button>
      <button class="fb" id="collapse-all" title="Collapse all (C)">Collapse All</button>
    </div>
    <div id="tools-container">
    {% for tr in report.tool_reports %}
    <details class="tc" id="tool-{{ tr.tool_name }}" data-status="{% if tr.failed == 0 and tr.errored == 0 %}pass{% else %}fail{% endif %}" data-name="{{ tr.tool_name }}" data-rate="{{ (tr.passed / tr.total_tests * 100) if tr.total_tests > 0 else 0 }}" data-tests="{{ tr.total_tests }}" data-idx="{{ loop.index0 }}">
      <summary class="ts">
        {% if tr.failed == 0 and tr.errored == 0 %}<span class="chip chip-p">Pass</span>{% elif tr.errored > 0 %}<span class="chip chip-e">Error</span>{% else %}<span class="chip chip-f">Fail</span>{% endif %}
        <span class="tn">{{ tr.tool_name }}</span>
        {% if tr.tool_description %}<span class="td">{{ tr.tool_description }}</span>{% endif %}
        <span class="tcnt">{{ tr.passed }}/{{ tr.total_tests }}</span>
        {% set tpct = (tr.passed / tr.total_tests * 100) if tr.total_tests > 0 else 0 %}
        <span class="tmb"><span class="tmb-f" style="width:{{ tpct }}%;background:{% if tpct >= 90 %}var(--pass){% elif tpct >= 70 %}var(--err){% else %}var(--fail){% endif %}"></span></span>
      </summary>
      <div class="tb">
        {% for result in tr.results %}
        <div class="tr is-{{ 'p' if result.status.value == 'passed' else ('f' if result.status.value == 'failed' else 'e') }}">
          <div class="tr-h">
            <span class="tr-s" style="color:{% if result.status.value == 'passed' %}var(--pass){% elif result.status.value == 'failed' %}var(--fail){% else %}var(--err){% endif %}">{{ result.status.value }}</span>
            <span class="tr-id">{{ result.test_case.id }}</span>
            {% if result.call_log and result.call_log.duration_ms %}<span class="tr-d">{{ "%.0f"|format(result.call_log.duration_ms) }}ms</span>{% endif %}
          </div>
          {% if result.status.value != 'passed' %}
          <div class="tf">
            <span class="l">Input</span><pre class="cd">{{ result.call_log.input_args if result.call_log else '{}' }}<button class="cp" onclick="doCopy(this)" title="Copy">copy</button></pre>
            <span class="l">Output</span>
            {% if result.call_log and result.call_log.transport_error %}<span style="color:var(--fail)">{{ result.call_log.transport_error }}</span>
            {% elif result.call_log and result.call_log.response_text %}<pre class="cd">{{ result.call_log.response_text }}<button class="cp" onclick="doCopy(this)" title="Copy">copy</button></pre>
            {% else %}<span style="color:var(--mu)">(no response)</span>{% endif %}
          </div>
          <div class="ck">{% for c in result.checks %}<span class="ct {% if c.passed %}ok{% else %}nk{% endif %}">{% if c.passed %}&#10003;{% else %}&#10007;{% endif %} {{ c.check_name }}{% if not c.passed %}: {{ c.message[:80] }}{% endif %}</span>{% endfor %}</div>
          {% endif %}
        </div>
        {% endfor %}
      </div>
    </details>
    {% endfor %}
    </div>
  </div>

  <!-- Failures -->
  {% if report.all_failures %}
  <div class="sec">
    <div class="sh" style="color:var(--fail)"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>Failures ({{ report.all_failures|length }})</div>
    {% for result in report.all_failures %}
    <div class="fe" onclick="jumpToTool('{{ result.test_case.tool_name }}')" title="Click to jump to tool details">
      <div style="display:flex;align-items:center;gap:.5rem;margin-bottom:.3rem">
        <span style="color:var(--fail);font-weight:700;font-size:.68rem;text-transform:uppercase">FAIL</span>
        <span style="font-family:var(--m);font-size:.78rem;color:var(--tx2)">{{ result.test_case.tool_name }}</span>
        <span style="color:var(--mu);font-size:.75rem">{{ result.test_case.id }}</span>
        <span class="fe-link">&#8599; jump</span>
      </div>
      <div class="tf">
        <span class="l">Input</span><pre class="cd">{{ result.call_log.input_args if result.call_log else '{}' }}<button class="cp" onclick="event.stopPropagation();doCopy(this)" title="Copy">copy</button></pre>
        <span class="l">Reason</span><span style="color:var(--tx2)">{{ result.summary_message }}</span>
      </div>
    </div>
    {% endfor %}
  </div>
  {% endif %}

  <div class="ft">Generated by <a href="https://github.com/Dev07-Harsh/mcp-sentinel">MCPSentinel</a> v{{ report.mcpsentinel_version }}</div>
</div>

<!-- Scroll to top -->
<button class="stt" id="stt" title="Scroll to top" aria-label="Scroll to top">
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><path d="M18 15l-6-6-6 6"/></svg>
</button>

<!-- Keyboard hints -->
<div class="kbd" id="kbd">
  <kbd>?</kbd> help &nbsp; <kbd>j</kbd>/<kbd>k</kbd> navigate &nbsp; <kbd>o</kbd> open/close &nbsp; <kbd>e</kbd> expand all &nbsp; <kbd>c</kbd> collapse &nbsp; <kbd>/</kbd> search &nbsp; <kbd>t</kbd> theme
</div>

<script>
(function(){
  /* ── Animated counters ──────────────────────────────────────── */
  var dur=800;
  function animateCounters(){
    document.querySelectorAll('.ac').forEach(function(el){
      var to=el.dataset.to,isFloat=to.indexOf('.')!==-1,end=parseFloat(to.replace(/,/g,'')),start=0,startT=null;
      if(isNaN(end)){el.textContent=to;return}
      function step(ts){
        if(!startT)startT=ts;
        var p=Math.min((ts-startT)/dur,1),ease=1-Math.pow(1-p,3),cur=start+(end-start)*ease;
        if(isFloat)el.textContent=cur.toFixed(1)+(to.indexOf('%')!==-1?'%':'');
        else el.textContent=Math.round(cur).toLocaleString();
        if(p<1)requestAnimationFrame(step);
        else el.textContent=to;
      }
      requestAnimationFrame(step);
    });
  }
  var obs=new IntersectionObserver(function(entries){
    entries.forEach(function(e){if(e.isIntersecting){animateCounters();obs.disconnect()}});
  },{threshold:0.3});
  var hero=document.querySelector('.hero');
  if(hero)obs.observe(hero);

  /* ── Theme toggle ───────────────────────────────────────────── */
  function setTheme(t){
    document.documentElement.setAttribute('data-theme',t);
    localStorage.setItem('mcpsentinel-theme',t);
  }
  var saved=localStorage.getItem('mcpsentinel-theme');
  if(saved)setTheme(saved);
  document.querySelectorAll('#theme-btn,#snav-tt').forEach(function(b){
    b.addEventListener('click',function(){
      var cur=document.documentElement.getAttribute('data-theme')||'dark';
      setTheme(cur==='dark'?'light':'dark');
    });
  });

  /* ── Sticky nav + scroll progress ──────────────────────────── */
  var snav=document.getElementById('snav'),spb=document.getElementById('spb'),stt=document.getElementById('stt');
  window.addEventListener('scroll',function(){
    var st=window.scrollY,dh=document.documentElement.scrollHeight-window.innerHeight,pct=dh>0?(st/dh*100):0;
    spb.style.width=pct+'%';
    if(st>300)snav.classList.add('vis');else snav.classList.remove('vis');
    if(st>600)stt.classList.add('vis');else stt.classList.remove('vis');
  },{passive:true});
  stt.addEventListener('click',function(){window.scrollTo({top:0,behavior:'smooth'})});

  /* ── Filter buttons ─────────────────────────────────────────── */
  document.querySelectorAll('.fb[data-filter]').forEach(function(btn){
    btn.addEventListener('click',function(){
      document.querySelectorAll('.fb[data-filter]').forEach(function(b){b.classList.remove('active')});
      btn.classList.add('active');
      var f=btn.dataset.filter;
      document.querySelectorAll('.tc').forEach(function(card){
        if(f==='all')card.style.display='';
        else if(f==='pass')card.style.display=card.dataset.status==='pass'?'':'none';
        else card.style.display=card.dataset.status==='fail'?'':'none';
      });
    });
  });

  /* ── Search ─────────────────────────────────────────────────── */
  var searchInput=document.getElementById('tool-search');
  searchInput.addEventListener('input',function(){
    var q=this.value.toLowerCase();
    document.querySelectorAll('.tc').forEach(function(card){
      var n=card.dataset.name.toLowerCase();
      card.style.display=n.indexOf(q)!==-1?'':'none';
    });
    document.querySelectorAll('.fb[data-filter]').forEach(function(b){b.classList.remove('active')});
    if(!q)document.querySelector('.fb[data-filter="all"]').classList.add('active');
  });

  /* ── Sort ────────────────────────────────────────────────────── */
  var sortSel=document.getElementById('tool-sort'),container=document.getElementById('tools-container');
  sortSel.addEventListener('change',function(){
    var cards=Array.from(container.querySelectorAll('.tc')),v=this.value;
    cards.sort(function(a,b){
      if(v==='name')return a.dataset.name.localeCompare(b.dataset.name);
      if(v==='name-desc')return b.dataset.name.localeCompare(a.dataset.name);
      if(v==='rate')return parseFloat(a.dataset.rate)-parseFloat(b.dataset.rate);
      if(v==='rate-desc')return parseFloat(b.dataset.rate)-parseFloat(a.dataset.rate);
      if(v==='tests')return parseInt(a.dataset.tests)-parseInt(b.dataset.tests);
      if(v==='tests-desc')return parseInt(b.dataset.tests)-parseInt(a.dataset.tests);
      return parseInt(a.dataset.idx)-parseInt(b.dataset.idx);
    });
    cards.forEach(function(c){container.appendChild(c)});
  });

  /* ── Expand / Collapse all ──────────────────────────────────── */
  document.getElementById('expand-all').addEventListener('click',function(){
    document.querySelectorAll('.tc').forEach(function(d){if(d.style.display!=='none')d.open=true});
  });
  document.getElementById('collapse-all').addEventListener('click',function(){
    document.querySelectorAll('.tc').forEach(function(d){d.open=false});
  });

  /* ── Copy button ────────────────────────────────────────────── */
  window.doCopy=function(btn){
    var pre=btn.parentElement,txt=pre.textContent.replace(/copy$/,'').trim();
    navigator.clipboard.writeText(txt).then(function(){
      btn.textContent='copied!';btn.classList.add('ok');
      setTimeout(function(){btn.textContent='copy';btn.classList.remove('ok')},1500);
    });
  };

  /* ── Jump to tool from failure ──────────────────────────────── */
  window.jumpToTool=function(name){
    var el=document.getElementById('tool-'+name);
    if(!el)return;
    el.style.display='';el.open=true;
    el.scrollIntoView({behavior:'smooth',block:'center'});
    el.classList.add('hl');
    setTimeout(function(){el.classList.remove('hl')},2000);
  };

  /* ── Keyboard shortcuts ─────────────────────────────────────── */
  var focusIdx=-1,kbdEl=document.getElementById('kbd');
  function getVisCards(){return Array.from(document.querySelectorAll('.tc')).filter(function(c){return c.style.display!=='none'})}
  function focusCard(i){
    var cards=getVisCards();
    if(i<0)i=0;if(i>=cards.length)i=cards.length-1;
    focusIdx=i;
    cards[i].scrollIntoView({behavior:'smooth',block:'center'});
    cards[i].classList.add('hl');
    setTimeout(function(){cards[i].classList.remove('hl')},1200);
  }
  document.addEventListener('keydown',function(e){
    if(e.target.tagName==='INPUT'||e.target.tagName==='SELECT'||e.target.tagName==='TEXTAREA'){
      if(e.key==='Escape'){e.target.blur();e.preventDefault()}
      return;
    }
    if(e.key==='j'){e.preventDefault();focusCard(focusIdx+1)}
    else if(e.key==='k'){e.preventDefault();focusCard(Math.max(0,focusIdx-1))}
    else if(e.key==='o'){e.preventDefault();var cards=getVisCards();if(cards[focusIdx])cards[focusIdx].open=!cards[focusIdx].open}
    else if(e.key==='e'){e.preventDefault();document.querySelectorAll('.tc').forEach(function(d){if(d.style.display!=='none')d.open=true})}
    else if(e.key==='c'&&!e.metaKey&&!e.ctrlKey){e.preventDefault();document.querySelectorAll('.tc').forEach(function(d){d.open=false})}
    else if(e.key==='/'){e.preventDefault();searchInput.focus()}
    else if(e.key==='t'){e.preventDefault();var cur=document.documentElement.getAttribute('data-theme')||'dark';setTheme(cur==='dark'?'light':'dark')}
    else if(e.key==='?'){e.preventDefault();kbdEl.classList.toggle('vis')}
  });
})();
</script>
</body>
</html>"""


class HtmlReporter(BaseReporter):
    """Renders the test report as a premium self-contained HTML file."""

    def render(self, report: TestReport, output_dir: Path) -> Path | None:
        """Write the report as HTML.

        Args:
            report: The complete test report.
            output_dir: Directory for the output file.

        Returns:
            Path to the generated HTML file.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        stamp = report.timestamp[:19].replace(":", "-").replace("T", "_")
        output_path = output_dir / f"mcpsentinel-report-{stamp}.html"

        env = Environment(autoescape=select_autoescape(["html"]))
        template = env.from_string(HTML_TEMPLATE)
        html = template.render(report=report)

        try:
            output_path.write_text(html, encoding="utf-8")
            logger.info("HTML report written to %s", output_path)
        except OSError as exc:
            logger.error("Failed to write HTML report: %s", exc)
            return None

        return output_path
