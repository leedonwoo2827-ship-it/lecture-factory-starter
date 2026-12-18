// 화면 틀 — 탭 · 대표 창구 · 대화 · 사건 기록. 서버의 사건(SSE)을 받아 공장 그림(Office)에 넘긴다.
(async function () {
  const $ = s => document.querySelector(s);
  const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const getJSON = async u => (await fetch(u, { cache: "no-store" })).json();
  const post = async (u, body) => {
    const r = await fetch(u, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    return r.json();
  };

  const mode = await getJSON("/api/mode");
  const cfg = await getJSON("/api/config");
  const RO = mode.readonly;
  document.body.classList.toggle("readonly", RO);
  const where = RO ? "사내망" : "이 PC";
  const tick = () => { const d = new Date(); $("#clock").textContent = `${where} · ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`; };
  tick(); setInterval(tick, 10000);

  const staff = Object.fromEntries(cfg.org.staff.map(s => [s.id, s]));
  const rooms = Object.fromEntries(cfg.org.room.map(r => [r.id, r]));
  const nm = id => (staff[id] ? staff[id].name : rooms[id] ? rooms[id].name : id);
  const office = new Office($("#office"), cfg, $("#hover"), { zoomChip: $("#zoomChip"), mini: $("#mini"), signal: $("#sigChip") });
  await office.ready;
  { // 공장장 얼굴
    const av = $("#avatar").getContext("2d"); av.imageSmoothingEnabled = false;
    Atlas.draw(av, "직원/공장장/↙/서기", 16, 30);
  }
  { // 담을 수 있는 양 — 품목 = 과정 × 기본상품 5종 + 추가 산물. 대장·지도에는 구조 한도가 없다(실 자리만 나선 12층까지).
    const n = cfg.courses.filter(c => !c.out_of_scope).length * 5 + (cfg.extras || []).length;
    const L = cfg.layout, used = L.rooms.filter(r => !r.empty).length;
    let slots = 0; for (let k = 1; k <= 12; k++) slots += 13 + 8 * (k - 1);
    $("#capChip").innerHTML = `품목 <b>${n}</b> · 실 <b>${used}</b>/${slots}칸 · 보관 <b>지하 → 심해 ∞</b>(드라이브·NAS — 늘리는 만큼)`;
    $("#capChip").title = "품목 = 과정 × 기본상품 5종(요약반·강의 영상·문제집·디지털북·종이 교재 원본) + 추가 산물";
  }
  // 접기(지도 넓게) — 이 브라우저에 기억
  const fold = on => { $("#tab-factory").classList.toggle("folded", on); localStorage.setItem("lf.fold", on ? "1" : ""); };
  fold(!!localStorage.getItem("lf.fold"));
  $("#foldBtn").onclick = () => fold(true);
  $("#unfoldBtn").onclick = () => fold(false);

  // ---------- 상태 ----------
  const st = { seq: 0, pending: new Map(), findings: [], log: [], chat: [], run: null, inventory: null, working: null, live: null };

  function apply(e, live) {
    if (e.seq <= st.seq) return;
    st.seq = e.seq;
    office.onEvent(e, live);
    switch (e.kind) {
      case "run_start": st.run = { id: e.run, name: e.route_name, course: e.course, status: "도는 중" }; st.findings = []; st.pending.clear(); break;
      case "run_done": if (st.run) st.run.status = "끝"; st.working = null; st.pending.clear(); break;
      case "run_fail": if (st.run) st.run.status = "멈춤 · " + (e.msg || ""); st.working = null; st.pending.clear(); break;
      case "approval_request": st.pending.set(e.id, e); break;
      case "approval": st.pending.delete(e.id); break;
      case "check": (e.findings || []).forEach(f => st.findings.push({ ...f, room: e.room, sample: e.sample })); break;
      case "inventory": st.inventory = e; break;
      case "work_start": case "progress": st.working = e; break;
      case "home": if (st.working && st.working.worker === e.worker) st.working = null; break;
      case "chat": st.chat.push(e); if (st.live && e.who !== "ceo") st.live = null; break;
    }
    const line = fmt(e);
    if (line) { st.log.push(line); if (st.log.length > 200) st.log.shift(); }
    if (live) render();
  }

  const zoneOf = id => { const r = rooms[staff[id] ? staff[id].room : id]; return r ? r.zone : "main"; };
  function fmt(e) {
    const t = e.ts.slice(11, 16), w = e.worker ? nm(e.worker) : "";
    const who = e.worker || e.frm || (e.kind === "chat" ? e.who : "manager");
    const L = (cls, s) => ({ cls, t, who: who === "ceo" ? "대표" : nm(who), zone: zoneOf(who), text: s });
    switch (e.kind) {
      case "run_start": return L("hi", `▶ ${e.route_name} 시작 (${e.course}) — dry-run`);
      case "run_done": return L("hi", `■ ${e.msg}`);
      case "run_fail": return L("bad", `■ 멈춤 — ${e.msg}`);
      case "assign": return L("", `${w} ← ${nm(e.room)}: ${e.desc}  [위험도 ${e.risk} · ${e.decision}]`);
      case "skip": return L("", `${e.msg}`);
      case "approval_request": return L("warn", `${w} → 대표 창구: ${e.gate} (${e.msg})`);
      case "approval": return L(e.decision === "ok" ? "" : "warn", `${e.gate} ${e.decision} — ${e.by}${e.msg ? " · " + e.msg : ""}`);
      case "lock_wait": return L("warn", `${w} 줄 섬: ${e.msg}`);
      case "lock_take": return L("", `${w} ${e.lock} 잠금`);
      case "check": return L((e.findings || []).length ? "warn" : "", `${w} 검사: 볼 곳 ${(e.findings || []).length} · 자동 고침 ${e.fixed || 0}${e.sample ? " (견본)" : ""}`);
      case "inventory": return L("hi", `${w || "창고지기"} 재고: ${e.msg}`);
      case "handoff": return L("", `인계 ${e.msg}`);
      case "work_done": return L("", `${w} 끝 (${nm(e.room)})`);
      case "note": return e.quiet ? null : L(e.level === "warn" ? "warn" : "", `공장장 메모: ${e.msg}`);
      case "chat": return L("hi", `${e.who === "ceo" ? "대표" : nm(e.who)}: ${(e.text || "").slice(0, 80)}`);
      default: return null;
    }
  }

  // ---------- 그리기 ----------
  function render() {
    // 지금 상황 한 줄
    let now = "대기 중 — 일 없음";
    if (st.run) now = `${st.run.name}(${st.run.course}) ${st.run.status}`;
    if (st.working && st.run && st.run.status === "도는 중") now = `${nm(st.working.worker)}이(가) ${st.working.msg} ${st.working.pct ?? ""}%  · ${st.run.course} dry-run`;
    else if (st.pending.size && st.run && st.run.status === "도는 중") now = `대표 창구에서 결재 기다리는 중 · ${st.run.course} dry-run`;
    document.querySelectorAll(".nowText").forEach(x => (x.textContent = now));
    // 결재(대화 흐름 안 카드)
    const ap = [...st.pending.values()];
    $("#apprSub").textContent = ap.length ? `결재 대기 ${ap.length}건` : "";
    $("#foldCount").textContent = ap.length || "";
    // 볼 곳 수
    $("#findCount").textContent = st.findings.length || "";
    // 대화
    const box = $("#chatLog");
    const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
    const rows = st.chat.slice(-80).map(c => msgRow(c.who === "ceo" ? "ceo" : "", c.who === "ceo" ? "" : nm(c.who), c.text, c.ts));
    if (st.live && !st.live.done) rows.push(msgRow("live", st.live.name + " · 답하는 중", st.live.text || "…"));
    for (const a of ap) rows.push(`<div class="appr"><div class="h">◎ 승인 요청 · ${esc(nm(a.room))}</div>
        <div class="m">${esc(a.gate)} — ${esc(a.msg)}</div><div class="s">${esc(nm(a.worker))}이(가) 대표 창구 앞에서 기다리는 중</div>
        ${RO ? `<div class="s">결재는 대표 창구 화면(run.bat)에서만 할 수 있어요</div>` : `<div class="btns"><button class="ok" data-ok="${a.id}">승인</button><button data-redo="${a.id}">반려(다시)</button><button class="stop" data-stop="${a.id}">멈춤</button></div>`}</div>`);
    box.innerHTML = rows.join("") || `<div class="empty">아직 대화 없음 — 오른쪽 아래 칸에 말을 걸면 공장장이 답합니다</div>`;
    if (atBottom) box.scrollTop = box.scrollHeight;
    // 사건 기록
    const lg = $("#log");
    lg.innerHTML = st.log.slice(-60).map(l => `<div class="${l.cls}"><span class="t">${esc(l.t)}</span><span class="w ${l.zone}">${esc(l.who)}</span><span>${esc(l.text)}</span></div>`).join("");
    lg.scrollTop = lg.scrollHeight;
    // 버튼
    $("#runBtn").disabled = st.run && st.run.status === "도는 중";
  }
  const msgRow = (cls, who, text, ts) =>
    `<div class="msg-row ${cls}"><div class="bub">${esc(text)}</div><div class="who">${esc(who)}${who && ts ? " · " : ""}${ts ? ts.slice(11, 16) : ""}</div></div>`;

  // ---------- 처음: 기록 다시 읽기 → 실시간 ----------
  const past = await getJSON("/api/events?since=0");
  for (const e of past) apply(e, false);
  { // 가동 시간 — 첫 기록부터(24/7)
    const t0 = past.length ? new Date(past[0].ts) : new Date();
    const up = () => { const m = Math.max(0, Math.floor((Date.now() - t0) / 60000)); $("#uptime").textContent = `가동 ${Math.floor(m / 1440)}일 ${Math.floor(m / 60) % 24}시간 ${m % 60}분`; };
    up(); setInterval(up, 30000);
  }
  const lv = await getJSON("/api/live");
  if (lv && !lv.done) st.live = lv;
  render();

  function connect() {
    const es = new EventSource(`/stream?since=${st.seq}`);
    es.addEventListener("ev", m => apply(JSON.parse(m.data), true));
    es.addEventListener("live", m => { const d = JSON.parse(m.data); st.live = d.done ? null : d; render(); });
    es.onerror = () => { es.close(); setTimeout(connect, 2000); };
  }
  connect();

  // ---------- 조작(이 PC 전용) ----------
  if (!RO) {
    const sel = $("#courseSel");
    for (const c of cfg.courses) {
      if (c.out_of_scope) continue;
      sel.insertAdjacentHTML("beforeend", `<option value="${c.id}|${c.route}">${c.order}. ${esc(c.name)} — ${esc(cfg.routes[c.route].name)}</option>`);
    }
    sel.insertAdjacentHTML("beforeend", `<option value="summary|summary">요약반 — 요약반 경로</option>`);
    $("#runBtn").onclick = async () => {
      const [course, route] = sel.value.split("|");
      const r = await post("/api/run", { course, route });
      if (!r.ok) alert(r.error);
    };
    $("#stopBtn").onclick = () => post("/api/stop");
    $("#chatLog").onclick = async e => {
      const b = e.target.closest("button"); if (!b) return;
      const id = b.dataset.ok || b.dataset.redo || b.dataset.stop;
      const decision = b.dataset.ok ? "ok" : b.dataset.redo ? "redo" : "stop";
      b.disabled = true;
      await post("/api/approve", { id, decision });
    };
    const inp = $("#chatIn");
    $("#chatForm").onsubmit = async e => {
      e.preventDefault();
      const text = inp.value.trim(); if (!text) return;
      inp.value = "";
      const r = await post("/api/chat", { text, to: "manager" });
      if (!r.ok) { alert(r.error || "보내지 못함"); inp.value = text; }
    };
    inp.addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("#chatForm").requestSubmit(); } });
  }

  // ---------- 탭 ----------
  const docs = await getJSON("/api/docs");
  $("#tabs").onclick = async e => {
    const b = e.target.closest("button"); if (!b) return;
    document.querySelectorAll("#tabs button").forEach(x => x.classList.toggle("on", x === b));
    let tab = b.dataset.tab, docName = null;
    history.replaceState(null, "", location.search + (tab === "factory" ? "" : "#" + tab));   // 탭 바로 가기 주소(#247 등)
    if (tab.startsWith("doc:")) { docName = tab.slice(4); tab = "doc"; }
    document.querySelectorAll(".tab").forEach(x => x.classList.toggle("on", x.id === "tab-" + tab));
    if (tab === "247") show247(); else if (window.__deep) window.__deep.stop();
    if (tab === "ledger") renderLedger();
    if (tab === "findings") renderFindings();
    if (tab === "research") renderList("#research", "시장조사", d => d.name.startsWith("research/"), "아직 조사 기록 없음 — 월간 조사·시험 후기 조사가 여기에 쌓입니다(다음 단계).");
    if (tab === "docs") renderList("#docs", "문서", d => !d.name.startsWith("research/"));
    if (docName) showDoc("#docView", docName);
  };

  // 24/7 탭: 심해 보관소 단면도(실시간 JS) + 장면 사진(web/showcase/index.json)
  { // 주소 끝 #247 · #ledger · #findings … 로 그 탭을 바로 연다
    const h = decodeURIComponent(location.hash.slice(1));
    const b = h && document.querySelector(`#tabs button[data-tab="${CSS.escape(h)}"]`);
    if (b) b.click();
  }

  async function show247() {
    if (!window.__deep) window.__deep = new Deep($("#deep"), cfg);
    window.__deep.start();
    if ($("#gallery").dataset.done) return;
    let man = { shots: [] };
    try { man = await getJSON("/static/showcase/index.json"); } catch (e) { /* 없으면 그림만 */ }
    $("#gallery").dataset.done = "1";
    $("#gallery").innerHTML = man.shots.map(s => `<div class="shot"><img src="/static/showcase/${esc(s.file)}" alt="${esc(s.title)}">
      <div class="cap"><b>${esc(s.title)}</b><p>${esc(s.caption)}</p>${s.live ? `<a data-live="${esc(s.live)}">라이브로 보기 ▸</a>` : ""}</div></div>`).join("");
    $("#gallery").onclick = e => {
      const a = e.target.closest("a[data-live]");
      if (a) { window.open("/?" + a.dataset.live, "_blank"); return; }
      const im = e.target.closest("img");
      if (im) { const z = document.createElement("div"); z.className = "zoomview"; z.innerHTML = `<img src="${im.src}">`; z.onclick = () => z.remove(); document.body.appendChild(z); }
    };
  }

  async function showDoc(sel, name) {
    const r = await fetch("/api/doc/" + encodeURIComponent(name).replace(/%2F/g, "/"));
    $(sel).innerHTML = r.ok ? MD.render(await r.text()) : `<p>문서를 찾지 못했습니다: ${esc(name)}</p>`;
  }

  function renderList(sel, title, pred, empty) {
    const list = docs.filter(pred);
    $(sel).innerHTML = `<h2>${title}</h2>` + (list.length ? `<div class="doclist">${list.map(d => `<a data-doc="${esc(d.name)}">${esc(d.name)}</a>`).join("")}</div><div id="${sel.slice(1)}View"></div>` : `<p>${empty || "문서 없음"}</p>`);
    $(sel).onclick = e => { const a = e.target.closest("a[data-doc]"); if (a) showDoc(sel + "View", a.dataset.doc); };
  }

  function renderLedger() {
    const tag = s => s === "정식" ? "ga" : s === "알파" || s === "베타" ? "alpha" : "poc";
    let h = `<h2>과정 대장 — 2027년판 9종목 (과목별 · 필기·실기 짝)</h2>${cfg.ok_note ? `<p class="note">${esc(cfg.ok_note)}</p>` : ""}<table><tr><th>#</th><th>OK 순서</th><th>과정</th><th>경로</th><th>입구</th><th>상태</th><th>드라이브</th><th>메모</th></tr>`;
    for (const c of cfg.courses) h += `<tr${c.out_of_scope ? ' style="opacity:.5"' : ""}><td>${c.order}</td><td>${c.ok_order || ""}</td><td><b>${c.edition ? c.edition + " " : ""}${esc(c.name)}</b><br><code>${esc(c.id)}</code></td><td>${esc(cfg.routes[c.route].name)}</td><td>${esc(c.gate)}</td><td>${esc(c.status)}</td><td>${(c.drive || []).map(esc).join("<br>")}</td><td>${esc(c.note)}</td></tr>`;
    h += `</table><h2>요약반 · 연구소 산물</h2><table><tr><th>산물</th><th>자리</th><th>단계</th><th>지금</th><th>다음</th></tr>`;
    $("#ledger").innerHTML = h + extrasRows() + `</table>` + inventoryHtml();
    function extrasRows() {
      return (cfg.extras || []).map(x => `<tr><td><b>${esc(x.name)}</b><br><small>${esc(x.app)}</small></td><td>${esc(x.line)}</td><td><span class="tag ${tag(x.stage)}">${esc(x.stage)}</span></td><td>${esc(x.now)}</td><td>${esc(x.next)}</td></tr>`).join("");
    }
  }

  function inventoryHtml() {
    const inv = st.inventory;
    if (!inv || !(inv.items || []).length) return `<h2>최근 재고 조사</h2><p>아직 없음 — dry-run 을 돌리면 견본 재고가 여기에 뜹니다.</p>`;
    return `<h2>최근 재고 조사 <small>(${esc(inv.ts.slice(0, 16))} · dry-run 견본)</small></h2><table><tr><th>산물</th><th>무엇</th><th>어디</th><th>결정</th><th>이유</th></tr>` +
      inv.items.map(i => `<tr><td>${esc(i.product)}</td><td>${esc(i.what)}</td><td>${esc(i.where)}</td><td><b>${esc(i.decision)}</b></td><td>${esc(i.why || "")}</td></tr>`).join("") + `</table>`;
  }

  function renderFindings() {
    const f = st.findings;
    $("#findings").innerHTML = `<h2>볼 곳 목록</h2><p>실마다 자동으로 고치고, 못 고친 것만 여기에 올라옵니다. 사람은 이 구간 + 부마다 첫 강 하나만 봅니다.</p>` +
      (f.length ? `<table><tr><th>실</th><th>어디(시각)</th><th>이유</th><th>자동 처리</th></tr>` +
        f.map(x => `<tr><td>${esc(nm(x.room))}</td><td>${esc(x.where)}</td><td>${esc(x.why)}${x.sample ? " <small>(견본)</small>" : ""}</td><td>${esc(x.auto)}</td></tr>`).join("") + `</table>`
        : `<p class="empty">지금은 없음</p>`);
  }
})();
