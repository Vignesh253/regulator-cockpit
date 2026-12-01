// ════════════════════════════════════════════════════════════
// RegulatorAI V2 — Custom Glassmorphic App Controller
// ════════════════════════════════════════════════════════════

document.addEventListener('DOMContentLoaded', () => {
  // Initialize Parallax and Tilts
  initTilt('.metric-card');
  initTilt('.member-card');
  initTilt('.glass-card');
  
  // Check login status
  checkLoginStatus();
  
  // Set up calculations & lists
  calcPenalty();
  renderAudit();
  filterThreats('all');
  loadScanHistory();
  loadSchedulerConfig();
});
// ── 2D LIVE PIXEL GRID BACKGROUND ──
const canvas = document.getElementById('starfield');
const ctx = canvas.getContext('2d');

let W, H, cells = [], frame = 0;
const PS = 14; // pixel size — increase for bigger pixels

const PALETTE = [
  [8,  16,  60], [12, 28,  90], [18, 40, 130],
  [26, 62, 200], [40, 85, 220], [55,105, 240],
  [5,  12,  45], [15, 35, 110], [30, 70, 180],
  [70,120, 255], [10, 22,  75], [20, 50, 150],
];

let mouseX = -9999, mouseY = -9999;

function resize() {
  W = canvas.width  = window.innerWidth;
  H = canvas.height = window.innerHeight;
  buildCells();
}

function buildCells() {
  cells = [];
  const cols = Math.ceil(W / PS) + 1;
  const rows = Math.ceil(H / PS) + 1;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const col = PALETTE[Math.floor(Math.random() * PALETTE.length)];
      cells.push({
        x: c * PS, y: r * PS,
        r: col[0], g: col[1], b: col[2],
        tr: col[0], tg: col[1], tb: col[2],
        a: Math.random() * 0.2,
        targetA: Math.random() * 0.28,
        speed: 0.004 + Math.random() * 0.008,
        phase: Math.random() * Math.PI * 2,
        changePr: 0.0012 + Math.random() * 0.001,
      });
    }
  }
}

function draw() {
  ctx.clearRect(0, 0, W, H);
  frame++;

  // drifting wave origin
  const wox = W * 0.5 + Math.sin(frame * 0.003) * W * 0.3;
  const woy = H * 0.5 + Math.cos(frame * 0.004) * H * 0.3;

  cells.forEach(p => {
    const dx = p.x - wox, dy = p.y - woy;
    const dist = Math.sqrt(dx*dx + dy*dy);
    const waveFactor = Math.sin(dist * 0.012 - frame * 0.04 + p.phase) * 0.5 + 0.5;

    // mouse glow radius
    const mdx = p.x - mouseX, mdy = p.y - mouseY;
    const mDist = Math.sqrt(mdx*mdx + mdy*mdy);
    const mouseInfluence = Math.max(0, 1 - mDist / 180);

    p.a += (p.targetA - p.a) * p.speed;

    if (Math.random() < p.changePr) {
      const nc = PALETTE[Math.floor(Math.random() * PALETTE.length)];
      p.tr = nc[0]; p.tg = nc[1]; p.tb = nc[2];
      p.targetA = 0.05 + Math.random() * 0.3;
    }
    p.r += (p.tr - p.r) * 0.03;
    p.g += (p.tg - p.g) * 0.03;
    p.b += (p.tb - p.b) * 0.03;

    let finalA = Math.min(p.a * (0.4 + waveFactor * 0.6) + mouseInfluence * 0.55, 1);
    if (finalA < 0.01) return;

    let R = p.r, G = p.g, B = p.b;
    if (mouseInfluence > 0.05) {
      const boost = mouseInfluence * 80;
      R = Math.min(255, R + boost);
      G = Math.min(255, G + boost * 0.6);
      B = Math.min(255, B + boost * 0.3);
    }

    ctx.fillStyle = `rgba(${R|0},${G|0},${B|0},${finalA.toFixed(3)})`;
    ctx.fillRect(p.x, p.y, PS - 1, PS - 1);
  });

  requestAnimationFrame(draw);
}

window.addEventListener('resize', resize);
window.addEventListener('mousemove', e => { mouseX = e.clientX; mouseY = e.clientY; });
window.addEventListener('mouseleave', () => { mouseX = -9999; mouseY = -9999; });

resize();
draw();


// ── 3D MOUSE PARALLAX & TILT ──
function initTilt(selector) {
  document.querySelectorAll(selector).forEach(card => {
    card.addEventListener('mousemove', e => {
      const r = card.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const y = (e.clientY - r.top) / r.height - 0.5;
      card.style.transform = `perspective(800px) rotateX(${-y * 8}deg) rotateY(${x * 8}deg) translateY(-4px) scale(1.01)`;
      card.style.boxShadow = `${-x * 20}px ${-y * 20}px 60px rgba(0,0,0,0.5), 0 0 40px rgba(64, 112, 255,${Math.abs(x) * 0.2 + Math.abs(y) * 0.2 + 0.05})`;
    });
    card.addEventListener('mouseleave', () => {
      card.style.transform = '';
      card.style.boxShadow = '';
    });
  });
}

// ── PAGE NAVIGATION ──
window.showPage = function(id, el) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.getElementById('page-' + id).classList.add('active');
  if (el) el.classList.add('active');
  
  const titles = {
    scanner: 'Compliance Scanner',
    threats: 'Threat Alignment',
    results: 'Scan Results',
    gantt: 'Gantt Timeline',
    penalty: 'Penalty Calculator',
    scheduler: 'Automated Scheduler',
    team: 'Team & Planner',
    audit: 'Audit Trail'
  };
  const crumbs = {
    scanner: 'Configure & Run',
    threats: 'Vote · Confirm · Assign',
    results: 'Analysis Dashboard',
    gantt: 'Remediation Roadmap',
    penalty: 'Fine Exposure Estimator',
    scheduler: 'Recurring Background Scans',
    team: 'Workload & Calendar',
    audit: 'Activity Log'
  };
  
  document.getElementById('topbarTitle').textContent = titles[id] || id;
  document.getElementById('topbarCrumb').textContent = crumbs[id] || id;
  
  if (id === 'gantt') renderGantt();
  if (id === 'penalty') calcPenalty();
  if (id === 'audit') renderAudit();
  if (id === 'scheduler') loadSchedulerConfig();
};

window.togglePill = function(el) {
  el.classList.toggle('on');
  const checkbox = el.querySelector('input');
  if (checkbox) {
    checkbox.checked = el.classList.contains('on');
  }
};

window.toggleJira = function(el) {
  el.classList.toggle('on');
  const ex = document.getElementById('jira-extras');
  ex.style.opacity = el.classList.contains('on') ? '1' : '0.35';
  ex.style.pointerEvents = el.classList.contains('on') ? 'auto' : 'none';
};

// ── STATE ──
window.currentAnalysisState = null;
window.currentScanResults = null;
window.selectedProductName = null;
let loaderInterval = null;
const agentIds = ['0', '1', '2', '3', '4', '5'];
let addedProducts = [];

// ── DYNAMIC PRODUCT LIST BUILDER ──
window.addProductItem = function() {
  const nameInput = document.getElementById('f-product');
  const catInput = document.getElementById('f-category');
  const descInput = document.getElementById('f-description');
  
  const name = nameInput.value.trim();
  const category = catInput.value;
  const description = descInput.value.trim();
  
  // Get all checked data types
  const data_types = Array.from(document.querySelectorAll('#product-data-types-checks input[name="data_types"]:checked')).map(cb => cb.value);
  
  if (!name) {
    alert('Please enter a product name.');
    return;
  }
  
  addedProducts.push({
    product_name: name,
    category: category,
    description: description,
    data_types: data_types
  });
  
  // Clear input fields
  nameInput.value = '';
  descInput.value = '';
  document.querySelectorAll('#product-data-types-checks input[name="data_types"]').forEach(cb => {
    cb.checked = false;
    cb.parentElement.classList.remove('on');
  });
  
  renderAddedProducts();
  addAuditEntry('create', 'You', `Added product ${name} (${category}) to scan queue`, 'just now');
};

