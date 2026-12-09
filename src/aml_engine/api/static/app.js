function authHeaders() {
  const t = localStorage.getItem('aml-token');
  return t ? { 'Authorization': `Bearer ${t}`, 'Content-Type': 'application/json' } : { 'Content-Type': 'application/json' };
}
async function apiFetch(url, opts = {}) {
  const r = await fetch(url, { ...opts, headers: { ...authHeaders(), ...(opts.headers || {}) } });
  if (r.status === 401) { showLogin(); throw new Error('auth required'); }
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  return r.json();
}
const API = {
  summary: () => apiFetch('/api/dashboard/summary'),
  trends:  () => apiFetch('/api/dashboard/trends?days=30'),
  risk:    () => apiFetch('/api/dashboard/risk-distribution'),
  top:     () => apiFetch('/api/dashboard/top-entities?limit=8'),
  alerts:  () => apiFetch('/api/dashboard/recent-alerts?limit=20'),
  insights:() => apiFetch('/api/dashboard/insights'),
  graph:   () => apiFetch('/api/dashboard/flow-graph'),
  entity:  (id) => apiFetch(`/api/dashboard/entity/${encodeURIComponent(id)}`),
  cases:   () => apiFetch('/investigations').catch(() => []),
  mules:   () => apiFetch('/api/dashboard/mule-map').catch(() => []),
  structs: () => apiFetch('/api/dashboard/structuring-timeline').catch(() => []),
  funnel:  () => apiFetch('/api/dashboard/str-funnel').catch(() => ({})),
  edd:     () => apiFetch('/api/dashboard/edd-summary').catch(() => ({})),
};

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

const riskColor = (score) => {
  if (score >= 0.75) return getComputedStyle(document.documentElement).getPropertyValue('--danger').trim() || '#ef4444';
  if (score >= 0.55) return getComputedStyle(document.documentElement).getPropertyValue('--warn').trim() || '#f59e0b';
  if (score >= 0.30) return getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() || '#5b8cff';
  return '#64748b';
};

// ---------- Sparklines (inline SVG) ----------
function sparkline(values, key, w = 120, h = 32) {
  if (!values || !values.length) return '';
  const max = Math.max(...values, 1), min = Math.min(...values, 0);
  const range = max - min || 1;
  const step = w / Math.max(values.length - 1, 1);
  const pts = values.map((v, i) => `${(i * step).toFixed(1)},${(h - ((v - min) / range) * h).toFixed(1)}`).join(' ');
  return `<svg class="spark" data-spark="${key}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" fill="none">
    <polyline points="${pts}" stroke="var(--accent)" stroke-width="1.8" stroke-linejoin="round"/>
  </svg>`;
}

// ---------- Theme ----------
const themeInit = () => {
  const saved = localStorage.getItem('aml-theme');
  const sys = matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
  document.documentElement.dataset.theme = saved || sys;
};
$('#theme-toggle').onclick = () => {
  const cur = document.documentElement.dataset.theme;
  const next = cur === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  localStorage.setItem('aml-theme', next);
  // re-render charts so theme colors apply
  renderCharts(state.trends, state.risk, state.graph);
};

// ---------- Tabs ----------
$$('.tab').forEach(tab => tab.onclick = () => activateTab(tab.dataset.tab));
function activateTab(name) {
  $$('.tab').forEach(t => t.classList.toggle('active', t.dataset.tab === name));
  $$('.tab-panel').forEach(p => p.classList.toggle('active', p.id === `panel-${name}`));
  if (name === 'network' && state.graph) initNetworkChart();
}

// ---------- Command palette ----------
const commands = [
  { label: 'Go to Overview',  key: 'G D', action: () => activateTab('overview') },
  { label: 'Go to Alerts',    key: 'G A', action: () => activateTab('alerts') },
  { label: 'Go to Cases',     key: 'G C', action: () => activateTab('cases') },
  { label: 'Go to Network',   key: 'G N', action: () => activateTab('network') },
  { label: 'Toggle Theme',    key: '⇧ T', action: () => $('#theme-toggle').click() },
  { label: 'Refresh Data',    key: 'R',   action: () => refreshAll() },
];

