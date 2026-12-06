(function () {
  "use strict";
  const D = window.GOLFATINE;
  const CUR = Number(D.updated.slice(0, 4));
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const GAME = Object.fromEntries(D.games.map((g) => [g.id, g]));
  // Ogni giocatore ha la sua pallina (stessi colori degli avatar dei fan)
  const COLORS = { rohn: "#d7263d", dread: "#f06aa8", delux: "#2fa152", gabbo: "#f28c18", mollu: "#8250c8", jtaz: "#4a6fe0", masseo: "#4fb3f0" };
  const DIMPLES = [[11, 9], [17, 8], [22, 11], [8, 15], [14, 14], [20, 16], [25, 17], [10, 21], [16, 20], [22, 22], [13, 26], [19, 26]];
  const core = Object.keys(D.players).filter((p) => !D.players[p].guest);

  // I nomi "da confermare" restano nei dati ma sul sito si mostra solo il nome
  const name = (p) => (D.players[p] ? D.players[p].name : p).replace(/\s*\((da confermare|forse [^)]*)\)/gi, "");
  const guest = (p) => !D.players[p] || D.players[p].guest;
  const color = (p) => COLORS[p] || "#6b7a70";
  const initial = (p) => name(p).replace(/^il\s+/i, "").charAt(0).toUpperCase();
  const dot = (p) => COLORS[p]
    ? `<span class="dot ball-dot" aria-hidden="true"><svg viewBox="0 0 32 32" width="100%" height="100%"><circle cx="16" cy="16" r="15" fill="${COLORS[p]}" stroke="rgba(0,0,0,.25)"/>${DIMPLES.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="1.4" fill="rgba(0,0,0,.18)"/>`).join("")}<ellipse cx="11" cy="9.5" rx="5" ry="3" fill="rgba(255,255,255,.45)" transform="rotate(-30 11 9.5)"/></svg></span>`
    : `<span class="dot" style="background:${color(p)}" aria-hidden="true">${esc(initial(p))}</span>`;
  const fmt = (n, d = 1) => n.toLocaleString("it-IT", { minimumFractionDigits: d, maximumFractionDigits: d });
  const par = (n, d = 0) => {
    if (n == null) return "–";
    const v = Number(n.toFixed(d));
    if (v === 0) return "E";
    const s = (v > 0 ? "+" : "−") + fmt(Math.abs(v), d);
    return v < 0 ? `<span class="under">${s}</span>` : s;
  };
  const dateIt = (iso) => new Date(iso + "T12:00:00").toLocaleDateString("it-IT", { day: "numeric", month: "short", year: "numeric" });
  const seasonLabel = (s) => (s === CUR ? `${s} · in corso` : String(s));

  // ---------- calcoli ----------
  function standings(game, season) {
    const ms = D.matches.filter((m) => m.game === game && (season == null || m.season === season));
    const t = {};
    for (const m of ms) {
      for (const r of m.results) {
        if (guest(r.p)) continue;
        const s = (t[r.p] ||= { p: r.p, played: 0, wins: 0, podi: 0, posSum: 0, posN: 0, toPar: [], hio: 0, races: 0 });
        s.played++;
        if (r.pos === 1) s.wins++;
        if (r.pos != null && r.pos <= 3) s.podi++;
        if (r.pos != null) { s.posSum += r.pos; s.posN++; }
        if (r.toPar != null) s.toPar.push(r.toPar);
        if (r.hio) s.hio += r.hio;
        if (r.races) s.races += r.races;
      }
    }
    const rows = Object.values(t).map((s) => ({
      ...s,
      avgPos: s.posN ? s.posSum / s.posN : null,
      avgPar: s.toPar.length ? s.toPar.reduce((a, b) => a + b, 0) / s.toPar.length : null,
      pct: s.played ? (100 * s.wins) / s.played : 0,
    }));
    const byPos = GAME[game].mode !== "vincitore";
    rows.sort((a, b) => b.wins - a.wins || b.races - a.races || (byPos ? b.podi - a.podi || (a.avgPos ?? 99) - (b.avgPos ?? 99) : b.pct - a.pct) || b.played - a.played);
    return { matches: ms.length, rows, byPos };
  }

  function sameRank(a, b, byPos) {
    return a.wins === b.wins && a.races === b.races && (byPos ? a.podi === b.podi && Math.abs((a.avgPos ?? 0) - (b.avgPos ?? 0)) < 1e-9 : a.pct === b.pct);
  }

  function champions(game, season) {
    const st = standings(game, season);
    if (!st.rows.length) return { list: [], st };
    // UNO senza vittorie del gruppo (ha vinto un ospite): nessun campione
    if (!st.byPos && !st.rows[0].wins) return { list: [], st };
    const list = st.rows.filter((r) => sameRank(r, st.rows[0], st.byPos));
    return { list, st };
  }

  // ---------- hero ----------
  function renderHero() {
    $("hero-season").textContent = `Stagione ${CUR}`;
    const counted = D.matches.length;
    const seasons = new Set(D.matches.map((m) => m.game + m.season)).size;
    const hio = D.matches.reduce((n, m) => n + m.results.reduce((k, r) => k + (r.hio || 0), 0), 0);
    $("kpis").innerHTML = [
      [counted, "partite"],
      [core.length, "giocatori"],
      [seasons, "stagioni"],
      [hio, "hole in one"],
    ].map(([v, l]) => `<div><dt>${l}</dt><dd data-count="${v}">${v}</dd></div>`).join("");

    const st = standings("golf", CUR);
    $("board-cap").textContent = `Golf With Your Friends · ${CUR}`;
    $("board").innerHTML =
      `<thead><tr><th>Pos</th><th>Giocatore</th><th>V</th><th>Podi</th><th>Par</th></tr></thead><tbody>` +
      st.rows.slice(0, 5).map((r, i) => `<tr style="--i:${i}"><td>${i + 1}</td><td class="name">${esc(name(r.p))}</td><td class="${i === 0 ? "lead" : ""}">${r.wins}</td><td>${r.podi}</td><td class="${r.avgPar < 0 ? "lead" : ""}">${r.avgPar == null ? "–" : (r.avgPar > 0 ? "+" : r.avgPar < 0 ? "−" : "") + fmt(Math.abs(r.avgPar))}</td></tr>`).join("") +
      `</tbody>`;
    $("board-foot").textContent = `${st.matches} partite giocate · Par = media colpi rispetto al par`;
  }

  // ---------- risultati ----------
  function resultsList(m, limit) {
    const rs = limit ? m.results.slice(0, limit) : m.results;
    return `<ol class="res">` + rs.map((r) => {
      const extra = r.strokes != null
        ? `<span class="s">${r.strokes}</span><span class="tp">${r.toPar != null ? par(r.toPar) : ""}</span>`
        : r.dnf ? `<span class="s"></span><span class="tp">ritirato</span>`
        : r.points != null ? `<span class="s">${r.points}</span><span class="tp">pt</span>` : `<span class="s"></span><span class="tp"></span>`;
      const pos = r.pos == null ? (r.dnf ? "rit." : "–") : r.pos;
      const medal = { 1: "🥇", 2: "🥈", 3: "🥉" }[r.pos];
      return `<li class="${r.pos === 1 ? "win" : ""}" style="--pc:${color(r.p)}"><span class="p">${medal ? `<span class="medal" aria-label="${pos}">${medal}</span>` : pos}</span><span class="n ${guest(r.p) ? "guest" : ""}">${guest(r.p) ? "" : dot(r.p)}${esc(name(r.p))}${guest(r.p) ? " (ospite)" : ""}</span>${extra}</li>`;
    }).join("") + `</ol>`;
  }

  function mapLine(m) {
    const bits = [];
    if (m.map) bits.push(esc(m.map));
    if (m.par) bits.push(`par ${m.par}`);
    if (m.format === "punti") bits.push("modalità a punti");
    if (m.format === "squadre") bits.push("a squadre");
    if (GAME[m.game] && GAME[m.game].mode === "vincitore") bits.push("conta solo il vincitore");
    if (m.list) bits.push(`elenco “${esc(m.list)}”`);
    return bits.join(" · ");
  }

  function renderLast() {
    const m = D.matches[0];
    // Video appena uscito, trovato in automatico, di cui manca ancora il risultato
    const fresh = (D.pending || []).filter((v) => v.date >= m.date);
    const partial = m.results.some((r) => r.pos == null && !r.dnf) && m.results.some((r) => r.pos === 1);
    $("last").innerHTML = fresh.map((v) => `<article class="last fresh">
      <a class="thumb" href="${esc(v.url)}" target="_blank" rel="noopener"><img src="https://i.ytimg.com/vi/${esc(v.id)}/hqdefault.jpg" alt="" loading="lazy"></a>
      <div>
        <span class="chip">Appena uscita · ${esc(GAME[v.game].name)}</span>
        <h3>${esc(v.title)}</h3>
        <div class="meta"><span>${dateIt(v.date)}</span><span>canale ${esc(v.channel)}</span></div>
        ${v.players && v.players.length ? `<p class="note">In campo: ${v.players.map((p) => esc(name(p))).join(", ")}. Risultato in arrivo.</p>` : `<p class="note">Risultato in arrivo.</p>`}
        <a class="yt" href="${esc(v.url)}" target="_blank" rel="noopener">Guarda su YouTube ↗</a>
      </div>
    </article>`).join("") + `<article class="last">
      <div>
        <span class="chip">${esc(GAME[m.game].name)}</span>
        <h3>${esc(m.title)}</h3>
        <div class="meta"><span>${dateIt(m.date)}</span><span>canale ${esc(m.channel)}</span>${mapLine(m) ? `<span>${mapLine(m)}</span>` : ""}</div>
        <a class="yt" href="${esc(m.url)}" target="_blank" rel="noopener">Guarda su YouTube ↗</a>
      </div>
      <div>${resultsList(m)}${partial ? `<p class="note small">Per ora si sa solo chi ha vinto: il resto della classifica arriva a breve.</p>` : ""}</div>
    </article>`;
  }

  // ---------- classifiche ----------
  const state = { game: "golf", season: CUR };
  function renderGameSeg() {
    document.body.dataset.game = state.game;
    $("game-seg").innerHTML = D.games.map((g) => `<button type="button" role="tab" aria-selected="${g.id === state.game}" data-g="${g.id}">${esc(g.short)}</button>`).join("");
    const seasons = GAME[state.game].seasons;
    if (state.season !== "all" && !seasons.includes(state.season)) state.season = seasons.length ? seasons[0] : "all";
    $("season-sel").innerHTML = seasons.map((s) => `<option value="${s}">${seasonLabel(s)}</option>`).join("") + `<option value="all">Di sempre</option>`;
    $("season-sel").value = String(state.season);
  }
  function renderTable() {
    const season = state.season === "all" ? null : state.season;
    const g = GAME[state.game];
    const st = standings(state.game, season);
    const golf = state.game === "golf";
    const gta = state.game === "gta";
    const maxW = Math.max(1, ...st.rows.map((r) => r.wins));
    $("gb-name").textContent = g.name; $("gb-season").textContent = season == null ? "Tutte le stagioni" : `Stagione ${season}${season === CUR ? " · in corso" : ""}`;
    const gb = document.querySelector(".game-banner"); gb.classList.remove("swap"); void gb.offsetWidth; gb.classList.add("swap");
    $("table-note").textContent = `${g.name}, ${season == null ? "tutte le stagioni" : "stagione " + season}: ${st.matches} partite.` +
      (st.byPos ? "" : ` Per ${g.short} conta solo il vincitore del video, quindi podi e posizione media non ci sono.`) +
      (gta ? " Ogni video è un elenco di gare: vince chi chiude primo l'elenco. A pari vittorie contano le singole gare vinte." : "");
    const head = ["Pos", "Giocatore", "Partite", "Vittorie", "% vittorie"].concat(st.byPos ? ["Podi", "Pos. media"] : []).concat(golf ? ["Media vs par", "Hole in one"] : []).concat(gta ? ["Gare vinte"] : []);
    let prev = null, rank = 0;
    $("lb").innerHTML = `<thead><tr>${head.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead><tbody>` +
      (st.rows.length ? st.rows.map((r, i) => {
        if (!prev || !sameRank(r, prev, st.byPos)) rank = i + 1;
        prev = r;
        return `<tr class="${rank === 1 ? "first" : ""}" style="--i:${i}">
          <td class="pos">${rank}</td>
          <td><span class="pname">${dot(r.p)}${esc(name(r.p))}</span></td>
          <td>${r.played}</td>
          <td class="wins">${r.wins}<span class="bar" style="width:${Math.round((40 * r.wins) / maxW)}px;--i:${i}"></span></td>
          <td>${fmt(r.pct, 0)}%</td>
          ${st.byPos ? `<td>${r.podi}</td><td>${r.avgPos == null ? "–" : fmt(r.avgPos, 2)}</td>` : ""}
          ${golf ? `<td>${par(r.avgPar, 1)}</td><td>${r.hio}</td>` : ""}
          ${gta ? `<td>${r.races}</td>` : ""}
        </tr>`;
      }).join("") : `<tr><td colspan="${head.length}" class="empty">Nessuna partita.</td></tr>`) + `</tbody>`;
    renderPodium(st);
  }
  // podio dei primi tre sopra la tabella
  function renderPodium(st) {
    const top = st.rows.slice(0, 3);
    if (top.length < 2) { $("podium").innerHTML = ""; return; }
    const order = top.length === 3 ? [1, 0, 2] : [1, 0];
    $("podium").innerHTML = order.map((k) => {
      const r = top[k];
      const sub = state.game === "golf" && r.avgPar != null ? `media ${par(r.avgPar, 1)}` : `${fmt(r.pct, 0)}% vinte`;
      return `<div class="pod pod-${k + 1}" style="--pc:${color(r.p)}">
        <div class="pod-who">${k === 0 ? '<span class="pod-crown" aria-hidden="true">👑</span>' : ""}${dot(r.p)}<b>${esc(name(r.p))}</b><span>${r.wins} vittorie · ${sub}</span></div>
        <div class="pod-step"><span>${k + 1}</span></div>
      </div>`;
    }).join("");
  }
  function initTable() {
    renderGameSeg(); renderTable();
    $("game-seg").addEventListener("click", (e) => {
      const b = e.target.closest("button[data-g]"); if (!b) return;
      state.game = b.dataset.g; state.season = CUR; renderGameSeg(); renderTable();
    });
    $("season-sel").addEventListener("change", (e) => { state.season = e.target.value === "all" ? "all" : Number(e.target.value); renderTable(); });
  }

  // ---------- albo d'oro ----------
  function renderAlbo() {
    $("albo-list").innerHTML = D.games.map((g) => `<div class="albo-game"><h3>${esc(g.name)}</h3><ol>` +
      (g.seasons.length ? "" : `<li class="is-live"><span class="yr">${CUR}</span><span class="champ">Nessun risultato ancora</span><span class="sub">categoria nuova</span></li>`) +
      g.seasons.map((s) => {
        const { list, st } = champions(g.id, s);
        const live = s === CUR;
        if (!list.length) return `<li class="is-done"><span class="yr">${s}</span><span class="champ">Vinta da un ospite</span><span class="sub">${st.matches} ${st.matches === 1 ? "partita" : "partite"}</span></li>`;
        const who = list.map((r) => esc(name(r.p))).join(" e ");
        const w = list[0].wins;
        const sub = w ? `${w} vitt. su ${st.matches}` : `${list[0].podi} ${list[0].podi === 1 ? "podio" : "podi"} su ${st.matches}`;
        return `<li class="${live ? "is-live" : "is-done"}"><span class="yr">${s}</span><span class="champ">${live ? "" : '<span class="cup" aria-hidden="true">🏆</span>'}${who}${live ? '<span class="live">in testa</span>' : ""}</span><span class="sub">${sub}</span></li>`;
      }).join("") + `</ol></div>`).join("");
  }

  // ---------- giocatori ----------
  function playerStats(p) {
    let played = 0, wins = 0, podi = 0, hio = 0; const toPar = []; let best = null;
    for (const m of D.matches) {
      const r = m.results.find((x) => x.p === p); if (!r) continue;
      played++; if (r.pos === 1) wins++; if (r.pos != null && r.pos <= 3) podi++;
      if (r.hio) hio += r.hio;
      if (r.toPar != null) { toPar.push(r.toPar); if (!best || r.toPar < best.r.toPar) best = { r, m }; }
    }
    const titles = [];
    for (const g of D.games) for (const s of g.seasons) {
      const { list } = champions(g.id, s);
      if (list.some((r) => r.p === p)) titles.push({ g, s, live: s === CUR });
    }
    const years = {};
    for (const m of D.matches) { const r = m.results.find((x) => x.p === p); if (r && r.pos === 1) years[m.season] = (years[m.season] || 0) + 1; }
    return { years, played, wins, podi, hio, avgPar: toPar.length ? toPar.reduce((a, b) => a + b, 0) / toPar.length : null, best, titles };
  }
  // vittorie per anno (tutti i giochi), mini grafico a barre
  function sparkYears(years) {
    const ys = Object.keys(years).map(Number);
    if (!ys.length) return "";
    const from = Math.max(2016, Math.min(...ys)), list = [];
    for (let y = from; y <= CUR; y++) list.push([y, years[y] || 0]);
    const max = Math.max(...list.map((a) => a[1]));
    const best = list.reduce((a, b) => (b[1] > a[1] ? b : a));
    return `<div class="spark" aria-label="Vittorie per anno"><div class="spark-bars">${list.map(([y, n], i) => `<i style="--h:${Math.max(4, Math.round((100 * n) / max))}%;--i:${i}" class="${n === best[1] ? "top" : ""}" title="${y}: ${n} vittorie"></i>`).join("")}</div><div class="spark-lbl"><span>${from}</span><span>anno top: ${best[0]} (${best[1]})</span><span>${CUR}</span></div></div>`;
  }
  function renderPlayers() {
    const list = core.map((p) => ({ p, ...playerStats(p) })).filter((x) => x.played).sort((a, b) => b.wins - a.wins);
    $("players").innerHTML = list.map((x) => {
      const pl = D.players[x.p];
      const alias = pl.alias.replace(/\s*\(da confermare\)/g, "");
      return `<button class="player" type="button" data-p="${x.p}" style="--pc:${color(x.p)}">
        <div class="player-top">${dot(x.p)}<div><h3>${esc(pl.name)}</h3><div class="alias">${esc(alias)}</div></div>
          <div class="ring" style="--v:${Math.round((100 * x.wins) / x.played)}" title="Percentuale di vittorie"><span>${Math.round((100 * x.wins) / x.played)}%</span><small>vinte</small></div></div>
        <dl class="pstats">
          <div><dt>Partite</dt><dd>${x.played}</dd></div>
          <div><dt>Vittorie</dt><dd>${x.wins}</dd></div>
          <div><dt>Podi</dt><dd>${x.podi}</dd></div>
        </dl>
        ${sparkYears(x.years)}
        ${x.titles.length ? `<div class="titles">${x.titles.map((t) => `<span class="trophy ${t.live ? "leader" : ""}">${t.live ? "In testa" : "Campione"} ${esc(t.g.short)} ${t.s}</span>`).join("")}</div>` : ""}
        <p class="fans-count" data-fans="${x.p}" hidden></p>
        <div class="pbest">Golf: media ${par(x.avgPar, 1)} vs par · ${x.hio} hole in one${x.best ? ` · miglior giro ${par(x.best.r.toPar)} su ${esc(x.best.m.map)}` : ""}</div>
      </button>`;
    }).join("");
    $("players").addEventListener("click", (e) => {
      const b = e.target.closest(".player"); if (!b) return;
      $("m-player").value = b.dataset.p; $("m-game").value = "all"; $("m-season").value = "all";
      shown = PAGE; renderMatches();
      location.hash = "partite";
    });
  }

  // ---------- partite ----------
  const PAGE = 24; let shown = PAGE;
  function initMatches() {
    $("m-game").innerHTML = `<option value="all">Tutti</option>` + D.games.map((g) => `<option value="${g.id}">${esc(g.name)}</option>`).join("");
    const seasons = [...new Set(D.matches.map((m) => m.season))].sort((a, b) => b - a);
    $("m-season").innerHTML = `<option value="all">Tutte</option>` + seasons.map((s) => `<option value="${s}">${s}</option>`).join("");
    $("m-player").innerHTML = `<option value="all">Tutti</option>` + core.map((p) => `<option value="${p}">${esc(name(p))}</option>`).join("");
    ["m-game", "m-season", "m-player"].forEach((id) => $(id).addEventListener("change", () => { shown = PAGE; renderMatches(); }));
    $("more").addEventListener("click", () => { shown += PAGE; renderMatches(); });
    renderMatches();
  }
  function renderMatches() {
    const g = $("m-game").value, s = $("m-season").value, p = $("m-player").value;
    const ms = D.matches.filter((m) => (g === "all" || m.game === g) && (s === "all" || m.season === Number(s)) && (p === "all" || m.results.some((r) => r.p === p)));
    let extra = "";
    if (p !== "all") {
      const w = ms.filter((m) => m.results.some((r) => r.p === p && r.pos === 1)).length;
      extra = ` ${name(p)} ne ha vinte ${w}.`;
    }
    $("m-count").textContent = `${ms.length} partite.${extra}`;
    const vid = (u) => (String(u).match(/(?:v=|youtu\.be\/|shorts\/)([\w-]{11})/) || [])[1];
    $("matches").innerHTML = ms.slice(0, shown).map((m) => `<article class="match g-${m.game}">
      ${vid(m.url) ? `<a class="match-thumb" href="${esc(m.url)}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true"><img src="https://i.ytimg.com/vi/${vid(m.url)}/mqdefault.jpg" alt="" loading="lazy" onerror="this.parentNode.remove()"><span class="play">▶</span></a>` : ""}
      <div class="top"><span class="date">${dateIt(m.date)}</span><span class="chip">${esc(GAME[m.game].short)}</span></div>
      <h3>${esc(m.title)}</h3>
      ${mapLine(m) ? `<div class="mapline">${mapLine(m)}</div>` : ""}
      ${resultsList(m)}
      <a class="yt" href="${esc(m.url)}" target="_blank" rel="noopener">Guarda il video ↗</a>
    </article>`).join("") || `<p class="empty">Nessuna partita con questi filtri.</p>`;
    $("more").hidden = ms.length <= shown;
  }

  // ---------- testa a testa ----------
  function initH2H() {
    const opts = core.map((p) => `<option value="${p}">${esc(name(p))}</option>`).join("");
    $("h-a").innerHTML = opts; $("h-b").innerHTML = opts;
    $("h-a").value = "delux"; $("h-b").value = "dread";
    ["h-a", "h-b"].forEach((id) => $(id).addEventListener("change", renderH2H));
    renderH2H();
  }
  function renderH2H() {
    const a = $("h-a").value, b = $("h-b").value;
    if (a === b) { $("h2h").innerHTML = `<div class="h2h"><p class="empty">Scegli due giocatori diversi.</p></div>`; return; }
    let wa = 0, wb = 0, tie = 0, n = 0, sa = 0, sb = 0, ns = 0;
    const per = {};
    for (const m of D.matches) {
      if (GAME[m.game] && GAME[m.game].mode === "vincitore") continue;
      const ra = m.results.find((r) => r.p === a), rb = m.results.find((r) => r.p === b);
      if (!ra || !rb || ra.pos == null || rb.pos == null) continue;
      n++; const k = (per[m.game] ||= { a: 0, b: 0, t: 0 });
      if (ra.pos < rb.pos) { wa++; k.a++; } else if (rb.pos < ra.pos) { wb++; k.b++; } else { tie++; k.t++; }
      if (ra.toPar != null && rb.toPar != null) { sa += ra.toPar; sb += rb.toPar; ns++; }
    }
    const pa = n ? (100 * wa) / n : 0, pt = n ? (100 * tie) / n : 0, pb = n ? (100 * wb) / n : 0;
    $("h2h").innerHTML = `<div class="h2h">
      <div class="h2h-score">
        <div><div class="big" style="color:${color(a)}">${wa}</div><div class="who">${esc(name(a))}</div></div>
        <div class="mid">${n} partite insieme<br>${tie} pari</div>
        <div><div class="big" style="color:${color(b)}">${wb}</div><div class="who">${esc(name(b))}</div></div>
      </div>
      <div class="h2h-bar" role="img" aria-label="${esc(name(a))} ${wa}, pari ${tie}, ${esc(name(b))} ${wb}"><span style="width:${pa}%;background:${color(a)}"></span><span style="width:${pt}%;background:var(--line)"></span><span style="width:${pb}%;background:${color(b)}"></span></div>
      <div class="h2h-rows">
        ${Object.entries(per).map(([g, k]) => `<div>${esc(GAME[g].name)}: <strong>${k.a}–${k.b}</strong>${k.t ? ` (${k.t} pari)` : ""}</div>`).join("")}
        ${ns ? `<div>Golf, media vs par negli stessi giri: <strong>${par(sa / ns, 1)}</strong> contro <strong>${par(sb / ns, 1)}</strong></div>` : ""}
      </div>
    </div>`;
  }

  // ---------- record ----------
  function renderRecords() {
    const recs = [];
    const golf = D.matches.filter((m) => m.game === "golf").slice().sort((x, y) => x.date.localeCompare(y.date));
    const link = (m) => `<a href="${esc(m.url)}" target="_blank" rel="noopener">${dateIt(m.date)}</a>`;

    let best = null, hio = null, margin = null;
    for (const m of golf) for (const r of m.results) {
      if (guest(r.p)) continue;
      if (r.toPar != null && (!best || r.toPar < best.r.toPar)) best = { r, m };
      if (r.hio != null && (!hio || r.hio > hio.r.hio)) hio = { r, m };
    }
    for (const m of golf) {
      if (m.format) continue;
      const w = m.results.filter((r) => r.pos === 1), s = m.results.filter((r) => r.pos === 2);
      if (w.length !== 1 || !s.length || w[0].strokes == null || s[0].strokes == null || guest(w[0].p)) continue;
      const d = s[0].strokes - w[0].strokes;
      if (!margin || d > margin.d) margin = { d, m, w: w[0], s: s[0] };
    }
    if (best) recs.push({ icon: "⛳", p: best.r.p, lbl: "Miglior giro", val: par(best.r.toPar), who: name(best.r.p), ctx: `${esc(best.m.map)}, par ${best.m.par}, ${best.r.strokes} colpi · ${link(best.m)}` });
    if (hio) recs.push({ icon: "🎯", p: hio.r.p, lbl: "Più hole in one in una partita", val: hio.r.hio, who: name(hio.r.p), ctx: `${esc(hio.m.map || "")} · ${link(hio.m)}` });
    if (margin) recs.push({ icon: "💥", p: margin.w.p, lbl: "Vittoria col distacco maggiore", val: `${margin.d} colpi`, who: name(margin.w.p), ctx: `su ${esc(name(margin.s.p))}, ${esc(margin.m.map || "")} · ${link(margin.m)}` });

    // serie di vittorie consecutive (golf, nelle partite giocate)
    let streak = null;
    for (const p of core) {
      let cur = 0, start = null;
      for (const m of golf) {
        const r = m.results.find((x) => x.p === p); if (!r) continue;
        if (r.pos === 1) { if (!cur) start = m; cur++; if (!streak || cur > streak.n) streak = { p, n: cur, start, end: m }; }
        else cur = 0;
      }
    }
    if (streak) recs.push({ icon: "🔥", p: streak.p, lbl: "Serie di vittorie di fila (golf)", val: streak.n, who: name(streak.p), ctx: `dal ${dateIt(streak.start.date)} al ${dateIt(streak.end.date)}` });

    // più vittorie in una stagione
    let season = null;
    for (const g of D.games) for (const s of g.seasons) {
      const r = standings(g.id, s).rows[0];
      if (r && (!season || r.wins > season.r.wins)) season = { r, g, s };
    }
    if (season) recs.push({ icon: "🏆", p: season.r.p, lbl: "Più vittorie in una stagione", val: season.r.wins, who: name(season.r.p), ctx: `${esc(season.g.name)} ${season.s}${season.s === CUR ? " (in corso)" : ""}` });

    // hole in one in carriera
    const tot = standings("golf", null).rows.slice().sort((x, y) => y.hio - x.hio)[0];
    if (tot) recs.push({ icon: "🕳️", p: tot.p, lbl: "Hole in one in carriera", val: tot.hio, who: name(tot.p), ctx: `in ${tot.played} golfatine` });

    $("records").innerHTML = recs.map((r) => `<div class="rec" style="--pc:${color(r.p)}"><span class="rec-ico" aria-hidden="true">${r.icon}</span><span class="lbl">${r.lbl}</span><span class="val"${typeof r.val === "number" ? ` data-count="${r.val}"` : ""}>${r.val}</span><span class="who">${dot(r.p)}${esc(r.who)}</span><span class="ctx">${r.ctx}</span></div>`).join("");
  }

  // ---------- regole ----------
  function renderRules() {
    $("unreadable-line").textContent = `${D.unreadable.length} video non hanno un tabellone finale leggibile e non sono contati.`;
    $("unreadable").innerHTML = D.unreadable.map((m) => `<li><a href="${esc(m.url)}" target="_blank" rel="noopener">${esc(m.title)}</a> (${dateIt(m.date)}): ${esc(m.note.replace(/^.*risultato non leggibile:\s*/i, ""))}</li>`).join("");
    $("footer").innerHTML = `Dati aggiornati al ${dateIt(D.updated)} · ultima partita del ${dateIt(D.lastMatch)} · risultati letti dai tabelloni finali dei video.`;
  }

  // ---------- pagine ----------
  const VIEW_OF = { albo: "home", ultima: "home", sfide: "giocatori", regole: "record" };
  function route() {
    const h = location.hash.slice(1);
    const sections = [...document.querySelectorAll("[data-view]")];
    const views = new Set(sections.map((s) => s.dataset.view));
    const view = views.has(h) ? h : VIEW_OF[h] || "home";
    sections.forEach((s) => (s.hidden = s.dataset.view !== view));
    document.querySelectorAll(".nav a").forEach((a) => {
      if (a.getAttribute("href") === "#" + view) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    const target = h && h !== view ? document.getElementById(h) : null;
    if (target) target.scrollIntoView(); else window.scrollTo(0, 0);
  }
  window.addEventListener("hashchange", route);
  route();

  // ---------- animazioni: numeri che contano e schede che entrano ----------
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function countUp(el) {
    const end = Number(el.dataset.count); if (!isFinite(end) || still) return;
    const t0 = performance.now(), dur = 900 + Math.min(700, end * 2);
    const step = (t) => { const k = Math.min(1, (t - t0) / dur); el.textContent = Math.round(end * (1 - Math.pow(1 - k, 3))).toLocaleString("it-IT"); if (k < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }
  const io = "IntersectionObserver" in window && !still ? new IntersectionObserver((es) => es.forEach((e) => {
    if (!e.isIntersecting) return;
    e.target.classList.add("in"); io.unobserve(e.target);
    e.target.querySelectorAll("[data-count]").forEach(countUp);
    if (e.target.dataset.count) countUp(e.target);
  }), { rootMargin: "0px 0px -8% 0px" }) : null;
  function reveal() {
    if (!io) return;
    document.documentElement.classList.add("anim");
    document.querySelectorAll(".kpis, .last, .albo-game, .player, .rec, .h2h, .match, .post, .lb-podium .pod, .lb, .board").forEach((el, i) => {
      if (el.dataset.rv) return; el.dataset.rv = "1"; el.classList.add("rv"); io.observe(el);
    });
  }
  window.UMCreveal = reveal;
  new MutationObserver(() => reveal()).observe(document.querySelector("main"), { childList: true, subtree: true });

  renderHero(); renderLast(); initTable(); renderAlbo(); renderPlayers(); initMatches(); initH2H(); renderRecords(); renderRules(); reveal();
})();
