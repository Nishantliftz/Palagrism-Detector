/**
 * script.js — Plagiarism Detector Frontend Logic
 * ================================================
 * Responsibilities:
 *  1. Handle "Analyze" button click (text input + file input paths)
 *  2. Call /analyze or /upload via Fetch API
 *  3. Render circular SVG gauge (pure SVG, no libraries)
 *  4. Populate stat cards, verdict badge, LCS section
 *  5. Render highlighted document panels
 *  6. Live word-count updates
 *  7. Toast error notifications
 */

'use strict';

/* ═══════════════════════════════════════════════════
   DOM REFERENCES
═══════════════════════════════════════════════════ */
const doc1Textarea    = document.getElementById('doc1');
const doc2Textarea    = document.getElementById('doc2');
const file1Input      = document.getElementById('file1');
const file2Input      = document.getElementById('file2');
const file1Name       = document.getElementById('file1-name');
const file2Name       = document.getElementById('file2-name');
const wc1             = document.getElementById('wc1');
const wc2             = document.getElementById('wc2');
const btnAnalyze      = document.getElementById('btn-analyze');
const spinnerOverlay  = document.getElementById('spinner-overlay');
const resultsSection  = document.getElementById('results-section');
const toastContainer  = document.getElementById('toast-container');

// Results elements
const gaugeScoreVal   = document.getElementById('gauge-score-value');
const statMatches     = document.getElementById('stat-matches');
const statLcsLen      = document.getElementById('stat-lcs-len');
const statVerdict     = document.getElementById('stat-verdict');
const lcsBody         = document.getElementById('lcs-body');
const lcsToggle       = document.getElementById('lcs-toggle');
const lcsContent      = document.getElementById('lcs-content');
const matchesList     = document.getElementById('matches-list');
const doc1Panel       = document.getElementById('doc1-panel');
const doc2Panel       = document.getElementById('doc2-panel');


/* ═══════════════════════════════════════════════════
   LIVE WORD COUNT
═══════════════════════════════════════════════════ */
function countWords(text) {
  return text.trim() === '' ? 0 : text.trim().split(/\s+/).length;
}

doc1Textarea.addEventListener('input', () => {
  wc1.textContent = `${countWords(doc1Textarea.value)} words`;
});
doc2Textarea.addEventListener('input', () => {
  wc2.textContent = `${countWords(doc2Textarea.value)} words`;
});


/* ═══════════════════════════════════════════════════
   FILE INPUT DISPLAY
═══════════════════════════════════════════════════ */
file1Input.addEventListener('change', () => {
  const f = file1Input.files[0];
  file1Name.textContent = f ? f.name : '';
  if (f) readFileIntoTextarea(f, doc1Textarea, wc1);
});

file2Input.addEventListener('change', () => {
  const f = file2Input.files[0];
  file2Name.textContent = f ? f.name : '';
  if (f) readFileIntoTextarea(f, doc2Textarea, wc2);
});

function readFileIntoTextarea(file, textarea, wcElem) {
  // Validate size (10 KB)
  if (file.size > 10 * 1024) {
    showToast('File exceeds 10 KB limit: ' + file.name);
    return;
  }
  const reader = new FileReader();
  reader.onload = (e) => {
    textarea.value = e.target.result;
    wcElem.textContent = `${countWords(textarea.value)} words`;
  };
  reader.readAsText(file, 'utf-8');
}


/* ═══════════════════════════════════════════════════
   ANALYZE BUTTON HANDLER
═══════════════════════════════════════════════════ */
btnAnalyze.addEventListener('click', async () => {
  const doc1Text = doc1Textarea.value.trim();
  const doc2Text = doc2Textarea.value.trim();

  // Basic validation
  if (!doc1Text && !doc2Text) {
    showToast('Please enter text in both documents.');
    return;
  }
  if (!doc1Text) { showToast('Document 1 is empty.'); return; }
  if (!doc2Text) { showToast('Document 2 is empty.'); return; }

  if (countWords(doc1Text) < 3 || countWords(doc2Text) < 3) {
    showToast('Each document must have at least 3 words.');
    return;
  }

  showSpinner(true);
  btnAnalyze.disabled = true;

  try {
    const response = await fetch('/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ doc1: doc1Text, doc2: doc2Text })
    });

    const data = await response.json();

    if (!response.ok) {
      showToast(data.error || 'Analysis failed. Please try again.');
      return;
    }

    renderResults(data);

  } catch (err) {
    showToast('Network error: Could not reach the server.');
    console.error(err);
  } finally {
    showSpinner(false);
    btnAnalyze.disabled = false;
  }
});


