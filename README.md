# 시찰(視察) AI

1902~1903년 대한제국의 간도 정책을 한국·중국·일본·러시아·미국의 1차 사료로 묻고 답하는 AI 에이전트.

## 실행 (다른 컴퓨터에서도 동일)
1. 폴더째로 복사
2. 그 컴퓨터에 Python 3.10 이상이 없으면 https://www.python.org/downloads/ 에서 설치 ("Add python.exe to PATH" 체크)
3. `실행.bat` 더블클릭
   - 필요한 패키지(anthropic, openpyxl)는 처음 실행 때 자동 설치 (인터넷 필요)
   - 환경변수 `ANTHROPIC_API_KEY`가 없으면 키를 물어봄 (이번 실행에만 쓰고 저장하지 않음)

직접 실행할 때: `python start.py` (또는 `py -3 start.py`)

## 구조
| 파일 | 역할 |
|---|---|
| `data/사료.xlsx` | 사료집 (본표 33건, 추가 후보, 사용 시 주의) — 바탕화면 원본의 복사본 |
| `sources.py` | 엑셀을 읽어 검색·연표·원문 열람 기능 제공 (한글·한자·영문 별칭 검색) |
| `agent.py` | 에이전트 본체: Claude 모델 + 도구 4개 + 답변 규칙 |
| `main.py` | 터미널 대화 화면 |
| `start.py` | 실행 준비 (패키지 설치, API 키 확인) 후 main.py 실행 |
| `실행.bat` | 파이썬을 찾아 start.py를 실행 (더블클릭용) |
| `requirements.txt` | 필요한 패키지 목록 |

## 에이전트의 도구
| 도구 | 하는 일 |
|---|---|
| `search_sources` | 키워드·국가·날짜로 사료 검색 (예: 이범윤 = 李範允 = Pom-yun 자동 확장) |
| `get_source` | 사료 한 건의 18개 항목 전체 열람 |
| `timeline` | 날짜순 연표 |
| `usage_notes` | 사료집 사용 시 주의사항 |

## 답변 규칙 (agent.py의 SYSTEM_TEMPLATE)
1. 답하기 전에 반드시 도구로 사료를 확인
2. 문장마다 [사료 번호], 끝에 근거 사료 표 (검증 상태 포함)
3. '목차만 확인'·'2차문헌 경유'·OCR·언론 보도 같은 약한 근거는 밝힘
4. 사료에 없는 내용은 없다고 말함, 일반 지식은 구분 표시
5. 영유권처럼 논쟁적인 질문은 결론을 대신 내리지 않고 각국 사료가 무엇을 주장했는지 보여 줌

## 사료를 고치거나 추가하려면
바탕화면의 엑셀을 수정한 뒤 `data/사료.xlsx`에 덮어쓰면 됩니다(열 구조는 그대로 유지).

## 웹 화면
`웹실행.bat` 더블클릭 → 브라우저에서 http://localhost:8501 이 열림 (검은 창을 닫으면 꺼짐).
직접 실행: `py -3 -m streamlit run web.py`

- `web.py`: 웹 화면 (Streamlit). 예시 질문 버튼, 찾아본 자료 표시, 새 대화 버튼
- `.streamlit/config.toml`: 웹 설정 (색상 등)
- 인터넷에 올릴 때(Streamlit Community Cloud 등): Secrets에 `ANTHROPIC_API_KEY`를 넣고, 아무나 못 쓰게 `APP_PASSWORD`도 넣을 것 (비밀번호 입력 화면이 생김)
