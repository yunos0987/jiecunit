# 変更履歴 / Changelog

5.0.0 以降の変更を記録します。それ以前の変更は、Git の履歴と GitHub の Pull Request（https://github.com/yunos0987/jiecunit）を参照してください。

## 9.0.0 (2026-12-19)

### 互換性に影響する変更 / Breaking changes

- 1 文字の入力と変数の名前を改名しました。CONTRIBUTING.md の命名規則（キーエンス・三菱の環境の制約で、アルファベット 1 文字の名前を使わない）に合わせるためです。KV Studio で 1 文字の名前が実際に拒まれるかは確かめていません。名前付きの引数（`s:=`・`a:=` など）で呼んでいる場合は、新しい名前に書き換えてください。位置で渡す呼び出しは変わりません（JiecUnit の中の呼び出しは、`JiecTest_almostEquals` のほかは位置で渡しています）。
  - `sys/sys.iec` の `jiec_quote` の入力 `s` を `source_text` に、`jiec_wildcard_match` の入力 `s` を `text_str` にしました。JiecLib の `src/sys.iec` と同じ名前です。
  - `src/jiectest_validate_ulp.iec` の `JiecTest_almostEquals` の入力 `a`・`b` を `first_value`・`second_value` に、`JiecTest_pow2` の入力 `n` を `exponent` にしました。両方の関数の内部の変数（`x`・`y`・`m`・`i`・`k`）も改名しました。
- `sys/sys.iec` のマクロ `inc(v)`・`dec(v)` を削除しました。利用者の変数や POU の名前と重なりうるためです。JiecUnit の中では `v := v + 1` / `v := v - 1` と書きます。テストで使っている場合は、同じように書き換えてください。
- `_JIEC_TESTNAMES_LIST_` に書けるテストの数を、`MAX_TESTS` - 1 個（`MAX_TESTS` の上限 512 では 511 個）までにしました。`MAX_TESTS` と同じ数を書くと、前処理のエラーになります（`JiecUnit: _JIEC_TESTNAMES_LIST_ must have fewer names than MAX_TESTS.`）。同じ数だと、`_JIECTESTNAMES_` の初期値の残りを埋める `(MAX_TESTS - n)('')` の繰り返しが 0 になり（XML では `repetitionValue="0"`）、jier は受け付けますが、PLC メーカーのツールは受け付けないと考えられるためです（確かめてはいません）。配列の大きさと変数の名前は変わりません。ゴールデンのケース `test/golden/max_tests_equal.iec` を足しました。
- 定義の数と照合した `_JIEC_TESTNAMES_LIST_` より後ろに `TEST_S` / `TEST_M` を書くと、前処理のエラーになります（`JiecUnit: a TEST_S/TEST_M is defined after DEFINE_CONFIGURATION(_JIEC_TESTNAMES_LIST_(...)) ...`）。これまでは照合が一覧の時点で終わるため、後ろのテストは黙って実行されず、全テスト合格・終了コード 0 になっていました。一覧をすべての定義の後ろへ移してください。一覧をすべての定義より前に書く 7.x までの形は、これまでどおり照合なしで動きます。`JIECUNIT_NO_TEST_COUNT_CHECK` でこの検査も止まります。ゴールデンのケース `test/golden/count_defined_after_list.iec` を足しました。

### 新機能 / New features

- KEYENCE でも `EXPECT_EQ_TIME`・`EXPECT_NE_TIME`・`EXPECT_EQ_ARRAY_TIME` と、それぞれの `ASSERT_*` を使えるようにしました。これまでは、TIME の `LT`/`LE`/`GE`/`GT` は使えるのに、`EQ`/`NE` だけ前処理のエラーにしていました。MITSUBISHI では、これまでどおり使えません（`time_to_literal` が無いため）。KV Studio での確認はしていません（jiecc の変換で確認）。

### 動作の変更 / Behavior changes

- `jiec_quote`（`sys/sys.iec`）は、復帰・改行・タブ・改ページ以外の制御文字（コード 1〜31 と 127）を、`$` と 2 桁の 16 進数で書くようにしました（エスケープ文字は `$1B`）。これまでは、その文字をそのまま入れていたため、結果が ST のリテラルとして正しくなく、`EXPECT_EQ_STRING` などの失敗メッセージにも制御文字がそのまま出ていました。結果が収まらないときの切り方は変わらず、エスケープの途中では切りません。失敗メッセージの値の表示が変わります。テストの合否は変わりません。コード 0 の文字は、これまでどおりそのまま入れます。

### 不具合の修正 / Bug fixes

- `EXPECT_EQ_ARRAY_*`・`EXPECT_NEAR_ARRAY` と、それぞれの `ASSERT_*` は、失敗を報告するときに、配列の式のテキストに添字を付けた `<配列>[<添字>]` が `EXPRESSION_MAX_SIZE` より長いと、Jiecc 9.10.0 の jier の実行を止めていました（`-D EXPRESSION_MAX_SIZE=16` で 14 文字の配列の名前など）。`JiecTest_indexedText`（`src/jiectest_validate_str.iec`）は、そのテキストを `EXPRESSION_MAX_SIZE` - 1 文字に切って返します（OMRON の終端の分）。ゴールデンのケース `test/golden/long_strings.iec` に確認を足しました。
- `JiecTest_activate`・`JiecTest_deactivate`・`JiecTest_requestTearDown`・`JiecTest_endTearDown`・`JiecTest_setMaxCycles`・`JiecTest_abort`・`JiecTest_beginNoFatalFailure`（`src/jiecunit_jiectest.iec`）が、doc（`Always returns true.`）に反して false を返していました。true を返します。JiecUnit の中では戻り値を使っていないので、テストの動作は変わりません。
- 戻り値の型が無い 10 個の関数（`JiecTest_beginTest`・`JiecTest_print`・`JiecTest_printNearFailure` など）の doc から、`@return Always returns true.` を消しました。
- CODESYS 向けの XML で、doc の英語の time が `ltime` になっていました（`sys/sys_conv.iec` が CODESYS で `time` を `ltime` に定義するため。「given at compile ltime」など 7 か所。`samples/sample_pous.iec` を含む）。言い換えました。
- `jiec_time_quotient`（`sys/sys_conv.iec`）は、`unit` が 0 のとき最大値（2147483647）を返し、負のとき TIME の範囲を超える計算をしていました。`unit` が 0 以下なら 0 を返します（`jiec_time_remainder` は、そのとき `value` をそのまま返します）。
- `scripts/jiecunit_to_junit.py` は、`-o` なしで標準出力に書くとき、日本語版 Windows では cp932 で書いていました。XML 宣言の UTF-8 と食い違い、cp932 にない文字（`µ` など）があると UnicodeEncodeError で止まっていました。標準出力にも UTF-8・LF で書きます。`-o` のファイルに書けないときは、トレースバックではなく終了コード 2 にします。
- `scripts/run_tests.py --junit-dir` は、ファイル名が同じでディレクトリの違うスイート（`a/test.iec` と `b/test.iec`）を一緒に渡すと、JUnit の XML を同じ `test.xml` に書き、後のスイートが前のスイートの結果を上書きしていました。コンパイルの出力と同じく、そのようなスイートはパスから作った名前（`a__test.xml`・`b__test.xml`）で書きます。名前が重ならないスイートのファイル名は変わりません。パスから作った名前が別のスイートのファイル名と同じになるとき（`a/test.iec`・`b/test.iec` と一緒に `a__test.iec` を渡したとき）は、コンパイルの出力も JUnit の XML も、パスから作った側の名前に `__2`・`__3`…を付けます（`a__test__2`）。これまでは同じ名前になり、上書きしていました。

### その他 / Other