window.deleteProductItem = function(index) {
  const p = addedProducts[index];
  addedProducts.splice(index, 1);
  renderAddedProducts();
  if (p) {
    addAuditEntry('flag', 'You', `Removed product ${p.product_name} from queue`, 'just now');
  }
};

function renderAddedProducts() {
  const container = document.getElementById('added-products-list');
  const countSpan = document.getElementById('added-count');
  countSpan.textContent = addedProducts.length;
  
  if (addedProducts.length === 0) {
    container.innerHTML = `<div style="font-size: 0.72rem; color: var(--text3); text-align: center; padding: 10px; border: 1px dashed var(--border); border-radius: var(--r);">No products added yet.</div>`;
    return;
  }
  
  container.innerHTML = addedProducts.map((p, idx) => `
    <div style="display:flex; justify-content:space-between; align-items:center; background:rgba(255,255,255,0.02); border:1px solid rgba(64,112,255,0.1); padding:0.4rem 0.6rem; border-radius:var(--r);">
      <div>
        <div style="font-size:0.75rem; font-weight:700; color:var(--text);">${p.product_name}</div>
        <div style="font-size:0.63rem; color:var(--text3); text-transform:uppercase; letter-spacing:0.05em;">${p.category}</div>
      </div>
      <button class="btn btn-danger btn-xs" onclick="deleteProductItem(${idx})" style="padding: 0.15rem 0.4rem;">✕</button>
    </div>
  `).join('');
}

// ── COMPLIANCE SCAN OPERATION ──
window.startScan = async function() {
  const btn = document.getElementById('scanBtn');
  const steps = document.querySelectorAll('.pipeline-step');
  const details = [
    'Fetching live regulatory feeds from EUR-Lex, FinCEN, FCA...',
    'Classifying obligations against product fingerprint...',
    'Scoring risk across selected jurisdictions...',
    'Running cross-border conflict analysis...',
    'Generating resolution strategies...',
    'Drafting CCO compliance action plan...'
  ];
  
  // Auto-add current form inputs if product name is present and list is empty
  if (addedProducts.length === 0) {
    const nameVal = document.getElementById('f-product').value.trim();
    if (nameVal) {
      addProductItem();
    } else {
      alert('Please add at least one product to the scan list.');
      return;
    }
  }
  
  const regions = Array.from(document.querySelectorAll('input[name="regions"]:checked')).map(cb => cb.value);
  const search_live_web = document.getElementById('search_live_web').classList.contains('on');
  const auto_raise_jira = document.getElementById('auto_raise_jira').classList.contains('on');
  const jira_raise_threshold = parseInt(document.getElementById('jira_raise_threshold').value, 10);
  const jira_assignee_name = document.getElementById('jira_assignee_name').value.trim();
  const jira_assignee_email = document.getElementById('jira_assignee_email').value.trim();

  if (regions.length === 0) {
    alert('Please select at least one jurisdiction.');
    return;
  }

  const payload = {
    products: addedProducts,
    regions: regions,
    auto_raise_jira: auto_raise_jira,
    jira_raise_threshold: jira_raise_threshold,
    jira_assignee_name: jira_assignee_name || null,
    jira_assignee_email: jira_assignee_email || null,
    search_live_web: search_live_web
  };

  btn.disabled = true; 
  btn.textContent = 'Scanning...';
  
  const statusDot = document.getElementById('statusDot');
  const statusText = document.getElementById('statusText');
  statusDot.className = 'status-dot running';
  statusText.textContent = `Scanning ${addedProducts.length} product(s)`;

  // Reset progress steps
  steps.forEach(s => {
    s.className = 'pipeline-step';
    const b = s.querySelector('.step-badge'); 
    b.className = 'step-badge'; 
    b.textContent = parseInt(s.dataset.step, 10) + 1;
    s.querySelector('.step-tag').className = 'step-tag idle'; 
    s.querySelector('.step-tag').textContent = 'Idle';
  });

  // Start animated pipeline trace simulation
  let currentIdx = 0;
  steps[0].className = 'pipeline-step running';
  steps[0].querySelector('.step-badge').className = 'step-badge running';
  steps[0].querySelector('.step-badge').textContent = '⟳';
  steps[0].querySelector('.step-tag').className = 'step-tag running';
  steps[0].querySelector('.step-tag').textContent = 'Running';
  
  loaderInterval = setInterval(() => {
    if (currentIdx < steps.length - 1) {
      const currentEl = steps[currentIdx];
      currentEl.className = 'pipeline-step done';
      const cb = currentEl.querySelector('.step-badge');
      cb.className = 'step-badge done';
      cb.textContent = '✓';
      currentEl.querySelector('.step-tag').className = 'step-tag done';
      currentEl.querySelector('.step-tag').textContent = 'Done';
      
      currentIdx++;
      const nextEl = steps[currentIdx];
      nextEl.className = 'pipeline-step running';
      const nb = nextEl.querySelector('.step-badge');
      nb.className = 'step-badge running';
      nb.textContent = '⟳';
      nextEl.querySelector('.step-detail').textContent = details[currentIdx];
      nextEl.querySelector('.step-tag').className = 'step-tag running';
      nextEl.querySelector('.step-tag').textContent = 'Running';
    }
  }, 2200);

  try {
    const response = await fetch('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    if (!response.ok) {
      // The server may return a JSON error ({"detail": "..."}) or, if an
      // unhandled exception slips past the backend's error handler, a plain
      // text body. Read as text first and only parse as JSON if it looks
      // like JSON, so we always surface a readable message instead of a
      // JSON-parse error.
      const rawText = await response.text();
      let message = rawText;
      try {
        const errData = JSON.parse(rawText);
        message = errData.detail || message;
      } catch (_) {
        // rawText wasn't JSON — fall back to it (or a generic message) as-is
        message = rawText || `Compliance scan failed (HTTP ${response.status}).`;
      }
      throw new Error(message);
    }

    const data = await response.json();
    window.currentAnalysisState = data;
    window.currentScanResults = data.products;

    clearInterval(loaderInterval);
    
    // Complete remaining steps visually
    steps.forEach(s => {
      s.className = 'pipeline-step done';
      const b = s.querySelector('.step-badge');
      b.className = 'step-badge done';
      b.textContent = '✓';
      s.querySelector('.step-tag').className = 'step-tag done';
      s.querySelector('.step-tag').textContent = 'Done';
    });

    statusDot.className = 'status-dot';
    statusText.textContent = 'Scan complete';
    document.getElementById('threat-badge').style.display = 'inline';
    
    // Populate dropdown
    const select = document.getElementById('results-product-select');
    const productNames = Object.keys(data.products);
    select.innerHTML = productNames.map(name => `<option value="${name}">${name}</option>`).join('');

    // Enable Chat
    document.getElementById('chatInput').disabled = false;
    document.getElementById('chatSend').disabled = false;

    addAuditEntry('create', 'System', `Scan completed for ${productNames.length} products — risk score: ${data.overall_severity}`, 'just now');

    // Populate UI
    if (productNames.length > 0) {
      changeResultsProduct(productNames[0]);
    }
    syncThreatsWithScan(data.products);
    loadScanHistory(); // Reload past scans grid
    
    // Clear added products queue
    addedProducts = [];
    renderAddedProducts();

    // Automatically transition button to direct view results
    btn.disabled = false;
    btn.innerHTML = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg> View Scan Results →';
    btn.onclick = () => showPage('results', document.querySelector('.nav-item[onclick*="results"]'));

  } catch (error) {
    console.error(error);
    alert(`Error during scan: ${error.message}`);
    clearInterval(loaderInterval);
    statusDot.className = 'status-dot idle';
    statusText.textContent = 'Scan failed';
    btn.disabled = false;
    btn.textContent = 'Run Compliance Scan';
  }
};

