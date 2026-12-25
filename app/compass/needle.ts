/** 赤い針 = ばねで動く。 毎コマの角度は要素へ直接書く(React を通さない)。 角度は度・真上が0・時計回り */
export class Needle {
  calm = false;
  private a = -30;
  private v = 0;
  private goal = -30;
  /** ばねの強さ / 止まりやすさ */
  private k = 95;
  private c = 7.5;
  private raf = 0;
  private last = 0;

  constructor(private el: () => SVGGElement | null) {}

  /** 近い向きに回って deg を指す。 turns = 余分に回る回数 */
  to(deg: number, { turns = 0, k = 95, c = 7.5 } = {}): void {
    this.goal = this.a + ((((deg - this.a) % 360) + 540) % 360) - 180 + turns * 360;
    this.k = k;
    this.c = c;
    if (this.calm) {
      this.a = this.goal;
      this.v = 0;
      this.paint();
    } else this.run();
  }

  /** 止まっている時に、少しふるえる(止まった絵に見えないように) */
  shiver(): void {
    if (this.calm || this.raf) return;
    this.v = Math.random() < 0.5 ? -38 : 38;
    this.k = 34;
    this.c = 3;
    this.run();
  }

  /** 速く回っている(この間、束はマウスに反応しない) */
  get spinning(): boolean {
    return this.raf !== 0 && Math.abs(this.v) > 500;
  }

  stop(): void {
    cancelAnimationFrame(this.raf);
    this.raf = 0;
  }

  paint(): void {
    const el = this.el();
    if (el) el.style.transform = `rotate(${this.a.toFixed(2)}deg)`;
  }

  private run(): void {
    if (this.raf) return;
    this.last = performance.now();
    this.raf = requestAnimationFrame(this.tick);
  }

  private tick = (t: number): void => {
    let dt = Math.min(0.05, Math.max(0, (t - this.last) / 1000));
    this.last = t;
    while (dt > 0) {
      const h = Math.min(dt, 0.008);
      this.v += (this.k * (this.goal - this.a) - this.c * this.v) * h;
      this.a += this.v * h;
      dt -= h;
    }
    const rest = Math.abs(this.v) < 0.6 && Math.abs(this.a - this.goal) < 0.15;
    if (rest) this.a = this.goal;
    this.paint();
    this.raf = rest ? 0 : requestAnimationFrame(this.tick);
  };
}