function openCmd() {
  $('#cmd-palette').setAttribute('aria-hidden', 'false');
  setTimeout(() => $('#cmd-input').focus(), 50);
}
function closeCmd() { $('#cmd-palette').setAttribute('aria-hidden', 'true'); $('#cmd-input').value = ''; }

$('#open-cmd').onclick = openCmd;
$('#cmd-palette').onclick = (e) => { if (e.target.id === 'cmd-palette') closeCmd(); };

function renderCmdList(q = '') {
  const list = $('#cmd-list');
  const filtered = commands.filter(c => c.label.toLowerCase().includes(q.toLowerCase()));
  list.innerHTML = filtered.map((c, i) => `
    <li data-idx="${i}" class="${i === 0 ? 'active' : ''}">
      <span>${c.label}</span><kbd>${c.key}</kbd>
    </li>`).join('') || '<li class="muted">No matches</li>';
  $$('#cmd-list li[data-idx]').forEach(li => li.onclick = () => {
    filtered[+li.dataset.idx].action(); closeCmd();
  });
  list._filtered = filtered;
}
$('#cmd-input').oninput = (e) => renderCmdList(e.target.value);
$('#cmd-input').onkeydown = (e) => {
  const items = $$('#cmd-list li[data-idx]');
  const active = document.querySelector('#cmd-list li.active');
  const filtered = $('#cmd-list')._filtered || commands;
  if (e.key === 'ArrowDown') {
    e.preventDefault();
    (active?.nextElementSibling || items[0])?.classList.add('active');
    active?.classList.remove('active');
  } else if (e.key === 'ArrowUp') {
    e.preventDefault();
    (active?.previousElementSibling || items[items.length - 1])?.classList.add('active');
    active?.classList.remove('active');
  } else if (e.key === 'Enter') {
    const idx = active?.dataset.idx;
    if (idx !== undefined && filtered[idx]) { filtered[idx].action(); closeCmd(); }
  } else if (e.key === 'Escape') closeCmd();
};

// ---------- Keyboard shortcuts ----------
let gPending = false, gTimer;
document.addEventListener('keydown', (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault(); openCmd(); return;
  }
  if (e.target.matches('input, textarea')) return;
  if (e.key === 'Escape') { closeCmd(); closeSlide(); return; }
  if (e.key === '?') { showToast({ kind: 'info', title: 'Shortcuts', detail: '⌘K palette · G+D/A/C/N tabs · R refresh · ⇧T theme' }); return; }
  if (e.key === 'r' || e.key === 'R') { refreshAll(); return; }
  if (e.key === 'G') { gPending = true; clearTimeout(gTimer); gTimer = setTimeout(() => gPending = false, 800); return; }
  if (gPending) {
    gPending = false;
    const k = e.key.toLowerCase();
    if (k === 'd') activateTab('overview');
    if (k === 'a') activateTab('alerts');
    if (k === 'c') activateTab('cases');
    if (k === 'n') activateTab('network');
  }
});

// ---------- Toast ----------
function showToast({ title, detail, kind = 'info' }) {
  const el = document.createElement('div');
  el.className = 'toast';
  el.dataset.kind = kind;
  el.innerHTML = `<div><strong>${title}</strong></div>${detail ? `<div class="muted">${detail}</div>` : ''}`;
  $('#toast-root').appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; setTimeout(() => el.remove(), 400); }, 5000);
}

