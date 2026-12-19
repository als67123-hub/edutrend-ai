"""모든 탭을 렌더링하여 사용자 입력값을 유지하고 탭 상태만 제어한다."""
import streamlit as st

PAGES = ["데이터 준비", "데이터 전처리", "텍스트 분석 · 시각화", "고급 분석", "종합 결과"]


def go_to(index):
    st.session_state["workflow_tab"] = PAGES[index]


def navigation(index, ready=True):
    st.divider()
    if index < len(PAGES)-1:
        if index > 0:
            back,next_col=st.columns([1,2])
            with back:
                st.button("← 이전 단계", key=f"back_{index}", on_click=go_to, args=(index-1,), use_container_width=True)
        else:
            next_col=st.container()
        with next_col:
            st.button(f"다음 단계: {PAGES[index+1]} →", type="primary", key=f"next_{index}",
                      on_click=go_to, args=(index+1,), disabled=not ready, use_container_width=True)
        if not ready:
            st.caption("현재 단계의 작업을 완료하면 다음 단계로 이동할 수 있습니다.")
    else:
        st.button("← 이전 단계: 고급 분석", key="back_final", on_click=go_to, args=(index-1,), use_container_width=True)
