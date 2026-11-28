# -*- coding: utf-8 -*-
"""
삼성닷컴 상품 수집 데이터 대시보드
- 데이터: 삼성닷컴_테스트.csv (같은 폴더)
- 실행: streamlit run app.py
"""
import os

import pandas as pd
import plotly.express as px
import streamlit as st

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "삼성닷컴_테스트.csv")

st.set_page_config(page_title="삼성닷컴 상품 대시보드", page_icon="📊", layout="wide")

FONT = "Malgun Gothic, Apple SD Gothic Neo, sans-serif"
BLUE = "#1428A0"


# ──────────────────────────────────────────────────────────────
# 데이터 로드 (파일 수정시각 mtime 을 캐시 키로 사용 → 파일이 바뀌면 자동 갱신)
# ──────────────────────────────────────────────────────────────
@st.cache_data
def load_data(path: str, mtime: float) -> pd.DataFrame:
    for enc in ("utf-8-sig", "cp949"):
        try:
            df = pd.read_csv(path, encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    df.columns = [c.strip() for c in df.columns]

    for col in ["가격", "구독월납부액", "별점", "리뷰", "카드순번"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "수집일시" in df.columns:
        df["수집일시"] = pd.to_datetime(df["수집일시"], errors="coerce")
    if "용량" in df.columns:
        df["용량_L"] = pd.to_numeric(
            df["용량"].astype(str).str.extract(r"([\d.]+)")[0], errors="coerce"
        )
    for col in ["대분류", "소분류", "브랜드", "상품명", "모델명", "가격표기방식", "옵션", "용량"]:
        if col in df.columns:
            df[col] = df[col].fillna("(없음)").astype(str).str.strip()
    return df


if not os.path.exists(CSV_PATH):
    st.error(f"데이터 파일을 찾을 수 없습니다: {CSV_PATH}")
    st.stop()

mtime = os.path.getmtime(CSV_PATH)
raw = load_data(CSV_PATH, mtime)


def won(v) -> str:
    return "-" if pd.isna(v) else f"{v:,.0f}원"


def style_fig(fig, height=380):
    fig.update_layout(
        font_family=FONT,
        height=height,
        margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    return fig


# ──────────────────────────────────────────────────────────────
# 사이드바 필터
# ──────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("🔎 필터")

    def multi(label, col, data):
        opts = sorted(data[col].unique().tolist())
        return st.multiselect(label, opts, default=opts)

    sel_big = multi("대분류", "대분류", raw)
    f = raw[raw["대분류"].isin(sel_big)]
    sel_small = multi("소분류", "소분류", f)
    f = f[f["소분류"].isin(sel_small)]
    sel_prod = multi("상품명", "상품명", f)
    f = f[f["상품명"].isin(sel_prod)]
    sel_ptype = multi("가격표기방식", "가격표기방식", f)
    f = f[f["가격표기방식"].isin(sel_ptype)]

    priced = f["가격"].dropna()
    if len(priced) and priced.min() < priced.max():
        lo, hi = int(priced.min()), int(priced.max())
        pr = st.slider("가격 범위(원)", lo, hi, (lo, hi), step=10000, format="%d")
        include_na = st.checkbox("가격 미표시 상품 포함", value=True)
        mask = f["가격"].between(pr[0], pr[1])
        if include_na:
            mask |= f["가격"].isna()
        f = f[mask]

    st.divider()
    st.caption(f"파일: `{os.path.basename(CSV_PATH)}`")
    st.caption(f"파일 수정시각: {pd.Timestamp(mtime, unit='s', tz='UTC').tz_convert('Asia/Seoul'):%Y-%m-%d %H:%M:%S}")
    if st.button("🔄 캐시 비우고 새로고침"):
        st.cache_data.clear()
        st.rerun()

df = f.copy()

# ──────────────────────────────────────────────────────────────
# 헤더 & KPI
# ──────────────────────────────────────────────────────────────
st.title("📊 삼성닷컴 상품 대시보드")
collected = raw["수집일시"].max() if "수집일시" in raw.columns else None
st.caption(
    (f"수집일시: {collected:%Y-%m-%d %H:%M} · " if collected is not None and pd.notna(collected) else "")
    + f"전체 {len(raw):,}행 중 {len(df):,}행 표시"
)

if df.empty:
    st.warning("필터 조건에 맞는 데이터가 없습니다.")
    st.stop()

prod = (
    df.groupby("상품명", as_index=False)
    .agg(
        소분류=("소분류", "first"),
        모델수=("모델명", "nunique"),
        별점=("별점", "max"),
        리뷰=("리뷰", "max"),
        최저가=("가격", "min"),
        최고가=("가격", "max"),
        평균가=("가격", "mean"),
        최저구독료=("구독월납부액", "min"),
        용량=("용량", "first"),
    )
    .sort_values("리뷰", ascending=False)
)

def manwon(v) -> str:
    return "-" if pd.isna(v) else f"{v / 10000:,.0f}만원"


k = st.columns(3) + st.columns(3)
k[0].metric("상품 수", f"{df['상품명'].nunique():,}개")
k[1].metric("모델(옵션) 수", f"{df['모델명'].nunique():,}개")
k[2].metric("평균 가격", manwon(df["가격"].mean()), won(df["가격"].mean()), delta_color="off")
k[3].metric("최저가", manwon(df["가격"].min()), f"최고가 {manwon(df['가격'].max())}", delta_color="off")
w_rating = (prod["별점"] * prod["리뷰"]).sum() / prod["리뷰"].sum() if prod["리뷰"].sum() else float("nan")
k[4].metric("평균 별점(리뷰가중)", "-" if pd.isna(w_rating) else f"⭐ {w_rating:.2f}")
na_cnt = int(df["가격"].isna().sum())
k[5].metric("총 리뷰 수", f"{int(prod['리뷰'].sum()):,}건", f"가격 미표시 {na_cnt}개 모델", delta_color="off")

st.divider()

# ──────────────────────────────────────────────────────────────
# 탭
# ──────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs(["💰 가격 분석", "⭐ 상품·리뷰", "🎨 옵션·용량", "📋 원본 데이터"])

with tab1:
    c1, c2 = st.columns([3, 2])
    with c1:
        st.subheader("모델별 가격")
        p = df.dropna(subset=["가격"]).copy()
        if p.empty:
            st.info("가격이 표시된 모델이 없습니다.")
        else:
            p["라벨"] = p["모델명"] + " · " + p["옵션"]
            p = p.sort_values("가격")
            fig = px.bar(
                p, x="가격", y="라벨", color="상품명", orientation="h",
                hover_data={"옵션": True, "구독월납부액": ":,.0f", "가격": ":,.0f", "라벨": False},
                text=p["가격"].map(lambda v: f"{v/10000:,.0f}만원"),
            )
            fig.update_traces(textposition="outside", cliponaxis=False)
            fig.update_layout(yaxis_title=None, xaxis_title="가격(원)", xaxis_tickformat=",")
            st.plotly_chart(style_fig(fig, max(320, 34 * len(p) + 80)), width="stretch")
    with c2:
        st.subheader("가격표기방식 비중")
        pt = df["가격표기방식"].value_counts().reset_index()
        pt.columns = ["가격표기방식", "모델 수"]
        fig = px.pie(pt, names="가격표기방식", values="모델 수", hole=0.5)
        fig.update_traces(textinfo="label+value")
        st.plotly_chart(style_fig(fig, 300), width="stretch")

        st.subheader("일시불 가격 vs 구독 월납부액")
        s = df.dropna(subset=["가격", "구독월납부액"])
        if s.empty:
            st.info("구독 정보가 있는 모델이 없습니다.")
        else:
            fig = px.scatter(
                s, x="가격", y="구독월납부액", color="상품명",
                hover_data=["모델명", "옵션"], size_max=14,
            )
            fig.update_traces(marker=dict(size=12, line=dict(width=1, color="white")))
            fig.update_layout(xaxis_tickformat=",", yaxis_tickformat=",", showlegend=False)
            st.plotly_chart(style_fig(fig, 300), width="stretch")

    st.subheader("상품별 가격 범위")
    pr_df = prod.dropna(subset=["최저가"])
    if not pr_df.empty:
        fig = px.box(df.dropna(subset=["가격"]), x="가격", y="상품명", points="all", color="상품명")
        fig.update_layout(showlegend=False, yaxis_title=None, xaxis_tickformat=",")
        st.plotly_chart(style_fig(fig, max(260, 90 * len(pr_df) + 80)), width="stretch")

with tab2:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("상품별 리뷰 수")
        fig = px.bar(
            prod.sort_values("리뷰"), x="리뷰", y="상품명", orientation="h",
            color="별점", color_continuous_scale="Blues", text="리뷰",
        )
        fig.update_layout(yaxis_title=None)
        st.plotly_chart(style_fig(fig), width="stretch")
    with c2:
        st.subheader("별점 vs 리뷰 수")
        fig = px.scatter(
            prod, x="리뷰", y="별점", size="모델수", color="상품명",
            hover_data={"최저가": ":,.0f", "모델수": True}, size_max=40,
        )
        fig.update_layout(showlegend=False)
        st.plotly_chart(style_fig(fig), width="stretch")

    st.subheader("상품 요약표")
    st.dataframe(
        prod,
        hide_index=True,
        width="stretch",
        column_config={
            "별점": st.column_config.NumberColumn(format="⭐ %.1f"),
            "리뷰": st.column_config.NumberColumn(format="%d건"),
            "최저가": st.column_config.NumberColumn(format="localized"),
            "최고가": st.column_config.NumberColumn(format="localized"),
            "평균가": st.column_config.NumberColumn(format="localized"),
            "최저구독료": st.column_config.NumberColumn("최저 구독료(월)", format="localized"),
        },
    )

with tab3:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("옵션(색상)별 모델 수")
        op = df.groupby(["옵션", "상품명"]).size().reset_index(name="모델 수")
        fig = px.bar(op, x="모델 수", y="옵션", color="상품명", orientation="h")
        fig.update_layout(yaxis_title=None, yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(style_fig(fig, max(320, 30 * op["옵션"].nunique() + 100)), width="stretch")
    with c2:
        st.subheader("옵션별 평균 가격")
        og = df.dropna(subset=["가격"]).groupby("옵션", as_index=False)["가격"].mean().sort_values("가격")
        if og.empty:
            st.info("가격 데이터가 없습니다.")
        else:
            fig = px.bar(og, x="가격", y="옵션", orientation="h", color_discrete_sequence=[BLUE],
                         text=og["가격"].map(lambda v: f"{v/10000:,.0f}만원"))
            fig.update_traces(textposition="outside", cliponaxis=False)
            fig.update_layout(yaxis_title=None, xaxis_tickformat=",")
            st.plotly_chart(style_fig(fig, max(320, 30 * len(og) + 100)), width="stretch")

    if "용량_L" in df.columns and df["용량_L"].notna().any():
        st.subheader("용량(L) vs 가격")
        v = df.dropna(subset=["용량_L", "가격"])
        if not v.empty:
            fig = px.scatter(v, x="용량_L", y="가격", color="상품명", hover_data=["모델명", "옵션"])
            fig.update_traces(marker=dict(size=12))
            fig.update_layout(xaxis_title="용량(L)", yaxis_tickformat=",")
            st.plotly_chart(style_fig(fig, 340), width="stretch")

with tab4:
    st.subheader("원본 데이터")
    q = st.text_input("검색 (상품명 / 모델명 / 옵션)", "")
    view = df.drop(columns=["용량_L"], errors="ignore")
    if q:
        m = view[["상품명", "모델명", "옵션"]].apply(lambda s: s.str.contains(q, case=False, na=False)).any(axis=1)
        view = view[m]
    st.dataframe(
        view,
        hide_index=True,
        width="stretch",
        column_config={
            "수집일시": st.column_config.DatetimeColumn(format="YYYY-MM-DD HH:mm"),
            "가격": st.column_config.NumberColumn(format="localized"),
            "구독월납부액": st.column_config.NumberColumn(format="localized"),
        },
    )
    st.download_button(
        "⬇️ 필터 결과 CSV 다운로드",
        view.to_csv(index=False).encode("utf-8-sig"),
        file_name="삼성닷컴_필터결과.csv",
        mime="text/csv",
    )