// ---------- Slide-over ----------
async function openEntity(id) {
  $('#slideover').setAttribute('aria-hidden', 'false');
  const body = $('#slide-content');
  body.innerHTML = `<p class="muted">Loading ${id}…</p>`;
  try {
    const d = await API.entity(id);
    const r = d.risk || {};
    const c = d.company || {};
    body.innerHTML = `
      <h2 style="margin:0 0 4px">${c.company_name || id}</h2>
      <p class="muted" style="margin:0 0 12px">${c.business_type || 'unknown type'} · ${c.registration_number || '—'}</p>
      <div style="display:flex;gap:8px;margin-bottom:16px">
        <span class="pill ${r.classification || 'MINIMAL'}">${r.classification || 'UNSCORED'}</span>
        <span class="pill ${c.suspected_gambling_link ? 'suspect' : ''}">
          ${c.suspected_gambling_link ? 'SUSPECTED GAMBLING LINK' : 'NO KNOWN LINK'}
        </span>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:16px">
        <div class="card" style="padding:12px">
          <div class="muted">Risk score</div>
          <div style="font-size:24px;font-weight:700">${(r.score || 0).toFixed(2)}</div>
        </div>
        <div class="card" style="padding:12px">
          <div class="muted">Transactions</div>
          <div style="font-size:24px;font-weight:700">${d.transaction_count}</div>
        </div>
      </div>
      <div style="display:flex;gap:8px;margin-bottom:8px;flex-wrap:wrap">
        ${d.case_id ? `<button class="icon-btn" style="width:auto;padding:0 10px" onclick="openSTR('${d.case_id}')">View STR</button>` : ''}
        <a class="icon-btn" style="width:auto;padding:0 10px;text-decoration:none;display:inline-grid;place-items:center" href="/api/dashboard/entity/${encodeURIComponent(d.entity_id)}/export.csv?token=${encodeURIComponent(localStorage.getItem('aml-token')||'')}" target="_blank">Export CSV</a>
        <button class="icon-btn" style="width:auto;padding:0 10px" onclick="requestCaseForEntity('${d.entity_id}')">Escalate entity</button>
      </div>
      <h3 style="font-size:13px;text-transform:uppercase;color:var(--muted);margin:16px 0 8px">
        Findings (${d.findings.length})
      </h3>
      <ul class="entity-list">
        ${d.findings.map(f => `
          <li>
            <div><div>${f.rule_id} <span class="muted" style="font-size:11px">${f.triage_status || 'NEW'}</span></div></div>
            <div style="display:flex;gap:4px">
              <button class="icon-btn" style="width:28px;height:28px;font-size:11px" title="Acknowledge" onclick="triageFinding(${f.id},'ACKNOWLEDGED', event)">A</button>
              <button class="icon-btn" style="width:28px;height:28px;font-size:11px" title="Dismiss" onclick="triageFinding(${f.id},'DISMISSED', event)">D</button>
              <button class="icon-btn" style="width:28px;height:28px;font-size:11px" title="Escalate" onclick="triageFinding(${f.id},'ESCALATED', event)">E</button>
            </div>
          </li>`).join('') || '<li class="muted">none</li>'}
      </ul>
      <h3 style="font-size:13px;text-transform:uppercase;color:var(--muted);margin:16px 0 8px">
        Recent transactions
      </h3>
      <ul class="entity-list">
        ${d.recent_transactions.map(t => `<li><span>${t.from} → ${t.to}</span><span>${t.amount.toFixed(2)}</span></li>`).join('') || '<li class="muted">none</li>'}
      </ul>
      <div id="str-panel" style="margin-top:16px"></div>
      <div class="card" style="padding:12px;margin-top:16px">
        <div class="card-head"><h3>Control actions (recorded, not automatic)</h3></div>
        <div class="muted" style="font-size:12px;line-height:1.6">
          • Verify KYC/EDD &amp; beneficial ownership/source of funds.<br/>
          • Confirm business activity vs observed flows (front/mule risk).<br/>
          • Escalate for STR if suspicion remains; restrict/exit per policy/law.<br/>
          • Document rationale — indicators are not proof of guilt.
        </div>
      </div>
      <p class="muted" style="font-size:11px;margin-top:16px">
        Risk score reflects aggregated rule hits. Not a legal determination of guilt.
      </p>
    `;
  } catch (e) {
    body.innerHTML = `<p style="color:var(--danger)">Failed to load ${id}</p>`;
  }
}
function closeSlide() { $('#slideover').setAttribute('aria-hidden', 'true'); }
$('#slide-close').onclick = closeSlide;
$('#slideover').onclick = (e) => { if (e.target.id === 'slideover') closeSlide(); };

