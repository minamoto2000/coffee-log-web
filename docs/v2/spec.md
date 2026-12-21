# Your Drip v2 次期設計案（段階レビュー・実装進行用ドラフト）

**文書の位置づけと前提**
本仕様書は、現行v1の実使用で見えた日常記録上の課題をもとに本人が起案した改善要件（プロダクト目的・利用フロー・作らないもの）から、AIが詳細テーブル・API案を起こした次期設計ドラフトである。詳細スキーマ・API境界については実装単位ごとに本人が設計レビュー・検証を行いながら段階的に実装を進める運用としており、全面切替前の現行稼働版は直下の `README.md` に記載されたv1である。

---

## 1. 設計のエグゼクティブサマリー

* **再設計の核心**：
  現行v1の「事前のA/B実験設計を強制し、少数試行に統計表と多数の警告を並べる構造」を廃止し、**「日常の1杯を30〜45秒で軽やかに記録（前回計画の1タップ継承と変更変数の自動検出）し、抽出チャート上の現在地と物理法則に基づく『次の一手コンパス』から次の調整を自分で判断できる構造」**へと転換する。
* **提供価値の一貫性**：
  毎日の「目の前の豆（100〜200g）をおいしく調整・再現する（短期便益）」行為が、そのまま裏側で「焙煎度別の高評価TDS×EY分布」「豆タイプ別のベースレシピ」「実践と反証で磨かれるマイ・セオリー（仮説カード）」という**アマチュア愛好家自身の抽出理論（長期資産）**として蓄積される単一ループを構築する。
* **技術・データ移行方針**：
  現行の **Python 3.12+ / FastAPI / Pydantic v2 / SQLite（標準 `sqlite3`・`BEGIN IMMEDIATE`）/ Jinja2 / Vanilla JS / pytest / Playwright** スタックとレイヤー責務（測定値と派生値の分離、器具スナップショット保護、PATCHマージ検証）を完全継承する。現行v1のDBファイルは読み取り専用アーカイブとして別名保全し、**v2はクリーンな新規DBで開始**することで移行負債をゼロにする（誤って旧DBを指定した際の上書き防止ガードを実装）。

---

## 2. プロダクト方針と段階レビュー対象の要約

### 2.1 確定方針と「作らないもの（Non-Goals）」

| 区分 | 内容 | ステータス |
|---|---|---|
| **コア価値とUX** | 1. 本質的価値を「アマチュア愛好家の抽出理論（好みの地図・基本フォーム・修正の引き出し）の構築補助」とし、日常の短期レシピ合わせ（Dial-in）と両立させる。<br>2. 事前「A/B実験」枠を廃止し、「豆バッグ × 親抽出からの派生系譜（`parent_brew_id`）」を基本単位とする。<br>3. 抽出チャート上の位置関係と物理・物質収支に基づく「2×2次の一手コンパス（`[!]` で科学的根拠を展開）」により、自動推薦なしでユーザー自身の判断を支援する。<br>4. 目標レシピ前提の「片手操作マルチタイマー」および「マイ・セオリー（仮説・反証管理）」は、コア記録と疎結合なStage 3拡張モジュールとして段階導入する。 | **本人要件起案（詳細設計は段階レビュー対象）** |
| **データ純度と既存資産活用** | 1. 実測値欄（粉量・総湯量・飲料重量・抽出時間・TDS）の初期値はすべて空欄（`NULL`）とし、実測粉量のみ横に `[計画値を入力]` の1タップ補助ボタンを置く。計画粉量によるEY代替計算は行わない。<br>2. 測定値のみをDBに保存し、派生値（EY・累計湯量・粉湯比・焙煎後日数）はDB保存せず毎回 `app/domain/` の純粋関数で算出する。<br>3. 計画工程は現行 `app/domain/protocol.py`（増分湯量保存＋累計自動算出、注湯・攪拌・その他対応）を継承し、普段のクイック記録ではアコーディオン内に折りたたむ。<br>4. 器具管理は現行のフラットな `equipment_sets`＋抽出ログ側へのスナップショット保存を維持し、`dispersion_label`（分散器具）と `water_label`（水メモ）を追加する。 | **本人要件起案（詳細設計は段階レビュー対象）** |
| **明確に実装しない事項（Won't）** | ・AI／機械学習／断定的ルールベースによる最適レシピ推薦・味の自動予測・自動原因診断<br>・日常フローへのカッピング強制、および専用器具を前提とした「浸漬リファレンス目的ボタン」<br>・器具の注湯信頼度（1〜4）による重み付けスコア算出<br>・事前A/B実験の強制・交互進行案内、TDS最大10回測定UI・測定誤差分離、p値等の有意差検定<br>・React/Vue等のSPA化、外部JSライブラリ（CDN依存）、PostgreSQL化、認証・クラウド化 | **対象外方針** |

### 2.2 独立設計監査（全52件）からの主要修正反映点

1. **旧データ変換負債の解消と上書き防止**：v2は新規DB開始とし、起動時にv1テーブル（`experiments` 等）や旧スキーマ残存を検知した場合はDBを変更せず安全停止するガードを導入（監査C-01〜C-06, H-10解消）。
2. **抽出方式別のEY分離**：飲料重量法EY（粉保持液を無視）は浸漬式では過小評価となるため、抽出チャートおよび同一計画EY観測範囲の集計対象は**透過式（`percolation`）のみ**に限定する（監査H-11解消）。
3. **チャート表現と尺度**：同一焙煎度フィルタ下で高評価点（`●` 8点以上）と7点以下（`×`）を同時プロットし、高評価5杯以上で単一方式（最小〜最大の破線枠）による「過去の高評価の観測範囲」を表示する。官能評価は順序尺度として扱い、スコアの減算（`+2`）ではなく `6 → 8` 表記とする（監査H-12, H-13, H-17解消）。
4. **計画工程とタイマー実測のテーブル分離**：計画工程（`brew_plan_steps`：注湯・攪拌・その他）とStage 3のタイマー実測注湯（`brew_actual_pours`：予定外投数・フリー計測許容）を分離し、DBの厳格な `CHECK` 制約を維持する（監査C-05, H-05, H-19解消）。
5. **安全なバックアップとAPI統一**：バックアップは `sqlite3.Connection.backup()` ＋ `integrity_check` / `foreign_key_check` を使用。通信は現行コード通り「GET＝Jinja2 SSR、書き込み＝Fetch JSON（部分更新は `PATCH` マージ検証）、エラー＝`{"detail": ...}`」に完全統一し、`client_request_id`（UNIQUE）で二重送信を防止する（監査C-09, C-10, H-07, H-22, H-23解消）。

---

## 3. プロダクト要件定義書（PRD）

* **プロダクトの目的**：
  自宅ハンドドリップ愛好家が、感覚や運任せではなく「1変数ずつの変更と客観的測定・味覚記録」を通じて、自分の器具環境で思い通りに味を調整・再現できるようになること。
* **プロダクトの存在意義**：
  単なる「抽出日記」では判断軸が育たず、「自動推薦」ではブラックボックスな一般論に振り回されて自分の技術にならない。Your Dripは**「ユーザー自身の頭と舌の中に、物理的根拠と実体験に裏打ちされた抽出の判断軸（マイ・セオリー）を育てる」**ために存在する。
* **解決する課題**：
  1. 1袋100〜200gの豆であれこれ同時に条件を変えて迷走し、おいしくなる前に豆を飲み切ってしまう課題。
  2. 味が変わった原因が「レシピ変更」か「手技のブレ（時間・湯量ズレ）」か「濃度（TDS）と収率（EY）のどちらのズレ」か判断できない課題。
  3. 過去の成功レシピや失敗から得た教訓が散逸し、新しい豆を買うたびにゼロから試行錯誤を繰り返す課題。
* **一文での説明**：
  **Your Dripは、日々の抽出の「1変数差分」と「TDS/収率・味の変化」を軽やかに記録・可視化し、アマチュア愛好家が自分だけの抽出理論を育てるためのハンドドリップ検証ログアプリです。**
* **約束できる成果 / 約束できない成果**：
  * **約束できる**：前回から何を変えて数値と味がどう動いたかを正確に振り返れること／焙煎度別の高評価TDS×EY観測範囲とベース・ベストレシピをいつでも呼び出して再現できること／物質収支と移動現象に基づく変数の作用方向を見ながら次の一手を自分で選べること。
  * **約束できない**：アプリが自動的に「正解レシピ」や「原因の断定診断」を与えること／少数試行から統計的有意差や普遍的因果関係を証明すること。

---

## 4. ターゲットユーザー・JTBD・ユースケース

### 4.1 ターゲットユーザー定義

| 項目 | メインターゲット | サブターゲット | ターゲット外 |
|---|---|---|---|
| **人物像** | 屈折計（TDS計）を所有し、味覚と数値を結びつけて抽出を上達させたい自宅ハンドドリップ愛好家 | 屈折計は未所有だが、0.01〜0.1gスケールと温度計を使い1変数ずつレシピを詰めたい探求志向の中級者 | 淹れ方ガイドのみを求める初心者、写真日記目的のライト層、複数人共有の店舗バリスタ、学術統計検定を行う研究者 |
| **所有器具** | 透過ドリッパー（浸漬器具は未所有でも可）、粒度調整可能なミル、スケール、温度調整ケトル、屈折計、分散器具（任意） | 上記のうち屈折計のみ未所有 | スケールまたはミルを所有していない |
| **利用環境** | 抽出直後はキッチンのスマホまたは自宅PC、振り返りはスマホまたはPC（単一ユーザー・ローカル／家庭内LAN実行） | 同左 | 外部公開マルチテナント環境 |
| **離脱要因** | 毎回の入力項目が多すぎる／記録しても次にどの変数を動かせばよいか分からない | TDS未入力だと画面が空欄ばかりになり使えないと感じる | ― |

### 4.2 JTBD（達成したい仕事）

1. **JTBD-1（短期レシピ合わせ）**：新しく開封した100〜200gの豆で失敗杯を最小限にするため、自分の基準レシピから1変数ずつ的確に微調整して早期に納得の味へ到達・固定したい（豆内での前回差分・ベストレシピ固定で達成）。
2. **JTBD-2（手技ブレと条件効果の分離）**：同じ（または1つ変えた）レシピで味が違った際、原因を誤認しないよう計画値と実測値（抽出時間・飲料重量・湯量）のズレを確認したい（計画・実測の厳密分離と同一計画の観測範囲表示で達成）。
3. **JTBD-3（長期の抽出理論構築）**：袋をまたいで蓄積された高評価分布や成功・反証体験を整理し、自分の器具環境における再現可能な判断軸（マイ・セオリー）へ昇華させたい（焙煎度別チャート・ベースレシピ帳・仮説カードで達成）。