/* ═══════════════════════════════════════════════════
   RENDER RESULTS
═══════════════════════════════════════════════════ */
function renderResults(data) {
  const score    = data.plagiarism_score;
  const verdict  = data.verdict;
  const matches  = data.rabin_matches || [];
  const lcsLen   = data.lcs_length;
  const lcsStr   = data.lcs_string;

  // ── 1. Gauge ─────────────────────────────────────────────────────────────
  drawGauge(score);
  gaugeScoreVal.textContent = score.toFixed(1) + '%';
  gaugeScoreVal.style.color = scoreColor(score);

  // ── 2. Stat Cards ─────────────────────────────────────────────────────────
  animateCount(statMatches, matches.length);
  animateCount(statLcsLen, lcsLen);

  // Verdict badge
  statVerdict.innerHTML = '';
  const badge = document.createElement('span');
  badge.className = `verdict-badge verdict-${verdict.toLowerCase()}`;
  badge.textContent = verdict;
  statVerdict.appendChild(badge);

  // ── 3. Rabin-Karp Matches List ────────────────────────────────────────────
  renderMatchesList(matches);

  // ── 4. LCS Section ───────────────────────────────────────────────────────
  lcsContent.textContent = lcsStr || '(no common subsequence found)';

  // ── 5. Highlighted Documents ──────────────────────────────────────────────
  doc1Panel.innerHTML = data.doc1_highlighted || '';
  doc2Panel.innerHTML = data.doc2_highlighted || '';

  // ── 6. Show results section ───────────────────────────────────────────────
  resultsSection.classList.add('visible');

  // Smooth scroll to results
  setTimeout(() => {
    resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, 100);
}


/* ═══════════════════════════════════════════════════
   SVG CIRCULAR GAUGE  (pure SVG + JS, no library)
═══════════════════════════════════════════════════ */
function drawGauge(score) {
  const svg    = document.getElementById('gauge-svg');
  const CX     = 130;    // center x
  const CY     = 130;    // center y
  const R      = 100;    // radius of the arc
  const STROKE = 14;     // stroke width
  const GAP_DEG = 60;    // gap at the bottom (degrees)

  // The arc spans from (90 + GAP/2) to (90 + 360 - GAP/2) clockwise
  const startDeg = 90 + GAP_DEG / 2;     // 120°
  const endDeg   = 90 + 360 - GAP_DEG / 2; // 420° = 60°

  const totalAngle = 360 - GAP_DEG; // 300°

  // Convert degrees to radians and get arc endpoints
  function polarToXY(angleDeg) {
    const rad = (angleDeg * Math.PI) / 180;
    return {
      x: CX + R * Math.cos(rad),
      y: CY + R * Math.sin(rad),
    };
  }

  const start = polarToXY(startDeg);
  const end   = polarToXY(endDeg);

  // Background track arc (full 300°)
  const trackPath = describeArc(CX, CY, R, startDeg, endDeg);

  // Filled arc for score
  const filledAngle = startDeg + (score / 100) * totalAngle;
  const fillPath    = score > 0
    ? describeArc(CX, CY, R, startDeg, filledAngle)
    : null;

  const color = scoreColor(score);

  // Build SVG content
  svg.innerHTML = `
    <!-- Shadow filter for glow effect -->
    <defs>
      <filter id="glow-filter" x="-30%" y="-30%" width="160%" height="160%">
        <feGaussianBlur in="SourceGraphic" stdDeviation="6" result="blur"/>
        <feMerge>
          <feMergeNode in="blur"/>
          <feMergeNode in="SourceGraphic"/>
        </feMerge>
      </filter>
    </defs>

    <!-- Background track -->
    <path
      d="${trackPath}"
      fill="none"
      stroke="#2a2a2a"
      stroke-width="${STROKE}"
      stroke-linecap="round"
    />

    <!-- Score fill arc (animated) -->
    ${fillPath ? `
    <path
      id="gauge-fill"
      d="${fillPath}"
      fill="none"
      stroke="${color}"
      stroke-width="${STROKE}"
      stroke-linecap="round"
      filter="url(#glow-filter)"
      class="gauge-arc-fill"
    />
    ` : ''}

    <!-- Tick marks every 10% -->
    ${buildTicks(CX, CY, R, STROKE, startDeg, totalAngle)}

    <!-- Center percentage text -->
    <text
      x="${CX}"
      y="${CY - 6}"
      text-anchor="middle"
      dominant-baseline="middle"
      font-family="JetBrains Mono, monospace"
      font-size="30"
      font-weight="700"
      fill="${color}"
    >${score.toFixed(1)}</text>

    <text
      x="${CX}"
      y="${CY + 22}"
      text-anchor="middle"
      font-family="Inter, sans-serif"
      font-size="11"
      fill="#606060"
      letter-spacing="2"
    >PLAGIARISM</text>
  `;

  // Animate the fill arc using stroke-dasharray trick
  if (fillPath) {
    const fillEl = svg.querySelector('#gauge-fill');
    if (fillEl) {
      const length = fillEl.getTotalLength ? fillEl.getTotalLength() : 300;
      fillEl.style.strokeDasharray  = `${length}`;
      fillEl.style.strokeDashoffset = `${length}`;
      fillEl.style.transition = 'stroke-dashoffset 1.2s cubic-bezier(0.4,0,0.2,1)';
      // Trigger animation on next frame
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          fillEl.style.strokeDashoffset = '0';
        });
      });
    }
  }
}