async function triageFinding(id, status, ev) {
  ev?.stopPropagation?.();
  const reason = prompt(`Reason for ${status} (optional):`) || '';
  try {
    const r = await apiFetch(`/alerts/${id}/triage`, { method: 'POST', body: JSON.stringify({ status, reason }) });
    showToast({ kind: 'info', title: `Finding ${id} ${status}`, detail: r.case_id ? `Case ${r.case_id}` : reason });
    refreshAll();
  } catch (e) { showToast({ kind: 'critical', title: 'Triage failed', detail: String(e) }); }
}

async function requestCaseForEntity(entityId) {
  // escalate the newest finding for this entity
  try {
    const alerts = await API.alerts();
    const f = alerts.find(a => a.entity_id === entityId);
    if (!f) { showToast({ kind: 'warning', title: 'No finding to escalate for entity' }); return; }
    await triageFinding(f.id, 'ESCALATED', null);
  } catch (e) { showToast({ kind: 'critical', title: 'Escalation failed', detail: String(e) }); }
}

async function openSTR(caseId) {
  const panel = document.getElementById('str-panel');
  panel.innerHTML = '<p class="muted">Loading STR draft…</p>';
  try {
    const report = await apiFetch(`/investigations/${encodeURIComponent(caseId)}/str`);
    panel.innerHTML = `
      <div class="card" style="padding:12px">
        <div class="card-head"><h3>STR Draft — ${caseId}</h3></div>
        <div class="muted" style="margin-bottom:8px">Generated: ${report.generated_at || 'n/a'} · Score: ${(report.score||0).toFixed ? report.score.toFixed(2) : report.score} (${report.classification||''})</div>
        <label class="muted">Suspected typology</label>
        <div class="muted" style="margin:4px 0 8px">${report.suspected_typology || 'n/a'}</div>
        <label class="muted">Officer determination</label>
        <select id="str-determination" class="filter" style="width:100%;margin:6px 0">
          <option value="">(select)</option>
          <option value="FILE_STR">File STR</option>
          <option value="ESCALATE_EDD">Escalate EDD</option>
          <option value="RESTRICT_EXIT">Restrict / Exit</option>
          <option value="NO_ACTION">No action (documented)</option>
        </select>
        <label class="muted">Suspicion rationale / control note (editable)</label>
        <textarea id="str-rationale" class="filter" style="width:100%;min-height:90px;margin:6px 0">${(report.officer_rationale) || (report.officer_edits?.slice(-1)[0]?.text) || (report.explanation?.summary || '')}</textarea>
        <div style="display:flex;gap:8px;justify-content:flex-end">
          <button class="icon-btn" style="width:auto;padding:0 10px" onclick="saveSTR('${caseId}')">Save edit</button>
          <a class="icon-btn" style="width:auto;padding:0 10px;text-decoration:none;display:inline-grid;place-items:center" href="/investigations/${encodeURIComponent(caseId)}/export.json?token=${encodeURIComponent(localStorage.getItem('aml-token')||'')}" target="_blank">Export JSON</a>
        </div>
        <div class="muted" style="margin-top:8px;font-size:11px">${report.disclaimer || ''}</div>
      </div>`;
  } catch (e) {
    panel.innerHTML = `<p class="muted">No STR draft available. Run pipeline to generate one.</p>`;
  }
}

async function saveSTR(caseId) {
  const text = document.getElementById('str-rationale').value;
  const determination = document.getElementById('str-determination')?.value || null;
  try {
    await apiFetch(`/investigations/${encodeURIComponent(caseId)}/str`, {
      method: 'PATCH',
      body: JSON.stringify({ section: 'suspicion_rationale', text, actor_comment: 'dashboard edit', officer_determination: determination, action_taken: determination || 'REVIEWED' })
    });
    showToast({ kind: 'info', title: 'STR draft updated', detail: caseId });
  } catch (e) { showToast({ kind: 'critical', title: 'Save failed', detail: String(e) }); }
}

