"""사료 데이터 로딩·검색 (엑셀 → 메모리).

data/사료.xlsx 의 세 시트를 읽는다.
  - 사료목록(N건): 본표 (18열)
  - 추가 후보·참고: 검증이 덜 된 후보
  - 사용 시 주의: 데이터 전체에 대한 주의사항
"""
from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path

import openpyxl

_HERE = Path(__file__).parent
# data 폴더 안 또는 같은 폴더에 있는 사료.xlsx를 쓴다 (웹 업로드 때 폴더가 안 올라가는 경우 대비)
DATA_PATH = next((p for p in (_HERE / "data" / "사료.xlsx", _HERE / "사료.xlsx") if p.exists()),
                 _HERE / "data" / "사료.xlsx")

# 한글·한자·로마자 표기를 서로 이어 주는 별칭 (검색어 확장용)
ALIASES = [
    ["이범윤", "李範允", "Pom-yun", "P im-yun", "P.im-yun", "P im yun", "범윤"],
    ["간도", "間島", "墾島", "Kan-do", "Kan Do", "북간도", "北間島", "北墾島"],
    ["서상무", "徐相懋"],
    ["허태신", "許台身", "許大臣"],
    ["장순", "長順", "길림장군", "吉林將軍"],
    ["연길청", "延吉廳"],
    ["두만강", "豆滿江", "豆滿", "圖們", "图们", "土們", "土门", "Tuman", "Tumen"],
    ["압록강", "鴨綠江", "鴨綠", "Yalu"],
    ["치발", "薙髮", "변발", "coiffure"],
    ["황우영", "黃祐永", "경흥감리", "慶興監理"],
    ["박제순", "朴齊純"],
    ["혼춘", "훈춘", "琿春", "Hunchun", "Хунь-чунь"],
    ["종성", "鍾城", "鐘城"],
    ["회령", "會寧"],
    ["관리", "管理", "관리사", "管理使"],
    ["시찰", "視察", "Inspector"],
    ["호적", "戶籍", "編籍", "호구", "戶口", "houses"],
    ["러시아", "露國", "露", "Russian", "Россия"],
    ["일본", "日本", "Japanese"],
    ["청", "淸", "清", "Chinese", "중국"],
    ["고종실록", "高宗實錄"],
    ["덕종실록", "德宗景皇帝實錄", "德宗實錄"],
    ["백두산", "白頭山", "Pak-tu", "장백산", "長白山"],
    ["정계비", "定界碑"],
    ["감계", "勘界"],
    ["월간", "越墾", "越界", "월계"],
]
_ALIAS_INDEX = {}
for group in ALIASES:
    for w in group:
        _ALIAS_INDEX.setdefault(w.lower(), set()).update(x.lower() for x in group)

DATE_RE = re.compile(r"(\d{4})-(\d{1,2})(?:-(\d{1,2}))?")


def _norm_date(v) -> str:
    """양력 열 값을 'YYYY-MM-DD' 또는 'YYYY-MM' 문자열로 정규화 (정렬·필터용)."""
    if isinstance(v, (_dt.datetime, _dt.date)):
        return v.strftime("%Y-%m-%d")
    m = DATE_RE.search(str(v or ""))
    if not m:
        return ""
    y, mo, d = m.group(1), int(m.group(2)), m.group(3)
    return f"{y}-{mo:02d}-{int(d):02d}" if d else f"{y}-{mo:02d}"