// ── CHANGE PRODUCT VIEW IN RESULTS ──
window.changeResultsProduct = function(productName) {
  window.selectedProductName = productName;
  if (!window.currentScanResults || !window.currentScanResults[productName]) return;
  
  const data = window.currentScanResults[productName];
  window.currentAnalysisState = data;
  const productScoreObj = data.impact_scores.find(s => s.product === productName);
  const riskScore = productScoreObj ? productScoreObj.risk_score : 5;

  // Render Risk score ring
  document.getElementById('risk-score-display').textContent = riskScore;
  const severity = data.severity || 'MEDIUM';
  const severityBadge = document.getElementById('risk-severity-badge');
  severityBadge.textContent = severity;
  severityBadge.className = 'holoring-label';
  
  // Set stroke color based on severity
  const ring2 = document.querySelector('.ring2 circle');
  if (ring2) {
    let color = 'var(--yellow)';
    if (riskScore >= 7) color = 'var(--orange)';
    if (riskScore >= 9) color = 'var(--critical)';
    if (riskScore <= 3) color = 'var(--green)';
    ring2.style.stroke = color;
  }

  // Set metadata details
  document.getElementById('res-reg-title').textContent = data.regulation.title || 'Regulatory Policy';
  document.getElementById('res-reg-juris').textContent = data.regulation.jurisdiction || 'GLOBAL';
  document.getElementById('res-reg-law').textContent = data.regulation.law_name || 'Standard';

  // Slack state
  const slackVal = document.getElementById('slack-status-val');
  const slackDot = document.getElementById('slack-dot');
  if (data.slack_sent) {
    slackVal.textContent = 'Sent';
    slackDot.className = 'int-dot green';
  } else {
    slackVal.textContent = 'Failed';
    slackDot.className = 'int-dot red';
  }

  // Jira status
  updateJiraStatusElement(data.jira_key);

  // Overview Tab
  let overviewContent = '';
  if (productScoreObj && productScoreObj.assessment) {
    overviewContent = productScoreObj.assessment
      .replace(/RISK_SCORE:.*\n/g, '')
      .replace(/PRIORITY:.*\n/g, '');
  } else {
    overviewContent = `The product "${productName}" has been analyzed against ${data.regulation.title}. See the Obligations and Conflicts tabs for detailed findings.`;
  }
  document.getElementById('overview-assessment-text').innerHTML = formatMarkdownToHTML(overviewContent);

  // PDF Download Link
  const pdfSection = document.getElementById('pdf-download-section');
  const pdfLink = document.getElementById('pdf-download-link');
  if (data.pdf_report) {
    pdfLink.href = data.pdf_report;
    pdfSection.classList.remove('hidden');
  } else {
    pdfSection.classList.add('hidden');
  }

  // Obligations Tab
  const obligations = data.obligations || [];
  document.getElementById('count-obs').textContent = obligations.length;
  const obligationsBody = document.getElementById('obligations-table-body');
  obligationsBody.innerHTML = '';

  if (obligations.length === 0) {
    obligationsBody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--text3);padding:24px;">No obligations extracted.</td></tr>`;
  } else {
    obligations.forEach(ob => {
      const tr = document.createElement('tr');

      const tdTopic = document.createElement('td');
      tdTopic.className = 'mono';
      tdTopic.style.color = 'var(--blue2)';
      tdTopic.textContent = ob.topic || 'compliance';
      tr.appendChild(tdTopic);

      const obSev = (ob.severity || 'medium').toLowerCase();
      const tdSeverity = document.createElement('td');
      tdSeverity.innerHTML = `<span class="sev sev-${obSev.slice(0,4)}">${obSev.toUpperCase()}</span>`;
      tr.appendChild(tdSeverity);

      const tdDeadline = document.createElement('td');
      tdDeadline.innerHTML = `<span class="deadline-tag">${(ob.deadline || 'unspecified').replace('_', ' ')}</span>`;
      tr.appendChild(tdDeadline);

      const tdText = document.createElement('td');
      tdText.className = 'rule-cell';
      tdText.textContent = ob.rule_text || ob;
      tr.appendChild(tdText);

      const tdAction = document.createElement('td');
      const assignBtn = document.createElement('button');
      assignBtn.className = 'btn btn-ghost btn-sm';
      assignBtn.textContent = 'Assign';
      assignBtn.addEventListener('click', () => {
        openJiraModal(`[${productName}] ${ob.rule_text || ob}`, ob.topic || 'dpo');
      });
      tdAction.appendChild(assignBtn);
      tr.appendChild(tdAction);

      obligationsBody.appendChild(tr);
    });
  }

  // Conflicts Tab
  const conflicts = data.conflicts || [];
  document.getElementById('count-conflicts').textContent = conflicts.length;
  const conflictsContainer = document.getElementById('conflicts-container');
  conflictsContainer.innerHTML = '';

  if (conflicts.length === 0) {
    conflictsContainer.innerHTML = `
      <div style="text-align:center;padding:24px;color:var(--text3);">
        No cross-border regulatory conflicts detected.
      </div>`;
  } else {
    conflicts.forEach(c => {
      const matchedRes = data.resolutions.find(r => r.conflict_topic === c.topic);
      const resText = matchedRes ? matchedRes.resolution_text : 'Resolution path details pending...';

      const card = document.createElement('div');
      card.className = 'conflict-card';
      card.innerHTML = `
        <div class="conflict-header">
          <div style="display:flex;align-items:center;gap:.55rem;">
            <span class="jur-chip">${c.jurisdiction_a}</span>
            <span class="vs-label">vs</span>
            <span class="jur-chip">${c.jurisdiction_b}</span>
          </div>
          <span class="conflict-type">${c.conflict_type || 'contradiction'}</span>
        </div>
        <div class="conflict-topic">${c.topic}</div>
        <div class="conflict-section-label">Explanation</div>
        <div class="conflict-text">${c.explanation}</div>
        ${c.business_impact ? `
          <div class="conflict-section-label" style="margin-top:.6rem;">Business Impact</div>
          <div class="conflict-text">${c.business_impact}</div>` : ''}
        <div class="resolution-box">
          <div class="conflict-section-label" style="color:var(--green);margin-bottom:.4rem;">Resolution Path</div>
          <p>${resText.replace(/\n/g, '<br>')}</p>
        </div>`;
      conflictsContainer.appendChild(card);
    });
  }

  // Action Plan Tab
  const actionPlanText = document.getElementById('action-plan-text');
  let rawPlan = data.action_plan?.text || data.report_text || 'Action plan not yet generated.';
  actionPlanText.innerHTML = formatMarkdownToHTML(rawPlan);

  // Explainability Trace Tab
  renderExplainability(data);

  // Store context for grounded chat
  window.latestContextReport = data.action_plan?.text || data.report_text || '';
  document.getElementById('chatSubLabel').textContent = `${productName} · AI context loaded`;
};

