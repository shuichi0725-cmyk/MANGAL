import { Crumb } from "@/components/nx/CornerParts";
import ContactForm from "./ContactForm";

/** お問い合わせフォーム(2026-07-03)。 送信先メールアドレスはソースに含めない
 *  (= Worker /api/contact が受信箱へ中継。 スクレイピング耐性)。 */
export const metadata = {
  alternates: { canonical: "/contact" },
  title: "お問い合わせ",
  // ★description が既定のままだった(2026-09-15 番人 _check-ssr-content.py が検出)。
  description:
    "MANGAL への掲載内容の誤りのご指摘・削除依頼・その他のお問い合わせはこちらから。" +
    "書誌データの訂正は、作品名と巻数を添えていただけると確認が早くなります。",
};

export default function ContactPage() {
  return (
    <div className="nx">
      <header className="ph"><h1>お問い合わせ</h1></header>
      <div className="c-rd">
        <p>情報の誤り・削除依頼・ご意見などはこちらから。返信をご希望の場合はメールアドレスをご記入ください(任意)。</p>
        <p className="note">※お寄せいただいた内容はすべて確認していますが、個人運営のため、すべてのお問い合わせに返信できるとは限りません。あらかじめご了承ください。</p>
        <ContactForm />
      </div>
      <Crumb>お問い合わせ</Crumb>
    </div>
  );
}
