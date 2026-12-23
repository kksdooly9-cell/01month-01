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
