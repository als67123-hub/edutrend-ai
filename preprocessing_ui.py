"""Streamlit 데이터 전처리 화면."""
from __future__ import annotations
import json
import streamlit as st
from preprocessing import DEFAULT_STOPWORDS, Settings, parse_words, preprocess


def render_preprocessing():
    st.subheader("데이터 전처리")
    st.write("데이터 크리닝과 자연어 처리에 사용할 기준을 선택하고 결과를 확인하세요.")

    documents = st.session_state.get("selected_documents")
    source_signature = st.session_state.get("confirmed_signature")
    if documents is None or source_signature is None:
        st.session_state.pop("preprocessed_result", None)
        st.session_state.pop("preprocessed_stats", None)
        st.session_state.pop("preprocessed_signature", None)
        st.info("먼저 데이터 준비 탭에서 파일을 업로드하고 분석 대상을 확정해 주세요.")
        return

    with st.container(border=True):
        st.markdown(f"**전처리 대상: {len(documents):,}편**")
        mode_label = st.radio(
            "텍스트 처리 방식",
            ["형태소 분석 (제목·초록·본문)", "기존 키워드 유지 (쉼표 구분 키워드 열)"],
            help="형태소 분석은 문장을 단어 단위로 추출합니다. 기존 키워드 유지는 쉼표·세미콜론·줄바꿈으로 구분된 학술 키워드 표현을 보존합니다.",
            key="prep_mode"
        )
        mode = "morphology" if mode_label.startswith("형태소") else "keywords"
        if mode == "keywords":
            st.info("키워드 유지 방식은 데이터 준비에서 키워드 열만 선택한 경우에 사용하세요. 제목과 초록은 형태소 분석을 권장합니다.")
        st.markdown("**데이터 크리닝**")
        left, right = st.columns(2)
        with left:
            duplicates = st.checkbox("동일 문서 제거", value=True, help="정제한 텍스트가 완전히 동일한 경우 앞 문서만 유지합니다.", key="prep_duplicates")
            urls = st.checkbox("URL·이메일 제거", value=True, key="prep_urls")
        with right:
            symbols = st.checkbox("특수문자 및 기호 제거", value=True, key="prep_symbols")
            lower = st.checkbox("영문 대소문자 통일", value=True, key="prep_lower")
        st.caption("유니코드와 불필요한 공백 정리는 기본으로 적용됩니다.")

        st.markdown("**자연어 처리**")
        noun, english, verb_adj, number = True, True, False, False
        custom = ""
        if mode == "morphology":
            options = st.multiselect("추출할 품사", ["명사", "영문", "동사·형용사", "숫자"], default=["명사", "영문"], key="prep_pos")
            noun, english, verb_adj, number = [label in options for label in ["명사", "영문", "동사·형용사", "숫자"]]
            custom = st.text_area("사용자 사전 (선택)", placeholder="예: AI융합교육, 고교학점제, 교육공학", help="전문 용어를 쉼표 또는 줄바꿈으로 입력하면 Kiwi 명사 사전에 등록합니다.", key="prep_custom")
        min_len = st.slider("최소 키워드 길이", min_value=1, max_value=5, value=2, help="공백을 제외한 문자 수 기준입니다. 한 글자 키워드를 포함하려면 1로 설정하세요.", key="prep_min")
        stop = st.text_area("불용어 목록", value=DEFAULT_STOPWORDS, height=120,
                           help="분석에서 제외할 단어를 쉼표나 줄바꿈으로 편집하세요. 키워드와 정확히 일치하는 경우에만 제외합니다.",
                           key="prep_stop")
        st.caption("단어의 분석 중요도는 연구 목적에 따라 다르므로 불용어 목록을 직접 확인하고 수정하세요.")

    settings = Settings(mode=mode, drop_duplicates=duplicates, remove_urls=urls,
                        remove_symbols=symbols, lower_english=lower, noun=noun, english=english,
                        verb_adj=verb_adj, number=number, min_length=min_len,
                        stopwords=parse_words(stop), user_words=parse_words(custom))
    signature = (source_signature, settings)
    if st.session_state.get("preprocessed_signature") != signature:
        for name in ("preprocessed_result", "preprocessed_stats", "preprocessed_signature"):
            st.session_state.pop(name, None)
    valid = mode == "keywords" or any((noun, english, verb_adj, number))
    if not valid:
        st.warning("추출할 품사를 하나 이상 선택해 주세요.")

    if st.button("데이터 전처리 실행", type="primary", use_container_width=True, disabled=not valid):
        for name in ("preprocessed_result", "preprocessed_stats", "preprocessed_signature"):
            st.session_state.pop(name, None)
        bar = st.progress(0, text="자연어 처리 초기화 중…")
        def progress(done, total):
            bar.progress(done / max(total, 1), text=f"문서 전처리 중: {done:,} / {total:,}편")
        try:
            with st.spinner("텍스트 데이터 전처리 중"):
                result, stats = preprocess(documents, settings, progress=progress)
            st.session_state["preprocessed_result"] = result
            st.session_state["preprocessed_stats"] = stats
            st.session_state["preprocessed_signature"] = signature
            bar.progress(1.0, text="전처리 완료")
        except ImportError:
            bar.empty()
            st.error("형태소 분석 라이브러리가 설치되지 않았습니다. VS Code 터미널에서 python -m pip install kiwipiepy 를 실행하세요.")
        except Exception as exc:
            bar.empty()
            st.error(f"전처리 중 오류가 발생했습니다: {exc}")
            st.info("사용자 사전에 등록한 용어와 텍스트 형식을 확인한 뒤 다시 실행해 보세요.")

    if st.session_state.get("preprocessed_signature") != signature:
        st.caption("설정이 변경되면 전처리 실행 버튼을 눌러 결과를 다시 계산하세요.")
        return
    result = st.session_state["preprocessed_result"]
    stats = st.session_state["preprocessed_stats"]
    st.subheader("전처리 결과")
    if len(result) == 0:
        st.warning("추출된 키워드가 없습니다. 품사, 최소 길이, 불용어 설정을 조정해 보세요.")
    else:
        st.success(f"전처리가 완료되었습니다. {stats['output']:,}개 문서를 분석에 사용할 수 있습니다.")
        if stats["output"] < 100:
            st.warning("전처리 후 유효 문서가 100편 미만입니다. 최종 과제에 필요한 데이터가 충분한지 확인하세요.")

    a, b, c, d = st.columns(4)
    a.metric("전처리 전 문서", f"{stats['input']:,}편")
    b.metric("전처리 후 문서", f"{stats['output']:,}편", delta=str(stats["output"] - stats["input"]), delta_color="off")
    c.metric("전체 추출 토큰", f"{stats['token_count']:,}개")
    d.metric("고유 키워드", f"{stats['unique_tokens']:,}개")
    st.caption(f"제외 문서: 정제 후 빈 문서 {stats['empty_cleaned']}편 · 중복 문서 {stats['duplicate']}편 · 토큰 미추출 {stats['empty_tokens']}편")

    if not result.empty:
        st.markdown("**전처리 전후 비교**")
        # 비교용 화면에는 분석에 필요한 일부 데이터만 표시한다.
        sample = result.head(20).copy()
        sample["추출 키워드"] = sample["토큰_목록"].map(lambda tokens: ", ".join(tokens))
        st.dataframe(sample[["문서_ID", "원본_텍스트", "정제_텍스트", "추출 키워드", "토큰_수"]], hide_index=True, use_container_width=True)
        st.caption("처음 최대 20개의 유효 문서를 표시합니다. 전체 결과는 아래에서 저장할 수 있습니다.")

    download = result.copy()
    for col in ("토큰_목록", "토큰_구간"):
        download[col] = download[col].map(lambda value: json.dumps(value, ensure_ascii=False))
    st.download_button("전체 전처리 결과 CSV 저장", download.to_csv(index=False).encode("utf-8-sig"),
                       "EduTrend_전처리결과.csv", "text/csv", use_container_width=True,
                       disabled=result.empty)
    st.caption("상단의 텍스트 분석 · 시각화 탭에서 분석을 실행하세요.")
