# JiecUnit

![JiecUnit](./docs/jiecunit.png)

## 目次
- [概要](#概要)
- [テストの書き方](#テストの書き方)
  - [最小の例](#最小の例)
  - [自分のプロジェクトで使う](#自分のプロジェクトで使う)
  - [テストの種類](#テストの種類)
  - [アサーション](#アサーション)
  - [失敗の出力](#失敗の出力)
  - [サイクル数の上限](#サイクル数の上限)
  - [タイマを使うテスト](#タイマを使うテスト)
  - [実行結果の変数と再実行（PLC）](#実行結果の変数と再実行plc)
  - [実行するテストの選択と出力の量](#実行するテストの選択と出力の量)
  - [設定の上書き](#設定の上書き)
  - [JUnit XML](#junit-xml)
  - [よくあるエラー](#よくあるエラー)
  - [Google Test との違い](#google-test-との違い)
  - [7.x からの移行](#7x-からの移行)
- [アサーションのメッセージ引数](#アサーションのメッセージ引数)
- [必要環境](#必要環境)
- [単体テストのサンプルの実行方法](#単体テストのサンプルの実行方法)
  - [オムロン社製Sysmac Studioの場合](#オムロン社製sysmac-studioの場合の単体テストサンプルの実行方法)
  - [キーエンス社製KV Studioの場合](#キーエンス社製kv-studioの場合の単体テストサンプルの実行方法)
  - [CODESYS社製CODESYSの場合](#codesys社製codesysの場合の単体テストサンプルの実行方法)
- [JiecUnit開発者向け](#jiecunit開発者向け)
  - [リポジトリ構成](#リポジトリ構成)
  - [JiecUnitのテスト方法](#jiecunitのテスト方法)
  - [ターゲットごとのアサーションの対応](#ターゲットごとのアサーションの対応)
  - [各メーカーの言語サポート状況](#各メーカーのiec-61131-3言語サポート状況)
- [ライセンス](#ライセンス)
- [その他の情報](#その他の情報)

## 概要

JiecUnitは、テキスト形式で記述された[IEC 61131-3言語](https://plcopen.org/sites/default/files/downloads/iec_61131-3_preview.pdf)のPOUを単体テストするためのフレームワークです。

特徴は、テスト対象POUのソースコード、単体テストコード、JiecUnit自体のソースコードがすべてIEC 61131-3 ST言語を拡張したテキスト形式で完結している点です。これにより、Git等で直接構成管理が可能です。[Visual Studio Code](https://code.visualstudio.com/)などの対応IDEによっては生成AIを活用したIEC 61131-3プログラミングも可能です。

このテキスト形式コードをPLCメーカーのツールで取り込み可能な形式に変換するため、[IEC 61131-3 ⇄ IEC 61131-10変換ソフトウェア Jiecc](https://www.graviness.com/iec_61131-3/jiecc.html)を使用します。

JiecUnitは現在、[IEC 61131-10 XML](https://plcopen.org/sites/default/files/downloads/iec_61131-10_preview.pdf)をサポートする以下の環境に対応しています。
* オムロン社製[Sysmac Studio](https://www.fa.omron.co.jp/products/family/3077/download/software.html)
* キーエンス社製[KV Studio](https://www.keyence.co.jp/support/user/controls/installer/)
* CODESYS社製[CODESYS](https://content.helpme-codesys.com/en/CODESYS%20Installer/_inst_start_page.html)
* Jieccのjierインタプリタによる直接実行（`jiecc --run`。PLC・IDE不要。開発者検証／CI用途）

## テストの書き方

### 最小の例

```
{#include <jiecunit.iec>}

TEST_S(test_add)                       // 単一サイクルのテスト（プログラム test_add）
	EXPECT_EQ_INT(4, add(2, 2));
END_TEST_S

TEST_M(test_counter)                   // 複数サイクルのテスト。EOT() で終える
	var
		ctu_instance: ctu;
	end
	ctu_instance(cu := (CURRENT_CYCLE() mod 2) = 0, pv := 3);
	if CURRENT_CYCLE() = 5 then
		EXPECT_TRUE(ctu_instance.q);
		EOT();
	end_if;
END_TEST_M

// テストのプログラム名を、すべての定義の後ろに 1 回だけ並べる
DEFINE_CONFIGURATION(
	_JIEC_TESTNAMES_LIST_(
		test_add,
		test_counter
	)
)
```

* `DEFINE_CONFIGURATION(_JIEC_TESTNAMES_LIST_(...))` は、すべてのテストの定義の**後ろ**に 1 回だけ書きます。前処理の時点でテストの定義の数と一覧の名前の数を比べ、書き忘れがあればエラー（`PP91: JiecUnit: the number of TEST_S/TEST_M definitions differs ...`）で止めます。照合した一覧より後ろにテストを定義したときも、エラー（`PP91: JiecUnit: a TEST_S/TEST_M is defined after ...`）で止めます。照合を止めるには `JIECUNIT_NO_TEST_COUNT_CHECK` を定義します。
* 7.x までのように一覧を定義より**前**に書いても動きます（構成がテストプログラムを `extern program` で前方宣言します）。ただし、この形では照合をしないので、一覧に書き忘れたテストは黙って実行されません。
* PLC では、`JiecUnitMain` と各テストプログラム（一覧に書いた名前のプログラム。スイートなら `suite_name`、フィクスチャなら `F_name`）を**同じタスク**に割り付け、`JiecUnitMain` を先頭（または末尾）に置きます。ヘルパーや `F_SetUp` / `F_TearDown` は関数なので、割り付けません。テストプログラムが JiecUnitMain の 1 サイクルの間に実行されなかったり、2 回以上実行されたりすると `[  ERROR ]` になります。

### 自分のプロジェクトで使う

このリポジトリ（`jiecunit.iec`・`src/`・`sys/`）を、git submodule やコピーでプロジェクトに入れて使います。構成の例を次に示します。

```
my_project/
  jiecunit/              このリポジトリ（jiecunit.iec、src/、sys/）
  src/motor.iec          テスト対象の POU（FB Motor）
  test/test_motor.iec    テスト（TEST_S(Motor, starts) など）
  test/all_tests.iec     JiecUnit・テスト対象・テストをインクルードし、一覧を書くファイル
```

`test/all_tests.iec`:

```
{#include <jiecunit.iec>}
{#include "../src/motor.iec"}     // "..." のパスは、このファイルからの相対パス
{#include "test_motor.iec"}

DEFINE_CONFIGURATION(
	_JIEC_TESTNAMES_LIST_(
		Motor_starts,
		Motor_stops
	)
)
```

jier では、プロジェクトのフォルダで次のコマンドを実行します。

```
$ jiecc --run test/all_tests.iec -I jiecunit -I jiecunit/sys --cycle-time 10ms
```

* `-I` で、JiecUnit のフォルダと、その `sys` フォルダを指定します（無いと `PP11: No such file or directory; 'jiecunit.iec'`）。
* テストのファイルは、相対パスで渡します。失敗の位置（`<ファイル>:<行>: Failure`）には、渡したパスがそのまま出ます。また、`FILENAME_MAX_SIZE`（既定 128）文字より長いパスでは、jier が `InterpreterFault: string length ... exceeds the declared type STRING[128]` で止まります。
* `--cycle-time` は、タイマ（TON など）を使うテストのための指定です（[タイマを使うテスト](#タイマを使うテスト)）。
* 終了コードは、すべて合格なら 0、失敗があれば 1 です。CI では終了コードで合否を判定し、必要なら出力を JUnit XML に変換します（[JUnit XML](#junit-xml)）。
* `--max-cycles` を付けるときは、終了コードだけで判定しないでください。集計の前にこの上限で打ち切られた実行も、終了コードは 0 です。出力に集計の行（`[========] N tests ran.`）があることも確かめます。`scripts/jiecunit_to_junit.py` は、集計の無い出力に終了コード 1 を返します。
* PLC で実行するときは、`--run` の代わりに `-t omron -o tests.xml` などで XML を作り、メーカーのツールに取り込みます（[単体テストのサンプルの実行方法](#単体テストのサンプルの実行方法)）。

#### グローバル変数

テストやテスト対象の POU が使うグローバル変数は、`DEFINE_CONFIGURATION` の引数に、一覧と並べて宣言します。POU の外に `var_global` を書いても、構成のグローバル変数にはなりません（jier は `MISSING_VAR_EXTERNAL` で止まります）。

```
DEFINE_CONFIGURATION(
	var_global
		g_start_button: bool;
		g_motor_on: bool;
	end
	_JIEC_TESTNAMES_LIST_(
		Motor_starts,
		Motor_stops
	)
)
```

* 変数は 1 行に 1 つずつ宣言します。`g_start_button, g_stop_button: bool;` のようにカンマで並べると、カンマが `DEFINE_CONFIGURATION` の引数の区切りになり、`PP34: Argument count mismatch; 'DEFINE_CONFIGURATION: expected 1, got 2'` になります。
* テストとテスト対象の POU からは、`var_external` で参照します。
* グローバル変数は、テストごとにも、再実行（PLC）のときにも初期化されません。前のテストが書いた値が残るので、使うテストの最初のサイクルで値を設定してください。

#### テストの名前

* テスト名は PROGRAM の名前になります（スイートなら `suite_name`、フィクスチャなら `F_name`）。テスト対象の POU・型・グローバル変数と同じ名前にすると、`DUPLICATE_SYMBOL` になります（例: 関数 `saturate` のテストを `TEST_S(saturate)` と書く）。`TEST_S(test_saturate)` のように名前を変えるか、スイートにします（`TEST_S(saturate, clamps_high)` のプログラム名は `saturate_clamps_high`）。

### テストの種類

| 書き方 | 意味 |
|---|---|
| `TEST_S(name)` … `END_TEST_S` | 単一サイクルのテスト。`END_TEST_S` か、本体の `return` で終わります。 |
| `TEST_M(name)` … `END_TEST_M` | 複数サイクルのテスト。`EOT()` で終わります。`CURRENT_CYCLE()` で何サイクル目か（0 から）が分かります。 |
| `TEST_S(suite, name)` / `TEST_M(suite, name)` | スイートに属するテスト。プログラム名は `suite_name`（一覧にはこの名前を書く）、結果の表示は `suite.name` です。 |
| `TEST_F_S(F, name)` / `TEST_F_M(F, name)` | フィクスチャ `F` を使うテスト（Google Test の `TEST_F`）。終わりは `END_TEST_S` / `END_TEST_M` です。 |
| `EOT()` | テストを終えます。 |
| `SKIP_TEST(reason)` | テストをスキップとして終えます。Google Test と同じく `file:line: Skipped` と理由の 2 行を出します。失敗の後にスキップしたテストは `[ FAILED ]` です。 |
| `JIECUNIT_LOG(text)` | テストやヘルパーから 1 行出力します（失敗にはなりません）。 |
| `SET_TEST_MAX_CYCLES(n)` | そのテストのサイクル数の上限を変えます（下記）。 |

* KEYENCE では、プログラム名（`suite_name` / `F_name` を含む）を 64 バイト以内にしてください。

#### フィクスチャ

```
type
	TankFixture: struct           // フィクスチャのデータ。テストのたびにクリアされる
		level: dint;
	end
end

function TankFixture_SetUp        // 本体の前に呼ばれる
	JIECUNIT_DECLARE_HELPER();
	var_in_out fixture: TankFixture; end
	fixture.level := 10;
end

function TankFixture_TearDown     // テストが終わった後に必ず呼ばれる
	JIECUNIT_DECLARE_HELPER();
	var_in_out fixture: TankFixture; end
	EXPECT_LE_INT(fixture.level, 100);
end

TEST_F_S(TankFixture, fills)      // プログラム TankFixture_fills、表示 TankFixture.fills
	fixture.level := fixture.level + 5;
	EXPECT_EQ_INT(15, fixture.level);
END_TEST_S
```

* テストは変数 `fixture` を使えます。テストを実行するたびに、`fixture` をクリアしてから `F_SetUp` を呼びます。
* フィクスチャの初期値は、`F_SetUp` で代入してください。構造体のメンバーに書いた初期値（`level: dint := 1;`）には頼らないでください。OMRON の構造体定義にはメンバーの初期値が無く、0 や空文字列になります（メンバーの初期値がある環境では、クリアした後の値はその初期値です）。
* `F_SetUp` が致命的に失敗するか、`SKIP_TEST`・`EOT()` で終えたときは、本体を実行しません。
* `F_TearDown` は、テストが `EOT()`・`ASSERT`・`SKIP_TEST`・サイクルの上限のどれで終わっても、JiecUnitMain が 1 サイクル待つ間に実行されます。TearDown の失敗もそのテストに数えます。
* フィクスチャの型は、関数の `var_in_out` に渡せる型（構造体）にしてください。
* `F_SetUp` と `F_TearDown` は、何もしない場合も両方とも定義してください（無いと未定義の関数になります）。

### アサーション

`EXPECT_*` は失敗を記録してテストを続け、`ASSERT_*` は失敗を記録してテストを終えます（ヘルパーの中では、ヘルパーから戻るだけです。下記）。どれも末尾に省略可能なメッセージを渡せます。

| アサーション | 内容 |
|---|---|
| `EXPECT_TRUE(c)` / `EXPECT_FALSE(c)` | 条件が真／偽 |
| `EXPECT_EQ_<T>(expected, actual)` / `EXPECT_NE_<T>` | 等しい／等しくない |
| `EXPECT_EQ(expected, actual)` | `(expected) = (actual)` が真（`=` で比べられる型なら型を問わない。列挙型など、`EXPECT_EQ_<T>` の無い型に使う。失敗では式のテキストだけを出し、値は出さない） |
| `EXPECT_LT_<T>(a, b)` / `LE` / `GE` / `GT` | 大小（`BOOL` とビット列の型を除く） |
| `EXPECT_NEAR(a, b, abs_error)` | 差の絶対値が `abs_error` 以下 |
| `EXPECT_NEAR_REL(a, b, rel_error)` | 差の絶対値が `rel_error * max(abs(a), abs(b))` 以下（`EXPECT_NEAR(a, b, rel_error * max(abs(a), abs(b)))` と同じ。無限大の扱いも同じ） |
| `EXPECT_DOUBLE_EQ(a, b)` / `EXPECT_FLOAT_EQ(a, b)` | LREAL／REAL として 4 ULP 以内（Google Test と同じ） |
| `EXPECT_EQ_ARRAY_<T>(expected, actual, n)` | 配列の添字 0 から n - 1 が等しい。最初に違う要素を報告します |
| `EXPECT_NEAR_ARRAY(expected, actual, n, abs_error)` | 配列の各要素が `EXPECT_NEAR` を満たす |
| `EXPECT_FLOAT_EQ_ARRAY(expected, actual, n)` / `EXPECT_DOUBLE_EQ_ARRAY(expected, actual, n)` | REAL／LREAL の配列の各要素が 4 ULP 以内 |
| `EXPECT_STR_CONTAINS(s, sub)` | 文字列 `s` が `sub` を含む |
| `FAIL()` / `ADD_FAILURE()` | 失敗を記録する（`FAIL` はテストを終える） |
| `EXPECT_NO_FATAL_FAILURE(stmt)` / `ASSERT_NO_FATAL_FAILURE(stmt)` | 文が新しい致命的な失敗を起こさない |
| `SCOPED_TRACE(text, stmt)` | 文を実行し、その間の失敗に `text` とこの行の位置を添える（下記） |
| `EXPECT_FATAL_FAILURE(stmt, sub)` / `EXPECT_NONFATAL_FAILURE(stmt, sub)` | 文がその種類の失敗をちょうど 1 つ起こし、その出力（位置の行を除く）のどれかの行が `sub` を含む（アサーションやヘルパー自体のテスト用。確かめた失敗は表示も集計もしません） |
| `HAS_FATAL_FAILURE()` / `HAS_NONFATAL_FAILURE()` / `HAS_FAILURE()` | 実行中のテストに失敗があったか |

* 表の `EXPECT_` で始まるものは、`EXPECT_FATAL_FAILURE` / `EXPECT_NONFATAL_FAILURE` を除き、`ASSERT_` でも書けます（`FAIL` / `ADD_FAILURE` / `HAS_*` は表のとおりです）。ターゲットごとに使える型は、[ターゲットごとのアサーションの対応](#ターゲットごとのアサーションの対応)を参照してください。
* `<T>` は `SINT` `INT` `DINT` `LINT` `USINT` `UINT` `UDINT` `ULINT` `INT32` `INT64` `UINT32` `UINT64` `REAL` `FLOAT` `LREAL` `DOUBLE` `BOOL` `BYTE` `WORD` `DWORD` `LWORD` `BIT32` `BIT64` `TIME` `DATE` `TOD` `DT` `STRING` です（`LT` / `LE` / `GE` / `GT` には `BOOL` `BYTE` `WORD` `DWORD` `LWORD` `BIT32` `BIT64` はありません）。整数とビット列は 32bit か 64bit の型に広げて比べます。`REAL` / `FLOAT` は REAL のまま、`LREAL` / `DOUBLE` は LREAL で比べます（どちらも厳密な比較です。丸め誤差を許すときは `EXPECT_FLOAT_EQ` / `EXPECT_DOUBLE_EQ` か `EXPECT_NEAR` を使います）。
* `TIME` の値は、時間リテラルの形（`T#1h30m5s250ms`、1 ms 未満は `T#250.123456ms` のように小数）で表示します。
* `EXPECT_EQ_ARRAY_<T>` の配列は添字 0 から始まる必要があり、`n` は配列の長さ以下にします。`n` と配列の式は何度も評価されるので、副作用のない式にしてください。

#### ヘルパー

テストの外の POU（関数・FB・プログラム）でアサーションを使うときは、その POU の宣言に `JIECUNIT_DECLARE_HELPER();` を書きます。

```
function check_in_range: bool
	JIECUNIT_DECLARE_HELPER();
	var_input value: dint; end
	ASSERT_GE_INT(value, 0);
	ASSERT_LE_INT(value, 100);
	check_in_range := true;
end

TEST_S(test_values)
	var ok: bool; end
	ASSERT_NO_FATAL_FAILURE(ok := check_in_range(50));   // ヘルパーが致命的に失敗したら、ここでテストを終える
	EXPECT_NO_FATAL_FAILURE(ok := check_in_range(150));  // 失敗を記録して続ける
END_TEST_S
```

* Google Test と同じく、ヘルパーの中の `ASSERT_*`・`FAIL` はヘルパーから戻るだけで、テストは続きます。`HAS_FATAL_FAILURE()` で分かり、`ASSERT_NO_FATAL_FAILURE` でテストを終えられます。
* `JIECUNIT_DECLARE_HELPER()` を書き忘れると、`g_jiectest` か `jiecunit_in_helper` が未宣言（`UNDEFINED_SYMBOL`）というエラーになります。
* 同じヘルパーを何度も呼ぶと、失敗がどの呼び出しのものか分かりません。`SCOPED_TRACE(text, stmt)` で呼び出しを包むと、その間の失敗の後ろに `JiecUnit trace:` と `file:line: text` の行が付きます（入れ子にすると内側から順に並びます。深さは 8 まで）。`text` は実行時に組み立てられます。

  ```
  for value_index := 0 to 2 do
  	SCOPED_TRACE(jiec_concat('value_index ', dint_to_string(value_index)), ok := check_in_range(values[value_index]));
  end_for;
  ```

  Google Test の `SCOPED_TRACE` はスコープの終わりまで有効ですが、ST にはその仕組みが無いので、対象の文を引数に書きます。文はヘルパーの呼び出しにしてください。文が POU から戻ると（文に直接 `ASSERT_*` を書いた場合や、ヘルパーの中で `SCOPED_TRACE(text, ASSERT_NO_FATAL_FAILURE(...))` と書いた場合）、そのサイクルの終わりまでトレースが残り、後の無関係な失敗にも付きます。`ASSERT_NO_FATAL_FAILURE` と組み合わせるときは、`ASSERT_NO_FATAL_FAILURE(SCOPED_TRACE(text, ok := helper()))` と外側に書きます。`text` は `JIECUNIT_TRACE_TEXT_MAX_SIZE`（既定 128）文字まで保持します。
* 値をメッセージや `JIECUNIT_LOG` に入れるときは、`jiec_concat('level=', dint_to_string(level))` のように組み立てます。
* ヘルパーの中で `EOT()` や `SKIP_TEST` を呼ぶと、テストはその時点で終わったものとされ、ヘルパーから戻ります。呼び出し側の本体は、そのサイクルの残りを実行します（Google Test の `GTEST_SKIP` は、ヘルパーから戻るだけです）。

### 失敗の出力

次は、上のフィクスチャの例で、本体の `EXPECT_EQ_INT(15, fixture.level)` を `EXPECT_EQ_INT(16, fixture.level, 'level after filling')` に変えて、tank_test.iec の 42 行目に書いたときの出力です。

```
[ RUN    ] TankFixture.fills
tank_test.iec:42: Failure
Expected equality of these values:
  16
  fixture.level
    Which is: 15
level after filling
[ FAILED ] TankFixture.fills (n/a)
```

* 位置は `<ファイル>:<行>: Failure` で、複数サイクルのテストでは ` (cycle N)` が付きます。ファイルは jiecc に渡した（またはインクルードに書いた）パス、行は jiecc で変換する前のテキストの行です。
* 式のテキストと値を出します。値がリテラルと同じ表示なら `Which is:` を省きます。不等と大小は `Expected: (a) < (b), actual: 3 vs 2`、`EXPECT_TRUE` は `Value of: c` / `  Actual: false` / `Expected: true` と出します。
* STRING の値は `'...'` で囲み、`'` と `$` を `$'`・`$$` と書きます。REAL の値は、LREAL に広げた正確な値で出します（例: `0.10000000149011612`）。
* ファイル名は jiecc に渡したパスがそのまま入るので、jiecc は相対パス（例: `jiecc samples/sample.iec ...`）で呼んでください。ファイル名は `FILENAME_MAX_SIZE`（既定 128）文字までです。
* 式のテキストの長さは `EXPRESSION_MAX_SIZE`（既定は `STRING_MAX_SIZE`）文字までです。式のテキストは文字列リテラルとして渡すので、これより長い式を書くと、Sysmac Studio では「文字列リテラルが長すぎます」というビルドエラーになります（`EXPRESSION_MAX_SIZE` を小さくするときは注意してください）。jier も、Jiecc 9.10.0 からはエラー（TYPE_ERROR、`string length ... exceeds the declared type STRING[...]`）にします。Jiecc 9.8.0 以前の jier は検査しません。PLC のメモリやスキャン時間を減らしたいとき、または長い式が文字列の長さの制限に掛かるときは、`JIECUNIT_NO_EXPRESSION_TEXT` を定義すると、式のテキストを渡さず値だけを出します。
* 所要時間は、時計のあるターゲット（OMRON・KEYENCE）では `(123us)`、それ以外（jier・CODESYS・三菱）では `(n/a)` です。
* コンソール（`g_console`）の行バッファ（`CONSOLE_MAX_ROWS` 行）が一巡したときは、最後に `[ WARNING] The console buffer is full ...` と出します。古い行が上書きされている可能性があります（すべての行を標準出力に出す jier では、`JIECUNIT_JIER_CONSOLE_WARNING` を定義したときだけ出します）。

### サイクル数の上限

`EOT()` を呼ばない `TEST_M` は、`JIECUNIT_MAX_CYCLES_PER_TEST` サイクル（既定 100000。jier では 1000）実行しても終わらなければ失敗として記録され、次のテストへ進みます。`SET_TEST_MAX_CYCLES(n)` でそのテストだけ上限を変えられます（0 以下で無制限）。`TEST_S` は最初のサイクルの終わりで必ず終わります。

### タイマを使うテスト

TON・TOF・TP のタイマは、実時間で進みます。そのため、タイマが切れるサイクルは実行のたびに変わります（jier では PC の速さで変わります。計測した PC では、2 秒の TON が 62 サイクル目で切れました）。

* jier では、`--cycle-time <時間>`（例: `--cycle-time 100ms`）を付けると、1 サイクルごとにタイマの時計をその時間だけ進め、サイクルの間で待ちません（Jiecc 9.8.0 で確認）。タイマが切れるサイクルが毎回同じになり、長いタイマも待たずにテストできます。
* 次の例は、`--cycle-time 100ms` で実行します。2 秒の TON は、開始したサイクル（0）から 20 サイクル後の、サイクル 20 で切れます。

```
TEST_M(test_alarm_delay)
	var
		delay_timer: ton;
	end
	delay_timer(in := true, pt := time#2s);
	if CURRENT_CYCLE() = 19 then
		EXPECT_FALSE(delay_timer.q);
	elsif CURRENT_CYCLE() = 20 then
		EXPECT_TRUE(delay_timer.q);
		EOT();
	end_if;
END_TEST_M
```

* PLC では、タイマは実時間で進み、切れるサイクルはタスクの周期とその揺らぎで変わります。PLC でも実行するテストは、決まったサイクルで確かめず、出力が変わるのを待って確かめ、`SET_TEST_MAX_CYCLES` で待つ上限を決めます（例: `test/golden/timer_cycle_time.iec` の `test_ton_wait_for_the_output`）。
* jier のサイクル数の上限（既定 1000）は、`--cycle-time 100ms` では 100 秒分です。これより長いタイマをテストするときは、`SET_TEST_MAX_CYCLES` で上限を変えるか、`--cycle-time` を大きくします。

### 実行結果の変数と再実行（PLC）

`_JIEC_TESTNAMES_LIST_` は、次のグローバル変数も宣言します。PLC のツールで読み書きできます。

| 変数 | 内容 |
|---|---|
| `g_jiecunit_result.state` | 0: 未実行、1: 実行中、2: 完了 |
| `g_jiecunit_result.num_of_tests` / `num_of_passed` / `num_of_failed` / `num_of_skipped` | テストの数（テストが終わるたびに更新） |
| `g_jiecunit_result.all_passed` | 完了して失敗が無いとき true |
| `g_jiecunit_result.elapsed_us` / `run_count` | 所要時間（us）／実行した回数 |
| `g_jiecunit_rerun` | 完了した後に true にすると、すべてのテストをもう一度実行します（実行中に立てた要求は捨てます） |
| `g_jiectest.test_filter` | 次の実行で選ぶテストのフィルタ（[フィルタ](#フィルタjiecunit_filter)）。初期値は `JIECUNIT_FILTER` |

* 既定では、PLC を運転にするとすぐにテストを始めます。`JIECUNIT_MANUAL_START` を定義する（`-D JIECUNIT_MANUAL_START`）と、`g_jiecunit_rerun` を true にするまで何も実行しません（その間、`g_jiecunit_result.state` は 0 です）。

* 再実行では、テストプログラムの変数（FB のインスタンスを含む）とグローバル変数は初期化されません（PLC のプログラムは、ダウンロードし直すまで初期化されないため）。再実行でも同じ結果になるように、テストの最初のサイクル（`CURRENT_CYCLE() = 0`）で初期化してください。
  * 値の変数は、代入し直すか、フィクスチャに置きます（フィクスチャは、テストを実行するたびにクリアされます）。
  * FB のインスタンスは、リセットの入力などで初期状態に戻します。`samples/sample.iec` の `test_RunningMean` は、最初のサイクルで `RunningMean` を `reset:=true` で呼びます。FB の入力は次に代入するまで値を保つので、次のサイクルからは `reset:=false` を渡します。初期状態に戻す手段の無い FB を使うテストは、再実行の結果に頼らず、ダウンロードし直して実行してください。
  * jier（`jiecc --run`）はテストを 1 回しか実行しないので、再実行で初めて出る失敗は見つかりません。再実行を確かめるには、`test/golden/sample_rerun.iec` のように、`g_jiecunit_rerun` を立てるプログラムを構成に加えて、`-D JIECUNIT_NO_HALT` で実行します。
* ほかの POU から参照するときは `DECLARE_EXTERNAL_JIECUNIT_RESULT();` で `var_external` を宣言できます。
* jier（`jiecc --run`）は、集計の後に `halt` で止まり、終了コードが結果を表します（合格 0、失敗 1）。`JIECUNIT_NO_HALT` を定義すると止まらず、PLC と同じく動き続けます。

### 実行するテストの選択と出力の量

Google Test の `--gtest_filter`・`--gtest_brief`・`--gtest_fail_fast` に相当する機能です。

#### フィルタ（`JIECUNIT_FILTER`）

```
$ jiecc --run test/test.iec -I. -I./sys -D "JIECUNIT_FILTER='Suite.*-Suite.slow'"
```

* 形式は Google Test と同じ `正のパターン[-負のパターン]` です。パターンは `:` で区切り、`*` は 0 文字以上、`?` は 1 文字に一致します。正のパターンのどれかに一致し、負のパターンのどれにも一致しないテストだけを実行します。正のパターンが無ければ（`-Suite.slow` など）、負のパターンに一致しないテストをすべて実行します。大文字と小文字は区別します。
* 照合するのはプログラム名（一覧に書く名前。スイートなら `suite_name`、フィクスチャなら `F_name`）です。表示名（`suite.name`）は、テストプログラムを実行するまで分からないためです。フィルタの `.` は `_` に一致するので、`Suite.*`・`TankFixture.fills` のように表示名の形でも書けます。ただし、`Motor.*` は、スイート `Motor` のテストのほか、名前が `Motor_` で始まるほかのスイートのテスト（スイート `Motor_Fast` のテスト。プログラム名 `Motor_Fast_x`）や、スイートでないテスト `Motor_x` にも一致します。負のパターン `-Motor.*` も、それらを除きます。分けたいときは、`Motor.*-Motor_Fast.*` のように除くか、`Motor.a:Motor.b` のようにテスト名まで書きます。
* フィルタを指定すると、実行の初めに `Note: JiecUnit filter = <フィルタ>` と出します。`Running N tests.`、集計、`g_jiecunit_result.num_of_tests` は、選んだテストの数です。選ばなかったテストは、実行も表示もしません（タスクに割り付けられているかの検査もしません）。
* 一覧にテストがあるのに 1 件も選ばれないときは、`Fatal error: the filter '...' matches none of the N tests.` と出して失敗します（終了コード 1）。書き誤ったフィルタが、0 件の合格に見えないようにするためです。
* フィルタを指定したときは、選ばなかった名前について、一覧の重複（`Fatal error: program '...' is already registered.`）を検査しません。
* PLC では、`g_jiectest.test_filter` を書き換えてから `g_jiecunit_rerun` を true にすると、ダウンロードし直さずに選ぶテストを変えられます（`g_jiectest.test_filter` の初期値は `JIECUNIT_FILTER` で、JiecUnitMain の最初のスキャンで設定します）。すべてのテストに戻すときは、`''` か `'*'` にします。
* フィルタの長さは `JIECUNIT_FILTER_MAX_SIZE`（既定 128）文字までです。OMRON の `string[N]` は終端を含むので、OMRON では 1 文字少ない 127 文字までです。これより長いフィルタを `-D` で渡すと、jier では実行時のエラー（`string length ... exceeds the declared type`）になります。PLC のツールでは、ビルドエラーになるか、切り詰められます。長いフィルタが要るときは、`-D JIECUNIT_FILTER_MAX_SIZE=...` で長さを変えます。PLC のツールで `g_jiectest.test_filter` に書く場合は、ツールによっては切り詰められることがあるので、`Note: JiecUnit filter = ...` の行で実際に使われたフィルタを確かめてください。
* フィルタは、テストの登録（最初のスキャン）で、一覧の名前ごとに 1 文字ずつ照合します。テストとパターンが多いと、処理の遅い PLC では、そのスキャンが長くなります。フィルタが `''` か `'*'` のときは照合しません。

#### 簡潔な出力（`JIECUNIT_BRIEF`）

`-D JIECUNIT_BRIEF` を定義すると、成功したテストの行（`[ RUN    ]` と `[     OK ]`）を出しません。PLC の `g_console` は `CONSOLE_MAX_ROWS`（既定 1024）行で一巡し、テスト 1 件で最低 2 行を使うので、テストが多いと古い行が上書きされます。`JIECUNIT_BRIEF` では、失敗とスキップの行だけが残ります。

```
Note: JiecUnit brief output (JIECUNIT_BRIEF): the passed tests are not shown.
[========] Running 7 tests.
tank_test.iec:46: Failure
Expected equality of these values:
  1
  2
[ FAILED ] Suite.fails (n/a)
tank_test.iec:57: Skipped
not on this target
[ SKIPPED] skipped (n/a)
[========] 7 tests ran. (n/a)
[ PASSED ] 5 tests.
[ SKIPPED] 1 tests.
[ FAILED ] 1 tests, listed below.
[ FAILED ] Suite.fails
```

* 失敗・スキップの詳細は、そのテストの `[ FAILED ]`・`[ SKIPPED]` の行の前に出します（`[ RUN    ]` が無いため）。`[  ERROR ]`、`JIECUNIT_LOG` の行（成功したテストのものも）、集計、コンソールの警告は、`JIECUNIT_BRIEF` でも出します。
* 実行の初めの `Note:` の行は、簡潔な出力であることを示します。`scripts/jiecunit_to_junit.py` は、この出力を変換しません（[JUnit XML](#junit-xml)）。
* `JIECUNIT_BRIEF` はコンパイル時の指定です。PLC で実行中に切り替えることはできません。

#### 最初の失敗で止める（`JIECUNIT_FAIL_FAST`）

`-D JIECUNIT_FAIL_FAST` を定義すると、テストが 1 件失敗した時点で、残りのテストを実行せずにスキップとして報告します。jier は 1 秒に 50 サイクル程度しか実行できないので、失敗が分かった後の待ち時間を減らせます。

```
[ FAILED ] fails (n/a)
Note: JIECUNIT_FAIL_FAST: the remaining 3 tests are skipped.
[ RUN    ] Fx.skipped
[ SKIPPED] Fx.skipped (n/a)
...
[========] 5 tests ran. (n/a)
[ PASSED ] 1 tests.
[ SKIPPED] 3 tests.
[ FAILED ] 1 tests, listed below.
[ FAILED ] fails
```

* 失敗したテストの結果行の直後に、`Note:` の行を 1 回出します（残りが無ければ出しません）。`[  ERROR ]`（タスクの割り付けの誤りなど）も失敗です。
* 残りのテストは、SetUp・本体・TearDown を実行せず、`[ RUN    ]`（`JIECUNIT_BRIEF` では出しません）と `[ SKIPPED]` の行だけを出して、集計のスキップに数えます。スキップの理由の行は出しません。表示名を出すために、残りのテストも 1 件ごとに 1 サイクルを使います。
* 残りのテストのプログラムがタスクに割り付けられていないときは、`[  ERROR ]` と `[ FAILED ]` になります。構成の誤りを隠さないためです。
* FAIL_FAST はコンパイル時の指定です。PLC で実行中に切り替えることはできません。

### 設定の上書き

次の値は `-D NAME=VALUE`（`jiecc -D MAX_TESTS=64 ...`）で変えられます。

| 名前 | 既定値 | 内容 |
|---|---|---|
| `MAX_TESTS` | 512（上限 512） | テストの数の上限。`_JIEC_TESTNAMES_LIST_` に書けるテストは `MAX_TESTS` - 1 個（最大 511 個）まで |
| `TESTNAME_MAX_SIZE` / `FILENAME_MAX_SIZE` | 128 | テスト名／ファイル名の長さ |
| `EXPRESSION_MAX_SIZE` | `STRING_MAX_SIZE` | 失敗に出す式のテキストの長さ（アサーションに書ける式の長さの上限） |
| `JIECUNIT_TRACE_TEXT_MAX_SIZE` | 128 | `SCOPED_TRACE` の `text` を保持する長さ |
| `JIECUNIT_MAX_CYCLES_PER_TEST` | 100000（jier 1000） | テストのサイクル数の上限 |
| `JIECUNIT_MAX_NO_FATAL_FAILURE_DEPTH` | 8 | `*_NO_FATAL_FAILURE` の入れ子の深さ |
| `JIECUNIT_MAX_TRACE_DEPTH` | 8 | `SCOPED_TRACE` の入れ子の深さ |
| `STRING_MAX_SIZE` | ターゲットごと（255〜1986） | 文字列の長さ |
| `CONSOLE_MAX_ROWS` / `CONSOLE_MAX_COLS` | 1024 / ターゲットごと | コンソールの行数／1 行の長さ |
| `JIECUNIT_NO_EXPRESSION_TEXT` | （未定義） | 定義すると、失敗に式のテキストを出さない |
| `JIECUNIT_NO_TEST_COUNT_CHECK` | （未定義） | 定義すると、テストの数と一覧の照合をしない |
| `JIECUNIT_NO_HALT` | （未定義） | 定義すると、jier でも集計の後に止まらない |
| `JIECUNIT_MANUAL_START` | （未定義） | 定義すると、`g_jiecunit_rerun` を true にするまでテストを始めない |
| `JIECUNIT_FILTER` | `''` | 実行するテストを選ぶフィルタ（文字列リテラル。`-D "JIECUNIT_FILTER='Suite.*'"`） |
| `JIECUNIT_FILTER_MAX_SIZE` | 128 | フィルタの長さ |
| `JIECUNIT_BRIEF` | （未定義） | 定義すると、成功したテストの行を出さない |
| `JIECUNIT_FAIL_FAST` | （未定義） | 定義すると、最初の失敗の後のテストを実行せずにスキップにする |

小さい PLC では、`MAX_TESTS` と `CONSOLE_MAX_ROWS` を小さくするとメモリを減らせます。`MAX_TESTS` は一覧のテストの数より大きくしてください。一覧のテストの数以下だと、前処理のエラーになります（同じ数だと、初期値で残りを埋める `(MAX_TESTS - n)('')` の繰り返しが 0 になり、PLC メーカーのツールが受け付けないと考えられるためです）。

### JUnit XML

`scripts/jiecunit_to_junit.py` で、JiecUnit の出力を JUnit XML に変換できます。CI のテスト結果の表示に使えます。

```
$ jiecc --run test/test.iec -I. -I./sys > output.txt
$ python scripts/jiecunit_to_junit.py output.txt -o result.xml
$ python scripts/run_tests.py --run-only --junit-dir build/junit   # スイートごとに書く
```

再実行した出力は、最後の実行だけを変換します。実行が途中で切れている、結果の無いテストがある、集計の行（`[ PASSED ]`・`[ SKIPPED]`・`[ FAILED ]` の数）と読み取った結果が合わない、コンソールの警告があるなどの問題は、XML に `(run)` という名前のエラーとして加え、終了コード 1 を返します。

PLC の `g_console` の行を古い順に書き出したテキストも変換できます。`suite.name` のテストは `classname` が `suite` になります。

`JIECUNIT_BRIEF` で実行した出力は変換しません（成功したテストの行が無く、失敗の行がどのテストのものかを決められないため）。`(run)` のエラーだけの XML を書き、終了コード 1 を返します。`(run)` のエラーには、ランナーの `[  ERROR ]` の行（タスクの割り付けの誤りなど）とコンソールの警告も入ります。JUnit XML が要るときは、`JIECUNIT_BRIEF` を定義せずに実行してください。PLC の `g_console` が一巡して、実行の初めの `Note:` の行が上書きされた出力は、簡潔な出力と見分けられません（コンソールの警告などの問題として報告します）。

### よくあるエラー

jier（`jiecc --run`）で出る主なエラーと、その原因です。

| 出力 | 原因 |
|---|---|
| `PP11: No such file or directory; 'jiecunit.iec'` | `-I` に JiecUnit のフォルダを指定していない（[自分のプロジェクトで使う](#自分のプロジェクトで使う)） |
| `PP91: ... the number of TEST_S/TEST_M definitions differs from the number of names in _JIEC_TESTNAMES_LIST_ ...` | 一覧にテストを書き忘れた、消したテストの名前が残っている、または余分に名前を書いた（定義と名前の数が合わない） |
| JiecUnit のファイル（`src/jiecunit_core.iec` など）の行で `InterpreterFault: runtime readiness error [MISSING_VAR_EXTERNAL]: symbol 'g_console' ...` | `DEFINE_CONFIGURATION(_JIEC_TESTNAMES_LIST_(...))` を書いていない |
| `[MISSING_VAR_EXTERNAL]: symbol '<変数>'` | グローバル変数を `DEFINE_CONFIGURATION` の外で宣言した（[グローバル変数](#グローバル変数)） |
| `PP34: Argument count mismatch; 'DEFINE_CONFIGURATION: expected 1, got 2'` | `DEFINE_CONFIGURATION` の引数のグローバル変数を、カンマで並べて宣言した |
| `<テスト名>; DUPLICATE_SYMBOL` | テスト名が、ほかの POU・型・変数と同じ（[テストの名前](#テストの名前)）。または、一覧に同じ名前を 2 回書き、ほかのテストを書き忘れた（定義と名前の数は合う） |
| `g_jiectest; UNDEFINED_SYMBOL`、`jiecunit_in_helper; UNDEFINED_SYMBOL` | アサーションを使うヘルパーに `JIECUNIT_DECLARE_HELPER();` が無い（[ヘルパー](#ヘルパー)） |
| `<F>_SetUp; UNDEFINED_SYMBOL`、`<F>_TearDown; UNDEFINED_SYMBOL` | フィクスチャの関数が無い（何もしない場合も、両方とも定義する） |
| `-D JIECUNIT_FILTER=...` を付けたときの、`jiecunit_core.iec` の行の `INVALID_SYNTAX` や `<フィルタの一部>; UNDEFINED_SYMBOL` | フィルタを `'...'` で囲んでいない（[フィルタ](#フィルタjiecunit_filter)） |
| `the callee <名前> is a PROGRAM type, not an instance ...` | テストから PROGRAM を呼び出した（PROGRAM はテストから呼び出せない） |
| `InterpreterFault: string length ... exceeds the declared type STRING[128]` | jiecc に渡したファイルのパスが `FILENAME_MAX_SIZE`（既定 128）文字より長い |
| `Failure (cycle 1000)` と `The test did not finish within 1000 cycles ... Call EOT() to end a TEST_M test.` | `TEST_M` で `EOT()` を呼んでいない（[サイクル数の上限](#サイクル数の上限)） |

### Google Test との違い

* ST にはクロージャや例外が無いため、フィクスチャは「構造体＋`F_SetUp`/`F_TearDown` 関数」の規約で、TearDown はテストが終わった次のサイクルで実行します。
* テストの登録は自動ではありません。一覧（`_JIEC_TESTNAMES_LIST_`）に書き、数の照合で書き忘れを検出します（jiepp はマクロからディレクティブを作れず、構成とタスク割付にプログラム名が要るため）。
* `EXPECT_FLOAT_EQ` / `EXPECT_DOUBLE_EQ` は、無限大を同じ無限大とだけ等しいとします（Google Test は最大の有限値と無限大を 1 ULP 離れているとみなします）。
* REAL の値は 9 桁ではなく、LREAL に広げた正確な値で表示します。
* `EXPECT_DOUBLE_EQ`（4 ULP 以内）と `EXPECT_EQ_DOUBLE`（厳密な比較）は、語順が違うだけで意味が違います（`EXPECT_EQ_<T>` の形は JiecUnit の型ごとのマクロです）。
* `EXPECT_FATAL_FAILURE` / `EXPECT_NONFATAL_FAILURE` の `sub` は、失敗の出力の 1 行ずつと照合します（Google Test は全文と照合します）。
* `EXPECT_FATAL_FAILURE` の文は、ヘルパーの呼び出しにしてください（文に直接 `ASSERT_*` を書くとテストから戻ってしまい、次のサイクルの始めにその旨の失敗になります）。
* 結果の行の見出しは 8 文字幅（`[ RUN    ]`、`[     OK ]`、`[========]`）で、Google Test の 10 文字幅（`[ RUN      ]`）と違います。集計の文面も違います（`[ FAILED ] N tests, listed below.`）。Google Test の出力用の正規表現は、そのままでは合いません。
* `SCOPED_TRACE(text, stmt)` は、対象の文を引数に取ります（Google Test はスコープの終わりまで有効です）。見出しは `Google Test trace:` ではなく `JiecUnit trace:` です。
* `EXPECT_NEAR_REL`（相対誤差）は JiecUnit のアサーションで、Google Test にはありません。`EXPECT_NEAR(a, b, rel_error * max(abs(a), abs(b)))` と同じ判定です（Google Test で相対誤差を書くときの形です）。そのため、値の片方が無限大なら許容値も無限大になり、`EXPECT_NEAR_REL(inf, 1.0, 0.1)` は成功します（`rel_error` が 0 なら、許容値は 0 × 無限大で NaN になり、失敗します）。
* 許容誤差（`abs_error`・`rel_error`）に NaN を渡すと、値が等しくても失敗にして `The absolute error must not be NaN` などと表示します（`EXPECT_NEAR` と `EXPECT_NEAR_REL` で共通です）。負の許容誤差も、失敗にして `The absolute error must not be negative` などと表示します（Google Test は、同符号の無限大どうしなら成功にします）。
* フィルタ（`JIECUNIT_FILTER`）は、表示名ではなくプログラム名と照合し、`.` を `_` とみなします（`Motor.*` は、スイート `Motor_Fast` のテストにも一致します）。1 件も選ばれないときは失敗にします（Google Test は 0 件の実行として成功にします）。
* `JIECUNIT_BRIEF` は、`[ SKIPPED]` の結果行と、初めの `Note:` の行も出します（Google Test の `--gtest_brief` は、スキップしたテストの結果行を出しません）。
* `JIECUNIT_FAIL_FAST` は、残りのテストの数を `Note:` の行で示し、スキップした各テストに理由の行を出しません。
* `EXPECT_EQ(expected, actual)` は `=` で比べ、失敗では式のテキストだけを出します（Google Test は値も出します。ST には、任意の型の値を文字列にする手段が無いためです）。値も見たいときは、型ごとの `EXPECT_EQ_<T>` を使います。
* `DISABLED_`、シャッフル、繰り返し、パラメータ化テスト、モックはありません。

### 7.x からの移行

* `DEFINE_CONFIGURATION(_JIEC_TESTNAMES_LIST_(...))` を、すべてのテストの定義の後ろへ移すと、一覧の書き忘れを前処理で検出できます（移さなくても動きます）。
* `EXPECT_EQ_REAL` などの `*_REAL` / `*_FLOAT` に LREAL の値を渡しているところは、`*_LREAL` / `*_DOUBLE` か `EXPECT_DOUBLE_EQ` に変えてください（REAL のまま比べるようになりました。ベンダーによっては、LREAL を渡しても黙って REAL に丸めて比べます）。
* テストの外でアサーションを使っている POU には、`JIECUNIT_DECLARE_HELPER();` を書いてください。
* 構成を手で書いている場合は、`g_jiecunit_result: JiecUnitResult_t;` と `g_jiecunit_rerun: bool;` をグローバル変数に加えてください。
* 失敗の出力の形式が変わりました。出力を解析しているツールは、上の「失敗の出力」に合わせてください。検証関数（`JiecTest_validate*`）を位置引数で呼んでいるときは、式のテキストの引数を加えてください。

## アサーションのメッセージ引数

すべての`EXPECT_*`・`ASSERT_*`アサーションマクロ（`EXPECT_FATAL_FAILURE`・`EXPECT_NONFATAL_FAILURE`を除く）、および`FAIL`・`ADD_FAILURE`は、失敗時に表示するメッセージを末尾の省略可能な引数として受け取ります。メッセージを渡すために`_MSG`サフィックス付きのマクロ名を使う必要はありません。

```
EXPECT_EQ_INT(expected, actual);
EXPECT_EQ_INT(expected, actual, '期待値と一致しません');
EXPECT_TRUE(condition, '条件を満たしていません');
EXPECT_NEAR(1.0, 1.001, 0.01, '許容誤差を超えています');
FAIL('想定外の分岐に到達しました');
ADD_FAILURE('この時点で失敗として記録します');
```

- `_MSG`サフィックス付きのマクロ（`EXPECT_EQ_INT_MSG`など）は後方互換のために残していますが、**非推奨**です。7.0.0 より後に追加したマクロ（`EXPECT_DOUBLE_EQ`など）に`_MSG`形はありません。新規コードでは末尾の省略可能な引数としてメッセージを渡してください。
- メッセージ文字列や値引数に含まれるカンマ・括弧はそのまま書けます（例: `EXPECT_EQ_STRING(a, b, 'カンマ, と (括弧)');`）。
- 引数の個数を間違えた場合の検出のされ方は4通りあります。`jiecc -c`も`jiecc --run`も、次の1番目から3番目のケースを終了コード1のエラーとして報告します。4番目のケースだけは`jiecc -c`では検出されず、終了コード0で（誤った）XMLを出力してしまうため、終了コードだけを見る運用では見逃します。
  - 多すぎる場合（必須引数より後ろの余分な引数が16個以内）: `JIECUNIT_ASSERTION_TAKES_<lo>_OR_<hi>_ARGUMENTS`（`<lo>`・`<hi>`は正しい総引数数）という名前の構文エラー（`INVALID_SYNTAX`）になります。`jiecc -c`によるコンパイル時、`jiecc --run`による直接実行時のいずれでも、呼び出し元の行番号とともに終了コード1で検出されます。`jiecc -c`は中身が空（0バイト）のXMLファイルを残します。
  - 少なすぎる場合（例: `EXPECT_EQ_INT(1)`）: 必須引数が名前付きで宣言されているため、プリプロセッサが`PP34: Argument count mismatch; 'EXPECT_EQ_INT: expected 2-16777215, got 1'`のようなエラーを呼び出し元の行番号とともに報告します。引用部分は`マクロ名: expected <必要数>, got <実際の数>`の形式です。`16777215`はプリプロセッサ上の「上限なし」を表す内部値で、実際の上限は上記の構文エラー側で検出されます。同一ファイル内に複数あっても最初の1件で打ち切られます。プリプロセッサ（jiepp）が失敗すると後続の処理を行わず、続けて`EXTERNAL_TOOL_ERROR`（`jiepp.exe failed with exit code 1`）を報告して終了コード1で終了します。XMLファイルは出力されません（`jiecc --run`も同じです）。`python scripts/run_tests.py`は、終了コードに加えてstderrの`error:`行も検出して失敗として扱います。
  - 引数を1つも書かなかった場合（例: `EXPECT_FALSE()`）: 空の引数1個として展開されるため、呼び出し元の行で`','; INVALID_SYNTAX`が報告され、`jiecc -c`・`jiecc --run`とも終了コード1で終了します。`jiecc -c`は中身が空（0バイト）のXMLファイルを残します。
  - 必須引数より後ろの余分な引数が17個以上ある場合: `jiecc -c`はエラーを出さず終了コード0で**正常なXML**を生成してしまいます。この間違いは`jiecc --run`実行時の`UNDEFINED_SYMBOL`エラー（`_JIECUNIT_OPTMSG_17`のような内部シンボル名を含む。終了コード1）でのみ検出されます。
- 値引数の直後に置く最後の省略可能な引数（`EXPECT_TRUE`・`EXPECT_FALSE`なら2番目、`EXPECT_EQ_*`などの2値比較系は3番目、`EXPECT_NEAR`・`EXPECT_NEAR_REL`のような3値比較系は4番目、`FAIL`・`ADD_FAILURE`なら1番目の引数）は、常にSTRINGのメッセージとして解釈されます。数値やBOOLを渡してしまっても`jiecc -c`では検出されず、実行時に型不一致で停止するため注意してください（例: 許容誤差のつもりで`EXPECT_NEAR`ではなく`EXPECT_EQ_INT(a, b, tol)`のように書いてしまうミスに注意）。
- `SKIP_TEST(reason)`の理由は、スキップした事実を記録に残すため省略できません。
- `python scripts/check_macro_expansion.py`で、この省略可能引数の展開結果と`_MSG`版の展開結果が一致することを検証できます。

## 必要環境

JiecUnitのサンプル単体テストを実行するには、以下の環境が必要です。

* [Jiecc 9.4.0以降](https://www.graviness.com/iec_61131-3/jiecc.html#Header.Jiecc%E3%81%AE%E3%83%80%E3%82%A6%E3%83%B3%E3%83%AD%E3%83%BC%E3%83%89%E3%81%A8%E5%AE%9F%E8%A1%8C%E6%96%B9%E6%B3%95)
  * Jieccは、IEC 61131-3テキストをIEC 61131-10 XMLに変換する無料のコマンドラインソフトウェアです。[Jieccのダウンロードと実行方法](https://www.graviness.com/iec_61131-3/jiecc.html#Header.Jiecc%E3%81%AE%E3%83%80%E3%82%A6%E3%83%B3%E3%83%AD%E3%83%BC%E3%83%89%E3%81%A8%E5%AE%9F%E8%A1%8C%E6%96%B9%E6%B3%95)を参照してください。
  * Jiecc 9.4.0の動作環境はWindows 10（1903以降）、およびLinux（WSL）Ubuntu 22.04.5 LTS以降です。
  * `jiecc --run`（jierインタプリタによる直接実行）や`scripts/run_tests.py`も、Jiecc 9.4.0以降を使用します。
  * JiecUnitは、Jiecc 9.4.0未満では`{#error}`でコンパイルを止めます。
  * Jiecc 9.10.0のjierで実行するには、JiecUnit 8.4.0以降が要ります。JiecUnit 8.2.0以前は、Jiecc 9.10.0のjierでは`bool_to_string`が`DUPLICATE_SYMBOL`になり、実行できません。
  * Jiecc 9.10.0で、`scripts/run_tests.py`のすべての検査が通ることを確認しています（WindowsとLinux）。Jiecc 9.8.0（Windows）、Jiecc 9.12.0（Windows）、jiepp 1.8.0 を同梱する Jiecc 9.14.0（Windows）でも、すべての検査が通ります（Jiecc 9.12.0 以降では、JiecUnit 8.4.0 の `test/test.iec` の `test_lreal_to_string` は一致しません。jier の `lreal_to_string` の指数表記が変わったためで、ライブラリの動作は変わりません）。Jiecc 9.6.0では、ゴールデン出力の比較（`test/golden`）の4件が一致しません。
    * `config_expression_too_large`・`config_max_tests_too_large`・`fail_fast_brief`の3件: 期待値はJiecc 9.8.0以降の出力で、Jiecc 9.8.0のjiepp 1.6.0から、インクルードされたファイルの診断の前に`In file included from`の行が付き、ファイル名がインクルードパスを含む形になったためです。
    * `timer_cycle_time`: Jiecc 9.8.0で加わったjierの`--cycle-time`を使います。
  * Jiecc 9.4.0では、これに加えて、`test/test.iec`の実行とゴールデンの`failure_formats_more`が失敗します。Jiecc 9.4.0のjierは列挙型を実行できず、`EXPECT_EQ`で列挙型を比べるテストを含むためです。jierで列挙型を使うテストには、Jiecc 9.6.0以降が要ります。
* [Sysmac Studio](https://www.fa.omron.co.jp/products/family/3077/download/software.html)（試用期間制限あり）、[KV Studio](https://www.keyence.co.jp/support/user/controls/installer/)（試用回数制限あり）、または[CODESYS](https://content.helpme-codesys.com/en/CODESYS%20Installer/_inst_start_page.html)
  * いずれも同梱シミュレータでテスト可能。必要に応じてPLC本体もご用意ください。
  * `jiecc --run`による直接実行のみで検証する場合は、ベンダIDEは不要です。

## 単体テストのサンプルの実行方法

まず、JiecUnitプロジェクトをダウンロードします。mainブランチの[Download ZIP](https://github.com/yunos0987/jiecunit/archive/refs/heads/main.zip)で取得するか、`git clone https://github.com/yunos0987/jiecunit.git`でクローンしてください。

JiecUnitプロジェクトには、単体テスト実行可能なサンプルが[samplesディレクトリ](./samples/)にあります。[samples/sample_pous.iec](./samples/sample_pous.iec)には、テスト対象POUとして以下2つが含まれます。
* `mean`ファンクション：配列入力の平均値を計算
* `RunningMean`ファンクションブロック：状態を記憶し逐次平均値を出力

[samples/sample.iec](./samples/sample.iec)には、上記POUをテストする4つのテストプログラム`test_mean`、`test_RunningMean`、`Mean_of_negative_values`（スイート`Mean`のテスト）、`RunningMeanFixture_follows_the_samples`（フィクスチャを使うテスト）が含まれています。

テストサンプルの実行方法は環境ごとに異なります。

### オムロン社製Sysmac Studioの場合の単体テストサンプルの実行方法

1. コマンドプロンプトを起動し、次のコマンドを実行します。

コマンド内の`<JiecUnit Project Root>`はJiecUnitプロジェクトをダウンロードしたディレクトリに変更してください。また、事前にjiecc.exeを`<JiecUnit Project Root>`直下におくか、jieccがあるディレクトリへパスを通しておいてください。

```
$ cd <JiecUnit Project Root>
$ jiecc .\samples\sample.iec -I. -I.\sys -t omron -o .\samples\sample.xml
```

`.\samples\sample.xml`が出力されます。

2. 出力された`.\samples\sample.xml`をSysmac StudioのIEC 61131-10インポート機能 [ ツール | IEC 61131-10 XML | インポート ] でインポートします。

単体テストを実行するためのグローバル変数、データ型、およびPOUがインポートされます。インポート完了後に次のダイアログが表示されるので、OKを押下します。

![インポート完了ダイアログ](./docs/dialog_complete_to_import.png)

3. Sysmac Studioのタスク設定でプライマリ定周期タスクに以下のようにプログラムを割り付けます（マルチビューエクスプローラ|構成・設定|タスク設定|プログラムの割付設定|）。必要に応じて、デフォルトで作成されるProgram0プログラムを削除してください。特に、`JiecUnitMain`が先頭になるように設定してください。
  * `JiecUnitMain`
  * `test_mean`
  * `test_RunningMean`
  * `Mean_of_negative_values`
  * `RunningMeanFixture_follows_the_samples`

![プログラムの割付設定](./docs/display_task_config.png)

4. ビルド（F8キー）し、シミュレータ（F5キー）や実機で実行します。
5. テストの実行結果がグローバル変数`g_console`に出力されます。

![テスト実行ログ](./docs/display_test_result.png)

テストが実行され、テストをパス（成功）したことを意味します。（画面の写真は7.x のもので、テストが2つの時点の表示です。）

以下は、テストが失敗したときの例です。テスト `test_RunningMean` の 3 サイクル目で、期待値 5 に対して実際の値が 3 だったので、失敗しています。画面の写真は 7.x の表示形式（`test_RunningMean:57@2`）です。8.0.0 以降では、`samples/sample.iec:50: Failure (cycle 2)` に続けて `Expected equality of these values:` と式・値を表示します（[失敗の出力](#失敗の出力)）。

※行番号は、XMLにコンバートする前のテキストの行番号です。これをSysmac Studio上のtest_RunningMeanの行数で表示するテクニックは、[Jieccソフトウェア](https://www.graviness.com/iec_61131-3/jiecc.html)の機能を活用します。ここでは、深く述べません。

![テスト実行NGログ](./docs/display_test_result_ng.png)

### キーエンス社製KV Studioの場合の単体テストサンプルの実行方法

1. コマンドプロンプトを起動し、次のコマンドを実行します。

コマンド内の`<JiecUnit Project Root>`はJiecUnitプロジェクトをダウンロードしたディレクトリに変更してください。また、事前にjiecc.exeを`<JiecUnit Project Root>`直下におくか、jieccがあるディレクトリへパスを通しておいてください。

```
$ cd <JiecUnit Project Root>
$ jiecc .\samples\sample.iec -I. -I.\sys -t keyence -o .\samples\sample.xml
```

`.\samples\sample.xml`が出力されます。

2. 出力された`.\samples\sample.xml`をKV StudioのIEC 61131-10インポート機能 \[ ファイル | インポート | IEC 61131-10 XMLのインポート \] でインポートします。

単体テストを実行するためのグローバル変数、データ型、およびPOUがインポートされます。インポート完了後に次のダイアログが表示されるので、OKを押下します。

![インポート完了ダイアログ](./docs/ke.dialog_complete_to_import.png)

3. KV Studioのワークスペースにおいて、毎スキャンモジュールが次のようになっていることを確認します。必要に応じて、デフォルトで作成される`Main`モジュールを削除してください。特に`JiecUnitMain`が先頭になっていることを確認してください。
  * `JiecUnitMain`
  * `test_mean`
  * `test_RunningMean`
  * `Mean_of_negative_values`
  * `RunningMeanFixture_follows_the_samples`

![毎スキャンモジュール](./docs/ke.display_modules.png)

4. 変換（Ctrl＋F9キー）し、シミュレータ（Ctrl＋F2キー）や実機で実行（シミュレータの場合、[ デバッグ | RUN ]）します。
5. テストの実行結果がグローバル変数`g_console`に出力されます。

![テスト実行ログ](./docs/ke.display_test_result.png)

テストが実行され、テストをパス（成功）したことを意味します。（画面の写真は7.x のもので、テストが2つの時点の表示です。）

以下は、テストが失敗したときの例です。テスト `test_RunningMean` の 3 サイクル目で、期待値 5 に対して実際の値が 3 だったので、失敗しています。画面の写真は 7.x の表示形式（`test_RunningMean:56@2`）です。8.0.0 以降では、`samples/sample.iec:50: Failure (cycle 2)` に続けて式・値を表示します（[失敗の出力](#失敗の出力)）。

※行番号は、XMLにコンバートする前のテキストの行番号です。これをKV Studio上のtest_RunningMeanの行数で表示するテクニックは、[Jieccソフトウェア](https://www.graviness.com/iec_61131-3/jiecc.html)の機能を活用します。ここでは、深く述べません。

![テスト実行NGログ](./docs/ke.display_test_result_ng.png)

### CODESYS社製CODESYSの場合の単体テストサンプルの実行方法

事前にCODESYSの[IEC 61131-10のインポート機能を有効化](https://content.helpme-codesys.com/en/CODESYS%20Development%20System/_cds_cmd_import_iec_61131_10.html)しておいてください。

1. コマンドプロンプトを起動し、次のコマンドを実行します。

コマンド内の`<JiecUnit Project Root>`はJiecUnitプロジェクトをダウンロードしたディレクトリに変更してください。また、事前にjiecc.exeを`<JiecUnit Project Root>`直下におくか、jieccがあるディレクトリへパスを通しておいてください。

```
$ cd <JiecUnit Project Root>
$ jiecc .\samples\sample.iec -I. -I.\sys -t codesys -o .\samples\sample.xml
```

`.\samples\sample.xml`が出力されます。

2. CODESYSにてNew ProjectにてEmpty projectを作成し、出力された`.\samples\sample.xml`をCODESYSのIEC 61131-10インポート機能 \[File | Import IEC 61131-10\] でインポートします。

インポートダイアログが表示されます。

![インポートダイアログ](./docs/co.dialog_ready_to_import.png)

3. OKボタンを押下します。

単体テストを実行するためのコンフィグレーション、リソース、グローバル変数、データ型、POUがインポートされます。

4. CODESYSのDevices画面において、インポートされたMainConfigurationを右クリックし、Update Device...から適切なデバイスを設定します。

5. POUs画面において、以下画像の通りにオブジェクトを選択し（Project Settings以外を選択し）、Devices画面のMainResourceにドラッグ＆ドロップします。

![POUs画面](./docs/co.display_ready_to_set_objects.png)

MainResouce下にオブジェクトが移動されます。

![Devices画面](./docs/co.display_complete_to_set_objects.png)

6. Devices画面において、MainResourceを右クリックし、Add Object | Task Configuration... し、追加されたTask Configurationを次のように設定します。特に`JiecUnitMain`が先頭になっていることを確認してください。
  * `JiecUnitMain`
  * `test_mean`
  * `test_RunningMean`
  * `Mean_of_negative_values`
  * `RunningMeanFixture_follows_the_samples`

![タスク構成](./docs/co.display_task_configuration.png)

7. Devices画面のLibrary Managerを選択し、AddLibraryを選択し、次の画面のようにStandard Libraryの`CONCAT`を選択した状態にし、OKボタンを押下します。

![標準ライブラリの追加](./docs/co.display_add_stdlib.png)

Standardライブラリが追加されます。

8. Generate Code（F11キー）すると、「C0174: VAR_TEMP declaration not allowed in this place」エラーが複数出力されますので、Replaceダイアログで次のように設定し、Replace Allボタンを押下します。

![Replaceダイアログ](./docs/co.dialog_replace_VAR_TEMP_to_VAR.png)

ソースコード内のすべての`VAR_TEMP`が`VAR`に置換されます。

9. Generate Code（F11キー）し、成功することを確認します。シミュレーションや実機で実行（シミュレーションの場合、[ Debug | F5 ]）します。

10. テストの実行結果がグローバル変数`g_console`に出力されます。

![テスト実行ログ](./docs/co.display_test_result.png)

テストが実行され、テストをパス（成功）したことを意味します。（画面の写真は7.x のもので、テストが2つの時点の表示です。）

以下は、テストが失敗したときの例です。テスト `test_RunningMean` の 3 サイクル目で、期待値 5.0 に対して実際の値が 3.0 だったので、失敗しています。画面の写真は 7.x の表示形式（`test_RunningMean:58@2`）です。8.0.0 以降では、`samples/sample.iec:50: Failure (cycle 2)` に続けて式・値を表示します（[失敗の出力](#失敗の出力)）。

※行番号は、XMLにコンバートする前のテキストの行番号です。これをCODESYS上のtest_RunningMeanの行数で表示するテクニックは、[Jieccソフトウェア](https://www.graviness.com/iec_61131-3/jiecc.html)の機能を活用します。ここでは、深く述べません。

![テスト実行NGログ](./docs/co.display_test_result_ng.png)

## JiecUnit開発者向け

### リポジトリ構成

* [jiecunit.iec](./jiecunit.iec)：JiecUnitユーザが使用すべき公開API。テスト記述用のマクロや関数群を定義。
* [docsディレクトリ](./docs/)：本ドキュメントで使う画像（ロゴ、各メーカーのツールの画面）を格納。
* [samplesディレクトリ](./samples/)：JiecUnitの使い方サンプル。テスト対象POU（sample_pous.iec）とテストコード（sample.iec）を含む。
* [srcディレクトリ](./src/)：JiecUnit本体のソースコード。コア機能、テスト実行エンジン、設定ファイルなど。
* [sysディレクトリ](./sys/)：JiecUnitの動作に必要な補助的コード。型変換ファンクション、コンソール出力、メーカー依存の補助関数など。
* [testディレクトリ](./test/)：JiecUnit自体の単体テストコード。各種マクロ・内部関数の動作検証用テストファイル（test_jiectest.iec等）を含む。[test/golden](./test/golden/)には、失敗の出力やランナーの挙動（スキップ、タイムアウト、フィクスチャ、再実行など）を、期待する出力（`.out`）と比べるケースを置く。
* [scriptsディレクトリ](./scripts/)：開発補助スクリプト。マクロ生成（generate_macros.py）、テスト一括実行（run_tests.py）、メッセージ引数省略形と`_MSG`形の展開結果一致・式のテキストの検証（check_macro_expansion.py）、ゴールデン出力の比較（check_golden.py）、JUnit XMLへの変換（jiecunit_to_junit.py）、これらのスクリプトが共通に使うjieccの探索・エラー行の判定（jiecc_common.py）を含む。
* checkディレクトリ：手動でコンパイルしたときの出力先（[JiecUnitのテスト方法](#jiecunitのテスト方法)の手順で作る。git の管理外）。
* [README.md](./README.md)：本ドキュメント。使い方・構成・サポート状況などを記載。
* [AGENTS.md](./AGENTS.md)：生成AI（AIエージェント）向けのリポジトリ運用ルール。CLAUDE.mdは、これを取り込むだけのファイル。
* [CONTRIBUTING.md](./CONTRIBUTING.md)：貢献の流れ、コーディング規約（命名規則・フォーマット・テストの書き方など）、バージョン管理の運用ルール。
* [CHANGELOG.md](./CHANGELOG.md)：変更履歴。
* [SECURITY.md](./SECURITY.md)：セキュリティポリシー。脆弱性の報告方法。
* [.githubディレクトリ](./.github/)：GitHub Actionsの設定（workflows/ci.yml）とDependabotの設定。CIのテストジョブは、版を決めたjiecc（`ci.yml`の`JIECC_VERSION`。SHA-256が違えば失敗する）を取得してWindowsとLinuxの両方で実行する。毎週の実行だけは最新のjiecc（jiecc.zipとjiecc.tgz）を使う。どちらの環境でも、それぞれ、手元と同じ`scripts/run_tests.py`（オプションなし）を実行する。全スイートのコンパイル、jier（`jiecc --run`）によるテスト実行、マクロ展開の一致検証、ゴールデン出力の比較、スクリプトの自己テストのどれかが失敗すると、ワークフローは失敗する（ジョブは30分で打ち切る）。
* [LICENSE](./LICENSE)：ライセンス情報。
* [VERSION](./VERSION)：バージョン管理用ファイル。

### JiecUnitのテスト方法

まず、以下のコマンドで一括検証することを推奨します（全ターゲットのコンパイル確認、jierインタプリタによるテスト実行、メッセージ引数省略形と`_MSG`形の展開結果一致検証、およびゴールデン出力の比較を一度に行います）。

```
$ cd <JiecUnit Project Root>
$ python scripts/run_tests.py
```

* コンパイルは最大4本の`jiecc`を同時に実行します（`--jobs N`で1〜4を指定。既定は4）。jierによる実行とマクロ展開の検証は1本ずつ実行します。
* コンパイルと実行の`jiecc`には`-Werror`と`-Wundef`を付けます。警告が1件でも出ると失敗になります。

マクロ展開の同値検証だけを単独で実行したい場合は、以下のコマンドを使用します。

```
$ python scripts/check_macro_expansion.py
```

ゴールデン出力の比較だけを実行する場合は、以下のコマンドを使用します。出力の形式を変えたときは`--update`で期待値を作り直し、差分（`git diff test/golden`）を確認してからコミットします。

```
$ python scripts/check_golden.py
$ python scripts/check_golden.py --update test/golden/failure_formats.iec
```

個別にjierインタプリタで実行する場合は、以下のコマンドを使用します。

```
$ jiecc --run test/test.iec -I. -I./sys --max-cycles 100000
```

* `jiecc --run`は、`JiecUnitMain`が集計を表示した時点で`halt`を呼んでスキャンを止め、プロセスの終了コードがテスト結果を反映します（全テスト合格なら0、失敗があるか登録時の致命的エラーなら1）。`scripts/run_tests.py`は標準出力の`[ PASSED ]`/`[ FAILED ]`行で判定し、加えて終了コードが0以外なら失敗とします。
* `--max-cycles`オプションは、集計後に自分で止まるため必須ではありませんが、テストが終わらない場合の上限として付けておくことを勧めます。jierは1秒に50サイクル程度しか実行できないため、100000サイクルは約33分かかります。`scripts/run_tests.py`の`--max-cycles`の既定値（100000）も同じで、止まらない実行は、実際には先に`--timeout`（既定600秒）で打ち切られます。

ベンダIDEへの取り込みを確認する場合は、ターゲットの環境ごとに以下のコマンドを実行し、上述と同じ手順を実行します。

```
$ cd <JiecUnit Project Root>
$ mkdir check
$ cd check
$ jiecc -I.. -I..\sys ..\test\test.iec -o .\test.xml -t omron
or
$ jiecc -I.. -I..\sys ..\test\test.iec -o .\test.xml -t keyence
or
$ jiecc -I.. -I..\sys ..\test\test.iec -o .\test.xml -t codesys
```

### ターゲットごとのアサーションの対応

✓はjieccの変換とjierの実行で確認したもの、―は使えないもの（前処理のエラーか未定義のマクロになる）です。MITSUBISHIは変換だけを確認しており、動作は保証しません。7.0.0 より後に追加した機能（`*_FLOAT_EQ`/`*_DOUBLE_EQ`、配列、部分文字列、フィクスチャ、ヘルパー、結果の変数）は、OMRON の Sysmac Studio で、サンプル（`samples/sample.iec`。スイートとフィクスチャのテストを含む）の取り込み・ビルド・実行と、所要時間の表示を確認しました（2026-11-10）。JiecUnit 自身のテスト（`test/test.iec`。配列、部分文字列、`SCOPED_TRACE`、TIME の表示などを含む。当時は 56 テスト。今は 64 テスト）も、Sysmac Studio でビルドして実行し、56 件中 55 件合格・1 件スキップになることを確認しました（2026-11-10。スキップは `lreal_to_string` の出力の形のテストで、出力の形が PLC メーカーごとに違うため jier でだけ確かめます。当時は jier でもスキップしていました）。KV Studio・CODESYS への取り込みとビルドは確認していません。

| アサーション | OMRON | KEYENCE | CODESYS | MITSUBISHI | jier |
|---|:-:|:-:|:-:|:-:|:-:|
| `EQ`/`NE`/`LT`/`LE`/`GE`/`GT` の 32bit 以下の整数、`REAL`/`LREAL`、`STRING`。`EQ`/`NE` の 32bit 以下のビット列、`BOOL` | ✓ | ✓ | ✓ | ✓ | ✓ |
| 同上の 64bit の型（`LINT`/`ULINT`/`INT64`/`UINT64`。`EQ`/`NE` は `LWORD`/`BIT64` も） | ✓ | ― | ✓ | ― | ✓ |
| `TIME`（`EQ`/`NE`/`LT`/`LE`/`GE`/`GT`） | ✓ | ✓ | ✓ | ― | ✓ |
| `DATE`/`TOD`/`DT` | ✓ | ― | ✓ | ― | ✓ |
| `NEAR`/`NEAR_REL`/`DOUBLE_EQ`/`FLOAT_EQ`、`EQ_ARRAY_<T>`（`<T>` の対応は上と同じ）、`STR_CONTAINS`、型を問わない `EQ`（`=` で比べられる型） | ✓ | ✓ | ✓ | ✓ | ✓ |
| 所要時間の表示 | ✓ | ✓ | `(n/a)` | `(n/a)` | `(n/a)` |

### 各メーカーのIEC 61131-3言語サポート状況

| 項目             | OM (Sysmac) | KE (KV) | CO (CODESYS) |
|------------------|:-----------:|:-------:|:------------:|
| データ型 SINT    | ✓           |         | ✓            |
| データ型 INT     | ✓           | ✓       | ✓            |
| データ型 DINT    | ✓           | ✓       | ✓            |
| データ型 LINT    | ✓           |         | ✓            |
| データ型 USINT   | ✓           |         | ✓            |
| データ型 UINT    | ✓           | ✓       | ✓            |
| データ型 UDINT   | ✓           | ✓       | ✓            |
| データ型 ULINT   | ✓           |         | ✓            |
| データ型 REAL    | ✓           | ✓       | ✓            |
| データ型 LREAL   | ✓           | ✓       | ✓            |
| データ型 BYTE    | ✓           |         | ✓            |
| データ型 WORD    | ✓           |         | ✓            |
| データ型 DWORD   | ✓           |         | ✓            |
| データ型 LWORD   | ✓           |         | ✓            |
| データ型 TIME    | ✓           |         | ✓            |
| データ型 BOOL    | ✓           | ✓       | ✓            |
| データ型 DATE    | ✓           |         | ✓            |
| データ型 TIME_OF_DAY    | ✓           |         | ✓            |
| データ型 DATE_AND_TIME    | ✓           |         | ✓            |
| データ型 STRING  | ✓           | ✓       | ✓            |
| データ型 WSTRING |             |         | ✓            |
| 構造体          | ✓           | ✓       | ✓            |
| FB              | ✓           | ✓       | ✓            |
| 配列            | ✓           | ✓       | ✓            |

## ライセンス

このプロジェクトはMIT Licenseのもとで公開されています。詳細は[LICENSE](./LICENSE)ファイルをご参照ください。

## その他の情報

[Graviness Blog](http://blog.graviness.com/?eid=949303)もご参照ください。