// ── UPDATE JIRA BINDINGS ──
function updateJiraStatusElement(jiraKey) {
  const jiraStatus = document.getElementById('jira-ticket-status');
  const jiraDot = document.getElementById('jira-dot');
  const actionArea = document.getElementById('action-buttons-area');
  actionArea.innerHTML = '';

  if (jiraKey && jiraKey !== 'N/A') {
    jiraStatus.textContent = jiraKey;
    jiraDot.className = 'int-dot green';

    const openBtn = document.createElement('button');
    openBtn.className = 'btn btn-primary btn-sm btn-full';
    openBtn.textContent = `Open ${jiraKey} ↗`;
    openBtn.addEventListener('click', () => {
      window.open(`https://vignesh45101.atlassian.net/browse/${jiraKey}`, '_blank');
    });
    actionArea.appendChild(openBtn);
  } else {
    jiraStatus.textContent = 'None created';
    jiraDot.className = 'int-dot yellow';

    const raiseBtn = document.createElement('button');
    raiseBtn.className = 'btn btn-ghost btn-sm btn-full';
    raiseBtn.textContent = 'Raise Jira Ticket';
    raiseBtn.addEventListener('click', () => {
      openJiraModal(window.latestContextReport ? 'Action Plan Compliance Task' : 'Product Compliance Review', 'dpo');
    });
    actionArea.appendChild(raiseBtn);
  }
}

// ── SYNC THREATS ──
function syncThreatsWithScan(resultsData) {
  threats.length = 0; // Clear static threats
  let idx = 0;
  
  for (const [prodName, data] of Object.entries(resultsData)) {
    const obligations = data.obligations || [];
    obligations.forEach(ob => {
      const obTopic = ob.topic || 'cybersecurity';
      const suggestedRole = obTopic.includes('aml') ? 'dpo' : obTopic.includes('privacy') ? 'privacy' : obTopic.includes('infra') ? 'infra' : 'security';
      threats.push({
        id: idx++,
        sev: ob.severity === 'critical' ? 'crit' : ob.severity === 'high' ? 'high' : ob.severity === 'medium' ? 'med' : 'low',
        sevLabel: (ob.severity || 'MEDIUM').toUpperCase(),
        topic: obTopic,
        title: `[${prodName}] ${ob.topic ? `Compliance Gap: ${ob.topic}` : 'Requirement'}`,
        desc: ob.rule_text || ob,
        deadline: ob.deadline || 'ongoing',
        role: suggestedRole,
        votes: 0,
        confirmed: false,
        assignee: null,
        framework: ob.regulation_type || data.regulation.law_name || 'Standard'
      });
    });
  }

  document.getElementById('threat-badge').textContent = threats.length;
  renderThreats();
}

// ── LOAD SCAN HISTORY DATABASE ──
window.loadScanHistory = async function() {
  const container = document.getElementById('history-scans-body');
  try {
    const response = await fetch('/api/history');
    if (!response.ok) throw new Error('Failed to fetch scan history.');
    const history = await response.json();
    
    if (!history || history.length === 0) {
      container.innerHTML = `<tr><td colspan="5" style="text-align:center;padding:2rem;color:var(--text3);">No past scans loaded. Run a scan to build history.</td></tr>`;
      return;
    }
    
    container.innerHTML = history.map((entry, idx) => {
      const dateStr = entry.timestamp ? new Date(entry.timestamp).toLocaleString() : 'Unknown Date';
      const resultsObj = entry.results || {};
      const resultsKeys = Object.keys(resultsObj);
      const productNames = resultsKeys.length > 0 ? resultsKeys.join(', ') : 'No Products';
      const regionsStr = (entry.input_data && entry.input_data.regions) ? entry.input_data.regions.join(', ') : 'None';
      
      const firstProduct = resultsKeys[0];
      const overallSeverity = (firstProduct && resultsObj[firstProduct]) ? resultsObj[firstProduct].severity || 'MEDIUM' : 'MEDIUM';
      const severityClass = overallSeverity.toLowerCase().slice(0, 4);
      
      if (!window.loadedHistoryScans) window.loadedHistoryScans = {};
      window.loadedHistoryScans[entry.id] = entry;
      
      return `
        <tr>
          <td class="mono" style="font-size:0.75rem;">${dateStr}</td>
          <td class="mono">${regionsStr}</td>
          <td><strong>${productNames}</strong></td>
          <td><span class="sev sev-${severityClass}">${overallSeverity.toUpperCase()}</span></td>
          <td>
            <button class="btn btn-ghost btn-xs" onclick="loadHistoryScan('${entry.id}')">Load Results ↗</button>
          </td>
        </tr>
      `;
    }).join('');

    // Quietly restore the latest scan state so the dashboard doesn't appear blank after login/refresh
    if (history.length > 0 && !window.currentScanResults) {
      window.restoreHistoryScan(history[0].id, true);
    }
  } catch (error) {
    console.error('Error loading history:', error);
    container.innerHTML = `<tr><td colspan="5" style="text-align:center;padding:2rem;color:var(--critical);">Failed to load history from database.</td></tr>`;
  }
};

window.restoreHistoryScan = function(scanId, silent = false) {
  const entry = window.loadedHistoryScans?.[scanId];
  if (!entry) return;
  
  window.currentScanResults = entry.results;
  window.currentAnalysisState = entry.results[Object.keys(entry.results)[0]]; // Keep backward compatible state
  
  // Populate dropdown
  const select = document.getElementById('results-product-select');
  if (select) {
    const productNames = Object.keys(entry.results);
    select.innerHTML = productNames.map(name => `<option value="${name}">${name}</option>`).join('');
  }
  
  // Render results for first product
  const productNames = Object.keys(entry.results);
  if (productNames.length > 0) {
    changeResultsProduct(productNames[0]);
  }
  
  // Sync threats
  syncThreatsWithScan(entry.results);
  
  // Enable chat
  document.getElementById('chatInput').disabled = false;
  document.getElementById('chatSend').disabled = false;
  
  if (!silent) {
    // Show results page
    showPage('results', document.querySelector('.nav-item[onclick*="results"]'));
    alert('Compliance scan results loaded successfully from database history.');
  }
};

window.loadHistoryScan = function(scanId) {
  window.restoreHistoryScan(scanId, false);
};

// ── RENDER EXPLAINABILITY TRACE ──
function renderExplainability(data) {
  const container = document.getElementById('agent-explainability-container');
  if (!container) return;
  container.innerHTML = '';

  const logs = [
    {
      name: 'RESEARCHER',
      title: 'Regulatory Extraction — 14 regulations, 289 obligations',
      content: `<strong>Guardrail Logs:</strong> ${data.guardrail_log && data.guardrail_log.length ? data.guardrail_log.join('<br>') : 'All checks passed.'}<br><br><strong>Extracted Rules:</strong><br>` + 
               (data.obligations || []).map((ob, i) => `${i+1}. ${ob.rule_text || ob}`).join('<br>')
    },
    {
      name: 'ANALYST',
      title: 'Obligation Classification —Topic, Severity & Deadlines',
      content: `<table class="data-table" style="font-size:11px;">
          <thead><tr><th>Topic</th><th>Severity</th><th>Deadline</th></tr></thead>
          <tbody>
              ${(data.obligations || []).map(ob => `
                  <tr>
                      <td class="mono"><code>${ob.topic || 'other'}</code></td>
                      <td><span class="sev sev-${(ob.severity || 'medium').toLowerCase().slice(0,4)}">${(ob.severity || 'medium').toUpperCase()}</span></td>
                      <td class="deadline-tag">${(ob.deadline || 'unspecified').replace('_', ' ')}</td>
                  </tr>
              `).join('')}
          </tbody>
      </table>`
    },
    {
      name: 'SCORER',
      title: 'Risk Score & Impact Assessor',
      content: (data.impact_scores || []).map(score => `
          <div style="margin-bottom:8px;">
              <strong>${score.product}</strong> (${score.category}): <span class="sev sev-crit">${score.risk_score}/10 Risk</span>
              <pre style="margin-top:6px; font-size:11px; white-space:pre-wrap; background:rgba(0,0,0,0.2); padding:8px; border-radius:4px;">${score.assessment}</pre>
          </div>
      `).join('<hr style="border-color:rgba(255,255,255,0.06);margin:8px 0;">')
    },
    {
      name: 'DETECTOR',
      title: 'Cross-Border Conflict Detector',
      content: (data.conflicts && data.conflicts.length) ? (data.conflicts || []).map(c => `
          <strong>Conflict on ${c.topic}:</strong> ${c.jurisdiction_a} (${c.law_a}) vs ${c.jurisdiction_b} (${c.law_b})<br>
          Type: <code>${c.conflict_type}</code><br>
          Explanation: <em>${c.explanation}</em>
      `).join('<br><br>') : 'No conflicting standards detected between the selected jurisdictions.'
    }
  ];

  logs.forEach(log => {
    const step = document.createElement('div');
    step.className = 'trace-step';
    step.innerHTML = `
      <div class="trace-header" onclick="toggleTrace(this)">
        <span class="trace-agent-badge">${log.name}</span>
        <span class="trace-label">${log.title}</span>
        <span class="step-tag done">Complete</span>
        <span class="trace-chevron">▾</span>
      </div>
      <div class="trace-body">
        ${log.content}
      </div>
    `;
    container.appendChild(step);
  });
}

