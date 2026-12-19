"""EduTrend AI — 배포용 최종 버전: 텍스트 분석 및 자동 보고서 생성."""
from __future__ import annotations

import hashlib
import streamlit as st
from data_loader import excel_sheets, read_table, select_documents, suggest_text_columns, suggest_year_column
from preprocessing_ui import render_preprocessing
from analysis_ui import render_analysis
from advanced_ui import render_advanced
from dashboard import render_dashboard
from workflow import PAGES, navigation

st.set_page_config(page_title="EduTrend AI | 교육 연구 동향 분석", page_icon="📊", layout="wide")

st.markdown("""
<style>
[data-testid="stHeader"] { background: transparent; }
.block-container { max-width: 1300px; padding-top: 2rem; padding-bottom: 4rem; }
</style>
""", unsafe_allow_html=True)


def render_upload():
    st.subheader("데이터 준비")
    st.write("교육 관련 논문 또는 기사 목록을 업로드하고, 분석할 텍스트 열을 선택하세요.")
    topic = st.text_input("연구 주제 (선택)", placeholder="예: AI 융합교육 연구 동향")
    with st.container(border=True):
        st.subheader("파일 업로드")
        uploaded = st.file_uploader(
            "분석할 논문·기사 데이터",
            type=["xlsx", "xls", "csv"],
            help="첫 번째 행이 열 이름이며, 한 행이 한 편의 논문 또는 기사인 파일을 사용하세요.",
        )
        st.caption("기말 과제 권장: 유효 문서 100편 이상. 소량의 데이터로 기능을 시험할 수도 있습니다.")
    if uploaded is None:
        st.session_state.pop("selected_documents", None)
        st.session_state.pop("confirmed_signature", None)
        st.info("파일을 선택하면 문서 수, 데이터 미리보기, 분석 열 선택 기능이 표시됩니다.")
        return

    st.session_state["uploaded_filename"] = uploaded.name
    content = uploaded.getvalue()
    fingerprint = hashlib.sha256(content).hexdigest()
    try:
        sheet = None
        if uploaded.name.lower().endswith((".xlsx", ".xls")):
            sheets = excel_sheets(content, uploaded.name)
            sheet = st.selectbox("분석할 엑셀 시트", sheets, key=f"sheet_{fingerprint}")
        source_id = f"{fingerprint}_{sheet}"
        if st.session_state.get("loaded_source") != source_id:
            st.session_state["raw_df"] = read_table(content, uploaded.name, sheet)
            st.session_state["loaded_source"] = source_id
            st.session_state.pop("selected_documents", None)
            st.session_state.pop("confirmed_signature", None)
        df = st.session_state["raw_df"]
    except Exception as exc:
        st.session_state.pop("selected_documents", None)
        st.session_state.pop("confirmed_signature", None)
        st.error(f"파일을 읽을 수 없습니다: {exc}")
        st.info("파일 형식, 첫 행의 열 이름과 파일 손상 여부를 확인하세요.")
        return

    a, b = st.columns(2)
    a.metric("원본 문서 수", f"{len(df):,}편")
    b.metric("데이터 열 수", f"{len(df.columns):,}개")

    st.subheader("데이터 미리보기")
    st.caption(f"전체 {len(df):,}행 중 처음 최대 20행")
    st.dataframe(df.head(20).astype("string").fillna(""), hide_index=True, use_container_width=True)

    with st.container(border=True):
        st.subheader("분석할 열 선택")
        cols = list(df.columns)
        text_cols = st.multiselect(
            "텍스트 열",
            options=cols,
            default=suggest_text_columns(cols),
            key=f"text_{source_id}",
            help="한 행 안의 선택된 제목, 초록, 키워드 등을 하나의 분석 대상 텍스트로 합칩니다.",
        )
        year = st.selectbox(
            "발행연도 또는 날짜 열 (선택)",
            options=[None, *cols],
            index=1+cols.index(suggest_year_column(cols)) if suggest_year_column(cols) in cols else 0,
            format_func=lambda x: "선택 안 함" if x is None else str(x),
            key=f"year_{source_id}",
            help="향후 시계열 분석에 사용할 열입니다. 날짜가 없는 자료는 선택하지 않아도 됩니다.",
        )

        if not text_cols:
            st.session_state.pop("selected_documents", None)
            st.session_state.pop("confirmed_signature", None)
            st.warning("제목, 초록, 키워드, 본문 등 분석할 텍스트 열을 하나 이상 선택해 주세요.")
            return
        documents = select_documents(df, text_cols, year)
        valid_count = len(documents)
        c, d = st.columns(2)
        c.metric("분석 가능한 문서", f"{valid_count:,}편")
        d.metric("선택 열이 모두 비어 있는 문서", f"{len(df)-valid_count:,}편")
        if valid_count < 100:
            st.warning("분석 가능한 문서가 100편 미만입니다. 시험 실행은 가능하지만 최종 과제에는 100편 이상을 준비하세요.")

        signature = (source_id, tuple(text_cols), year, topic)
        if st.session_state.get("confirmed_signature") != signature:
            st.session_state.pop("selected_documents", None)
        if st.button("분석 대상 확정", type="primary", disabled=valid_count == 0, use_container_width=True):
            st.session_state["selected_documents"] = documents
            st.session_state["confirmed_signature"] = signature

    if st.session_state.get("confirmed_signature") == signature and "selected_documents" in st.session_state:
        st.success(f"{valid_count:,}편의 분석 대상이 확정되었습니다.")
        st.subheader("분석 대상 미리보기")
        st.dataframe(documents.head(10).astype("string").fillna(""), hide_index=True, use_container_width=True)
        st.download_button(
            "선택한 분석 대상 CSV 저장",
            data=documents.to_csv(index=False).encode("utf-8-sig"),
            file_name="EduTrend_분석대상.csv",
            mime="text/csv",
            use_container_width=True,
        )
        st.caption("상단의 데이터 전처리 탭에서 다음 단계를 진행하세요.")



st.title("교육 연구 동향 분석")
tabs = st.tabs(PAGES, key="workflow_tab", on_change="rerun")
with tabs[0]:
    render_upload()
    ready_upload = st.session_state.get("selected_documents") is not None
    navigation(0, ready_upload)
with tabs[1]:
    render_preprocessing()
    prep = st.session_state.get("preprocessed_result")
    ready_prep = prep is not None and not prep.empty
    navigation(1, ready_prep)
with tabs[2]:
    render_analysis()
    source = st.session_state.get("preprocessed_signature")
    ready_analysis = ready_prep and source is not None and st.session_state.get("analysis_signature") == source
    navigation(2, ready_analysis)
with tabs[3]:
    ready_advanced = render_advanced()
    navigation(3, ready_advanced)
with tabs[4]:
    render_dashboard()
    navigation(4)

with st.sidebar:
    st.title("EduTrend AI")
    st.caption("교육 연구 동향 분석")
    st.divider()
    finished = [ready_upload, ready_prep, ready_analysis, ready_advanced]
    st.progress(sum(finished)/len(finished), text=f"분석 진행률: {sum(finished)}/{len(finished)}")
    for i, label in enumerate(PAGES):
        if i < 4:
            symbol = "✓" if finished[i] else "○"
        else:
            symbol = "○" if not ready_advanced else "✓"
        st.markdown(f"{symbol} {label}")
    st.divider()
    st.caption("업로드 자료와 분석 결과는 현재 세션에서 처리됩니다. 프로그램 종료 전 결과 파일을 저장하세요.")
