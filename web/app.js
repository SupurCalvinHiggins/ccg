(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const EMBEDDED = JSON.parse($("data").textContent);
  const RUN_ORDER = ["quote", "participant"];

  $("panel-toggle").addEventListener("click", () => {
    const closed = document.body.classList.toggle("panel-closed");
    $("panel-toggle").setAttribute("aria-expanded", String(!closed));
    window.dispatchEvent(new Event("resize"));
  });

  function cacheOp(mode, op) {
    return new Promise((resolve, reject) => {
      const open = indexedDB.open("ccg-cache", 1);
      open.onupgradeneeded = () => open.result.createObjectStore("results");
      open.onerror = () => reject(open.error);
      open.onsuccess = () => {
        const tx = open.result.transaction("results", mode);
        const req = op(tx.objectStore("results"));
        tx.oncomplete = () => resolve(req.result);
        tx.onerror = () => reject(tx.error);
      };
    });
  }
  const cache = {
    get: (key) => cacheOp("readonly", (s) => s.get(key)).catch(() => undefined),
    put: (key, value) => cacheOp("readwrite", (s) => s.put(value, key)).catch(() => undefined),
    keys: () => cacheOp("readonly", (s) => s.getAllKeys()).catch(() => []),
    clear: () => cacheOp("readwrite", (s) => s.clear()).catch(() => undefined),
  };
  const cacheKey = (hash, nPerm, seed) => `${hash}|${nPerm}|${seed}`;

  if (EMBEDDED) start(EMBEDDED);
  else uploader();

  function components(ids, links) {
    const index = new Map(ids.map((id, i) => [id, i]));
    const adj = ids.map(() => []);
    for (const l of links) {
      const a = index.get(l.a), b = index.get(l.b);
      adj[a].push(b);
      adj[b].push(a);
    }
    const seen = new Array(ids.length).fill(false);
    const parts = [];
    for (let s = 0; s < ids.length; s++) {
      if (seen[s]) continue;
      const members = [s];
      seen[s] = true;
      for (let k = 0; k < members.length; k++) {
        for (const v of adj[members[k]]) if (!seen[v]) { seen[v] = true; members.push(v); }
      }
      parts.push({ ids: members.map((v) => ids[v]), d: distances(members, adj) });
    }
    return parts;
  }

  function randomLayout(ids) {
    const spread = 120 * Math.sqrt(ids.length + 1);
    return new Map(ids.map((id) => [id, { x: (Math.random() - 0.5) * spread, y: (Math.random() - 0.5) * spread }]));
  }

  function distances(members, adj) {
    const n = members.length;
    const local = new Map(members.map((v, i) => [v, i]));
    return members.map((src) => {
      const dist = new Array(n).fill(Infinity);
      dist[local.get(src)] = 0;
      const queue = [src];
      for (let k = 0; k < queue.length; k++) {
        const u = queue[k], du = dist[local.get(u)];
        for (const v of adj[u]) if (dist[local.get(v)] === Infinity) { dist[local.get(v)] = du + 1; queue.push(v); }
      }
      return dist;
    });
  }

  function uploader() {
    const runner = $("runner");
    const form = $("upload");
    const run = $("run");
    const progress = $("progress");
    const bar = progress.querySelector(".bar span");
    const runError = $("run-error");
    const newrun = $("newrun");
    const runbox = $("runbox");
    let started = false;

    runner.hidden = false;
    $("empty-card").appendChild(runner);
    $("empty").hidden = false;
    $("panel").hidden = true;

    function showProgress(text, frac = 0) {
      form.hidden = true;
      $("upload-help").hidden = true;
      runError.hidden = true;
      progress.hidden = false;
      $("job").textContent = text;
      bar.style.width = (100 * frac).toFixed(1) + "%";
    }
    function showForm(error = "") {
      form.hidden = false;
      $("upload-help").hidden = false;
      progress.hidden = true;
      runError.hidden = !error;
      runError.textContent = error;
      run.disabled = false;
    }

    function setRunbox(open) {
      runbox.hidden = !open;
      newrun.setAttribute("aria-expanded", String(open));
    }
    newrun.addEventListener("click", () => setRunbox(runbox.hidden));
    document.addEventListener("click", (e) => {
      if (!runbox.hidden && !runbox.contains(e.target) && !newrun.contains(e.target)) setRunbox(false);
    });

    async function poll() {
      let st;
      try {
        st = await (await fetch("api/status", { cache: "no-store" })).json();
      } catch (e) {
        return showForm("Lost contact with the server.");
      }
      if (st.state === "running") {
        const k = Math.max(0, RUN_ORDER.indexOf(st.mode));
        const frac = (k * st.total + st.done) / (RUN_ORDER.length * st.total);
        showProgress(st.mode ? `${st.mode} ${st.done.toLocaleString()} / ${st.total.toLocaleString()}` : "Starting…", frac);
        setTimeout(poll, 500);
      } else if (st.state === "done") {
        if (started) return location.reload();
        const m = st.result.meta;
        if (m.hash) await cache.put(cacheKey(m.hash, st.result.units.quote.n_perm, m.seed), st.result);
        show(st.result);
      } else if (st.state === "error") {
        showForm(st.error);
      }
    }

    function show(result) {
      started = true;
      showForm();
      runbox.appendChild(runner);
      newrun.hidden = false;
      start(result);
    }

    async function showCached(key, name) {
      const result = await cache.get(key);
      if (!result) return false;
      result.meta.source = name;
      if (started) {
        sessionStorage.setItem("ccg.show", JSON.stringify([key, name]));
        location.reload();
      } else {
        show(result);
      }
      return true;
    }

    async function submit(file, useCache = true) {
      if (!file) return showForm("Choose an .atlasti file first.");
      const nPerm = $("nperm").value, seed = $("seed").value;
      const suffix = `|${nPerm}|${seed}`;
      const cached = useCache ? (await cache.keys()).filter((k) => String(k).endsWith(suffix)).map((k) => k.slice(0, -suffix.length)) : [];
      const qs = new URLSearchParams({ n_perm: nPerm, seed, name: file.name, cached: cached.join(",") });
      run.disabled = true;
      if (started) setRunbox(true);
      showProgress("Uploading…");
      try {
        const res = await fetch("api/run?" + qs, { method: "POST", body: file, headers: { "Content-Type": file.type || "application/octet-stream" } });
        const body = await res.json();
        if (!res.ok) return showForm(body.error);
        if (body.state === "cached") {
          if (await showCached(cacheKey(body.hash, nPerm, seed), file.name)) return;
          return submit(file, false);
        }
      } catch (err) {
        return showForm("Upload failed: " + err.message);
      }
      poll();
    }

    form.addEventListener("submit", (e) => {
      e.preventDefault();
      submit($("file").files[0]);
    });

    let depth = 0;
    const isFileDrag = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
    document.addEventListener("dragenter", (e) => {
      if (!isFileDrag(e)) return;
      depth++;
      document.body.classList.add("dragging");
    });
    document.addEventListener("dragleave", (e) => {
      if (isFileDrag(e) && --depth <= 0) document.body.classList.remove("dragging");
    });
    document.addEventListener("dragover", (e) => { if (isFileDrag(e)) e.preventDefault(); });
    document.addEventListener("drop", (e) => {
      if (!isFileDrag(e)) return;
      e.preventDefault();
      depth = 0;
      document.body.classList.remove("dragging");
      if (!run.disabled) submit(e.dataTransfer.files[0]);
    });

    (async () => {
      const version = document.querySelector('meta[name="ccg-version"]').content;
      if ((await cache.get("version")) !== version) {
        await cache.clear();
        await cache.put("version", version);
      }
      const pending = sessionStorage.getItem("ccg.show");
      sessionStorage.removeItem("ccg.show");
      if (pending) {
        const [key, name] = JSON.parse(pending);
        if (await showCached(key, name)) return;
      }
      poll();
    })();
  }


  function start(DATA) {
    const N_SLOTS = 16;
    const STORE = "ccg.settings.v2";
    const DEFAULTS = {
      unit: "quote",
      cullBy: "q",
      threshold: 0.05,
      correction: "bh",
      widthBy: "npmi",
      shadeBy: "npmi",
      resolution: 1,
      isolated: false,
      spacing: 100,
    };
    const CHOICES = {
      unit: ["quote", "participant"],
      cullBy: ["q", "count", "npmi"],
      correction: ["bh", "by"],
      widthBy: ["q", "npmi", "count"],
      shadeBy: ["q", "npmi", "count"],
    };
    const THRESHOLD_DEFAULT = { q: 0.05, count: 1, npmi: 0.2 };
    const KIND_LABEL = { q: "q-value", count: "count", npmi: "NPMI" };

    const state = loadSettings();

    function loadSettings() {
      const s = { ...DEFAULTS };
      try {
        const saved = JSON.parse(localStorage.getItem(STORE) || "{}");
        for (const k of Object.keys(DEFAULTS)) if (typeof saved[k] === typeof DEFAULTS[k]) s[k] = saved[k];
      } catch (e) {}
      for (const [k, allowed] of Object.entries(CHOICES)) if (!allowed.includes(s[k])) s[k] = DEFAULTS[k];
      return s;
    }
    function saveSettings() {
      try { localStorage.setItem(STORE, JSON.stringify(state)); } catch (e) {}
    }

    const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
    const isQ = () => state.cullBy === "q";
    const usesQ = () => [state.cullBy, state.widthBy, state.shadeBy].includes("q");
    const qOf = (s) => s["q_" + state.correction];
    const qFloor = (unit = state.unit) => DATA.units[unit].min_attainable_q[state.correction];
    const strength = (l, kind) => {
      const s = l[state.unit];
      return kind === "q" ? -Math.log10(qOf(s)) : s[kind];
    };

    const nodes = DATA.codes.map((c, k) => ({ ...c, idx: k }));
    const nodeById = new Map(nodes.map((n) => [n.id, n]));

    const allLinks = DATA.pairs.map((d) => ({
      id: DATA.codes[d.a].id + "|" + DATA.codes[d.b].id,
      a: DATA.codes[d.a].id,
      b: DATA.codes[d.b].id,
      quote: d.quote,
      participant: d.participant,
    }));

    function communities(visNodes, links) {
      const comm = new Map();
      const g = new graphology.Graph({ type: "undirected" });
      for (const l of links) {
        if (!g.hasNode(l.a)) g.addNode(l.a);
        if (!g.hasNode(l.b)) g.addNode(l.b);
        g.addEdge(l.a, l.b, { weight: Math.max(strength(l, state.widthBy), 0) + 1e-6 });
      }
      if (g.size > 0) {
        const res = graphologyLibrary.communitiesLouvain(g, {
          resolution: state.resolution,
          getEdgeWeight: "weight",
          rng: d3.randomLcg(42),
        });
        for (const [id, c] of Object.entries(res)) comm.set(id, "c" + c);
      }
      for (const n of visNodes) if (!comm.has(n.id)) comm.set(n.id, "solo:" + n.id);
      return comm;
    }

    let prevSlot = new Map();
    function assignSlots(comm) {
      const groups = d3.groups([...comm.keys()], (id) => comm.get(id))
        .map(([key, ids]) => ({ key, ids }))
        .filter((g) => g.ids.length >= 2)
        .sort((x, y) => y.ids.length - x.ids.length);
      const cand = [];
      groups.forEach((g, gi) => {
        const tally = d3.rollup(g.ids.filter((id) => prevSlot.get(id) >= 0), (v) => v.length, (id) => prevSlot.get(id));
        for (const [slot, n] of tally) cand.push({ gi, slot, n });
      });
      cand.sort((x, y) => y.n - x.n || groups[y.gi].ids.length - groups[x.gi].ids.length);
      const groupSlot = new Map();
      const used = new Set();
      for (const c of cand) {
        if (groupSlot.has(c.gi) || used.has(c.slot)) continue;
        groupSlot.set(c.gi, c.slot);
        used.add(c.slot);
      }
      groups.forEach((g, gi) => {
        if (groupSlot.has(gi)) return;
        const free = d3.range(N_SLOTS).find((s) => !used.has(s));
        groupSlot.set(gi, free === undefined ? -1 : free);
        if (free !== undefined) used.add(free);
      });
      const slot = new Map();
      for (const id of comm.keys()) slot.set(id, -1);
      groups.forEach((g, gi) => g.ids.forEach((id) => slot.set(id, groupSlot.get(gi))));
      prevSlot = slot;
      return { slot, groups: groups.map((g, gi) => ({ ...g, slot: groupSlot.get(gi) })) };
    }


    let palette = [];
    let otherColor = "#999";
    let ink = {};
    function readColors() {
      const cs = getComputedStyle(document.documentElement);
      const v = (k) => cs.getPropertyValue(k).trim();
      palette = d3.range(1, N_SLOTS + 1).map((i) => v("--s" + i));
      otherColor = v("--other");
      ink = {
        label: v("--label"), surface: v("--surface"), faint: v("--hairline"),
        weak: v("--edge-weak"), strong: v("--edge-strong"),
      };
    }
    const slotColor = (s) => (s >= 0 ? palette[s] : otherColor);

    const shadeOf = (l) => d3.interpolateLab(ink.weak, ink.strong)(l.sn);


    const MAX_SIZE = 40;
    const FONT_SIZE = 14;
    const nodeSize = (d) => Math.min(MAX_SIZE, 8 + 2 * d.degree);
    const fontFamily = getComputedStyle(document.body).fontFamily;

    function nodeStyle(d, dim) {
      const c = slotColor(current.slot.get(d.id));
      return {
        id: d.id,
        label: d.id,
        size: nodeSize(d),
        opacity: dim ? 0.15 : 1,
        color: { background: c, border: ink.surface, highlight: { background: c, border: ink.label }, hover: { background: c, border: ink.label } },
        font: { color: dim ? ink.faint : ink.label, strokeColor: ink.surface },
      };
    }
    function edgeStyle(l, dim) {
      return {
        id: l.id,
        from: l.a,
        to: l.b,
        width: 0.5 + 5 * l.wn,
        color: { color: shadeOf(l), highlight: ink.label, hover: ink.label, opacity: dim ? 0.05 : 0.8 },
      };
    }

    const main = document.querySelector("main");
    const tip = $("tip");
    const nodeData = new vis.DataSet();
    const edgeData = new vis.DataSet();
    const network = new vis.Network($("graph"), { nodes: nodeData, edges: edgeData }, {
      physics: false,
      layout: { randomSeed: 1 },
      nodes: { shape: "dot", borderWidth: 1.5, font: { size: FONT_SIZE, face: fontFamily, strokeWidth: 3 } },
      edges: { smooth: false, hoverWidth: 0, selectionWidth: 0 },
      interaction: { hover: true },
    });

    const STIFFNESS = 0.8, DAMPING = 0.5, PUSH = 0.5, MAX_STEP = 15, GAP = 30;
    let sim = null, held = -1, frame = 0, fitWhenSettled = false;

    function prepare() {
      const ids = current.parts.flatMap((p) => p.ids);
      const n = ids.length;
      const part = new Int32Array(n);
      let pairs = 0;
      current.parts.forEach((p) => { pairs += (p.ids.length * (p.ids.length - 1)) / 2; });
      const pa = new Int32Array(pairs), pb = new Int32Array(pairs);
      const rest = new Float64Array(pairs), kpair = new Float64Array(pairs);
      let start = 0, k = 0;
      current.parts.forEach((p, g) => {
        const m = p.ids.length;
        const weight = p.d.map((row, i) => row.reduce((a, dij, j) => a + (i === j ? 0 : 1 / (dij * dij)), 0));
        for (let i = 0; i < m; i++) {
          part[start + i] = g;
          for (let j = i + 1; j < m; j++, k++) {
            const d2 = p.d[i][j] * p.d[i][j];
            pa[k] = start + i;
            pb[k] = start + j;
            rest[k] = p.d[i][j] * state.spacing;
            kpair[k] = STIFFNESS / (d2 * Math.max(weight[i], weight[j]));
          }
        }
        start += m;
      });
      const body = ids.map((id) => network.body.nodes[id]);
      const radius = Float64Array.from(ids, (id) => nodeSize(nodeById.get(id)));
      const x = new Float64Array(n), y = new Float64Array(n);
      body.forEach((node, i) => { x[i] = node.x; y[i] = node.y; });
      sim = {
        ids, index: new Map(ids.map((id, i) => [id, i])), body, radius, part, pa, pb, rest, kpair, x, y,
        vx: new Float64Array(n), vy: new Float64Array(n), fx: new Float64Array(n), fy: new Float64Array(n),
      };
    }

    function nearbyPairs(x, y, visit) {
      const size = Math.max(state.spacing, 2 * MAX_SIZE + GAP);
      const grid = new Map();
      for (let i = 0; i < x.length; i++) {
        const key = Math.floor(x[i] / size) * 1e6 + Math.floor(y[i] / size);
        const cell = grid.get(key);
        if (cell) cell.push(i); else grid.set(key, [i]);
      }
      for (let i = 0; i < x.length; i++) {
        const cx = Math.floor(x[i] / size), cy = Math.floor(y[i] / size);
        for (let ox = -1; ox <= 1; ox++) {
          for (let oy = -1; oy <= 1; oy++) {
            const cell = grid.get((cx + ox) * 1e6 + cy + oy);
            if (cell) for (const j of cell) if (j > i) visit(i, j);
          }
        }
      }
    }

    function simulate() {
      const { body, radius, part, pa, pb, rest, kpair, x, y, vx, vy, fx, fy } = sim;
      const n = x.length;
      if (held >= 0) { x[held] = body[held].x; y[held] = body[held].y; }
      fx.fill(0);
      fy.fill(0);
      for (let k = 0; k < pa.length; k++) {
        const a = pa[k], b = pb[k];
        const dx = x[b] - x[a], dy = y[b] - y[a];
        const len = Math.sqrt(dx * dx + dy * dy) || 1e-9;
        const s = (kpair[k] * (len - rest[k])) / len;
        fx[a] += s * dx; fy[a] += s * dy;
        fx[b] -= s * dx; fy[b] -= s * dy;
      }
      nearbyPairs(x, y, (i, j) => {
        const dx = x[j] - x[i], dy = y[j] - y[i];
        const len = Math.sqrt(dx * dx + dy * dy) || 1e-9;
        const touch = radius[i] + radius[j] + GAP;
        const cutoff = part[i] === part[j] ? touch : Math.max(state.spacing, touch);
        if (len >= cutoff) return;
        const f = (PUSH * (cutoff - len)) / len;
        fx[i] -= f * dx; fy[i] -= f * dy;
        fx[j] += f * dx; fy[j] += f * dy;
      });
      let moved = 0;
      for (let i = 0; i < n; i++) {
        if (i === held) continue;
        let ux = (vx[i] + fx[i]) * DAMPING, uy = (vy[i] + fy[i]) * DAMPING;
        const speed = Math.sqrt(ux * ux + uy * uy);
        if (speed > MAX_STEP) { ux *= MAX_STEP / speed; uy *= MAX_STEP / speed; }
        vx[i] = ux;
        vy[i] = uy;
        if (speed > moved) moved = speed;
        x[i] += ux;
        y[i] += uy;
        body[i].x = x[i];
        body[i].y = y[i];
      }
      if (fitWhenSettled) network.fit();
      else network.redraw();
      if (held >= 0 || moved > 0.05) {
        frame = requestAnimationFrame(simulate);
      } else {
        stopSimulation();
        fitWhenSettled = false;
      }
    }

    function startSimulation() {
      stopSimulation();
      prepare();
      frame = requestAnimationFrame(simulate);
    }

    function stopSimulation() {
      cancelAnimationFrame(frame);
      frame = 0;
      held = -1;
      if (sim) nodeData.update(sim.ids.map((id, i) => ({ id, x: sim.x[i], y: sim.y[i] })));
      sim = null;
    }

    function reshuffle() {
      stopSimulation();
      const ids = current.visNodes.map((n) => n.id);
      const layout = randomLayout(ids);
      nodeData.update(ids.map((id) => ({ id, ...layout.get(id) })));
      network.fit();
      fitWhenSettled = true;
      startSimulation();
    }


    let current = { links: [], visNodes: [], groups: [], slot: new Map(), parts: [] };

    function update() {
      const cutoff = threshold();
      const keep = (l) => {
        const s = l[state.unit];
        if (s.count < 1) return false;
        return isQ() ? qOf(s) <= cutoff : s[state.cullBy] >= cutoff;
      };
      const links = allLinks.filter(keep);

      for (const n of nodes) n.degree = 0;
      for (const l of links) {
        nodeById.get(l.a).degree++;
        nodeById.get(l.b).degree++;
      }
      const visNodes = nodes.filter((n) => n.degree > 0 || state.isolated);

      const spread = (kind) => {
        const [lo, hi] = d3.extent(links, (l) => strength(l, kind));
        return (v) => (hi > lo ? (v - lo) / (hi - lo) : 0.5);
      };
      const top = -Math.log10(qFloor());
      const wn = spread(state.widthBy);
      const sn = state.shadeBy === "q" ? (v) => (top > 0 ? clamp(v / top, 0, 1) : 0) : spread(state.shadeBy);
      for (const l of links) {
        l.wn = wn(strength(l, state.widthBy));
        l.sn = sn(strength(l, state.shadeBy));
      }

      const { slot, groups } = assignSlots(communities(visNodes, links));
      current = { links, visNodes, groups, slot };
      dimmed = { nodes: new Set(), edges: new Set() };

      stopSimulation();
      const pos = network.getPositions();
      const keepNodes = new Set(visNodes.map((n) => n.id));
      const keepEdges = new Set(links.map((l) => l.id));
      edgeData.remove(edgeData.getIds().filter((id) => !keepEdges.has(id)));
      nodeData.remove(nodeData.getIds().filter((id) => !keepNodes.has(id)));
      current.parts = components(visNodes.map((n) => n.id), links);
      const layout = Object.keys(pos).length ? null : randomLayout(visNodes.map((n) => n.id));
      nodeData.update(visNodes.map((n) => {
        const item = nodeStyle(n, false);
        if (layout) {
          Object.assign(item, layout.get(n.id));
        } else if (!pos[n.id]) {
          const nb = links
            .filter((l) => l.a === n.id || l.b === n.id)
            .map((l) => pos[l.a === n.id ? l.b : l.a])
            .filter(Boolean);
          if (nb.length) {
            item.x = d3.mean(nb, (p) => p.x) + (Math.random() - 0.5) * 80;
            item.y = d3.mean(nb, (p) => p.y) + (Math.random() - 0.5) * 80;
          }
        }
        return item;
      }));
      edgeData.update(links.map((l) => edgeStyle(l, false)));
      if (layout) {
        network.fit();
        fitWhenSettled = true;
      }
      startSimulation();

      renderStats(links, visNodes, groups);
      renderShadeKey();
    }


    function fmt(x) {
      return x < 0.001 ? x.toExponential(1) : d3.format(".3~g")(x);
    }

    function el(tag, className, text) {
      const e = document.createElement(tag);
      if (className) e.className = className;
      if (text !== undefined) e.textContent = text;
      return e;
    }
    const b = (text) => el("b", "", text);
    const k = (text) => el("span", "k", text);
    const br = () => el("br");
    function showTip(...parts) {
      tip.replaceChildren(...parts);
      tip.hidden = false;
    }
    function moveTip(x, y) {
      const w = tip.offsetWidth;
      tip.style.left = Math.min(x + 14, main.clientWidth - w - 8) + "px";
      tip.style.top = y + 14 + "px";
    }
    main.addEventListener("mousemove", (e) => {
      if (tip.hidden) return;
      const r = main.getBoundingClientRect();
      moveTip(e.clientX - r.left, e.clientY - r.top);
    });

    let dimmed = { nodes: new Set(), edges: new Set() };
    function setDim(nodeIds, edgeIds) {
      const flip = (now, next, items, style) => {
        const changed = items.filter((x) => now.has(x.id) !== next.has(x.id));
        return changed.map((x) => style(x, next.has(x.id)));
      };
      nodeData.update(flip(dimmed.nodes, nodeIds, current.visNodes, nodeStyle));
      edgeData.update(flip(dimmed.edges, edgeIds, current.links, edgeStyle));
      dimmed = { nodes: nodeIds, edges: edgeIds };
    }

    let dragging = false;
    network.on("dragStart", (p) => {
      dragging = true;
      clearHover();
      if (!p.nodes.length) return;
      if (!frame) startSimulation();
      held = sim.index.get(String(p.nodes[0])) ?? -1;
    });
    network.on("dragEnd", () => { dragging = false; held = -1; });

    network.on("hoverNode", ({ node, pointer }) => {
      if (dragging) return;
      const d = nodeById.get(node);
      const nb = new Set([node]);
      for (const l of current.links) {
        if (l.a === node) nb.add(l.b);
        if (l.b === node) nb.add(l.a);
      }
      setDim(
        new Set(current.visNodes.filter((n) => !nb.has(n.id)).map((n) => n.id)),
        new Set(current.links.filter((l) => l.a !== node && l.b !== node).map((l) => l.id)));
      const s = current.slot.get(node);
      showTip(
        b(d.id), br(),
        k("links"), ` ${d.degree} · `,
        k("color group"), ` ${s >= 0 ? "#" + (s + 1) : "none"}`, br(),
        ...(state.unit === "quote"
          ? [k("quotes"), ` ${d.n_quotes}`]
          : [k("participants"), ` ${d.n_participants}`]));
      moveTip(pointer.DOM.x, pointer.DOM.y);
    });

    network.on("hoverEdge", ({ edge, pointer }) => {
      if (dragging) return;
      const l = current.links.find((o) => o.id === edge);
      if (!l) return;
      const em = (unit, kind, text) =>
        (unit === state.unit && [state.cullBy, state.widthBy, state.shadeBy].includes(kind) ? b(text) : String(text));
      const row = (unit, label) => {
        const s = l[unit];
        return [
          k(label), " ", em(unit, "count", s.count), " · ",
          k("NPMI"), " ", em(unit, "npmi", d3.format(".2f")(s.npmi)), " · ",
          k("q-value"), " ", em(unit, "q", fmt(qOf(s))),
        ];
      };
      showTip(
        b(l.a), " – ", b(l.b), br(),
        ...row(state.unit, state.unit === "quote" ? "quotes with both" : "participants with both"));
      moveTip(pointer.DOM.x, pointer.DOM.y);
    });

    function clearHover() {
      tip.hidden = true;
      setDim(new Set(), new Set());
    }
    network.on("blurNode", clearHover);
    network.on("blurEdge", clearHover);

    function showQuotes(title, list) {
      const byParticipant = new Map();
      for (const q of list) {
        if (!byParticipant.has(q.p)) byParticipant.set(q.p, []);
        byParticipant.get(q.p).push(q);
      }
      $("quotes-title").textContent = `${title} — ${list.length} quote${list.length === 1 ? "" : "s"}`;
      const out = [];
      const sorted = [...byParticipant].sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true }));
      for (const [p, qs] of sorted) {
        const h = document.createElement("h3");
        h.textContent = p;
        out.push(h);
        for (const q of qs) {
          const div = document.createElement("div");
          div.className = "q";
          const text = document.createElement("p");
          if (q.t) text.textContent = q.t;
          else { text.textContent = "text unavailable"; text.className = "na"; }
          const codes = document.createElement("div");
          codes.className = "codes";
          codes.textContent = q.c.map((k) => DATA.codes[k].id).join(", ");
          div.append(text, codes);
          out.push(div);
        }
      }
      $("quotes-list").replaceChildren(...out);
      $("quotes-list").scrollTop = 0;
      $("quotes").hidden = false;
    }
    const closeQuotes = () => { $("quotes").hidden = true; };
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeQuotes(); });

    network.on("click", ({ nodes: clickedNodes, edges: clickedEdges }) => {
      if (!DATA.quotes) return;
      if (clickedNodes.length) {
        const k = nodeById.get(clickedNodes[0]).idx;
        showQuotes(clickedNodes[0], DATA.quotes.filter((q) => q.c.includes(k)));
      } else if (clickedEdges.length) {
        const l = current.links.find((o) => o.id === clickedEdges[0]);
        if (!l) return;
        const a = nodeById.get(l.a).idx, b = nodeById.get(l.b).idx;
        let list;
        if (state.unit === "quote") {
          list = DATA.quotes.filter((q) => q.c.includes(a) && q.c.includes(b));
        } else {
          const has = (k) => new Set(DATA.quotes.filter((q) => q.c.includes(k)).map((q) => q.p));
          const withA = has(a), withB = has(b);
          list = DATA.quotes.filter((q) => withA.has(q.p) && withB.has(q.p) && (q.c.includes(a) || q.c.includes(b)));
        }
        showQuotes(`${l.a} – ${l.b}`, list);
      } else {
        closeQuotes();
      }
    });


    function renderStats(links, visNodes, groups) {
      $("stats").textContent = `${links.length} edges · ${visNodes.length} codes · ${groups.length} color groups`;
    }

    function renderShadeKey() {
      $("shade-key").querySelector(".ramp").style.background = `linear-gradient(to right, ${ink.weak}, ${ink.strong})`;
      let lo = "q 1";
      let hi = "q " + fmt(qFloor());
      if (state.shadeBy !== "q") {
        const [a, b] = d3.extent(current.links, (l) => l[state.unit][state.shadeBy]);
        const f = state.shadeBy === "npmi" ? d3.format(".2f") : d3.format("d");
        lo = a === undefined ? "" : `${KIND_LABEL[state.shadeBy]} ${f(a)}`;
        hi = b === undefined ? "" : f(b);
      }
      $("shade-lo").textContent = lo;
      $("shade-hi").textContent = hi;
    }


    const thr = $("thr");
    const thrN = $("thr-n");

    const threshold = () => clamp(state.threshold, ...thresholdBounds());

    function thresholdBounds() {
      if (isQ()) return [qFloor(), 1];
      if (state.cullBy === "count") return [1, d3.max(allLinks, (l) => l[state.unit].count) || 1];
      return [-1, 1];
    }

    const CONTROLS = ["unit", "cullBy", "correction", "widthBy", "shadeBy"];

    function configureControls() {
      const noQ = qFloor() >= 1;
      if (noQ && isQ()) {
        state.cullBy = "count";
        state.threshold = THRESHOLD_DEFAULT.count;
      }
      for (const id of ["cullBy", "widthBy", "shadeBy"]) {
        $(id).querySelector('[value="q"]').disabled = noQ;
        if (noQ && state[id] === "q") state[id] = "npmi";
      }
      for (const id of CONTROLS) $(id).value = state[id];
      $("correction-field").hidden = !usesQ();
      configureThreshold();
    }

    function configureThreshold() {
      const [lo, hi] = thresholdBounds();
      if (isQ()) {
        $("thr-label").textContent = "Keep edges with q-value ≤";
        Object.assign(thr, { min: Math.log10(lo), max: 0, step: 0.01 });
        Object.assign(thrN, { min: lo, max: 1, step: "any" });
      } else if (state.cullBy === "count") {
        $("thr-label").textContent = "Keep edges with count ≥";
        Object.assign(thr, { min: lo, max: Math.max(lo + 1, hi), step: 1 });
        Object.assign(thrN, { min: lo, max: hi, step: 1 });
      } else {
        $("thr-label").textContent = "Keep edges with NPMI ≥";
        Object.assign(thr, { min: -1, max: 1, step: 0.01 });
        Object.assign(thrN, { min: -1, max: 1, step: 0.01 });
      }
      showThreshold();
    }
    function showThreshold() {
      const t = threshold();
      thr.value = isQ() ? Math.log10(t) : t;
      thrN.value = isQ() ? +t.toPrecision(3) : t;
    }

    function changed() {
      saveSettings();
      update();
    }

    for (const id of CONTROLS) {
      $(id).addEventListener("change", (e) => {
        if (id === "cullBy" && e.target.value !== state.cullBy) state.threshold = THRESHOLD_DEFAULT[e.target.value];
        state[id] = e.target.value;
        configureControls();
        changed();
      });
    }
    thr.addEventListener("input", () => {
      const [lo, hi] = thresholdBounds();
      state.threshold = clamp(isQ() ? Math.pow(10, +thr.value) : +thr.value, lo, hi);
      thrN.value = isQ() ? +state.threshold.toPrecision(3) : state.threshold;
      changed();
    });
    thrN.addEventListener("change", () => {
      const v = +thrN.value;
      if (thrN.value === "" || !Number.isFinite(v)) return showThreshold();
      const [lo, hi] = thresholdBounds();
      state.threshold = clamp(v, lo, hi);
      showThreshold();
      changed();
    });

    const RES = [0.2, 3];
    $("res").value = state.resolution = clamp(state.resolution, ...RES);
    $("res-n").value = state.resolution;
    $("res").addEventListener("input", (e) => {
      state.resolution = +e.target.value;
      $("res-n").value = state.resolution;
      changed();
    });
    $("res-n").addEventListener("change", (e) => {
      const v = +e.target.value;
      if (e.target.value === "" || !Number.isFinite(v)) { e.target.value = state.resolution; return; }
      state.resolution = clamp(v, ...RES);
      e.target.value = state.resolution;
      $("res").value = state.resolution;
      changed();
    });

    const SPACING = [80, 300];
    $("spacing").value = $("spacing-n").value = state.spacing = clamp(state.spacing, ...SPACING);
    $("spacing").addEventListener("input", (e) => {
      state.spacing = +e.target.value;
      $("spacing-n").value = state.spacing;
      saveSettings();
      startSimulation();
    });
    $("spacing-n").addEventListener("change", (e) => {
      const v = +e.target.value;
      if (e.target.value === "" || !Number.isFinite(v)) { e.target.value = state.spacing; return; }
      state.spacing = clamp(v, ...SPACING);
      e.target.value = $("spacing").value = state.spacing;
      saveSettings();
      startSimulation();
    });

    $("isolated").checked = state.isolated;
    $("isolated").addEventListener("change", (e) => { state.isolated = e.target.checked; changed(); });

    $("reshuffle").addEventListener("click", reshuffle);


    const m = DATA.meta;
    $("summary").textContent = [
      m.source,
      `${m.n_quotes.toLocaleString()} quotes`,
      `${m.n_participants.toLocaleString()} participants`,
      `${DATA.units.quote.n_perm.toLocaleString()} permutations`,
    ].filter(Boolean).join(" · ");
    const warnings = m.warnings || [];
    $("warnings").hidden = !warnings.length;
    $("warnings").querySelector("summary").textContent =
      `${warnings.length} import warning${warnings.length === 1 ? "" : "s"}: ccg may have misread this file`;
    $("warnings").querySelector("ul").replaceChildren(...warnings.map((w) => {
      const li = document.createElement("li");
      li.textContent = w;
      return li;
    }));
    $("empty").hidden = true;
    $("panel").hidden = false;

    readColors();
    configureControls();
    const recolor = () => { readColors(); update(); };
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", recolor);
    new MutationObserver(recolor).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

    update();
  }
})();