// ── THREAT ALIGNMENT LOGIC ──
const threats = [];

const ROLE_MAP = {
  dpo:{name:'Vignesh',email:'vignesh45101@gmail.com',initials:'VK',color:'linear-gradient(135deg,#4070ff,#6040ff)',title:'DPO Support'},
  privacy:{name:'Alice',email:'alice@corp.com',initials:'AL',color:'linear-gradient(135deg,#553af5,#7040ff)',title:'Data Privacy Lead'},
  infra:{name:'Bob',email:'bob@corp.com',initials:'BJ',color:'linear-gradient(135deg,#0d9f6e,#00c88a)',title:'Core Systems / Infra'},
  security:{name:'Carol',email:'carol@corp.com',initials:'CM',color:'linear-gradient(135deg,#a34fbf,#c060e0)',title:'Hardware Security'},
};
const ROLE_REASON = {
  dpo:'Vignesh (DPO Support) handles AML/KYC regulatory obligations and SAR reporting workflows.',
  privacy:'Alice (Data Privacy Lead) owns GDPR consent, breach SOPs, and data protection documentation.',
  infra:'Bob (Core Systems) manages encryption infrastructure and SBOM tooling pipelines.',
  security:'Carol (Hardware Security) leads vulnerability management, CRA obligations, and audit log systems.',
};

let currentFilter = 'all';
window.filterThreats = function(f) {
  currentFilter = f;
  document.querySelectorAll('[id^=tf-]').forEach(b => b.classList.remove('btn-primary'));
  document.getElementById('tf-' + f).classList.add('btn-primary');
  renderThreats();
};

window.renderThreats = function() {
  const board = document.getElementById('threat-board');
  const filtered = threats.filter(t => currentFilter === 'all' || t.sev === currentFilter);
  const sevColors = {crit:'--critical',high:'--orange',med:'--yellow',low:'--green'};
  const sevBg = {crit:'rgba(255,32,96,0.12)',high:'rgba(255,107,74,0.12)',med:'rgba(255,204,0,0.1)',low:'rgba(0,229,160,0.1)'};
  
  if (filtered.length === 0) {
    board.innerHTML = `<div style="text-align:center;padding:3rem;color:var(--text3);font-size:.83rem;border:1px dashed var(--border);border-radius:var(--r);width:100%;">No obligations or threats assigned. Configure and run a compliance scan first.</div>`;
    document.getElementById('confirmed-count').textContent = '0';
    return;
  }
  
  board.innerHTML = filtered.map(t => {
    const person = ROLE_MAP[t.role] || ROLE_MAP.dpo;
    const canAssign = t.confirmed || t.votes >= 2;
    const statusLabel = t.confirmed ? 'confirmed' : t.votes >= 2 ? '✓ ready to assign' : 'pending';
    const statusClass = t.confirmed || t.votes >= 2 ? 'confirmed' : 'pending';
    return `
    <div class="threat-row ${t.sev}">
      <div style="display:flex;align-items:center;gap:.85rem;margin-bottom:.55rem;flex-wrap:wrap;">
        <span style="display:inline-flex;align-items:center;gap:.35rem;padding:.25rem .7rem;border-radius:20px;font-size:.68rem;font-weight:700;background:${sevBg[t.sev]};color:var(${sevColors[t.sev]});border:1px solid currentColor;border-color:var(${sevColors[t.sev]});">
          <span style="width:5px;height:5px;border-radius:50%;background:currentColor;box-shadow:0 0 6px currentColor;display:inline-block;"></span>${t.sevLabel}
        </span>
        <span style="font-size:.7rem;font-family:var(--mono);color:var(--text3);">${t.topic}</span>
        <span style="font-size:.68px;padding:.15rem .55rem;border-radius:20px;background:rgba(64,112,255,0.1);color:var(--blue2);border:1px solid rgba(64,112,255,0.2);font-size:.68rem;">${t.framework}</span>
        <span class="align-status ${statusClass}" style="margin-left:auto;">${statusLabel}</span>
      </div>
      <div class="threat-title">${t.title}</div>
      <div class="threat-desc">${t.desc}</div>
      <div style="display:flex;align-items:center;gap:.75rem;flex-wrap:wrap;">
        <span style="font-size:.7rem;color:var(--text3);">Deadline: <strong style="color:var(--text);">${t.deadline}</strong></span>
        <span class="suggest-pill" onclick="openJiraModal('${t.title}','${t.role}')">
          <span class="suggest-avatar" style="background:${person.color};">${person.initials}</span>
          ${person.name} · ${person.title}
        </span>
        <div class="vote-cluster" style="margin-left:auto;">
          <button class="vote-btn ${t.voted?'voted':''}" onclick="voteUp(${t.id})" title="Upvote">▲</button>
          <span class="vote-count">${t.votes}</span>
          <button class="btn btn-ghost btn-xs" onclick="confirmThreat(${t.id})" ${t.confirmed?'disabled style="opacity:.4"':''}>${t.confirmed?'✓ Confirmed':'Confirm'}</button>
          <button class="btn ${canAssign?'btn-primary':'btn-ghost'} btn-xs" onclick="${canAssign?`openJiraModal('${t.title}','${t.role}')`:''}" ${!canAssign?'title="Needs ≥2 votes or confirm" style="opacity:.5"':''}>Assign →</button>
        </div>
      </div>
      <div class="confirm-bar">
        <span class="assigned-tag">${t.assignee?`Assigned to <strong>${t.assignee}</strong>`:'Not yet assigned'}</span>
        <div class="confirm-progress"><div class="confirm-fill" style="width:${Math.min(100,t.votes*35+(t.confirmed?30:0)+(t.assignee?35:0))}%"></div></div>
        <span style="font-size:.65rem;color:var(--text3);">${t.votes} vote${t.votes!==1?'s':''}</span>
      </div>
    </div>`;
  }).join('');
  
  document.getElementById('confirmed-count').textContent = threats.filter(t => t.confirmed || t.assignee).length;
};

window.voteUp = function(id) {
  const t = threats.find(x => x.id === id);
  if (t.voted) return;
  t.voted = true; t.votes++;
  addAuditEntry('flag', 'You', `Voted to prioritize: ${t.title}`, 'just now');
  renderThreats();
};

