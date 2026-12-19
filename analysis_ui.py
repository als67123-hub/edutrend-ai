"""Streamlit 텍스트 분석 및 시각화 화면."""
from __future__ import annotations
import streamlit as st
from analysis import run_analyses, export_xlsx
from visualization import horizontal_bar, wordcloud_png


def render_analysis():
    st.subheader("텍스트 분석 및 시각화")
    st.write("전처리된 문서의 핵심 키워드, 인접 토큰 조합 및 문서별 중요도를 분석합니다.")

    result=st.session_state.get("preprocessed_result")
    source=st.session_state.get("preprocessed_signature")
    if result is None or source is None or result.empty:
        st.session_state.pop("analysis_results",None)
        st.session_state.pop("analysis_signature",None)
        st.info("데이터 전처리 탭에서 전처리를 완료하고 유효 문서를 확보해 주세요.")
        return
    mode=source[1].mode
    if st.session_state.get("analysis_signature")!=source:
        st.session_state.pop("analysis_results",None)
        st.session_state.pop("analysis_signature",None)
    if mode=="keywords":
        st.info("이 자료는 기존 키워드 목록입니다. 2-gram과 3-gram은 목록 내 나열 순서에 따른 인접 키워드 조합이며 원문 문장의 연속 단어를 의미하지 않습니다.")
    a,b,c=st.columns(3)
    a.metric("분석 문서",f"{len(result):,}편")
    b.metric("전체 토큰",f"{result['토큰_수'].sum():,}개")
    c.metric("고유 키워드",f"{len({word for doc in result['토큰_목록'] for word in doc}):,}개")

    if st.button("텍스트 분석 실행",type="primary",use_container_width=True):
        st.session_state.pop("analysis_results",None)
        st.session_state.pop("analysis_signature",None)
        try:
            with st.spinner("빈도, 2-gram, 3-gram, TF-IDF를 계산하고 있습니다."):
                st.session_state["analysis_results"]=run_analyses(result,mode)
            st.session_state["analysis_signature"]=source
        except Exception as exc:
            st.error(f"텍스트 분석 오류: {exc}")
            return

    results=st.session_state.get("analysis_results")
    if results is None:
        st.caption("분석 실행 버튼을 눌러 결과를 생성하세요.")
        return
    st.success("분석이 완료되었습니다. 분석 종류를 선택하면 그래프와 상세 결과를 확인할 수 있습니다.")
    st.divider()
    options=["키워드 빈도","2-gram","3-gram","TF-IDF","워드클라우드"]
    view=st.radio("분석 결과", options=options, horizontal=True, key="analysis_view")
    if view=="워드클라우드":
        st.subheader("키워드 워드클라우드")
        st.caption("키워드의 출현 빈도가 높을수록 크게 표시됩니다.")
        word_count=st.slider("표시할 최대 키워드 수", min_value=20,max_value=200,value=100,step=20,key="wc_count")
        frequencies=dict(zip(results["frequency"]["키워드"],results["frequency"]["빈도"]))
        wc_signature=(source,word_count)
        try:
            if st.session_state.get("wordcloud_signature")!=wc_signature:
                st.session_state["wordcloud_png"]=wordcloud_png(frequencies,word_count)
                st.session_state["wordcloud_signature"]=wc_signature
            png=st.session_state["wordcloud_png"]
            st.image(png,use_container_width=True)
            st.download_button("워드클라우드 PNG 저장",data=png,file_name="EduTrend_워드클라우드.png",mime="image/png",use_container_width=True)
        except (ImportError,FileNotFoundError,ValueError) as exc:
            st.warning(f"워드클라우드 생성 준비를 확인하세요: {exc}")
        except Exception as exc:
            st.error(f"워드클라우드 생성 오류: {exc}")
    else:
        mapping={
            "키워드 빈도":("frequency","키워드","빈도","전체 문서에서 키워드가 등장한 횟수와 등장 문서 수를 계산합니다."),
            "2-gram":("ngram2","조합","빈도","인접한 두 토큰의 순서 있는 조합을 집계합니다."),
            "3-gram":("ngram3","조합","빈도","인접한 세 토큰의 순서 있는 조합을 집계합니다."),
            "TF-IDF":("tfidf","키워드","평균 TF-IDF","문서별 L2 정규화 TF-IDF를 계산한 뒤 전체 문서(미등장 문서는 0 포함)의 평균으로 비교합니다."),
        }
        key,label,value,desc=mapping[view]
        st.subheader(view)
        st.caption(desc)
        df=results[key]
        if df.empty:
            st.info("현재 설정에서 분석할 조합이 없습니다. 전처리 결과와 최소 키워드 길이를 확인하세요.")
        else:
            top=st.select_slider("그래프에 표시할 상위 항목", options=[10,20,30,50], value=20, key=f"top_{key}")
            st.plotly_chart(horizontal_bar(df,label,value,top),use_container_width=True,config={"displaylogo":False,"toImageButtonOptions":{"format":"png","filename":f"EduTrend_{key}"}})
            st.markdown("**상세 결과**")
            st.dataframe(df.head(top),hide_index=True,use_container_width=True,
                         column_config={"평균 TF-IDF":st.column_config.NumberColumn("평균 TF-IDF",format="%.6f")} if key=="tfidf" else None)
            st.caption(f"전체 결과 {len(df):,}개 중 상위 {min(top,len(df))}개를 표시합니다.")
            st.download_button(f"{view} 전체 CSV 저장", data=df.to_csv(index=False).encode("utf-8-sig"),
                               file_name=f"EduTrend_{key}.csv", mime="text/csv",use_container_width=True)
    st.divider()
    st.subheader("전체 분석 결과 저장")
    st.caption("빈도 분석, 2-gram, 3-gram, TF-IDF와 분석 기준을 하나의 엑셀 파일로 저장합니다.")
    if st.session_state.get("analysis_excel_signature")!=source:
        try:
            st.session_state["analysis_excel"]=export_xlsx(results,mode,len(result))
            st.session_state["analysis_excel_signature"]=source
        except Exception as exc:
            st.error(f"엑셀 결과 생성 오류: {exc}")
            return
    st.download_button("분석 결과 Excel 저장",data=st.session_state["analysis_excel"],
                       file_name="EduTrend_텍스트분석결과.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",use_container_width=True)
