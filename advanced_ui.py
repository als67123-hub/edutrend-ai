"""고급 분석을 한 화면에 통합: 하나의 실행 버튼과 세 가지 결과 영역."""
from __future__ import annotations
import streamlit as st
from advanced_analysis import cooccurrence, lda_topics, year_trend
from visualization import heatmap, network_chart, horizontal_bar, trend_chart


def render_advanced() -> bool:
    st.subheader("고급 분석")
    st.write("키워드 간 관계와 잠재 연구 주제를 한 화면에서 분석합니다.")
    result = st.session_state.get("preprocessed_result")
    source = st.session_state.get("preprocessed_signature")
    if result is None or result.empty or source is None or st.session_state.get("analysis_signature") != source:
        for key in ("cooc_data", "cooc_signature", "lda_data", "lda_signature", "trend_data", "trend_signature"):
            st.session_state.pop(key, None)
        st.info("먼저 텍스트 분석 · 시각화 탭에서 기본 분석을 완료해 주세요.")
        return False

    with st.container(border=True):
        st.markdown("**고급 분석 설정**")
        left, right = st.columns(2)
        with left:
            st.markdown("키워드 관계 분석")
            nodes = st.select_slider("표시할 상위 키워드 수", options=[10, 15, 20, 25, 30, 40], value=20, key="network_nodes")
        with right:
            st.markdown("LDA 토픽 모델링")
            top_count = st.slider("토픽 수", 2, 8, 5, key="lda_topics")
            min_df = st.slider("최소 등장 문서 수", 1, 5, 2, key="lda_min_df")
        cooc_signature = (source, nodes)
        lda_signature = (source, top_count, min_df)
        if st.session_state.get("cooc_signature") != cooc_signature:
            st.session_state.pop("cooc_data", None)
            st.session_state.pop("cooc_signature", None)
        if st.session_state.get("lda_signature") != lda_signature:
            st.session_state.pop("lda_data", None)
            st.session_state.pop("lda_signature", None)
        # 변경된 설정에 해당하는 분석만 다시 계산하며 완료된 결과는 보존한다.
        ready = (
            st.session_state.get("cooc_signature") == cooc_signature
            and st.session_state.get("lda_signature") == lda_signature
        )
        if st.button("고급 분석 실행", type="primary", disabled=ready, use_container_width=True):
            if st.session_state.get("cooc_signature") != cooc_signature:
                try:
                    with st.spinner("동시출현 관계를 계산하고 있습니다."):
                        st.session_state["cooc_data"] = cooccurrence(result["토큰_목록"].tolist(), nodes)
                        st.session_state["cooc_signature"] = cooc_signature
                except Exception as exc:
                    st.error(f"키워드 관계 분석 오류: {exc}")
            if st.session_state.get("lda_signature") != lda_signature:
                try:
                    with st.spinner("LDA 토픽 모델링 중입니다. 문서 수에 따라 시간이 걸릴 수 있습니다."):
                        st.session_state["lda_data"] = lda_topics(result, top_count, min_df)
                        st.session_state["lda_signature"] = lda_signature
                except Exception as exc:
                    st.error(f"토픽 모델링 오류: {exc}")
        ready = (
            st.session_state.get("cooc_signature") == cooc_signature
            and st.session_state.get("lda_signature") == lda_signature
        )
        if ready:
            st.success("키워드 관계 분석 및 토픽 모델링이 완료되었습니다.")
        else:
            st.caption("설정을 확인한 뒤 고급 분석 실행 버튼을 누르세요.")

    if st.session_state.get("trend_signature") != source:
        st.session_state["trend_data"] = year_trend(result)
        st.session_state["trend_signature"] = source
    trend = st.session_state["trend_data"]

    relation = st.session_state.get("cooc_data")
    if relation is not None:
        st.divider()
        st.subheader("키워드 관계 분석")
        st.caption("같은 문서에 두 단어가 함께 등장한 문서 수를 계산합니다. 인접 여부나 인과관계를 의미하지 않습니다.")
        st.markdown("**동시출현 히트맵**")
        st.caption("대각선은 각 단어의 등장 문서 수이고, 나머지 칸은 두 단어가 함께 등장한 문서 수입니다.")
        st.plotly_chart(heatmap(relation["matrix"]), use_container_width=True,
                        config={"displaylogo": False, "toImageButtonOptions": {"filename": "EduTrend_동시출현", "format": "png"}})
        st.markdown("**키워드 네트워크**")
        threshold = st.number_input("연결할 최소 동시출현 문서 수", min_value=1, max_value=max(1, len(result)),
                                    value=min(5, len(result)), step=1, key="network_threshold")
        filtered = relation["edges"].loc[relation["edges"]["동시출현 문서 수"] >= threshold]
        st.caption(f"조건에 맞는 연결 {len(filtered):,}개. 그래프에는 가장 강한 연결 최대 100개를 표시합니다. 원 크기는 등장 문서 수에 비례합니다.")
        if filtered.empty:
            st.info("해당 조건의 연결이 없습니다. 최소 동시출현 문서 수를 낮춰 보세요.")
        try:
            st.plotly_chart(network_chart(relation["nodes"], filtered), use_container_width=True,
                            config={"displaylogo": False, "toImageButtonOptions": {"filename": "EduTrend_네트워크", "format": "png"}})
        except ImportError:
            st.warning("네트워크 시각화에 필요한 NetworkX를 설치하세요: python -m pip install networkx")
        st.dataframe(filtered.head(100), hide_index=True, use_container_width=True,
                     column_config={"Jaccard": st.column_config.NumberColumn("Jaccard 유사도", format="%.4f")})
        st.download_button("동시출현 전체 연결 CSV 저장", relation["edges"].to_csv(index=False).encode("utf-8-sig"),
                           "EduTrend_동시출현.csv", "text/csv", use_container_width=True)

    lda = st.session_state.get("lda_data")
    if lda is not None:
        st.divider()
        st.subheader("LDA 토픽 모델링")
        st.caption("문서의 단어 빈도로 잠재 주제를 추정합니다. 토픽 이름과 의미는 상위 키워드를 보고 연구자가 해석해야 합니다.")
        a, b, c = st.columns(3)
        a.metric("모델링 문서", f"{lda['included']:,}편")
        b.metric("모델링 어휘", f"{lda['vocab_size']:,}개")
        c.metric("어휘 필터로 제외", f"{lda['excluded']:,}편")
        st.dataframe(lda["summary"], hide_index=True, use_container_width=True,
                     column_config={"평균 토픽 비중(%)": st.column_config.NumberColumn("평균 토픽 비중(%)", format="%.2f")})
        distribution = lda["summary"].sort_values("대표 문서 수", ascending=False)
        st.plotly_chart(horizontal_bar(distribution, "토픽", "대표 문서 수", len(distribution)), use_container_width=True)
        topic = st.selectbox("상세 토픽", lda["summary"]["토픽"].tolist(), key="lda_selected")
        selected = lda["terms"].loc[lda["terms"]["토픽"] == topic]
        st.plotly_chart(horizontal_bar(selected, "키워드", "토픽 내 가중치", 10), use_container_width=True)
        st.caption("대표 문서 수는 확률이 가장 큰 한 토픽에 문서를 배정한 값이며, 평균 토픽 비중은 모든 문서의 토픽 확률 평균입니다.")
        a, b = st.columns(2)
        with a:
            st.download_button("토픽별 키워드 CSV 저장", lda["terms"].to_csv(index=False).encode("utf-8-sig"),
                               "EduTrend_토픽키워드.csv", "text/csv", use_container_width=True)
        with b:
            st.download_button("문서별 토픽 CSV 저장", lda["documents"].to_csv(index=False).encode("utf-8-sig"),
                               "EduTrend_문서별토픽.csv", "text/csv", use_container_width=True)

    st.divider()
    if trend is None:
        st.caption("연도별 추이: 유효한 발행연도 정보가 없어 시계열 그래프를 표시하지 않습니다.")
    else:
        st.subheader("연도별 추이")
        st.caption(f"발행연도를 확인한 문서 {trend['with_year']:,}편 · 연도 확인 불가 {trend['missing']:,}편")
        st.plotly_chart(trend_chart(trend["annual"]), use_container_width=True)
        st.dataframe(trend["annual"], hide_index=True, use_container_width=True)
        st.download_button("연도별 문서 수 CSV 저장", trend["annual"].to_csv(index=False).encode("utf-8-sig"),
                           "EduTrend_연도별추이.csv", "text/csv", use_container_width=True)

    return ready
