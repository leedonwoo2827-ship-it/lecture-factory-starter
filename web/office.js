// 공장 화면 — 나선형 고리 지도(factory/layout.py 가 계산)를 그림 시트로 그리고, 사건 기록으로 직원을 움직인다.
// 대기: 마당(가끔 자리 옮김) · 배정: 한 명만 걸어감 · 작업: 말풍선 진행률(최소 3초) · GPU: 아나운서실 줄
// 결재: 대표 창구 줄 · 인계 · 실패: 빨간 ! · 끝: 마당으로
(function () {
  const A = window.Atlas;
  const HOLD_MS = 3000, SPEED = 4.2;            // 말풍선 최소 유지 · 걷는 속도(칸/초)
  const PAD = 40, TOP = 90;
  const RANK = { manager: "공장장", lead: "실장", worker: "작업자" };
  const STATE = { idle: "대기", walking: "이동", working: "작업 중", asking: "결재 기다림", waiting: "줄 서는 중" };
  const BUBBLE = { info: "일반", work: "일반", wait: "일반", ask: "승인 요청", bad: "실패", ok: "끝" };
  const BADGE = { PoC: ["#E4DDFB", "#5B4AA8"], 알파: ["#FFE7A0", "#8A6508"], 베타: ["#FFD9A8", "#A8530A"], 정식: ["#D3F5E0", "#1F7A4F"] };
  const OUT = new Set(["yard", "open"]);
  const k = (x, y) => x + "," + y;

  class Office {
    constructor(canvas, cfg, hover, ui) {
      this.cv = canvas; this.ctx = canvas.getContext("2d"); this.hover = hover; this.ui = ui || {};
      this.L = cfg.layout; this.staff = cfg.org.staff;
      this.rooms = Object.fromEntries(this.L.rooms.map(r => [r.id, r]));
      this.flash = {}; this.crate = null; this.last = performance.now();
      this.zoom = null; this.cam = null; this.drag = null;
      // 지상의 계절(실제 날짜) · 날씨(공장 상태: 결재 밀림 = 흐림, 멈춤 = 비, 끝 = 맑음). 미리보기: ?season=봄|여름|가을|겨울
      const qs = new URLSearchParams(location.search).get("season");
      this.season = ["봄", "여름", "가을", "겨울"].includes(qs) ? qs : ["겨울", "겨울", "봄", "봄", "봄", "여름", "여름", "여름", "가을", "가을", "가을", "겨울"][new Date().getMonth()];
      this.asks = 0; this.failed = false; this.parts = [];
      const qh = new URLSearchParams(location.search).get("hour");   // 미리보기: ?hour=22
      this.fixedHour = qh !== null && !isNaN(+qh) ? +qh : null;
      const [xa, ya, xb, yb] = this.L.bounds;
      this.W = (xb - ya - (xa - yb)) * 16 + PAD * 2;
      this.H = (xb + yb - xa - ya) * 8 + TOP + PAD;
      this.ox = -(xa - yb) * 16 + PAD; this.oy = -(xa + ya) * 8 + TOP;
      this.ready = this.init(cfg);
    }

    async init(cfg) {
      await A.load("/static/" + cfg.org.layout.atlas);
      this.buildLayers();
      this.placeSigns();
      const homes = this.L.homes.slice();
      this.workers = {};
      const ceo = this.rooms.ceo;
      this.staff.forEach((s, i) => {
        let home = homes[i % homes.length].slice();
        if (s.id === "manager" && ceo) home = [ceo.rect[0] + 1.25, ceo.rect[1] + 4.1, "↗"];
        this.workers[s.id] = { id: s.id, s, x: home[0], y: home[1], home, path: [], state: "idle", dir: home[2] || "↙",
          bubble: null, pending: null, mark: null, queue: null, face: null,
          nextWander: performance.now() + 5000 + Math.random() * 12000 };
      });
      this.cv.addEventListener("mousemove", e => this.onMove(e));
      this.cv.addEventListener("mouseleave", () => { this.hover.style.display = "none"; this.drag = null; });
      this.cv.addEventListener("mousedown", e => { this.drag = { x: e.clientX, y: e.clientY, cam: this.cam.slice(), moved: false }; });
      window.addEventListener("mouseup", e => { if (this.drag && !this.drag.moved) this.onClick(e); this.drag = null; });
      this.cv.addEventListener("wheel", e => { e.preventDefault(); this.setZoom((this.zoom || this.fitZoom()) + (e.deltaY < 0 ? 1 : -1)); }, { passive: false });
      this.cv.addEventListener("dblclick", () => this.setZoom(null));
      document.addEventListener("visibilitychange", () => { if (!document.hidden) this.loop(); });
      this.loop();
    }

    // ---------- 좌표 ----------
    pt(x, y, z = 0) { return [this.ox + (x - y) * 16, this.oy + (x + y) * 8 - z]; }

    // ---------- 바닥 층(한 번만 그림) · 전체 지도 ----------
    buildLayers() {
      const mk = () => { const c = document.createElement("canvas"); c.width = this.W; c.height = this.H; return c; };
      this.floorCv = mk();
      const g = this.floorCv.getContext("2d");
      g.imageSmoothingEnabled = false;
      for (const [n, x, y] of this.L.floor) A.draw(g, n, ...this.pt(x, y));
      for (const [n, x, y] of this.L.overlay) A.draw(g, n, ...this.pt(x, y));
      this.miniCv = mk();
      const m = this.miniCv.getContext("2d");
      m.imageSmoothingEnabled = false;
      m.drawImage(this.floorCv, 0, 0);
      for (const [, n, x, y, z] of this.L.items) n === "_엘리베이터" ? this.drawLift(m, x, y, 0) : A.draw(m, n, ...this.pt(x, y, z));
    }

    // ---------- 문패(실마다 하나, 겹치면 위로) ----------
    placeSigns() {
      const g = this.ctx, taken = [];
      const ov = (a, b) => { const w = Math.min(a[2], b[2]) - Math.max(a[0], b[0]), h = Math.min(a[3], b[3]) - Math.max(a[1], b[1]); return w > 0 && h > 0 ? w * h : 0; };
      this.signs = [];
      for (const r of this.L.rooms) {
        const label = r.empty ? "빈 실(공사 예정)" : r.label || r.name;
        const tw = A.textW(g, label, 12);
        const icon = ["아이콘/" + label, "아이콘/" + r.name, "아이콘/" + r.kind].find(n => A.has(n)) || null;   // 편집2실 → 편집 아이콘
        const bw = r.badge ? A.textW(g, r.badge, 8, true) + 8 : 0;
        const w = 6 + (icon ? 12 : 0) + tw + (bw ? bw + 4 : 0) + 4, h = 17;
        let [X, Y] = r.empty ? this.pt(r.rect[0] + r.rect[2] / 2, r.rect[1] + r.rect[3] / 2, 56) : this.pt(...r.sign_at);
        let best = null;
        [0, 10, -8, 20, -16, 30].forEach((dz, i) => {
          const box = [X - w / 2, Y - dz - h / 2, X + w / 2, Y - dz + h / 2];
          const cost = taken.reduce((s, q) => s + ov(box, q), 0) * 10 + i;
          if (!best || cost < best[0]) best = [cost, box];
        });
        taken.push(best[1]);
        this.signs.push({ r, label, icon, tw, bw, box: best[1] });
      }
      // 층 표시 · 정문 · 묶음 이름
      this.chips = [];
      for (const gt of this.L.gates) {
        const [gx, gy, gw, gh] = gt.rect;
        this.chips.push({ text: gt.ring + "층", at: this.pt(gx + gw / 2, gy + gh / 2), bg: "#FFFFFF", fg: "#2F333B" });
      }
      const outer = this.L.gates[this.L.gates.length - 1].rect;
      const lf = this.L.lift;
      if (lf) this.chips.push({ text: "보관 엘리베이터 · 지하 → 심해 ∞", at: this.pt(lf[0] + lf[2] + 0.6, lf[1] + lf[3] + 0.6), bg: "#FFFFFF", fg: "#2558C4" });
      this.chips.push({ text: "정문", at: this.pt(outer[0] + outer[2] / 2, outer[1] + outer[3] + 0.9), bg: "#F08A24", fg: "#1A1F2E" });
      for (const [gname, ids] of Object.entries(this.L.groups || {})) {
        const ss = this.signs.filter(s => ids.includes(s.r.id));
        const mid = ss[Math.floor((ss.length - 1) / 2)];
        if (!mid) continue;
        const lab = gname.includes("연구소");
        this.chips.push({ text: gname, at: [(mid.box[0] + mid.box[2]) / 2, mid.box[1] - 9], bg: lab ? "#62D6C8" : "#FFB463", fg: "#1A1F2E" });
      }
    }

    // ---------- 길찾기(factory/layout.py can_step 과 같은 규칙) ----------
    canStep(a, b) {
      const ra = this.L.walk[k(a[0], a[1])], rb = this.L.walk[k(b[0], b[1])];
      if (ra === undefined || rb === undefined) return false;
      if (ra === rb || (OUT.has(ra) && OUT.has(rb))) return true;
      let [ia, ib, ri, ro] = OUT.has(ra) ? [b, a, rb, ra] : [a, b, ra, rb];
      if (!OUT.has(ro)) return false;
      const d = this.L.doors[k(ia[0], ia[1])];
      return !!d && d[0] === ri && d[1] === ib[0] && d[2] === ib[1];
    }
    path(from, to) {
      const s = [Math.floor(from[0]), Math.floor(from[1])], g = [Math.floor(to[0]), Math.floor(to[1])];
      const goal = k(...g), prev = new Map([[k(...s), null]]), q = [s];
      while (q.length) {
        const c = q.shift();
        if (k(...c) === goal) break;
        for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
          const n = [c[0] + dx, c[1] + dy], kk = k(...n);
          if (prev.has(kk) || !this.canStep(c, n)) continue;
          prev.set(kk, c); q.push(n);
        }
      }
      if (!prev.has(goal)) return [to.slice(0, 2)];
      const out = []; let cur = g;
      while (cur) { out.unshift([cur[0] + 0.5, cur[1] + 0.5]); cur = prev.get(k(...cur)); }
      out.shift(); out.pop();
      out.push(to.slice(0, 2));
      return out;
    }

    targetOf(w, to) {
      w.queue = null; w.face = null;
      if (to === "yard" || to === "_stay") { w.face = w.home[2] || null; return w.home; }
      const qr = to === "ceo_queue" ? this.rooms.ceo : to === "announcer_queue" ? this.rooms.announcer : null;
      if (qr && qr.queue && qr.queue.length) {
        const n = Object.values(this.workers).filter(o => o !== w && o.queue === to).length;
        w.queue = to; w.face = to === "ceo_queue" ? "↖" : "↗";
        const t = qr.queue[Math.min(n, qr.queue.length - 1)];
        return [t[0] + 0.5, t[1] + 0.5];
      }
      const r = this.rooms[to];
      if (!r) return w.home;
      w.face = r.work_spot[2];
      return r.work_spot;
    }

    walk(w, to, instant) {
      const t = this.targetOf(w, to);
      if (instant) { w.x = t[0]; w.y = t[1]; w.path = []; if (w.face) w.dir = w.face; return; }
      w.path = this.path([w.x, w.y], t);
      w.spd = Math.max(SPEED, w.path.length / 2.6);   // 먼 실도 감독의 걷는 시간(약 3초) 안에 도착
    }

    doorOut(roomId) {
      const r = this.rooms[roomId];
      if (!r || !r.door_tiles) return null;
      const d = this.L.doors[k(...r.door_tiles[0])];
      return d ? [d[1] + 0.5, d[2] + 0.5] : null;
    }

    // ---------- 말풍선 ----------
    say(w, text, kind = "info", pct = null, instant = false) {
      if (!w) return;
      const now = performance.now();
      if (w.bubble && w.bubble.text === text) { w.bubble.pct = pct; w.bubble.kind = kind; return; }
      const b = { text, kind, pct, at: now };
      if (instant || !w.bubble || now - w.bubble.at >= HOLD_MS) { w.bubble = b; w.pending = null; } else w.pending = b;
    }
    hush(w) { w.bubble = null; w.pending = null; }

    // ---------- 사건 ----------
    onEvent(e, live) {
      if (!this.workers) return;
      let w = this.workers[e.worker];
      const name = id => (this.workers[id] ? this.workers[id].s.name : id);
      const m = this.workers.manager;
      switch (e.kind) {
        case "run_start": {
          this.asks = 0; this.failed = false;
          const p = this.doorOut("intake") || [2, 16];
          this.crate = { x: p[0], y: p[1], path: [] };
          for (const v of Object.values(this.workers)) v.mark = null;
          break;
        }
        case "assign":
          if (w) { this.say(w, `맡음: ${e.desc}`, "info", null, !live); w.state = "walking"; }
          this.moveCrate(e.room, live);
          break;
        case "walk":
          if (w) { this.walk(w, e.to, !live); w.state = e.to === "yard" ? "idle" : e.to.endsWith("_queue") ? "waiting" : "walking"; }
          break;
        case "work_start": case "progress":
          if (w) { w.state = "working"; this.say(w, e.msg || "작업", "work", e.pct, !live); }
          break;
        case "lock_wait":
          if (w) { w.state = "waiting"; this.say(w, `줄 서는 중 — ${e.msg || e.lock}`, "wait", null, !live); }
          break;
        case "lock_take":
          if (w && live) this.say(w, `${e.lock.toUpperCase()} 잡음`, "info");
          break;
        case "skip":
          this.flash[e.room] = performance.now() + (live ? 6000 : 0);
          break;
        case "check":
          if (w) {
            const n = (e.findings || []).length;
            w.mark = { kind: n ? "bad" : "ok", until: performance.now() + (live ? 12000 : 0) };
            this.say(w, n ? `볼 곳 ${n} · 자동 고침 ${e.fixed || 0}` : `검사 통과 · 자동 고침 ${e.fixed || 0}`, n ? "bad" : "ok", null, !live);
          }
          break;
        case "inventory":
          this.say(w || this.workers.keeper, e.msg || "재고 조사 끝", "ok", null, !live);
          break;
        case "approval_request":
          this.asks++;
          if (w) { w.state = "asking"; this.say(w, `${e.gate} 결재 부탁드려요`, "ask", null, true); }
          break;
        case "approval": {
          if (e.by !== "공장장") this.asks = Math.max(0, this.asks - 1);
          const t = this.workers[e.worker];
          const word = e.decision === "ok" ? "OK" : e.decision === "redo" ? "다시" : "멈춤";
          if (e.by === "공장장") { if (live) this.say(m, `1차 결재 OK — ${name(e.worker)}`, "ok"); }
          else if (t) { t.state = "walking"; this.say(t, `${e.gate} ${word} (${e.by})`, e.decision === "ok" ? "ok" : "bad", null, true); }
          break;
        }
        case "handoff":
          if ((w = this.workers[e.frm])) this.say(w, `${name(e.to)}에게 넘김`, "info", null, !live);
          break;
        case "home":
          if (w) {
            this.walk(w, "yard", !live || e.quiet); w.state = "idle"; w.queue = null;
            if (!live) this.hush(w); else setTimeout(() => { if (w.state === "idle") this.hush(w); }, 2500);
          }
          break;
        case "chat":
          if (live && m) this.say(m, e.who === "ceo" ? "대표님 말씀 읽는 중…" : "답했습니다 — 대화창", e.who === "ceo" ? "wait" : "ok", null, true);
          break;
        case "run_done":
          this.asks = 0; this.failed = false;
          this.moveCrate("shipping", live);
          if (live) this.say(m, e.msg || "한 바퀴 끝", "ok", null, true);
          break;
        case "run_fail":
          this.asks = 0; this.failed = !e.stale && !e.stopped && e.msg !== "멈춤";   // 대표가 멈춘 것·재시작으로 끊긴 것은 고장이 아님
          for (const v of Object.values(this.workers)) {   // 남은 말풍선·줄 정리, 모두 마당으로
            if (v.state !== "idle") { this.walk(v, v.id === "manager" ? "_stay" : "yard", !live); v.state = "idle"; v.queue = null; }
            if (!live || e.stale) this.hush(v);
          }
          if (live) this.say(m, `멈춤: ${e.msg || ""}`, "bad", null, true);
          break;
      }
    }

    moveCrate(roomId, live) {
      const c = this.crate, to = this.doorOut(roomId);
      if (!c || !to) return;
      if (!live) { c.x = to[0]; c.y = to[1]; c.path = []; return; }
      c.path = this.path([c.x, c.y], to);
      c.spd = Math.max(SPEED, c.path.length / 2.6);
    }

    // ---------- 보기(확대·이동) ----------
    fitZoom() {
      const cw = this.cv.clientWidth, ch = this.cv.clientHeight;
      const z = Math.min(cw / this.W, ch / this.H);
      return z >= 1 ? Math.floor(z * 2) / 2 : Math.max(0.5, Math.floor(z * 4) / 4);
    }
    setZoom(z) {
      if (z === null) { this.zoom = null; this.cam = null; }
      else this.zoom = Math.max(this.fitZoom(), Math.min(4, Math.round(z)));
      if (this.zoom !== null && this.zoom <= this.fitZoom()) { this.zoom = null; this.cam = null; }
    }
    view() {
      const dpr = window.devicePixelRatio || 1, cw = this.cv.clientWidth, ch = this.cv.clientHeight;
      if (this.cv.width !== Math.round(cw * dpr) || this.cv.height !== Math.round(ch * dpr)) { this.cv.width = Math.round(cw * dpr); this.cv.height = Math.round(ch * dpr); }
      const z = this.zoom || this.fitZoom();
      if (!this.cam || !this.zoom) this.cam = [this.W / 2, this.H / 2];
      const hw = cw / 2 / z, hh = ch / 2 / z;   // 지도 밖으로 너무 나가지 않게
      this.cam[0] = Math.max(Math.min(hw, this.W / 2), Math.min(this.W - Math.min(hw, this.W / 2), this.cam[0]));
      this.cam[1] = Math.max(Math.min(hh, this.H / 2), Math.min(this.H - Math.min(hh, this.H / 2), this.cam[1]));
      const tx = Math.round((cw / 2 - this.cam[0] * z) * dpr), ty = Math.round((ch / 2 - this.cam[1] * z) * dpr);
      return { dpr, cw, ch, z, tx, ty };
    }
    toWorld(e) {
      const r = this.cv.getBoundingClientRect(), v = this.v;
      return [((e.clientX - r.left) * v.dpr - v.tx) / (v.z * v.dpr), ((e.clientY - r.top) * v.dpr - v.ty) / (v.z * v.dpr)];
    }

    loop() {
      if (this.running) return;
      this.running = true;
      const step = now => {
        if (document.hidden) { this.running = false; return; }   // 안 볼 땐 멈춤(렌더 중인 PC)
        this.update(now); this.draw(now);
        requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }

    stepAlong(o, dt) {
      const [tx, ty] = o.path[0];
      const dx = tx - o.x, dy = ty - o.y, d = Math.hypot(dx, dy), s = (o.spd || SPEED) * dt;
      if (Math.abs(dx) > Math.abs(dy)) o.dir = dx > 0 ? "↘" : "↖"; else if (Math.abs(dy) > 0.001) o.dir = dy > 0 ? "↙" : "↗";
      if (d <= s) { o.x = tx; o.y = ty; o.path.shift(); } else { o.x += dx / d * s; o.y += dy / d * s; }
    }

    update(now) {
      const dt = Math.min(0.1, (now - this.last) / 1000); this.last = now;
      const all = Object.values(this.workers);
      for (const w of all) {
        if (w.pending && now - w.bubble.at >= HOLD_MS) { w.bubble = { ...w.pending, at: now }; w.pending = null; }
        if (w.mark && w.mark.until < now) w.mark = null;
        if (w.path.length) { this.stepAlong(w, dt); if (!w.path.length && w.face) w.dir = w.face; }
        else if (w.state === "idle" && w.id !== "manager" && now > w.nextWander) {
          const free = this.L.homes.filter(h => !all.some(o => o.home[0] === h[0] && o.home[1] === h[1]));
          if (free.length) { w.home = free[Math.floor(Math.random() * free.length)]; w.face = null; w.path = this.path([w.x, w.y], w.home); w.spd = SPEED * 0.6; }
          w.nextWander = now + 14000 + Math.random() * 22000;
        }
      }
      if (this.crate && this.crate.path.length) this.stepAlong(this.crate, dt);
    }

    // ---------- 그리기 ----------
    draw(now) {
      const v = this.v = this.view(), g = this.ctx;
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.clearRect(0, 0, this.cv.width, this.cv.height);
      g.setTransform(v.z * v.dpr, 0, 0, v.z * v.dpr, v.tx, v.ty);
      g.imageSmoothingEnabled = false;
      this.drawGround(g, now);
      g.drawImage(this.floorCv, 0, 0);

      // 깊이 순서(발자국 가운데 x+y)로 세우기 — 집기·벽 + 직원 + 과정 상자
      const belt = Math.floor(now / 300) % 2 ? "_2" : "_1";
      const working = new Set();
      const dyn = [];
      for (const w of Object.values(this.workers)) {
        if (w.state === "working") working.add(this.roomAt(w));
        dyn.push([w.x + w.y, w]);
      }
      if (this.crate) dyn.push([this.crate.x + this.crate.y + 0.05, "crate"]);
      dyn.sort((a, b) => a[0] - b[0]);
      const its = this.L.items;
      let j = 0;
      const drawDyn = d => {
        if (d === "crate") { A.draw(g, "집기/과정상자", ...this.pt(this.crate.x, this.crate.y, 6)); return; }
        const w = d, [X, Y] = this.pt(w.x, w.y);
        A.draw(g, w.state === "working" ? "집기/발밑_강조" : "집기/그림자", X, Y);
        const fr = w.path.length ? "걷기" + (1 + Math.floor(now / 120) % 4) : w.state === "working" ? "일하기" + (1 + Math.floor(now / 420) % 2) : "서기";
        if (!A.draw(g, `직원/${w.s.name}/${w.dir}/${fr}`, X, Y)) A.draw(g, `직원/접수/${w.dir}/${fr}`, X, Y);
      };
      for (const [key, n, x, y, z] of its) {
        while (j < dyn.length && dyn[j][0] < key) drawDyn(dyn[j++][1]);
        if (n === "_엘리베이터") { this.drawLift(g, x, y, now); continue; }
        A.draw(g, n.startsWith("집기/컨베이어_") && n.length < 14 ? n.slice(0, -2) + belt : n, ...this.pt(x, y, z));
      }
      while (j < dyn.length) drawDyn(dyn[j++][1]);

      this.workingRooms = working;
      this.drawSky(g, now);
      // 문패 · 칩
      for (const s of this.signs) if (!s.r.empty) this.drawSign(g, s, working.has(s.r.id), now);   // 빈 실은 그림에 이름표가 있음
      for (const c of this.chips) A.chip(g, c.text, c.at[0], c.at[1], c.bg, c.fg);

      // 표시 · 말풍선(맨 위)
      const ws = Object.values(this.workers).sort((a, b) => (a.x + a.y) - (b.x + b.y));
      const placed = [];
      for (const w of ws) {
        const [X, Y] = this.pt(w.x, w.y);
        if (w.mark) A.draw(g, w.mark.kind === "bad" ? "아이콘/머리위_느낌표" : "아이콘/상태_끝", X + (w.mark.kind === "bad" ? 0 : -4), Y - 26);
        if (w.bubble) placed.push(this.drawBubble(g, w.bubble, X, Y, placed));
      }
      if (this.ui.signal) {
        const [t, c] = this.signal();
        if (this.ui.signal.dataset.v !== t) { this.ui.signal.dataset.v = t; this.ui.signal.className = "sig " + c; this.ui.signal.innerHTML = `<i></i>공장 ${t}`; }
      }
      if (this.ui.zoomChip) this.ui.zoomChip.textContent = `${this.season} · ${this.timeOfDay()} · ${this.weather()}   ${this.ringText()}   ${v.z >= 1 ? v.z + "배" : Math.round(v.z * 100) + "%"}`;
      this.drawMini(v);
    }

    // ---------- 지상의 계절 · 날씨 ----------
    // 날씨는 자연처럼(계절 확률 · 날짜+시각으로 정해져 모든 화면이 같음). 공장 상태는 따로 신호등(signal)
    weather() {
      const qw = new URLSearchParams(location.search).get("weather");
      if (["맑음", "흐림", "비", "눈"].includes(qw)) return qw;
      const d = new Date(), key = `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}-${Math.floor(this.hour() / 3)}`;
      let h = 2166136261; for (const c of key) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
      const r = ((h >>> 0) % 1000) / 1000;
      const T = { 봄: [["맑음", .55], ["흐림", .3], ["비", .15]], 여름: [["맑음", .45], ["흐림", .25], ["비", .3]],
                  가을: [["맑음", .6], ["흐림", .28], ["비", .12]], 겨울: [["맑음", .5], ["흐림", .3], ["눈", .2]] }[this.season];
      let acc = 0; for (const [w, p] of T) { acc += p; if (r < acc) return w; }
      return "맑음";
    }
    signal() { return this.failed ? ["멈춤", "bad"] : this.asks > 0 ? [`결재 대기 ${this.asks}`, "ask"] : ["순조", "ok"]; }
    hour() { const d = new Date(); return this.fixedHour !== null ? this.fixedHour : d.getHours() + d.getMinutes() / 60; }
    timeOfDay() { const h = this.hour(); return h < 5 || h >= 19.5 ? "밤" : h < 7 ? "새벽" : h < 17 ? "낮" : "저녁"; }
    screenFill(g, color) { g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = color; g.fillRect(0, 0, this.cv.width, this.cv.height); g.restore(); }
    // 건물 바깥(미색 땅) — 날씨·계절은 바깥에서만. 건물 안은 조명(시간)만 바뀜
    outsidePath() {
      if (this._out) return this._out;
      const p = new Path2D();
      p.rect(-4000, -4000, this.W + 8000, this.H + 8000);
      for (const [, x, y] of this.L.floor) {
        const [X, Y] = this.pt(x, y);
        p.moveTo(X, Y); p.lineTo(X + 16, Y + 8); p.lineTo(X, Y + 16); p.lineTo(X - 16, Y + 8); p.closePath();
      }
      return (this._out = p);
    }
    drawGround(g, now) {                                      // 바닥보다 먼저: 바깥 땅을 계절 색으로
      const C = { 봄: "#E3F0D2", 여름: "#D2E9BC", 가을: "#EEDDB8", 겨울: "#F3F6FA" }[this.season];
      g.save(); g.clip(this.outsidePath(), "evenodd");
      g.fillStyle = C; g.fillRect(-4000, -4000, this.W + 8000, this.H + 8000);
      // 땅 무늬(풀 · 낙엽 더미 · 눈 더미) — 자리는 고정, 모양은 계절 따라
      const dot = { 봄: ["#BFDDA0", "#F6B8C8"], 여름: ["#A9D58A", "#8CC46E"], 가을: ["#D9A35A", "#E07A2E"], 겨울: ["#FFFFFF", "#DCE6F2"] }[this.season];
      for (let k = 0; k < 260; k++) {
        const x = (Math.sin(k * 12.9898) * 43758.5453 % 1 + 1) % 1 * (this.W + 600) - 300;
        const y = (Math.sin(k * 78.233) * 12543.123 % 1 + 1) % 1 * (this.H + 400) - 200;
        g.fillStyle = dot[k % 2]; g.fillRect(Math.round(x), Math.round(y), k % 3 ? 3 : 5, 2);
      }
      g.restore();
    }
    drawSky(g, now) {
      const wx = this.weather(), W = this.W, H = this.H;
      g.save(); g.clip(this.outsidePath(), "evenodd");          // ---- 바깥만 ----
      if (wx !== "맑음") {                                     // 흐림·비·눈: 바깥이 어두워지고 구름 그림자가 지나감
        g.fillStyle = wx === "비" ? "rgba(60,72,96,.18)" : "rgba(90,100,120,.12)"; g.fillRect(-4000, -4000, W + 8000, H + 8000);
        g.fillStyle = "rgba(40,50,70,.08)";
        for (let i = 0; i < 4; i++) {
          const cx = ((now / 90 + i * W / 4) % (W + 400)) - 200, cy = H * (0.2 + 0.18 * i);
          g.beginPath(); g.ellipse(cx, cy, 170, 60, 0, 0, Math.PI * 2); g.fill();
        }
      }
      const kind = wx === "비" ? "비" : wx === "눈" ? "눈" : this.season;
      const N = { 비: 220, 눈: 180, 겨울: 70, 가을: 60, 봄: 60, 여름: wx === "맑음" ? 50 : 0 }[kind];
      if (this.partKind !== kind) { this.partKind = kind; this.parts = []; }
      const X0 = -300, X1 = W + 300, Y0 = -200, Y1 = H + 200;
      while (this.parts.length < N) this.parts.push({ x: X0 + Math.random() * (X1 - X0), y: Y0 + Math.random() * (Y1 - Y0), s: 0.5 + Math.random(), p: Math.random() * 6.28 });
      const dt = Math.min(0.05, (now - (this.skyT || now)) / 1000); this.skyT = now;
      for (const q of this.parts) {
        if (kind === "비") {
          q.y += 520 * q.s * dt; q.x -= 120 * q.s * dt;
          g.strokeStyle = "rgba(61,123,232,.5)"; g.lineWidth = 1;
          g.beginPath(); g.moveTo(q.x, q.y); g.lineTo(q.x + 4, q.y - 14); g.stroke();
        } else if (kind === "겨울" || kind === "눈") {
          q.y += 26 * q.s * dt; q.x += Math.sin(now / 900 + q.p) * 10 * dt;
          const z = q.s > 1 ? 3 : 2, fx = Math.round(q.x), fy = Math.round(q.y);
          g.fillStyle = "rgba(90,110,150,.55)"; g.fillRect(fx + 1, fy + 1, z, z);
          g.fillStyle = "#FFFFFF"; g.fillRect(fx, fy, z, z);
        } else if (kind === "가을" || kind === "봄") {
          q.y += 22 * q.s * dt; q.x += (Math.sin(now / 700 + q.p) * 22 - 8) * dt;
          g.fillStyle = kind === "가을" ? (q.p > 3 ? "#E07A2E" : "#C9A23A") : (q.p > 3 ? "#F08CAA" : "#F6B8C8");
          const t = Math.sin(now / 300 + q.p) > 0;
          g.fillRect(Math.round(q.x), Math.round(q.y), t ? 4 : 3, t ? 2 : 3);
        } else {                                              // 여름: 반짝이는 햇살 알갱이
          q.y -= 6 * dt; const a = (Math.sin(now / 500 + q.p) + 1) / 2;
          g.fillStyle = `rgba(255,190,60,${0.3 + 0.6 * a})`; g.fillRect(Math.round(q.x), Math.round(q.y), 2, 2);
        }
        if (q.y > Y1 || q.x < X0 || q.x > X1 || q.y < Y0) { q.x = X0 + Math.random() * (X1 - X0 + 200); q.y = kind === "여름" ? Y1 : Y0; }
      }
      g.restore();
      // ---- 시간(안팎 모두): 새벽 분홍 · 낮 그대로 · 저녁 노을 · 밤 남색. 문패·말풍선은 그 위라 밤에도 읽힘 ----
      const tod = this.timeOfDay();
      if (tod === "새벽") this.screenFill(g, "rgba(255,170,140,.12)");
      if (tod === "저녁") this.screenFill(g, "rgba(255,130,50,.14)");
      if (tod === "밤") {
        this.screenFill(g, "rgba(18,26,66,.34)");
        // 24/7 — 밤에도 실마다 불이 켜져 있음(일하는 실은 더 밝게)
        for (const r of this.L.rooms) {
          if (r.empty) continue;
          const [X, Y] = this.pt(r.rect[0] + r.rect[2] / 2, r.rect[1] + r.rect[3] / 2, 10);
          const on = this.workingRooms && this.workingRooms.has(r.id);
          const gr = g.createRadialGradient(X, Y, 4, X, Y, on ? 110 : 80);
          gr.addColorStop(0, on ? "rgba(255,200,110,.42)" : "rgba(255,214,140,.22)"); gr.addColorStop(1, "rgba(255,214,140,0)");
          g.fillStyle = gr; g.fillRect(X - 110, Y - 110, 220, 220);
        }
      }
    }

    // 원통형 유리 엘리베이터 — 지하 보관층(드라이브·NAS). 층 수 한도 없음
    drawLift(g, x, y, now) {
      const [X, Y] = this.pt(x, y), rx = 28, ry = 14, H = 92;
      const el = (cy, a, b, fill, stroke, half) => {
        g.beginPath(); g.ellipse(X, cy, a, b, 0, half === "front" ? 0 : half === "back" ? Math.PI : 0, half ? (half === "front" ? Math.PI : 2 * Math.PI) : 2 * Math.PI);
        if (fill) { g.fillStyle = fill; g.fill(); } if (stroke) { g.strokeStyle = stroke; g.lineWidth = 2; g.stroke(); }
      };
      if (this.timeOfDay && this.timeOfDay() === "밤" && g === this.ctx) {   // 밤엔 엘리베이터가 빛남
        const gr = g.createRadialGradient(X, Y - H / 2, 4, X, Y - H / 2, 90);
        gr.addColorStop(0, "rgba(255,214,102,.35)"); gr.addColorStop(1, "rgba(255,214,102,0)");
        g.fillStyle = gr; g.fillRect(X - 90, Y - H / 2 - 90, 180, 180);
      }
      el(Y, rx + 5, ry + 3, "#8E97A6");                      // 바닥 테
      el(Y, rx, ry, "#2F333B");                              // 아래로 뚫린 구멍(지하)
      el(Y + 2, rx - 6, ry - 3, "#1A1F2E");
      g.fillStyle = "rgba(166,215,242,.30)"; g.fillRect(X - rx, Y - H, rx * 2, H);   // 유리 몸통
      el(Y - H, rx, ry, "rgba(207,232,248,.55)");
      // 오르내리는 칸
      const t = (now / 5200) % 1, dip = Math.sin(t * Math.PI * 2) * 0.5 + 0.5;
      const cy = Y - 10 - dip * 48;
      g.fillStyle = "#F7F3EA"; g.fillRect(X - 13, cy - 26, 26, 28);
      g.fillStyle = "#6E7C92"; g.fillRect(X - 13, cy - 26, 26, 3); g.fillRect(X - 13, cy, 26, 2);
      g.fillStyle = "#9DCBEA"; g.fillRect(X - 9, cy - 20, 18, 10);
      g.fillStyle = "#F08A24"; g.fillRect(X - 1, cy - 8, 2, 6);
      // 앞 유리 테
      g.strokeStyle = "#6E7C92"; g.lineWidth = 2;
      g.beginPath(); g.moveTo(X - rx, Y); g.lineTo(X - rx, Y - H); g.moveTo(X + rx, Y); g.lineTo(X + rx, Y - H); g.stroke();
      el(Y, rx, ry, null, "#6E7C92", "front");
      el(Y - H, rx, ry, null, "#6E7C92");
      g.fillStyle = "rgba(255,255,255,.55)"; g.fillRect(X - rx + 6, Y - H + 8, 3, H - 16);
      // 층 표시
      const n = Math.floor(now / 700) % 9;                      // 지하(완성물) B1~B6 → 심해(마감 재료) → ∞
      const lab = n < 6 ? "B" + (n + 1) : n < 8 ? "심해" : "∞";
      g.fillStyle = "#1A1F2E"; g.fillRect(X - 17, Y - H - ry - 16, 34, 14);
      A.text(g, lab, X - A.textW(g, lab, 12, true) / 2, Y - H - ry - 15, "#FFB463", 12, true);
      this.liftBox = [X - rx - 4, Y - H - ry - 18, X + rx + 4, Y + ry + 4];
    }

    roomAt(w) {
      const r = this.L.walk[k(Math.floor(w.x), Math.floor(w.y))];
      return OUT.has(r) ? null : r;
    }

    ringText() {
      const n = this.L.rings, last = this.L.rooms.filter(r => r.ring === n && !r.empty).length;
      const cap = 13 + 8 * (n - 1);
      const parts = []; for (let i = 1; i <= n; i++) parts.push(i + "층");
      if (last < cap) parts[n - 1] += " 일부";
      return parts.join(" · ");
    }

    drawSign(g, s, active, now) {
      const [x0, y0, x1, y1] = s.box, r = s.r;
      const plate = active ? "문패/판_활성" : r.empty ? "문패/판_본공장" : "문패/판_" + r.zone;
      g.save();
      if (r.empty) g.globalAlpha = 0.6;
      A.nine(g, plate, x0, y0, x1 - x0, y1 - y0);
      let x = x0 + 5;
      if (s.icon) { A.draw(g, s.icon, x, y0 + 4); x += 12; }
      A.text(g, s.label, x, y0 + 3, "#2F333B", 12);
      x += s.tw + 4;
      if (r.badge) {
        const [bg, fg] = BADGE[r.badge] || BADGE.PoC;
        g.fillStyle = fg; g.fillRect(x, y0 + 3, s.bw, 11);
        g.fillStyle = bg; g.fillRect(x + 1, y0 + 4, s.bw - 2, 9);
        A.text(g, r.badge, x + 4, y0 + 5, fg, 8, true);
      }
      g.restore();
      if ((this.flash[r.id] || 0) > now) A.chip(g, "건너뜀", (x0 + x1) / 2, y0 - 9, "#E6E3DC", "#5E6470");
    }

    drawBubble(g, b, X, Y, placed) {
      const kind = BUBBLE[b.kind] || "일반";
      const lines = wrap(g, b.text, 2, 150);
      const tw = Math.max(...lines.map(l => A.textW(g, l, 12)), b.pct != null ? 70 : 0);
      const w = tw + 10, h = lines.length * 13 + 6 + (b.pct != null ? 7 : 0);
      let bx = X - w / 2, by = Y - 30 - h;
      for (const dx of [0, -w * 0.6, w * 0.6, -w * 1.2, w * 1.2]) {     // 다른 말풍선과 겹치면 옆으로
        const box = [X - w / 2 + dx, by, X + w / 2 + dx, by + h];
        if (!placed.some(p => box[0] < p[2] && box[2] > p[0] && box[1] < p[3] && box[3] > p[1])) { bx = X - w / 2 + dx; break; }
      }
      A.nine(g, `말풍선/${kind}_9칸`, bx, by, w, h);
      const tx = Math.max(bx + 5, Math.min(bx + w - 5, X));
      A.draw(g, `말풍선/${kind}_꼬리`, tx, by + h + 3);
      lines.forEach((l, i) => A.text(g, l, bx + 5, by + 3 + i * 13, "#1A1F2E", 12));
      if (b.pct != null) {
        const py = by + h - 9, pw = w - 10;
        A.nine(g, "말풍선/진행막대_틀", bx + 5, py, pw, 6);
        A.repeatX(g, `말풍선/진행막대_채움_${kind}`, bx + 6, py + 1.5, (pw - 2) * Math.max(0, Math.min(1, b.pct / 100)));
      }
      return [bx, by, bx + w, by + h];
    }

    drawMini(v) {
      const mc = this.ui.mini;
      if (!mc) return;
      const over = this.W * v.z > v.cw + 2 || this.H * v.z > v.ch + 2;
      mc.parentElement.style.display = over ? "block" : "none";
      if (!over) return;
      const g = mc.getContext("2d"), s = mc.width / this.W;
      mc.height = Math.round(this.H * s);
      g.imageSmoothingEnabled = true;
      g.clearRect(0, 0, mc.width, mc.height);
      g.drawImage(this.miniCv, 0, 0, mc.width, mc.height);
      g.strokeStyle = "#F08A24"; g.lineWidth = 2;
      const x = (this.cam[0] - v.cw / 2 / v.z) * s, y = (this.cam[1] - v.ch / 2 / v.z) * s;
      g.strokeRect(x, y, v.cw / v.z * s, v.ch / v.z * s);
      if (!mc.onclick) mc.onclick = e => {
        const r = mc.getBoundingClientRect();
        this.cam = [(e.clientX - r.left) / r.width * this.W, (e.clientY - r.top) / r.height * this.H];
      };
    }

    // ---------- 마우스 ----------
    onMove(e) {
      if (this.drag) {
        const dx = e.clientX - this.drag.x, dy = e.clientY - this.drag.y;
        if (Math.abs(dx) + Math.abs(dy) > 3) this.drag.moved = true;
        if (this.zoom && this.drag.moved) this.cam = [this.drag.cam[0] - dx / this.v.z, this.drag.cam[1] - dy / this.v.z];
        return;
      }
      if (!this.v) return;
      const [mx, my] = this.toWorld(e), rc = this.cv.getBoundingClientRect();
      let html = null;
      for (const w of Object.values(this.workers)) {
        const [X, Y] = this.pt(w.x, w.y);
        if (Math.abs(mx - X) < 8 && my > Y - 24 && my < Y + 3) {
          const s = w.s, room = this.rooms[s.room] ? this.rooms[s.room].name : s.room;
          html = `<b>${s.name}</b> · ${RANK[s.rank] || s.rank}${s.model ? " · " + s.model : ""}<br>자리: ${room}<br>상태: ${STATE[w.state] || w.state}${w.bubble ? "<br>" + esc(w.bubble.text) : ""}`;
        }
      }
      const lb = this.liftBox;
      if (!html && lb && mx >= lb[0] && mx <= lb[2] && my >= lb[1] && my <= lb[3])
        html = "<b>보관 엘리베이터 · 지하 → 심해 ∞</b><br>사람은 지상에서 일하고, 보관은 아래로.<br>지하 = 완성물(드라이브 약속 자리) · 심해 = 마감 재료 압축(콜드 보관)<br>콘텐츠가 늘면 층이 늘어남 — 설계 한도 없음, 늘릴 것은 디스크·PC 뿐";
      if (!html) for (const sg of this.signs) {
        const b = sg.box;
        if (mx >= b[0] && mx <= b[2] && my >= b[1] && my <= b[3]) {
          const r = sg.r;
          html = r.empty ? "<b>빈 실(공사 예정)</b><br>새 실·팀은 org.toml 에 한 줄 → 이 자리에 앉음" :
            `<b>${esc(r.name)}</b> · ${esc(r.zone)} · ${r.ring}층${r.badge ? " · " + esc(r.badge) : ""}${r.note ? "<br>" + esc(r.note) : ""}` +
            (r.shelves && r.shelves.length ? `<br>보관 책꽂이 ${r.shelves.length}칸 — 이 실 산물의 드라이브(NAS) 보관함` : "");
        }
      }
      if (!html) { this.hover.style.display = "none"; return; }
      this.hover.innerHTML = html;
      this.hover.style.left = (e.clientX - rc.left + 14) + "px";
      this.hover.style.top = (e.clientY - rc.top + 10) + "px";
      this.hover.style.display = "block";
    }
    onClick() { /* 다음 단계: 실 누르면 그 실의 보관함·기록 */ }
  }

  function esc(s) { return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;"); }
  function wrap(g, text, maxLines, maxW) {
    const out = []; let cur = "";
    for (const ch of String(text)) {
      if (A.textW(g, cur + ch, 12) > maxW) { out.push(cur); cur = ch.trimStart(); if (out.length === maxLines) break; }
      else cur += ch;
    }
    if (out.length < maxLines && cur) out.push(cur);
    if (out.length === maxLines && A.textW(g, out.join(""), 12) < A.textW(g, String(text), 12) - 1) out[maxLines - 1] = out[maxLines - 1].slice(0, -1) + "…";
    return out.length ? out : [""];
  }

  window.Office = Office;
})();
