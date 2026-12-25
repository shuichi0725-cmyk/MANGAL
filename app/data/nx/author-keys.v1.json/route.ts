import { authorKeyExceptions } from "@/lib/authors";

/** 作者の名前 → 頁のアドレス(よみから作れない人だけ)。 ビルドの時に1度だけ作る静的なファイル。 使う所 = lib/authorKey.ts
 *  ★置き場は /data/nx/ = 全作品から作る表。 抜粋のビルド(機能蒸留)の物は本番へ出さない(scripts/_deploy-feature.py の excluded)。 */
export const dynamic = "force-static";
export function GET() {
  return Response.json(authorKeyExceptions());
}