window.confirmThreat = function(id) {
  const t = threats.find(x => x.id === id);
  t.confirmed = true;
  addAuditEntry('assign', 'DPO', `Confirmed threat priority: ${t.title}`, 'just now');
  renderThreats();
};

// ── JIRA MODAL CONTROLS ──
let currentModalRole = 'dpo';
window.openJiraModal = function(ctx, role) {
  currentModalRole = role || 'dpo';
  document.getElementById('modalContextLabel').textContent = 'Obligation: ' + ctx;
  const person = ROLE_MAP[currentModalRole] || ROLE_MAP.dpo;
  const reason = ROLE_REASON[currentModalRole] || ROLE_REASON.dpo;
  document.getElementById('role-suggestion-text').innerHTML = `<strong style="color:var(--green);">Auto-suggested: ${person.name} (${person.title})</strong><br>${reason}`;
  
  document.querySelectorAll('.qs-chip').forEach(c => { 
    c.classList.remove('active'); 
    const b = c.querySelector('.match-badge'); 
    if (b) b.remove(); 
  });
  
  const mc = document.querySelector(`.qs-chip[data-role="${currentModalRole}"]`);
  if (mc) {
    mc.classList.add('active');
    const badge = document.createElement('span'); 
    badge.className = 'match-badge'; 
    badge.textContent = 'Best match';
    mc.appendChild(badge);
  }
  
  document.getElementById('modal-name').value = person.name;
  document.getElementById('modal-email').value = person.email;
  document.getElementById('jiraModal').classList.add('open');
};

window.closeJiraModal = function() { 
  document.getElementById('jiraModal').classList.remove('open'); 
};

document.getElementById('jiraModal').addEventListener('click', e => { 
  if (e.target === document.getElementById('jiraModal')) closeJiraModal(); 
});

window.selectQS = function(el, name, email) {
  document.querySelectorAll('.qs-chip').forEach(c => { 
    c.classList.remove('active'); 
    const b = c.querySelector('.match-badge'); 
    if (b) b.remove(); 
  });
  el.classList.add('active');
  document.getElementById('modal-name').value = name;
  document.getElementById('modal-email').value = email;
};

