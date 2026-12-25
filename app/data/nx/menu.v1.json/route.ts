import { menuData } from "@/lib/menuData";

/** メニューの数と表紙。 開いた時に読む(layout には載せない = 全ページに重さを足さない)。 使う所 = components/nx/MenuPanel.tsx */
export const dynamic = "force-static";
export function GET() {
  return Response.json(menuData());
}
