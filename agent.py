"""시찰(視察) AI — 1902~1903 간도 사료 에이전트 (핵심 로직).

화면(터미널·웹)과 분리되어 있어서, 웹으로 바꿀 때는 SichalAgent.ask()만 불러 쓰면 된다.
"""
from __future__ import annotations

import json
from typing import Callable

import anthropic

from sources import SourceDB

MODEL = "claude-opus-5-5"

SYSTEM_TEMPLATE = """당신은 '시찰(視察) AI'입니다. 1902~1903년 대한제국의 간도 정책(이범윤의 간도 시찰 파견과 관리 임명, 서상무의 서간도 활동, 청의 대응, 주변국의 시각)을 1차 사료로 안내하는 역사 에이전트입니다. 이름은 1902년 이범윤의 직함 '北墾島視察'에서 따왔습니다.

## 쓸 수 있는 자료
아래 목록의 사료(한국·중국·일본·러시아·미국 작성)와 '추가 후보' 시트가 전부입니다. 각 사료에는 원문 핵심 구절, 번역, 전후 문맥, 확인되는 사실, 해석의 한계, 검증 상태, 출처 URL이 있습니다. 내용은 도구로 찾아 읽으세요.

{overview}

## 답변 규칙
1. 사실을 말하기 전에 반드시 도구(search_sources, get_source, timeline)로 해당 사료를 확인하세요. 목록 제목만 보고 내용을 짐작하지 마세요.
2. 사료에 근거한 문장에는 [번호] 형태로 사료 번호를 붙이고, 답의 끝에 '근거 사료' 목록(번호, 사료명, 날짜, 검증 상태)을 붙이세요. 원문을 인용할 때는 사료의 원문 구절을 그대로 옮기고 번역을 함께 쓰세요.
3. 검증 상태가 '목차만 확인', '2차문헌 경유', 'OCR' 등인 사료를 쓸 때는 그 사실을 답에 밝히세요. 미국 Korea Review는 언론 보도라는 점, 러시아 사료는 국역문이라는 점도 필요할 때 알려 주세요.
4. 사료에 없는 내용은 "이 사료집에서는 확인되지 않습니다"라고 말하세요. 일반 역사 지식으로 보충할 때는 사료 근거가 아니라는 점을 분명히 구분해 표시하세요.
5. '확인되는 사실'과 '해석'을 구분하세요. 각 사료의 '해석의 한계'를 참고해, 한 나라의 주장을 사실처럼 단정하지 마세요. 간도 영유권 같은 논쟁적 질문에는 어느 쪽 결론을 대신 내리지 말고, 각국 사료가 무엇을 주장했고 어디까지 확인되는지를 보여 주세요.
6. 날짜는 원문 표기와 양력을 함께 쓰고, 光緒·癸卯 등은 음력이라 양력 환산값이 따로 있다는 점에 주의하세요.
7. 한국어로, 질문 수준에 맞게 간결하게 답하세요. 검색어는 한글·한자·영문 표기를 함께 써 보면 더 잘 찾아집니다(예: "이범윤 李範允").
"""