### 4.3 対応ユースケース一覧
1. **初回利用**：事前マスタ登録画面の往復なしで、必要なら豆・器具をインライン追加して最初の1杯を記録する。
2. **新豆の開封**：豆情報（焙煎日・焙煎度・精製法・購入時の味メモ）を登録し、ベースレシピ（Stage 2）または手入力で1杯目を開始する。
3. **日常のクイック記録**：同豆の直近有効ログを1タップで引き継ぎ、実測値と総合評価・渋みだけを30〜45秒で記録する。
4. **ベストレシピの再現**：豆に固定したベストレシピ（Stage 2）または過去の高評価ログから計画条件を呼び出して淹れる。
5. **条件変更と改善**：直前の抽出を親（`parent_brew_id`）として1変数だけ変更し、変更意図と前後変化を確認する。
6. **結果比較と次の一手判断**：保存直後の結果画面で前後差分・抽出チャート・2×2次の一手コンパスを見て次の方針を決める。また豆詳細から任意の2杯を選んで比較する。
7. **測定器なしでの記録**：TDS未入力（`NULL`）でもエラーなく保存でき、条件・抽出時間・飲料重量・官能評価の差分比較と味覚ベースの次の一手コンパスがそのまま機能する。
8. **事後入力と記録訂正・除外**：過去日時（`brewed_at`）を指定した事後登録（その日時より前のログを親候補に自動選択）、`PATCH` による測定値・評価の訂正（派生値は即時再算出）、失敗杯の「集計除外（`is_excluded`）」切替に対応する。

---

## 5. 機能要件一覧

| 要件ID | 機能名 | 優先度 / Stage | 入力 / 処理 / 出力・受入基準 |
|---|---|---|---|
| **FR-01** | **コーヒー豆バッグ管理** | **Must** / Stage 1 | **入**：豆名(必須)、ロースター、産地、精製法、焙煎度、焙煎日、購入量(g)、味印象メモ<br>**処**：CRUD、飲み切りアーカイブ切替（`is_archived`）、抽出ログ存在時の物理削除拒否（409）<br>**出**：使用中／アーカイブ済みの豆一覧、焙煎後経過日数（`Asia/Tokyo` 基準の派生値） |
| **FR-02** | **器具セット管理（スナップショット保護）** | **Must** / Stage 1 | **入**：セット名、ドリッパー、フィルター、ミル、挽き目単位（`click/step/number/other`）、分散器具（任意）、水メモ（任意）、備考<br>**処**：現行 `equipment_sets` 拡張。抽出保存時に全ラベルを `brew_logs` へスナップショット複写。論理非表示（`is_active = 0`）対応<br>**出**：有効な器具セット選択肢、過去ログの不変な器具環境表示 |
| **FR-03** | **抽出クイック記録＆詳細工程＆親子差分検出** | **Must** / Stage 1 | **入**：豆ID、親抽出ID（任意・同一豆かつ `親.brewed_at < 子.brewed_at`）、器具セットID（任意）、変更意図メモ、抽出方式（`percolation/immersion/hybrid`）、全体計画（粉量・挽き目数値・代表湯温・総湯量・目標時間）、任意の計画工程配列（`pour/agitate/other`）、実測値（実測粉量［1タップ計画値入力補助あり］・実測総湯量・飲料重量・抽出時間・計画逸脱フラグ＆メモ）、TDS(%)、試料温度、`client_request_id`<br>**処**：未計測欄はすべて `NULL` 保存。詳細工程あり時は `planned_total_water_g = sum(pour.water_g)` を強制。親抽出との `NormalizedPlan` 差分および変更変数種類数を算出<br>**出**：変更変数ハイライト、2変数以上変更時の注意表示、保存後の結果画面遷移 |
| **FR-04** | **官能評価記録（順序尺度・渋み対応）** | **Must** / Stage 1 | **入**：総合点(1〜10)、属性強度(0〜5：**渋み `astringency`**・酸味・甘味・苦味・ボディ・香り)、盲検フラグ（評価あり時0/1、未評価時`NULL`）、味・温度変化メモ<br>**処**：全項目任意。強度 `0`（全く感じない）と `NULL`（未評価）を厳密に区別。順序尺度として減算せず `Before → After` で表現<br>**出**：官能プロファイルと前後変化表示 |
| **FR-05** | **結果フィードバック・抽出チャート・次の一手コンパス** | **Must** / Stage 1 | **入**：対象抽出ログ、親抽出ログ、透過式の有効過去ログ群<br>**処**：サーバー側でエスケープ済みインラインSVG散布図を生成（同一焙煎度フィルタ既定、`●` 8点以上 / `×` 7点以下、親`○`→今回`★`の矢印、軸範囲の自動拡張、高評価かつ計画遵守ログ5杯以上で最小〜最大の破線枠「過去の高評価の観測範囲」描画）。直下に2×2次の一手コンパス＋`[!]`物理根拠ポップオーバーを表示<br>**出**：結果画面（TDS欠損・浸漬時はチャートを非表示にし差分サマリーとコンパスのみ表示） |
| **FR-06** | **安全なSQLiteバックアップ＆旧DB保護** | **Must** / Stage 1 | **入**：バックアップ実行要求、または起動時DB検査<br>**処**：起動時にv1テーブル残存を検知した場合は変更せず安全停止。`sqlite3.Connection.backup()` による整合コピー作成後、コピー先に `PRAGMA integrity_check` と `PRAGMA foreign_key_check` を実行<br>**出**：タイムスタンプ＆連番付き `.db` バックアップファイルと検査結果 |
| **FR-07** | **ベースレシピ＆豆ベストレシピ管理** | **Must** / Stage 2 | **入**：レシピ名、役割（`base` / `bean_best`）、対象豆ID（`bean_best` 時必須・有効1件の部分UNIQUE）、対象焙煎度、計画条件・工程一式<br>**処**：抽出ログからの1タップ昇格、新規抽出フォームへのスナップショット値展開（後からレシピ編集しても過去ログは不変）<br>**出**：レシピ帳一覧、豆詳細の固定ベストレシピ表示 |
| **FR-08** | **同一計画での観測範囲集計（黒子統計）** | **Should** / Stage 2 | **入**：同一 `NormalizedPlan` かつ `is_excluded = 0 AND has_plan_deviation = 0` の抽出群<br>**処**：ログ総数ではなく**指標ごとの有効非NULL件数**（`n_time`, `n_yield`, `n_ey`［透過のみ］, `n_overall`）が **3件以上** の指標のみ最小〜最大・中央値（比率尺度は平均も参考併記）を算出<br>**出**：豆詳細・レシピ詳細での観測範囲表示（2件以下は非表示） |
| **FR-09** | **完全JSONバックアップ／2パス復元＆計画付きCSV出力** | **Must** / Stage 2 | **入**：エクスポート要求（JSON / CSV）、復元用JSONファイル<br>**処**：JSONは `schema_version` 付き全テーブル出力。復元は空の新規一時DBに対し自己・相互参照FKを2パスで投入し整合検証後にDB切替。CSVはBOM付きUTF-8・CRLFで豆・計画・工程要約・実測・派生EY・官能を1行1抽出で出力<br>**出**：ダウンロードファイル、往復整合性100%のリストア |
| **FR-10** | **マイ・セオリー（仮説カード・支持/反証管理）** | **Should** / Stage 3 | **入**：仮説タイトル、適用範囲（スコープ）、対象焙煎度、ステータス（検証中/定着/棄却）、支持/反証ログペアと観察メモ<br>**処**：比較結果からのピン留め作成、別豆での支持・反証エビデンス追加と適用範囲の限定更新、同一豆・同一器具での単一変数変更ペア検索<br>**出**：マイ・セオリー一覧とエビデンス履歴 |
| **FR-11** | **片手操作マルチタイマー計測** | **Should** / Stage 3 | **入**：計画工程の累計湯量目標（またはフリー計測）、画面下部大型ボタンタップ、`±1g/5g` 調整（または湯量未計測クリア）、長押しUndo<br>**処**：4状態マシン、デバウンス、タイムスタンプ差分計測、`localStorage` 自動退避（**サーバー保存成功後にのみクリア**）、前後累計と正の時間差がある投のみ流速(g/s)算出<br>**出**：リアルタイム計測ガイド、`brew_actual_pours` と総抽出時間のフォーム反映 |

---

## 6. 非機能要件一覧

| 観点 | ローカル／家庭内LAN個人利用（本設計の適用範囲） | 将来外部公開する場合に追加検討する要件（現時点対象外） |
|---|---|---|
| **性能** | ローカル環境での通常画面応答・保存は目標 **200ms以内**（数千件蓄積時のSVG生成含む目標500ms以内）。タイマー表示更新は `Date.now()` 基準でドリフトを防ぐ。 | 同時多数接続向けの非同期DBプール・CDN。 |
| **データ整合性** | 接続ごとに `PRAGMA foreign_keys = ON`。書き込みおよび「確認して更新」はすべて `BEGIN IMMEDIATE` トランザクション内で実行。Pydantic `Decimal` 検証とSQLite `CHECK / UNIQUE / NOT NULL` の二重防衛。 | 分散DBレプリケーション。 |
| **オフライン動作・中断耐性** | 外部CDNへのJS/CSS依存を一切持たず、ローカルネットワーク完結で全機能動作。タイマー下書きはサーバー保存成功まで `localStorage` に保持（ストレージ利用不能環境ではメモリ保持へフォールバック）。 | クラウド死活監視・自動フェイルオーバー。 |
| **モバイル操作性・LAN接続** | スマホ縦画面（幅 `360px〜`）ファーストのレスポンシブ設計。タップ領域は最低 `44×44px` 以上。既定起動は `127.0.0.1`、キッチン等でスマホからPCへLAN接続する際は明示的なLANバインドで利用し、HTTP接続時は `Screen Wake Lock API` 非対応でもエラーなく通常計測できること。 | HTTPS証明書配布・ネイティブアプリ化。 |
| **セキュリティ・プライバシー** | パラメータ化SQLの徹底（許可リスト外の動的列名禁止）、Jinja2（SVG出力含む）の自動エスケープ、更新系JSON APIに対する `Content-Type: application/json` 強制および `Origin` / `Host` ヘッダ検証（LAN起動時のCSRF緩和）。外部通信・テレメトリ送信ゼロ。 | OAuth/Passkey認証、マルチテナント分離、レート制限。 |
| **アクセシビリティ** | チャート上のマーカー識別（`●` 高評価 / `×` 7点以下 / `○` 前回 / `★` 今回）やタイマー状態を色だけに依存させず形状・ラベルで二重表現。`[!]` ポップオーバーは `<button>` と `aria-expanded` を備えキーボード／タップ双方で開閉可能とする。 | 多言語国際化（i18n）。 |
| **保守性・運用費** | 運用コスト **0円**。現行の `ruff` / `bandit` / `pip-audit` / `pytest` / `Playwright` CIパイプラインをすべてグリーンで維持する。 | 有料ホスティング運用。 |