- `scripts/check_golden.py` の自己テスト（`run_tests.py` のゴールデンの段で実行）は、マシンに負荷があると上限の 8 秒を超えて失敗することがありました。後片付けの時間を測定から外し、上限をタイムアウトの処理の最大時間に合わせました（タイムアウトが効かない場合の 60 秒とは区別できます）。
- CI の改行の検査は、AGENTS.md のとおり `.bat` の CRLF を許します（今は `.bat` はありません）。
- `scripts/run_tests.py`・`scripts/check_macro_expansion.py` は、jiecc がタイムアウトしたとき、jiecc だけを止めていました。jiecc が起動した jiecc・jiepp が出力のパイプを握ったままだと、出力を読み終えるまで（実行が終わるまで）戻りませんでした（`subprocess.run(timeout=5)` で 12.6 秒）。プロセスの木ごと止めます（`scripts/check_golden.py` の仕組みを `scripts/jiecc_common.py` の `popen`・`kill_tree`・`communicate`・`run` に移して共有しました）。`check_macro_expansion.py` に `--timeout`（既定 300 秒。jiecc の呼び出しごと）を足し、`run_tests.py` は自分の `--timeout` を渡します。`run_tests.py` が走らせる自己テストにもタイムアウト（120 秒）を付けました。プロセスの木ごと止まる確認は、`jiecc_common.py --self-test` に移しました。
- テストを足し、直しました。`test_jiectest_validate_lt/le/ge/gt.iec` のマクロのテストに全型の `EXPECT_*`・`ASSERT_*`、`jiec_time_quotient` の `unit` が 0・負のとき、KEYENCE の `EQ`/`NE` の TIME。`NEAR`・`NEAR_REL` の境界のテストは、浮動小数の誤差に頼らない値（2 進で正確に表せる値）にしました。テストに CONTRIBUTING.md の Fact・Arrange/Act/Assert のコメントを足し、1 文字の変数名を改名しました（ゴールデン 4 件の期待値は、式のテキストの名前だけが変わります）。何も確かめていない `EXPECT_EQ_BOOL(1=2, 3=4)` を消しました。
- CONTRIBUTING.md・AGENTS.md に、開発中の `develop` のバージョンを基本的に奇数の minor にする運用（`chore: start X.Y.0 development`）を書きました。
- jiepp 1.8.0 を同梱する Jiecc 9.14.0（Windows）で、`scripts/run_tests.py` のすべての検査が通ることを確かめました。JiecUnit 8.4.0 も、Jiecc 9.14.0 で使えます（Rungiec と JiecLib のテストを JiecUnit 8.4.0 のまま Jiecc 9.14.0 で実行して確かめました）。
- CODESYS で `bool_to_string` が `'TRUE'`/`'FALSE'` を返す（ほかのターゲットは小文字）のは、メーカーの実装に合わせているためです。その理由を `sys/sys_conv.iec` に書きました。
- `test/test_sys_conv.iec` の `test_lreal_to_string` の指数表記の期待値を、Jiecc 9.10.0 より新しい版では `1.0e+16`・`1.0e-05`・`1.0e+101` にしました。Jiecc 9.12.0 の jier の `lreal_to_string` は、指数表記にも小数点を付けるためです。9.10.0 以前の期待値（`1e+16` など）は変わりません。

## 8.4.0 (2026-12-06)

### 動作の変更 / Behavior changes

- Jiecc 9.10.0 の jier（`jiecc --run`）でテストを実行するには、JiecUnit 8.4.0 以降が要ります。JiecUnit 8.2.0 以前は、Jiecc 9.10.0 の jier では `sys/sys_conv.iec` の `bool_to_string` が `DUPLICATE_SYMBOL` になり、実行できません（下の「その他」）。長い文字列でも止まります（下の「不具合の修正」）。
- `EXPECT_NEAR`・`EXPECT_NEAR_REL`（`JiecTest_validateNEAR`・`JiecTest_validateNEARREL`）と、それぞれの `ASSERT_*` は、許容誤差が NaN のとき、値が等しくても失敗にして false を返すようにしました。以前は値が等しいと成功にしていました。8.2.0 で README に書いた「NaN の許容誤差の結果は実装依存」を、この動作の説明に置き換えました。関数の説明にも、負または NaN の許容誤差が失敗になることを書きました。
- `jiec_quote`（`sys/sys.iec`）は、復帰（CR）・改行（LF）・タブ・改ページを `$R`・`$L`・`$T`・`$P` で書き、クォートした結果が収まるとき（`STRING_MAX_SIZE` - 1 文字以下）は切らずに返すようにしました。これまでは、その文字をそのまま入れ、収まる文字列でも `...` の分の余白を常に取って切っていました。`EXPECT_EQ_STRING` などの失敗メッセージの値の表示が変わります（改行を含む値が 1 行で出る、上限に近い長さの値が切られない）。テストの合否は変わりません。
- `JiecTest_enterTest` は、`skip_remaining` が true のとき（FAIL_FAST で残りのテストをスキップするとき）、テストをスキップにして非活性にし、false を返します。テストの見出し（`TEST_S` などのマクロ）は、`JiecTest_enterTest` の後でテストが非活性なら戻ります。テストの見出しを手で書いて `JiecTest_enterTest` を呼んでいる場合は、同じ判定を足さないと、FAIL_FAST でスキップしたテストの本体が実行されます。

### 新機能 / New features

- フィルタを追加しました（Google Test の `--gtest_filter`）。`-D "JIECUNIT_FILTER='Suite.*-Suite.slow'"` で、実行するテストを選びます。形式は Google Test と同じ（`:` 区切りのパターン、`*`・`?`、`-` の後ろは除外）で、プログラム名と照合し、`.` は `_` に一致します。実行の初めに `Note: JiecUnit filter = ...` と出し、`Running N tests.` と集計は選んだテストの数になります。1 件も選ばれないときは `Fatal error: the filter '...' matches none of the N tests.` で失敗します（Google Test と違います）。PLC では、`g_jiectest.test_filter` を書き換えて `g_jiecunit_rerun` を true にすると、ダウンロードし直さずに選ぶテストを変えられます。フィルタの長さは `JIECUNIT_FILTER_MAX_SIZE`（既定 128。OMRON では終端を含むので 127 文字）までです。
- 簡潔な出力を追加しました（Google Test の `--gtest_brief`）。`-D JIECUNIT_BRIEF` で、成功したテストの `[ RUN    ]`・`[     OK ]` の行を出しません。PLC の `g_console` の行を節約できます。失敗・スキップの詳細と結果行、`[  ERROR ]`、`JIECUNIT_LOG`、集計は出します。実行の初めに `Note: JiecUnit brief output (JIECUNIT_BRIEF): ...` と出します。`scripts/jiecunit_to_junit.py` は、この出力を変換せず、`(run)` のエラーにします（終了コード 1。ランナーの `[  ERROR ]` の行とコンソールの警告は、そのエラーに入れます）。
- 最初の失敗で止める指定を追加しました（Google Test の `--gtest_fail_fast`）。`-D JIECUNIT_FAIL_FAST` で、テストが失敗したら `Note: JIECUNIT_FAIL_FAST: the remaining N tests are skipped.` と出し、残りのテストを SetUp・本体・TearDown を実行せずにスキップとして報告します（`[ RUN    ]` と `[ SKIPPED]`。理由の行は出しません）。
- `=` で比べられる型なら型を問わない `EXPECT_EQ(expected, actual)`・`ASSERT_EQ` を追加しました。`(expected) = (actual)` で比べるので、列挙型など `EXPECT_EQ_<T>` の無い型に使えます。失敗では `Expected equality of these values:` と 2 つの式のテキストを出し、値は出しません（ST に任意の型の値を文字列にする手段が無いため。`JIECUNIT_NO_EXPRESSION_TEXT` では `(expected)`・`(actual)`）。検証関数 `JiecTest_validateEQ` を `src/jiectest_validate_bool.iec` に追加しました。

### 不具合の修正 / Bug fixes

- `scripts/run_tests.py` は、別のディレクトリにある同名のスイート（`a/test.iec` と `b/test.iec` など）のコンパイル結果を同じファイルに並列に書いていました。別のファイル（`a__test.<ターゲット>.xml`）に書きます。同名のスイートがないときのファイル名は変わりません。
- `scripts/check_golden.py` は、タイムアウトしたケースで jiecc だけを終了させていたため、jiepp などの子プロセスが出力を握ったままだと、タイムアウトを過ぎても止まらず、Ctrl-C も効きませんでした。子プロセスも含めて終了させ（Windows は `taskkill /T`、POSIX はプロセスグループ。POSIX は未確認）、出力の待ち時間に上限（5 秒）を付けました。`run_tests.py` と `check_golden.py` に `--self-test` を追加し、`run_tests.py` のゴールデンの段で実行します。
- `jiec_time_remainder`（`sys/sys_conv.iec`）は、単位を 2 倍ずつ大きくする回数に DINT の範囲の上限を付けていたため、小さい単位でとても遅くなっていました（`jiec_time_remainder(T#1d, T#0.000001ms)` は jier で 200 秒以内に終わりませんでした）。上限を外しました。結果は変わりません。
- `time_to_literal`（`sys/sys_conv.iec`）は、TIME の最小値（-2^63 ns）の符号を反転する計算で TIME の範囲を超えていました。先に 1 日を取り出してから反転します。jier の TIME はあふれないので、jier ではこれまでも正しい結果でした（PLC では確かめていません）。
- `samples/sample.iec` のテスト `test_RunningMean`・`RunningMeanFixture.follows_the_samples` が、PLC で再実行（`g_jiecunit_rerun`）すると失敗していました。テストプログラムの変数の FB のインスタンスが、前の実行の値を保っていたためです。`samples/sample_pous.iec` の `RunningMean` に入力 `reset` を加え、テストは最初のサイクルで `reset:=true` で呼びます。再実行を確かめるゴールデンのケース `test/golden/sample_rerun.iec` を追加しました。
- Jiecc 9.10.0 の jier は、文字列を、宣言した長さより長いまま変数や入力に入れると、エラーで実行を止めます（Jiecc 9.8.0 までの jier は、黙って切っていました）。JiecUnit がこれに当たる次の場合を直し、jier では切って続けるようにしました。PLC 向けの出力は、`JiecTest_testname` と `JiecTest_pushTrace` のほかは変わりません。
  - `SCOPED_TRACE` の文字列が `JIECUNIT_TRACE_TEXT_MAX_SIZE`（既定 128）か `EXPRESSION_MAX_SIZE` より長いとき。`JIECUNIT_TRACE_TEXT_MAX_SIZE` - 1 文字に切って保持します（OMRON の終端の分）。
  - 失敗のメッセージの行（`jiec_concat` の結果）が `STRING_MAX_SIZE` より長いとき（`EXPECT_EQ_STRING` の長い値など）と、コンソールの 1 行が `CONSOLE_MAX_COLS` より長いとき。
  - `JiecTest_testname` が範囲外の添字で返す文言 `!No available tests!`（20 文字）が、`TESTNAME_MAX_SIZE` に入らないとき。`TESTNAME_MAX_SIZE` - 1 文字に切って返します。
  - 確かめるゴールデンのケース `test/golden/long_strings.iec` を追加し、`test/golden/config_overrides.iec` に `JiecTest_testname` の確認を足しました。

