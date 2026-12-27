---
name: memory-index-authors-slug
description: 記憶の分野別索引 = 著者・ヨミ・slug・NDL。MEMORY.md の容量対策(2026-10-06)で全件をここに置く
metadata:
  type: reference
---

# 著者・ヨミ・slug・NDL

- [⏳著者誤混入](author_not_in_volumes_audit.md)
- [著者回収=監修者混入](author_recovery_supervisor_false_positive.md)
- [⏳解説者が著者欄(残226)](author_kaisetsu_contamination.md)
- [★NDL=1.2秒/req](ndl_access_rate_method.md)
- [種2 qid=作者QID](shu2_qid_is_author.md)
- [種3フリガナ2形式](shu3_kana_two_forms.md)
- [著者ロール忠実化の限界](author_roles_state.md)
- [フリガナNDL監査](furigana_ndl_audit.md)
- [NDL slug-fix手法](ndl_slug_fix_method.md)
- [NDL典拠で同名異人分離](ndl_authority_homonym_state.md)
- [⏳slug生成器](pending_slug_generator.md)
- [slug衝突調査の結論](collision_slug_investigation.md)
- [slug衝突=姓+年](slug_collision_year_rule.md)
- [slug-overrides平坦形は無効](slug_override_deadform_flat.md)
- [⏳著者50音索引](author_kana_index_and_mobile_filter.md)
- [ひらがな外来語でslug砕け](slug_hiragana_loanword_particle_break.md)
- [targeted反映の著者化け](targeted_reflect_author_credit_hole.md)
- [slugに同音二度](slug_duplicated_token_sareta_type.md)
- [原作表記で原作者補完](role_credit_original_author_fix.md)
- [カナ英語辞書のsilent死](katakana_dict_dead_entry_trap.md)
- [カナ辞書複合キーは無効](slug_katakana_compound_key_blindspot.md)
- [slug改名でseedが死ぬ](slug_rename_kills_slugkeyed_seed.md)
- [生成器の公開slug直引き罠](pubslug_src_stem_generator_trap.md)
- [新頁=src頁+key2slug](new_page_creation_srcpage_key2slug.md)
- [⏳著者欄が出版社名9頁](author_is_publisher_name_pages.md)
- [旧aliasと同名の新頁](redirect_key_collides_with_new_page.md)
- [数字ペンネームがint化](yaml_numeric_penname_int_type.md)
- [フルpromoteのslug改名](full_promote_resolves_public_slug.md)
- [作者が別人に化ける(典拠ID8桁切り)=promoteが本のクレジットで分け直す](ndla_8digit_author_merge.md)
- [⏳著者QIDが別人(3/40)](author_qid_wrong_person.md)
- [著者QID是正は確認不要](feedback_author_qid_fix_no_confirm.md)
- [AniList補完が同名別人を入れる(sora/三月ソラ)](anilist_author_fill_same_name_conflation.md)
- [⏳著者欄の全頁照合12/23=382頁+予約の読み168頁(12/26本番公開済)・残り=別人の疑い75/人間失格/混在615](author_credit_audit_2026_12_23.md)
- [解説・エッセイ・表紙デザインの人が作者欄に並ぶ型=12/26に72頁是正済み](commentator_listed_as_author.md)
- [★作者の頁のアドレスは台帳 author-keys.json で固定(よみを直しても動かない)](author_address_registry.md)
- [★題のよみの助詞はワ・オ・作者のよみは3つの資料のうち2つ(_kana_rules.py)](kana_rules_wa_o.md)
