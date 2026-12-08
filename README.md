# Slot Data Analisis

スロットデータを収集して分析するツール
- パチスロ（主にジャグラー系など）の日次データを収集 → 前処理 → DBへ蓄積 → 集計/可視化 →（将来）予測までを一気通貫で行うためのデータ分析プロジェクトです。
- Streamlitで「立ち回り目線」のダッシュボードを作成
- Supabase(PostgreSQL)を中核DBとして運用
- GitHub Actionsで定期更新

---

## できること(概要)

- スクレイピング（Python）
  - 動的サイトも想定（Playwright / undetected-chromedriver 等）
  - 県 → ホール → 機種 → 台番 → 日付のような階層データ取得
  - 取得結果を CSV保存（生データ） し、再現性を確保
 
- 前処理 → DB登録
  - 不要列・記号除去、型変換、正規化
  - 一意制約で重複を防止し、追記運用しやすくする
  - Supabase(PostgreSQL)を基本。必要に応じてローカルSQLiteも併用可
 
- 分析・可視化（Streamlit）
  - ホール / 機種 / 台番でフィルタ
  - 末尾日（day_last: 1日/7日/末尾3など）の傾向集計
  - RB/BB確率、合算、メダル率、勝率などの指標を表示
  - 期間集計（例：過去◯ヶ月）や、単日×複数日の並列表現
 
- 自動化（GitHub Actions）
  - 毎日/毎朝などの定期実行でデータ更新
  - 成果物の整理（artifact削除等）・ログ保存

### 収集ジョブの品質判定と計測

- ホール処理またはDB登録で捕捉したエラーが1件でもある場合、残りの処理とログ保存後にジョブを失敗終了する
- 有効ホールがあるのに確認対象件数が0の場合は、取得元全体の異常としてジョブを失敗終了する
- 全対象がDB登録済みで新規取得対象が0の場合は、正常終了する
- 同じ内容のPlaywrightタイムアウトが連続した場合は、取得元への不要なアクセスを避けるため途中で打ち切る
  - 既定値は5回。`CONSECUTIVE_TIMEOUT_LIMIT`で1以上の整数へ変更できる
- `timing stage=... duration_sec=...`形式で、ホール一覧、ブラウザ起動、ホール、日付、DB確認、前処理、DB登録、全体の所要時間を記録する
 
- （将来）予測
  - XGBoost等で「翌日のRB確率」推定、など
 
---

## 対象機種の追加と手動再取得

- `config/target_models.yaml` の有効な `canonical_name` と `aliases` を照合する。canonical名をaliasesへ重複記載する必要はない。NFKC、空白除去、英字の大文字化、先頭S/L除去で照合し、VとVIは区別する。
- 通常実行は各店舗の `period` 件の日付リンクを確認し、店舗×日付の既存行が10件以上ならスキップする。機種追加時の自動バックフィルはない。
- 承認後の手動再取得は、Actionsの `target_dates` に `YYYY-MM-DD` のカンマ区切り、`force_rescrape` に `true` を指定する。`disable_pre_skip` は `false` のままでよい。全有効店舗・全対象機種が対象となり、既存行もupsert更新する。
- 指定日は店舗トップページの日付リンクに掲載されている必要がある。指定日付だけでは事前スキップを回避できない。未掲載日付を探索する機構はない。

新機種追加時に確認する設定:

| ファイル・処理 | 必要な確認 |
|---|---|
| `config/target_models.yaml` | canonical名、表記揺れalias、有効化 |
| `app/grape_constants.yml` | パーラーディオス下赤塚本店のRB補正、ウイングあすと長町店の差枚補正に使う `grape_contents`（bb/rb/replay/cherryOff）。根拠のある値が必要 |
| `scraper/preprocess_for_db.py` の `MODELS_ALIAS_MAP` | 旧CSV等の直接入力用。通常スクレイピングではcanonical化済みなので重複追加は不要 |
| `config/jagglar_rate.json`、`app/grape_constants.yml` の設定別確率 | 既存分析画面の機種別計算に使う。スクレイピングの通常保存には不要だが、分析対応時に確認 |
| `app/config/constants.py`、`app/utils.py` の `PRIORITY_MODELS` | 既存画面の表示順。取得対象の指定ではない |

2026-10-13時点でマイジャグラーVIの補正定数は既存設定から確定できないため未追加。
通常店舗では元の値を保存できるが、上記2店舗に未定義機種が含まれると、その店舗・日付は前処理で明示的なエラーとなり保存しない。
他機種の定数や推測値を流用しない。全店舗の本番再取得前に補正定数を確定する必要がある。
DB内の `refresh_daily_setting_probabilities` の機種別確率対応は、このリポジトリに定義がないため別途確認する。

本番再取得前に修正反映、対象日付の掲載、補正定数、DBの一意制約（models.name、resultsのhall_id/model_id/unit_no/date）を確認する。
実行後はActionsの成否だけでなく、機種スキップ・前処理除外・DBエラーのログと、機種別・店舗別・日付別の保存件数を照合する。

ローカル回帰テスト: `python -m unittest discover -s tests -v`（外部サイト・本番DBは使用しない）。

## アーキテクチャ（データフロー）