---

## 7. 画面一覧・画面遷移・UX設計

### 7.1 画面一覧（全7画面：Stage 1は5画面、Stage 2/3で順次有効化）

| 画面ID | 画面名 | URLパス | 導入時期 | 目的・データ未存在時（Empty State）の挙動 |
|---|---|---|---|---|
| **SCR-01** | **ホーム** | `GET /` | Stage 1 | **目的**：1タップで「前回の続きから記録」を開始し、開封中の豆と直近ログを確認する。<br>**Empty**：「最初の1杯を記録しましょう（事前準備は不要です）」と記録画面への直通ボタンを表示。 |
| **SCR-02** | **抽出記録・編集画面** | `GET /pages/brews/new`<br>`GET /pages/brews/{id}/edit` | Stage 1 | **目的**：前回計画（またはレシピ）を引き継ぎ、変更点と実測値・評価を最短30〜45秒で入力・訂正する。<br>**Empty**：豆・器具セット未登録時はその場のインラインモーダル／展開欄で即作成可能。 |
| **SCR-03** | **抽出結果・詳細画面** | `GET /pages/brews/{id}` | Stage 1 | **目的**：前後差分サマリー、焙煎度別SVG抽出チャート、2×2次の一手コンパス`[!]`を提示し、次回への判断やベスト固定を行う。<br>**Empty**：1杯目（親なし）は単体記録サマリーを表示。TDS未計測または非透過式はチャート枠を畳み時間・味覚サマリーとコンパスを表示。 |
| **SCR-04** | **豆バッグ一覧・詳細画面** | `GET /pages/beans`<br>`GET /pages/beans/{id}` | Stage 1 | **目的**：豆の登録・飲み切りアーカイブ管理、袋内の抽出履歴系譜・任意2杯比較・同一計画観測範囲（Stage 2）を確認する。<br>**Empty**：ログ0件の豆では「この豆で最初の1杯を記録する」ボタンを表示。 |
| **SCR-05** | **器具・データ管理画面** | `GET /pages/equipment-sets`<br>`GET /pages/settings` | Stage 1<br>*(既存拡張)* | **目的**：器具セットの登録・編集・非表示と、SQLite安全バックアップ（Stage 1）、JSON復元・CSV出力（Stage 2）を行う。 |
| **SCR-06** | **レシピ帳＆マイ・セオリー画面** | `GET /pages/recipes`<br>`GET /pages/theories` | Stage 2 / 3 | **目的**：Stage 2でベース／豆ベストレシピ管理と全体抽出チャート、Stage 3で仮説カード（支持・反証・適用範囲）を管理する。 |
| **SCR-07** | **マルチタイマー計測ビュー** | `GET /pages/timer` *(またはSCR-02内フルスクリーンビュー)* | Stage 3 | **目的**：片手ブラインド操作で各投の時刻・実測累計湯量を計測し `SCR-02` へ引き渡す（計画工程なし時はフリー計測として動作）。 |

```mermaid
stateDiagram-v2
    [*] --> SCR01_Home: アプリ起動
    SCR01_Home --> SCR02_BrewForm: 「前回の続きから記録 / 新規記録」
    SCR01_Home --> SCR04_Beans: 開封中の豆を選択 / 豆追加
    SCR01_Home --> SCR06_RecipesTheories: ナビ「レシピ・チャート / セオリー」(Stage 2/3)
    SCR01_Home --> SCR05_EquipmentSettings: ナビ「器具・バックアップ」

    SCR04_Beans --> SCR02_BrewForm: 「この豆で淹れる（前回/ベスト継承）」
    SCR04_Beans --> SCR03_BrewResult: 過去ログ詳細 / 任意2杯比較

    SCR02_BrewForm --> SCR07_MultiTimer: 「タイマー起動」（Stage 3・任意）
    SCR07_MultiTimer --> SCR02_BrewForm: 抽出完了（実測時間・注湯配列をフォームへ反映）
    SCR02_BrewForm --> SCR03_BrewResult: JSON POST/PATCH成功（退避データクリア）

    SCR03_BrewResult --> SCR02_BrewForm: 「この記録をベースに次を淹れる」/「編集」
    SCR03_BrewResult --> SCR06_RecipesTheories: 「★ベストに固定」(Stage 2) / 「💡仮説カード化」(Stage 3)
```

### 7.2 主要画面ワイヤーフレーム

#### 【SCR-02】抽出記録画面（30秒クイック入力優先・詳細初期折りたたみ）
```text
+------------------------------------------------------------------+
| [← ホーム]                抽出を記録する                         |
+------------------------------------------------------------------+
| 豆バッグ: [ Ethiopia Guji (浅煎り・焙煎8日目) ▼ ]    [＋新規豆]  |
| 親(基準): [ #14 前回 (昨日 08:15 | 15g/225g 挽き目22) ▼ ]        |
| 器具    : [ Home V60 (V60 / Paper / Comandante / Melodrip) ▼ ]   |
+------------------------------------------------------------------+
| ▼ 計画条件 (親から自動継承・変更箇所は自動ハイライト)            |
|  方式:[透過式▼]  粉量:[15.00]g   挽き目:[20.00] (単位: click)    |
|                  湯温:[91.0 ]℃  総湯量:[225.0]g (比率 1:15.0)   |
|  ⚡前回からの変更(1変数): [挽き目: 22.00 → 20.00]                |
|  変更の意図(任意): [ 収率を上げて甘みを出す                    ] |
|  [▶ 詳細な計画工程(注湯分割・低温蒸らし・攪拌)を開く] (普段は閉) |
+------------------------------------------------------------------+
| ▼ 実測値・測定値 (※測っていない項目は空欄のまま保存できます)     |
|  抽出日時: [ 2026-11-06 08:20 ]                                  |
|  実測粉量: [       ] g  [⬅ 計画値(15.00g)を入力] (1タップ補助)   |
|  飲料重量: [       ] g  (抽出後ドリッパーを外した液量)           |
|  抽出時間: [   ] 秒     TDS: [      ] %                          |
|  [□ 計画から外れた(湯こぼし等)]   [▶ 実測総湯量・試料温度を開く] |
+------------------------------------------------------------------+
| ▼ 官能評価 (任意・感じた強さを 0[無]〜5[強] で選択)              |
|  総合点(好み 1〜10): [ — ▼ ]     渋み(強さ 0〜5): [ — ▼ ]        |
|  評価メモ: [ 冷めると白桃のような甘みが出る                    ] |
|  [▶ 酸味・甘味・苦味・ボディ・香り・盲検チェックを開く]          |
+------------------------------------------------------------------+
|                   [  記録を保存する  ]                           |
+------------------------------------------------------------------+
```

#### 【SCR-03】抽出結果・差分・次の一手コンパス画面
```text
+------------------------------------------------------------------+
| [← 豆詳細へ]   抽出結果 #15  Ethiopia Guji (焙煎8日目・透過式)   |
+------------------------------------------------------------------+
| ▼ 前回(#14)からの変化サマリー                                    |
|  🔧 計画変更 : 挽き目 22.00 → 20.00 click (1変数変更)            |
|  ⏱ 実測時間 : 138秒 → 154秒 (+16秒) / 飲料重量: 195.0 → 196.5g |
|  📊 測定・EY : TDS 1.22% → 1.35% (+0.13) / EY 15.86% → 17.69%   |
|  👅 官能変化 : 総合点 6 → 8 / 渋み 1 → 1 / 甘味 2 → 4          |
+------------------------------------------------------------------+
| ▼ パーソナル抽出チャート   表示:[ 同じ焙煎度(浅煎り) ▼ ]         |
|  TDS(%)                                                          |
|  1.5 |               + - - - - - - - - - + ← 過去の高評価(8点+)  |
|  1.4 |               :   ●       ★今回   :   の観測範囲(n=6)     |
|  1.3 |          ○────:─→   ×(過去5点)    :                       |
|  1.2 |        前回   + - - - - - - - - - +                       |
|      +----------------------------------------- 収率 EY(%)       |
|                16%        18%        20%                         |
|   ●:8点以上  ×:7点以下/未評価  ○→★:前回から今回の移動          |
+------------------------------------------------------------------+
| ▼ 次の一手コンパス                              [!] 1変数変更原則|
| +------------------------------+-------------------------------+ |
| | ↖ 濃く・雑味は抑える(収率↓)  | ↗ 濃く・もっと引き出す(収率↑) | |
| |   👉 総湯量を減らす      [!] |   👉 細かく / 湯温↑       [!] | |
| +------------------------------+-------------------------------+ |
| | ↙ 薄く・軽くする(収率↓)      | ↘ 薄く・甘みは引き出す(収率↑) | |
| |   👉 粗く / 湯温↓        [!] |   👉 総湯量を増やす       [!] | |
| +------------------------------+-------------------------------+ |
|  ⚡ 低収率(左)なのに渋い・詰まる ➔ あえて少し粗く / 湯温↓   [!]  |
|  ⏱ 抽出時間が大きくズレた       ➔ 条件は変えず再試行       [!]  |
+------------------------------------------------------------------+
| [🔄 この条件から次を淹れる] [★ ベストに固定] [✏️ 編集 / 除外設定]|
+------------------------------------------------------------------+
```

### 7.3 入力項目の分類と未入力時（`NULL`）の挙動規約

| 分類 | 項目 | 未入力時の挙動とデータ純度保護ルール |
|---|---|---|
| **毎回必須（自動継承）** | `bean_id`, `extraction_method`, `planned_dose_g`, `planned_total_water_g`（工程あり時は工程合計から自動算出）, `brewed_at` | 前回ログまたはレシピから自動セットされるため通常の手入力は不要。`brewed_at` は現在時刻（分単位）を初期表示し変更可。 |
| **実測値（初期値は必ず空欄 `NULL`）** | `actual_dose_g`, `beverage_mass_g`, `brew_time_s`, `tds_pct`, `actual_total_water_g`, `sample_temp_c` | **計画値を実測欄へ自動プリセットしない。** `actual_dose_g` のみ1タップ補助ボタンで計画値を明示コピー可能。`actual_dose_g`・`beverage_mass_g`・`tds_pct` のいずれかが `NULL` の場合、EYは `NULL`（理由コード付き）となり偽データを生成しない。 |
| **官能評価（初期値は未選択 `NULL`）** | `overall_score` (1..10), `astringency` 他5属性 (0..5), `blinded`, `sensory_note` | 空文字 `""` は必ず `None`（DB `NULL`）へ変換し、属性強度 `0`（評価した結果、渋み等を全く感じなかった）と厳密に区別する。全官能項目が未入力の場合、`blinded` も `NULL` とする。 |
| **折りたたみ詳細項目** | 計画工程（`brew_plan_steps`）、目標総時間、実測総湯量、試料温度、酸味〜香り・盲検チェック | 初期状態では閉じている。ただし「親抽出に計画工程が存在する場合」のみ、工程の意図せぬ引き継ぎ見落としを防ぐため計画工程アコーディオンを自動展開して表示する。 |

