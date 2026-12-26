"use client";

import { useEffect, useRef, useState } from "react";
import type { ShelfItem } from "@/lib/myShelf";
import { type BackupMark, backupHeader, shelfCodeUrl } from "@/lib/shelfCode";

const md = (t: number) => {
  const d = new Date(t);
  return `${d.getMonth() + 1}/${d.getDate()}`;
};

/** 写す・共有する(押した物の名前を覚えて「コピーしました」と出す) */
export function useSend() {
  const [copied, setCopied] = useState<string | null>(null);
  const [canShare, setCanShare] = useState(false);
  useEffect(() => setCanShare(typeof navigator.share === "function"), []);
  const copy = async (text: string, tag: string, after?: () => void) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(tag);
      after?.();
    } catch {
      setCopied(null);
    }
  };
  const share = async (text: string, after?: () => void) => {
    try {
      await navigator.share({ title: "本棚", text });
      after?.();
    } catch {
      /* 取り消しは無視 */
    }
  };
  return { copied, canShare, copy, share };
}

/** 棚のバックアップ(文字列・.txt・URL)と、戻す。 文字列の形 = lib/shelfCode.ts */
export default function Backup({ items, code, mark, stale, onSaved, onText, error, onClose }: { items: ShelfItem[]; code: string | null; mark: BackupMark | null; stale: boolean; onSaved: () => void; /** 貼られた・選んだファイルの文字 */ onText: (text: string) => void; error: string | null; onClose?: () => void }) {
  const { copied, canShare, copy, share } = useSend();
  const [paste, setPaste] = useState("");
  const [bad, setBad] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const text = code ? `${backupHeader(items)}\n${code}` : "";
  const saveTxt = () => {
    const d = new Date();
    const url = URL.createObjectURL(new Blob([text + "\n"], { type: "text/plain;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `mangal-shelf-${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}.txt`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 2000);
    onSaved();
  };
  const readFile = async (f: File | undefined) => {
    if (!f) return;
    setBad(false);
    try {
      onText(await f.text());
    } catch {
      setBad(true);
    }
  };
  return (
    <section className="sh-bk" aria-label="棚のバックアップ">
      {onClose && (
        <button type="button" className="x" aria-label="閉じる" onClick={onClose}>
          ×
        </button>
      )}
      {code && (
        <>
          <h2>バックアップを取る</h2>
          <p>
            {stale && mark && <b>前回({md(mark.at)})のあと、棚が変わりました。</b>}
            下の文字を、メモ帳や自分あてのメール・LINE に残してください。棚が消えても、機種を変えても、これで元に戻ります。
          </p>
          <pre className="sh-code" aria-label="バックアップの文字列">
            <b>{backupHeader(items)}</b>
            {"\n"}
            {code}
          </pre>
          <div className="sh-bt">
            <button type="button" className="b w" onClick={() => copy(text, "text", onSaved)}>
              {copied === "text" ? "コピーしました" : "コピー"}
            </button>
            <button type="button" className="b g" onClick={saveTxt}>
              ファイルに保存
            </button>
            {canShare && (
              <button type="button" className="b g" onClick={() => share(text, onSaved)}>
                共有…
              </button>
            )}
            <button type="button" className="b g" onClick={() => copy(shelfCodeUrl(window.location.origin, code), "url", onSaved)}>
              {copied === "url" ? "コピーしました" : "URLでコピー"}
            </button>
          </div>
          <p>持っている巻数も入っています。人に送る時は「人にすすめる」を使ってください。</p>
        </>
      )}
      <h2>バックアップから戻す</h2>
      <textarea value={paste} onChange={(e) => setPaste(e.target.value)} placeholder="保存した文字か URL を、ここに貼る" aria-label="バックアップの文字列を貼る" rows={3} />
      <div className="sh-bt">
        <button type="button" className="b w" disabled={!paste.trim()} onClick={() => onText(paste)}>
          読む
        </button>
        <button type="button" className="b g" onClick={() => file.current?.click()}>
          ファイルを選ぶ
        </button>
        <input ref={file} type="file" accept=".txt,text/plain" hidden onChange={(e) => readFile(e.target.files?.[0])} />
      </div>
      {(error || bad) && (
        <p className="er" role="alert">
          {bad ? "ファイルを読めませんでした。" : error}
        </p>
      )}
      <p>読むと、まず「見るだけ」で並びます。今の棚に足すか、置き換えるかは、その後で選べます。</p>
    </section>
  );
}
