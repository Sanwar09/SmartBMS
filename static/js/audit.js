/* ═══════════════════════════════════════════════════════
   Audit Trail JavaScript
   Handles: NL query submission, results rendering
   ═══════════════════════════════════════════════════════ */
'use strict';

const AUDIT = {
  queryHistory: [],
};

// ── Query submission ──────────────────────────────────────────────────────
async function queryAudit() {
  const input    = document.getElementById('audit-question');
  const question = input.value.trim();
  if (!question) return;

  const resultsEl = document.getElementById('audit-results');
  resultsEl.innerHTML = `<div style="color:#94a3b8;font-style:italic">⏳ Querying audit trail...</div>`;

  const btnQuery = document.querySelector('.btn-query');
  if (btnQuery) { btnQuery.disabled = true; btnQuery.textContent = '...'; }

  try {
    const res = await fetch('/api/audit/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question })
    });
    const data = await res.json();

    if (data.error) throw new Error(data.error);

    const result = data.result;
    renderAuditResult(question, result);
    AUDIT.queryHistory.unshift({ question, result, time: new Date().toLocaleTimeString() });
    if (AUDIT.queryHistory.length > 20) AUDIT.queryHistory.pop();

    input.value = '';
  } catch(e) {
    resultsEl.innerHTML = `<div style="color:#ef4444">❌ Query failed: ${escapeHtml(e.message)}</div>`;
  } finally {
    if (btnQuery) { btnQuery.disabled = false; btnQuery.textContent = 'ASK'; }
  }
}

function quickQuery(question) {
  document.getElementById('audit-question').value = question;
  queryAudit();
}

// ── Render audit result ───────────────────────────────────────────────────
function renderAuditResult(question, result) {
  const resultsEl = document.getElementById('audit-results');

  const sql     = result?.sql_query ?? '';
  const answer  = result?.answer    ?? 'No answer returned.';
  const ts      = result?.timestamp ?? new Date().toISOString();
  const rawRows = result?.raw_results ?? [];

  let rawHtml = '';
  if (rawRows.length > 0) {
    const cols = Object.keys(rawRows[0]);
    rawHtml = `
      <div style="overflow-x:auto;margin-top:10px">
        <table style="width:100%;border-collapse:collapse;font-size:11px;font-family:var(--font-mono)">
          <thead>
            <tr>${cols.map(c => `<th style="padding:4px 8px;border-bottom:1px solid rgba(99,130,201,0.2);color:#64748b;text-align:left">${escapeHtml(c)}</th>`).join('')}</tr>
          </thead>
          <tbody>
            ${rawRows.slice(0, 5).map(row =>
              `<tr>${cols.map(c => `<td style="padding:3px 8px;color:#94a3b8;border-bottom:1px solid rgba(255,255,255,0.04)">${escapeHtml(String(row[c] ?? ''))}</td>`).join('')}</tr>`
            ).join('')}
          </tbody>
        </table>
        ${rawRows.length > 5 ? `<div style="font-size:10px;color:#475569;margin-top:4px">... and ${rawRows.length - 5} more rows</div>` : ''}
      </div>
    `;
  }

  resultsEl.innerHTML = `
    <div class="audit-result-card">
      <div class="audit-question">❓ ${escapeHtml(question)}</div>
      ${sql ? `<div class="audit-sql">${escapeHtml(sql)}</div>` : ''}
      <div class="audit-answer">${escapeHtml(answer)}</div>
      ${rawHtml}
      <div class="audit-timestamp">${ts}</div>
    </div>
  `;
}