### ドキュメント / Documentation

- README に「自分のプロジェクトで使う」の節を追加しました（プロジェクトの構成の例、jier での実行の `-I`・相対パス・終了コード、グローバル変数は `DEFINE_CONFIGURATION` の引数に 1 行に 1 つ書くこと、テスト名とほかの POU の名前の衝突）。
- README に「タイマを使うテスト」の節を追加しました（jier の `--cycle-time`（Jiecc 9.8.0）でタイマが切れるサイクルを毎回同じにする方法、PLC で出力を待って確かめる書き方）。ゴールデンのケース `test/golden/timer_cycle_time.iec` を追加しました。
- README の再実行の説明に、テストプログラムの FB のインスタンスとグローバル変数も初期化されないことと、最初のサイクルで初期化する書き方を加えました。
- README に「よくあるエラー」の節（jier で出る主なエラーの文面と原因の表）を追加しました。`src/jiecunit_core.iec` の、構成が無いときにエラーになる行の前に、その意味のコメントを加えました。

### その他 / Other

- `JiecTest_t` にフィールド `test_filter`・`skip_remaining` を追加しました。グローバル変数は増やしていないので、構成を手で書いている場合も変更は要りません。
- jier（`jiecc --run`）では、Jiecc 9.8.0 より新しい版のとき、`sys/sys_conv.iec` の `bool_to_string`・`uint_to_uint`・`udint_to_udint` を定義せず、jier の標準 POU を使います。9.8.0 より後の jier（Jiecc 9.10.0 で確認）は、標準 POU と同じ名前の定義を `DUPLICATE_SYMBOL` にし、`bool_to_string` は JiecUnit と同じ `'true'`・`'false'` を返します。Jiecc 9.8.0 と、PLC のターゲットでは、従来どおり JiecUnit が定義します。
- `sys/sys.iec` に `jiec_wildcard_match`（`*`・`?` のワイルドカードの照合）、`src/jiecunit_jiectest.iec` に `JiecTest_splitFilter`・`JiecTest_matchesSplitFilter`・`JiecTest_matchesFilter`・`JiecTest_matchesPatterns` を追加しました。

## 8.2.0 (2026-11-28)

### 動作の変更 / Behavior changes

- `EXPECT_NEAR_REL`・`ASSERT_NEAR_REL` を、Google Test で相対誤差を書くときの形 `EXPECT_NEAR(a, b, rel_error * max(|a|, |b|))` と同じ判定にしました。これまでは、差と許容値がどちらも有限のときだけ近いとみなしていました。無限大の扱いが `EXPECT_NEAR` と同じになり、`EXPECT_NEAR_REL(inf, 1.0, 0.1)`・`EXPECT_NEAR_REL(inf, -inf, 0.1)`・`EXPECT_NEAR_REL(1.0, 2.0, inf)`・`EXPECT_NEAR_REL(1.0e308, -1.0e308, 2.0)`（許容値があふれて無限大）が、失敗から成功に変わります。これまで成功していた判定は、成功のままです。README に、許容誤差に NaN を渡したときの結果は実装依存であることを書きました。`test/` に、`EXPECT_NEAR_REL` の NaN・無限大・片方が 0・負の値での倍率・あふれのテストを追加しました。
- `sys/sys_conv.iec` から、どこからも使われていなかった定義を削除しました。KEYENCE の `int_to_word`・`uint_to_word`・`word_to_int`・`word_to_uint`・`dint_to_dword`・`udint_to_dword`・`dword_to_dint`・`dword_to_udint` と、KEYENCE・MITSUBISHI の `date_to_string`・`tod_to_string`・`dt_to_string`（`'Unsupported'` を返すだけ。この 2 ターゲットでは DATE/TOD/DT の検証関数を生成しないので、展開されることはありませんでした）です。README は `sys/` を「JiecUnitの動作に必要な補助的コード」と説明しており、削除した定義は公開の機能として書いていません。JiecUnit の外でこれらを使っていた場合は、未定義になります。

### 不具合の修正 / Bug fixes

- `Console_initialize`・`Console_print` が、doc（`Always returns true.`）に反して false を返していました。true を返します。
- `jiec_time_remainder` に 0 以下の単位を渡すと、終わらずに回り続けていました（`jiec_time_quotient` は 2147483647 で打ち切ります）。値をそのまま返します。
- `scripts/run_tests.py --targets ,` のように対象を空にすると、何もコンパイルせずに `All checks passed.` と出していました。使い方の誤り（終了コード 2）にしました。タイムアウトの後に JUnit XML を書けなかったことも、詳細に含めます。
- `scripts/jiecunit_to_junit.py` は、読めない入力ファイルを渡すとトレースバックで終わっていました。メッセージを出して終了コード 2 を返します。
- `scripts/check_macro_expansion.py` は、jiecc の出力をロケールの文字コード（Windows では cp932）で読んでいました。UTF-8 で読みます。
- `scripts/run_tests.py` は、出力のどこかに ` error: ` があればエラーとみなしていたため、失敗のメッセージにその文字列を含むテストを、エラーとして失敗にしていました。jiecc のエラー行（`<ファイル>:<行>.<列>: error: ...`、ファイルの無いエラーの `:0.0: error: ...`、引数の誤りの `jiecc.exe: error: ...`）だけをエラーとみなします。行頭が空白の行と、ファイル名の部分に引用符か `: ` を含む行（失敗のメッセージの `    Which is: 'a.iec:1.0: error: x'` など）は、エラーとみなしません。
- `scripts/run_tests.py` は、相対パスの `--jiecc`（または `JIECC`。拡張子を省いた `tools/jiecc` なども）を、リポジトリのルート以外から実行したときに見つけられず、トレースバックで終わっていました（jiecc をリポジトリのルートで起動するため）。絶対パスにしてから jiecc を起動します。

### その他 / Other

