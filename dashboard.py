"""종합 결과 요약 및 전체 분석 파일 내보내기."""
from __future__ import annotations
from io import BytesIO
import pandas as pd
import streamlit as st
from analysis import _safe_sheet
from report import build_report, report_markdown, report_html


def workbook_bytes(basic, cooc, lda, trend, mode, count, settings, cooc_signature=None, lda_signature=None):
    output=BytesIO()
    tables={"키워드 빈도":basic["frequency"],"2-gram":basic["ngram2"],"3-gram":basic["ngram3"],"TF-IDF":basic["tfidf"]}
    if cooc is not None:
        tables["동시출현 행렬"]=cooc["matrix"].rename_axis("키워드").reset_index()
        tables["동시출현 관계"]=cooc["edges"]
    if lda is not None:
        tables.update({"토픽 요약":lda["summary"],"토픽 키워드":lda["terms"],"문서별 토픽":lda["documents"]})
    if trend is not None:
        tables["연도별 문서"]=trend["annual"]
    criteria=[
        ("분석 문서 수",str(count)),("전처리 설정",str(settings)),
        ("N-gram","키워드 목록 순서에 따른 인접 조합" if mode=="keywords" else "전처리 문서·구간 내 인접 토큰"),
        ("TF-IDF","L2 정규화, smooth IDF, 전 문서 평균"),
        ("동시출현","문서별 이진 등장 기준" if cooc is not None else "미실행"),
        ("동시출현 대상 범위",f"문서 빈도 상위 {cooc_signature[1]}개" if cooc is not None and cooc_signature else "미실행"),
        ("LDA","Count 기반 LDA(최대 어휘 3000), random_state=42, max_iter=20" if lda is not None else "미실행"),
        ("LDA 설정",f"토픽 수 {lda_signature[1]}, 최소 등장 문서 수 {lda_signature[2]}" if lda is not None and lda_signature else "미실행"),
        ("연도별 추이","유효 발행연도 자료" if trend is not None else "자료 없음"),
    ]
    with pd.ExcelWriter(output,engine="openpyxl") as writer:
        _safe_sheet(pd.DataFrame(criteria,columns=["항목","기준"])).to_excel(writer,sheet_name="분석 기준",index=False)
        for sheet,df in tables.items():
            _safe_sheet(df).to_excel(writer,sheet_name=sheet,index=False)
        for sheet in writer.sheets.values():
            sheet.freeze_panes="A2"
            sheet.auto_filter.ref=sheet.dimensions
    return output.getvalue()


def render_dashboard():
    st.subheader("종합 결과")
    prep=st.session_state.get("preprocessed_result")
    source=st.session_state.get("preprocessed_signature")
    basic=st.session_state.get("analysis_results")
    if prep is None or prep.empty or basic is None or source is None or st.session_state.get("analysis_signature")!=source:
        st.info("기본 분석부터 완료하면 전체 결과를 확인할 수 있습니다.")
        return
    cooc_signature=st.session_state.get("cooc_signature")
    lda_signature=st.session_state.get("lda_signature")
    cooc=st.session_state.get("cooc_data") if cooc_signature and cooc_signature[0]==source else None
    lda=st.session_state.get("lda_data") if lda_signature and lda_signature[0]==source else None
    trend=st.session_state.get("trend_data") if st.session_state.get("trend_signature")==source else None
    if cooc is None or lda is None:
        st.warning("고급 분석의 일부가 완료되지 않았습니다. 현재 완료된 결과만 보고서에 포함합니다.")
    stats=st.session_state.get("preprocessed_stats",{})
    raw_df=st.session_state.get("raw_df")
    raw_count=len(raw_df) if raw_df is not None else stats.get("input",len(prep))
    report=build_report(
        topic=source[0][3], filename=st.session_state.get("uploaded_filename"),
        raw_count=raw_count, stats=stats, settings=source[1], prep=prep,
        basic=basic, cooc=cooc, lda=lda, trend=trend,
        cooc_signature=cooc_signature, lda_signature=lda_signature,
    )
    with st.container(border=True):
        st.markdown(report_markdown(report))
    st.divider()
    st.markdown("**분석 결과 저장**")
    st.caption("요약 보고서는 브라우저에서 열어 인쇄하거나 PDF로 저장할 수 있습니다. 전체 분석표는 Excel 파일에 포함됩니다.")
    st.download_button(
        "보고서 HTML 저장", report_html(report).encode("utf-8"),
        "EduTrend_분석보고서.html", "text/html", use_container_width=True,
    )
    signature=(source,cooc_signature,lda_signature,st.session_state.get("trend_signature"))
    if st.session_state.get("dashboard_signature")!=signature:
        try:
            st.session_state["dashboard_xlsx"]=workbook_bytes(basic,cooc,lda,trend,source[1].mode,len(prep),source[1],cooc_signature,lda_signature)
            st.session_state["dashboard_signature"]=signature
        except Exception as exc:
            st.error(f"Excel 파일 생성 실패: {exc}")
            return
    st.download_button("종합 분석 결과 Excel 저장",st.session_state["dashboard_xlsx"],"EduTrend_종합분석결과.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",use_container_width=True)
