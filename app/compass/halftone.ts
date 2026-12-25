import { pickTone, TONE_MS, toneOrder, toneQ, type ToneKey } from "./tones";

// ★背景 = 真ん中の本の書影を、点の大きさで描く網点。
//   書影の画素は読めない(別のサーバーの絵なので getImageData が使えない)= 重ね合わせだけで作る:
//   白黒にした絵 と 点の山(1マスごとの丸いぼかし)を半分ずつ混ぜ、明暗を急にして白か黒かに割る → 明るい所ほど点が太る。
//   仕上げに明るさの上限を掛け、色だけを書影からもらう = どの書影でも暗さがそろい、上の文字が読める。

/** 点の間隔(px) */
const STEP = 7;
/** 書影のどの高さを真ん中に見せるか(顔は上の方に在る) */
const TOP = 0.32;

/** 明るさの上限。 max = 真ん中 / min = 端 */
export type Level = { max: number; min: number };

const box = (w = 1, h = 1): HTMLCanvasElement => Object.assign(document.createElement("canvas"), { width: w, height: h });
const pen = (c: HTMLCanvasElement) => c.getContext("2d") as CanvasRenderingContext2D;

export class Halftone {
  private w = 0;
  private h = 0;
  private d = 1;
  private cx = 0;
  private cy = 0;
  private level: Level = { max: 0.3, min: 0.15 };
  /** 描く場所: a = 画面の細かさ(止まっている時)/ lo = 1px単位(動いている間 = 軽い) */
  private a = box();
  private lo = box();
  private dotA = box();
  private dotLo = box();
  private tint = box();
  private mask = box();
  private order: Float32Array | null = null;
  private img: HTMLImageElement | null = null;
  private old: HTMLImageElement | null = null;
  private url: string | null = null;
  private last: ToneKey | null = null;
  private raf = 0;
  private t0 = 0;

  constructor(private cv: HTMLCanvasElement) {}