class SourceDB:
    def __init__(self, path: Path = DATA_PATH):
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        main, cand, notes = wb.worksheets[:3]

        rows = list(main.iter_rows(values_only=True))
        self.columns = [str(c) for c in rows[0]]
        self.sources = []
        for r in rows[1:]:
            if r[0] is None:
                continue
            rec = {c: ("" if v is None else v) for c, v in zip(self.columns, r)}
            rec["번호"] = int(rec["번호"])
            if isinstance(rec.get("양력"), (_dt.datetime, _dt.date)):
                rec["양력"] = rec["양력"].strftime("%Y-%m-%d")
            rec["_date"] = _norm_date(rec.get("양력"))
            rec["_text"] = " ".join(str(v) for k, v in rec.items() if not k.startswith("_")).lower()
            self.sources.append(rec)

        crow = list(cand.iter_rows(values_only=True))
        ccols = [str(c) for c in crow[0]]
        self.candidates = [
            {c: ("" if v is None else str(v)) for c, v in zip(ccols, r)} for r in crow[1:] if any(r)
        ]
        self.notes = [str(r[0]) for r in notes.iter_rows(values_only=True) if r and r[0]]
        wb.close()

    # ---------- 검색 ----------
    @staticmethod
    def _expand(query: str) -> list[set[str]]:
        """검색어를 공백으로 나누고, 각 낱말을 별칭 묶음으로 확장."""
        groups = []
        for tok in re.split(r"[\s,]+", query.strip()):
            if not tok:
                continue
            t = tok.lower()
            groups.append(_ALIAS_INDEX.get(t, set()) | {t})
        return groups

    def _country_ok(self, rec, country: str) -> bool:
        return not country or country in str(rec.get("국가(작성 주체)", ""))

    def _date_ok(self, rec, start: str, end: str) -> bool:
        d = rec["_date"]
        if not d:
            return not (start or end)
        if start and d[: len(start)] < start:
            return False
        if end and d[: len(end)] > end:
            return False
        return True

    def search(self, query: str, country: str = "", start_date: str = "", end_date: str = "", limit: int = 8):
        groups = self._expand(query)
        scored = []
        for rec in self.sources:
            if not (self._country_ok(rec, country) and self._date_ok(rec, start_date, end_date)):
                continue
            if groups:
                hits = sum(1 for g in groups if any(w in rec["_text"] for w in g))
                if hits == 0:
                    continue
            else:
                hits = 0
            scored.append((hits, rec))
        scored.sort(key=lambda x: (-x[0], x[1]["_date"]))
        results = [self.summary(r) for _, r in scored[:limit]]

        cand_hits = []
        for c in self.candidates:
            text = " ".join(c.values()).lower()
            if groups and any(any(w in text for w in g) for g in groups):
                if not country or country in c.get("국가", ""):
                    cand_hits.append(c)
        return {"본표_검색결과": results, "본표_전체_일치건수": len(scored), "추가후보_일치": cand_hits[:4]}

    @staticmethod
    def summary(rec) -> dict:
        def cut(s, n):
            s = str(s)
            return s if len(s) <= n else s[:n] + "…"

        return {
            "번호": rec["번호"],
            "국가": rec.get("국가(작성 주체)"),
            "사료명": rec.get("사료명 / 총서"),
            "날짜(원문)": rec.get("날짜(원문 표기)"),
            "양력": rec.get("양력"),
            "발신→수신": rec.get("발신 → 수신"),
            "원문(요약)": cut(rec.get("원문 (핵심 구절)"), 160),
            "확인되는 사실": rec.get("확인되는 사실"),
            "검증 상태": rec.get("검증 상태"),
        }

    def get(self, number: int):
        for rec in self.sources:
            if rec["번호"] == number:
                return {k: v for k, v in rec.items() if not k.startswith("_")}
        return None

    def timeline(self, start_date: str = "", end_date: str = "", country: str = ""):
        recs = [r for r in self.sources if self._country_ok(r, country) and self._date_ok(r, start_date, end_date)]
        recs.sort(key=lambda r: r["_date"] or "9999")
        return [
            {
                "번호": r["번호"],
                "양력": r.get("양력"),
                "국가": str(r.get("국가(작성 주체)")).split(" ")[0],
                "사료명": r.get("사료명 / 총서"),
                "확인되는 사실": r.get("확인되는 사실"),
                "검증 상태": r.get("검증 상태"),
            }
            for r in recs
        ]

    def overview(self) -> str:
        """시스템 프롬프트에 넣을 데이터 개요 (사료 목록 한 줄씩)."""
        lines = []
        for r in sorted(self.sources, key=lambda r: r["번호"]):
            country = str(r.get("국가(작성 주체)")).split(" ")[0]
            lines.append(f"{r['번호']}. [{country}] {r.get('양력')} | {r.get('사료명 / 총서')} | {r.get('검증 상태')}")
        return "\n".join(lines)