- `scripts/check_golden.py` は、ケースを最大 `--jobs`（既定・上限 4。`scripts/run_tests.py` と同じ）個ずつ並列に実行し、結果はケースの順に出します。`scripts/run_tests.py` 全体の所要時間が、Windows で 3 分 46 秒から約 1 分 55 秒になりました。1 つのケースで予期しない例外が出ても、そのケースの失敗として報告し、ほかのケースの結果を隠しません。Ctrl-C を押すと、実行中の jiecc を止めて終わります（実行中のケースの終了を待ちません）。
- README の誤りを直しました。`LT`/`LE`/`GE`/`GT` には `BOOL` とビット列の型（`BYTE` `WORD` `DWORD` `LWORD` `BIT32` `BIT64`）がありません（アサーションの表、`<T>` の一覧、ターゲットごとの対応表）。`check` ディレクトリは git の管理外です（GitHub 上でリンクが切れていました）。`docs` ディレクトリは画像だけです。コンソールの行バッファが一巡したときの警告は、jier では `JIECUNIT_JIER_CONSOLE_WARNING` を定義したときだけ出します。
- CONTRIBUTING.md のテストの例で、`mean` を `samples/sample_pous.iec` の定義どおり `mean(配列, 要素数)` と呼ぶようにしました。
- `src/jiecunit_core.iec` の中身の無い `{#if}`/`{#endif}` 14 組を削除し、`_VALIDATE_{LT,LE,GE,GT}_DT_MSG` の仮引数名をほかのマクロとそろえました。`jiecunit.iec` の `EXPECT_STR_CONTAINS` のコメントを定義の直前へ移しました。
- `scripts/generate_macros.py` の docstring とコメントの古いマクロ名（`_JIEC_STR_*`・`_JIEC_BIND_*`）を直し、`--max` を上げても `src/jiecunit_config.iec` の上限（512）は変わらないことを書きました。`src/jiecunit_macros.iec` を作り直しました（コメント 1 行）。
- `test/` で、KEYENCE でも生成される TIME の大小比較を、KEYENCE のコンパイルでも確かめます。`EXPECT_NEAR` の負の許容誤差の扱いを、実装と逆のコメントとコメントアウトされた行から、失敗することを確かめるテストに置き換えました。書きかけの TODO コメントを削除しました。`jiec_time_remainder` の 0 の単位のテストを追加しました。
- doc をそろえました。検証関数の `die` に `Default: true` を書き（eq・ne・大小比較・`JiecTest_endFailure`）、`JiecTest_validateSTR_CONTAINS` の `haystack_text`・`needle_text` を「The source text of ...」にしました。MITSUBISHI の `time_to_literal` の `TODO` を、定義しない理由の説明に置き換えました。MITSUBISHI では、`test/test_sys_conv.iec` の `test_time_to_literal` をスキップします（`sys/sys_conv.iec` が MITSUBISHI に定義しない `time_to_literal`・`jiec_time_quotient`・`jiec_time_remainder` を呼んでいたため）。`sys/sys.iec` の `_PROLOGUE_OF_FUNCTION_` の字下げをタブにしました。
- jiecc の探索・エラー行の判定・並列数の上限を `scripts/jiecc_common.py` にまとめ、3 つのスクリプトで重複していた実装（`scripts/check_golden.py` だけ少し違っていました）を置き換えました。エラー行の判定は `python scripts/jiecc_common.py --self-test` で確かめます（`scripts/run_tests.py` の golden フェーズで実行するので、CI でも実行されます）。`scripts/run_tests.py` は JUnit 変換を通常の import で読み込みます。
- `scripts/check_macro_expansion.py` は、`jiecunit.iec` の公開アサーション（`EXPECT_*`・`ASSERT_*`・`FAIL`・`ADD_FAILURE`）がすべて検査の対象か、メッセージ引数を取らないものとして理由付きで載っているかを確かめます。新しいアサーションを検査の一覧に足し忘れると失敗します。一覧にあって定義の無い名前も失敗にします。
- `scripts/run_tests.py` の `--max-cycles` と README に、jier は 1 秒に 50 サイクル程度なので、既定の 100000 サイクルは約 33 分かかり、止まらない実行は実際には先に `--timeout`（既定 600 秒）で打ち切られることを注記しました。
- `test/` に、大小比較の FLOAT（REAL）の検証関数と `EXPECT_GT_REAL`・`EXPECT_GT_FLOAT`、NaN との比較（どれも偽）と無限大の比較、`EXPECT_NEAR` の NaN・無限大（Google Test と同じく、同じ符号の無限大は許容誤差 0 でも近く、ほかの無限大は許容誤差が無限大のときだけ近い）・`0.0` と `-0.0`・負の許容誤差のテストを追加しました。
- `test/test_sys_conv.iec` の `test_lreal_to_string` は、常にスキップしていました（出力の形が PLC メーカーごとに違うため）。jier では、出力の形（値が元に戻る最短の桁数。1e16 以上と 1e-4 未満は指数表記）と、`string_to_lreal` で値が元に戻ることを確かめます。ほかのターゲットではスキップのままです。jier の `string_to_lreal` は小数点の無い指数表記（`lreal_to_string` が出す `1e+16` など）を読めず、エラーにせず 0.0 を返すので、元に戻るテストには小数点の付く値だけを使います。
- CI のテストジョブは、手元と同じ `python scripts/run_tests.py` を 1 ステップで実行し、jier によるテスト実行とゴールデン出力の比較も必須にしました（これまでは任意で、失敗しても警告だけでした。任意にしてから一度も失敗していません）。CI とローカルで検査の一覧が分かれていたため、JUnit 変換の自己テスト（`scripts/jiecunit_to_junit.py --self-test`）はこれまで CI で一度も実行されていませんでした（`scripts/run_tests.py` の golden フェーズでしか実行せず、CI は `--compile-only`・`--run-only` を使っていたため）。今は `scripts/run_tests.py` の golden フェーズとして CI でも実行します。ジョブは 30 分で打ち切ります。
- `src/jiecunit_macros.iec`（`scripts/generate_macros.py` が生成）を 10.6 MB から 0.39 MB にしました。引数が N 個のマクロを、引数をすべて書き出す形（大きさが N の 2 乗に比例）から、先頭の 8 個を処理して残りを N−8 個のマクロに渡す形に変えました。前処理の結果は変わりません（N = 1〜512 のすべての展開と、5 ターゲットのコンパイル結果の XML が一致することを確かめました）。JiecUnit を使うファイルの前処理とコンパイルが 1 回あたり 0.6〜1 秒ほど短くなります。`_JIECUNIT_EXTERN_PROGRAMS_<N>` は無くなり、中身の宣言の並びを `_JIECUNIT_EXTERN_DECLS_<N>` が作ります（どちらも内部のマクロです）。
- `test/golden` の期待値を Jiecc 9.8.0 の出力にしました（`config_expression_too_large`・`config_max_tests_too_large` の 2 件）。Jiecc 9.8.0 の jiepp 1.6.0 は、インクルードされたファイルの診断の前に `In file included from` の行を出し、ファイル名をインクルードパスを含む形にします。CI は配布サイトの最新の Jiecc を使います。必要な Jiecc は 9.4.0 以降のままです。Jiecc 9.8.0 では `scripts/run_tests.py` のすべての検査が通り（Windows と Linux）、Jiecc 9.4.0・9.6.0 ではこの 2 件だけが一致しません。

## 8.0.0 (2026-11-15)

7.0.0 からの変更です。

### 互換性に影響する変更 / Breaking changes

- `JiecTest_t` のフィールドを変えました。`tmp_is_test_available` を削除し、`tmp_is_active`・`tmp_exec_count`・`tmp_is_single_cycle`・`tmp_max_cycles`・`tmp_test_file`・`tmp_test_line` を追加しました。ほかに、テストごとの致命的・非致命的な失敗の数、失敗の捕捉、表示名、TearDown の待ちのフィールドも追加しました。テストが動いているかどうかは `tmp_is_active` で表し、`JiecTest_deactivate` はサイクル数（`tmp_cycle`）を変えません（従来は `DINT` の最小値にしていました）。初期化直後の `tmp_cycle` は 0 です。`JiecTest_nextCycle` は、テストが動いていないときと上限に達したときはサイクル数を変えません。
- 時計の無いターゲット（jier・CODESYS・MITSUBISHI）では、所要時間を `(0us)` ではなく `(n/a)` と表示します。
- TIME の値を、IEC 61131-3 の時間リテラルの形（`T#1h30m5s250ms`）で表示します（従来は秒の小数 `5405.25s`）。0 の部分は省き、0 は `T#0s`、負の値は `T#-1s` です。1 ms 未満は小数点で表し（`T#250.123456ms`、ナノ秒まで）、`us`・`ns` の単位は使いません。`sys/sys_conv.iec` の `time_to_string_sec` は `time_to_literal` に変わりました。
- `SKIP_TEST(reason)` の出力を、Google Test と同じ 2 行（`file:line: Skipped`、理由）にしました（従来は `Skipped: reason` の 1 行）。複数サイクルのテストでは、位置の行に ` (cycle N)` が付きます。`JiecTest_skip` に、省略可能な入力 `file`・`line` を追加しました。
- 失敗の出力を Google Test の形式に変えました。出力を解析しているツールに影響します。
  - 位置の行を詳細より先に出し、`<ファイル>:<行>: Failure` の形にしました（従来は詳細の後に `<テスト名>:<行>@<サイクル>`）。ファイルは `__FILE__`（jiecc に渡した、またはインクルードに書いたパス）です。複数サイクルのテスト（`TEST_M`）では末尾に ` (cycle N)` を付けます。
  - 値だけでなく、テストに書いた式のテキストも出します。等値は `Expected equality of these values:` に続けて式ごとに `  <式>` と `    Which is: <値>`（式と値の表示が同じリテラルのときは省略）、不等と大小は `Expected: (<式1>) <op> (<式2>), actual: <値1> vs <値2>`、`EXPECT_TRUE`/`EXPECT_FALSE` は `Value of: <式>` / `  Actual: <値>` / `Expected: <値>`、`EXPECT_NEAR`/`EXPECT_NEAR_REL` は `The difference between ... which exceeds ..., where` と各式の値、`FAIL`/`ADD_FAILURE` は `Failed` です。メッセージは最後の行に出します。
  - STRING の値は `'...'` で囲み、`'` と `$` を ST のリテラルと同じく `$'`・`$$` と書きます（末尾の空白などの違いが見えます）。
  - 検証関数（`JiecTest_validate*`）に、式のテキストを受け取る省略可能な入力（`expected_text` など）を追加しました。位置引数（informal call）で呼んでいるコードは、引数を追加する必要があります。`EXPECT_TRUE`/`EXPECT_FALSE` は新しい `JiecTest_validateBOOL` を使います。
  - 式のテキストは公開マクロの中で文字列化するので、マクロを引数に書くと、展開後の値ではなく書いたとおりの名前が出ます。`JIECUNIT_NO_EXPRESSION_TEXT` を定義すると、式のテキストを渡しません（PLC のメモリとスキャン時間を減らすとき）。
