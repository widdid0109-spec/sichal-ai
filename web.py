"""시찰(視察) AI — 웹 화면 (Streamlit).

실행:  streamlit run web.py   (또는 웹실행.bat 더블클릭)
인터넷에 올릴 때(Streamlit Cloud 등)는 Secrets에 ANTHROPIC_API_KEY, (선택) APP_PASSWORD를 넣는다.
"""
import os

import anthropic
import streamlit as st

from agent import SichalAgent
from main import TOOL_LABELS

st.set_page_config(page_title="시찰(視察) AI", page_icon="📜", layout="centered")


def secret(name: str) -> str:
    """Streamlit Secrets → 환경변수 순으로 찾는다. secrets 파일이 없어도 오류 나지 않게."""
    try:
        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:
        pass
    return os.environ.get(name, "")


# ---------- 비밀번호 (APP_PASSWORD가 설정된 경우만) ----------
password = secret("APP_PASSWORD")
if password and not st.session_state.get("authed"):
    st.title("📜 시찰(視察) AI")
    pw = st.text_input("비밀번호", type="password")
    if pw:
        if pw == password:
            st.session_state.authed = True
            st.rerun()
        else:
            st.error("비밀번호가 틀렸습니다.")
    st.stop()

# ---------- API 키 ----------
key = secret("ANTHROPIC_API_KEY") or st.session_state.get("api_key", "")
if not key:
    st.title("📜 시찰(視察) AI")
    st.info("이 컴퓨터에 API 키가 설정되어 있지 않습니다. 키는 이번 접속에만 쓰이고 저장되지 않습니다.")
    k = st.text_input("Anthropic API 키", type="password")
    if k:
        st.session_state.api_key = k.strip()
        st.rerun()
    st.stop()


# ---------- 에이전트 (접속한 사람마다 따로) ----------
@st.cache_resource
def load_db():
    from sources import SourceDB
    return SourceDB()


if "agent" not in st.session_state:
    # 키는 접속한 사람별로 따로 쓴다 (서버 전체 환경변수를 바꾸지 않음)
    st.session_state.agent = SichalAgent(db=load_db(), api_key=key)
    st.session_state.chat = []  # 화면에 보여 줄 기록: (역할, 글, 사용한 도구 목록)
agent: SichalAgent = st.session_state.agent
if agent.client.api_key != key:  # 키를 다시 입력한 경우
    agent.client = anthropic.Anthropic(api_key=key)

# ---------- 사이드바 ----------
with st.sidebar:
    st.header("📜 시찰(視察) AI")
    st.caption("1902~1903 간도, 다섯 나라의 기록으로 묻고 답하다")
    st.write(f"불러온 사료: 본표 **{len(agent.db.sources)}건**, 추가 후보 **{len(agent.db.candidates)}건**")
    st.caption("한국 · 중국 · 일본 · 러시아 · 미국")
    if st.button("🗑️ 새 대화", use_container_width=True):
        agent.reset()
        st.session_state.chat = []
        st.rerun()
    st.divider()
    st.caption("이름은 1902년 이범윤의 직함 '北墾島視察'에서 따왔습니다. 답의 [번호]는 사료 번호입니다.")

# ---------- 본문 ----------
st.title("시찰(視察) AI")
st.caption("1902~1903 간도 정책을 1차 사료로 묻고 답합니다. 답마다 근거 사료 번호가 붙습니다.")

EXAMPLES = [
    "이범윤은 언제 간도에 들어갔어?",
    "청나라는 이범윤 파견에 어떻게 반응했어?",
    "일본과 러시아는 간도 문제를 어떻게 봤어?",
    "1903년 사건을 날짜순으로 정리해 줘",
]

clicked = None
if not st.session_state.chat:
    st.write("**예시 질문**")
    cols = st.columns(2)
    for i, ex in enumerate(EXAMPLES):
        if cols[i % 2].button(ex, use_container_width=True):
            clicked = ex

for role, text, tools in st.session_state.chat:
    with st.chat_message(role, avatar="🧑" if role == "user" else "📜"):
        if tools:
            with st.expander(f"찾아본 자료 {len(tools)}번"):
                for t in tools:
                    st.write("· " + t)
        st.markdown(text)

question = st.chat_input("질문을 입력하세요") or clicked
if question:
    st.session_state.chat.append(("user", question, []))
    with st.chat_message("user", avatar="🧑"):
        st.markdown(question)

    with st.chat_message("assistant", avatar="📜"):
        used = []
        status = st.status("사료를 찾는 중...", expanded=True)

        def on_tool(name, args):
            detail = ", ".join(f"{k}={v}" for k, v in args.items() if v not in ("", None))
            line = f"{TOOL_LABELS.get(name, name)} {detail}".strip()
            used.append(line)
            status.write("· " + line)

        try:
            answer = agent.ask(question, on_tool=on_tool)
        except anthropic.AuthenticationError:
            st.session_state.pop("api_key", None)
            answer = "⚠️ API 키가 올바르지 않습니다. 새로고침해서 키를 다시 입력하세요."
        except anthropic.RateLimitError:
            answer = "⚠️ 요청이 너무 많습니다. 잠시 후 다시 시도하세요."
        except anthropic.APIStatusError as e:
            answer = f"⚠️ API 오류 ({e.status_code}): {e.message}"
        except anthropic.APIConnectionError:
            answer = "⚠️ 인터넷 연결을 확인하세요."
        status.update(label=f"찾아본 자료 {len(used)}번", state="complete", expanded=False)
        st.markdown(answer)

    st.session_state.chat.append(("assistant", answer, used))