1. **Scraper**：サイトから日次データ取得  
2. **Raw CSV**：加工しない生データとして保存  
3. **Preprocess**：クレンジング・型変換・正規化  
4. **DB（Supabase/PostgreSQL）**：テーブルに登録、集計用Viewも用意  
5. **Analysis/UI（Streamlit）**：フィルタ → 集計 → グラフ/表で表示  
6. **Automation（GitHub Actions）**：定期実行で 1〜5 を回す

---

## 技術スタック

- **Python**：スクレイピング / 前処理 / 分析
- **Playwright / undetected-chromedriver**：動的サイト対策（必要に応じて）
- **pandas**：前処理・集計
- **Supabase (PostgreSQL)**：DB、将来的にAuth/Storage/Functionsも拡張可
- **Streamlit + Altair**：UI・可視化
- **GitHub Actions**：定期実行、CI補助

---

## フォルダ構成

```
C:.
│  .gitignore
│  README.md
│  requirements.txt
│  secret.json
│
├─.venv
├─data
│  ├─csv
│  │      halls.csv
│  ├─db
│  │      minrepo_02.db
│  └─log
│          minrepo.log
├─notebooks
├─scraper
│  │  config.py
│  │  df_clean.py
│  │  df_to_db.py
│  │  halls.yaml
│  │  logger_steup.py
│  │  scraper.py
│  │  scraping_date_page.py
│  │  scraping_hall_page.py
│  │  scraping_model_page.py
│  │  utils.py
│  │
│  └─__pycache__
│
├─trash
│
└─utils
        create_databese.py
```

## Git 基本コマンド

1. 初期設定（最初だけ）

```bash
git config --global user.name "あなたの名前"
git config --global user.email "you@example.com"
```

2. リポジトリの作成と GitHub から取得

```bash
git init
git clone https://github.com/user/repo.git
```

3. ブランチ操作（超重要）

```bash
git branch     # ローカル
git branch -r  # リモート
git branch -a  # 両方
```

```bash
git checkout -b new-branch  # ブランチ作成
git checkout main           # ブランチ切り替え
```

```bash
git branch -d branch-name             # ローカル安全削除
git branch -D branch-name             # ローカル強制削除
git push origin --delete branch-name  # リモート削除
```

1. 変更の確認・コミット・プッシュ

```bash
git status                      # 状態確認
git diff                        # 差分確認
git diff --staged               # 差分確認
git add file.py                 # ファイルをステージング
git add .                       # ファイルをステージングで全部追加
git commit -m "message"         # コミット
git push                        # リモートにプッシュ
git push -u origin branch-name  # 初めてリモートにプッシュ
```

1. pull と fetch（リモート更新取得）
```bash
git pull
git fetch
git fetch --prune # リモートで消されたブランチを削除
```

1. マージと rebase
```bash
# ブランチをマージ（一般的)
git checkout develop
git merge feature/new-feature
# リベース（きれいな履歴にしたい時）
git checkout feature/new-feature
git rebase develop
```

1. 直前のコミット修正・取り消し
```bash
git commit --amend       # 直前のコミットメッセージ修正
git reset --soft HEAD~1  # 直前のコミットを取り消してステージに戻す
git reset --hard HEAD~1  # コミット＆変更ごと消す（危険）
```

1. リモート設定
```bash
git remote -v # リモート一覧
git remote add origin https://github.com/user/repo.git # origin を追加
```

1. その他便利コマンド
■ ログ確認（きれい）
```bash
git log --oneline --graph --decorate --all # ログ確認（きれい）
git reset HEAD file.py   # ステージング取り消し：
git checkout -- file.py  # 作業内容を完全に捨てる：
```

1.  実務フローのまとめ（黄金パターン）
■ ログ確認（きれい）
```bash
# 1. main から新ブランチ作成
git checkout main
git pull
git checkout -b feature/add-x

# 2. 作業 → add → commit → push
git add .
git commit -m "Add X feature"
git push -u origin feature/add-x

# 3. GitHub で PR 作成
# 4. レビュー後 develop にマージ
# 5. ステージング確認 → main にマージ
```


## ローカルのSupabase環境変数（Windows / Python）

このPythonアプリではルートの `.env` を読み込みます（`python-dotenv`）。
Streamlit の `app/fetch_functions.py` と、スクレイパーの `scraper/data_to_supabase.py` の双方で読み込みます。
ローカルの `.env` に書かれた値は、同名のWindows環境変数より優先します。
`.env` が存在しない場合は従来どおり環境変数を使用するため、GitHub ActionsのSecretsを変更する必要はありません。

1. `pip install -r requirements.txt` を実行する。
2. ルートの `.env` に、スロット分析用の `SUPABASE_URL`、`SUPABASE_ANON_KEY`、`SUPABASE_SECRET_KEY` を設定する（`.env.example` を参照）。既存の `SUPABASE_DB_URL` はそのまま残す。
3. `streamlit run app/Slot_Data_Analysis.py` と `python -m scraper.scraper` を従来どおり実行し、動作確認する。
4. 動作確認後に限り、Windowsユーザー環境変数のSupabase関連設定を削除する。

Secret Key / Service Role Key はサーバー側の処理だけに使用し、GitHubにコミットしないでください。
`.env` は `.gitignore` に登録済みです。