---

## 8. ドメインモデル・業務ルール

### 8.1 ドメインエンティティと不変制約

1. **`Bean`（コーヒー豆バッグ）**：購入した1袋を表す境界。紐づく `BrewLog` が1件以上ある場合は物理削除不可（`ON DELETE RESTRICT` → 409 Conflict、アーカイブを案内）。アーカイブ済み（`is_archived = 1`）の豆には新規抽出を追加できず、アーカイブ解除後に追加する。
2. **`EquipmentSet`（器具セット）**：ドリッパー・フィルター・ミル・単位・分散器具・水メモの組。編集や非表示（`is_active = 0`）はいつでも可能とし、過去の `BrewLog` は保存時の `*_snapshot` カラムを参照するため過去環境は一切変質しない。
3. **`BrewLog` & `BrewPlanStep`（抽出記録と計画工程スナップショット）**：1回の抽出における計画・実測・官能評価・親参照を保持する中核集約。
4. **`SavedRecipe` & `SavedRecipeStep`（保存レシピ：Stage 2）**：汎用ベースレシピ（`recipe_role = 'base'`）または豆別ベストレシピ（`recipe_role = 'bean_best'`）。豆別ベストは1つの豆につき有効（`is_archived = 0`）なものが最大1件のみ（新しいベスト固定時は既存のベストを更新またはアーカイブ化）。レシピを更新・削除しても過去 `BrewLog` の計画値は一切変わらない。
5. **`Theory` & `TheoryEvidence`（マイ・セオリー：Stage 3）**：ユーザー自身の抽出仮説カードと、それを支持（`supporting`）または反証（`refuting`）した抽出ログ（および比較元ログ）の紐づけ。
6. **`BrewActualPour`（タイマー実測注湯：Stage 3）**：マルチタイマー使用時に計測された各投の開始・終了秒と実測累計湯量（計画工程とは独立し、予定外投数やフリー計測を許容）。

### 8.2 業務ルール詳細

1. **親子系譜（`parent_brew_id`）の循環・逆転防止ルール**
   * 親に指定できるのは**「同一 `bean_id`」**かつ**「`親.brewed_at < 子.brewed_at`（厳密に過去）」**の `BrewLog` のみとする（同時刻や未来のログ、別豆のログ、自分自身は指定不可）。
   * 既存ログの `brewed_at` を `PATCH` で訂正する際も、親より過去・または自身の子より未来になる変更は `422` で拒否する（先に親子参照を解除すれば変更可）。これにより自己参照および `A → B → C → A` の循環参照は論理的に100%成立しない。
   * フォーム初期表示時の既定の親は、「同一豆・指定 `brewed_at` より前・`is_excluded = 0`」のうち最も新しいログとする。
2. **全体計画条件と計画工程（`brew_plan_steps`）の整合ルール**
   * **工程なしモード（`steps = []`）**：`planned_dose_g > 0` と `planned_total_water_g > 0` を必須とし、`planned_water_temp_c`（任意）を代表湯温とする。
   * **工程ありモード（`1 <= len(steps) <= 50`）**：現行 `app/domain/protocol.py` の全検証ルール（`pour` を最低1件含む、最初の `pour` は `start_s = 0`、`start_s` 非減少、`pour` 同士の重複禁止、型別の必須・禁止項目）をそのまま適用する。このとき `brew_logs.planned_total_water_g` はサービス層で必ず `sum(pour.water_g)` をセットし、全 `pour` の `kettle_temp_c` が同一値なら `planned_water_temp_c` にその値を、異なる温度（低温蒸らし等）なら `NULL`（工程側が正本）をセットする。
3. **正規化計画（`NormalizedPlan`）による差分検出と同一計画判定の一本化**
   * 以下の正規化構造を単一の正本とする：
     * `bean_id`, 器具スナップショット一式（`brewer, filter, grinder, unit, dispersion, water`）, `extraction_method`, `dose_g`, `grind_value`, `total_water_g`, `water_temp_c`（工程なし時のみ）, `target_time_s`, `steps`（順序付きタプル）。
   * **変更変数のカウント**：現行 `protocol.changed_variables()` を拡張継承する。複数工程の `kettle_temp_c` を一斉変更した場合は「3項目・1変数（`steps.kettle_temp_c`）」と数える。片方が工程あり・他方が工程なしの場合は `steps.detail_presence`（構造差）として扱い、全体項目（粉量・挽き目・総湯量）のみ比較し、同一計画の観測範囲集計では別計画として分離する。
4. **抽出率（EY）の計算と抽出方式ルール**
   * 純粋関数 `ey_beverage_mass(tds_pct, beverage_mass_g, actual_dose_g, extraction_method)` により読み出し時に算出する。
   * 欠損時の `null_reason` 優先順：`NO_ACTUAL_DOSE` → `NO_TDS_READING` → `NO_BEVERAGE_MASS`。
   * 式：`value = tds_pct * beverage_mass_g / actual_dose_g`。
   * `extraction_method != 'percolation'` の場合は `assumptions` に `NON_PERCOLATION_UNDERESTIMATE` を付与し、詳細画面では注記付きの参考表示のみとし、**パーソナル抽出チャート（散布図・高評価範囲枠）および同一計画EY集計からは除外**する。
5. **境界値・精度・ソフト確認ルール（Pydantic・SQLite完全一致）**
   * **ハードエラー（422 / DB IntegrityError）**：
     * 重量（`dose_g`, `water_g`, `total_water_g`, `beverage_mass_g`）：`Decimal(gt=0, le=3000, decimal_places=2)`（粉量のみ `le=200`）。小数3桁以上の入力は丸めずに `422` で拒否。
     * 挽き目（`grind_value`）：`Decimal(ge=0, le=1000, decimal_places=2)`。
     * 温度（`water_temp_c`, `kettle_temp_c`, `sample_temp_c`）：`Decimal(gt=0, le=100, decimal_places=1)`。
     * 時間（`brew_time_s`, `planned_time_s`）：`int(gt=0, le=3600)`（工程の `start_s`, `duration_s` は `ge=0, le=3600`）。
     * TDS（`tds_pct`）：`Decimal(gt=0, le=30, decimal_places=2)`。
     * 官能スコア：`overall_score` は `1..10` の整数、6属性強度は `0..5` の整数。
     * 必須文字列：`trim()` 後に1文字以上。
   * **ソフト注意表示（保存は許可し結果画面に注意バッジ表示）**：
     * 基準湯量 `ref_water = actual_total_water_g if actual_total_water_g is not None else planned_total_water_g` に対し、`beverage_mass_g > ref_water`（注湯量を超える飲料重量＝入力取り違えの疑い）。
     * 透過式で算出 `ey_pct < 10.0` または `ey_pct > 28.0`（計量または屈折計ゼロ点ズレの疑い）。

---

## 9. ER図・データベース物理定義（SQLite 3）

### 9.1 ER図（全9テーブル：Stage 1は4テーブル、Stage 2で+2、Stage 3で+3）

```mermaid
erDiagram
    EQUIPMENT_SETS |o--o{ BREW_LOGS : "equipment_set_id"
    EQUIPMENT_SETS |o--o{ SAVED_RECIPES : "equipment_set_id"
    BEANS ||--o{ BREW_LOGS : "bean_id"
    BEANS |o--o{ SAVED_RECIPES : "target_bean_id"
    SAVED_RECIPES ||--o{ SAVED_RECIPE_STEPS : "recipe_id"
    SAVED_RECIPES |o--o{ BREW_LOGS : "source_recipe_id"
    BREW_LOGS |o--o{ SAVED_RECIPES : "source_brew_id"
    BREW_LOGS |o--o{ BREW_LOGS : "parent_brew_id"
    BREW_LOGS ||--o{ BREW_PLAN_STEPS : "brew_log_id"
    BREW_LOGS ||--o{ BREW_ACTUAL_POURS : "brew_log_id"
    BREW_LOGS ||--o{ THEORY_EVIDENCES : "brew_log_id"
    BREW_LOGS |o--o{ THEORY_EVIDENCES : "compared_brew_log_id"
    THEORIES ||--o{ THEORY_EVIDENCES : "theory_id"

    EQUIPMENT_SETS {
        int id PK
        text name
        text brewer_label
        text filter_label
        text grinder_label
        text grind_setting_unit
        text dispersion_label
        text water_label
        text note
        int is_active
        timestamp created_at
        timestamp updated_at
    }

    BEANS {
        int id PK
        text name
        text roaster
        text origin
        text process
        text roast_level
        date roast_date
        real weight_g
        text reference_note
        int is_archived
        timestamp created_at
        timestamp updated_at
    }

    BREW_LOGS {
        int id PK
        text client_request_id UK
        timestamp brewed_at
        int bean_id FK
        int parent_brew_id FK
        int source_recipe_id FK
        int equipment_set_id FK
        text equipment_set_name_snapshot
        text brewer_label_snapshot
        text filter_label_snapshot
        text grinder_label_snapshot
        text grind_setting_unit_snapshot
        text dispersion_label_snapshot
        text water_label_snapshot
        text change_intent
        text extraction_method
        real planned_dose_g
        real planned_grind_value
        real planned_water_temp_c
        real planned_total_water_g
        int planned_time_s
        real actual_dose_g
        real actual_total_water_g
        real beverage_mass_g
        int brew_time_s
        int has_plan_deviation
        text deviation_note
        real tds_pct
        real sample_temp_c
        int overall_score
        int astringency
        int acidity
        int sweetness
        int bitterness
        int body
        int aroma
        int blinded
        text sensory_note
        text note
        int is_excluded
        text exclusion_reason
        timestamp created_at
        timestamp updated_at
    }

    BREW_PLAN_STEPS {
        int id PK
        int brew_log_id FK
        int seq
        text step_type
        int start_s
        int duration_s
        real water_g
        real kettle_temp_c
        text agitation_method
        text label
        text note
    }

    SAVED_RECIPES {
        int id PK
        text name
        text recipe_role
        int target_bean_id FK
        text target_roast_level
        int equipment_set_id FK
        int source_brew_id FK
        text extraction_method
        real dose_g
        real grind_value
        real water_temp_c
        real total_water_g
        int target_time_s
        text note
        int is_archived
        timestamp created_at
        timestamp updated_at
    }

    SAVED_RECIPE_STEPS {
        int id PK
        int recipe_id FK
        int seq
        text step_type
        int start_s
        int duration_s
        real water_g
        real kettle_temp_c
        text agitation_method
        text label
        text note
    }

    BREW_ACTUAL_POURS {
        int id PK
        int brew_log_id FK
        int pour_no
        real actual_start_s
        real actual_end_s
        real actual_cum_water_g
    }

    THEORIES {
        int id PK
        text title
        text applicable_scope
        text roast_level_filter
        text detail_note
        text status
        timestamp created_at
        timestamp updated_at
    }

    THEORY_EVIDENCES {
        int id PK
        int theory_id FK
        int brew_log_id FK
        int compared_brew_log_id FK
        text verdict
        text observation_note
        timestamp created_at
    }
```

