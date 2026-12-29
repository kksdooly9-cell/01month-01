# Windows 로컬 개발 환경 구축 및 실행 증빙

- 검증일: 2026-12-23 (KST)
- 환경: Windows 11 / VS Code / PowerShell / Python 3.14.11
- 작업 디렉토리: `C:\Users\kang\01month\2-1`
- 저장소: [kksdooly9-cell/01month-01](https://github.com/kksdooly9-cell/01month-01), main 브랜치
- 검증 근거: 작성자가 대화에서 제공한 실제 터미널 출력과 VS Code 화면. 호스트명·계정 식별정보 등 불필요한 정보는 생략한다. 실행하지 않은 명령의 출력은 작성하지 않는다.

## 1. 환경 구축 및 문제 해결

| 단계 | 발생 문제 | 처리 및 확인 결과 |
|---|---|---|
| 디렉토리 생성 및 VS Code 열기 | Restricted Mode 안내, 빈 폴더 | VS Code에서 지정 폴더를 열고 파일 존재 여부 및 Git 상태를 확인 |
| Git 복제 | `.git: Permission denied`, Git 저장소 미인식 | 관리자 권한 확인 및 지정된 미션 폴더의 소유권·수정 권한 확인/부여 절차를 안내. 이후 clone 성공으로 접근 문제 해결을 확인 |
| Python 인식 | `py` 명령어 미인식, `python --version`에 버전 미표시 | WindowsApps 실행 별칭 확인 후 공식 Python 배포본을 WinGet으로 설치 |
| 프로그램 모듈 인식 | 이전 미션 `first2` 폴더에서 실행해 `No module named budget_app` 발생 | `2-1` 폴더로 이동하고 새 VS Code 창을 열어 도움말이 정상 출력됨을 확인 |
| 데이터 초기화 | 첫 실행 전 데이터 폴더 없음 | 카테고리 조회 명령 실행 후 3개 JSONL 저장 파일 및 잠금 파일 생성 확인 |

권한 변경은 미션 디렉토리 범위에서만 수행하도록 안내하였다. 소유권 변경 명령 자체의 출력은 공유되지 않았으므로 구체적 성공 메시지를 기록하지 않는다.

## 2. GitHub 복제 및 동기화 확인

작성자가 제공한 실제 출력 중 주요 부분:

```text
PS C:\Users\kang\01month\2-1> git clone https://github.com/kksdooly9-cell/01month-01.git .
Cloning into '.'...
Receiving objects: 100% (31/31), 31.22 KiB | 1.84 MiB/s, done.
Resolving deltas: 100% (5/5), done.
PS C:\Users\kang\01month\2-1> git status
On branch main
Your branch is up to date with 'origin/main'.

nothing to commit, working tree clean
```

## 3. Python 설치 및 실행 확인

```text
PS C:\> winget install Python.Python.3.14
찾음 Python 3.14 [Python.Python.3.14] 버전 3.14.11
설치 관리자 해시를 확인했습니다.
패키지 설치를 시작하는 중...
설치 성공
```

```text
python --version
Python 3.14.11
py --version
Python 3.14.11
```

두 Python 명령 모두 버전이 출력되었으며, 정확한 프로젝트 디렉토리에서 프로그램을 실행하였다.

## 4. 프로그램 도움말 확인

```text
PS C:\Users\kang\01month\2-1> python -m budget_app -help
usage: python -m budget_app [-help] [-data-dir DATA_DIR] {add,list,search,summary,update,delete,import,export,budget,category,backup,recurring} ...

나만의 용돈기입장

positional arguments:
  {add,list,search,summary,update,delete,import,export,budget,category,backup,recurring}
    add                 거래 대화형 등록
    list                거래 최신순 목록
    search              AND 조건 검색
    summary             월별 요약
    update              거래 옵션 수정
    delete              거래 삭제
    import              CSV 가져오기
    export              CSV 내보내기
    budget              월 예산 관리
    category            카테고리 관리
    backup              타임스탬프 ZIP 백업
    recurring           보너스: 반복 거래 규칙

options:
  -help, --help, -h     사용 방법 표시
  -data-dir, --data-dir DATA_DIR
                        데이터 폴더 (명령 앞에 지정)
```

## 5. 데이터 파일 초기화 및 카테고리 조회

```text
PS C:\Users\kang\01month\2-1> python -m budget_app category list
food
transport
rent
shopping
health
leisure
education
salary
allowance
other
[실행 기록] 종료 코드 0 | 0.028초
```

`Get-ChildItem .\data` 실제 출력의 파일명 및 크기를 정리한 결과:

| 파일 | 크기(Byte) | 판정 |
|---|---:|---|
| .lock | 1 | 동시 실행 제한용 |
| budgets.jsonl | 0 | 정상 초기화(예산 미등록) |
| categories.jsonl | 207 | 기본 카테고리 10개 등록 |
| transactions.jsonl | 0 | 정상 초기화(거래 미등록) |

세 가지 데이터 저장 파일은 모두 생성되었다. 일반 데이터와 잠금 파일은 공개 GitHub에 올리지 않는다.

## 6. Windows 자동 테스트 (전체 21개)

실행 명령:

```powershell
python -m unittest discover -s tests -v
```

작성자가 제공한 실제 결과:

```text
----------------------------------------------------------------------
Ran 21 tests in 30.426s

OK
```

상세 21개 테스트 출력: [windows-test-results.txt](windows-test-results.txt)

- 성공 21건 / 실패 0건 / 오류 0건
- Windows 환경에서 거래 CRUD, 조건 검색, 월별 집계 및 예산, 카테고리 보호, CSV 입출력, 오류 발생 시 원본 보호, ZIP 백업, 반복 거래, 스트리밍 조회 및 옵션 도움말을 자동 검증하였다.
- 테스트는 임시 데이터 폴더에서 실제 명령을 실행하므로 개인 거래 기록과 분리된다.
- 직접 터미널에서 수입·지출 등록 또는 월별 요약을 수행한 출력은 제공되지 않았다. 해당 기능은 자동 통합 테스트 결과로 검증하며, 별도의 수동 수행 증빙으로 기재하지 않는다.
- 한글·영문 콘솔 표 출력은 기존 Linux CLI 증빙과 구현에서 확인된다. Windows에서의 미세한 화면 정렬에 대한 육안 확인은 별도로 기록하지 않았다.

## 7. 검증 환경 비교

| 환경 | Python | 성공 / 전체 | 실패 | 테스트 실행 시간 |
|---|---|---:|---:|---:|
| Linux (개발·검증) | 3.12 | 21 / 21 | 0 | 10.071초 |
| Windows 11 (작성자 PC) | 3.14.11 | 21 / 21 | 0 | 30.426초 |

실행 환경과 하드웨어 조건이 다르므로 시간 차이를 성능 비교로 해석하지 않는다. 기존 Linux 상세 결과는 [test-results.txt](test-results.txt), 기존 CLI 실행 증빙은 [terminal-demo.txt](terminal-demo.txt)에서 확인한다.

## 8. 최종 판정

필수 기능 10개 및 보너스 기능 4개를 구현하였으며, Linux와 Windows 각각 동일한 21개 자동 테스트 전부가 정상 통과하였다. Windows에서는 Python 실행·도움말·카테고리 및 데이터 파일 초기화도 실제 사용자 터미널에서 확인하였다. 개발 완료 후 검증 증빙을 문서로 남겨 재현 가능성과 평가 대응력을 높였다.


## 9. 대화형 거래 입력 개선 후 Windows 재검증 (2026-12-29, KST)

작성자가 제공한 실제 PowerShell 출력에 근거하여 기존 12-23 검증 기록에 추가한다. 이번 검증의 Python 버전은 별도로 출력하지 않았다.

### 9.1 패치 적용 확인

다운로드 경로에서 패치 파일을 찾지 못하였으나, 미션 폴더에 파일을 복사한 뒤 상대 경로를 사용하여 해결하였다. `git apply --check .\mission2-1-input-validation.patch` 및 `git apply .\mission2-1-input-validation.patch`를 오류 없이 실행하였다. `git diff --stat`에서 README.md, budget_app/cli.py, tests/test_ledger.py 3개 파일 변경(130줄 추가, 20줄 삭제)을 확인하였다.

### 9.2 실제 거래 입력 및 저장 검증

개인 거래 데이터와 분리된 임시 폴더에서 실행하였다. 아래는 작성자가 공유한 실제 출력이며 공개 문서에서 거래 ID만 생략하였다.

```text
PS C:\Users\kang\01month\2-1> python -m budget_app -data-dir "$env:TEMP\budget-validation-test" add
=== 거래 추가 ===
날짜 YYYY-MM-DD (Enter: 2026-12-29): 2026-13-40
입력 오류: 달력에 존재하는 날짜를 입력한다. 다시 입력한다.
날짜 YYYY-MM-DD (Enter: 2026-12-29): 2026-12-29
타입 [1=수입(income), 2=지출(expense)]: 2
등록 카테고리: food, transport, rent, shopping, health, leisure, education, salary, allowance, other
카테고리:  food
금액(원, 양수 정수): 5000
메모(선택): 커피
태그(쉼표 구분, 선택): 외식,커피
저장 성공! 거래 id: [생략]
[실행 기록] 종료 코드 0 | 93.048초
```

| 검증 항목 | 실제 확인 결과 | 판정 |
|---|---|---|
| 잘못된 날짜 | 2026-13-40 즉시 오류 표시, 날짜만 재입력 | PASS |
| 숫자 타입 | 2(지출)로 선택 후 다음 항목 진행 | PASS |
| 정상 거래 | food, 5,000원, 커피, 외식·커피 태그 | PASS |
| 저장 및 종료 | 거래 ID 생성, 저장 성공, 종료 코드 0 | PASS |

93.048초는 대화형 입력 시간을 포함한 전체 실행 시간이다. 별도의 list 실행 결과 및 잘못된 타입·카테고리·금액의 수동 실행 결과는 제공되지 않았으므로 수동 검증 완료로 기록하지 않는다. 해당 입력 재시도는 자동 테스트로 검증하였다.

### 9.3 자동 테스트 (전체 25개)

```powershell
python -m unittest discover -s tests -v
```

```text
----------------------------------------------------------------------
Ran 25 tests in 25.919s

OK
```

- 성공 25건 / 실패 0건 / 오류 0건이다. 상세 출력은 [windows-test-results.txt](windows-test-results.txt)에 보존하였다.
- test_23은 잘못된 날짜·타입·카테고리·금액의 해당 항목만 재입력하는 동작을 검증하였다.
- test_24는 숫자 1·2와 기존 영문·한글 타입 입력 호환을 검증하였다.
- test_25는 EOF·Ctrl+C 취소 시 원본 보존과 선택 항목을 검증하였다. 종료 코드 130은 의도적인 취소 동작이며 테스트 결과는 ok이다.
- 기존 test_01~test_22도 모두 통과하였다.

| 환경 | 성공 / 전체 | 실패·오류 | 실행 시간 |
|---|---:|---:|---:|
| Linux / Python 3.12.16 (기존 개발 검증) | 25 / 25 | 0 | 12.761초 |
| Windows 작성자 PC (이번 실제 검증) | 25 / 25 | 0 | 25.919초 |

### 9.4 개선 소스 동기화 확인

작성자가 제공한 실제 출력(문서 보완 전 기준)은 다음과 같다.

```text
PS C:\Users\kang\01month\2-1> git status
On branch main
Your branch is up to date with 'origin/main'.

nothing to commit, working tree clean
PS C:\Users\kang\01month\2-1> git log -1 --oneline
087bdca (HEAD -> main, origin/main, origin/HEAD) Improve interactive input validation and usability
```

개선 소스의 로컬 Git과 원격 추적 브랜치가 일치하며 GitHub main도 비교 결과 identical(앞섬 0, 뒤처짐 0)이었음을 확인하였다. 이번에는 최신 검증 기록만 추가하고 프로그램 소스와 테스트 코드를 변경하지 않는다.