// ---------- Charts ----------
let charts = {};
const state = { trends: null, risk: null, graph: null, alerts: [], entities: null, cases: [] };

function renderCharts(trends, risk, graph) {
  // Trend chart
  if (trends) {
    const c = charts.trend || (charts.trend = echarts.init($('#chart-trend')));
    const dark = document.documentElement.dataset.theme === 'dark';
    c.setOption({
      tooltip: { trigger: 'axis' },
      legend: { data: ['Transactions', 'Amount (MYR)', 'Alerts'], textStyle: { color: dark ? '#e6ebf2' : '#0f172a' } },
      grid: { left: 40, right: 60, top: 40, bottom: 30 },
      xAxis: {
        type: 'category', data: trends.labels,
        axisLabel: { color: dark ? '#8a93a6' : '#64748b', formatter: v => v.slice(5) },
        axisLine: { lineStyle: { color: dark ? '#232a3a' : '#e2e7f0' } }
      },
      yAxis: [
        { type: 'value', name: 'Count', axisLabel: { color: dark ? '#8a93a6' : '#64748b' }, splitLine: { lineStyle: { color: dark ? '#1a2030' : '#eef1f7' } } },
        { type: 'value', name: 'MYR', axisLabel: { color: dark ? '#8a93a6' : '#64748b' }, splitLine: { show: false } }
      ],
      series: [
        { name: 'Transactions', type: 'line', smooth: true, symbol: 'circle', symbolSize: 6,
          lineStyle: { width: 3, color: '#5b8cff' }, itemStyle: { color: '#5b8cff' },
          areaStyle: { opacity: .18, color: '#5b8cff' }, data: trends.counts },
        { name: 'Amount (MYR)', type: 'line', smooth: true, yAxisIndex: 1,
          lineStyle: { width: 2, color: '#7c5bff' }, itemStyle: { color: '#7c5bff' },
          areaStyle: { opacity: .12, color: '#7c5bff' }, data: trends.amounts },
        { name: 'Alerts', type: 'bar', yAxisIndex: 0, barWidth: 6,
          itemStyle: { color: '#ef4444', borderRadius: [3, 3, 0, 0] }, data: trends.alerts },
      ],
    });
  }

  // Risk distribution donut
  if (risk) {
    const c = charts.risk || (charts.risk = echarts.init($('#chart-risk')));
    const dark = document.documentElement.dataset.theme === 'dark';
    const colorMap = { HIGH: '#ef4444', MEDIUM: '#f59e0b', LOW: '#5b8cff', MINIMAL: '#64748b' };
    c.setOption({
      tooltip: { trigger: 'item' },
      series: [{
        type: 'pie', radius: ['45%', '70%'], avoidLabelOverlap: false,
        itemStyle: { borderRadius: 6, borderColor: dark ? '#11151f' : '#fff', borderWidth: 2 },
        label: { show: false }, labelLine: { show: false },
        data: risk.map(r => ({ ...r, itemStyle: { color: colorMap[r.name] } })),
      }],
    });
  }

  // Network graph
  if (graph) {
    const c = charts.network || (charts.network = echarts.init($('#chart-network')));
    const dark = document.documentElement.dataset.theme === 'dark';
    c.setOption({
      tooltip: {
        formatter: (p) => p.dataType === 'node'
          ? `<b>${p.data.label}</b><br/>${p.data.type} · risk ${(p.data.risk || 0).toFixed(2)}`
          : `${p.data.source} → ${p.data.target}<br/>${(p.data.value || 0).toFixed(2)}`
      },
      series: [{
        type: 'graph', layout: 'force', roam: true, draggable: true,
        force: { repulsion: 220, edgeLength: 120, gravity: 0.1 },
        label: { show: true, color: dark ? '#e6ebf2' : '#0f172a', fontSize: 11 },
        edgeSymbol: ['none', 'arrow'], edgeSymbolSize: 8,
        categories: [
          { name: 'Company', itemStyle: { color: '#5b8cff' } },
          { name: 'Account', itemStyle: { color: '#8a93a6' } },
        ],
        data: graph.nodes.map(n => ({
          name: n.id, label: n.label,
          value: n.risk,
          symbolSize: 20 + (n.risk * 40),
          itemStyle: { color: n.suspected ? '#ef4444' : riskColor(n.risk) },
          category: n.type === 'company' ? 0 : 1,
        })),
        links: graph.edges.map(e => ({
          source: e.source, target: e.target, value: e.amount,
          lineStyle: { width: Math.max(1, Math.log10(e.amount + 1) * 2),
                       color: 'source', curveness: 0.1, opacity: 0.6 },
        })),
      }],
    });
    c.off('click');
    c.on('click', (p) => { if (p.dataType === 'node') openEntity(p.name); });
  }
}
function initNetworkChart() {
  if (state.graph) {
    if (charts.network) charts.network.resize();
    renderCharts(null, null, state.graph);
  }
}

