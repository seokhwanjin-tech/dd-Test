# -*- coding: utf-8 -*-
"""
삼성 vs LG 전자제품 대시보드
- 데이터: 삼성_LG_전자제품_샘플.csv
- 기획: 삼성_LG_대시보드_UX기획.md (v2)
"""
import re

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ──────────────────────────────────────────────────────────────
# 기본 설정 / 컬러 가이드 (기획서 §9)
# ──────────────────────────────────────────────────────────────
CSV_PATH = "삼성_LG_전자제품_샘플.csv"

C_SAMSUNG = "#1428A0"   # 삼성 = 블루 계열
C_LG = "#C4184B"        # LG = 핑크/레드 계열
C_POS = "#2E9E5B"       # 긍정도 = 초록톤
C_NEG = "#E8743B"       # 부정도 = 주황/빨강톤
MFR_COLORS = {"삼성": C_SAMSUNG, "LG": C_LG}
FONT = "Malgun Gothic, Apple SD Gothic Neo, sans-serif"

st.set_page_config(page_title="삼성 vs LG 전자제품 대시보드", page_icon="📊", layout="wide")

st.markdown(
    """
    <style>
      .block-container { padding-top: 2rem; padding-bottom: 2rem; }
      .kpi-card {
        border: 1px solid #E4E7EC; border-radius: 12px; padding: 14px 16px 12px 16px;
        background: #FFFFFF; height: 100%;
      }
      .kpi-title { font-size: 0.86rem; color: #667085; font-weight: 600; margin-bottom: 2px; }
      .kpi-delta { font-size: 0.78rem; color: #344054; margin-bottom: 10px; }
      .kpi-row { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
      .kpi-name { width: 34px; font-size: 0.78rem; color: #475467; font-weight: 700; }
      .kpi-val { width: 96px; font-size: 0.95rem; font-weight: 700; color: #101828; text-align: right; }
      .kpi-bar-bg { flex: 1; background: #F2F4F7; border-radius: 4px; height: 8px; }
      .kpi-bar { height: 8px; border-radius: 4px; }
      .kpi-desc {
        font-size: 0.72rem; color: #667085; border-top: 1px dashed #E4E7EC;
        padding-top: 8px; margin-top: 8px; line-height: 1.35;
      }
      .scope-box {
        background: #EEF1F5; border-left: 3px solid #98A2B3; border-radius: 4px;
        padding: 6px 8px; font-size: 0.72rem; color: #475467; margin-top: 6px;
      }
      .q-bubble {
        background: #E7ECF7; border-radius: 10px; padding: 8px 10px;
        font-size: 0.84rem; color: #1D2939; margin-bottom: 6px;
      }
      .a-bubble {
        background: #FFFFFF; border: 1px solid #E4E7EC; border-radius: 10px; padding: 10px 12px;
        font-size: 0.84rem; color: #1D2939; line-height: 1.5;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


# ──────────────────────────────────────────────────────────────
# 데이터 로드
# ──────────────────────────────────────────────────────────────
@st.cache_data
def load_data(path):
    df = pd.read_csv(path, encoding="utf-8-sig")
    df["수집일"] = pd.to_datetime(df["수집일"])
    df["출시일"] = pd.to_datetime(df["출시일"])
    df["주"] = df["수집일"].dt.to_period("W").dt.start_time
    return df


try:
    df_all = load_data(CSV_PATH)
except FileNotFoundError:
    st.error("데이터 파일을 찾을 수 없습니다: " + CSV_PATH)
    st.stop()

MFRS = ["삼성", "LG"]
CATS = sorted(df_all["분류"].unique().tolist())
PLATS = sorted(df_all["수집플랫폼"].unique().tolist())
DMIN, DMAX = df_all["수집일"].min().date(), df_all["수집일"].max().date()


# ──────────────────────────────────────────────────────────────
# 필터 상태 (AI 채팅 → "대시보드에 반영" 연동, 기획서 §7-1 / §10)
# ──────────────────────────────────────────────────────────────
st.session_state.setdefault("f_mfr", "전체")
st.session_state.setdefault("f_cat", [])
st.session_state.setdefault("f_plat", [])
st.session_state.setdefault("f_date", (DMIN, DMAX))
st.session_state.setdefault("messages", [])

# 채팅에서 요청한 필터를 위젯 생성 전에 반영
if "pending_filters" in st.session_state:
    for _k, _v in st.session_state.pop("pending_filters").items():
        st.session_state[_k] = _v


st.markdown("## 📊 삼성 vs LG 전자제품 대시보드")
st.caption("가격·소비자 반응을 제조사/분류/플랫폼별로 비교합니다. 오른쪽 AI 채팅에 자연어로 질문할 수도 있습니다.")

# ── 상단 필터 바 (기획서 §4)
with st.container(border=True):
    c1, c2, c3, c4 = st.columns([1.1, 2, 2, 2])
    c1.radio("제조사", ["전체", "삼성", "LG"], key="f_mfr", horizontal=True,
             help="비교할 제조사를 선택합니다. 기본값은 전체입니다.")
    c2.multiselect("분류", CATS, key="f_cat", placeholder="전체 분류",
                   help="비워두면 전체 분류가 표시됩니다.")
    c3.multiselect("수집플랫폼", PLATS, key="f_plat", placeholder="전체 플랫폼",
                   help="데이터를 수집한 채널(공식몰/오픈마켓)입니다.")
    c4.date_input("기간 (수집일)", key="f_date", min_value=DMIN, max_value=DMAX,
                  help="수집일 기준 기간입니다.")


def apply_filters(df):
    out = df.copy()
    if st.session_state.f_mfr != "전체":
        out = out[out["제조사"] == st.session_state.f_mfr]
    if st.session_state.f_cat:
        out = out[out["분류"].isin(st.session_state.f_cat)]
    if st.session_state.f_plat:
        out = out[out["수집플랫폼"].isin(st.session_state.f_plat)]
    d = st.session_state.f_date
    if isinstance(d, (tuple, list)) and len(d) == 2:
        out = out[(out["수집일"].dt.date >= d[0]) & (out["수집일"].dt.date <= d[1])]
    return out


dff = apply_filters(df_all)

if dff.empty:
    st.warning("선택한 조건에 해당하는 데이터가 없습니다. 필터를 넓혀 주세요.")
    st.stop()


# ──────────────────────────────────────────────────────────────
# 레이아웃: 좌측 대시보드 / 우측 AI 채팅 패널 (기획서 §8)
# ──────────────────────────────────────────────────────────────
left, right = st.columns([3, 1.15], gap="medium")


def fmt(metric, v):
    if pd.isna(v):
        return "–"
    return "{:,.0f}원".format(v) if metric == "가격" else "{:.1f}점".format(v)


def kpi_card(title, metric, desc, lower_is_better=False):
    """KPI 카드 (기획서 §5) — 양사 수치 병기 + 미니 색상 바 + 지표 설명 1줄"""
    vals = {}
    for m in MFRS:
        sub = dff.loc[dff["제조사"] == m, metric]
        vals[m] = sub.mean() if len(sub) else float("nan")
    valid = [v for v in vals.values() if pd.notna(v)]
    vmax = max(valid) if valid else 1

    if all(pd.notna(v) for v in vals.values()) and vals["LG"]:
        diff = (vals["삼성"] - vals["LG"]) / vals["LG"] * 100
        arrow = "▲" if diff > 0 else ("▼" if diff < 0 else "–")
        good = (diff < 0) if lower_is_better else (diff > 0)
        color = "#2E9E5B" if good else "#D92D20"
        if abs(diff) < 0.05:
            color, arrow = "#667085", "–"
        delta = ("삼성이 LG 대비 <span style='color:{};font-weight:700'>{} {:.1f}%</span>"
                 .format(color, arrow, abs(diff)))
    else:
        delta = "<span style='color:#667085'>한쪽 제조사만 선택되어 비교 불가</span>"

    rows = ""
    for m in MFRS:
        w = 0 if (pd.isna(vals[m]) or vmax == 0) else vals[m] / vmax * 100
        rows += (
            "<div class='kpi-row'>"
            "<div class='kpi-name'>{}</div>"
            "<div class='kpi-val'>{}</div>"
            "<div class='kpi-bar-bg'><div class='kpi-bar' style='width:{:.0f}%;background:{}'></div></div>"
            "</div>"
        ).format(m, fmt(metric, vals[m]), w, MFR_COLORS[m])

    return ("<div class='kpi-card' title='{desc}'>"
            "<div class='kpi-title'>{title}</div>"
            "<div class='kpi-delta'>{delta}</div>{rows}"
            "<div class='kpi-desc'>{desc}</div></div>"
            ).format(desc=desc, title=title, delta=delta, rows=rows)


def style(fig, h=340):
    fig.update_layout(
        height=h, font=dict(family=FONT, size=12),
        margin=dict(l=10, r=10, t=10, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=None),
        plot_bgcolor="#FFFFFF", paper_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(gridcolor="#F2F4F7")
    fig.update_yaxes(gridcolor="#F2F4F7")
    return fig


with left:
    # ── KPI 카드 4개 (기획서 §5)
    k1, k2, k3, k4 = st.columns(4)
    cards = [
        (k1, "평균 가격", "가격",
         "선택 조건에서 수집된 상품 판매가의 산술평균입니다.", False),
        (k2, "소비자반응지표 평균", "소비자반응지표",
         "소비자반응지표 = 긍정도·부정도를 합쳐 산출한 0~100 종합 반응 점수(높을수록 좋음).", False),
        (k3, "평균 긍정도", "소비자긍정도",
         "리뷰·언급 중 긍정 반응의 비중(0~100, 높을수록 좋음).", False),
        (k4, "평균 부정도", "소비자부정도",
         "리뷰·언급 중 부정 반응의 비중(0~100, 낮을수록 좋음).", True),
    ]
    for col, title, metric, desc, low in cards:
        col.markdown(kpi_card(title, metric, desc, low), unsafe_allow_html=True)

    st.write("")

    # ── ① 분류별 평균 가격 비교 (그룹 막대)
    st.markdown("#### ① 분류별 평균 가격 비교")
    st.caption("카테고리별 가격 포지셔닝을 비교합니다. 범례를 클릭하면 한 제조사만 볼 수 있습니다.")
    g1 = dff.groupby(["분류", "제조사"], as_index=False)["가격"].mean()
    fig1 = px.bar(g1, x="분류", y="가격", color="제조사", barmode="group",
                  color_discrete_map=MFR_COLORS,
                  category_orders={"분류": sorted(g1["분류"].unique())})
    fig1.update_traces(hovertemplate="%{x} · %{fullData.name}<br>평균가격 %{y:,.0f}원<extra></extra>")
    fig1.update_yaxes(title="평균 가격(원)", tickformat=",.0f")
    fig1.update_xaxes(title=None)
    st.plotly_chart(style(fig1), width="stretch")

    # ── ② 제조사별 반응지표 추이 (라인)
    st.markdown("#### ② 제조사별 소비자반응지표 추이 (주 단위)")
    st.caption("수집일을 주 단위로 묶은 평균 반응지표입니다. 시간에 따른 반응 변화를 추적합니다.")
    g2 = dff.groupby(["주", "제조사"], as_index=False)["소비자반응지표"].mean().sort_values("주")
    fig2 = px.line(g2, x="주", y="소비자반응지표", color="제조사",
                   markers=True, color_discrete_map=MFR_COLORS)
    fig2.update_traces(hovertemplate="%{x|%Y-%m-%d} 주<br>%{fullData.name} %{y:.1f}점<extra></extra>")
    fig2.update_yaxes(title="소비자반응지표(점)")
    fig2.update_xaxes(title="수집 주")
    st.plotly_chart(style(fig2), width="stretch")

    cA, cB = st.columns(2)

    # ── ③ 긍정도-부정도 다이버징 막대
    with cA:
        st.markdown("#### ③ 긍정도 · 부정도 비교")
        st.caption("왼쪽(주황)=부정도, 오른쪽(초록)=긍정도. 카테고리별 호불호 구조를 봅니다.")
        g3 = dff.groupby(["분류", "제조사"], as_index=False)[["소비자긍정도", "소비자부정도"]].mean()
        fig3 = go.Figure()
        for m in MFRS:
            sub = g3[g3["제조사"] == m]
            if sub.empty:
                continue
            op = 1.0 if m == "삼성" else 0.5
            fig3.add_bar(y=sub["분류"], x=-sub["소비자부정도"], name=m + " 부정도",
                         orientation="h", offsetgroup=m, marker_color=C_NEG, marker_opacity=op,
                         customdata=sub["소비자부정도"],
                         hovertemplate="%{y} · " + m + "<br>부정도 %{customdata:.1f}점<extra></extra>")
            fig3.add_bar(y=sub["분류"], x=sub["소비자긍정도"], name=m + " 긍정도",
                         orientation="h", offsetgroup=m, marker_color=C_POS, marker_opacity=op,
                         hovertemplate="%{y} · " + m + "<br>긍정도 %{x:.1f}점<extra></extra>")
        fig3.update_layout(barmode="relative")
        fig3.update_xaxes(title="← 부정도 | 긍정도 →",
                          tickvals=[-40, -20, 0, 20, 40, 60, 80],
                          ticktext=["40", "20", "0", "20", "40", "60", "80"],
                          zeroline=True, zerolinecolor="#98A2B3")
        fig3.update_yaxes(title=None)
        st.plotly_chart(style(fig3, 430), width="stretch")
        st.caption("진한 색 = 삼성, 옅은 색 = LG")

    # ── ④ 가격 vs 반응지표 산점도
    with cB:
        st.markdown("#### ④ 가격 vs 반응지표 상관")
        st.caption("점 크기는 긍정도입니다. 왼쪽 위(저가·고반응)가 가성비 구간입니다.")
        fig4 = px.scatter(dff, x="가격", y="소비자반응지표", color="제조사",
                          size="소비자긍정도", size_max=18, opacity=0.8,
                          color_discrete_map=MFR_COLORS,
                          hover_data={"상품명": True, "분류": True, "가격": ":,.0f",
                                      "소비자반응지표": ":.1f", "소비자긍정도": ":.1f"})
        fig4.update_xaxes(title="가격(원)", tickformat=",.0f")
        fig4.update_yaxes(title="소비자반응지표(점)")
        st.plotly_chart(style(fig4, 430), width="stretch")
        corr = dff["가격"].corr(dff["소비자반응지표"])
        st.caption("가격-반응지표 상관계수: **{:.2f}** (0에 가까울수록 가격과 반응은 무관)".format(corr))

    # ── ⑤ 플랫폼별 비중 (도넛)
    st.markdown("#### ⑤ 플랫폼별 수집 비중")
    st.caption("어느 채널에서 수집된 데이터가 많은지 보여줍니다.")
    g5 = dff["수집플랫폼"].value_counts().reset_index()
    g5.columns = ["수집플랫폼", "건수"]
    fig5 = px.pie(g5, names="수집플랫폼", values="건수", hole=0.55,
                  color_discrete_sequence=["#1428A0", "#5B7CE6", "#C4184B", "#E8A0B6"])
    fig5.update_traces(textinfo="label+percent",
                       hovertemplate="%{label}<br>%{value}건 (%{percent})<extra></extra>")
    st.plotly_chart(style(fig5, 330), width="stretch")


# ──────────────────────────────────────────────────────────────
# AI 채팅 엔진 (기획서 §7)
#   질의 의도 파악 → DB 조회/집계 → 근거 기반 답변 → 데이터 범위 표기
# ──────────────────────────────────────────────────────────────
MIN_N = 3  # 표본이 이보다 적으면 추정하지 않고 "데이터 부족" 안내 (§7-5)

PLAT_ALIAS = {"쿠팡": "쿠팡", "지마켓": "지마켓", "g마켓": "지마켓", "gmarket": "지마켓",
              "삼성공식": "삼성공식", "lg공식": "lg공식", "엘지공식": "lg공식"}
CAT_ALIAS = {"휴대폰": "스마트폰", "핸드폰": "스마트폰", "티비": "TV", "냉장": "냉장고",
             "세탁": "세탁기", "건조": "건조기", "청소": "청소기", "에어컨": "에어컨",
             "모니터": "모니터", "노트북": "노트북", "공기청정": "공기청정기"}


def parse_intent(q):
    """질의 의도 파악 (§7-2 step 2) — 제조사/분류/플랫폼/기간/지표 파라미터 추출"""
    ql = q.lower()
    p = {"제조사": [], "분류": [], "플랫폼": [], "지표": "소비자반응지표", "월": []}

    if "삼성" in q:
        p["제조사"].append("삼성")
    if "lg" in ql or "엘지" in q:
        p["제조사"].append("LG")

    for c in CATS:
        if c.lower() in ql:
            p["분류"].append(c)
    for k, v in CAT_ALIAS.items():
        if k in ql and v in CATS and v not in p["분류"]:
            p["분류"].append(v)

    for k, v in PLAT_ALIAS.items():
        if k in ql and v not in p["플랫폼"]:
            p["플랫폼"].append(v)

    if "긍정" in q:
        p["지표"] = "소비자긍정도"
    elif "부정" in q or "불만" in q:
        p["지표"] = "소비자부정도"
    elif any(k in q for k in ["가격", "비싼", "저렴", "싼"]):
        p["지표"] = "가격"

    for mth in re.findall(r"(\d{1,2})\s*월", q):
        if 1 <= int(mth) <= 12:
            p["월"].append(int(mth))
    return p


def subset(p):
    """DB 조회 (§7-2 step 3)"""
    d = df_all.copy()
    if p["제조사"]:
        d = d[d["제조사"].isin(p["제조사"])]
    if p["분류"]:
        d = d[d["분류"].isin(p["분류"])]
    if p["플랫폼"]:
        d = d[d["수집플랫폼"].isin(p["플랫폼"])]
    if p["월"]:
        d = d[d["수집일"].dt.month.isin(p["월"])]
    return d


def unit(metric, v):
    return "{:,.0f}원".format(v) if metric == "가격" else "{:.1f}점".format(v)


def _has_batchim(word):
    """마지막 글자에 받침이 있는지 (조사 선택용)"""
    w = str(word).strip()
    if not w:
        return False
    ch = w[-1]
    if "가" <= ch <= "힣":
        return (ord(ch) - 0xAC00) % 28 != 0
    if ch.isascii() and ch.isalpha():
        return ch.lower() in "lmnr"   # 엘/엠/엔/알 = 받침 있음
    if ch.isdigit():
        return ch in "0136780"
    return True


def josa(word, with_b, without_b):
    """받침 유무에 맞는 조사를 붙인다. 예: josa('삼성','이','가') -> '삼성이'"""
    return "{}{}".format(word, with_b if _has_batchim(word) else without_b)


def scope_text(d, p):
    """§7-5 신뢰성 장치 — 사용한 데이터 조건(기간/제조사/분류/표본 수) 고정 표기"""
    if d.empty:
        return "사용된 데이터 범위: 해당 조건 데이터 없음 (n=0건)"
    period = "{:%Y.%m.%d}~{:%Y.%m.%d}".format(d["수집일"].min(), d["수집일"].max())
    parts = ["기간 " + period,
             "제조사 " + ("/".join(p["제조사"]) if p["제조사"] else "전체"),
             "분류 " + ("/".join(p["분류"]) if p["분류"] else "전체"),
             "플랫폼 " + ("/".join(p["플랫폼"]) if p["플랫폼"] else "전체")]
    return "사용된 데이터 범위: " + " · ".join(parts) + " · n={}건".format(len(d))


def answer(q):
    """질문 → {text, table, scope, filters} 근거 기반 답변 (§7-2 step 4)"""
    p = parse_intent(q)
    d = subset(p)
    ql = q.lower()
    res = {"scope": scope_text(d, p), "table": None,
           "filters": {"f_mfr": p["제조사"][0] if len(p["제조사"]) == 1 else "전체",
                       "f_cat": p["분류"], "f_plat": p["플랫폼"]}}

    # 질문에서 아무 신호도 못 찾으면 임의 추정 대신 안내 (§7-5)
    CUES = ["반응", "긍정", "부정", "가격", "비싼", "저렴", "카테고리", "분류", "플랫폼", "채널",
            "추천", "가성비", "비교", "어디", "제일", "가장", "지표", "평균", "많", "높", "낮"]
    if not any([p["제조사"], p["분류"], p["플랫폼"], p["월"]]) and not any(k in ql for k in CUES):
        res["text"] = ("무엇을 비교할지 파악하지 못했습니다. 제조사(삼성/LG)·분류·플랫폼·지표를 "
                       "넣어서 물어봐 주세요. 예: <b>삼성이랑 LG 냉장고 중 반응 더 좋은 건?</b>")
        return res

    if len(d) < MIN_N:
        res["text"] = ("이 조건에 대한 데이터가 부족합니다(n={}건). 임의로 추정하지 않겠습니다. "
                       "분류·플랫폼 조건을 넓혀서 다시 물어봐 주세요.".format(len(d)))
        return res

    m = p["지표"]
    lower_better = (m == "소비자부정도")
    # "비싼"의 '싼'이 저가 질의로 오인되지 않게 먼저 제거
    ql_low = ql.replace("비싼", "").replace("비싸", "").replace("비쌈", "")
    ask_low = any(k in ql_low for k in ["낮", "최저", "안 좋", "안좋", "나쁜", "저렴", "싼", "적은"])

    # (1) 가성비 / 추천
    if any(k in ql for k in ["가성비", "가격 대비", "가격대비", "추천"]):
        g = d.groupby(["상품명", "제조사"], as_index=False).agg(
            가격=("가격", "mean"), 반응지표=("소비자반응지표", "mean"), 건수=("가격", "size"))
        g["가성비지수"] = g["반응지표"] / (g["가격"] / 1_000_000)
        g = g.sort_values("가성비지수", ascending=False).head(3)
        top = g.iloc[0]
        res["text"] = ("가격 대비 반응이 가장 좋은 제품은 <b>{}</b>({})입니다. "
                       "평균 {:,.0f}원에 반응지표 {:.1f}점으로, 백만원당 반응 {:.1f}점입니다. "
                       "상위 3개를 표로 정리했습니다.".format(
                           top["상품명"], top["제조사"], top["가격"],
                           top["반응지표"], top["가성비지수"]))
        res["table"] = g[["상품명", "제조사", "가격", "반응지표", "가성비지수"]].round(1)
        return res

    # (2) 플랫폼 비교
    if p["플랫폼"] or any(k in ql for k in ["플랫폼", "채널", "어디서", "어느 몰"]):
        g = d.groupby("수집플랫폼", as_index=False).agg(**{m: (m, "mean"), "건수": (m, "size")})
        g = g[g["건수"] >= MIN_N].sort_values(m, ascending=lower_better)
        if g.empty:
            res["text"] = "플랫폼별로 나누면 표본이 {}건 미만이라 비교가 어렵습니다.".format(MIN_N)
            return res
        if len(g) == 1:
            one = g.iloc[0]
            res["text"] = ("이 조건에서는 <b>{}</b> 한 곳만 표본 {}건 이상이라 플랫폼 간 비교가 "
                           "불가합니다. {} {} 평균은 {}({}건)입니다.".format(
                               one["수집플랫폼"], MIN_N, one["수집플랫폼"], m,
                               unit(m, one[m]), int(one["건수"])))
            res["table"] = g.round(1)
            return res
        best, worst = g.iloc[0], g.iloc[-1]
        res["text"] = ("{} 기준으로 <b>{}</b>{} {}으로 가장 {}, 반대편은 {}({})입니다. "
                       "표본 {}건 미만 플랫폼은 제외했습니다.".format(
                           m, best["수집플랫폼"], "이" if _has_batchim(best["수집플랫폼"]) else "가",
                           unit(m, best[m]),
                           "낮고(부정도는 낮을수록 좋음)" if lower_better else "높고",
                           worst["수집플랫폼"], unit(m, worst[m]), MIN_N))
        res["table"] = g.round(1)
        return res

    # (3) 카테고리 순위 — 제조사를 지목한 질문은 (4) 제조사 비교로 보낸다
    cat_cue = any(k in ql for k in ["카테고리", "분류", "제품군"])
    rank_cue = any(k in ql for k in ["제일", "가장", "top", "최고", "최저", "순위"])
    if (not p["분류"]) and (cat_cue or (rank_cue and not p["제조사"])):
        g = d.groupby("분류", as_index=False).agg(**{m: (m, "mean"), "건수": (m, "size")})
        g = g[g["건수"] >= MIN_N]
        if g.empty:
            res["text"] = "분류별로 나누면 표본이 {}건 미만이라 순위를 낼 수 없습니다.".format(MIN_N)
            return res
        g = g.sort_values(m, ascending=ask_low)
        head = g.iloc[0]
        res["text"] = ("{} 가장 {} 카테고리는 <b>{}</b>({}, n={}건)입니다. "
                       "전체 순위는 아래 표를 보세요.".format(
                           josa(m, "이", "가"), "낮은" if ask_low else "높은", head["분류"],
                           unit(m, head[m]), int(head["건수"])))
        res["table"] = g.round(1)
        return res

    # (4) 제조사 비교 (기본)
    g_raw = d.groupby("제조사", as_index=False).agg(**{m: (m, "mean"), "건수": (m, "size")})
    g = g_raw[g_raw["건수"] >= MIN_N]
    if len(g) < 2:
        if len(g) == 0:
            res["text"] = "이 조건에 대한 데이터가 부족합니다. 조건을 넓혀 주세요."
        else:
            only = g.iloc[0]
            thin = g_raw[g_raw["건수"] < MIN_N]
            note = ("{} 표본이 {}건뿐이라 제외했습니다.".format(
                josa(thin.iloc[0]["제조사"], "은", "는"), int(thin.iloc[0]["건수"]))
                if len(thin) else "다른 제조사 데이터가 없습니다.")
            res["text"] = ("이 조건에서는 {} 한 곳만 비교 가능합니다({} {} 평균 {}, n={}건). {}".format(
                only["제조사"], only["제조사"], m, unit(m, only[m]), int(only["건수"]), note))
            res["table"] = g_raw.round(1)
        return res
    g = g.sort_values(m, ascending=lower_better)
    win, lose = g.iloc[0], g.iloc[1]
    gap = abs(win[m] - lose[m])
    cat_txt = ("/".join(p["분류"]) + " ") if p["분류"] else ""
    res["text"] = ("{}{} 기준으로 <b>{}</b>{} {}으로, {}({})보다 {} 더 {}".format(
        cat_txt, m, win["제조사"], "이" if _has_batchim(win["제조사"]) else "가",
        unit(m, win[m]), lose["제조사"], unit(m, lose[m]),
        unit(m, gap), "낮습니다(부정도는 낮을수록 좋음)." if lower_better else "높습니다."))
    res["table"] = g.round(1)
    return res


# ──────────────────────────────────────────────────────────────
# 우측 AI 채팅 패널 (기획서 §7-1 ~ §7-5)
# ──────────────────────────────────────────────────────────────
with right:
    st.markdown("#### 🤖 AI 데이터 채팅")
    st.caption("수집 DB를 직접 조회·집계해서 답합니다. 답변마다 사용한 데이터 범위를 표기합니다.")

    with st.expander("이렇게 물어보세요", expanded=False):
        st.markdown(
            "- 삼성이랑 LG 냉장고 중에 반응 더 좋은 건?\n"
            "- 요즘 반응지표 제일 낮은 카테고리가 뭐야?\n"
            "- 쿠팡이랑 지마켓 중에 어디서 삼성 제품 반응이 더 좋아?\n"
            "- 가격 대비 반응 좋은 제품 3개만 추천해줘"
        )

    with st.container(height=560, border=False):
        if not st.session_state.messages:
            st.markdown(
                "<div class='a-bubble'>안녕하세요. 대시보드 데이터에 대해 무엇이든 물어보세요.<br>"
                "예: <b>삼성이랑 LG 세탁기 중 반응 더 좋은 건?</b></div>",
                unsafe_allow_html=True)

        for i, msg in enumerate(st.session_state.messages):
            st.markdown("<div class='q-bubble'>🙋 {}</div>".format(msg["q"]), unsafe_allow_html=True)
            st.markdown("<div class='a-bubble'>{}</div>".format(msg["text"]), unsafe_allow_html=True)
            if msg.get("table") is not None:
                st.dataframe(msg["table"], hide_index=True, width="stretch")
            st.markdown("<div class='scope-box'>📌 {}</div>".format(msg["scope"]),
                        unsafe_allow_html=True)
            f = msg.get("filters") or {}
            if f.get("f_mfr", "전체") != "전체" or f.get("f_cat") or f.get("f_plat"):
                if st.button("↩ 이 결과, 대시보드에 반영", key="apply_{}".format(i),
                             width="stretch"):
                    st.session_state["pending_filters"] = {
                        "f_mfr": f.get("f_mfr", "전체"),
                        "f_cat": f.get("f_cat", []),
                        "f_plat": f.get("f_plat", []),
                    }
                    st.rerun()
            st.write("")

    q = st.chat_input("궁금한 걸 물어보세요")
    if q:
        st.session_state.messages.append(dict({"q": q}, **answer(q)))
        st.rerun()

    if st.session_state.messages:
        if st.button("대화 초기화", width="stretch"):
            st.session_state.messages = []
            st.rerun()

st.divider()
st.caption("데이터: {} · 전체 {}건 · 수집기간 {:%Y.%m.%d}~{:%Y.%m.%d} · 현재 필터 적용 {}건"
           .format(CSV_PATH, len(df_all), DMIN, DMAX, len(dff)))
