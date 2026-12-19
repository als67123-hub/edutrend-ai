"""전처리 문서 기반 빈도, N-gram, TF-IDF 분석 및 결과 내보내기."""
from __future__ import annotations
from collections import Counter
from io import BytesIO
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer


def _sort(counter: Counter) -> list:
    return sorted(counter.items(), key=lambda pair: (-pair[1], pair[0]))


def frequency_analysis(tokens_by_doc: list[list[str]]) -> pd.DataFrame:
    occurrences: Counter = Counter()
    document_frequency: Counter = Counter()
    for tokens in tokens_by_doc:
        occurrences.update(tokens)
        document_frequency.update(set(tokens))
    total_tokens = sum(occurrences.values())
    total_docs = len(tokens_by_doc)
    rows = [
        {"키워드": word, "빈도": count, "등장 문서 수": document_frequency[word],
         "문서 비율(%)": round(document_frequency[word] / max(1, total_docs) * 100, 2),
         "전체 토큰 비율(%)": round(count / max(1, total_tokens) * 100, 2)}
        for word, count in _sort(occurrences)
    ]
    return pd.DataFrame(rows, columns=["키워드","빈도","등장 문서 수","문서 비율(%)","전체 토큰 비율(%)"])


def ngram_analysis(groups_by_doc: list[list[list[str]]], n: int) -> pd.DataFrame:
    """동일 문서 및 동일 토큰 구간 내의 순서 기반 n개 인접 토큰."""
    if n < 2:
        raise ValueError("N은 2 이상이어야 합니다.")
    counts: Counter = Counter()
    docs: Counter = Counter()
    for groups in groups_by_doc:
        doc_ngrams: list[tuple[str, ...]] = []
        for tokens in groups:
            doc_ngrams.extend(tuple(tokens[i:i+n]) for i in range(len(tokens)-n+1))
        counts.update(doc_ngrams)
        docs.update(set(doc_ngrams))
    rows = [{"조합": " · ".join(terms), **{f"키워드 {i}": term for i, term in enumerate(terms, 1)},
             "빈도": count, "등장 문서 수": docs[terms]} for terms, count in _sort(counts)]
    columns = ["조합", *[f"키워드 {i}" for i in range(1,n+1)], "빈도", "등장 문서 수"]
    return pd.DataFrame(rows, columns=columns)


def _identity(tokens):
    """전처리한 한국어·영어 및 다단어 키워드의 경계를 재토큰화하지 않는다."""
    return tokens


def tfidf_analysis(tokens_by_doc: list[list[str]]) -> pd.DataFrame:
    columns = ["키워드", "평균 TF-IDF", "등장 문서 수"]
    if not tokens_by_doc or not any(tokens_by_doc):
        return pd.DataFrame(columns=columns)
    vectorizer = TfidfVectorizer(analyzer=_identity, lowercase=False, token_pattern=None,
                                 smooth_idf=True, norm="l2", sublinear_tf=False)
    matrix = vectorizer.fit_transform(tokens_by_doc)
    means = np.asarray(matrix.mean(axis=0)).ravel()
    doc_counts = np.asarray((matrix != 0).sum(axis=0)).ravel()
    df = pd.DataFrame({"키워드": vectorizer.get_feature_names_out(),
                       "평균 TF-IDF": means, "등장 문서 수": doc_counts})
    return df.sort_values(["평균 TF-IDF","키워드"], ascending=[False,True]).reset_index(drop=True)


def run_analyses(result: pd.DataFrame, mode: str) -> dict[str, pd.DataFrame]:
    if mode not in {"morphology", "keywords"}:
        raise ValueError("지원하지 않는 분석 모드입니다.")
    tokens = result["토큰_목록"].tolist()
    # 이미 선별된 키워드에서는 배열의 순서만 사용한다.
    # 형태소 분석 문서는 전처리에서 보존한 구간 내에서만 인접 토큰을 추출한다.
    groups = [[doc] for doc in tokens] if mode == "keywords" else result["토큰_구간"].tolist()
    return {"frequency": frequency_analysis(tokens),
            "ngram2": ngram_analysis(groups, 2),
            "ngram3": ngram_analysis(groups, 3),
            "tfidf": tfidf_analysis(tokens)}


def _safe_sheet(df: pd.DataFrame) -> pd.DataFrame:
    # 외부 자료에서 유래한 문자열을 Excel 수식으로 실행하지 않도록 보호한다.
    return df.apply(lambda col: col.map(lambda v: "'" + v if isinstance(v,str) and v.startswith(("=","+","-","@")) else v))


def export_xlsx(results: dict[str, pd.DataFrame], mode: str, document_count: int) -> bytes:
    file = BytesIO()
    notes = pd.DataFrame({"항목": ["문서 수", "텍스트 처리 방식", "빈도", "N-gram",
                    "TF-IDF"],
        "내용":[str(document_count), "기존 키워드 유지" if mode=="keywords" else "형태소 분석",
                 "전체 출현 횟수 및 등장 문서 수",
                 "키워드 배열의 인접 순서(문장 기반 아님)" if mode=="keywords" else "전처리된 동일 문서·구간의 인접 토큰",
                 "L2 정규화, smooth IDF, 전체 문서 평균(미등장 문서는 0)"]})
    with pd.ExcelWriter(file, engine="openpyxl") as writer:
        notes.to_excel(writer, sheet_name="분석 기준", index=False)
        for key, sheet in [("frequency","키워드 빈도"),("ngram2","2-gram"),("ngram3","3-gram"),("tfidf","TF-IDF")]:
            _safe_sheet(results[key]).to_excel(writer, sheet_name=sheet, index=False)
        for sheet in writer.sheets.values():
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            for col in sheet.columns:
                from openpyxl.utils import get_column_letter
                maxlen=max(len(str(cell.value or "")) for cell in col)
                sheet.column_dimensions[get_column_letter(col[0].column)].width=min(55,max(12,maxlen+3))
    return file.getvalue()