// ---------- Renderers ----------
function animateValue(el, target, decimals = 0) {
  const start = parseFloat(el.textContent) || 0;
  const dur = 600, t0 = performance.now();
  const step = (t) => {
    const k = Math.min((t - t0) / dur, 1);
    const v = start + (target - start) * (1 - Math.pow(1 - k, 3));
    el.textContent = decimals ? v.toFixed(decimals) : Math.round(v);
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function renderSummary(s) {
  const set = (k, v, dec = 0) => {
    const el = document.querySelector(`[data-kpi="${k}"]`);
    if (el && typeof v === 'number') animateValue(el, v, dec);
  };
  set('transactions_total', s.transactions_total);
  set('alerts_open', s.alerts_open);
  set('avg_risk', s.avg_risk, 2);
  set('cases_open', s.cases_open);
  set('alerts_untriaged', s.alerts_untriaged ?? 0);
  set('high_risk_entities', s.high_risk_entities ?? 0);
  $('#alert-count').textContent = s.alerts_open;
  const d = document.querySelector('[data-delta="transactions"]');
  if (d) d.textContent = s.delta_transactions >= 0
    ? `▲ ${s.delta_transactions} vs prev 24h`
    : `▼ ${Math.abs(s.delta_transactions)} vs prev 24h`;
}

function renderSparks(trends) {
  if (!trends) return;
  const s1 = document.querySelector('[data-spark="counts"]');
  const s2 = document.querySelector('[data-spark="alerts"]');
  const s3 = document.querySelector('[data-spark="amounts"]');
  if (s1) s1.outerHTML = sparkline(trends.counts, 'counts');
  if (s2) s2.outerHTML = sparkline(trends.alerts, 'alerts');
  if (s3) s3.outerHTML = sparkline(trends.amounts, 'amounts');
  $('#trend-range').textContent = `${trends.labels[0]} → ${trends.labels.at(-1)}`;
}

function renderInsights(items) {
  $('#insights').innerHTML = items.map(i => `
    <li data-sev="${i.severity}">
      <div class="title">${i.title}</div>
      <div class="detail">${i.detail}</div>
    </li>
  `).join('');
}

function renderTopEntities(entities) {
  $('#top-entities').innerHTML = entities.map(e => `
    <li data-entity="${e.entity_id}">
      <span>${e.name}${e.suspected ? ' <span class="pill suspect">SUSPECT</span>' : ''}</span>
      <span class="pill ${e.classification}">${e.score.toFixed(2)}</span>
    </li>
  `).join('');
  $$('#top-entities li').forEach(li => li.onclick = () => openEntity(li.dataset.entity));
}

function renderAlerts(alerts) {
  const feed = $('#alert-feed');
  feed.innerHTML = alerts.map(a => `
    <li data-entity="${a.entity_id || ''}">
      <div>
        <div><b>${a.rule_id}</b> <span class="muted">${a.transaction_id || ''}</span></div>
        <div class="muted" style="font-size:11px">${a.entity_id || '—'}</div>
      </div>
      <span class="pill LOW">REVIEW</span>
    </li>
  `).join('');
  $$('#alert-feed li').forEach(li => li.onclick = () => {
    if (li.dataset.entity) openEntity(li.dataset.entity);
  });
}

function renderMules(mules) {
  const el = document.getElementById('mule-list');
  if (!el) return;
  el.innerHTML = (mules || []).slice(0, 8).map(m => `
    <li data-entity="${m.account_id}">
      <span>${m.account_id} <span class="muted">fan-in ${m.fan_in}</span></span>
      <span class="pill ${m.mule_score >= 0.75 ? 'HIGH' : m.mule_score >= 0.5 ? 'MEDIUM' : 'LOW'}">${m.mule_score.toFixed(2)}</span>
    </li>`).join('') || '<li class="muted">no mule indicators</li>';
  $$('#mule-list li[data-entity]').forEach(li => li.onclick = () => openEntity(li.dataset.entity));
}
function renderStructs(structs) {
  const el = document.getElementById('struct-list');
  if (!el) return;
  el.innerHTML = (structs || []).slice(0, 8).map(s => `
    <li><span>${s.account_id}</span><span class="muted">${s.txn_count}× below ${s.threshold}</span></li>
  `).join('') || '<li class="muted">no structuring events</li>';
}
function renderFunnel(funnel) {
  const f = document.getElementById('kpi-filed'); if (f) f.textContent = funnel?.filed ?? 0;
  const p = document.getElementById('kpi-prosecuted'); if (p) p.textContent = funnel?.prosecuted ?? 0;
}
function renderEdd(edd) {
  const b = document.getElementById('kpi-blocked'); if (b) b.textContent = edd?.by_action?.BLOCK ?? 0;
}

function renderCases(cases, filter = '') {
  const list = cases.filter(c => !filter || c.entity_id?.toLowerCase().includes(filter.toLowerCase()));
  $('#case-list').innerHTML = list.map(c => `
    <li data-entity="${c.entity_id}">
      <div><b>${c.case_id}</b> <span class="muted">${c.entity_id}</span></div>
      <span class="pill ${c.status === 'CLOSED' ? 'MINIMAL' : 'MEDIUM'}">${c.status}</span>
    </li>
  `).join('') || '<li class="muted">no cases</li>';
  $$('#case-list li[data-entity]').forEach(li => li.onclick = () => openEntity(li.dataset.entity));
}
$('#case-filter').oninput = (e) => renderCases(state.cases || [], e.target.value);

// ---------- Live stream (SSE) ----------
let es = null;
function connectStream() {
  if (es) es.close();
  const token = localStorage.getItem('aml-token');
  if (!token) { showLogin(); return; }
  es = new EventSource(`/api/dashboard/stream?token=${encodeURIComponent(token)}`);
  const status = $('#feed-status');
  es.onopen = () => { if (status) status.textContent = 'live'; };
  es.onerror = () => { if (status) status.textContent = 'reconnecting…'; };
  es.addEventListener('init', (e) => {
    try { renderSummary(JSON.parse(e.data)); } catch {}
  });
  es.addEventListener('finding', (e) => {
    const f = JSON.parse(e.data);
    showToast({ kind: 'warning', title: `New ${f.rule_id} alert`,
                detail: f.entity_id || f.transaction_id });
    state.alerts.unshift(f);
    renderAlerts(state.alerts.slice(0, 20));
  });
  es.addEventListener('tick', (e) => {
    try { renderSummary(JSON.parse(e.data)); } catch {}
  });
}

// ---------- Auth ----------
function showLogin() {
  let m = document.getElementById('login-modal');
  if (m) { m.style.display = 'flex'; return; }
  m = document.createElement('div');
  m.id = 'login-modal';
  m.style.cssText = 'position:fixed;inset:0;display:flex;align-items:center;justify-content:center;background:rgba(0,0,0,.6);z-index:300;';
  m.innerHTML = `
    <div style="background:var(--surface);border:1px solid var(--border);padding:24px;border-radius:14px;min-width:320px;box-shadow:var(--shadow)">
      <h3 style="margin:0 0 12px">Sign in</h3>
      <p class="muted" style="margin:0 0 12px">Use your AML analyst account.</p>
      <input id="login-user" placeholder="username" class="filter" style="width:100%;margin-bottom:8px"/>
      <input id="login-pass" placeholder="password" type="password" class="filter" style="width:100%;margin-bottom:12px"/>
      <div style="display:flex;gap:8px;justify-content:flex-end">
        <button class="icon-btn" id="login-bootstrap" title="Bootstrap admin" style="width:auto;padding:0 10px">Bootstrap</button>
        <button class="icon-btn" id="login-submit" style="width:auto;padding:0 12px;background:var(--accent);color:white;border-color:var(--accent)">Sign in</button>
      </div>
      <div id="login-msg" class="muted" style="margin-top:8px;min-height:18px"></div>
    </div>`;
  document.body.appendChild(m);
  document.getElementById('login-submit').onclick = doLogin;
  document.getElementById('login-bootstrap').onclick = doBootstrap;
}
async function doLogin() {
  const username = document.getElementById('login-user').value;
  const password = document.getElementById('login-pass').value;
  const msg = document.getElementById('login-msg');
  try {
    const r = await fetch('/auth/login', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({username,password})});
    const d = await r.json();
    if (!r.ok) { msg.textContent = d.detail || 'login failed'; return; }
    localStorage.setItem('aml-token', d.access_token);
    localStorage.setItem('aml-user', username);
    document.getElementById('login-modal').style.display = 'none';
    refreshAll(); connectStream();
  } catch(e) { msg.textContent = String(e); }
}
async function doBootstrap() {
  const username = document.getElementById('login-user').value || 'admin';
  const password = document.getElementById('login-pass').value || 'admin123';
  const msg = document.getElementById('login-msg');
  const r = await fetch('/auth/bootstrap', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({username,password})});
  const d = await r.json();
  msg.textContent = r.ok ? (d.reset ? 'Password reset. Now sign in.' : 'Bootstrapped. Now sign in.') : (d.detail || 'bootstrap failed');
}

