# CLAUDE.md

AIコーディングエージェント向けの開発規約。仕様の詳細は README、実装状況はコードとテストが正本。

## プロジェクト概要

自宅でのコーヒー抽出を「実験」として計画・記録・比較する Web アプリ。

- 技術スタック: Python 3.12+ / FastAPI / Pydantic v2 / SQLite（標準 `sqlite3`）/ Jinja2
- 設計前提: 単一ユーザー・ローカル実行。認証・マルチテナント・クラウド配備は対象外
- DB ファイル: 既定は `coffee_log_web.db`（Git 管理外）。`COFFEE_LOG_DB_PATH` で変更可

## アーキテクチャと責務境界

依存方向は `routers → services → repositories → db` の一方向。逆向きの import を作らない。

| 層 | 場所 | 責務 | 持ってはいけないもの |
|---|---|---|---|
| ルーター | `app/routers/` | HTTP の入出力、ステータスコード変換 | 業務ルール、SQL |
| スキーマ | `app/schemas/` | Pydantic による入出力の検証・形 | DB アクセス |
| サービス | `app/services/` | 業務ルール、トランザクション境界の決定 | SQL 文字列、HTTP 型 |
| ドメイン | `app/domain/` | 純粋な計算・判定（I/O なし） | DB、HTTP、現在時刻の直接取得 |
| リポジトリ | `app/repositories/` | SQL の実行と行の取得 | 業務判断、commit/rollback |
| DB | `app/db.py` | 接続、スキーマ、制約、`transaction()` | 業務ルール |

変更時の厳守事項:

- 整合性の最終防衛線は DB 制約（FK / UNIQUE / CHECK / NOT NULL）。アプリ側の検証を足しても DB 制約は削除・緩和しない
- 接続は `PRAGMA foreign_keys = ON` を前提とする。外す変更をしない
- 複数文の書き込み、および「確認してから更新」する処理は `app.db.transaction()`（`BEGIN IMMEDIATE`）の内側で行う。commit/rollback はこの関数に任せ、リポジトリ層で呼ばない
- SQL の値は必ずプレースホルダ（`?`）で束縛する。f-string で埋め込むのは、モジュール定数の許可リストにある列名・テーブル名か、`?` の列だけ
- 測定値（入力）と派生値（計算結果）は分離する。派生値を DB に保存しない
- スキーマ変更は既存データを壊さない形で行い、対応するテスト（`tests/test_db_schema.py` 等）を同時に更新する

## 検証コマンド

変更を提出する前に、ローカルで次をすべて通す（CI も同じ内容）。

```bash
pip install -r requirements-e2e.txt ruff bandit pip-audit

python -m pytest -q --ignore=tests/e2e        # 単体・API・画面テスト
ruff check .                                   # Lint（設定: pyproject.toml）
ruff format --check .                          # フォーマット確認（直すときは ruff format .）
bandit -c pyproject.toml -r app -ll            # 静的セキュリティ検査（app/ の中・高リスク）
pip-audit -r requirements.txt                  # 依存パッケージの既知脆弱性
```

E2E（ブラウザ走査。初回のみ `python -m playwright install chromium`）:

```bash
export COFFEE_LOG_DB_PATH="$(mktemp -d)/e2e.db"   # 実 DB を使わない
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 &
E2E_BASE_URL=http://127.0.0.1:8001 python -m pytest -q tests/e2e
kill %1
```

Windows で `UnicodeEncodeError (cp932)` によりテストが落ちる場合は、環境変数 `PYTHONUTF8=1` を設定して実行する（アプリ・テストのコードは変更しない）。

## AIエージェントの禁止事項

- DB 制約・テスト・Lint/セキュリティ検査の無断での緩和・削除・スキップ（`skip` / `xfail` / `# noqa` / `# nosec` / 設定の除外追加を含む）。例外が必要なら根拠を明記して人間の承認を得る
- 失敗するテストを通すために、期待値や仕様のほうを書き換えること
- 依頼範囲外の機能追加、新規エンドポイント追加、既存仕様の変更、大規模リファクタリング
- `.env*`、秘密鍵、認証情報、トークンを含むファイルの読取・出力・コミット。リポジトリ外のファイルの読取
- 破壊的な Git 操作: `git push --force`（`--force-with-lease` を含む）、`git reset --hard`、`git clean -f`、履歴の書き換え
- `main` への直接 push と自己マージ。作業は専用ブランチで行い、PR を介する
- ローカル専用設定（`.claude/settings.local.json`）や実 DB（`*.db`）のコミット

## 作業の進め方

- 変更は PR 単位で小さく保ち、各 PR は上記の検証がすべて通る状態で閉じる
- 既存の挙動を変える場合は、先に失敗するテストを書く
- 判断に迷う仕様は推測で実装せず、確認事項として報告する