  /** 大きさと、羅針盤の中心 */
  size(w: number, h: number, cx: number, cy: number, level: Level): void {
    if (w === this.w && h === this.h && cx === this.cx && cy === this.cy) return;
    const d = Math.min(2, window.devicePixelRatio || 1);
    Object.assign(this, { w, h, d, cx, cy, level, order: null });
    for (const c of [this.cv, this.a]) Object.assign(c, { width: Math.round(w * d), height: Math.round(h * d) });
    Object.assign(this.lo, { width: Math.round(w), height: Math.round(h) });
    for (const [c, k] of [[this.dotA, d], [this.dotLo, 1]] as const) {
      const s = Math.round(STEP * k);
      Object.assign(c, { width: s, height: s });
      const x = pen(c);
      const g = x.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s * 0.72);
      g.addColorStop(0, "#fff");
      g.addColorStop(1, "#000");
      x.fillStyle = g;
      x.fillRect(0, 0, s, s);
    }
    this.draw(this.raf ? this.p() : 1);
  }

  /** 真ん中の本が替わった。 calm = 動かさずに替える */
  show(url: string | null, calm: boolean): void {
    if (url === this.url && (this.img || !url)) return;
    this.url = url;
    if (!url) return this.swap(null, calm);
    const im = new Image();
    im.decoding = "async";
    im.onload = () => this.url === url && this.swap(im, calm);
    im.onerror = () => this.url === url && this.swap(null, calm);
    im.src = url;
  }

  destroy(): void {
    cancelAnimationFrame(this.raf);
    this.raf = 0;
    this.url = null;
  }

  private p = () => Math.min(1, (performance.now() - this.t0) / TONE_MS);

  private swap(im: HTMLImageElement | null, calm: boolean): void {
    cancelAnimationFrame(this.raf);
    this.raf = 0;
    this.old = calm ? null : this.img;
    this.img = im;
    if (calm || (!im && !this.old)) return this.draw(1);
    this.last = pickTone(this.last);
    this.order = null;
    this.t0 = performance.now();
    const tick = () => {
      const p = this.p();
      this.raf = p < 1 ? requestAnimationFrame(tick) : 0;
      if (p >= 1) this.old = null;
      this.draw(p);
    };
    tick();
  }

  /** 点ごとの「出ていない分」を小さな絵(1マス = 1px)にする。 旧い絵には逆に使う */
  private cover(p: number, out: boolean): HTMLCanvasElement {
    const c = Math.ceil(this.w / STEP);
    const r = Math.ceil(this.h / STEP);
    if (this.mask.width !== c || this.mask.height !== r) Object.assign(this.mask, { width: c, height: r });
    this.order ??= toneOrder(this.last ?? "inner", c, r, this.cx / STEP, this.cy / STEP);
    const x = pen(this.mask);
    const im = x.createImageData(c, r);
    for (let k = 0; k < c * r; k++) {
      const q = toneQ(p, this.order[k]);
      im.data[k * 4 + 3] = 255 * (out ? q : 1 - q);
    }
    x.putImageData(im, 0, 0);
    return this.mask;
  }

  private fit(x: CanvasRenderingContext2D, im: HTMLImageElement, W: number, H: number): void {
    const s = Math.max(W / im.naturalWidth, H / im.naturalHeight);
    const w = im.naturalWidth * s;
    const h = im.naturalHeight * s;
    x.drawImage(im, (W - w) / 2, (H - h) * TOP, w, h);
  }

  /** 1冊ぶんの網点。 p = 入れ替わりの進み(1 = 止まっている)/ out = 消えていく側 */
  private layer(im: HTMLImageElement, p: number, out: boolean): HTMLCanvasElement {
    const still = p >= 1;
    const cv = still ? this.a : this.lo;
    const d = still ? this.d : 1;
    const { width: W, height: H } = cv;
    const x = pen(cv);
    const put = (op: GlobalCompositeOperation, draw: () => void) => {
      x.globalCompositeOperation = op;
      draw();
    };
    const fill = (style: string | CanvasGradient | CanvasPattern) => {
      x.fillStyle = style;
      x.fillRect(0, 0, W, H);
    };
    x.imageSmoothingQuality = "high";
    put("source-over", () => {
      fill("#fff");
      this.fit(x, im, W, H);
    });
    put("saturation", () => fill("#888"));
    put("source-over", () => {
      x.globalAlpha = 0.5;
      fill(x.createPattern(still ? this.dotA : this.dotLo, "repeat") as CanvasPattern);
      x.globalAlpha = 1;
      if (!still) x.drawImage(this.cover(p, out), 0, 0, W, H);
    });
    // 自分自身を重ねる = 1回で明暗の傾きが2倍
    put("hard-light", () => {
      for (let i = 0; i < 4; i++) x.drawImage(cv, 0, 0);
    });
    put("multiply", () => {
      const g = x.createRadialGradient(this.cx * d, this.cy * d, 0, this.cx * d, this.cy * d, Math.hypot(W, H) * 0.6);
      const gray = (v: number) => `rgb(${[0, 0, 0].fill(Math.round(v * 255)).join()})`;
      g.addColorStop(0, gray(this.level.max));
      g.addColorStop(1, gray(this.level.min));
      fill(g);
    });
    // 小さく描いて大きく伸ばす = 画素を読まずにぼかす
    const t = this.tint;
    Object.assign(t, { width: 28, height: Math.max(16, Math.round((28 * H) / W)) });
    const y = pen(t);
    y.imageSmoothingQuality = "high";
    y.fillStyle = "#fff";
    y.fillRect(0, 0, t.width, t.height);
    this.fit(y, im, t.width, t.height);
    put("color", () => x.drawImage(t, 0, 0, W, H));
    x.globalCompositeOperation = "source-over";
    return cv;
  }

  private draw(p: number): void {
    if (!this.w) return;
    const x = pen(this.cv);
    const { width: W, height: H } = this.cv;
    x.globalCompositeOperation = "source-over";
    x.fillStyle = "#0b0b0b";
    x.fillRect(0, 0, W, H);
    x.imageSmoothingQuality = "high";
    x.globalCompositeOperation = "lighten";
    if (this.old && p < 1) x.drawImage(this.layer(this.old, p, true), 0, 0, W, H);
    if (this.img) x.drawImage(this.layer(this.img, p, false), 0, 0, W, H);
  }
}
