// 그림 시트(디자이너 2차 시안) — sprites.png + sprites.json 을 읽어 이름으로 찍는다.
// 시트를 바꾸려면 config/org.toml [layout] atlas 폴더만 바꾸면 된다(이름 규칙은 sprites.json meta 참고).
(function () {
  const FONT = "Galmuri11, 'Malgun Gothic', sans-serif";
  const A = { img: null, frames: {}, meta: {}, ok: false };

  A.load = async function (base) {
    const [meta, img] = await Promise.all([
      fetch(base + "/sprites.json", { cache: "no-store" }).then(r => r.json()),
      new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = base + "/sprites.png"; }),
    ]);
    A.img = img; A.frames = meta.frames; A.meta = meta.meta; A.ok = true;
    try { await Promise.all(["12px Galmuri11", "bold 12px Galmuri11", "8px Galmuri7"].map(f => document.fonts.load(f, "가A"))); } catch (e) { /* 글꼴 없으면 기본 글꼴 */ }
    return A;
  };

  A.has = n => !!A.frames[n];
  A.size = n => { const f = A.frames[n]; return f ? [f.w, f.h] : [0, 0]; };

  // 기준점(anchor)에 맞춰 찍기
  A.draw = function (ctx, name, X, Y) {
    const f = A.frames[name];
    if (!f) return false;
    const [ax, ay] = f.anchor || [0, 0];
    ctx.drawImage(A.img, f.x, f.y, f.w, f.h, Math.round(X - ax), Math.round(Y - ay), f.w, f.h);
    return true;
  };

  // 9칸 늘이기(slice9 = [왼, 위, 오른, 아래])
  A.nine = function (ctx, name, x, y, w, h) {
    const f = A.frames[name];
    if (!f) return;
    const [l, t, r, b] = f.slice9 || [4, 4, 4, 4];
    x = Math.round(x); y = Math.round(y); w = Math.round(w); h = Math.round(h);
    const sx = [f.x, f.x + l, f.x + f.w - r], sw = [l, f.w - l - r, r];
    const sy = [f.y, f.y + t, f.y + f.h - b], sh = [t, f.h - t - b, b];
    const dx = [x, x + l, x + w - r], dw = [l, w - l - r, r];
    const dy = [y, y + t, y + h - b], dh = [t, h - t - b, b];
    for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++)
      if (dw[i] > 0 && dh[j] > 0) ctx.drawImage(A.img, sx[i], sy[j], sw[i], sh[j], dx[i], dy[j], dw[i], dh[j]);
  };

  // 가로로 반복(진행 막대 채움)
  A.repeatX = function (ctx, name, x, y, w) {
    const f = A.frames[name];
    if (!f || w <= 0) return;
    ctx.drawImage(A.img, f.x, f.y, f.w, f.h, Math.round(x), Math.round(y), Math.round(w), f.h);
  };

  A.font = (px, bold) => `${bold ? "bold " : ""}${px}px ${px <= 8 ? "Galmuri7, " : ""}${FONT}`;
  A.textW = (ctx, s, px = 12, bold = false) => { ctx.font = A.font(px, bold); return Math.ceil(ctx.measureText(s).width); };
  A.text = function (ctx, s, x, y, color, px = 12, bold = false) {
    ctx.font = A.font(px, bold); ctx.fillStyle = color; ctx.textBaseline = "top";
    ctx.fillText(s, Math.round(x), Math.round(y));
  };

  // 칩(층 표시·정문·묶음 이름·배지)
  A.chip = function (ctx, s, cx, cy, bg, fg, px = 12) {
    const w = A.textW(ctx, s, px, true) + 10, h = px + 5;
    const x = Math.round(cx - w / 2), y = Math.round(cy - h / 2);
    ctx.fillStyle = "#1A1F2E"; ctx.fillRect(x, y, w, h);
    ctx.fillStyle = bg; ctx.fillRect(x + 1, y + 1, w - 2, h - 2);
    A.text(ctx, s, x + 5, y + 2, fg, px, true);
    return [x, y, x + w, y + h];
  };

  window.Atlas = A;
})();
