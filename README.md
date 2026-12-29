# 미션 2-1 | 나만의 용돈기입장

- 작성자: 강관식
- 과제: Python과 Git 심화 — 파일 입출력 기반 콘솔 가계부
- 저장소: [kksdooly9-cell/01month-01](https://github.com/kksdooly9-cell/01month-01)
- 개발 기술: Python 3.10 이상(표준 라이브러리만 사용), JSONL, CSV, Git/GitHub
- 필수 기능 10개 및 선택 보너스 4개를 구현하였다.
- 검증: 2026-12-23 Linux/Windows 자동 테스트 21/21 통과; 2026-12-24 평가 항목 #14 보완 후 Linux(Python 3.12.16) 자동 테스트 22/22 통과; 2026-12-29 대화형 입력 개선 후 Linux(Python 3.12.16) 및 Windows 작성자 PC 자동 테스트 각각 25/25 통과.

## 1. 미션 목적

수입·지출 내역을 추가, 조회, 검색, 수정, 삭제하고 월별 예산과 카테고리를 관리하는 프로그램이다. 거래·카테고리·예산을 각각 독립 파일로 저장해 프로그램을 종료해도 정보가 유지되도록 한다. 입력 검증, 스트리밍 읽기, 원자적 파일 교체, 오류 안내를 통해 데이터 안정성과 유지보수성을 높인다.

## 2. 실행 방법 (Windows PowerShell / VS Code)

Python 3.10 이상과 Git을 설치한 환경에서 아래 명령을 실행한다. 별도의 pip 설치는 필요 없다.

### 2.1 최초 내려받기

기존 파일이 없는 폴더에 내려받는다. 이미 Git 저장소를 복제했다면 clone 대신 해당 폴더에서 `git pull --ff-only origin main`을 사용한다.

```powershell
New-Item -ItemType Directory -Force C:\Users\kang\01month
Set-Location C:\Users\kang\01month
git clone https://github.com/kksdooly9-cell/01month-01.git 2-1
Set-Location 2-1
code .
py --version
py -m budget_app -help
```

Windows에서는 `py`, Linux/macOS 및 python 명령을 사용할 수 있는 환경에서는 `python`으로 실행한다. 소스 폴더(README.md와 budget_app 폴더가 있는 위치)에서 아래 명령을 실행한다.

```powershell
py -m budget_app category list
py -m budget_app add
py -m budget_app list -limit 10
```

첫 실행 시 `data` 폴더와 3개 JSONL 파일이 자동 생성된다. 데이터를 별도로 저장하려면 명령 앞에 `-data-dir`을 지정한다.

```powershell
py -m budget_app -data-dir .\practice-data list
```

도움말은 최상위와 각 하위 명령에서 사용할 수 있다. 과제 규칙에 따라 `-help`, `-month` 등 한 개의 하이픈을 표준으로 사용한다. 원문 예제와의 호환성을 위해 두 개의 하이픈(`--month` 등)도 동일하게 처리한다.

## 3. 저장 구조

JSONL(JSON Lines)은 **한 줄에 JSON 객체 하나**를 저장하는 UTF-8 텍스트 파일 형식이다. 3개 핵심 데이터 파일은 최초 실제 명령 실행 시 생성되며, 다음 실행에서도 읽어 재사용한다.

| 파일 | 역할 | 저장 필드 |
|---|---|---|
| `data/transactions.jsonl` | 수입·지출 내역 | id, type, date, amount, category, memo, tags, created_at |
| `data/categories.jsonl` | 카테고리 목록 | name |
| `data/budgets.jsonl` | 월별 예산 | month, amount |
| `data/recurring.jsonl` | 선택 보너스: 반복 거래 규칙 | id, day, type, category, amount, memo, tags |

반복 규칙 파일은 최초 등록 시에만 만들므로 일반적인 실행에서 핵심 데이터는 정확히 3개 파일이다. `.lock`은 데이터 파일이 아니라 동시 실행을 제한하기 위한 잠금 파일이다.

저장 형식 예시(설명용 데이터):

```json
{"id":"b4c7026fe2094b3e9ddc218aaa7af168","type":"expense","date":"2026-12-03","amount":12000,"category":"food","memo":"점심","tags":["식사","외식"],"created_at":"2026-12-03T03:00:00.000000+00:00"}
```

```json
{"name":"food"}
```

```json
{"month":"2026-12","amount":50000}
```

거래 id는 기본적으로 UUID4를 사용한다. 날짜 내림차순, 동일 날짜일 때 생성 시각 내림차순(동일 시각은 id로 결정)으로 저장한다. `list`와 `search`는 저장 순서대로 한 줄씩 읽기 때문에 전체 리스트를 메모리에 만들거나 다시 정렬할 필요가 없다.

처음 카테고리 파일이 없으면 food, transport, rent, shopping, health, leisure, education, salary, allowance, other를 자동 등록한다. 사용자가 모든 카테고리를 삭제하여 파일이 빈 경우에는 다시 자동 등록하지 않고 `category add`를 안내한다.

**개인정보 보호:** 이 저장소는 공개 저장소다. `data/`, JSONL, 백업 ZIP, 출력 CSV, 로그는 기본적으로 Git에서 제외한다. `examples/sample.csv`만 가상의 예제 데이터로 제공한다. 개인 데이터 파일을 강제 추가(`git add -f`)하지 않는다. 현재 폴더 밖에 데이터를 저장해도 된다.

## 4. 필수 기능 실행 예시

### 4.1 거래 추가 (add)

```powershell
py -m budget_app add
```

입력 예: 날짜 2026-12-03 → 타입 2 → 카테고리 food → 금액 12000 → 메모 점심 → 태그 식사,외식. 날짜를 비우면 실행 당일을 적용하며 메모와 태그는 생략할 수 있다. 등록 성공 후 생성된 id를 출력한다.

- 타입은 `1`(수입) 또는 `2`(지출)로 선택할 수 있다. 기존 영문 `income`, `expense`와 한글 `수입`, `지출`, 안내 문구 `income(수입)`, `expense(지출)`도 허용한다. 저장 및 검색·수정·CSV 등 다른 명령의 타입 형식은 기존 `income`, `expense`를 유지한다.
- 날짜, 타입, 카테고리, 금액은 입력 즉시 검증하며 오류 시 해당 항목만 다시 입력한다. 금액은 쉼표 없이 0보다 큰 정수로 입력한다.
- 메모는 자유 문자열, 태그는 쉼표 구분이며 모두 선택 항목이다. 모든 입력을 완료한 뒤 최종 검증하여 저장한다. 입력 중 Ctrl+C 또는 EOF로 취소하면 거래를 추가하지 않는다.

```text
=== 거래 추가 ===
날짜 YYYY-MM-DD (Enter: 2026-12-29): 2026-12-29
타입 [1=수입(income), 2=지출(expense)]: 3
입력 오류: 거래 타입은 income(수입) 또는 expense(지출)이어야 한다. 다시 입력한다.
타입 [1=수입(income), 2=지출(expense)]: 2
등록 카테고리: food, transport, rent, shopping, health, leisure, education, salary, allowance, other
카테고리: food
금액(원, 양수 정수): 0
입력 오류: 금액/개수는 0보다 커야 한다. 다시 입력한다.
금액(원, 양수 정수): 12000
메모(선택): 점심
태그(쉼표 구분, 선택): 점심,외식
저장 성공! 거래 id: (자동 생성)
```

### 4.2 목록 (list)

```powershell
py -m budget_app list
py -m budget_app list -limit 5
```

기본 20건, 최신 거래부터 출력한다. 전체 ID를 표시해 수정·삭제에 사용할 수 있다.

### 4.3 검색 (search)

```powershell
py -m budget_app search -from 2026-12-01 -to 2026-12-31
py -m budget_app search -category food -type expense -q 점심 -tag 식사
py -m budget_app search -tag 식사 -limit 5
```

기간 양 끝 날짜도 포함한다. 여러 조건은 AND(모두 만족)로 결합한다. 메모는 부분 문자열 검색, 태그는 개별 태그 일치(둘 다 대소문자 무시)다. 검색 결과는 최신순이다.

### 4.4 월별 요약 (summary)

```powershell
py -m budget_app summary -month 2026-12 -top 3
```

총수입, 총지출, 잔액(수입-지출), 지출 카테고리 합계 TOP N(기본 5)을 출력한다. 데이터가 없는 달에는 '데이터 없음'이라고 표시한다. 해당 월 예산이 있으면 사용률과 초과 여부를 출력한다.

### 4.5 월 예산 설정 및 조회 (budget)

```powershell
py -m budget_app budget set -month 2026-12 -amount 50000
py -m budget_app budget list
py -m budget_app budget list -month 2026-12
py -m budget_app summary -month 2026-12
```

같은 월 예산을 다시 설정하면 기존 값을 변경한다. 사용률은 월별 총지출 / 해당 월 예산 × 100이며 예산과 같으면 초과가 아니다.

### 4.6 카테고리 (category)

```powershell
py -m budget_app category add -name 문화
py -m budget_app category list
py -m budget_app category remove -name 문화
```

`-name`을 생략하면 대화형으로 입력한다. 사용 중인 카테고리는 거래 또는 반복 규칙이 남아 있는 경우 삭제를 막아 참조 무결성을 유지한다.

### 4.7 거래 수정 (update) — 옵션 방식으로 고정

```powershell
py -m budget_app list
py -m budget_app update -id 거래ID -amount 15000 -memo "점심 및 간식" -tags "식사,간식"
```

`거래ID` 대신 list에 표시된 실제 id를 입력한다. 변경할 옵션만 지정한다. 변경 가능한 필드는 date, type, category, amount, memo, tags다. 메모나 태그를 비우려면 빈 문자열 전달을 지원하는 터미널(PowerShell 7.3+ 등)에서 `-memo ""`, `-tags ""`를 지정한다. 날짜가 바뀌면 최신순 저장 위치도 바뀐다. id와 생성 시각은 유지된다.

### 4.8 거래 삭제 (delete)

```powershell
py -m budget_app delete -id 거래ID
```

존재하지 않는 id는 오류로 안내하고 기존 파일을 변경하지 않는다. 삭제는 즉시 반영되므로 실행 전 id를 확인하고 필요하면 backup을 실행한다.

### 4.9 CSV 가져오기 및 내보내기 (import/export)

```powershell
# 연습용 데이터 5개를 등록한다. 같은 파일을 반복 import하면 새 거래로 추가된다.
py -m budget_app import -from examples/sample.csv
py -m budget_app export -out exports/december.csv -month 2026-12
py -m budget_app export -out exports/range.csv -from 2026-12-01 -to 2026-12-31
```

CSV는 UTF-8, 헤더 포함이다(가져오기는 UTF-8 BOM도 허용). 출력 폴더가 없으면 자동 생성한다. 저장 파일의 훼손을 막기 위해 이미 존재하는 출력 파일은 덮어쓰지 않고 오류를 반환한다. export는 월 또는 시작일과 종료일 중 하나를 반드시 지정해야 한다.

| 열 | 필수 | 규칙 |
|---|:---:|---|
| date | Y | YYYY-MM-DD, 실제 달력 날짜 |
| type | Y | income 또는 expense |
| category | Y | 사전에 등록된 카테고리 |
| amount | Y | 0보다 큰 정수(원) |
| memo | N | 일반 문자열 |
| tags | N | 쉼표로 구분된 문자열(여러 태그는 CSV 큰따옴표로 감싼다) |

```csv
date,type,category,amount,memo,tags
2026-12-03,expense,food,12000,점심,"식사,외식"
```

가져오기는 모든 행을 검증한 뒤 일괄 반영한다. 한 행이라도 잘못되면 기존 파일을 변경하지 않는다. 새 id를 발급하므로 백업 복원과 CSV 재등록은 다르다. 중복 import는 자동 탐지하지 않는다. 내보내기는 id/created_at을 제외한 과제의 6열 스키마로 진행한다. Excel에서 출처가 신뢰되지 않는 CSV를 열 때 수식처럼 해석될 수 있는 메모·태그는 텍스트로 가져온다.

### 4.10 오류 확인

```powershell
py -m budget_app budget set -month 2026-99 -amount 0
$LASTEXITCODE
py -m budget_app list -help
```

잘못된 날짜, 0 또는 음수/소수 금액, 미등록 카테고리, 타입, 없는 id, 손상된 파일, 잘못된 CSV는 오류 원인과 해결 방법을 표시한다. 정상 종료 코드는 0, 일반 실행 오류는 1, 잘못된 명령 인자 또는 입력 중단(EOFError)은 2, 사용자가 Ctrl+C로 취소하면 130이다. command_guard()에서 EOFError 발생 시 종료 코드 2를 명시적으로 부여하여 일반 실행 오류와 구분한다.

## 5. 보너스 과제

### 백업

```powershell
py -m budget_app backup
```

`data/backups/ledger-날짜-시간-마이크로초.zip`에 3개 핵심 데이터 파일과 있으면 반복 규칙 파일을 압축한다. ZIP CRC 검사로 백업을 확인한다. 복구는 프로그램이 실행되고 있지 않은 상태에서 기존 data 폴더를 별도 백업한 후 ZIP에서 필요한 JSONL을 원래 위치에 덮어쓰는 방식이다. 자동 복구 명령은 제공하지 않는다.

### 반복 거래

```powershell
py -m budget_app recurring add -day 31 -type expense -category rent -amount 50000 -memo 월세
py -m budget_app recurring list
py -m budget_app recurring generate -month 2027-02
py -m budget_app recurring remove -id 반복규칙ID
```

월급·월세 등 매월 같은 거래를 등록한 후 지정 월의 거래를 생성한다. 31일이 없는 달은 해당 월의 마지막 날짜를 사용한다. 규칙 id와 월로 UUID5를 생성하므로 동일 월에 반복 실행해도 동일 거래가 추가되지 않는다. 이미 생성된 거래를 직접 삭제한 경우 다시 생성할 수 있으며 규칙을 삭제해도 기존 거래는 유지된다.

### 콘솔 표와 원자적 저장

한글과 영문의 표시 폭을 계산하여 거래 표를 정렬한다. 별도 라이브러리를 사용하지 않는다. 저장 시 동일 폴더의 임시 파일에 기록, flush/fsync 수행 후 `os.replace()`로 원본을 교체한다. 쓰기·검증 실패 시 임시 파일을 삭제하고 기존 파일을 보존한다. Windows/Linux용 운영체제 잠금으로 여러 명령의 동시 수정 충돌을 예방한다.

## 6. 프로그램 구조와 기술 선택 이유

```text
01month-01/
├── budget_app/
│   ├── __init__.py       # 패키지
│   ├── __main__.py       # python -m 실행 시작점
│   ├── cli.py            # argparse, input, 명령 분기
│   ├── models.py         # dataclass, 유효성 검증
│   ├── storage.py        # JSONL 저장소, yield, 원자적 교체, 잠금
│   ├── service.py        # 거래 CRUD, 요약, 예산, CSV, 보너스
│   ├── decorators.py     # 예외·실행 시간·종료 코드
│   └── formatters.py     # 한글 콘솔 표
├── tests/test_ledger.py  # 자동 단위·통합·실패 테스트
├── examples/sample.csv   # 가상의 테스트 거래 5건
├── logs/                 # 검증 및 실행 증빙
├── .gitignore
└── README.md
data/는 실제 명령을 처음 실행하면 생성된다.
```

| 기술/설계 | 선택 이유 |
|---|---|
| Python 표준 라이브러리 | 별도 설치 없이 실행하며 과제 제약을 충족한다. |
| argparse | 하위 명령, 옵션, 도움말, 잘못된 인자에 대한 표준 종료 코드를 지원한다. |
| JSONL + CSV | JSONL은 타입·배열·메타데이터를 보존하는 내부 원본 저장 형식, CSV는 Excel 등과의 호환성이 높은 외부 데이터 교환 형식으로 사용한다. 장단점 비교와 선택 근거는 아래 참조. |
| dataclass + 타입 힌트 | Transaction, Budget의 필드와 함수 입출력 계약을 명확하게 정의한다. |
| 제너레이터 | 파일 전체를 읽지 않고 필요한 거래부터 순차 반환한다. list의 limit 적용 시 필요한 행만 읽는다. |
| 데코레이터 | `@command_guard`로 공통 오류 처리 및 실행 시간 로그를 분리한다. |
| 모듈 분리 | 모델 → 저장소 → 서비스 → CLI 역할을 분리해 변경과 테스트를 쉽게 한다. |
| 원자적 교체 및 잠금 | 검증 실패, 저장 실패 및 동시 실행 중 데이터 손실 위험을 줄인다. |

### 6.1 JSONL과 CSV 저장 포맷 비교 (평가 항목 #14)

JSONL(JSON Lines)은 줄마다 독립적인 JSON 객체를 저장하는 형식이고, CSV(Comma-Separated Values)는 헤더와 쉼표로 구분된 표 형태의 레코드를 저장하는 형식이다.

| 비교 항목 | JSONL | CSV |
|---|---|---|
| 장점: 데이터 표현 | 숫자, 문자열, 배열 등 JSON 타입을 그대로 표현한다. `tags` 리스트 및 `id`, `created_at`을 보존한다. | 행과 열이 단순하여 Excel, 스프레드시트, 다른 프로그램과 데이터를 교환하기 편리하다. |
| 장점: 읽기·처리 | 한 줄씩 독립적으로 파싱할 수 있어 제너레이터 기반 조회와 오류 위치 확인에 유리하다. | 헤더 기반으로 열 이름을 확인할 수 있고 `csv.DictReader`로 레코드 단위 처리가 가능하다. 단순한 표에서는 일반적으로 파일이 작다. |
| 단점: 파일 크기·가독성 | 레코드마다 필드 이름과 JSON 구문이 반복되어 단순한 표보다 파일이 커질 수 있고 Excel에서 바로 표로 보기 어렵다. | 배열 및 숫자 타입을 직접 표현하지 못하므로 문자열 변환과 스키마 기반 검증이 필요하다. |
| 단점: 수정·특수문자 | 인덱스가 없는 파일 기반 저장소로, 본 구현의 수정·삭제는 파일 전체를 다시 기록한다. 손상된 행은 오류 처리가 필요하다. | 쉼표, 큰따옴표, 줄바꿈이 있는 값은 인용·이스케이프 처리가 필요하다. 헤더나 열 수가 달라지면 가져오기에 실패할 수 있다. |
| 호환성 및 보존 범위 | Python `json`으로 읽고 쓰며 프로그램 내부 원본과 ZIP 백업에 적합하다. | Excel 등에서 활용하기 좋지만 본 과제의 6열 CSV에는 `id`·`created_at`이 없으므로 재가져오기는 원본 복원이 아니라 신규 거래 등록이다. |
| 본 프로그램의 적용 | `transactions.jsonl`, `categories.jsonl`, `budgets.jsonl` 및 선택적인 반복 거래 규칙의 영구 저장 | `import`와 `export`에서 거래 자료의 일괄 등록과 외부 공유 |

**선택 이유:** 내부 데이터에는 정수 금액, 태그 배열, 거래 ID, 생성 시각을 손실 없이 보존해야 하고, 최신순 거래 조회 시 필요한 레코드만 읽어야 하므로 JSONL을 채택하였다. CSV는 사용자가 Excel에서 거래를 확인하거나 외부 거래 자료를 일괄 등록하는 데 적합하여 보조 교환 형식으로 채택하였다. 두 형식 모두 순차 읽기가 가능하며, JSONL이라는 형식 자체가 임의 검색·수정 속도나 자동 복구를 보장하지는 않는다.

**같은 거래의 표현 예시**

JSONL (내부 원본, 실제 저장 필드):

```json
{"id":"b4c7026fe2094b3e9ddc218aaa7af168","type":"expense","date":"2026-12-03","amount":12000,"category":"food","memo":"점심, 간식","tags":["식사","외식"],"created_at":"2026-12-03T03:00:00.000000+00:00"}
```

CSV (외부 교환용, 6열):

```csv
date,type,category,amount,memo,tags
2026-12-03,expense,food,12000,"점심, 간식","식사,외식"
```

CSV의 금액은 읽을 때 문자열로 전달되므로 양의 정수로 검증·변환하고, 태그는 쉼표 기준으로 분리하여 JSONL 배열로 저장한다. CSV 출력 시 `csv.DictWriter`가 필요한 필드를 인용 처리한다. CSV에는 원본 ID와 생성 시각, 월별 예산, 카테고리 설정, 반복 규칙이 포함되지 않으므로 전체 보존에는 `backup` 명령을 사용한다.

**소스 및 검증 근거**

- `budget_app/storage.py`의 `JsonlStore.rows()`와 `save()`: `json.loads()`, `json.dumps()`, `yield`를 활용해 한 줄씩 읽고 JSON 타입을 보존하며 원자적으로 저장한다.
- `budget_app/service.py`의 `import_csv()`와 `export_csv()`: `csv.DictReader` 및 `csv.DictWriter`로 6열 교환 형식을 처리한다. 가져오기 오류 시 기존 거래를 변경하지 않는다.
- `budget_app/cli.py`: 최상위 및 import/export 도움말에 각각의 형식과 용도, CSV 재등록 시 신규 ID 발급 및 백업과의 차이를 명시한다.
- `tests/test_ledger.py`의 `test_22_jsonl_csv_format_tradeoffs`: JSONL 타입·메타데이터 보존, CSV 특수문자 처리, 6열 내보내기 및 재가져오기 시 새 ID 발급과 값 보존을 실제 파일로 검증한다.

### 핵심 구현 설명 및 예상 평가 질문

1. **제너레이터가 필요한 이유는?** `JsonlStore.rows()`의 `yield row`와 `TransactionRepository.iter_transactions()`가 한 줄씩 조회한다. `list`는 `itertools.islice`로 제한한 건수만 소비한다. 저장 파일 자체의 최신순을 유지하므로 조회 때 전체 정렬을 하지 않는다. 기존 거래 읽기와 신규 데이터 병합에도 yield/heapq.merge를 사용한다.
2. **파일 수정 중 문제 발생 시 어떻게 보호하는가?** `atomic_text()`에서 임시 파일 생성 → 쓰기·fsync → os.replace 순서로 처리한다. 원본은 마지막까지 보존되며 오류 발생 시 임시 파일을 삭제한다. 한 파일 단위의 원자성으로, 여러 파일에 대한 DB 수준 트랜잭션이나 전원 차단 후 완전한 내구성을 보장하지는 않는다.
3. **클래스와 타입 힌트의 의미는?** dataclass로 거래와 예산의 필드를 정의하고 저장소 클래스는 파일의 읽기·쓰기를 담당한다. 예를 들어 `iter_transactions() -> Iterator[Transaction]`은 거래 객체를 순차 반환한다는 계약을 전달한다.
4. **예외 처리는 왜 데코레이터로 분리했는가?** 명령별 동일한 try/except와 시간 계산을 반복하지 않고 run_command에 한 번 적용한다. 오류 메시지와 정상/비정상 종료 코드를 일관되게 남긴다. 실행 기록은 stderr에 표시하며 영구 로그 파일로 자동 축적하지 않는다.
5. **카테고리와 예산을 분리한 이유는?** 카테고리 중복·참조 무결성과 월별 예산의 유일성을 독립적으로 관리하기 위함이다. 실거래에는 등록된 카테고리만 사용한다.
6. **왜 JSONL과 CSV를 함께 사용하는가?** JSONL은 배열·정수와 거래 메타데이터를 보존하는 내부 원본이고 CSV는 표 형태 자료 교환에 적합하다. 각각의 장점과 단점을 6.1절에 비교하였다.
7. **한계는 무엇인가?** 파일 기반이므로 추가/수정/삭제 시 기존 파일을 원자적으로 다시 쓰는 O(N) 작업이 필요하다. CSV import는 오류 발생 시 전체 취소를 위해 신규 행들을 메모리에 보관한다. list/search는 스트리밍이며 요약은 거래를 순차 읽고 카테고리별 합계만 저장한다. 디스크 직접 편집은 권장하지 않는다.

## 7. 검증 및 평가 항목

실제 프로그램 실행과 별도의 임시 데이터 폴더를 사용하여 자동 검증한다.

```powershell
py -m unittest discover -s tests -v
```

| 평가 항목 | 구현/검증 |
|---|---|
| 1 거래 추가 및 id, 항목별 재입력, 취소 | test_02, test_10, test_23~test_25 |
| 2 최신순 목록 및 limit, 스트리밍 | test_03, test_18 |
| 3 조건 검색 | test_04 |
| 4 월 요약 및 TOP N | test_05 |
| 5 월 예산 저장·조회, 초과 경고 | test_05 |
| 6 카테고리 추가·조회·삭제·사용 중 보호 | test_06, test_19 |
| 7 옵션 기반 거래 수정, 검증 | test_07, test_08, test_21 |
| 8 거래 삭제 및 없는 id | test_08 |
| 9 CSV import/export, 일괄 검증 | test_09, test_11, test_12, test_20, test_22 |
| 평가 항목 #14 JSONL·CSV 장단점 및 선택 근거 | 6.1절 비교표, test_22 |
| 10 3개 파일 영구 저장, 문서, 모듈 및 도움말 | test_01, test_02, test_17 |
| 예외/원자적 저장/백업/반복 거래 | test_10~test_16, test_21 |

### 7.1 기존 검증 결과 (2026-12-23)

| 검증 환경 | Python | 통과 / 전체 | 실패·오류 | 실행 시간 | 판정 |
|---|---|---:|---:|---:|---|
| Linux 개발 환경 | 3.12 | 21 / 21 | 0 | 10.071초 | PASS |
| Windows 11 작성자 PC (VS Code / PowerShell) | 3.14.11 | 21 / 21 | 0 | 30.426초 | PASS |

작성자 PC에서 실제로 `python -m budget_app -help`와 `python -m budget_app category list`를 실행하여 12개 명령어, 기본 카테고리 10종, 세 가지 JSONL 데이터 파일과 잠금 파일의 정상 생성을 확인하였다. Windows 전체 자동 테스트 결과는 `Ran 21 tests in 30.426s`, `OK`이다. 수동 거래 등록·월별 요약 출력은 공유된 기록에 없으며, 해당 기능의 검증 근거는 자동 통합 테스트와 기존 Linux CLI 실행 증빙이다.

### 7.2 검증 및 문제 해결 증빙

| 파일 | 증빙 내용 |
|---|---|
| [logs/test-results.txt](logs/test-results.txt) | 기존 Linux 자동 테스트 21개 통과 |
| [logs/terminal-demo.txt](logs/terminal-demo.txt) | 기존 Linux CLI 직접 실행 증빙 |
| [logs/windows-test-results.txt](logs/windows-test-results.txt) | Windows 실제 자동 테스트 21개(12-23) 및 25개(12-29) 전체 출력 |
| [logs/windows-verification.md](logs/windows-verification.md) | Windows 환경 구축, Git 복제, Python 설치, 데이터 초기화, 오류 해결 및 12-29 패치·수동 입력·자동 테스트 검증 결과 |

### 7.3 Windows 환경 문제 해결 과정

- Git 복제 시 `.git: Permission denied`가 발생하였다. 미션 폴더의 소유권·수정 권한 확인 및 부여 절차를 거쳐 다시 복제하였으며, `git status`에서 main 브랜치 동기화 및 깨끗한 작업 트리를 확인하였다.
- Python 실행 명령을 인식하지 못해 WindowsApps 실행 별칭을 확인하고 `winget install Python.Python.3.14`로 Python 3.14.11을 설치하였다. `python --version`과 `py --version` 모두 정상 출력되었다.
- 이전 `first2` 폴더에서 발생한 `No module named budget_app` 오류는 `C:\Users\kang\01month\2-1`로 이동하여 해결하였다.
- 소스 및 테스트는 검증된 버전을 유지하고, Windows에서 재실행한 실제 결과로 문서와 실행 증빙을 보완하였다.

Windows/Linux 실행 시간은 시스템 조건이 다르므로 직접적인 성능 비교 수치로 해석하지 않는다. 실제 개인 거래 데이터는 공개 저장소에 포함하지 않는다.

### 7.4 평가 항목 #14 보완 검증 (2026-12-24)

| 환경 | 테스트 | 결과 |
|---|---|---|
| Linux / Python 3.12.16 | `python -m unittest discover -s tests -v` | 22/22 통과, 14.204초, OK |
| Linux / Python 3.12.16 | `-help`, `import -help`, `export -help` | JSONL과 CSV의 역할 및 원본 백업 안내 정상 출력 |

기존 21개 테스트에 JSONL·CSV 포맷 차이와 변환을 입증하는 테스트 1개를 추가하였다. 저장 스키마와 기존 명령 동작은 유지하였다. 해당 시점의 Windows 22개 테스트 별도 실행 기록은 없으며, 12-29 최종 개선 버전에서 기존 테스트를 포함한 25개 전체를 Windows에서 재검증하였다(7.5절).

### 7.5 대화형 거래 입력 개선 검증 (2026-12-29)

동일 개선 버전에서 `python -m unittest discover -s tests -v`를 실행한 결과는 다음과 같다.

| 검증 환경 | 통과 / 전체 | 실패·오류 | 실행 시간 | 판정 |
|---|---:|---:|---:|---|
| Linux / Python 3.12.16 | 25 / 25 | 0 | 12.761초 | PASS |
| Windows 작성자 PC / PowerShell | 25 / 25 | 0 | 25.919초 | PASS |

기존 테스트와 함께 잘못된 날짜·타입·카테고리·금액의 재입력, 숫자/기존 타입 호환, 입력 중 취소 시 원본 보존, 실제 JSONL 저장을 검증하였다. Windows에서 test_23~test_25를 포함한 25개 테스트 모두 `ok`, 최종 `OK`를 확인하였다. test_25의 종료 코드 130은 의도적인 Ctrl+C 취소 검증이며 실패가 아니다. 이번 실행에서 Python 버전은 별도로 출력하지 않았다.

작성자 PC에서 `python -m budget_app -data-dir "$env:TEMP\budget-validation-test" add`를 실행하여 실제 대화형 입력을 확인하였다. 존재하지 않는 날짜(2026-13-40)를 입력하자 즉시 오류를 표시하고 날짜만 다시 입력하도록 안내하였다. 정상 날짜(2026-12-29), 타입 2(지출), 카테고리 food, 금액 5,000원, 메모 커피, 태그 외식·커피를 입력하여 저장 성공 및 거래 ID 생성, 종료 코드 0을 확인하였다. 실행 기록의 93.048초는 사용자 입력 시간을 포함한다. 잘못된 타입·카테고리·금액에 대한 별도 수동 실행 기록은 없으며 자동 테스트로 검증하였다.

검증은 개인 거래 데이터와 분리한 임시 데이터 폴더에서 수행하였다. 상세 실제 출력은 [Windows 자동 테스트 기록](logs/windows-test-results.txt)과 [Windows 실행 검증 기록](logs/windows-verification.md)을 참조한다. 개선 소스의 커밋은 `087bdca`이며 문서 보완 전 작성자 PC에서 해당 커밋과 원격 추적 브랜치가 일치하고 작업 트리가 깨끗함을 확인하였다.

## 8. Git 관리

```powershell
git status
git add README.md budget_app tests examples logs .gitignore
git commit -m "Improve allowance ledger"
git push origin main
```

실제 개인 데이터는 commit하지 않는다. 협업자의 변경이 있다면 먼저 `git pull --ff-only origin main`으로 동기화한 후 필요한 수정 사항만 커밋한다.
