"""HTML Viewer generator for AgentTrace."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from .models import TraceData


def generate_html(trace: TraceData, output_dir: str = "output") -> str:
    """Generate a self-contained HTML viewer file for the trace data."""
    os.makedirs(output_dir, exist_ok=True)

    trace_json = json.dumps(trace.to_dict(), ensure_ascii=False, indent=2)

    # Generate filename with timestamp
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    safe_name = trace.name.replace(" ", "_").replace("/", "_")[:30]
    filename = f"trace_{safe_name}_{ts}.html"
    filepath = os.path.join(output_dir, filename)

    html = _HTML_TEMPLATE.replace("{{TRACE_DATA}}", trace_json)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)

    return filepath


# ---------------------------------------------------------------------------
# HTML Template – self-contained, dark theme, One Dark Pro inspired
# ---------------------------------------------------------------------------

_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AgentTrace Viewer</title>
<style>
/* ── Reset & Base ── */
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

:root {
  --bg-primary: #282c34;
  --bg-secondary: #21252b;
  --bg-tertiary: #181a1f;
  --bg-hover: #2c313a;
  --bg-active: #333842;
  --bg-input: #1b1d23;
  --border: #3a3f47;
  --border-light: #2c313a;

  --text-primary: #abb2bf;
  --text-secondary: #7f848e;
  --text-bright: #d7dae0;
  --text-muted: #5c6370;

  --accent-blue: #61afef;
  --accent-green: #98c379;
  --accent-red: #e06c75;
  --accent-yellow: #e5c07b;
  --accent-purple: #c678dd;
  --accent-orange: #d19a66;
  --accent-cyan: #56b6c2;

  --status-completed: #98c379;
  --status-failed: #e06c75;
  --status-running: #e5c07b;
  --status-skipped: #5c6370;

  --scrollbar-bg: #21252b;
  --scrollbar-thumb: #3a3f47;
  --scrollbar-thumb-hover: #4a4f57;

  --font-mono: 'JetBrains Mono', 'Fira Code', 'SF Mono', 'Cascadia Code', Consolas, 'Courier New', monospace;
  --font-sans: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Noto Sans SC', sans-serif;

  --tree-indent: 20px;
  --sidebar-width: 340px;
  --header-height: 72px;
}

html { font-size: 14px; }

body {
  font-family: var(--font-sans);
  background: var(--bg-tertiary);
  color: var(--text-primary);
  height: 100vh;
  overflow: hidden;
  -webkit-font-smoothing: antialiased;
}

/* Scrollbar */
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: var(--scrollbar-bg); }
::-webkit-scrollbar-thumb { background: var(--scrollbar-thumb); border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: var(--scrollbar-thumb-hover); }

/* ── Header ── */
.header {
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border);
  padding: 14px 24px;
  display: flex;
  align-items: center;
  gap: 20px;
  height: var(--header-height);
  flex-shrink: 0;
}

.header-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.header-brand svg { width: 28px; height: 28px; }

.header-brand-text {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-bright);
  letter-spacing: -0.3px;
}

.header-brand-tag {
  font-size: 10px;
  color: var(--accent-purple);
  background: rgba(198,120,221,0.12);
  padding: 2px 7px;
  border-radius: 4px;
  font-weight: 600;
  margin-left: 2px;
}

.header-divider {
  width: 1px;
  height: 32px;
  background: var(--border);
  flex-shrink: 0;
}

.header-title {
  font-size: 15px;
  color: var(--text-bright);
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  flex: 1;
  min-width: 0;
}

.header-stats {
  display: flex;
  gap: 6px;
  flex-shrink: 0;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.stat-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: 6px;
  padding: 5px 12px;
  font-size: 12px;
  color: var(--text-primary);
  white-space: nowrap;
}

.stat-chip .stat-icon { font-size: 13px; line-height: 1; }
.stat-chip .stat-value { font-weight: 600; color: var(--text-bright); font-family: var(--font-mono); font-size: 11px; }
.stat-chip .stat-label { color: var(--text-secondary); }

.stat-chip.duration .stat-value { color: var(--accent-cyan); }
.stat-chip.steps .stat-value { color: var(--accent-blue); }
.stat-chip.tokens .stat-value { color: var(--accent-purple); }
.stat-chip.status-ok .stat-value { color: var(--accent-green); }
.stat-chip.status-err .stat-value { color: var(--accent-red); }

/* ── Main Layout ── */
.main {
  display: flex;
  height: calc(100vh - var(--header-height));
}

/* ── Sidebar (Step Tree) ── */
.sidebar {
  width: var(--sidebar-width);
  min-width: var(--sidebar-width);
  background: var(--bg-secondary);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.sidebar-header {
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-light);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-shrink: 0;
}

.sidebar-title {
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.8px;
  color: var(--text-secondary);
}

.sidebar-filters {
  display: flex;
  gap: 2px;
}

.filter-btn {
  background: none;
  border: 1px solid transparent;
  color: var(--text-secondary);
  padding: 3px 8px;
  border-radius: 4px;
  cursor: pointer;
  font-size: 11px;
  font-family: var(--font-sans);
  transition: all 0.15s;
}

.filter-btn:hover { background: var(--bg-hover); color: var(--text-primary); }
.filter-btn.active { background: var(--bg-active); color: var(--text-bright); border-color: var(--border); }

.sidebar-search {
  padding: 8px 12px;
  border-bottom: 1px solid var(--border-light);
  flex-shrink: 0;
}

.sidebar-search input {
  width: 100%;
  background: var(--bg-input);
  border: 1px solid var(--border-light);
  border-radius: 6px;
  padding: 7px 10px 7px 30px;
  color: var(--text-primary);
  font-size: 12px;
  font-family: var(--font-sans);
  outline: none;
  transition: border-color 0.15s;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='%235c6370' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'%3E%3C/circle%3E%3Cline x1='21' y1='21' x2='16.65' y2='16.65'%3E%3C/line%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: 9px center;
}

.sidebar-search input:focus { border-color: var(--accent-blue); }
.sidebar-search input::placeholder { color: var(--text-muted); }

.sidebar-tree {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
}

/* ── Tree Nodes ── */
.tree-node {
  user-select: none;
}

.tree-node-row {
  display: flex;
  align-items: center;
  padding: 5px 12px 5px 0;
  cursor: pointer;
  transition: background 0.1s;
  border-left: 2px solid transparent;
}

.tree-node-row:hover { background: var(--bg-hover); }

.tree-node-row.selected {
  background: var(--bg-active);
  border-left-color: var(--accent-blue);
}

.tree-node-row.search-hidden { display: none; }

.tree-indent {
  flex-shrink: 0;
}

.tree-toggle {
  width: 18px;
  height: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: var(--text-muted);
  transition: transform 0.15s ease;
}

.tree-toggle.expanded { transform: rotate(90deg); }
.tree-toggle.leaf { visibility: hidden; }

.tree-status {
  width: 18px;
  height: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-right: 6px;
  font-size: 12px;
}

.tree-status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.tree-status-dot.completed { background: var(--status-completed); box-shadow: 0 0 6px rgba(152,195,121,0.4); }
.tree-status-dot.failed { background: var(--status-failed); box-shadow: 0 0 6px rgba(224,108,117,0.4); }
.tree-status-dot.running { background: var(--status-running); box-shadow: 0 0 6px rgba(229,192,123,0.4); animation: pulse 1.5s infinite; }
.tree-status-dot.skipped { background: var(--status-skipped); }

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

.tree-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  color: var(--text-primary);
}

.tree-name .type-badge {
  font-size: 9px;
  padding: 1px 5px;
  border-radius: 3px;
  margin-right: 6px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.3px;
  vertical-align: middle;
}

.type-badge.llm_call { background: rgba(97,175,239,0.15); color: var(--accent-blue); }
.type-badge.tool_call { background: rgba(209,154,102,0.15); color: var(--accent-orange); }
.type-badge.decision { background: rgba(198,120,221,0.15); color: var(--accent-purple); }
.type-badge.custom { background: rgba(92,99,112,0.2); color: var(--text-secondary); }

.tree-duration {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
  margin-left: 8px;
  flex-shrink: 0;
}

.tree-children {
  overflow: hidden;
  transition: max-height 0.25s ease-out, opacity 0.2s ease;
}

.tree-children.collapsed {
  max-height: 0 !important;
  opacity: 0;
}

/* ── Detail Panel ── */
.detail {
  flex: 1;
  overflow-y: auto;
  background: var(--bg-primary);
  display: flex;
  flex-direction: column;
}

.detail-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  gap: 12px;
  color: var(--text-muted);
}

.detail-empty svg { width: 64px; height: 64px; opacity: 0.3; }
.detail-empty span { font-size: 14px; }

.detail-content { padding: 20px 28px; }

.detail-header {
  margin-bottom: 24px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-light);
}

.detail-header-top {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}

.detail-step-name {
  font-size: 20px;
  font-weight: 600;
  color: var(--text-bright);
}

.detail-status-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 10px;
  border-radius: 12px;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.detail-status-badge.completed { background: rgba(152,195,121,0.15); color: var(--status-completed); }
.detail-status-badge.failed { background: rgba(224,108,117,0.15); color: var(--status-failed); }
.detail-status-badge.running { background: rgba(229,192,123,0.15); color: var(--status-running); }
.detail-status-badge.skipped { background: rgba(92,99,112,0.15); color: var(--status-skipped); }

.detail-meta-row {
  display: flex;
  gap: 20px;
  flex-wrap: wrap;
}

.detail-meta-item {
  font-size: 12px;
  color: var(--text-secondary);
}

.detail-meta-item span { color: var(--text-bright); font-family: var(--font-mono); }

/* ── Detail Sections ── */
.detail-section {
  margin-bottom: 16px;
}

.detail-section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  padding: 8px 12px;
  background: var(--bg-secondary);
  border: 1px solid var(--border-light);
  border-radius: 8px;
  margin-bottom: 0;
  transition: background 0.15s, border-radius 0.15s;
  user-select: none;
}

.detail-section-header:hover { background: var(--bg-hover); }

.detail-section-header.open { border-radius: 8px 8px 0 0; }

.detail-section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.6px;
  color: var(--text-secondary);
}

.detail-section-title .section-icon { font-size: 14px; }

.detail-section-toggle {
  font-size: 10px;
  color: var(--text-muted);
  transition: transform 0.15s;
}

.detail-section-toggle.open { transform: rotate(180deg); }

.detail-section-body {
  background: var(--bg-input);
  border: 1px solid var(--border-light);
  border-top: none;
  border-radius: 0 0 8px 8px;
  overflow: hidden;
  max-height: 500px;
  transition: max-height 0.25s ease, padding 0.2s ease, opacity 0.2s ease;
}

.detail-section-body.collapsed {
  max-height: 0 !important;
  opacity: 0;
  padding: 0 !important;
}

.detail-section-body pre {
  padding: 14px 16px;
  margin: 0;
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.6;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-word;
  color: var(--text-primary);
}

/* ── Error Section ── */
.detail-section.error-section .detail-section-header {
  border-color: rgba(224,108,117,0.3);
  background: rgba(224,108,117,0.06);
}

.detail-section.error-section .detail-section-body {
  border-color: rgba(224,108,117,0.3);
  background: rgba(224,108,117,0.04);
}

.detail-section.error-section .detail-section-title { color: var(--accent-red); }

.error-text {
  color: var(--accent-red) !important;
  font-weight: 500;
}

/* ── Metadata Table ── */
.meta-table {
  width: 100%;
  border-collapse: collapse;
}

.meta-table tr { border-bottom: 1px solid var(--border-light); }
.meta-table tr:last-child { border-bottom: none; }

.meta-table td {
  padding: 8px 14px;
  font-size: 12.5px;
  vertical-align: top;
}

.meta-table td:first-child {
  color: var(--accent-cyan);
  font-family: var(--font-mono);
  font-weight: 500;
  white-space: nowrap;
  width: 1%;
}

.meta-table td:last-child {
  color: var(--text-bright);
  font-family: var(--font-mono);
  word-break: break-all;
}

/* ── JSON Syntax Highlighting ── */
.json-key { color: var(--accent-cyan); }
.json-string { color: var(--accent-green); }
.json-number { color: var(--accent-orange); }
.json-bool { color: var(--accent-purple); }
.json-null { color: var(--text-muted); font-style: italic; }

/* ── Responsive (basic) ── */
@media (max-width: 900px) {
  :root { --sidebar-width: 260px; }
  .header-stats { display: none; }
}

@media (max-width: 680px) {
  .main { flex-direction: column; }
  .sidebar {
    width: 100%;
    min-width: unset;
    max-height: 40vh;
    border-right: none;
    border-bottom: 1px solid var(--border);
  }
  .detail { min-height: 50vh; }
}
</style>
</head>
<body>

<!-- ── Header ── -->
<div class="header">
  <div class="header-brand">
    <svg viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
      <rect x="2" y="2" width="28" height="28" rx="6" stroke="#61afef" stroke-width="2" fill="rgba(97,175,239,0.08)"/>
      <path d="M10 11h12M10 16h8M10 21h10" stroke="#61afef" stroke-width="2" stroke-linecap="round"/>
      <circle cx="24" cy="21" r="3" fill="#98c379" opacity="0.8"/>
    </svg>
    <span class="header-brand-text">AgentTrace</span>
    <span class="header-brand-tag">v0.1</span>
  </div>
  <div class="header-divider"></div>
  <div class="header-title" id="headerTitle"></div>
  <div class="header-stats" id="headerStats"></div>
</div>

<!-- ── Main ── -->
<div class="main">
  <div class="sidebar">
    <div class="sidebar-header">
      <span class="sidebar-title">Steps</span>
      <div class="sidebar-filters">
        <button class="filter-btn active" data-filter="all">All</button>
        <button class="filter-btn" data-filter="completed">OK</button>
        <button class="filter-btn" data-filter="failed">Fail</button>
      </div>
    </div>
    <div class="sidebar-search">
      <input type="text" id="searchInput" placeholder="Search steps..." />
    </div>
    <div class="sidebar-tree" id="treeContainer"></div>
  </div>
  <div class="detail" id="detailPanel">
    <div class="detail-empty" id="detailEmpty">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="16 18 22 12 16 6"></polyline>
        <polyline points="8 6 2 12 8 18"></polyline>
      </svg>
      <span>Select a step to view details</span>
    </div>
    <div class="detail-content" id="detailContent" style="display:none"></div>
  </div>
</div>

<script>
// ── Trace Data ──
const TRACE = {{TRACE_DATA}};

// ── State ──
let selectedStepId = null;
let currentFilter = "all";
let allSteps = [];

// ── Helpers ──
function $(sel, ctx) { return (ctx || document).querySelector(sel); }
function $$(sel, ctx) { return [...(ctx || document).querySelectorAll(sel)]; }

function formatDuration(ms) {
  if (ms == null) return "—";
  if (ms < 1000) return ms + "ms";
  return (ms / 1000).toFixed(2) + "s";
}

function formatTime(iso) {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    return d.toLocaleString("zh-CN", { hour12: false, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" });
  } catch { return iso; }
}

function escapeHtml(s) {
  if (s == null) return "";
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

// ── JSON Syntax Highlight ──
function highlightJson(obj) {
  if (obj == null) return '<span class="json-null">null</span>';
  const raw = typeof obj === "string" ? obj : JSON.stringify(obj, null, 2);
  return raw.replace(/("(?:\\.|[^"\\])*")\s*:/g, '<span class="json-key">$1</span>:')
    .replace(/:\s*("(?:\\.|[^"\\])*")/g, ': <span class="json-string">$1</span>')
    .replace(/:\s*(-?\d+\.?\d*)/g, ': <span class="json-number">$1</span>')
    .replace(/:\s*(true|false)/g, ': <span class="json-bool">$1</span>')
    .replace(/:\s*(null)/g, ': <span class="json-null">$1</span>')
    // standalone values in arrays
    .replace(/^\s*("(?:\\.|[^"\\])*")\s*([,\]])/gm, '  <span class="json-string">$1</span>$2')
    .replace(/^\s*(-?\d+\.?\d*)\s*([,\]])/gm, '  <span class="json-number">$1</span>$2');
}

// ── Flatten Steps ──
function flattenSteps(steps, depth) {
  depth = depth || 0;
  const result = [];
  for (const s of steps) {
    result.push({ ...s, _depth: depth });
    if (s.children && s.children.length) {
      result.push(...flattenSteps(s.children, depth + 1));
    }
  }
  return result;
}

function findStep(steps, id) {
  for (const s of steps) {
    if (s.id === id) return s;
    if (s.children) {
      const found = findStep(s.children, id);
      if (found) return found;
    }
  }
  return null;
}

function hasFailedDescendant(step) {
  if (step.status === "failed") return true;
  if (step.children) return step.children.some(hasFailedDescendant);
  return false;
}

// ── Render Header ──
function renderHeader() {
  const s = (TRACE.metadata && TRACE.metadata._summary) || {};
  $("#headerTitle").textContent = TRACE.name || "Agent Trace";

  const statusClass = TRACE.status === "completed_with_errors" ? "status-err" : "status-ok";
  const statusText = TRACE.status === "completed_with_errors" ? "Errors" : "Success";

  let html = '';
  html += `<div class="stat-chip duration"><span class="stat-icon">⏱</span><span class="stat-value">${formatDuration(TRACE.duration_ms)}</span><span class="stat-label">total</span></div>`;
  html += `<div class="stat-chip steps"><span class="stat-icon">📋</span><span class="stat-value">${s.total_steps || 0}</span><span class="stat-label">steps</span></div>`;
  if (s.total_tokens) {
    html += `<div class="stat-chip tokens"><span class="stat-icon">🎯</span><span class="stat-value">${s.total_tokens.toLocaleString()}</span><span class="stat-label">tokens</span></div>`;
  }
  html += `<div class="stat-chip ${statusClass}"><span class="stat-icon">${TRACE.status === 'completed_with_errors' ? '⚠' : '✓'}</span><span class="stat-value">${statusText}</span></div>`;

  $("#headerStats").innerHTML = html;
}

// ── Render Tree ──
function renderTree() {
  allSteps = flattenSteps(TRACE.steps);
  const container = $("#treeContainer");
  container.innerHTML = buildTreeHtml(TRACE.steps, 0);
  attachTreeEvents();
}

function buildTreeHtml(steps, depth) {
  let html = '';
  for (const step of steps) {
    const hasChildren = step.children && step.children.length > 0;
    const isSelected = step.id === selectedStepId;
    const isHidden = currentFilter !== "all" && step.status !== currentFilter;

    html += `<div class="tree-node" data-step-id="${step.id}">`;
    html += `<div class="tree-node-row${isSelected ? ' selected' : ''}${isHidden ? ' search-hidden' : ''}" data-step-id="${step.id}">`;
    html += `<span class="tree-indent" style="width:${depth * 20 + 8}px"></span>`;
    html += `<span class="tree-toggle${hasChildren ? ' expanded' : ' leaf'}">▶</span>`;
    html += `<span class="tree-status"><span class="tree-status-dot ${step.status}"></span></span>`;
    html += `<span class="tree-name"><span class="type-badge ${step.step_type}">${step.step_type.replace('_',' ')}</span>${escapeHtml(step.name)}</span>`;
    html += `<span class="tree-duration">${formatDuration(step.duration_ms)}</span>`;
    html += `</div>`;

    if (hasChildren) {
      html += `<div class="tree-children" style="max-height:2000px;opacity:1">`;
      html += buildTreeHtml(step.children, depth + 1);
      html += `</div>`;
    }

    html += `</div>`;
  }
  return html;
}

function attachTreeEvents() {
  // Click on rows
  $$(".tree-node-row").forEach(row => {
    row.addEventListener("click", (e) => {
      const stepId = row.dataset.stepId;
      const toggle = row.querySelector(".tree-toggle");
      const node = row.parentElement;
      const children = node.querySelector(":scope > .tree-children");

      // Toggle children
      if (children && !toggle.classList.contains("leaf")) {
        const isExpanded = toggle.classList.contains("expanded");
        toggle.classList.toggle("expanded", !isExpanded);
        children.classList.toggle("collapsed", isExpanded);
      }

      // Select step
      selectStep(stepId);
    });
  });
}

function selectStep(stepId) {
  // Deselect old
  $$(".tree-node-row.selected").forEach(r => r.classList.remove("selected"));
  // Select new
  const row = $(`.tree-node-row[data-step-id="${stepId}"]`);
  if (row) row.classList.add("selected");

  selectedStepId = stepId;
  renderDetail(stepId);
}

// ── Render Detail ──
function renderDetail(stepId) {
  const step = findStep(TRACE.steps, stepId);
  if (!step) return;

  $("#detailEmpty").style.display = "none";
  const content = $("#detailContent");
  content.style.display = "block";

  let html = '';

  // Header
  html += `<div class="detail-header">`;
  html += `<div class="detail-header-top">`;
  html += `<span class="detail-step-name">${escapeHtml(step.name)}</span>`;
  html += `<span class="detail-status-badge ${step.status}">${step.status}</span>`;
  html += `</div>`;
  html += `<div class="detail-meta-row">`;
  html += `<div class="detail-meta-item">ID: <span>${step.id}</span></div>`;
  html += `<div class="detail-meta-item">Type: <span>${step.step_type}</span></div>`;
  html += `<div class="detail-meta-item">Duration: <span>${formatDuration(step.duration_ms)}</span></div>`;
  html += `<div class="detail-meta-item">Start: <span>${formatTime(step.start_time)}</span></div>`;
  if (step.end_time) {
    html += `<div class="detail-meta-item">End: <span>${formatTime(step.end_time)}</span></div>`;
  }
  html += `</div></div>`;

  // Input
  if (step.input_data != null) {
    html += buildSection("📥", "Input", step.input_data, "input-section");
  }

  // Output
  if (step.output_data != null) {
    html += buildSection("📤", "Output", step.output_data, "output-section");
  }

  // Error
  if (step.error) {
    html += buildSection("🔥", "Error", step.error, "error-section", true);
  }

  // Metadata
  const metaKeys = Object.keys(step.metadata || {});
  if (metaKeys.length > 0) {
    html += buildMetaSection(step.metadata);
  }

  content.innerHTML = html;

  // Attach section toggle events
  $$(".detail-section-header", content).forEach(header => {
    header.addEventListener("click", () => {
      const body = header.nextElementSibling;
      const toggle = header.querySelector(".detail-section-toggle");
      const isOpen = !body.classList.contains("collapsed");
      body.classList.toggle("collapsed", isOpen);
      toggle.classList.toggle("open", !isOpen);
      header.classList.toggle("open", !isOpen);
    });
  });
}

function buildSection(icon, title, data, cls, isError) {
  const jsonStr = typeof data === "string" ? data : JSON.stringify(data, null, 2);
  const highlighted = highlightJson(jsonStr);

  let html = `<div class="detail-section ${cls}${isError ? ' error-section' : ''}">`;
  html += `<div class="detail-section-header open">`;
  html += `<span class="detail-section-title"><span class="section-icon">${icon}</span>${title}</span>`;
  html += `<span class="detail-section-toggle open">▼</span>`;
  html += `</div>`;
  html += `<div class="detail-section-body"><pre class="${isError ? 'error-text' : ''}">${highlighted}</pre></div>`;
  html += `</div>`;
  return html;
}

function buildMetaSection(metadata) {
  let rows = '';
  for (const [k, v] of Object.entries(metadata)) {
    const valStr = typeof v === "object" ? JSON.stringify(v, null, 2) : String(v);
    rows += `<tr><td>${escapeHtml(k)}</td><td>${highlightJson(valStr)}</td></tr>`;
  }

  let html = `<div class="detail-section meta-section">`;
  html += `<div class="detail-section-header open">`;
  html += `<span class="detail-section-title"><span class="section-icon">⚙️</span>Metadata</span>`;
  html += `<span class="detail-section-toggle open">▼</span>`;
  html += `</div>`;
  html += `<div class="detail-section-body"><table class="meta-table">${rows}</table></div>`;
  html += `</div>`;
  return html;
}

// ── Filters ──
$$(".filter-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    $$(".filter-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    currentFilter = btn.dataset.filter;
    applyFilter();
  });
});

function applyFilter() {
  $$(".tree-node").forEach(node => {
    const stepId = node.dataset.stepId;
    const step = findStep(TRACE.steps, stepId);
    if (!step) return;

    const row = node.querySelector(":scope > .tree-node-row");
    const shouldHide = currentFilter !== "all" && step.status !== currentFilter;
    row.classList.toggle("search-hidden", shouldHide);
  });
}

// ── Search ──
$("#searchInput").addEventListener("input", (e) => {
  const query = e.target.value.toLowerCase().trim();
  if (!query) {
    $$(".tree-node-row.search-hidden").forEach(r => r.classList.remove("search-hidden"));
    applyFilter();
    return;
  }

  $$(".tree-node").forEach(node => {
    const stepId = node.dataset.stepId;
    const step = findStep(TRACE.steps, stepId);
    if (!step) return;
    const row = node.querySelector(":scope > .tree-node-row");
    const matches = step.name.toLowerCase().includes(query) ||
                    step.step_type.toLowerCase().includes(query) ||
                    (step.error && step.error.toLowerCase().includes(query));
    row.classList.toggle("search-hidden", !matches);
  });
});

// ── Init ──
renderHeader();
renderTree();

// Auto-select first step
if (TRACE.steps && TRACE.steps.length > 0) {
  selectStep(TRACE.steps[0].id);
  // Ensure first row is visible
  const firstRow = $(".tree-node-row");
  if (firstRow) firstRow.classList.add("selected");
}
</script>
</body>
</html>
"""