### 9.2 テーブル定義（SQLite DDL仕様）

* 全接続で `PRAGMA foreign_keys = ON`。スキーマバージョンは `PRAGMA user_version`（Stage 1 = `200`, Stage 2 = `210`, Stage 3 = `220`）で管理する。
* 日時はすべてUTC正規化済みのISO 8601文字列（`YYYY-MM-DDTHH:MM:SS+00:00`）、焙煎日は現地日付文字列（`YYYY-MM-DD`）として保存する。
* SQLiteの `CHECK` は式が `NULL` のとき通過するため、NULL許容列はすべて `col IS NULL OR (...)` で明示ガードする。

#### 【Stage 1 導入テーブル（4テーブル）】

##### 1. `equipment_sets`（器具セット）
```sql
CREATE TABLE equipment_sets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    brewer_label TEXT NOT NULL CHECK (length(trim(brewer_label)) > 0),
    filter_label TEXT NOT NULL CHECK (length(trim(filter_label)) > 0),
    grinder_label TEXT NOT NULL CHECK (length(trim(grinder_label)) > 0),
    grind_setting_unit TEXT NOT NULL CHECK (grind_setting_unit IN ('click', 'step', 'number', 'other')),
    dispersion_label TEXT CHECK (dispersion_label IS NULL OR length(trim(dispersion_label)) > 0),
    water_label TEXT CHECK (water_label IS NULL OR length(trim(water_label)) > 0),
    note TEXT,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

##### 2. `beans`（コーヒー豆バッグ）
```sql
CREATE TABLE beans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    roaster TEXT CHECK (roaster IS NULL OR length(trim(roaster)) > 0),
    origin TEXT CHECK (origin IS NULL OR length(trim(origin)) > 0),
    process TEXT CHECK (process IS NULL OR process IN ('washed', 'natural', 'honey', 'anaerobic', 'other')),
    roast_level TEXT CHECK (roast_level IS NULL OR roast_level IN ('light', 'medium_light', 'medium', 'medium_dark', 'dark')),
    roast_date DATE,
    weight_g REAL CHECK (weight_g IS NULL OR (weight_g > 0 AND weight_g <= 10000)),
    reference_note TEXT,
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_beans_archived ON beans (is_archived, created_at DESC);
```

##### 3. `brew_logs`（抽出記録・中核テーブル ※派生値EYは保存しない）
```sql
CREATE TABLE brew_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_request_id TEXT UNIQUE CHECK (client_request_id IS NULL OR length(trim(client_request_id)) > 0),
    brewed_at TIMESTAMP NOT NULL,
    bean_id INTEGER NOT NULL REFERENCES beans(id) ON DELETE RESTRICT,
    parent_brew_id INTEGER REFERENCES brew_logs(id) ON DELETE SET NULL,
    source_recipe_id INTEGER, -- Stage 2で saved_recipes(id) ON DELETE SET NULL 参照
    equipment_set_id INTEGER REFERENCES equipment_sets(id) ON DELETE RESTRICT,
    equipment_set_name_snapshot TEXT,
    brewer_label_snapshot TEXT,
    filter_label_snapshot TEXT,
    grinder_label_snapshot TEXT,
    grind_setting_unit_snapshot TEXT,
    dispersion_label_snapshot TEXT,
    water_label_snapshot TEXT,
    change_intent TEXT,
    extraction_method TEXT NOT NULL DEFAULT 'percolation'
        CHECK (extraction_method IN ('percolation', 'immersion', 'hybrid')),
    planned_dose_g REAL NOT NULL CHECK (planned_dose_g > 0 AND planned_dose_g <= 200),
    planned_grind_value REAL CHECK (planned_grind_value IS NULL OR (planned_grind_value >= 0 AND planned_grind_value <= 1000)),
    planned_water_temp_c REAL CHECK (planned_water_temp_c IS NULL OR (planned_water_temp_c > 0 AND planned_water_temp_c <= 100)),
    planned_total_water_g REAL NOT NULL CHECK (planned_total_water_g > 0 AND planned_total_water_g <= 3000),
    planned_time_s INTEGER CHECK (planned_time_s IS NULL OR (planned_time_s > 0 AND planned_time_s <= 3600)),
    actual_dose_g REAL CHECK (actual_dose_g IS NULL OR (actual_dose_g > 0 AND actual_dose_g <= 200)),
    actual_total_water_g REAL CHECK (actual_total_water_g IS NULL OR (actual_total_water_g > 0 AND actual_total_water_g <= 3000)),
    beverage_mass_g REAL CHECK (beverage_mass_g IS NULL OR (beverage_mass_g > 0 AND beverage_mass_g <= 3000)),
    brew_time_s INTEGER CHECK (brew_time_s IS NULL OR (brew_time_s > 0 AND brew_time_s <= 3600)),
    has_plan_deviation INTEGER NOT NULL DEFAULT 0 CHECK (has_plan_deviation IN (0, 1)),
    deviation_note TEXT,
    tds_pct REAL CHECK (tds_pct IS NULL OR (tds_pct > 0 AND tds_pct <= 30)),
    sample_temp_c REAL CHECK (sample_temp_c IS NULL OR (sample_temp_c > 0 AND sample_temp_c <= 100)),
    overall_score INTEGER CHECK (overall_score IS NULL OR overall_score BETWEEN 1 AND 10),
    astringency INTEGER CHECK (astringency IS NULL OR astringency BETWEEN 0 AND 5),
    acidity INTEGER CHECK (acidity IS NULL OR acidity BETWEEN 0 AND 5),
    sweetness INTEGER CHECK (sweetness IS NULL OR sweetness BETWEEN 0 AND 5),
    bitterness INTEGER CHECK (bitterness IS NULL OR bitterness BETWEEN 0 AND 5),
    body INTEGER CHECK (body IS NULL OR body BETWEEN 0 AND 5),
    aroma INTEGER CHECK (aroma IS NULL OR aroma BETWEEN 0 AND 5),
    blinded INTEGER CHECK (blinded IS NULL OR blinded IN (0, 1)),
    sensory_note TEXT,
    note TEXT,
    is_excluded INTEGER NOT NULL DEFAULT 0 CHECK (is_excluded IN (0, 1)),
    exclusion_reason TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (parent_brew_id IS NULL OR parent_brew_id <> id),
    CHECK (
        equipment_set_id IS NULL
        OR (equipment_set_name_snapshot IS NOT NULL AND brewer_label_snapshot IS NOT NULL
            AND filter_label_snapshot IS NOT NULL AND grinder_label_snapshot IS NOT NULL
            AND grind_setting_unit_snapshot IS NOT NULL)
    )
);
CREATE INDEX idx_brew_logs_bean_time ON brew_logs (bean_id, brewed_at DESC, id DESC);
CREATE INDEX idx_brew_logs_brewed_at ON brew_logs (brewed_at DESC, id DESC);
CREATE INDEX idx_brew_logs_parent ON brew_logs (parent_brew_id);
```

##### 4. `brew_plan_steps`（抽出記録の計画工程スナップショット ※現行 `protocol_steps` 完全互換）
```sql
CREATE TABLE brew_plan_steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brew_log_id INTEGER NOT NULL REFERENCES brew_logs(id) ON DELETE CASCADE,
    seq INTEGER NOT NULL CHECK (seq >= 1 AND seq <= 50),
    step_type TEXT NOT NULL CHECK (step_type IN ('pour', 'agitate', 'other')),
    start_s INTEGER NOT NULL CHECK (start_s >= 0 AND start_s <= 3600),
    duration_s INTEGER CHECK (duration_s IS NULL OR (duration_s >= 0 AND duration_s <= 3600)),
    water_g REAL, -- この工程の増分湯量(g)
    kettle_temp_c REAL,
    agitation_method TEXT,
    label TEXT,
    note TEXT,
    UNIQUE (brew_log_id, seq),
    CHECK (
        (step_type = 'pour'
            AND water_g IS NOT NULL AND water_g > 0 AND water_g <= 3000
            AND kettle_temp_c IS NOT NULL AND kettle_temp_c > 0 AND kettle_temp_c <= 100
            AND agitation_method IS NULL AND label IS NULL)
        OR (step_type = 'agitate'
            AND agitation_method IS NOT NULL AND agitation_method IN ('stir', 'swirl', 'other')
            AND water_g IS NULL AND kettle_temp_c IS NULL AND label IS NULL)
        OR (step_type = 'other'
            AND label IS NOT NULL AND length(trim(label)) > 0
            AND water_g IS NULL AND kettle_temp_c IS NULL AND agitation_method IS NULL)
    )
);
```

#### 【Stage 2 追加テーブル（2テーブル）】

##### 5. `saved_recipes`（ベースレシピ＆豆別ベストレシピ） / 6. `saved_recipe_steps`（レシピ工程）
```sql
CREATE TABLE saved_recipes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    recipe_role TEXT NOT NULL CHECK (recipe_role IN ('base', 'bean_best')),
    target_bean_id INTEGER REFERENCES beans(id) ON DELETE CASCADE,
    target_roast_level TEXT CHECK (target_roast_level IS NULL OR target_roast_level IN ('light', 'medium_light', 'medium', 'medium_dark', 'dark')),
    equipment_set_id INTEGER REFERENCES equipment_sets(id) ON DELETE SET NULL,
    source_brew_id INTEGER REFERENCES brew_logs(id) ON DELETE SET NULL,
    extraction_method TEXT NOT NULL DEFAULT 'percolation'
        CHECK (extraction_method IN ('percolation', 'immersion', 'hybrid')),
    dose_g REAL NOT NULL CHECK (dose_g > 0 AND dose_g <= 200),
    grind_value REAL CHECK (grind_value IS NULL OR (grind_value >= 0 AND grind_value <= 1000)),
    water_temp_c REAL CHECK (water_temp_c IS NULL OR (water_temp_c > 0 AND water_temp_c <= 100)),
    total_water_g REAL NOT NULL CHECK (total_water_g > 0 AND total_water_g <= 3000),
    target_time_s INTEGER CHECK (target_time_s IS NULL OR (target_time_s > 0 AND target_time_s <= 3600)),
    note TEXT,
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (
        (recipe_role = 'base' AND target_bean_id IS NULL)
        OR (recipe_role = 'bean_best' AND target_bean_id IS NOT NULL)
    )
);
-- 1つの豆につき有効なベストレシピは最大1件のみ保証
CREATE UNIQUE INDEX uq_active_bean_best ON saved_recipes (target_bean_id)
    WHERE recipe_role = 'bean_best' AND is_archived = 0;
