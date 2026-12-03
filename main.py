"""시찰(視察) AI — 터미널 대화 화면.

실행:  python main.py
"""
import sys

import anthropic

from agent import SichalAgent

TOOL_LABELS = {
    "search_sources": "사료 검색",
    "get_source": "사료 원문 열람",
    "timeline": "연표 조회",
    "usage_notes": "사용 시 주의 확인",
}

BANNER = """
==============================================================
  視  시찰(視察) AI
      1902~1903 간도, 다섯 나라의 기록으로 묻고 답하다
==============================================================
 예시 질문
  - 이범윤은 언제 간도에 들어갔어?
  - 청나라는 이범윤 파견에 어떻게 반응했어?
  - 일본과 러시아는 간도 문제를 어떻게 봤어?
  - 1903년 사건을 날짜순으로 정리해 줘
 명령: /새대화 (/new)   /종료 (/q)
"""


def show_tool(name, args):
    detail = ", ".join(f"{k}={v}" for k, v in args.items() if v not in ("", None))
    print(f"  · {TOOL_LABELS.get(name, name)} {detail}")


def main():
    for stream in (sys.stdout, sys.stdin):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:  # 이미 읽기를 시작한 스트림은 바꿀 수 없음 (start.py에서 키 입력 후)
            pass
    agent = SichalAgent()
    print(BANNER)
    print(f" 불러온 사료: 본표 {len(agent.db.sources)}건, 추가 후보 {len(agent.db.candidates)}건\n")

    while True:
        try:
            q = input("질문> ").lstrip("﻿").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not q:
            continue
        if q in ("/종료", "/exit", "/quit", "/q"):
            break
        if q in ("/새대화", "/reset", "/new"):
            agent.reset()
            print("  (대화 기록을 지웠습니다)\n")
            continue
        try:
            answer = agent.ask(q, on_tool=show_tool)
        except anthropic.AuthenticationError:
            print("  API 키가 올바르지 않습니다. ANTHROPIC_API_KEY를 확인하세요.")
            continue
        except anthropic.RateLimitError:
            print("  요청이 너무 많습니다. 잠시 후 다시 시도하세요.")
            continue
        except anthropic.APIStatusError as e:
            print(f"  API 오류 ({e.status_code}): {e.message}")
            continue
        except anthropic.APIConnectionError:
            print("  인터넷 연결을 확인하세요.")
            continue
        print("\n" + answer + "\n")


if __name__ == "__main__":
    main()
