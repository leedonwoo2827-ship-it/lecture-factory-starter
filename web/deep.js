// 24/7 탭 — NAS 심해 보관소 단면도(비전, 실시간 JS)
// 지상(사람이 일함) → 지하 B1~B3(완성물 · 드라이브 약속 자리) → 심해: 연도판 지층
//   2027(지금 만드는 판, 9종목 = 종목별 필기·실기 짝) → 2026 → 2025 → … ∞ (오래될수록 깊이)
// 엘리베이터는 일이 생기면 내려가 꺼내 온다: 질문 찾기 · 재료 꺼내기 · 검수 다시 · 개정(지난 판 원본 → 다음 판)
(function () {
  const F = (px, b) => `${b ? "bold " : ""}${px}px Galmuri11, "Malgun Gothic", sans-serif`;
  const rnd = k => ((Math.sin(k * 12.9898) * 43758.5453) % 1 + 1) % 1;
  const EXAM = n => n.replace(/\s*(필기|실기)$/, "");
  const ORDER = ["SQLD", "컴활 2급", "컴활 1급", "정보처리산업기사", "정보처리기사"];   // 화면 순서(종목별 묶음)
  const SHORT = n => (n.match(/(필기|실기)$/) || [n])[0];
  const rank = k => { const i = ORDER.indexOf(k); return i < 0 ? 99 : i; };

  class Deep {
    constructor(canvas, cfg) {
      this.cv = canvas; this.g = canvas.getContext("2d");
      const cs = cfg.courses.slice();
      this.edition = Math.max(...cs.map(c => c.edition || 2027));
      this.past = ((cfg.archive || {}).editions || []).slice().sort((a, b) => b - a);
      const groups = {};
      for (const c of cs) (groups[EXAM(c.name)] = groups[EXAM(c.name)] || []).push(c);
      this.groups = Object.keys(groups).sort((a, b) => rank(a) - rank(b))
        .map(k => ({ exam: k, pods: groups[k].sort((a, b) => /실기$/.test(a.name) - /실기$/.test(b.name)) }));
      this.fish = Array.from({ length: 8 }, (_, i) => ({ x: rnd(i + 1) * 1600, y: rnd(i + 7), s: 10 + rnd(i + 3) * 20, d: i % 2 ? 1 : -1 }));
      this.bub = Array.from({ length: 70 }, (_, i) => ({ x: rnd(i + 11), y: rnd(i + 23), s: 1 + rnd(i + 5) * 2 }));
      this.on = false;
    }
    start() { if (this.on) return; this.on = true; const f = now => { if (!this.on) return; if (!document.hidden) this.draw(now); requestAnimationFrame(f); }; requestAnimationFrame(f); }
    stop() { this.on = false; }

    draw(now) {
      const cv = this.cv, g = this.g, dpr = window.devicePixelRatio || 1;
      const W = cv.clientWidth, H = cv.clientHeight;
      if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      const t = now / 1000;
      const pw = Math.max(130, Math.min(200, Math.floor((W - 260) / 5.6))), ph = 50, gap = pw + 22;
      const cx = Math.round(Math.max(gap * 2 + 70, W * 0.4));              // 엘리베이터 축(왼쪽 2묶음 | 오른쪽 3묶음)
      const yG = 92, yB = yG + 22, fh = 38, yS = yB + fh * 3;              // 지상 · 지하 · 심해 시작

      // ---- 지상 ----
      g.fillStyle = "#EAF2F8"; g.fillRect(0, 0, W, yG);
      g.fillStyle = "#D9E6C8"; g.fillRect(0, yG - 14, W, 14);
      g.fillStyle = "#F1ECE1"; g.fillRect(cx - 330, yG - 40, 660, 40);
      g.fillStyle = "#DDB585"; g.fillRect(cx - 200, yG - 8, 400, 8);
      for (let i = 0; i < 11; i++) { g.fillStyle = i % 2 ? "#F08A24" : "#3D7BE8"; g.fillRect(cx - 320 + i * 64, yG - 40, 52, 3); }
      for (let i = 0; i < 6; i++) {
        const x = cx - 280 + ((t * 30 + i * 97) % 560);
        g.fillStyle = ["#F08A24", "#3D7BE8", "#22A99A"][i % 3]; g.fillRect(Math.round(x), yG - 20, 5, 8);
        g.fillStyle = "#2F333B"; g.fillRect(Math.round(x) + 1, yG - 24, 3, 4);
      }
      this.label(g, "지상 — 사람이 일하는 곳 (24/7)", 16, 14, "#2F333B", true);

      // ---- 지하: 완성물 ----
      g.fillStyle = "#8C6B4F"; g.fillRect(0, yG, W, yB - yG);
      for (let k = 0; k < 3; k++) {
        const y = yB + k * fh;
        g.fillStyle = k % 2 ? "#5E4A3A" : "#6A5442"; g.fillRect(0, y, W, fh);
        g.fillStyle = "#3E3128"; g.fillRect(0, y + fh - 3, W, 3);
        for (let s = 0; s < 22; s++) {
          const x = 44 + s * ((W - 88) / 22); if (Math.abs(x + 20 - cx) < 50) continue;
          g.fillStyle = "#C9A27A"; g.fillRect(x, y + 7, 40, fh - 13);
          for (let b = 0; b < 4; b++) { g.fillStyle = ["#F08A24", "#3D7BE8", "#22A99A", "#E5484D", "#F5C542"][(s + b + k) % 5]; g.fillRect(x + 4 + b * 9, y + 10, 6, fh - 19); }
        }
        this.label(g, `B${k + 1}`, 10, y + 6, "#FFE7A0", true);
      }
      g.fillStyle = "rgba(26,31,46,.78)"; g.fillRect(W - 334, yB + 6, 318, 26);
      this.label(g, "지하 — 완성물 (드라이브 약속 자리)", W - 324, yB + 11, "#FFFFFF", true);

      // ---- 심해 ----
      const grd = g.createLinearGradient(0, yS, 0, H);
      grd.addColorStop(0, "#1F5C99"); grd.addColorStop(0.4, "#0F3462"); grd.addColorStop(1, "#030A19");
      g.fillStyle = grd; g.fillRect(0, yS, W, H - yS);
      g.save(); g.globalAlpha = 0.08; g.fillStyle = "#BFE3FF";
      for (let i = 0; i < 6; i++) { const x = i * W / 6 + Math.sin(t / 3 + i) * 30; g.beginPath(); g.moveTo(x, yS); g.lineTo(x + 60, yS); g.lineTo(x + 220, H); g.lineTo(x + 140, H); g.fill(); }
      g.restore();
      for (const f of this.fish) {
        f.x += f.d * 0.25; if (f.x < -60) f.x = W + 60; if (f.x > W + 60) f.x = -60;
        const y = yS + 40 + f.y * (H - yS - 60), s = f.s; g.fillStyle = "rgba(3,10,25,.5)";
        g.beginPath(); g.ellipse(f.x, y, s, s / 2.6, 0, 0, 6.29); g.fill();
        g.beginPath(); g.moveTo(f.x - f.d * s, y); g.lineTo(f.x - f.d * s * 1.6, y - s / 2.5); g.lineTo(f.x - f.d * s * 1.6, y + s / 2.5); g.fill();
      }
      this.label(g, "NAS 심해 보관소 — 연도판이 쌓임 · 오래될수록 깊이 · 질문 찾기 · 개정할 때 내려가 꺼내 옴", 16, yS + 10, "#BFE3FF", true);

      // 묶음 x 자리: 왼쪽 2 · 오른쪽 3
      const gx = [cx - 40 - gap - pw, cx - 40 - pw, cx + 40, cx + 40 + gap, cx + 40 + gap * 2];
      const slots = {};
      const y27 = yS + 40;
      const h27 = 48 + ph * 2 + 14;
      this.band(g, W, y27, h27, `${this.edition}년판 — 지금 만드는 중`, "#FFB463", 0.08);
      this.groups.forEach((gr, i) => {
        const x = gx[i % gx.length];
        this.label(g, gr.exam, x + 2, y27 + 28, "#FFE7C2", true, 13);
        gr.pods.forEach((c, j) => { slots[`${this.edition}:${c.id}`] = [x, y27 + 46 + j * (ph + 6)]; });
      });
      let y = y27 + h27 + 8;
      const sh = 24;
      this.past.forEach((ed, k) => {
        const bh = 30 + sh * 2 + 10;
        this.band(g, W, y, bh, `${ed}년판 — 보관 완료 (개정 원본)`, "#7FA9FF", 0.05 - k * 0.02);
        this.groups.forEach((gr, i) => {
          const x = gx[i % gx.length];
          gr.pods.forEach((c, j) => { slots[`${ed}:${c.id}`] = [x, y + 28 + j * (sh + 4)]; });
        });
        y += bh + 6;
      });

      // ---- 엘리베이터 일감 ----
      const P = 14, n = Math.floor(t / P), phs = (t / P) % 1;
      const live = this.groups.flatMap(gr => gr.pods).filter(c => !c.out_of_scope);
      const jobs = ["개정하러", "질문 찾으러", "개정하러", "재료 꺼내러", "검수 다시 보러"];
      const why = jobs[n % jobs.length];
      const c = live[(n * 5 + 3) % live.length];
      const ed = why === "개정하러" && this.past.length ? this.past[Math.floor(n / 2) % this.past.length] : this.edition;
      const key = `${ed}:${c.id}`, tgt = slots[key];
      const top = yG - 50, bot = tgt ? tgt[1] + 4 : yS + 60;
      const ease = u => u * u * (3 - 2 * u);
      const cy = phs < 0.35 ? top + (bot - top) * ease(phs / 0.35) : phs < 0.6 ? bot : top + (bot - top) * (1 - ease((phs - 0.6) / 0.4));
      const stay = phs >= 0.35 && phs < 0.6;

      // 캡슐
      for (const gr of this.groups) for (const c2 of gr.pods) {
        const k27 = `${this.edition}:${c2.id}`;
        const kind = c2.out_of_scope ? "off" : /다음/.test(c2.status) ? "next" : /완료/.test(c2.status) ? "done" : "todo";
        this.pod(g, slots[k27], [`${this.edition} ${c2.name}`, `${this.edition} ${SHORT(c2.name)}`], c2.out_of_scope ? "봉인 — 공장 범위 밖" : c2.status || "", pw, ph, t, cx, stay && key === k27, kind);
        this.past.forEach((e2, k) => this.pod(g, slots[`${e2}:${c2.id}`], [`${e2} ${c2.name}`, `${e2} ${SHORT(c2.name)}`], null, pw, sh, t, cx, stay && key === `${e2}:${c2.id}`, "past", 0.9 - k * 0.22));
      }
      // … ∞
      for (let k = 0; k < 3; k++) {
        const yy = y + k * 20; if (yy > H - 40) break;
        g.save(); g.globalAlpha = 0.28 - k * 0.08; g.strokeStyle = "#BFE3FF"; g.setLineDash([5, 4]);
        for (const x of gx) g.strokeRect(x, yy, pw, 12);
        g.restore();
      }
      this.label(g, "… 그 전 판은 계속 아래로", 16, Math.min(H - 30, y + 2), "rgba(191,227,255,.75)", false, 13);
      g.fillStyle = "rgba(191,227,255,.9)"; g.font = F(30, true); g.textBaseline = "alphabetic"; g.fillText("∞", cx - 9, H - 10);

      // 축 · 칸
      g.fillStyle = "rgba(166,215,242,.25)"; g.fillRect(cx - 26, yG - 60, 52, H - yG + 60);
      g.fillStyle = "#6E7C92"; g.fillRect(cx - 28, yG - 60, 3, H); g.fillRect(cx + 25, yG - 60, 3, H);
      g.fillStyle = "#F7F3EA"; g.fillRect(cx - 20, cy, 40, 34); g.fillStyle = "#6E7C92"; g.fillRect(cx - 20, cy, 40, 4);
      g.fillStyle = "#9DCBEA"; g.fillRect(cx - 14, cy + 8, 28, 12);
      g.fillStyle = "#F08A24"; g.fillRect(cx - 4, cy + 22, 3, 8); g.fillStyle = "#2F333B"; g.fillRect(cx - 4, cy + 19, 3, 3);
      const dep = cy < yS ? (cy < yB ? "지상" : "B" + (1 + Math.floor((cy - yB) / fh))) : "심해 " + Math.round((cy - yS) * 7) + "m";

      // 상태판(오른쪽 위, 지하 칸)
      const what = why === "개정하러" && ed !== this.edition ? `${ed} ${c.name} 원본 → ${this.edition}년판` : `${ed} ${c.name}`;
      const msg = `${stay ? "꺼내는 중" : phs < 0.35 ? why : "올라가는 중"} — ${what}`;
      g.font = F(14, true); const bw = Math.max(g.measureText(msg).width, 170) + 20;
      const bx = W - bw - 16, by = yB + 40;
      g.fillStyle = stay ? "#FFE7A0" : "#FFFFFF"; g.fillRect(bx, by, bw, 44);
      g.strokeStyle = "#1A1F2E"; g.lineWidth = 2; g.strokeRect(bx, by, bw, 44);
      this.label(g, "엘리베이터 · " + dep, bx + 10, by + 5, "#A8530A", true, 13);
      this.label(g, msg, bx + 10, by + 23, "#1A1F2E", true, 14);

      for (const b of this.bub) {
        b.y -= 0.0009 * b.s; if (b.y < 0) { b.y = 1; b.x = rnd(t + b.s); }
        const yy = yS + b.y * (H - yS);
        g.strokeStyle = "rgba(191,227,255,.45)"; g.lineWidth = 1; g.beginPath(); g.arc(b.x * W, yy, b.s, 0, 6.29); g.stroke();
      }
    }

    band(g, W, y, h, title, color, a) {
      g.fillStyle = `rgba(191,227,255,${Math.max(0.02, a)})`; g.fillRect(0, y, W, h);
      g.fillStyle = color; g.fillRect(0, y, 4, h);
      this.label(g, title, 14, y + 8, color, true, 14);
    }

    pod(g, at, name, sub, w, h, t, cx, active, kind, alpha = 1) {
      if (!at) return;
      const [full, short] = name, [x, y] = at, off = kind === "off", past = kind === "past";
      g.save(); g.globalAlpha = alpha;
      g.strokeStyle = "rgba(191,227,255,.3)"; g.lineWidth = 1;
      g.beginPath(); g.moveTo(x < cx ? x + w : x, y + h / 2); g.lineTo(x < cx ? cx - 26 : cx + 26, y + h / 2); g.stroke();
      const glow = off || past ? 0 : 0.35 + 0.25 * Math.sin(t * 1.6 + x);
      if (glow) { g.fillStyle = `rgba(${kind === "next" ? "255,180,99" : kind === "done" ? "98,214,200" : "127,169,255"},${glow * 0.45})`; g.fillRect(x - 4, y - 4, w + 8, h + 8); }
      g.fillStyle = off ? "#3A4150" : past ? "#BFD3E6" : "#E9F4FB"; g.fillRect(x, y, w, h);
      g.fillStyle = off ? "#59606E" : past ? "#7FA9FF" : kind === "next" ? "#F08A24" : kind === "done" ? "#22A99A" : "#3D7BE8"; g.fillRect(x, y, 5, h);
      g.strokeStyle = active ? "#F5C542" : off ? "#59606E" : "#6E7C92"; g.lineWidth = active ? 4 : 2; g.strokeRect(x + 1, y + 1, w - 2, h - 2);
      const fit = (s, px, maxW, bold) => { g.font = F(px, bold); if (g.measureText(s).width <= maxW) return s; while (s && g.measureText(s + "…").width > maxW) s = s.slice(0, -1); return s + "…"; };
      const pick = (px, mw) => { g.font = F(px, true); return g.measureText(full).width <= mw ? full : fit(short, px, mw, true); };
      if (past) this.label(g, pick(12, w - 16), x + 10, y + 6, "#1A1F2E", true, 12);
      else {
        this.label(g, pick(14, w - 18), x + 12, y + 8, off ? "#9AA3B2" : "#1A1F2E", true, 14);
        this.label(g, fit(sub, 12, w - 18), x + 12, y + 29, off ? "#7C8494" : "#5E6470", false, 12);
      }
      g.restore();
    }
    label(g, s, x, y, color, bold, px = 15) { g.font = F(px, bold); g.fillStyle = color; g.textBaseline = "top"; g.fillText(s, Math.round(x), Math.round(y)); }
  }
  window.Deep = Deep;
})();