```
※ `saved_recipe_steps` は `brew_log_id` を `recipe_id INTEGER NOT NULL REFERENCES saved_recipes(id) ON DELETE CASCADE` に置き換えた同一列・同一 `CHECK` 制約とする。

#### 【Stage 3 追加テーブル（3テーブル）】

##### 7. `brew_actual_pours`（マルチタイマー実測注湯ログ）
```sql
CREATE TABLE brew_actual_pours (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brew_log_id INTEGER NOT NULL REFERENCES brew_logs(id) ON DELETE CASCADE,
    pour_no INTEGER NOT NULL CHECK (pour_no >= 1 AND pour_no <= 50),
    actual_start_s REAL NOT NULL CHECK (actual_start_s >= 0 AND actual_start_s <= 3600),
    actual_end_s REAL NOT NULL CHECK (actual_end_s >= actual_start_s AND actual_end_s <= 3600),
    actual_cum_water_g REAL CHECK (actual_cum_water_g IS NULL OR (actual_cum_water_g > 0 AND actual_cum_water_g <= 3000)),
    UNIQUE (brew_log_id, pour_no)
);
```

##### 8. `theories`（マイ・セオリー） / 9. `theory_evidences`（支持・反証エビデンス）
```sql
CREATE TABLE theories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    applicable_scope TEXT,
    roast_level_filter TEXT CHECK (roast_level_filter IS NULL OR roast_level_filter IN ('light', 'medium_light', 'medium', 'medium_dark', 'dark')),
    detail_note TEXT,
    status TEXT NOT NULL DEFAULT 'testing' CHECK (status IN ('testing', 'established', 'refuted')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE theory_evidences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    theory_id INTEGER NOT NULL REFERENCES theories(id) ON DELETE CASCADE,
    brew_log_id INTEGER NOT NULL REFERENCES brew_logs(id) ON DELETE CASCADE,
    compared_brew_log_id INTEGER REFERENCES brew_logs(id) ON DELETE CASCADE,
    verdict TEXT NOT NULL CHECK (verdict IN ('supporting', 'refuting')),
    observation_note TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (compared_brew_log_id IS NULL OR compared_brew_log_id <> brew_log_id),
    UNIQUE (theory_id, brew_log_id, compared_brew_log_id)
);
```
※ペア証拠の比較元（`compared_brew_log_id`）が物理削除された際、意味を失った単独証拠が残らないよう `ON DELETE CASCADE` で当該エビデンス行ごと清掃する（`theories` 自体は保持：監査H-08解消）。

---

## 10. 分析・意思決定支援の仕様

### 10.1 分析・可視化コンポーネント仕様

| 機能 | 成立条件・対象データ | 計算・描画仕様と誤解防止ルール |
|---|---|---|
| **1. 前後（親子／任意2杯）差分サマリー** | 比較対象の `BrewLog` 2件（TDS未入力でも動作）。 | ・計画差分：`NormalizedPlan` の差分項目と変更変数種類数を表示。<br>・実測比率尺度（時間・飲料重量・TDS・透過EY）：`After - Before` の実数差を表示（無根拠な「±20%で手技ブレ」等の自動判定ラベルは出さない）。<br>・官能評価（順序尺度）：減算は行わず `6 → 8`、`渋み: 3 → 1` と遷移表示する。 |
| **2. パーソナル抽出チャート（インラインSVG）** | `extraction_method = 'percolation'` かつ `is_excluded = 0` かつ EY算出可能なログ。 | ・既定フィルタ：当該豆の `roast_level` と一致する過去ログ（未設定時または切替時は全焙煎度）。<br>・軸範囲：基準範囲を EY `14〜26%`・TDS `0.8〜1.8%` とし、範囲外データがある場合は最小・最大にマージンを加えた範囲へ**自動拡張**して点消失を防ぐ。<br>・プロット：8点以上=`●`、7点以下/未評価=`×`、比較親=`○`、今回=`★`、`○→★` を実線矢印で接続。<br>・高評価観測範囲枠：フィルタ内の `overall_score >= 8` かつ `has_plan_deviation = 0` が **5杯以上** あるときのみ、それらの最小〜最大を薄い破線矩形で囲み「過去の高評価（8点以上）の観測範囲（n=X）」と凡例表示する（「スイートスポット」等の断定語は不使用）。 |
| **3. 2×2「次の一手コンパス」＋`[!]`物理根拠** | 全抽出結果画面（TDS未計測時も味覚表現で利用可）。 | ・チャートの4方向（`↖ 濃く・収率↓＝総湯量減`, `↗ 濃く・収率↑＝細かく/湯温↑`, `↙ 薄く・収率↓＝粗く/湯温↓`, `↘ 薄く・収率↑＝総湯量増`）と2つの切り分け（`⚡ 低収率なのに渋い・詰まる`, `⏱ 抽出時間の大幅ズレ`）をコンパクトに常時表示。<br>・`[!]` ボタン操作時のみ、質量保存則・物質移動・流路抵抗（偏流vs熱エネルギー・豆要因、専用器具不要の別容器浸漬＋ドリッパー濾過確認）の物理的根拠をポップオーバー表示する。 |
| **4. 同一計画での観測範囲（Stage 2）** | 同一 `NormalizedPlan` かつ `is_excluded = 0 AND has_plan_deviation = 0`。 | ・指標ごとに非NULL件数を独立カウントし、`n_metric >= 3` に達した指標のみ「最小〜最大」および「中央値（偶数時は中央2値）」を表示する（比率尺度は算術平均も参考表示）。 |

---

## 11. システム構成・アーキテクチャ

### 11.1 レイヤー責務（現行 `CLAUDE.md` 規約の完全維持）

依存方向は `routers → services → repositories → db`（およびI/Oを持たない `domain`, `schemas`）の単方向を厳守する。

```text
app/
├── main.py                 # FastAPI初期化・lifespanでのinit_db()＆旧DB保護チェック
├── config.py               # APP_TIMEZONE = ZoneInfo("Asia/Tokyo") 等
├── db.py                   # SQLite接続(FK=ON)、BEGIN IMMEDIATE transaction()、v2スキーマ、backup()
├── errors.py               # AppError階層と {"detail": ...} 例外ハンドラ、Origin検証補助
├── presentation.py         # ラベル・小数表示桁数・次の一手コンパス文言定義
├── templating.py           # Jinja2設定・local_datetime / number フィルタ
├── domain/                 # 純粋関数のみ（DB・HTTP・Pydantic・現在時刻取得の禁止）
│   ├── extraction.py       # ey_beverage_mass()（実測粉量必須・透過/非透過前提区分）
│   ├── protocol.py         # 計画工程検証、NormalizedPlan差分、changed_variables、累計湯量
│   ├── chart.py            # 抽出チャート座標変換・動的軸拡張・高評価観測範囲算出
│   ├── stats.py            # summarize()（中央値・median_low/high・範囲）
│   └── brew.py             # days_since_roast()、ソフト注意判定、流速算出(Stage 3)
├── schemas/                # Pydantic v2 入出力スキーマ（Decimal精度検証・NULL/0区別）
│   ├── common.py           # UTC正規化、offset必須検証
│   ├── equipment_sets.py
│   ├── beans.py
│   ├── brews.py
│   └── recipes.py          # (Stage 2) / theories.py (Stage 3) / backup.py (Stage 2)
├── repositories/           # SQL実行のみ（commit/rollback禁止、更新列は許可リスト定数）
│   ├── equipment_sets.py
│   ├── beans.py
│   ├── brews.py
│   └── recipes.py          # (Stage 2) / theories.py (Stage 3)
├── services/               # 業務ルール検証・transaction(conn)境界所有
│   ├── equipment_sets.py
│   ├── beans.py
│   ├── brews.py
│   └── backup.py           # SQLite安全バックアップ(Stage 1)＋JSON復元/CSV(Stage 2)
└── routers/
    ├── pages.py            # GET HTML画面返却（SSR SVG埋め込み含む）
    ├── equipment_sets.py
    ├── beans.py
    ├── brews.py
    └── backup.py           # (およびStage 2/3で recipes.py, theories.py)
