import { useLayoutEffect, useState } from "react";
import { todayNo } from "@/lib/homeDays";

/** 見ている人の今日の番号(日本時間)。 配信するHTMLと、はじめの描画は、作った日 b */
export function useToday(b: number): number {
  const [no, setNo] = useState(b);
  useLayoutEffect(() => setNo(todayNo()), []);
  return no;
}