- `*_REAL` / `*_FLOAT` のアサーション（`EXPECT_EQ_REAL`・`EXPECT_NE_FLOAT`・`EXPECT_LT_REAL` など、`ASSERT_*` と `_MSG` 形を含む 48 個）は、値を LREAL に広げずに REAL のまま比べます。従来は LREAL に広げていたので、`r: real := 0.1` を `EXPECT_EQ_REAL(0.1, r)` と比べると失敗していました（`0.1` と `0.10000000149011612`）。LREAL の値を渡しているコードは、`*_LREAL` / `*_DOUBLE` か `EXPECT_DOUBLE_EQ` に変えてください。jier はこの縮小を型エラーにしますが、ベンダーによっては黙って REAL に丸めて比べます。`*_LREAL` / `*_DOUBLE` は従来どおり LREAL で比べます。
- `[ RUN    ]` の行は、JiecUnitMain ではなくテストプログラムが最初に実行されたときに出します（タスクに割り付けられていないテストでは、従来どおり JiecUnitMain が `[  ERROR ]` の前に出します。表示名はテストプログラムが実行されて初めて分かるので、この場合はプログラム名で表示します）。`JiecTest_enterTest` は、テストの最初の実行で true を返します。
- `TEST_S` / `TEST_M` の外（ヘルパーの関数・FB・プログラム）でアサーションを使うときは、その POU の宣言に `JIECUNIT_DECLARE_HELPER();` を書く必要があります。アサーションが参照する変数 `jiecunit_in_helper` を宣言するためです（従来は `TestName` と `g_jiectest` の宣言が要り、事実上ヘルパーでは使えませんでした）。
- `_JIEC_TESTNAMES_LIST_` は、グローバル変数 `g_jiecunit_result` と `g_jiecunit_rerun` も宣言します。構成（configuration）を手で書いているときは、この 2 つを宣言に加えてください（JiecUnitMain が `var_external` で参照します）。

### 不具合の修正 / Bug fixes

- TIME の値の表示が、約 35 分 47 秒を超えるとどれも `2147.483647s` になり（DINT のマイクロ秒に変換していたため）、1 マイクロ秒未満は切り捨てていました。違う値が同じ表示になり、失敗の原因が読み取れませんでした。TIME の減算と比較だけで日・時・分・秒に分けるようにしたので、長い時間もナノ秒もそのまま表示します（64bit 整数は使いません）。
- `MAX_TESTS` が一覧のテストの数より小さいとき、PLC 向けの変換が成功して、繰り返し数が負の初期値（`repetitionValue="-2"`）を持つ XML を出していました。前処理のエラーにしました。
- `EXPECT_EQ_ARRAY_<T>` に `<T>` より広い型の配列を渡し、ターゲットが暗黙に縮小する場合、縮小すると等しくなる要素で比較を打ち切り、その後ろの違いを見ずに成功していました。検証が成功した要素の後も比較を続けます。
- 失敗した後に `SKIP_TEST` したテストが `[ SKIPPED]` と表示され、失敗の一覧にも載りませんでした（失敗がそれだけなら `[ FAILED ] 0 tests, listed below.` と出て終了コード 1）。失敗を優先して `[ FAILED ]` と表示するようにしました。
- `EOT()` を呼ばない `TEST_M` や、本体の途中で `return` した `TEST_S` は、終わらずに後続のテストと集計が実行されませんでした。`TEST_S` は最初のサイクルの終わりで終了します（GTest の `return` と同じ）。`TEST_M` は `JIECUNIT_MAX_CYCLES_PER_TEST` サイクル実行してもまだ終わっていなければ失敗として記録され、次のテストへ進みます。既定値は 100000 で、1 秒に 50 サイクル程度しか実行できない jier では 1000 です。0 以下なら無制限です。サイクル数があふれたときも失敗にします。
- テストが 1 つも無いとき、`[========] Running 0 tests.` の後に何も起きず、jier では `--max-cycles` まで止まりませんでした。空の集計を出して終了します（終了コード 0。Google Test と同じ）。
- 複数サイクルのテストの所要時間が、サイクルごとに「テスト開始からの経過時間」を足していたため、二乗で大きくなっていました。
- オムロン・キーエンスの所要時間が、100ns 単位のカウンタを `/100/1000`（10ms 単位）で換算していました。`/10`（us 単位）に直し、カウンタの差を元の型で取ってから換算するようにしました（カウンタが一巡しても正しい差になります）。
- テストが終わった後（ヘルパーの中の ASSERT の後など）の失敗の位置が `@-2147483648` と表示されていました。
- `EXPECT_NEAR`・`EXPECT_NEAR_REL` に NaN を渡したとき、jier では成功していました（jier の `abs` は NaN に 0.0 を返します）。NaN は明示的に判定して失敗にし、`A NaN is never near any value.` と出します。同じ値（同符号の無限大どうしを含む）は、差を計算せずに近いとみなします。`EXPECT_NEAR` は、Google Test と同じく、差が許容値以内なら近いとみなします（`EXPECT_NEAR(inf, 1.0, inf)` は成功します）。`EXPECT_NEAR_REL` は、差と許容値がどちらも有限のときだけ近いとみなします（`EXPECT_NEAR_REL(inf, 1.0, 0.1)` は、許容値も無限大になりますが失敗します）。

### 新機能 / New features

- `SCOPED_TRACE(text, stmt)` を追加しました。文を実行する間の失敗に、`JiecUnit trace:` と `file:line: text` の行を添えます（入れ子は `JIECUNIT_MAX_TRACE_DEPTH` = 8 まで）。同じヘルパーを何度も呼ぶテストで、どの呼び出しの失敗かが分かります。
- `JIECUNIT_LOG(text)` を追加しました。テストやヘルパーから 1 行出力します。
- `EXPECT_NEAR_ARRAY`・`ASSERT_NEAR_ARRAY`（各要素を `EXPECT_NEAR` で比べる）と、`EXPECT_FLOAT_EQ_ARRAY`・`EXPECT_DOUBLE_EQ_ARRAY`（各要素を 4 ULP 以内で比べる。`ASSERT_` 形もあります）を追加しました。
- `JIECUNIT_MANUAL_START` を定義すると、`g_jiecunit_rerun` を true にするまでテストを始めません（既定では、運転にするとすぐに始めます）。
- `EXPECT_DOUBLE_EQ`・`ASSERT_DOUBLE_EQ`（LREAL）と `EXPECT_FLOAT_EQ`・`ASSERT_FLOAT_EQ`（REAL）を追加しました。Google Test と同じく、2 つの値の間にある表現可能な値の数（ULP の距離）が 4 以下なら等しいとみなします（2 の冪をまたぐ場合・ゼロをまたぐ場合・非正規化数を含む）。NaN はどの値とも等しくありません。Google Test と違い、無限大は同じ無限大とだけ等しいとします（Google Test は最大の有限値と無限大を 1 ULP 離れているとみなします）。ビット列への変換（ベンダーによって挙動が違う）は使わず、2 の冪による正規化で距離を計算します。末尾にメッセージを渡せます（`_MSG` 形はありません）。
- ヘルパーでアサーションを使えるようにしました（`JIECUNIT_DECLARE_HELPER()`）。Google Test と同じく、ヘルパーの中の致命的な失敗（`ASSERT_*`・`FAIL`）は、ヘルパーから戻るだけでテストは続きます。次を追加しました。
  - `HAS_FATAL_FAILURE()`・`HAS_NONFATAL_FAILURE()`・`HAS_FAILURE()`: 実行中のテストに失敗があったか。
  - `ASSERT_NO_FATAL_FAILURE(statement)`・`EXPECT_NO_FATAL_FAILURE(statement)`: 文（ヘルパーの呼び出し）が新しい致命的な失敗を起こしたら失敗にします。`ASSERT_` はテストを止めます。入れ子は `JIECUNIT_MAX_NO_FATAL_FAILURE_DEPTH`（既定 8）段までです。
  - `EXPECT_FATAL_FAILURE(statement, substr)`・`EXPECT_NONFATAL_FAILURE(statement, substr)`: 文がその種類の失敗をちょうど 1 つ起こし、その行（位置の行を除く）のどれかに `substr` を含むことを確かめます（Google Test の gtest-spi.h）。確かめた失敗は表示も集計もしません。アサーションやヘルパー自体のテストに使います。`EXPECT_FATAL_FAILURE` の文はヘルパーの呼び出しにしてください。文の中に直接 `ASSERT_*` を書くとテストから戻ってしまうので、次のサイクルの始めにその旨の失敗を出してテストを終えます（`TEST_M` も終えます）。入れ子にはできません。`substr` が空なら、どの失敗にも含まれるとみなします。`EXPECT_FATAL_FAILURE` の中の `EXPECT_NO_FATAL_FAILURE` は捕捉した致命的失敗を数え、`EXPECT_NO_FATAL_FAILURE` の中の `EXPECT_FATAL_FAILURE` が捕捉した失敗は新しい致命的失敗に数えません（Google Test と同じ）。
