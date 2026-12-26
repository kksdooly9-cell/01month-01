"""공통 관심사: 명령 실행 시간, 오류 안내, 종료 코드."""
from functools import wraps
import csv
import sys
from time import perf_counter
from typing import Callable, ParamSpec
from .models import LedgerError

P = ParamSpec("P")


def command_guard(func: Callable[P, int]) -> Callable[P, int]:
    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> int:
        start = perf_counter()
        code = 1
        try:
            code = func(*args, **kwargs)
            return code
        except KeyboardInterrupt:
            code = 130
            print("\n취소: 사용자가 명령을 중단했다.", file=sys.stderr)
        except EOFError:
            code = 2  # EOFError에 해당하는 특정 종료 코드 부여
            print("오류: 입력이 중단되었다. 명령을 다시 실행한다.", file=sys.stderr)
        except (LedgerError, OSError, ValueError, csv.Error, KeyError, TypeError) as exc:
            print(f"오류: {exc}\n해결: 입력값/파일 경로/권한을 확인하고 -help를 참조한다.", file=sys.stderr)
        except Exception as exc:
            # 예상하지 못한 오류도 스택트레이스 대신 유형/원인을 표시한다.
            print(f"오류: {type(exc).__name__}: {exc}\n해결: 데이터를 백업하고 관리자에게 문의한다.", file=sys.stderr)
        finally:
            print(f"[실행 기록] 종료 코드 {code} | {perf_counter() - start:.3f}초", file=sys.stderr)
        return code
    return wrapper
