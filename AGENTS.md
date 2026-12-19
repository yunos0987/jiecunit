# JiecUnit Rules for AI Agents

JiecUnit は、IEC 61131-3 ST 言語向けの単体テストフレームワークです。コーディング規約・バージョン管理の詳細は [CONTRIBUTING.md](CONTRIBUTING.md) を参照してください。ここには重複して書きません。

## ファイルの形式

- 文字コードは UTF-8 BOM なし、改行コードは LF とする。`.bat` ファイルを追加する場合だけ CRLF とする（現在、`.bat` はない）。
- バッチ処理で文字列を置換するときは、置換元のファイルの文字コードに注意する。
- IEC 61131-3 のキーワードはすべて小文字とする（例: `if` / `var` / `and`）。
- コーディング規約（命名規則・インデント・テストの書き方など）は [CONTRIBUTING.md](CONTRIBUTING.md#コーディング規約) に従う。

## テスト

- 変更後は、リポジトリルートで `python scripts/run_tests.py` を実行し、`All checks passed.` と表示されることを確認する。全ターゲットのコンパイル確認、jier（`jiecc --run`）によるテスト実行、メッセージ引数省略形と `_MSG` 形の展開結果の一致検証（式のテキストの順序を含む）、`test/golden` のゴールデン出力の比較と JUnit 変換の自己テストを一度に行う。
- 失敗の出力やランナーの挙動を変えたときは、`python scripts/check_golden.py --update <ケース>` で期待値を作り直し、`git diff test/golden` で差分が意図どおりか確かめてからコミットする。ケースの 1 行目の `// golden-args:` に書いた引数を jiecc に渡す（`-Wno-error` は jiecc に渡さず、既定の `-Werror` を外す。`--allow-narrowing` と併用する）。新しい挙動には、`test/golden/` にケースを足す（失敗するテストの出力は、`test/test.iec` ではなくゴールデンか `EXPECT_NONFATAL_FAILURE` で確かめる）。期待値は Jiecc 9.10.0（jiepp 1.6.1）以降の出力で作る（今あるケースは、Jiecc 9.12.0 と、jiepp 1.8.0 を同梱する Jiecc 9.14.0 の出力と一致する。9.12.0 で作り直したケース（`failure_formats`・`failure_formats_more`・`failure_formats_no_text`・`test_endings`・`max_tests_too_small`・`max_tests_equal`）のほかは、Jiecc 9.8.0・9.10.0 の出力とも一致する）。Jiecc 9.6.0 以前では、インクルードされたファイルのファイル名や診断のケース（`config_expression_too_large`・`config_max_tests_too_large`・`fail_fast_brief`）と、`--cycle-time` を使うケース（`timer_cycle_time`）が一致しない。Jiecc 9.4.0 の jier は列挙型を実行できないので、`test/test.iec` の実行と `failure_formats_more` も失敗する。
- jiecc は、`--jiecc PATH`、環境変数 `JIECC`、`PATH` 上の `jiecc` の順に探す。
- `jiecc --run` の終了コードはテストの結果を反映する（`JiecUnitMain` が集計の後に `halt` を呼ぶ。全テスト合格なら 0、失敗か登録時の致命的エラーなら 1）。テストの合否は標準出力の集計行から判定し、加えて `jiecc --run` の終了コードが 0 以外なら失敗とする（`scripts/run_tests.py` が行う）。必要な Jiecc は 9.4.0 以降（`src/jiecunit_config.iec` の `{#error}`）。
- `jiecc` の終了コードが 0 でも、標準エラー出力に `error:` の行があれば失敗とみなす。手動でコンパイルや実行をした場合も、この行を確認する。
- マクロ展開の一致検証だけを実行する場合は `python scripts/check_macro_expansion.py` を使う。

## バージョン

- `VERSION` と、`src/jiecunit_config.iec` の 3 個のマクロ（`_JIECUNIT_FULL_VER`・`_JIECUNIT_VER`・`_JIECUNIT_VERSION`）は、リリース時に `release vX.Y.Z` という独立したコミットで更新する。機能追加・修正のコミットでは更新しない。開発中の `develop` は、基本的に奇数の minor にする（リリースの後に `chore: start X.Y.0 development` という独立したコミットで上げる）。手順は [CONTRIBUTING.md](CONTRIBUTING.md#バージョン管理) を参照する。

## 既知の落とし穴

- `//` で始まるコメント行の最初の語が `{#` の場合（例: `//   {#define NAME(...)`）、jiepp はそれをディレクティブとして解釈する。Jiecc 8.0.0（jiepp 1.0.0）ではエラー（PP30）になる。コメントの中にディレクティブの例を書くときは、`{` を付けない（`#define NAME(...)`）。
- jier（`jiecc --run`）は 1 秒に 50 サイクル程度しか実行できない。サイクル数の多いテストやゴールデンは、`SET_TEST_MAX_CYCLES` や `--max-cycles` で短くする。
- jier（`jiecc --run`）は、関数を呼び出す位置より前にその関数が定義されている必要がある。後ろで定義した関数を呼ぶと `UNDEFINED_SYMBOL` になる。定義の順序を入れ替えて対処する。前方宣言は、PLC メーカーの環境が対応していないので使わない。
- Jiecc 9.2.0 以降では、POU の本体直下に ST の文を `{st}` / `{end}` なしで書く。POU の見出し（名前・戻り型など）の直後の行が `(`、`[`、`+`、`-`、文字列リテラルで始まる文だと、見出しの続きとして読まれる。その場合は、見出しの末尾に `;` を付ける。
- POU の本体直下では、宣言は書いた位置から有効になる。文の後ろで `var` を宣言した変数を、その文より前で使うと `UNDEFINED_SYMBOL` になる。pragma、`var` ブロック、入れ子の定義は、文のまとまりの区切りになる。
- `(*{doc ...}*)` プラグマの中にアポストロフィ（`'`）を書くと、jiepp が警告（PP29）を出す。アポストロフィを使わない言い回しにするか、`$27` と書く。
- 関数形式マクロの本体に書いた doc プラグマ（`(*${doc ...$}*)`）の中では、マクロの仮引数が置換されない。型名などを doc の文面に入れたくても入らないので、仮引数に依存しない文面にする（例: `src/jiectest_validate_common.iec`）。
- 関数形式マクロの仮引数名は、本体の名前付き引数の左辺（`name:=` の `name`）も置き換える。仮引数名は、本体で使う引数名と重ならない名前（末尾に `_` を付けるなど）にする。
- 実引数は、別のマクロに渡すと先に展開される。そのため、入れ子のマクロの中で `@x` を使うと、ソースどおりの式ではなく展開後のテキストになる。ソースどおりの式が要るときは、利用者が呼ぶマクロ自身で `@` を使う（`jiecunit.iec` の `_JIECUNIT_TEXT(@arg)`）。
- `{#error}` の本文の中のマクロ名は展開される。`{#error}` の文面には、マクロ名を書かない。doc プラグマ（`(*{doc ...}*)`）の中のマクロ名も展開され、出力した XML の説明に値が入る（`JIECUNIT_FILTER` が `''`、`JIECUNIT_BRIEF` が `1` になる）。doc の文面には、値で意味が変わるマクロ名を書かない（`MAX_TESTS` のように、その構成の値になってよいものは書いてよい）。CODESYS では `time` と `TIME` が `ltime` に定義される（`sys/sys_conv.iec`）ので、doc に英語の time（compile time・every time など）を書くと `ltime` になる。duration・when・whenever などで言い換える。
- ST の `and` / `or` は短絡評価しない。`(i < n) and (a[i] = b[i])` のような条件は、範囲外の要素を読む。ループの中の `if` と `exit` で書く。
- 配列の宣言で、上限にマクロの式を書く（`array[0..N - 1]`）と、XML に式のまま（`upper="8-1"`）出る。要素数で書く（`array[N]`）と数値（`upper="7"`）になる。jier はどちらも実行できるので、テストでは気付かない。
- 配列の添字に定数の式を書く（`rows[CONSOLE_MAX_ROWS - 1]`、展開すると `rows[1024 - 1]`）と、Sysmac Studio は先頭の数値だけを見て範囲外のエラーにする（Sysmac Studio の不具合）。添字は変数に入れてから使う（`last_row := CONSOLE_MAX_ROWS - 1; rows[last_row]`）。
- Sysmac Studio は、XML を既存のプロジェクトに取り込んでも、前の版にあった変数を削除しない。変数を減らした版を確かめるとき（メモリ使用状況など）は、新しいプロジェクトに取り込む。メモリ使用状況の「詳細表示」で、プログラムごとの変数の数と大きさを確かめられる（合計に外部変数は二重計上されない）。
- Sysmac Studio は、文字列リテラルを、それより短い `string[N]` の入力に渡すとビルドエラーにする（「文字列リテラルが長すぎます」「STRING から STRING に変換できません」）。式のテキスト（`@arg`）を受ける入力は `string[EXPRESSION_MAX_SIZE]`（既定は `STRING_MAX_SIZE`）にする。jier は Jiecc 9.10.0 から、`string[N]` に入らない文字列リテラル（変数の値も）をエラーにする（9.8.0 以前は検査しない）。`string[N]` の戻り値に固定の文言を入れるときは、`left` で N - 1 文字に切る（`src/jiecunit_jiectest.iec` の `JiecTest_testname`）。
- OMRON の `string[N]` は終端を含むので、N - 1 バイトしか入らない。1 文字用の変数でも余裕を持たせる（`sys/sys.iec` の `jiec_quote`）。jier は N 文字まで入れる（N - 1 文字を超えても検査しない）。
- jier の `time_to_usec_dint` は、DINT の範囲（約 ±35 分 47 秒）を超えると、黙って上限・下限の値を返す。1 マイクロ秒未満は切り捨てる。1 秒未満に分けてから渡す（`sys/sys_conv.iec` の `time_to_literal`）。jier に `time_to_lint` などの変換は無い。TIME と数値の乗除は jier では動くが、PLC メーカーのツールでは通らないので使わない。Sysmac Studio は TIME の `+`・`-` も受け付けない（`ADD_TIME`・`SUB_TIME` を使う。`sys/sys_conv.iec` の `jiec_add_time`・`jiec_sub_time`）。比較は使える。
- Sysmac Studio の文字列関数（`MID` など）の位置・長さは UINT で、DINT の変数を渡すとビルドエラーになる（`sys/sys.iec` の `_jiec_to_strpos`）。
- jier の `abs()` は、NaN に 0.0 を返す。`0.0 / 0.0` は DIVISION_BY_ZERO で止まる（NaN は `inf - inf` で作る）。NaN の判定には `x <> x` を使う。
- jiepp（1.2.0 / 1.4.0）の `{#if}` で `X and (...)` や `defined(X) and (...)` と書くと、`X` が未定義のとき型エラー（PP50）になる。`{#ifdef X}` か、`defined(X) && (...)`（jiepp 1.4.0 = Jiecc 9.4.0 以降で使える。`and` ではなく `&&`）を使う。
