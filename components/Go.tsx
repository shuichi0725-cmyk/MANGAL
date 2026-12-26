import Link from "next/link";
import type { ComponentProps } from "react";

/** テスト環境か(本番ビルドでは定数 false) */
const PREVIEW = process.env.NEXT_PUBLIC_PREVIEW_FEATURES === "1";

/** サイト内のリンク。
 *  ★羅針盤だけ、テスト環境では頁を丸ごと読み直す <a> にする: テスト環境の羅針盤は索引の読み先を本番の全件(/prod-idx)に
 *   変えるが、索引の module キャッシュは全頁共有 = サイト内遷移で入るとテスト環境の抜粋を持ち込む。 本番は読み先が同じなので普通の <Link>。 */
export default function Go({ href, ...p }: { href: string } & Omit<ComponentProps<typeof Link>, "href">) {
  return PREVIEW && href.startsWith("/compass") ? <a href={href} {...p} /> : <Link href={href} {...p} />;
}