```

### 11.2 旧DB誤上書き防止ガードと安全バックアップ仕様

1. **起動時の旧DB保護検査（`init_db()`）**：
   * `COFFEE_LOG_DB_PATH`（既定 `./coffee_log_web.db`）に接続した際、`sqlite_master` を検査する。
   * もし旧v1テーブル（`experiments`, `conditions`, `trials`）が存在する、または `brew_logs` テーブルが存在するのに `PRAGMA user_version < 200`（旧 `legacy-v1` 時代の残存テーブル）である場合は、**DDLを一切実行せず `RuntimeError` で起動を中止**し、「現行v1のDBファイルが検出されました。ファイルを別名でアーカイブ退避するか、`COFFEE_LOG_DB_PATH` に新しいファイルパスを指定してください」と明示出力する。
2. **SQLiteオンラインバックアップ（Stage 1〜）**：
   * `src_conn.backup(dst_conn)` を用いて `./backups/coffee_log_backup_YYYYMMDD_HHMMSS_{連番}.db` を生成する（同秒実行でも上書きしない）。
   * 生成直後に `dst_conn` に対して `PRAGMA integrity_check`（結果が `'ok'` であること）および `PRAGMA foreign_key_check`（結果が0行であること）を実行し、通過した場合のみ成功レスポンスを返す。`.gitignore` に `*.db`, `*.db-wal`, `*.db-shm`, `backups/` を登録する。
3. **完全JSON復元（Stage 2）**：
   * 既存DBへのマージは行わず、一時ファイル `restore_tmp.db` に新規スキーマを作成して2パス投入（① `beans`, `equipment_sets` → ② `saved_recipes`［`source_brew_id=NULL`］ → ③ `brew_logs`［`parent_brew_id=NULL`］ → ④ 各子テーブル → ⑤ 保留した `source_brew_id` と `parent_brew_id` をUPDATE）を行う。
   * 全行の親子日時順序・自己/循環参照・Pydanticスキーマ検証・`foreign_key_check`・`integrity_check` がすべて成功した後にのみ、現行DBを自動バックアップした上でファイルを切り替える。

---

## 12. API設計

* **原則**：画面表示はすべて `GET`（Jinja2 SSR）、データ変更はすべて `application/json` を受け取るJSON APIとする（HTMLフォームPOST＋303リダイレクトは使用しない）。
* **PATCHセマンティクス**：フィールド省略（`exclude_unset=True`）＝既存値維持、明示的 `null`＝クリア（NULL許容列のみ、必須列への `null` は422）、空オブジェクト `{}`＝`400 Bad Request`。工程配列 `steps` は `PATCH` で指定された場合のみ全置換し、省略時は既存工程を維持する。
* **エラー応答形式**：現行 `static/app.js` 互換の `{"detail": ...}`（422は `[{"loc": [...], "msg": "...", "type": "..."}]`、400 / 404 / 409 は理由文字列）。

### エンドポイント一覧（Stage別）

| Stage | メソッド & パス | 責務 | 正常 / 主な異常ステータス |
|---|---|---|---|
| **1** | `GET / POST /equipment-sets`<br>`GET / PATCH / DELETE /equipment-sets/{id}` | 器具セット一覧・作成・部分更新・論理非表示（`is_active=0`） | `200, 201` / `400, 404, 422` |
| **1** | `GET / POST /beans`<br>`GET / PATCH / DELETE /beans/{id}` | 豆バッグ一覧（`?include_archived=false`）・作成・更新（アーカイブ切替含む）・未使用豆の削除 | `200, 201, 204` / `400, 404, 409`(抽出あり), `422` |
| **1** | `GET /brews/prefill` | 新規記録フォーム用の計画引き継ぎ値取得（`?bean_id=X&parent_brew_id=Y` 等。実測値は返さない） | `200` / `404` |
| **1** | `GET / POST /brews`<br>`GET / PATCH / DELETE /brews/{id}` | 抽出記録（計画＋工程＋実測＋官能）の一覧・作成・部分更新（マージ再検証）・誤登録の物理削除 | `200, 201, 204` / `400, 404, 409`(`client_request_id`重複等), `422` |
| **1** | `POST /backups/sqlite` | 安全なSQLiteバックアップファイル生成＆整合性検査 | `201` / `500` |
| **2** | `GET / POST /recipes`<br>`POST /recipes/from-brew/{brew_id}`<br>`PATCH / DELETE /recipes/{id}` | ベース／豆ベストレシピの管理および抽出ログからの1タップ昇格保存 | `200, 201, 204` / `400, 404, 409, 422` |
| **2** | `GET /export/backup.json`<br>`POST /import/backup.json`<br>`GET /export/brews.csv` | 完全JSONバックアップ出力・空DBへの2パス検証復元・計画＆工程要約付きCSV出力 | `200` / `400, 422` |
| **3** | `GET / POST /theories`<br>`PATCH / DELETE /theories/{id}`<br>`POST / DELETE /theories/{id}/evidences` | マイ・セオリー（仮説カード）と支持・反証エビデンスの管理 | `200, 201, 204` / `400, 404, 409, 422` |

---

## 13. テスト設計・受入条件

### 13.1 自動テストスイート構成（CI全ジョブ維持）

1. **ドメイン単体テスト（`tests/test_domain_*.py`）**：
   * `extraction.py`：実測粉量欠損時に計画粉量を使わず `NO_ACTUAL_DOSE` を返すこと、非透過式で前提フラグが付くこと。
   * `protocol.py`：工程検証、増分→累計変換、変更項目数と変更変数数の分離、工程有無非対称時の差分判定。
   * `chart.py`：透過式のみの抽出、焙煎度フィルタ、範囲外プロット時の軸自動拡張、高評価4杯（枠なし）と5杯（破線枠あり）・逸脱杯除外の境界値。
   * `stats.py`：偶数件での `median_low` / `median_high`、指標別有効件数 `n < 3` での非表示。
2. **DB制約・旧DB保護テスト（`tests/test_db_schema.py`）**：
   * 生SQLによる不正値（負数、TDS 30.01、強度6、空白のみ名称、自己参照 `parent_brew_id = id`、豆ベスト2件同時有効）がすべて `sqlite3.IntegrityError` で拒否されること。
   * 現行v1スキーマを持つ一時DBファイルに対して `init_db()` を呼んだ際、旧データが一切書き換えられず保護エラーで停止すること。
   * 実ファイルSQLiteに対する `backup()` と `integrity_check` / `foreign_key_check` の検証。
3. **API・トランザクションテスト（`tests/test_*_api.py`）**：
   * 官能強度 `0` と `null` の区別、未評価時の `blinded = null`。
   * `PATCH` 部分更新（官能のみの追記で計画工程や実測値が消えないこと、日時変更による親子逆転が `422` で拒否されること、途中例外発生時に完全ロールバックされること）。
   * `client_request_id` による再送時の重複作成防止と、異なるリクエストIDによる同一内容2杯の正常保存。
   * Stage 2での相互参照を含むJSONエクスポート→空DBへの2パス完全復元一致テスト、不正JSON時の無傷ロールバック。
4. **画面・JS構文・Playwright E2Eテスト（`tests/test_pages.py`, `tests/e2e/`）**：
   * 全SSR画面のレンダリング、埋め込みJSの `node --check` 構文検証、実ブラウザでの「初回インライン豆＆器具作成 → 1杯目記録 → 前回引き継ぎで1変数変更（2杯目） → 抽出チャート矢印＆次の一手コンパス `[!]` ポップオーバー開閉 → 集計除外切替」の一気通貫テスト。

### 13.2 コア受入条件（Given / When / Then）

* **AC-01（未計測値のデータ汚染防止と0/NULL区別）**：親抽出を引き継ぎ、挽き目のみ変更して実測欄をすべて空欄、総合点 `7`・渋み `0` で保存したとき、全実測列とEYは `null`、渋みは `0` で保存され、結果画面にはチャートなしで条件・味覚差分と次の一手コンパスが正常表示されること。
* **AC-02（器具編集・レシピ編集からの過去ログ完全独立）**：抽出ログ保存後に器具セットのミル名や元レシピの湯温を変更しても、保存済み抽出ログの器具表示と計画条件が一切変化しないこと。
* **AC-03（親子系譜の時系列整合性）**：同一豆の過去の有効ログのみが親として選択可能であり、未来日時のログを親にする登録や日時訂正が確実に拒否されること。

---

## 14. 現行v1資産の再利用マッピングとクリーンスタート手順

| 現行v1資産 | v2での扱い | 具体的内容 |
|---|---|---|
| `app/db.py`, `app/errors.py`, `app/templating.py`, `static/app.js` | **そのまま再利用＋拡張** | `BEGIN IMMEDIATE` トランザクション、`{"detail": ...}` エラーハンドリング、Jinja2日時・数値フィルタ、`sendJson()` ヘルパーを維持し、`backup()` と旧DB検知ガードを追加。 |
| `app/domain/extraction.py`, `protocol.py`, `stats.py`, `trial.py` | **高再利用** | 実測粉量限定EY計算、工程検証・差分・累計湯量計算、記述統計、焙煎後日数計算をそのままv2ドメインの核として継承。 |
| `equipment_sets`（Repo / Service / Router / Template） | **部分拡張で再利用** | 既存CRUD・画面をベースに `dispersion_label` と `water_label` を追加。 |
| `experiments`, `conditions`, `trials` 関連一式 | **撤去（v1タグで保全）** | 旧A/B実験専用ルーター・テンプレート・サービスは廃止し、`beans` と `brews` に置き換える。 |

* **開発環境でのクリーンスタート手順**：
  1. リポジトリ直下に既存の `coffee_log_web.db` がある場合は、`coffee_log_v1_archive.db` へリネームして保管する（万一リネームし忘れてもv2起動ガードが上書きを阻止する）。
  2. Gitでv1最終状態のタグ（例：`legacy-v1.1-experiment`）を打った上で、v2開発ブランチを作成する。

---

## 15. 段階的リリース境界（Stage 1 / Stage 2 / Stage 3）

| 項目 | Stage 1：価値検証版（最小コア） | Stage 2：MVP（日常継続・再利用完成） | Stage 3：拡張完成形（実需確認後） |
|---|---|---|---|
| **目的** | 「前回引き継ぎクイック記録＋前後差分＋抽出チャート＋次の一手コンパス」が、記録負担を上回る意思決定価値を生むか検証する。 | レシピ昇格・再利用、同一計画の観測範囲、完全JSON復元・CSV出力を備え、長期にわたり安心して使い続けられる製品にする。 | 実践と反証によるマイ・セオリー管理と、片手ブラインド操作マルチタイマーで抽出検証をさらに深める。 |
| **DBテーブル** | **4テーブル**（`equipment_sets`, `beans`, `brew_logs`, `brew_plan_steps`） | **6テーブル**（＋`saved_recipes`, `saved_recipe_steps`） | **9テーブル**（＋`brew_actual_pours`, `theories`, `theory_evidences`） |
| **対応要件** | `FR-01` 〜 `FR-06` | Stage 1 ＋ `FR-07`, `FR-08`, `FR-09` | Stage 2 ＋ `FR-10`, `FR-11` |
| **次段階への進行ゲート** | 開発者自身の2週間の実抽出（豆1〜2袋）において、第17章の検証基準（記録完遂率80%以上・事後入力中央値45秒以内）を満たすこと。 | 3〜4週間の継続利用後、「発見した法則をカード化して反証管理したい」「投ごとの流速も計測したい」という明確な実需が確認されること。 | ― |

---

## 16. 実装ロードマップ（PR単位の縦切りタスク）

`CLAUDE.md` 規約に従い、各PRは単体テスト・Lint（`ruff`）・セキュリティ検査（`bandit` / `pip-audit`）・E2Eがすべて通る状態で小さく閉じる。

| PR順序 | タスク名 | 対応要件 | 実装・テスト内容と完了条件（DoD） |
|---|---|---|---|
| **PR-1** | **v2 DB基盤・旧DB保護ガード・安全バックアップ** | FR-02, FR-06 | Stage 1の4テーブルDDL、旧v1 DB検知時の安全停止ガード、`Connection.backup()` ＋整合検査、器具セットへの `dispersion_label` / `water_label` 追加。<br>**DoD**：DB制約異常系テスト・旧DB保護テスト・バックアップ検査テストが全パス。 |
| **PR-2** | **v2 ドメイン純粋関数＆Pydanticスキーマ** | FR-01〜05 | `NormalizedPlan` 差分（全体条件／工程あり両対応）、実測粉量必須EY計算（透過／非透過区分）、抽出チャート座標・高評価観測範囲算出、`0` と `NULL` を厳密区別するスキーマ。<br>**DoD**：ドメイン・スキーマ単体テスト全パス。 |
| **PR-3** | **豆バッグ管理＆抽出クイック記録・訂正API** | FR-01, FR-03, FR-04 | `beans` CRUD/アーカイブ、`brews` 作成（器具スナップショット複写、`client_request_id` 冪等制御、親子時系列検査）・`PATCH` マージ更新・削除API。<br>**DoD**：部分更新・ロールバック・循環参照拒否を含むAPIテスト全パス。 |
| **PR-4** | **Stage 1 画面一式・SVGチャート・次の一手コンパス（Stage 1完了）** | FR-01〜06 | ホーム、クイック記録フォーム（1タップ計画粉量補助・工程折りたたみ・インライン豆作成）、結果画面（SSR SVGチャート＋2×2コンパス`[!]`ポップオーバー）、豆詳細、CI/Playwright E2E更新。<br>**DoD**：`ruff`, `bandit`, `pytest`, `Playwright` 全グリーンで翌朝から実利用可能。 |
| *(検証)* | **2週間の自己ドッグフーディング検証** | 第17章 | 実生活で豆1〜2袋を記録し、入力摩擦やコンパスの使い勝手を微調整してからStage 2へ進む。 |
| **PR-5** | **ベース＆豆ベストレシピ昇格・展開と観測範囲表示** | FR-07, FR-08 | `saved_recipes` 2テーブル追加、結果画面からの1タップベスト固定（部分UNIQUE保証）、スナップショット展開、指標別有効 $n \ge 3$ の観測範囲表示。 |
| **PR-6** | **完全JSONバックアップ／2パス復元＆計画付きCSV（Stage 2 MVP完了）** | FR-09 | `backup.json` 出力・一時DBでの2パス検証リストア、計画・工程要約入り `brews.csv` 出力、往復整合性テスト。 |
| **PR-7 / 8** | **マイ・セオリー管理（PR-7）／片手操作マルチタイマー（PR-8）** | FR-10, FR-11 | Stage 2運用で実需確認後に順次実装（タイマーの `localStorage` はサーバー保存成功後クリアを徹底）。 |

---

## 17. 提供価値の検証計画（Stage 1 ドッグフーディング基準）

DB内の自動付与フラグから行動を推測する不正確な計測を排し、余計なテレメトリ機能も追加せず、**開発者自身の2週間の実利用（ご祝儀効果を除いた8〜14日目を主評価期間とする）**で以下の実測値により判定する。

| 指標名 | 計測定義（手動カウント＋DB実績） | 成功条件（Stage 2進行） | 要改善条件（UI削減・修正） | 方向転換条件 |
|---|---|---|---|---|
| **1. 日常抽出の記録完遂率** | 期間中に実際に淹れた総杯数（キッチンの簡易正の字メモ）に対する、保存された `brew_logs` 件数の割合。 | **80%以上** | 50〜79%（初期表示項目のさらなる削減を実施） | 50%未満（事後記録自体の負担が過大） |
| **2. 事後記録の操作時間** | `SCR-02` を開いてから保存完了までの実測秒数（自由記述の長文メモ推敲時間を除く基本操作）。 | 中央値 **45秒以内**（90%が60秒以内） | 中央値 46〜90秒 | 中央値 120秒超 |
| **3. 事前参照・意思決定活用率** | 2杯目以降の抽出において、「抽出前に前回の結果画面（チャート・コンパス）を見て今回の条件を決めた」杯数の割合（自己チェック）。 | **85%以上** | 50〜84%（チャートやコンパスの視認性を改善） | 記録するだけで結果画面をほぼ見返さない |
| **4. 袋別レシピ到達状況** | 検証した各豆バッグについて「何杯目で初めて総合8点以上（納得の味）に到達したか」を**未到達の袋も含めて**全袋記録する。 | 大半の袋で **3杯以内** に8点へ到達し、以降の同計画杯で8点以上が再現される | 4〜5杯以上かかる袋が多い | ほぼ毎袋、最後まで納得レシピに到達しない |

---

## 18. 監査解消確認とエンドツーエンド・トレーサビリティ

*(※本設計ステータス：**AI作成ドラフトに対する設計監査メモ。本人による単位別の最終設計レビュー・実装・実利用検証を順次実施**)*

### 18.1 独立監査の重大ブロッカー（Critical 10件）解消確認表

| 監査ID | 指摘された問題 | 最終設計での解消方法 |
|---|---|---|
| **C-01〜06** | 現行スキーマ誤認・未使用条件欠損・親子捏造・新旧制約不一致・増分/累計変質・逸脱意味変化 | v1 DBは別名アーカイブ保全しv2は新規DB開始（起動時上書き防止ガード付き）。計画工程は現行の増分 `water_g`＋型別CHECKを `brew_plan_steps` に完全継承し、逸脱（`has_plan_deviation`）と除外（`is_excluded`）も両方独立保持。 |
| **C-07** | `condition_hash` と変更変数判定の不一致・蒸らし時間欠落・挽き目表記揺れ | 挽き目を数値（`planned_grind_value`）＋単位スナップショットで保持し、単一の `NormalizedPlan` 構造から差分判定と同一計画判定の両方を導出する仕様に統一。 |
| **C-08** | 実測粉量の自動初期セット・計画粉量でのEYフォールバックによるデータ偽装 | 全実測欄の初期値を空欄（`NULL`）に統一（UIの明示1タップ補助のみ設置）。EYは実測3値が揃った時のみ算出し計画粉量フォールバックを完全廃止。 |
| **C-09** | 相互参照・自己参照FKによるJSON復元の破綻 | 空の新規一時DBに対する2パス復元（第1パスで参照列NULL投入→第2パスでUPDATE→整合検証後にファイル切替）に確定。 |
| **C-10** | WAL有効時の単純ファイルコピーによるバックアップ破損リスク | WAL常時強制を外し、`sqlite3.Connection.backup()` ＋ `PRAGMA integrity_check` & `foreign_key_check` 方式に統一。 |

### 18.2 要件トレーサビリティ対応表

| 要件ID | 機能 | 画面 | API | DBテーブル | 検証テスト |
|---|---|---|---|---|---|
| **FR-01** | 豆バッグ管理 | `SCR-01, 02, 04` | `/beans` | `beans` | `test_db_schema.py`, `test_beans_api.py` |
| **FR-02** | 器具セット＆スナップショット | `SCR-02, 05` | `/equipment-sets` | `equipment_sets`, `brew_logs` | `test_equipment_sets_api.py`, AC-02 |
| **FR-03** | クイック記録・計画工程・差分 | `SCR-02, 03` | `/brews`, `/brews/prefill` | `brew_logs`, `brew_plan_steps` | `test_domain_protocol.py`, `test_brews_api.py`, AC-01/03 |
| **FR-04** | 官能評価（渋み・順序尺度） | `SCR-02, 03` | `/brews` | `brew_logs` | `0`/`NULL` 区別テスト、順序尺度表示テスト |
| **FR-05** | 抽出チャート＆2×2次の一手コンパス | `SCR-03` | `GET /pages/brews/{id}` | `brew_logs` *(EYはdomain算出)* | `test_domain_extraction.py`, `test_domain_chart.py`, E2E |
| **FR-06** | 安全バックアップ＆旧DB保護 | `SCR-05`, 起動時 | `POST /backups/sqlite` | SQLite全体 | 旧v1 DB保護停止テスト、`backup()` 整合テスト |
| **FR-07/08** | レシピ昇格・同一計画観測範囲 | `SCR-03, 04, 06` | `/recipes` | `saved_recipes`, `saved_recipe_steps` | 部分UNIQUEテスト、指標別 $n \ge 3$ 境界テスト |
| **FR-09** | JSON 2パス復元＆計画付きCSV | `SCR-05` | `/export/*`, `/import/*` | 全テーブル | 相互参照往復リストアテスト、CSV列検証 |
| **FR-10/11** | マイ・セオリー＆マルチタイマー | `SCR-06, 07` | `/theories`, `/brews` | `theories`, `theory_evidences`, `brew_actual_pours` | ペア削除CASCADEテスト、保存成功後LSクリアE2E |

---

## 19. 残存リスクと緩和策

1. **家庭内LANでのスマホ利用時のブラウザ制約（Wake Lock非対応）**：
   * *リスク*：PCで起動したサーバーにキッチンのスマホから `http://192.168.x.x:8000` で接続する場合、非HTTPSのためブラウザが `Screen Wake Lock API`（Stage 3タイマー用）を拒否する。
   * *緩和策*：タイマーは `Date.now()` タイムスタンプ差分で経過時間を再計算するため画面一時消灯・復帰でも時刻が狂わず、Wake Lock失敗時は例外を握りつぶして「端末の自動ロック時間を長めに設定してください」と控えめに案内する。
2. **詳細工程を折りたたんだことによる親工程の意図せぬ引き継ぎ**：
   * *リスク*：親抽出に「50℃低温蒸らし」等の詳細工程が入っていたのに、次回フォームで工程欄が閉じていると工程を引き継いだことに気づかない恐れがある。
   * *緩和策*：7.3節に定めた通り、**引き継いだ親（またはレシピ）に詳細工程が存在する場合は、フォーム表示時に計画工程アコーディオンを自動で開いた状態にする**ことで見落としをゼロにする。

---

## 20. 開発者が次に行うべき具体的な作業

実装は一括生成せず、現行v1の稼働とテストを維持したまま、本人が入出力・DB制約・異常系をレビューした小単位（豆バッグ管理等の独立スライスやドメイン純粋関数）からブランチ・PR単位で段階的に進め、独力での説明・変更・デバッグ確認を経て積み上げます。

1. **現行v1環境の保全（所要5分）**
   * ローカルに `coffee_log_web.db` が存在する場合は `coffee_log_v1_archive.db` 等へ別名移動して保管する。
   * 現行 `main` ブランチに記念タグ（例：`git tag legacy-v1.1-experiment`）を付与し、作業ブランチ（例：`feat/v2-pr1-db-foundation`）を作成する。
   * 本仕様書をリポジトリの `docs/v2/spec.md`（または手元の設計正本）として保存する。
2. **PR-1 の実装開始**
   * `app/db.py` のv2 Stage 1スキーマ（4テーブル）・旧DB上書き防止ガード・`Connection.backup()` 整合バックアップ、および `equipment_sets` の2列拡張（`dispersion_label`, `water_label`）とテスト更新から着手する。