- テストスイート: `TEST_S(suite, name)`・`TEST_M(suite, name)` と書けます（引数 1 個の従来の形もそのまま使えます）。プログラム名は `suite_name` で（`_JIEC_TESTNAMES_LIST_` にはこの名前を書きます）、結果の行には `suite.name` と表示します。
- フィクスチャ（Google Test の `TEST_F`）: `TEST_F_S(F, name)`（単一サイクル）と `TEST_F_M(F, name)`（複数サイクル）を追加しました。終わりは `END_TEST_S` / `END_TEST_M` です。フィクスチャ `F` は、構造体型 `F` と、関数 `F_SetUp` / `F_TearDown`（どちらも `var_in_out fixture: F` を受け取り、`JIECUNIT_DECLARE_HELPER()` で宣言する）で定義します。テストは変数 `fixture` を使えます。`fixture` はテストを実行するたびに `F` の初期値に戻り、`F_SetUp` を呼んでから本体を実行します。SetUp が致命的に失敗するか、スキップ・`EOT()` したときは、本体を実行しません。テストが終わった後（`EOT()`・`ASSERT`・`SKIP_TEST`・サイクルの上限のいずれでも）、JiecUnitMain が 1 サイクル待つ間に `F_TearDown` を実行し、TearDown の失敗もそのテストに数えます。TearDown が実行されなかったときは `[  ERROR ]` にします。
- 配列の比較 `EXPECT_EQ_ARRAY_<T>(expected, actual, n)`・`ASSERT_EQ_ARRAY_<T>` を追加しました（`<T>` は `EXPECT_EQ_<T>` と同じ 28 種類の型）。両方の配列の添字 0 から n - 1 の要素を比べ、最初に違う要素を `expected[i]` / `actual[i]` として、その型の EQ と同じ形式で報告します（`The arrays differ first at index i.`）。配列は添字 0 から始まる必要があり、`n` は 0 以上で配列の長さ以下にしてください（0 以下なら何も比べません）。`n` と配列の式は繰り返し評価されるので、副作用のない式にしてください。ループ変数 `jiecunit_loop_index` を、テストの見出しと `JIECUNIT_DECLARE_HELPER()` が宣言します。
- 部分文字列 `EXPECT_STR_CONTAINS(haystack, needle)`・`ASSERT_STR_CONTAINS` を追加しました。空の `needle` はどの文字列にも含まれるとみなします。
- 実行結果をグローバル変数 `g_jiecunit_result`（`JiecUnitResult_t`）に公開します。`state`（0: 未実行、1: 実行中、2: 完了）・`num_of_tests`・`num_of_passed`・`num_of_failed`・`num_of_skipped`（テストが終わるたびに更新）・`elapsed_us`・`all_passed`・`run_count` です。PLC のツールで、コンソールを読まずに合否が分かります。
- 再実行: 完了した後（`g_jiecunit_result.state` が 2 のとき）に `g_jiecunit_rerun` を true にすると、JiecUnitMain がそれを false に戻して、すべてのテストをもう一度実行します（PLC をダウンロードし直す必要がありません）。実行中に立てた要求は、完了の時点で捨てます。テストプログラムの変数は初期化されないので、テストごとに初期化したい状態はフィクスチャ（`TEST_F_*`）に置いてください。フィクスチャは実行のたびに初期値に戻ります。
- `DECLARE_EXTERNAL_JIECUNIT_RESULT()` で、`g_jiecunit_result` と `g_jiecunit_rerun` の `var_external` を宣言できます。
- `JIECUNIT_NO_HALT` を定義すると、jier でも集計の後に `halt` せず、PLC と同じく動き続けます（再実行の確認などに使います）。この場合、jier の終了は `--max-cycles` か、利用者のプログラムの `halt` によります。
- KEYENCE・MITSUBISHI で使えない型のアサーション（64bit の整数とビット列、DATE・TOD・DT。配列の形を含む）は、前処理の時点で `not supported on this target` のエラーにします（従来は TIME の EQ/NE だけで、ほかは展開されないマクロ名が残り、ベンダーのツールで初めてエラーになっていました）。
- `SET_TEST_MAX_CYCLES(n)` を追加しました。実行中のテストのサイクル数の上限を変えます（0 なら無制限）。次のテストでは `JIECUNIT_MAX_CYCLES_PER_TEST` に戻ります。`JIECUNIT_MAX_CYCLES_PER_TEST` は `-D` で上書きできます。
- テストプログラムが JiecUnitMain の 1 サイクルの間に 1 回も実行されなかったとき、または 2 回以上実行されたとき（別の周期のタスクに割り付けたときなど）、`[  ERROR ]` を出して失敗にします。JiecUnitMain は、従来どおりタスクの先頭に置くほか、末尾に置いても動きます。

- 設定値を `-D NAME=VALUE` で上書きできるようにしました（従来は再定義の警告 PP35 が出て、`-Werror` では失敗していました）。対象は `MAX_TESTS`・`TESTNAME_MAX_SIZE`・`FILENAME_MAX_SIZE`・`JIECUNIT_MAX_CYCLES_PER_TEST`・`EXPRESSION_MAX_SIZE`（新設。既定 128）と、`sys/sys_config.iec` の `STRING_MAX_SIZE`・`CONSOLE_MAX_ROWS`・`CONSOLE_MAX_COLS` です。`MAX_TESTS` が 512（`src/jiecunit_macros.iec` の上限）を超えるとき、`TESTNAME_MAX_SIZE`・`FILENAME_MAX_SIZE`・`EXPRESSION_MAX_SIZE` が `STRING_MAX_SIZE` を超えるときは、前処理をエラーで止めます。`CONSOLE_MAX_COLS` より長い行は、従来どおりコンソールの行バッファでは切れます。
- コンソール（`g_console`）の行バッファが一巡して古い行が上書きされたとき、集計の最後に `[ WARNING] The console buffer is full (CONSOLE_MAX_ROWS=N); older lines may have been overwritten.` と出します（すべての行を標準出力に出す jier では、`JIECUNIT_JIER_CONSOLE_WARNING` を定義したときだけ出します）。`Console_t` に `full`（一巡した）と `wrapped`（上書きした）を追加しました。

- テストを `_JIEC_TESTNAMES_LIST_` に書き忘れると、そのテストは黙って実行されませんでした。`TEST_S` / `TEST_M` の定義の数を jiepp の名前付きカウンタで数え、一覧の名前の数と違えば前処理をエラーで止めます。比べるのは数だけです。一覧に同じ名前を 2 回書いたときは、jier ではコンパイル時の `DUPLICATE_SYMBOL`、PLC では登録時の `Fatal error: ... already registered.` で検出されます。名前の綴りの誤りは、jier では未定義のプログラム、PLC では実行時の `[  ERROR ] ... was not found in active tasks.` で検出されます。照合するには、一覧をすべての定義の後ろに置き、1 回だけ展開してください（カウンタは戻らないので、2 回目は必ず不一致になります）。従来の `samples/sample.iec` のように一覧を定義より前に置いた形（一覧を展開する時点で定義が 0 個）は、照合せずにそのまま受け付けます（構成がテストプログラムを `extern program` で前方宣言する形。書き忘れたテストは、従来どおり黙って実行されません）。`JIECUNIT_NO_TEST_COUNT_CHECK` を定義すると照合しません。完全な自動登録は、jiepp がマクロからディレクティブを作れないこと、構成（configuration）とベンダーのタスク割付にプログラム名の列挙が要ることから、行っていません。

