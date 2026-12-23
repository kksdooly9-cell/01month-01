# 미션 2-1 | 나만의 용돈기입장

- 작성자: 강관식
- 과제: Python과 Git 심화 — 파일 입출력 기반 콘솔 가계부
- 저장소: [kksdooly9-cell/01month-01](https://github.com/kksdooly9-cell/01month-01)
- 개발 기술: Python 3.10 이상(표준 라이브러리만 사용), JSONL, CSV, Git/GitHub
- 필수 기능 10개 및 선택 보너스 4개를 구현하였다.
- 최종 검증: Linux(Python 3.12), Windows 11(Python 3.14.11)에서 각각 자동 테스트 21/21 통과.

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

입력 예: 날짜 2026-12-03 → 타입 expense → 카테고리 food → 금액 12000 → 메모 점심 → 태그 식사,외식. 날짜를 비우면 실행 당일을 적용하며 메모와 태그는 생략할 수 있다. 등록 성공 후 생성된 id를 출력한다.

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

잘못된 날짜, 0 또는 음수/소수 금액, 미등록 카테고리, 타입, 없는 id, 손상된 파일, 잘못된 CSV는 오류 원인과 해결 방법을 표시한다. 정상 종료 코드 0, 실행 오류 1, 잘못된 명령 인자 2, 사용자가 Ctrl+C로 취소하면 130이다.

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
| JSONL + CSV | JSONL로 한 행씩 읽고 tags 리스트를 보존한다. CSV로 외부 입출력을 지원한다. |
| dataclass + 타입 힌트 | Transaction, Budget의 필드와 함수 입출력 계약을 명확하게 정의한다. |
| 제너레이터 | 파일 전체를 읽지 않고 필요한 거래부터 순차 반환한다. list의 limit 적용 시 필요한 행만 읽는다. |
| 데코레이터 | `@command_guard`로 공통 오류 처리 및 실행 시간 로그를 분리한다. |
| 모듈 분리 | 모델 → 저장소 → 서비스 → CLI 역할을 분리해 변경과 테스트를 쉽게 한다. |
| 원자적 교체 및 잠금 | 검증 실패, 저장 실패 및 동시 실행 중 데이터 손실 위험을 줄인다. |

### 핵심 구현 설명 및 예상 평가 질문

1. **제너레이터가 필요한 이유는?** `JsonlStore.rows()`의 `yield row`와 `TransactionRepository.iter_transactions()`가 한 줄씩 조회한다. `list`는 `itertools.islice`로 제한한 건수만 소비한다. 저장 파일 자체의 최신순을 유지하므로 조회 때 전체 정렬을 하지 않는다. 기존 거래 읽기와 신규 데이터 병합에도 yield/heapq.merge를 사용한다.
2. **파일 수정 중 문제 발생 시 어떻게 보호하는가?** `atomic_text()`에서 임시 파일 생성 → 쓰기·fsync → os.replace 순서로 처리한다. 원본은 마지막까지 보존되며 오류 발생 시 임시 파일을 삭제한다. 한 파일 단위의 원자성으로, 여러 파일에 대한 DB 수준 트랜잭션이나 전원 차단 후 완전한 내구성을 보장하지는 않는다.
3. **클래스와 타입 힌트의 의미는?** dataclass로 거래와 예산의 필드를 정의하고 저장소 클래스는 파일의 읽기·쓰기를 담당한다. 예를 들어 `iter_transactions() -> Iterator[Transaction]`은 거래 객체를 순차 반환한다는 계약을 전달한다.
4. **예외 처리는 왜 데코레이터로 분리했는가?** 명령별 동일한 try/except와 시간 계산을 반복하지 않고 run_command에 한 번 적용한다. 오류 메시지와 정상/비정상 종료 코드를 일관되게 남긴다. 실행 기록은 stderr에 표시하며 영구 로그 파일로 자동 축적하지 않는다.
5. **카테고리와 예산을 분리한 이유는?** 카테고리 중복·참조 무결성과 월별 예산의 유일성을 독립적으로 관리하기 위함이다. 실거래에는 등록된 카테고리만 사용한다.
6. **한계는 무엇인가?** 파일 기반이므로 추가/수정/삭제 시 기존 파일을 원자적으로 다시 쓰는 O(N) 작업이 필요하다. CSV import는 오류 발생 시 전체 취소를 위해 신규 행들을 메모리에 보관한다. list/search는 스트리밍이며 요약은 거래를 순차 읽고 카테고리별 합계만 저장한다. 디스크 직접 편집은 권장하지 않는다.

## 7. 검증 및 평가 항목

실제 프로그램 실행과 별도의 임시 데이터 폴더를 사용하여 자동 검증한다.

```powershell
py -m unittest discover -s tests -v
```

| 평가 항목 | 구현/검증 |
|---|---|
| 1 거래 추가 및 id | test_02, test_10 |
| 2 최신순 목록 및 limit, 스트리밍 | test_03, test_18 |
| 3 조건 검색 | test_04 |
| 4 월 요약 및 TOP N | test_05 |
| 5 월 예산 저장·조회, 초과 경고 | test_05 |
| 6 카테고리 추가·조회·삭제·사용 중 보호 | test_06, test_19 |
| 7 옵션 기반 거래 수정, 검증 | test_07, test_08, test_21 |
| 8 거래 삭제 및 없는 id | test_08 |
| 9 CSV import/export, 일괄 검증 | test_09, test_11, test_12, test_20 |
| 10 3개 파일 영구 저장, 문서, 모듈 및 도움말 | test_01, test_02, test_17 |
| 예외/원자적 저장/백업/반복 거래 | test_10~test_16, test_21 |

### 7.1 최종 검증 결과 (2026-12-23)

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
| [logs/windows-test-results.txt](logs/windows-test-results.txt) | Windows 실제 자동 테스트 21개 전체 출력 |
| [logs/windows-verification.md](logs/windows-verification.md) | Windows 환경 구축, Git 복제, Python 설치, 데이터 초기화, 오류 해결 과정과 검증 결과 |

### 7.3 Windows 환경 문제 해결 과정

- Git 복제 시 `.git: Permission denied`가 발생하였다. 미션 폴더의 소유권·수정 권한 확인 및 부여 절차를 거쳐 다시 복제하였으며, `git status`에서 main 브랜치 동기화 및 깨끗한 작업 트리를 확인하였다.
- Python 실행 명령을 인식하지 못해 WindowsApps 실행 별칭을 확인하고 `winget install Python.Python.3.14`로 Python 3.14.11을 설치하였다. `python --version`과 `py --version` 모두 정상 출력되었다.
- 이전 `first2` 폴더에서 발생한 `No module named budget_app` 오류는 `C:\Users\kang\01month\2-1`로 이동하여 해결하였다.
- 소스 및 테스트는 검증된 버전을 유지하고, Windows에서 재실행한 실제 결과로 문서와 실행 증빙을 보완하였다.

Windows/Linux 실행 시간은 시스템 조건이 다르므로 직접적인 성능 비교 수치로 해석하지 않는다. 실제 개인 거래 데이터는 공개 저장소에 포함하지 않는다.

## 8. Git 관리

```powershell
git status
git add README.md budget_app tests examples logs .gitignore
git commit -m "Improve allowance ledger"
git push origin main
```

실제 개인 데이터는 commit하지 않는다. 협업자의 변경이 있다면 먼저 `git pull --ff-only origin main`으로 동기화한 후 필요한 수정 사항만 커밋한다.