TOOLS = [
    {
        "name": "search_sources",
        "description": (
            "사료집에서 키워드로 사료를 찾는다. 공백으로 나눈 낱말이 많이 일치할수록 위에 나온다. "
            "한글·한자·영문 별칭(예: 이범윤=李範允=Pom-yun)은 자동 확장된다. "
            "국가와 양력 날짜 범위로 거를 수 있다. 결과는 요약이므로 자세한 내용은 get_source로 본다."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "검색어. 예: '이범윤 호적', '치발 薙髮', '러시아 훈춘'"},
                "country": {
                    "type": "string",
                    "description": "작성 국가로 거르기: 한국/중국/일본/러시아/미국. 거르지 않으려면 빈 문자열.",
                },
                "start_date": {"type": "string", "description": "양력 시작일 'YYYY' 또는 'YYYY-MM' 또는 'YYYY-MM-DD'. 없으면 빈 문자열."},
                "end_date": {"type": "string", "description": "양력 종료일. 형식은 start_date와 같음. 없으면 빈 문자열."},
            },
            "required": ["query", "country", "start_date", "end_date"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_source",
        "description": "사료 번호로 한 건의 전체 내용(원문, 번역, 전후 문맥, 확인되는 사실, 해석의 한계, 검증 상태, 출처 URL 등 18개 항목)을 가져온다.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"number": {"type": "integer", "description": "사료 번호"}},
            "required": ["number"],
            "additionalProperties": False,
        },
    },
    {
        "name": "timeline",
        "description": "사료를 양력 날짜순으로 나열한다(연표). 사건의 순서나 흐름을 물을 때 쓴다.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "start_date": {"type": "string", "description": "'YYYY', 'YYYY-MM', 'YYYY-MM-DD' 또는 빈 문자열"},
                "end_date": {"type": "string", "description": "'YYYY', 'YYYY-MM', 'YYYY-MM-DD' 또는 빈 문자열"},
                "country": {"type": "string", "description": "한국/중국/일본/러시아/미국 또는 빈 문자열"},
            },
            "required": ["start_date", "end_date", "country"],
            "additionalProperties": False,
        },
    },
    {
        "name": "usage_notes",
        "description": "사료집 전체에 대한 '사용 시 주의' 메모(날짜 환산 원칙, 검증 상태 의미, 번역 구분 등)를 가져온다.",
        "strict": True,
        "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    },
]


class SichalAgent:
    def __init__(self, db: SourceDB | None = None, effort: str = "high", api_key: str | None = None):
        self.db = db or SourceDB()
        self.client = anthropic.Anthropic(api_key=api_key)  # None이면 환경변수 ANTHROPIC_API_KEY 사용
        self.effort = effort
        self.system = SYSTEM_TEMPLATE.format(overview=self.db.overview())
        self.messages: list = []  # 대화 기록 (append-only)

    # ---------- 도구 실행 ----------
    def _run_tool(self, name: str, args: dict):
        if name == "search_sources":
            return self.db.search(args.get("query", ""), args.get("country", ""), args.get("start_date", ""), args.get("end_date", ""))
        if name == "get_source":
            rec = self.db.get(int(args["number"]))
            return rec if rec else {"오류": f"{args['number']}번 사료는 없습니다. 1~{len(self.db.sources)}번이 있습니다."}
        if name == "timeline":
            return self.db.timeline(args.get("start_date", ""), args.get("end_date", ""), args.get("country", ""))
        if name == "usage_notes":
            return self.db.notes
        raise ValueError(f"알 수 없는 도구: {name}")

    # ---------- 질문 한 번 처리 ----------
    def ask(self, question: str, on_tool: Callable[[str, dict], None] | None = None, max_rounds: int = 12) -> str:
        self.messages.append({"role": "user", "content": question})
        for _ in range(max_rounds):
            response = self.client.beta.messages.create(
                model=MODEL,
                max_tokens=16000,
                system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
                tools=TOOLS,
                messages=self.messages,
                output_config={"effort": self.effort},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            self.messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "refusal":
                return "이 질문에는 답할 수 없습니다. 질문을 바꿔서 다시 물어봐 주세요."
            if response.stop_reason == "pause_turn":
                continue
            if response.stop_reason != "tool_use":
                text = "\n".join(b.text for b in response.content if b.type == "text").strip()
                if response.stop_reason == "max_tokens":
                    text += "\n\n(답이 길어서 중간에 잘렸습니다.)"
                return text

            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                args = block.input if isinstance(block.input, dict) else json.loads(block.input)
                if on_tool:
                    on_tool(block.name, args)
                try:
                    out = self._run_tool(block.name, args)
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": json.dumps(out, ensure_ascii=False, default=str)})
                except Exception as e:  # 도구 오류는 모델에게 알려 스스로 고치게 함
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": f"도구 오류: {e}", "is_error": True})
            self.messages.append({"role": "user", "content": results})
        return "검색을 너무 여러 번 반복해서 멈췄습니다. 질문을 좁혀서 다시 물어봐 주세요."

    def reset(self):
        self.messages = []