- `scripts/jiecunit_to_junit.py` を追加しました。JiecUnit の出力（`jiecc --run` の標準出力、または PLC の `g_console` を順に書き出したテキスト）を JUnit XML に変換します。`suite.name` のテストは `classname="suite"`、スイートの無いテストは入力ファイル名（`--classname` で変更可）を classname にします。失敗は 1 件ずつ `<failure>`、`[  ERROR ]` は `<error>`、スキップは `<skipped>` にし、所要時間が `(n/a)` のときは `time` を付けません。再実行の出力は最後の実行だけを変換します。集計が無い・結果の無いテストがある・集計の件数が合わない・登録時の致命的エラー・コンソールの溢れの警告があるときは、テストスイート `JiecUnit` のテストケース `(run)` の `<error>` として XML に書き、終了コードを 1 にします。XML に使えない制御文字は `?` に置き換えます。`scripts/run_tests.py` に `--junit-dir DIR`（各スイートの XML を `DIR/<スイート>.xml` に書く。変換で問題が見つかればそのスイートを失敗にする）を追加し、golden フェーズで変換スクリプトの自己テスト（`--self-test`）を実行します。

### その他 / Other

- `jiecunit_in_helper`（ヘルパーの中かどうか）を `var constant` にしました。関数のローカル変数の初期値が効かない環境で、ヘルパーの中の `ASSERT_*` がテストを終えてしまう恐れがありました。
- `scripts/jiecunit_to_junit.py` が、最後の実行を取り違えないようにしました。出力を先頭から順に読み、テストの外にある `Running N tests.` の行で実行を切り替えます（従来は次の行の内容から推測していて、別のプログラムの行が挟まると、失敗した最後の実行を読まずに合格の XML を出すことがありました）。集計の行（`[ PASSED ]`・`[ SKIPPED]`・`[ FAILED ]` の数）と読み取った結果が合わないとき、集計の後にテストの行があるときは、問題として報告します。
- Sysmac Studio でのビルドエラーを直しました。変数名 `text`（予約語）・`fraction`（命令名）を改名し、TIME の `+`・`-` を `ADD_TIME`・`SUB_TIME` にし、`MID` の位置を UINT に変換しました。`EXPRESSION_MAX_SIZE` の既定値を 128 から `STRING_MAX_SIZE` に変えました（式のテキストの文字列リテラルが、受け取る入力の長さを超えるとビルドエラーになるため）。`SCOPED_TRACE` の `text` を保持する長さは、新しい `JIECUNIT_TRACE_TEXT_MAX_SIZE`（既定 128）で決めます。サンプルは Sysmac Studio でビルド・実行できることを確認しました。
- PLC のツールに取り込めない恐れのある箇所を直しました。`JiecTest_t` の配列の上限が XML に式（`upper="8-1"`）のまま出ていたのを、数値で出るようにしました。変数名 `t1`・`t2`・`t3`・`next` を改名しました（キーエンス・三菱のデバイス名や命令名と重なりうるため）。`jiec_quote` の 1 文字用の変数を `string[8]` にし、切り詰めの余白を 1 増やしました（OMRON の STRING のサイズは終端を含むため）。
- 実行していないとき、各テストプログラムは `JiecTest_isActive` を呼ぶだけで戻ります（従来は毎スキャン、テスト名の文字列も比べていました）。
- ゴールデンの比較で、`(n/a)` を所要時間として正規化するのをやめました（時計の無い jier が `(0us)` と出す退行を検出できます）。
- README に「テストの書き方」（最小の例、テストの種類とフィクスチャ、アサーションの一覧、ヘルパー、失敗の出力、サイクル数の上限、結果の変数と再実行、設定の上書き、JUnit XML、Google Test との違い、7.x からの移行）と、ターゲットごとのアサーションの対応表を加えました。サンプルの実行手順のテストプログラムの一覧を更新しました（画面の写真は 7.x のままです）。
- AGENTS.md と CONTRIBUTING.md に、ゴールデン出力の更新手順と、実装中に見つけた jiepp・jier・ST の落とし穴を加えました。
- `sys/sys.iec` に `jiec_find`（標準の `find`）と `jiec_quote`（文字列を ST のリテラルの形にする。`STRING_MAX_SIZE` に収まらなければ切って、閉じの `'` の後ろに `...` を付ける）を追加しました。
- 失敗に関する出力は `JiecTest_print` を通して出します。位置・詳細・メッセージを出す `JiecTest_beginFailure`・`JiecTest_printValue`・`JiecTest_printComparison`・`JiecTest_endFailure` を追加しました。
- JiecUnit 自身のテスト（`test/test_failure_api.iec`）で、失敗の出力の文面を `EXPECT_NONFATAL_FAILURE` で確かめます。
- `scripts/check_macro_expansion.py` は、各公開マクロが値の引数の式のテキストを引数の順に渡していることも検査します。
- `src/jiecunit_core.iec` から、使われていなかった内部マクロ（`_MSG` の付かない `_VALIDATE_*`）を削除しました。
- `samples/sample.iec` に、スイートのテスト（`Mean.of_negative_values`）とフィクスチャのテスト（`RunningMeanFixture.follows_the_samples`）を追加しました。
- `samples/sample.iec` の一覧を、テストの定義の後ろへ移しました。
- 検証関数の `message` 引数の長さを `string[128]` から `string[STRING_MAX_SIZE]` にそろえました（失敗の出力を行う `JiecTest_failure` と同じ長さです）。
- `scripts/check_golden.py` を追加しました。`test/golden/*.iec` を `jiecc --run` で実行し、標準出力と終了コードを `test/golden/*.out` と比べます。所要時間の表示とパスの区切りは比べる前に正規化します。`--update` で期待値を作り直します。`scripts/run_tests.py` は、この検査を `golden` フェーズとして実行します（`--skip-golden` で省略できます。`--compile-only`・`--run-only` のときも実行しません）。CI でも、jier の実行と同じく任意のステップとして実行します。
- `scripts/run_tests.py` の `--max-cycles` の既定値を 200 から 100000 に変えました。jier の実行は集計の後の `halt` で止まるので、この値は集計に達しない実行を打ち切るときだけ効きます。
- 必要な Jiecc は 9.4.0 以降のままです。Jiecc 9.6.0 でも `scripts/run_tests.py` のすべての検査が通ることを確認しました。

## 7.0.0 (2026-11-08)

6.0.0 からの変更です。

### 互換性に影響する変更 / Breaking changes

- 必要な Jiecc を 9.2.0 以降から 9.4.0 以降に変更しました。Jiecc 9.4.0 未満では、`src/jiecunit_config.iec` の `{#error}` で前処理が止まります（`JiecUnit requires Jiecc 9.4.0 or later.`）。`jiecc --run`（jier）の `halt` と、Jiecc 9.4.0 から `jiecc` が受け付ける `-Wundef` を前提にするためです。

### 不具合の修正 / Bug fixes

- CODESYS ターゲットで、時間型の比較検証関数が `JiecTest_validate<CMP>_ltime` という名前で生成され、呼び出し側の `JiecTest_validate<CMP>_TIME`（`EXPECT_EQ_TIME` などの展開結果）と一致していませんでした。`sys/sys_conv.iec` が CODESYS 向けに `TIME` を `ltime` と定義しているため、関数名を組み立てるときに `TIME` が先に置換されていたものです。関数名を `*_TIME` に直しました。CODESYS 以外のターゲットの出力は変わりません。
- MITSUBISHI ターゲットで、時間型の大小比較の検証関数（`JiecTest_validate{LT,LE,GE,GT}_TIME`）が、`sys/sys_conv.iec` に無い `time_to_string_sec` を呼ぶ形で生成されていました（GX Works3 でビルドエラーになります）。MITSUBISHI ではこれらを生成しないようにしました。
- 対応していないターゲットで時間型のアサーションを使ったとき（KEYENCE / MITSUBISHI の `EXPECT_EQ_TIME` / `EXPECT_NE_TIME` 系、MITSUBISHI の `EXPECT_LT_TIME` / `EXPECT_LE_TIME` / `EXPECT_GE_TIME` / `EXPECT_GT_TIME` 系と `ASSERT_*` 版）、従来は未定義関数の呼び出しを含む XML が黙って生成されていました。前処理の時点で `not supported on this target` のエラー（jiepp の `__error`）になるようにしました。

### 新機能 / New features