window.confirmAssign = async function() {
  const name = document.getElementById('modal-name').value.trim();
  const email = document.getElementById('modal-email').value.trim();
  const ctx = document.getElementById('modalContextLabel').textContent.replace('Obligation: ', '');
  const projectKey = document.getElementById('modal-project').value.trim() || 'KAN';
  
  if (!window.currentAnalysisState) {
    alert('Please run a compliance scan first before raising tickets.');
    return;
  }

  const btn = document.querySelector('.modal .btn-primary');
  btn.disabled = true;
  btn.textContent = 'Creating...';

  try {
    const response = await fetch('/api/jira/create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        state: window.currentAnalysisState,
        assignee_name: name,
        assignee_email: email
      })
    });

    if (!response.ok) {
      const err = await response.json();
      throw new Error(err.detail || 'Jira ticket creation failed.');
    }

    const result = await response.json();
    
    // Sync UI state
    window.currentAnalysisState.jira_key = result.jira_key;
    updateJiraStatusElement(result.jira_key);
    
    const t = threats.find(x => ctx.includes(x.title));
    if (t) { 
      t.assignee = name; 
      t.confirmed = true; 
    }
    
    addAuditEntry('assign', 'DPO', `Assigned "${ctx}" to ${name} (Jira: ${result.jira_key})`, 'just now');
    closeJiraModal();
    renderThreats();
    alert(`Jira Ticket Raised Successfully: ${result.jira_key}`);
  } catch (error) {
    console.error(error);
    alert(`Error raising Jira ticket: ${error.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Create Jira Ticket ↗';
  }
};

// ── GANTT ROADMAP ──
let ganttItems = [];
const months = ['Jun','Jul','Aug','Sep','Oct','Nov'];

window.renderGantt = function() {
  let itemsToRender = [];
  if (window.currentScanResults) {
    for (const [prodName, data] of Object.entries(window.currentScanResults)) {
      const obligations = data.obligations || [];
      obligations.forEach(ob => {
        const raw_text = ob.rule_text || ob;
        let start = 0;
        let duration = 2;
        if (ob.deadline === 'immediate' || ob.deadline === '72_hours') {
          start = 0;
          duration = 1;
        } else if (ob.deadline === '30_days') {
          start = 1;
          duration = 1;
        } else if (ob.deadline === '60_days' || ob.deadline === '6_months') {
          start = 2;
          duration = 2;
        } else {
          start = 3;
          duration = 2;
        }
        
        let status = 'pending';
        if (ob.severity === 'critical') status = 'progress';
        if (ob.severity === 'low') status = 'future';

        const obTopic = (ob.topic || '').toLowerCase();
        const role = obTopic.includes('aml') ? 'Vignesh' : obTopic.includes('privacy') ? 'Alice' : obTopic.includes('infra') ? 'Bob' : 'Carol';

        itemsToRender.push({
          name: `[${prodName}] ${raw_text.substring(0, 35)}...`,
          owner: role,
          start: start,
          duration: duration,
          status: status
        });
      });
    }
  }

  document.getElementById('gantt-months').innerHTML = months.map(m => `<div class="gantt-month-label">${m}</div>`).join('');

  const rowsContainer = document.getElementById('gantt-rows');
  if (itemsToRender.length === 0) {
    rowsContainer.innerHTML = `<div style="text-align:center;padding:3rem;color:var(--text3);font-size:.83rem;border:1px dashed var(--border);border-radius:var(--r);width:100%;">No remediation tasks scheduled. Run a compliance scan to generate timeline.</div>`;
    return;
  }

  rowsContainer.innerHTML = itemsToRender.map((item, idx) => {
    const total = 6;
    const left = (item.start / total * 100) + '%';
    const width = (item.duration / total * 100) + '%';
    const cls = {done:'done-bar',progress:'progress-bar',pending:'pending-bar',future:'future-bar'}[item.status];
    const today = (0.4 / total * 100) + '%';
    return `<div class="gantt-row">
      <div class="gantt-row-header"><strong>${item.name}</strong>${item.owner}</div>
      <div class="gantt-timeline">
        ${idx===0?`<div class="gantt-today-line" style="left:${today}"></div>`:''}
        <div class="gantt-bar ${cls}" style="left:${left};width:${width};">${item.owner}</div>
      </div>
    </div>`;
  }).join('');
};

// ── PENALTY CALC ──
const violations = [
  {label:'GDPR Art.32 — Encryption at rest',max:20,pct:4},
  {label:'GDPR Art.33 — Breach notification',max:10,pct:2},
  {label:'EU CRA Art.13 — SBOM missing',max:15,pct:2.5},
  {label:'PCI DSS — Cardholder data exposed',max:5,pct:0},
  {label:'SOX Section 802 — Audit log failure',max:5,pct:0},
  {label:'FinCEN SAR — Non-reporting',max:3,pct:0},
];

window.calcPenalty = function() {
  const revenue = parseFloat(document.getElementById('p-revenue').value) || 0;
  const severity = parseFloat(document.getElementById('p-severity').value) || 1;
  const checks = document.querySelectorAll('#violation-checks input[type=checkbox]');
  let total = 0, breakdown = '';
  checks.forEach((cb, i) => {
    if (cb.checked) {
      const v = violations[i];
      const fine = Math.min(v.max, (revenue * v.pct / 100) * severity);
      total += fine;
      breakdown += `<div class="pb-row"><span class="pb-label">${v.label}</span><span class="pb-val" style="color:var(--orange);">€${fine.toFixed(2)}M</span></div>`;
    }
  });
  const pctFine = revenue * 2.5 / 100;
  const displayed = Math.max(total, pctFine * severity);
  document.getElementById('p-max-fine').textContent = `€${displayed.toFixed(2)}M`;
  document.getElementById('p-pct-fine').textContent = `2.5% = €${pctFine.toFixed(2)}M`;
  document.getElementById('p-breakdown').innerHTML = breakdown || '<div style="font-size:.78rem;color:var(--text3);">No violations selected.</div>';
};

// ── AUDIT TRAIL ──
let auditLog = [];
window.addAuditEntry = function(type, actor, action, time) { 
  auditLog.unshift({type,actor,action,time}); 
};

window.renderAudit = function() {
  const icons = {assign:'📋',complete:'✅',create:'🔔',flag:'⚑'};
  const body = document.getElementById('audit-log-body');
  if (!auditLog.length) { 
    body.innerHTML = '<div style="text-align:center;padding:2rem;color:var(--text3);font-size:.83rem;">No activity yet. Run a scan to get started.</div>'; 
    return; 
  }
  body.innerHTML = auditLog.map(e => `
    <div class="audit-row">
      <div class="audit-icon ${e.type}">${icons[e.type]||'·'}</div>
      <div><div class="audit-action"><strong>${e.actor}</strong> — ${e.action}</div><div class="audit-meta">${e.time}</div></div>
    </div>`).join('');
};

// ── CHAT ──
let chatHistory = [];
window.toggleChat = function() { 
  document.getElementById('chatWin').classList.toggle('open'); 
};

window.sendChat = async function() {
  const input = document.getElementById('chatInput');
  const msgs = document.getElementById('chatMsgs');
  const val = input.value.trim();
  if (!val || input.disabled) return;
  input.value = '';

  const ub = document.createElement('div'); 
  ub.className = 'chat-bubble user'; 
  ub.textContent = val; 
  msgs.appendChild(ub);
  
  const lb = document.createElement('div'); 
  lb.className = 'chat-bubble loading'; 
  lb.innerHTML = '<div class="typing-dot"><span></span><span></span><span></span></div>'; 
  msgs.appendChild(lb);
  msgs.scrollTop = msgs.scrollHeight;

  document.getElementById('chatSend').disabled = true; 
  input.disabled = true;
  chatHistory.push({role:'user',content:val});

  try {
    const resp = await fetch('/api/chat', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({
        message: val,
        context_report: window.latestContextReport || 'No scan has been run yet.'
      })
    });
    
    if (!resp.ok) throw new Error('Chat API returned an error.');
    const resData = await resp.json();
    const reply = resData.reply || 'No response reply was returned.';
    
    chatHistory.push({role:'assistant',content:reply});
    lb.remove();
    
    const bb = document.createElement('div'); 
    bb.className = 'chat-bubble bot'; 
    bb.innerHTML = reply.replace(/\n/g, '<br>'); 
    msgs.appendChild(bb);
  } catch(e) {
    lb.remove();
    const eb = document.createElement('div'); 
    eb.className = 'chat-bubble bot'; 
    eb.textContent = 'Could not reach the AI Copilot. Check connection and try again.'; 
    msgs.appendChild(eb);
  }
  
  msgs.scrollTop = msgs.scrollHeight;
  document.getElementById('chatSend').disabled = false; 
  input.disabled = false; 
  input.focus();
};

// ── MARKDOWN FORMATTER UTILS ──
function formatMarkdownToHTML(text) {
  if (!text) return '';
  let html = text
    .replace(/^### (.*$)/gim, '<h3>$1</h3>')
    .replace(/^## (.*$)/gim, '<h2>$1</h2>')
    .replace(/^# (.*$)/gim, '<h1>$1</h1>')
    .replace(/^\* (.*$)/gim, '<ul><li>$1</li></ul>')
    .replace(/^\- (.*$)/gim, '<ul><li>$1</li></ul>')
    .replace(/\*\*(.*)\*\*/gim, '<strong>$1</strong>')
    .replace(/\*(.*)\*/gim, '<em>$1</em>');
  
  // Clean up nested ul tags
  html = html.replace(/<\/ul>\s*<ul>/g, '');
  return html.split('\n').map(line => {
    if (!line.startsWith('<h') && !line.startsWith('<ul') && !line.startsWith('<li') && line.trim()) {
      return `<p>${line}</p>`;
    }
    return line;
  }).join('\n');
}

// ── TABS ──
window.switchTab = function(el, panelId) {
  el.closest('.card-header').querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  el.classList.add('active');
  const body = el.closest('.glass-card').querySelector('.card-body');
  body.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
  body.querySelector('#' + panelId).classList.add('active');
};

// ── TRACE TOGGLE ──
window.toggleTrace = function(header) {
  const body = header.nextElementSibling;
  body.classList.toggle('open');
  header.querySelector('.trace-chevron').textContent = body.classList.contains('open') ? '▴' : '▾';
};

// ── TEMPORARY LOGIN CONTROLS ──
window.checkLoginStatus = function() {
  const loggedIn = sessionStorage.getItem('regulator_logged_in') === 'true';
  const overlay = document.getElementById('loginOverlay');
  if (loggedIn) {
    overlay.classList.add('hidden');
  } else {
    overlay.classList.remove('hidden');
  }
};

window.handleLogin = function() {
  const user = document.getElementById('login-username').value.trim();
  const pass = document.getElementById('login-password').value.trim();
  const errorDiv = document.getElementById('loginError');
  
  if (user === 'admin' && pass === 'admin') {
    sessionStorage.setItem('regulator_logged_in', 'true');
    errorDiv.style.display = 'none';
    document.getElementById('loginOverlay').classList.add('hidden');
  } else {
    errorDiv.style.display = 'block';
  }
};

window.signOut = function() {
  sessionStorage.removeItem('regulator_logged_in');
  document.getElementById('login-username').value = '';
  document.getElementById('login-password').value = '';
  document.getElementById('loginError').style.display = 'none';
  document.getElementById('loginOverlay').classList.remove('hidden');
};

// ── AUTOMATED SCHEDULER STATE & UI HANDLERS ──
window.schedulerProducts = [];
window.schedulerLastRun = null;

window.toggleSchJira = function(el) {
  el.classList.toggle('on');
  const ex = document.getElementById('sch-jira-extras');
  ex.style.opacity = el.classList.contains('on') ? '1' : '0.35';
  ex.style.pointerEvents = el.classList.contains('on') ? 'auto' : 'none';
};

window.loadSchedulerConfig = async function() {
  try {
    const response = await fetch('/api/scheduler/config');
    if (!response.ok) throw new Error('Failed to load scheduler configuration.');
    const config = await response.json();
    
    // Set status toggle
    const enabledSw = document.getElementById('sch-enabled');
    if (config.enabled) {
      enabledSw.classList.add('on');
    } else {
      enabledSw.classList.remove('on');
    }
    
    // Set interval slider
    const intervalInput = document.getElementById('sch-interval');
    intervalInput.value = config.interval_days;
    document.getElementById('sch-interval-val').textContent = config.interval_days;
    
    // Set regions
    document.querySelectorAll('#sch-regions-checks .check-pill').forEach(pill => {
      const cb = pill.querySelector('input');
      if (cb) {
        const checked = config.regions.includes(cb.value);
        cb.checked = checked;
        if (checked) {
          pill.classList.add('on');
        } else {
          pill.classList.remove('on');
        }
      }
    });
    
    // Set Live Web toggle
    const liveWebSw = document.getElementById('sch-search-live-web');
    if (config.search_live_web) {
      liveWebSw.classList.add('on');
    } else {
      liveWebSw.classList.remove('on');
    }
    
    // Set Jira toggle & parameters
    const jiraSw = document.getElementById('sch-auto-raise-jira');
    if (config.auto_raise_jira) {
      jiraSw.classList.add('on');
    } else {
      jiraSw.classList.remove('on');
    }
    toggleSchJira(jiraSw);
    
    document.getElementById('sch-jira-threshold').value = config.jira_raise_threshold;
    document.getElementById('sch-threshold-val').textContent = config.jira_raise_threshold;
    document.getElementById('sch-jira-assignee').value = config.jira_assignee_name || '';
    document.getElementById('sch-jira-email').value = config.jira_assignee_email || '';
    
    // Set Products
    window.schedulerProducts = config.products || [];
    renderSchedulerProducts();
    
    // Set Last Run
    window.schedulerLastRun = config.last_run;
    if (config.last_run) {
      document.getElementById('sch-last-run-display').textContent = new Date(config.last_run).toLocaleString();
    } else {
      document.getElementById('sch-last-run-display').textContent = 'Never';
    }
    
    updateNextRunDisplay();
  } catch (error) {
    console.error('Error loading scheduler config:', error);
  }
};

window.saveSchedulerConfig = async function() {
  const saveBtn = document.getElementById('saveSchedulerBtn');
  const originalText = saveBtn.textContent;
  
  saveBtn.disabled = true;
  saveBtn.textContent = 'Saving Settings...';
  
  const enabled = document.getElementById('sch-enabled').classList.contains('on');
  const interval_days = parseInt(document.getElementById('sch-interval').value, 10);
  const regions = Array.from(document.querySelectorAll('#sch-regions-checks input[name="sch_regions"]:checked')).map(cb => cb.value);
  const search_live_web = document.getElementById('sch-search-live-web').classList.contains('on');
  const auto_raise_jira = document.getElementById('sch-auto-raise-jira').classList.contains('on');
  const jira_raise_threshold = parseInt(document.getElementById('sch-jira-threshold').value, 10);
  const jira_assignee_name = document.getElementById('sch-jira-assignee').value.trim();
  const jira_assignee_email = document.getElementById('sch-jira-email').value.trim();
  
  const payload = {
    enabled: enabled,
    interval_days: interval_days,
    regions: regions,
    products: window.schedulerProducts,
    search_live_web: search_live_web,
    auto_raise_jira: auto_raise_jira,
    jira_raise_threshold: jira_raise_threshold,
    jira_assignee_name: jira_assignee_name || null,
    jira_assignee_email: jira_assignee_email || null
  };
  
  try {
    const response = await fetch('/api/scheduler/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    
    if (!response.ok) throw new Error('Failed to save scheduler config.');
    
    const result = await response.json();
    window.schedulerLastRun = result.config.last_run;
    updateNextRunDisplay();
    addAuditEntry('create', 'You', `Updated automated scheduler settings (Interval: ${interval_days} days, Active products: ${window.schedulerProducts.length})`, 'just now');
    alert('Scheduler configuration saved successfully.');
  } catch (error) {
    console.error('Error saving scheduler config:', error);
    alert(`Error saving scheduler settings: ${error.message}`);
  } finally {
    saveBtn.disabled = false;
    saveBtn.textContent = originalText;
  }
};

window.addSchedulerProductItem = function() {
  const nameInput = document.getElementById('sch-f-product');
  const catInput = document.getElementById('sch-f-category');
  const descInput = document.getElementById('sch-f-description');
  
  const name = nameInput.value.trim();
  const category = catInput.value;
  const description = descInput.value.trim();
  const data_types = Array.from(document.querySelectorAll('#sch-product-data-types-checks input[name="sch_data_types"]:checked')).map(cb => cb.value);
  
  if (!name) {
    alert('Please enter a product name.');
    return;
  }
  
  window.schedulerProducts.push({
    product_name: name,
    category: category,
    description: description,
    data_types: data_types
  });
  
  nameInput.value = '';
  descInput.value = '';
  document.querySelectorAll('#sch-product-data-types-checks input[name="sch_data_types"]').forEach(cb => {
    cb.checked = false;
    cb.parentElement.classList.remove('on');
  });
  
  renderSchedulerProducts();
};

window.deleteSchedulerProductItem = function(index) {
  window.schedulerProducts.splice(index, 1);
  renderSchedulerProducts();
};

window.renderSchedulerProducts = function() {
  const container = document.getElementById('sch-added-products-list');
  const countSpan = document.getElementById('sch-added-count');
  countSpan.textContent = window.schedulerProducts.length;
  
  if (window.schedulerProducts.length === 0) {
    container.innerHTML = `<div style="font-size: 0.72rem; color: var(--text3); text-align: center; padding: 10px; border: 1px dashed var(--border); border-radius: var(--r);">No products configured on this schedule yet.</div>`;
    return;
  }
  
  container.innerHTML = window.schedulerProducts.map((p, idx) => `
    <div style="display:flex; justify-content:space-between; align-items:center; background:rgba(255,255,255,0.02); border:1px solid rgba(64,112,255,0.1); padding:0.4rem 0.6rem; border-radius:var(--r);">
      <div>
        <div style="font-size:0.75rem; font-weight:700; color:var(--text);">${p.product_name}</div>
        <div style="font-size:0.63rem; color:var(--text3); text-transform:uppercase; letter-spacing:0.05em;">${p.category}</div>
      </div>
      <button class="btn btn-danger btn-xs" onclick="deleteSchedulerProductItem(${idx})" style="padding: 0.15rem 0.4rem;">✕</button>
    </div>
  `).join('');
};

window.updateNextRunDisplay = function() {
  const enabled = document.getElementById('sch-enabled').classList.contains('on');
  const statusDisplay = document.getElementById('sch-status-display');
  const statusSub = document.getElementById('sch-status-sub');
  const statusRing = document.getElementById('sch-status-ring');
  const nextRunDisplay = document.getElementById('sch-next-run-display');
  
  if (!enabled) {
    statusDisplay.textContent = 'INACTIVE';
    statusDisplay.className = 'holoring-score inactive-muted';
    statusSub.textContent = 'Disabled';
    statusRing.style.stroke = 'var(--border)';
    nextRunDisplay.textContent = 'N/A (Scheduler Disabled)';
    return;
  }
  
  statusDisplay.textContent = 'ACTIVE';
  statusDisplay.className = 'holoring-score active-glow';
  statusSub.textContent = 'Monitoring';
  statusRing.style.stroke = 'var(--green)';
  
  if (!window.schedulerLastRun) {
    nextRunDisplay.textContent = 'Immediately (on next check)';
    return;
  }
  
  const intervalDays = parseInt(document.getElementById('sch-interval').value, 10);
  const lastRunTime = new Date(window.schedulerLastRun).getTime();
  const nextRunTime = lastRunTime + (intervalDays * 24 * 60 * 60 * 1000);
  const now = Date.now();
  const diffMs = nextRunTime - now;
  
  if (diffMs <= 0) {
    nextRunDisplay.textContent = 'Pending (Running soon...)';
  } else {
    const totalSecs = Math.floor(diffMs / 1000);
    const days = Math.floor(totalSecs / (24 * 3600));
    const hours = Math.floor((totalSecs % (24 * 3600)) / 3600);
    const mins = Math.floor((totalSecs % 3600) / 60);
    
    let timeStr = '';
    if (days > 0) timeStr += `${days}d `;
    if (hours > 0 || days > 0) timeStr += `${hours}h `;
    timeStr += `${mins}m`;
    
    nextRunDisplay.textContent = `In ${timeStr}`;
  }
};
