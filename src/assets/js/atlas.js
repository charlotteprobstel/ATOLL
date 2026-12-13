/* Research Atlas: interactive atlas of AI research on ovarian cancer.
   Data comes from research/scraper/build_dashboard.py via src/_data/researchAtlas.json,
   embedded in the page as <script id="atlas-data">. */
(() => {
  const DATA_EL = document.getElementById("atlas-data");
  if (!DATA_EL) return;
  const RAW = JSON.parse(DATA_EL.textContent);
  const ROOT = document.getElementById("ld-root");
  const DICT = RAW.dict;
  const TYPES = ["Original research", "Preprint", "Conference", "Review", "Systematic review", "Other"];
  const TYPE_PILL = ["Research", "Preprint", "Conference", "Review", "Sys. review", "Other"];
  const PRIMARY = new Set([0, 1, 2]);  // primary studies: research, preprints, conference papers
  const SHORT_MOD = {
    "Histopathology / whole-slide images": "Pathology slides", "Blood / serum biomarkers": "Blood markers",
    "Clinical / EHR data": "Clinical / EHR", "Epigenomics / methylation": "Methylation",
    "Metabolomics / lipidomics": "Metabolomics", "Transcriptomics": "Transcript-omics"
  };
  const FAMILIES = [
    { name: "Classical ML", color: "--s1", tags: ["Random forest", "Gradient boosting (XGBoost/LightGBM)", "Support vector machine",
      "Logistic regression", "LASSO / regularised regression", "Artificial neural network / MLP", "Other classical ML (kNN, NB, trees)", "Ensemble"] },
    { name: "CNNs", color: "--s2", tags: ["CNN"] },
    { name: "Transformers", color: "--s3", tags: ["Transformer / attention"] },
    { name: "LLMs / NLP", color: "--s4", tags: ["Foundation model / LLM / NLP"] }
  ].map(f => ({ ...f, idx: f.tags.map(t => DICT.method.indexOf(t)).filter(i => i >= 0) }));

  const P = RAW.papers.map(r => ({
    t: r[0], y: r[1], ty: r[2], j: r[3], url: r[4], c: r[5], task: r[6], mod: r[7], meth: r[8],
    ds: r[9], des: r[10], auc: r[11], cit: r[12], fwci: r[13], ret: r[14] === 1, focus: r[15] === 1, viaOA: r[16] === 1
  }));
  P.forEach(p => {
    p.hay = [p.t, DICT.journal[p.j] || "", ...p.task.map(i => DICT.task[i]), ...p.mod.map(i => DICT.modality[i]),
      ...p.meth.map(i => DICT.method[i]), ...p.ds.map(i => DICT.dataset[i])].join(" ").toLowerCase();
  });
  const YMIN = Math.min(...P.map(p => p.y)), YMAX = Math.max(...P.map(p => p.y));
  const CUR = +RAW.updated.slice(0, 4);
  const DEFAULT_TYPES = [0, 1, 2];
  const S = { from: YMIN, to: YMAX, types: new Set(DEFAULT_TYPES), task: -1, mod: -1, country: -1, q: "", ret: true, focus: true, sort: "new", shown: 25 };

  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = n => n.toLocaleString("en-GB");
  const pct = (a, b) => b ? Math.round(a / b * 100) + "%" : "–";
  const css = name => getComputedStyle(ROOT).getPropertyValue(name).trim();
  const tipAttr = html => ` data-tip="${esc(html)}"`;

  // ---- filters -------------------------------------------------------------------
  function setupFilters() {
    const yrs = []; for (let y = YMIN; y <= YMAX; y++) yrs.push(y);
    $("f-from").innerHTML = yrs.map(y => `<option${y === S.from ? " selected" : ""}>${y}</option>`).join("");
    $("f-to").innerHTML = yrs.map(y => `<option${y === S.to ? " selected" : ""}>${y}</option>`).join("");
    $("f-types").innerHTML = TYPES.map((t, i) => `<button type="button" class="chip" data-i="${i}" aria-pressed="${S.types.has(i)}">${t}</button>`).join("");
    const opts = (all, labels, order) => `<option value="-1">${all}</option>` + order.map(i => `<option value="${i}">${esc(labels[i])}</option>`).join("");
    const byFreq = (key, n) => { const c = countBy(P, key, n); return c.map((v, i) => [v, i]).filter(d => d[0]).sort((a, b) => b[0] - a[0]).map(d => d[1]); };
    $("f-task").innerHTML = opts("All tasks", DICT.task, byFreq("task", DICT.task.length));
    $("f-mod").innerHTML = opts("All data types", DICT.modality, byFreq("mod", DICT.modality.length));
    $("f-country").innerHTML = opts("All countries", DICT.country, byFreq("c", DICT.country.length));

    $("f-from").onchange = e => { S.from = +e.target.value; if (S.to < S.from) { S.to = S.from; $("f-to").value = S.to; } update(); };
    $("f-to").onchange = e => { S.to = +e.target.value; if (S.from > S.to) { S.from = S.to; $("f-from").value = S.from; } update(); };
    $("f-types").onclick = e => {
      const b = e.target.closest(".chip"); if (!b) return;
      const i = +b.dataset.i; S.types.has(i) ? S.types.delete(i) : S.types.add(i);
      b.setAttribute("aria-pressed", S.types.has(i)); update();
    };
    $("f-task").onchange = e => { S.task = +e.target.value; update(); };
    $("f-mod").onchange = e => { S.mod = +e.target.value; update(); };
    $("f-country").onchange = e => { S.country = +e.target.value; update(); };
    let t; $("f-q").oninput = e => { clearTimeout(t); t = setTimeout(() => { S.q = e.target.value; update(); }, 180); };
    $("f-ret").onchange = e => { S.ret = e.target.checked; update(); };
    $("f-focus").onchange = e => { S.focus = e.target.checked; update(); };
    $("f-reset").onclick = () => {
      Object.assign(S, { from: YMIN, to: YMAX, types: new Set(DEFAULT_TYPES), task: -1, mod: -1, country: -1, q: "", ret: true, focus: true });
      $("f-from").value = YMIN; $("f-to").value = YMAX; $("f-q").value = ""; $("f-ret").checked = true; $("f-focus").checked = true;
      document.querySelectorAll("#f-types .chip").forEach(b => b.setAttribute("aria-pressed", S.types.has(+b.dataset.i)));
      update();
    };
    $("t-sort").onchange = e => { S.sort = e.target.value; S.shown = 25; renderTable(current); };
    $("t-more").onclick = () => { S.shown += 25; renderTable(current); };
  }
  function syncSelects() { $("f-task").value = S.task; $("f-mod").value = S.mod; $("f-country").value = S.country; }

  function filtered() {
    const q = S.q.trim().toLowerCase();
    return P.filter(p => p.y >= S.from && p.y <= S.to && S.types.has(p.ty) && !(S.ret && p.ret) && !(S.focus && !p.focus) &&
      (S.task < 0 || p.task.includes(S.task)) && (S.mod < 0 || p.mod.includes(S.mod)) &&
      (S.country < 0 || p.c.includes(S.country)) && (!q || p.hay.includes(q)));
  }
  function countBy(list, key, n) { const a = new Array(n).fill(0); list.forEach(p => p[key].forEach(i => a[i]++)); return a; }

  // ---- generic pieces -------------------------------------------------------------
  function niceMax(v, ticks = 4) {
    if (v <= 0) return { top: 1, step: 1 };
    const raw = v / ticks, mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => s >= raw);
    return { top: Math.ceil(v / step) * step, step };
  }
  function barPath(x, y, w, h, r = 4) {
    r = Math.min(r, w / 2, h);
    if (h <= 0) return "";
    return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
  }
  function empty(msg = "No papers match these filters.") { return `<div class="empty">${msg}</div>`; }

  function barList(el, labels, counts, total, { sel = -1, onPick = null, limit = 99 } = {}) {
    const items = counts.map((v, i) => ({ i, v })).filter(d => d.v > 0).sort((a, b) => b.v - a.v).slice(0, limit);
    if (!items.length) { el.innerHTML = empty(); return; }
    const max = items[0].v;
    el.innerHTML = items.map(d => {
      const tip = `<b>${esc(labels[d.i])}</b><br>${fmt(d.v)} papers · ${pct(d.v, total)} of those shown${onPick ? "<br>Select to filter" : ""}`;
      return `<button type="button" class="bar-row${onPick ? "" : " static"}${d.i === sel ? " is-sel" : ""}" data-i="${d.i}"${tipAttr(tip)} aria-pressed="${d.i === sel}">
        <span class="bar-label">${esc(labels[d.i])}</span>
        <span class="bar-track"><span class="bar-fill" style="width:${(d.v / max * 100).toFixed(2)}%"></span></span>
        <span class="bar-val">${fmt(d.v)}</span></button>`;
    }).join("");
    el.onclick = onPick ? e => { const b = e.target.closest(".bar-row"); if (b) onPick(+b.dataset.i); } : null;
  }

  // ---- renderers -----------------------------------------------------------------
  let current = [];

  function renderTiles(list) {
    const n = list.length;
    const last = CUR - 1, base = CUR - 6;
    const nl = list.filter(p => p.y === last).length, nb = list.filter(p => p.y === base).length;
    const prim = list.filter(p => PRIMARY.has(p.ty));
    const ext = DICT.design.indexOf("External validation");
    const nExt = prim.filter(p => p.des.includes(ext)).length;
    const aucs = list.map(p => p.auc).filter(v => v != null).sort((a, b) => a - b);
    const med = aucs.length ? (aucs.length % 2 ? aucs[(aucs.length - 1) / 2] : (aucs[aucs.length / 2 - 1] + aucs[aucs.length / 2]) / 2) : null;
    const tiles = [
      ["Papers", fmt(n), n === P.length ? "All indexed papers" : `of ${fmt(P.length)} indexed`],
      [`Papers in ${last}`, nl ? fmt(nl) : "–", nb ? `${(nl / nb).toFixed(1)}× the ${base} count (${nb})` : `No papers in ${base} for comparison`],
      ["External validation", prim.length ? pct(nExt, prim.length) : "–", `of ${fmt(prim.length)} primary studies test on an outside cohort`],
      ["Median reported AUC", med != null ? med.toFixed(2) : "–", aucs.length ? `from ${fmt(aucs.length)} abstracts stating an AUC` : "No AUCs in this selection"]
    ];
    $("tiles").innerHTML = tiles.map(([k, v, d]) => `<div class="tile"><span class="k">${k}</span><span class="v">${v}</span><span class="d">${d}</span></div>`).join("");
  }

  function renderYear(list) {
    const el = $("c-year"), W = Math.max(280, el.clientWidth), H = 230, m = { t: 14, r: 6, b: 26, l: 34 };
    const yrs = []; for (let y = S.from; y <= S.to; y++) yrs.push(y);
    const cnt = yrs.map(() => 0); list.forEach(p => { if (p.y >= S.from && p.y <= S.to) cnt[p.y - S.from]++; });
    const { top, step } = niceMax(Math.max(...cnt, 1));
    const iw = W - m.l - m.r, ih = H - m.t - m.b, bw = iw / yrs.length;
    const yScale = v => m.t + ih - v / top * ih;
    const every = Math.max(1, Math.ceil(34 / bw));
    let s = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Papers per year">`;
    for (let v = 0; v <= top + 1e-9; v += step) {
      const y = yScale(v);
      s += `<line x1="${m.l}" x2="${W - m.r}" y1="${y}" y2="${y}" stroke="var(--${v === 0 ? "axis" : "grid"})" stroke-width="1"/>`;
      s += `<text class="axis-text" x="${m.l - 6}" y="${y + 4}" text-anchor="end">${fmt(v)}</text>`;
    }
    yrs.forEach((y, i) => {
      const x = m.l + i * bw + 1, w = Math.max(1, bw - 2), v = cnt[i], h = v / top * ih;
      const partial = y === CUR;
      const tip = `<b>${y}${partial ? " (year to date)" : ""}</b><br>${fmt(v)} papers`;
      s += `<rect x="${m.l + i * bw}" y="${m.t}" width="${bw}" height="${ih}" fill="transparent"${tipAttr(tip)}/>`;
      if (v) s += `<path d="${barPath(x, yScale(v), w, h)}" fill="var(--accent)" fill-opacity="${partial ? 0.5 : 1}" pointer-events="none"/>`;
      if ((yrs.length - 1 - i) % every === 0) s += `<text class="axis-text" x="${x + w / 2}" y="${H - 8}" text-anchor="middle">${y}</text>`;
    });
    el.innerHTML = s + "</svg>";
    $("n-year").textContent = S.to >= CUR ? `${CUR} is shaded lighter because it only runs to ${RAW.updated}.` : "";
  }

  function renderTrend(list) {
    const el = $("c-trend"), W = Math.max(280, el.clientWidth), narrow = W < 520;
    const H = 240, m = { t: 12, r: narrow ? 10 : 96, b: 26, l: 38 };
    const y0 = Math.max(S.from, 2014);
    const yrs = []; for (let y = y0; y <= S.to; y++) yrs.push(y);
    $("l-trend").innerHTML = FAMILIES.map(f => `<li><i style="background:var(${f.color})"></i>${f.name}</li>`).join("");
    const byYear = yrs.map(y => list.filter(p => p.y === y));
    const series = FAMILIES.map(f => ({ ...f, v: byYear.map(ps => ps.length >= 8 ? ps.filter(p => p.meth.some(i => f.idx.includes(i))).length / ps.length : null) }));
    const all = series.flatMap(s => s.v).filter(v => v != null);
    if (!all.length || yrs.length < 2) { el.innerHTML = empty("Not enough papers per year in this selection to show a trend."); return; }
    const { top, step } = niceMax(Math.max(...all) * 100);
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const X = i => m.l + (yrs.length === 1 ? iw / 2 : i / (yrs.length - 1) * iw);
    const Y = v => m.t + ih - v * 100 / top * ih;
    const every = Math.max(1, Math.ceil(40 / (iw / Math.max(1, yrs.length - 1))));
    let s = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Share of papers by method family per year">`;
    for (let v = 0; v <= top + 1e-9; v += step) {
      const y = m.t + ih - v / top * ih;
      s += `<line x1="${m.l}" x2="${m.l + iw}" y1="${y}" y2="${y}" stroke="var(--${v === 0 ? "axis" : "grid"})"/>`;
      s += `<text class="axis-text" x="${m.l - 6}" y="${y + 4}" text-anchor="end">${v}%</text>`;
    }
    yrs.forEach((y, i) => { if ((yrs.length - 1 - i) % every === 0) s += `<text class="axis-text" x="${X(i)}" y="${H - 8}" text-anchor="middle">${y}</text>`; });
    const ends = [];
    series.forEach(se => {
      let d = "", pen = false;
      se.v.forEach((v, i) => { if (v == null) { pen = false; return; } d += `${pen ? "L" : "M"}${X(i).toFixed(1)},${Y(v).toFixed(1)}`; pen = true; });
      s += `<path d="${d}" fill="none" stroke="var(${se.color})" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
      const li = se.v.map((v, i) => v == null ? -1 : i).filter(i => i >= 0).pop();
      if (li != null) { s += `<circle cx="${X(li)}" cy="${Y(se.v[li])}" r="4" fill="var(${se.color})" stroke="var(--card)" stroke-width="2"/>`; ends.push({ y: Y(se.v[li]), x: X(li), se }); }
    });
    if (!narrow) {
      ends.sort((a, b) => a.y - b.y);
      for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 14) ends[i].y = ends[i - 1].y + 14;
      ends.forEach(e => { s += `<text class="lbl-text" x="${e.x + 10}" y="${e.y + 4}">${e.se.name}</text>`; });
    }
    s += `<line id="tr-x" x1="0" x2="0" y1="${m.t}" y2="${m.t + ih}" stroke="var(--axis)" visibility="hidden"/>`;
    s += `<rect id="tr-hit" x="${m.l}" y="${m.t}" width="${iw}" height="${ih}" fill="transparent"/>`;
    el.innerHTML = s + "</svg>";
    const svg = el.querySelector("svg"), hit = el.querySelector("#tr-hit"), xl = el.querySelector("#tr-x");
    hit.addEventListener("pointermove", e => {
      const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * (W / r.width);
      const i = Math.max(0, Math.min(yrs.length - 1, Math.round((px - m.l) / iw * (yrs.length - 1))));
      xl.setAttribute("x1", X(i)); xl.setAttribute("x2", X(i)); xl.setAttribute("visibility", "visible");
      const n = byYear[i].length;
      const rows = series.map(se => `<div class="row"><span><i style="background:${css(se.color)}"></i>${se.name}</span><b>${se.v[i] == null ? "–" : Math.round(se.v[i] * 100) + "%"}</b></div>`).join("");
      showTip(`<b>${yrs[i]}</b> · ${fmt(n)} papers${n < 8 ? " (too few to chart)" : ""}${rows}`, e.clientX, e.clientY);
    });
    hit.addEventListener("pointerleave", () => { xl.setAttribute("visibility", "hidden"); hideTip(); });
  }

  function renderHeat(list) {
    const el = $("h-map");
    const tc = countBy(list, "task", DICT.task.length), mc = countBy(list, "mod", DICT.modality.length);
    const rows = tc.map((v, i) => [v, i]).filter(d => d[0]).sort((a, b) => b[0] - a[0]).map(d => d[1]);
    const cols = mc.map((v, i) => [v, i]).filter(d => d[0]).sort((a, b) => b[0] - a[0]).map(d => d[1]);
    if (!rows.length || !cols.length) { el.innerHTML = empty(); return; }
    const M = rows.map(() => cols.map(() => 0));
    const ri = new Map(rows.map((r, k) => [r, k])), ci = new Map(cols.map((c, k) => [c, k]));
    list.forEach(p => p.task.forEach(t => p.mod.forEach(md => { if (ri.has(t) && ci.has(md)) M[ri.get(t)][ci.get(md)]++; })));
    const max = Math.max(1, ...M.flat());
    let h = `<table class="heat"><thead><tr><th></th>${cols.map(c => `<th scope="col">${esc(SHORT_MOD[DICT.modality[c]] || DICT.modality[c])}</th>`).join("")}</tr></thead><tbody>`;
    rows.forEach((r, a) => {
      h += `<tr><th scope="row">${esc(DICT.task[r])}</th>`;
      cols.forEach((c, b) => {
        const v = M[a][b], k = Math.round(8 + v / max * 92);
        if (!v) { h += `<td class="zero" aria-label="0">·</td>`; return; }
        const tip = `<b>${esc(DICT.task[r])}</b><br>${esc(DICT.modality[c])}<br>${fmt(v)} papers · select to filter`;
        h += `<td data-t="${r}" data-m="${c}" style="background:color-mix(in oklab, var(--accent) ${k}%, var(--card));color:${k > 55 ? "var(--paper)" : "var(--ink)"}"${tipAttr(tip)}>${v}</td>`;
      });
      h += "</tr>";
    });
    el.innerHTML = h + "</tbody></table>";
    el.onclick = e => { const td = e.target.closest("td[data-t]"); if (!td) return; S.task = +td.dataset.t; S.mod = +td.dataset.m; syncSelects(); update(); };
  }

  function renderAUC(list) {
    const el = $("c-auc"), vals = list.map(p => p.auc).filter(v => v != null);
    if (!vals.length) { el.innerHTML = empty("No abstracts in this selection state an AUC."); $("n-auc").textContent = ""; return; }
    const W = Math.max(280, el.clientWidth), H = 220, m = { t: 14, r: 6, b: 34, l: 34 };
    const bins = Array.from({ length: 10 }, (_, i) => 0.5 + i * 0.05), cnt = bins.map(() => 0);
    vals.forEach(v => cnt[Math.min(9, Math.floor((v - 0.5) / 0.05 + 1e-9))]++);
    const { top, step } = niceMax(Math.max(...cnt));
    const iw = W - m.l - m.r, ih = H - m.t - m.b, bw = iw / 10;
    const Y = v => m.t + ih - v / top * ih;
    let s = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Distribution of reported AUC">`;
    for (let v = 0; v <= top + 1e-9; v += step) s += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--${v === 0 ? "axis" : "grid"})"/><text class="axis-text" x="${m.l - 6}" y="${Y(v) + 4}" text-anchor="end">${v}</text>`;
    bins.forEach((b, i) => {
      const x = m.l + i * bw;
      const tip = `<b>AUC ${b.toFixed(2)}–${(b + 0.05).toFixed(2)}</b><br>${fmt(cnt[i])} papers · ${pct(cnt[i], vals.length)}`;
      s += `<rect x="${x}" y="${m.t}" width="${bw}" height="${ih}" fill="transparent"${tipAttr(tip)}/>`;
      if (cnt[i]) s += `<path d="${barPath(x + 1, Y(cnt[i]), bw - 2, cnt[i] / top * ih)}" fill="var(--accent)" pointer-events="none"/>`;
      if (i % (W < 420 ? 2 : 1) === 0) s += `<text class="axis-text" x="${x}" y="${H - 18}" text-anchor="middle">${b.toFixed(2)}</text>`;
    });
    s += `<text class="axis-text" x="${m.l + iw}" y="${H - 18}" text-anchor="end">1.00</text>`;
    s += `<text class="axis-text" x="${m.l + iw / 2}" y="${H - 2}" text-anchor="middle">Highest AUC reported in abstract</text>`;
    el.innerHTML = s + "</svg>";
    const hi = vals.filter(v => v >= 0.9).length;
    $("n-auc").textContent = `${fmt(vals.length)} of ${fmt(list.length)} papers state an AUC. ${pct(hi, vals.length)} report 0.90 or higher.`;
  }

  function renderCited(list) {
    const top = list.filter(p => p.cit != null).sort((a, b) => b.cit - a.cit).slice(0, 8);
    $("l-cited").innerHTML = top.length ? top.map(p => `<li><div><a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.t)}</a>
      <div class="meta">${p.y} · ${esc(DICT.journal[p.j] || "")} · <b>${fmt(p.cit)}</b> citations${p.fwci != null ? ` · FWCI <b>${p.fwci.toFixed(1)}</b>` : ""}</div></div></li>`).join("") : `<li>${empty()}</li>`;
  }

  function tagText(ids, labels, max = 2) {
    if (!ids.length) return `<span class="meta">–</span>`;
    const names = ids.map(i => labels[i]);
    return esc(names.slice(0, max).join(", ")) + (names.length > max ? ` <span class="meta">+${names.length - max}</span>` : "");
  }
  function renderTable(list) {
    // list is already newest-first (papers.csv order)
    const key = { cit: p => p.cit ?? -1, fwci: p => p.fwci ?? -1, auc: p => p.auc ?? -1 }[S.sort];
    const rows = key ? list.slice().sort((a, b) => key(b) - key(a)) : list;
    const shown = rows.slice(0, S.shown);
    $("t-sub").textContent = `${fmt(list.length)} papers match the current filters.`;
    $("t-body").innerHTML = shown.length ? shown.map(p => `<tr>
      <td><div class="t"><a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.t)}</a><span class="meta">${esc(DICT.journal[p.j] || "")}${p.c.length ? " · " + esc(p.c.map(i => DICT.country[i]).slice(0, 3).join(", ")) + (p.c.length > 3 ? " +" + (p.c.length - 3) : "") : ""}</span></div></td>
      <td class="num">${p.y}</td>
      <td><span class="pill${p.ty === 1 ? " pre" : ""}">${TYPE_PILL[p.ty]}</span>${p.ret ? ` <span class="pill ret">Retracted</span>` : ""}</td>
      <td class="tagcell">${tagText(p.task, DICT.task)}</td>
      <td class="tagcell">${tagText(p.mod, DICT.modality)}</td>
      <td class="tagcell">${tagText(p.meth, DICT.method, 3)}</td>
      <td class="num">${p.cit != null ? fmt(p.cit) : "–"}</td></tr>`).join("") : `<tr><td colspan="7">${empty()}</td></tr>`;
    $("t-more").hidden = rows.length <= S.shown;
  }

  function renderDesign(list) {
    const prim = list.filter(p => PRIMARY.has(p.ty)), el = $("b-design");
    if (!prim.length) { el.innerHTML = empty("Turn on Original research, Preprint or Conference to see design features."); return; }
    const c = countBy(prim, "des", DICT.design.length);
    el.innerHTML = DICT.design.map((name, i) => ({ name, v: c[i] })).sort((a, b) => b.v - a.v).map(d => {
      const share = d.v / prim.length;
      const tip = `<b>${esc(d.name)}</b><br>${fmt(d.v)} of ${fmt(prim.length)} primary studies`;
      return `<div class="bar-row static"${tipAttr(tip)}><span class="bar-label">${esc(d.name)}</span>
        <span class="bar-track full"><span class="bar-fill" style="width:${(share * 100).toFixed(2)}%"></span></span>
        <span class="bar-val">${Math.round(share * 100)}%</span></div>`;
    }).join("");
  }

  function update() {
    current = filtered();
    const n = current.length;
    $("f-count").innerHTML = `<b>${fmt(n)}</b> of ${fmt(P.length)} papers`;
    S.shown = 25;
    renderTiles(current);
    renderYear(current);
    renderTrend(current);
    barList($("b-task"), DICT.task, countBy(current, "task", DICT.task.length), n,
      { sel: S.task, onPick: i => { S.task = S.task === i ? -1 : i; syncSelects(); update(); } });
    barList($("b-mod"), DICT.modality, countBy(current, "mod", DICT.modality.length), n,
      { sel: S.mod, onPick: i => { S.mod = S.mod === i ? -1 : i; syncSelects(); update(); } });
    renderHeat(current);
    const cc = countBy(current, "c", DICT.country.length);
    barList($("b-country"), DICT.country, cc, n,
      { sel: S.country, limit: 15, onPick: i => { S.country = S.country === i ? -1 : i; syncSelects(); update(); } });
    const nIntl = current.filter(p => p.c.length > 1).length;
    $("n-country").textContent = n ? `${cc.filter(v => v).length} countries in total. ${pct(nIntl, n)} of papers have authors in more than one country.` : "";
    const dsc = countBy(current, "ds", DICT.dataset.length);
    barList($("b-ds"), DICT.dataset, dsc, n);
    const nDs = current.filter(p => p.ds.length).length;
    $("n-ds").textContent = n ? `${pct(nDs, n)} of papers name at least one of these datasets.` : "";
    renderDesign(current);
    renderAUC(current);
    renderCited(current);
    renderTable(current);
  }

  // ---- tooltip -------------------------------------------------------------------
  const tip = $("tip");
  function showTip(html, x, y) {
    tip.innerHTML = html; tip.hidden = false;
    const r = tip.getBoundingClientRect(), vw = innerWidth, vh = innerHeight;
    let left = x + 14, top = y + 14;
    if (left + r.width > vw - 8) left = x - r.width - 14;
    if (top + r.height > vh - 8) top = y - r.height - 14;
    tip.style.left = Math.max(8, left) + "px"; tip.style.top = Math.max(8, top) + "px";
  }
  function hideTip() { tip.hidden = true; }
  document.addEventListener("pointermove", e => {
    if (e.target.id === "tr-hit") return;
    const t = e.target.closest && e.target.closest("[data-tip]");
    t ? showTip(t.getAttribute("data-tip"), e.clientX, e.clientY) : (e.target.closest && !e.target.closest("#c-trend") && hideTip());
  });
  document.addEventListener("scroll", hideTip, { passive: true });

  // ---- boot ----------------------------------------------------------------------
  $("q-text").textContent = "Europe PMC query: " + RAW.query;
  $("q-oa").textContent = "OpenAlex query (title and abstract): " + RAW.openalex_query;
  const nOA = P.filter(p => p.viaOA).length;
  $("lede").textContent = `${fmt(P.length)} papers applying machine learning, deep learning and AI to ovarian cancer, published ${YMIN}–${YMAX}. ${fmt(P.length - nOA)} come from Europe PMC and ${fmt(nOA)} from OpenAlex, which adds conference papers, engineering venues and journals outside PubMed. Primary studies about ovarian cancer are shown by default. Use the filters to add reviews or papers that mention ovarian cancer only in passing.`;
  setupFilters();
  update();
  let rz; new ResizeObserver(() => { clearTimeout(rz); rz = setTimeout(() => { renderYear(current); renderTrend(current); renderAUC(current); }, 120); }).observe($("c-year"));
})();