- `jiecc --run`（jier）では、`JiecUnitMain` が集計を表示した時点で Jiecc の `halt` を呼んでスキャンループを止めます。プロセスは `--max-cycles` を待たずに終わり、終了コードがテストの結果を反映します（全テスト合格なら 0、失敗があるか登録時の致命的エラーなら 1）。`scripts/run_tests.py` は従来どおり標準出力の集計行で判定し、加えて終了コードも見ます（下記）。実 PLC のターゲットでは従来どおり（`done` フラグでスキャンごとに `return`）。
- `scripts/run_tests.py` の compile フェーズを並列に実行します。同時に動かす `jiecc` の数は `--jobs N` で 1〜4 の範囲で指定でき、既定は 4 です（5 以上は指定できません）。run フェーズと macro-check フェーズは従来どおり 1 本ずつ実行します。出力の表の形式と既存のオプションは変わりません。
- `scripts/run_tests.py` は、compile と run の `jiecc` に `-Werror` と `-Wundef` を付けます。警告が出るとそのスイートは失敗になります。
- `scripts/run_tests.py` の run フェーズは、標準出力の集計行に加えて `jiecc --run` の終了コードも見て、0 以外なら失敗にします。

### その他 / Other

- 互換性に影響しない内部の変更です。公開マクロの名前と引数、関数名、失敗時の出力、生成される IEC 61131-10 XML（空白の違いを除く）は変わりません。
  - 比較の検証関数 `JiecTest_validate<CMP>_<DATATYPE>` を、テンプレートファイルを型ごとに `{#include}` する方式から、関数の定義全体に展開する関数形式マクロで生成する方式に変えました。`src/jiectest_validate_cmp_template.iec`・`src/jiectest_validate_eq_template.iec`・`src/jiectest_validate_ne_template.iec` を削除し、`src/jiectest_validate_common.iec` を追加しました。
  - 省略可能なメッセージ引数を振り分ける内部マクロを、必須引数の個数ごとの 4 系統から 1 系統（`_JIECUNIT_OPTMSG_N`）にまとめました。必須引数より後ろの余分な引数が 17 個以上あるとき、`jiecc --run` の `UNDEFINED_SYMBOL` に出る内部シンボル名が `_JIECUNIT_OPTMSG2_18` のような名前から `_JIECUNIT_OPTMSG_18` のような名前に変わります。
  - `src/jiecunit_core.iec` と `sys/sys.iec` の `{#if _JIER}` を `{#ifdef _JIER}` に変えました。`-Wundef` を付けても、jier 以外のターゲットで `_JIER` が未定義である旨の警告（`PP54`）が出ません。

## 6.0.0 (2026-11-01)

5.0.0 からの変更です。

### 互換性に影響する変更 / Breaking changes

- 必要な Jiecc を 8.0.0 以降から 9.2.0 以降に変更しました。Jiecc 9.2.0 では、POU の本体直下に ST の文を直接書けるようになったため、`{st}` / `{end}`（マクロ定義内のものを含む）の囲みを、`src/`・`sys/`・`test/`・`samples/` のすべてのソースとマクロから取り除きました。JiecUnit を使うコードも、`{st}` / `{end}` は不要です。
- Jiecc 9.2.0 未満では、`src/jiecunit_config.iec` の `{#error}` で前処理が止まります（`JiecUnit requires Jiecc 9.2.0 or later.`）。

## 5.0.0 (2026-10-18)

4.2.0 からの変更です。

### 互換性に影響する変更 / Breaking changes

- 必要な Jiecc を 5.14 以降から 8.0.0 以降に変更しました。Jiecc 8.0.0 に同梱されている jiepp 1.0.0 は、前処理でエラーが出ると後続の処理を行いません。5.0.0 は、この動作に合わせて修正してあります（「不具合の修正」を参照）。`scripts/run_tests.py` と `jiecc --run`（jier インタプリタ）による実行も、Jiecc 8.0.0 以降を使います。
- 公開アサーションマクロ（`EXPECT_EQ_INT(expected, actual, ...)` など 288 個）の必須引数に名前が付きました。引数の個数を間違えたときの検出のされ方が、足りない場合（プリプロセッサの `PP34`）、多すぎる場合（`JIECUNIT_ASSERTION_TAKES_<lo>_OR_<hi>_ARGUMENTS`）、0 個の場合（`INVALID_SYNTAX`）、必須引数より後ろの余分な引数が 17 個以上の場合（`jiecc --run` の `UNDEFINED_SYMBOL` のみ）で変わりました。詳細は README.md を参照してください。`FAIL` と `ADD_FAILURE` は必須引数がないため、`(...)` のままです。
- `EXPECT_GE`・`EXPECT_GT`・`EXPECT_LE`・`EXPECT_LT` 系の比較が失敗したときのメッセージが、`Expected: lhs <op> rhs` / `Actual: <lval> vs <rval>` の形式に変わりました。従来は、等価比較と同じ書き方で同じ値を 2 回表示していました。
- `JiecUnitMain` が、テスト開始時に `[========] Running N tests.` を表示し、実行結果にスキップ数（`[ SKIPPED]`）を加えるようになりました。出力を解析しているツールに影響することがあります。

### 新機能 / New features

- すべてのアサーションマクロで、末尾にメッセージ引数を渡せるようになりました（`_MSG` 形を使わずに書けます）。`_MSG` 形は、後方互換性のために非推奨の別名として残してあります。
- `FAIL(message)`・`ADD_FAILURE(message)` を追加しました。メッセージの有無で 0 引数形と 1 引数形を切り替えます。
- `SKIP_TEST(reason)` を追加しました。テストが自分自身をスキップできます。スキップしたテストは、実行結果に `[ SKIPPED]` と表示されます。
- `EXPECT_NEAR_REL`・`ASSERT_NEAR_REL`（`_MSG` 形を含む）を追加しました。相対誤差で比較します。
- 引数の個数を間違えると、`JIECUNIT_ASSERTION_TAKES_<lo>_OR_<hi>_ARGUMENTS` という名前のマクロでコンパイルエラーになります。間違いの箇所が呼び出し側で分かります。
- `scripts/run_tests.py` を追加しました。`test/test.iec` と `samples/sample.iec` を、OMRON・KEYENCE・CODESYS・MITSUBISHI・STD の各ターゲットでコンパイルし、jier インタプリタ（`jiecc --run`）で実行して合否を判定します。`jiecc` の終了コードはテストの失敗を反映しないため、標準出力の集計行を解析します。標準エラー出力の `error:` の行も失敗として扱います。
- `scripts/check_macro_expansion.py` を追加しました。メッセージ引数を省略した形と `_MSG` 形の展開結果が一致することと、`__LINE__` が呼び出し元の行に展開されること、引数の個数が誤った呼び出しがコンパイルエラーになることを検証します。`scripts/run_tests.py` が実行します（`--skip-macro-check` で省略できます）。

### 不具合の修正 / Bug fixes

- Jiecc 8.0.0（jiepp 1.0.0）で、`scripts/run_tests.py` のすべての段階が失敗する問題を、次の 3 点で修正しました。
  - `jiecunit.iec` のコメント行 `//   {#define NAME(...)` を、jiepp がディレクティブとして読んでいました。`#define NAME(...)` の形に書き換えました。
  - `src/jiecunit_jiectest.iec` で、`JiecTest_currentCycle` を、それを呼び出す `JiecTest_failure` より前に定義するようにしました。jier は、後ろで定義した関数の呼び出しを `UNDEFINED_SYMBOL` と報告します。関数の本体は変えていません。
  - `src/jiectest_validate_near_rel.iec` の doc コメントからアポストロフィを除きました（jiepp の `PP29` の警告を避けるためです）。
- `GE`・`GT`・`LE`・`LT` 系の失敗メッセージで、同じ値を等価比較の書き方で 2 回表示していた問題を修正しました（上の「互換性に影響する変更」を参照）。
- `samples/sample_pous.iec` の `mean()` に、`sample_size <= 0` のとき 0.0 を返すガードを追加しました。0 除算の挙動がメーカーによって異なるためです。

### その他 / Other

- `scripts/generate_macros.py` と `src/jiectest_validate_{ge,gt,le,lt}.iec` の改行コードを、CRLF から LF に統一しました。
- `.gitignore` に `__pycache__/` と `*.pyc` を追加しました。
- `sys/sys_conv.iec` に、`_JIER` が `time_to_usec_dint`・`date_to_string` などを、`_CODESYS` が `DATE_TO_STRING` などを標準で提供するため、`Unsupported` のスタブを追加しないことを注記しました。
- `test/` に、`EXPECT_NEAR_REL`・メッセージ引数・`SKIP_TEST` のテストを追加しました。
- README.md を、新しい API と Jiecc 8.0.0 の動作に合わせて更新しました。