// ---------- Bootstrap ----------
async function refreshAll() {
  try {
    const [summary, trends, risk, top, alerts, insights, graph, cases, mules, structs, funnel, edd] = await Promise.all([
      API.summary(), API.trends(), API.risk(), API.top(),
      API.alerts(), API.insights(), API.graph(), API.cases(),
      API.mules(), API.structs(), API.funnel(), API.edd(),
    ]);
    state.trends = trends; state.risk = risk; state.graph = graph;
    state.alerts = alerts; state.cases = cases;
    renderSummary(summary);
    renderSparks(trends);
    renderInsights(insights);
    renderTopEntities(top);
    renderAlerts(alerts);
    renderCases(cases);
    renderMules(mules);
    renderStructs(structs);
    renderFunnel(funnel);
    renderEdd(edd);
    renderCharts(trends, risk, graph);
  } catch (e) {
    console.error(e);
    showToast({ kind: 'critical', title: 'Failed to load dashboard', detail: String(e) });
  }
}

$('#refresh').onclick = refreshAll;
$('#bell').onclick = () => activateTab('alerts');

window.addEventListener('resize', () => {
  Object.values(charts).forEach(c => c && c.resize());
});

themeInit();
renderCmdList();
if (localStorage.getItem('aml-token')) {
  refreshAll();
  connectStream();
} else {
  showLogin();
}
setInterval(() => { if (localStorage.getItem('aml-token')) refreshAll(); }, 30000);