/**
 * Build an SVG arc path (large-arc flag auto-computed).
 * Draws from angleDeg1 to angleDeg2 clockwise.
 */
function describeArc(cx, cy, r, angleDeg1, angleDeg2) {
  function toXY(deg) {
    const rad = (deg * Math.PI) / 180;
    return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
  }
  const start = toXY(angleDeg1);
  const end   = toXY(angleDeg2);
  const span  = angleDeg2 - angleDeg1;
  const largeArc = span > 180 ? 1 : 0;
  return `M ${start.x} ${start.y} A ${r} ${r} 0 ${largeArc} 1 ${end.x} ${end.y}`;
}

/** Build small tick marks along the gauge track */
function buildTicks(cx, cy, r, strokeW, startDeg, totalAngle) {
  let out = '';
  const NUM_TICKS = 10; // one per 10%
  for (let i = 0; i <= NUM_TICKS; i++) {
    const angle = startDeg + (i / NUM_TICKS) * totalAngle;
    const rad   = (angle * Math.PI) / 180;
    const inner = r - strokeW / 2 - 6;
    const outer = r - strokeW / 2 - 2;
    const x1 = cx + inner * Math.cos(rad);
    const y1 = cy + inner * Math.sin(rad);
    const x2 = cx + outer * Math.cos(rad);
    const y2 = cy + outer * Math.sin(rad);
    out += `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#333" stroke-width="1.5" stroke-linecap="round"/>`;
  }
  return out;
}

/** Return color string based on score range */
function scoreColor(score) {
  if (score < 30) return '#00c97a';   // green
  if (score < 70) return '#f5a623';   // amber
  return '#ff4d6d';                    // red
}


/* ═══════════════════════════════════════════════════
   ANIMATE COUNT (number rolling effect)
═══════════════════════════════════════════════════ */
function animateCount(element, target) {
  const duration = 800; // ms
  const start    = performance.now();
  const from     = 0;

  function update(now) {
    const elapsed  = now - start;
    const progress = Math.min(elapsed / duration, 1);
    // ease-out cubic
    const eased = 1 - Math.pow(1 - progress, 3);
    element.textContent = Math.round(from + (target - from) * eased);
    if (progress < 1) requestAnimationFrame(update);
  }
  requestAnimationFrame(update);
}


/* ═══════════════════════════════════════════════════
   RABIN-KARP MATCHES LIST
═══════════════════════════════════════════════════ */
function renderMatchesList(matches) {
  matchesList.innerHTML = '';

  if (!matches || matches.length === 0) {
    matchesList.innerHTML = '<p class="no-matches">No exact phrase matches detected.</p>';
    return;
  }

  matches.forEach((m, i) => {
    const item = document.createElement('div');
    item.className = 'match-item';
    item.innerHTML = `
      <span class="match-phrase">"${escapeHtml(m.phrase)}"</span>
      <span class="match-meta">
        Doc1 pos: ${m.doc1_start} &nbsp;|&nbsp;
        Doc2 pos: ${m.doc2_start} &nbsp;|&nbsp;
        ${m.length} words
      </span>
    `;
    matchesList.appendChild(item);
  });
}


/* ═══════════════════════════════════════════════════
   LCS COLLAPSIBLE TOGGLE
═══════════════════════════════════════════════════ */
document.getElementById('lcs-header').addEventListener('click', () => {
  const isOpen = lcsBody.classList.toggle('open');
  lcsToggle.classList.toggle('open', isOpen);
});


/* ═══════════════════════════════════════════════════
   SPINNER
═══════════════════════════════════════════════════ */
function showSpinner(visible) {
  spinnerOverlay.classList.toggle('visible', visible);
}


/* ═══════════════════════════════════════════════════
   TOAST NOTIFICATIONS
═══════════════════════════════════════════════════ */
function showToast(message, type = 'error') {
  const toast = document.createElement('div');
  toast.className = `toast${type === 'success' ? ' success' : ''}`;
  toast.textContent = message;
  toastContainer.appendChild(toast);

  setTimeout(() => {
    toast.style.transition = 'opacity 0.3s, transform 0.3s';
    toast.style.opacity    = '0';
    toast.style.transform  = 'translateX(20px)';
    setTimeout(() => toast.remove(), 350);
  }, 3500);
}


/* ═══════════════════════════════════════════════════
   UTILITY
═══════════════════════════════════════════════════ */
function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
