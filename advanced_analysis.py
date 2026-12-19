"""문서 단위 동시출현, LDA 및 발행연도별 분석."""
from __future__ import annotations
from collections import Counter
from itertools import combinations
import re
import numpy as np
import pandas as pd
from sklearn.decomposition import LatentDirichletAllocation
from sklearn.feature_extraction.text import CountVectorizer


def cooccurrence(tokens_by_doc, top=20):
    """각 문서에서 중복을 세지 않고 상위 키워드의 공동 등장 문서 수를 집계."""
    doc_sets=[set(doc) for doc in tokens_by_doc]
    counts=Counter(word for terms in doc_sets for word in terms)
    words=[word for word,_ in sorted(counts.items(),key=lambda item:(-item[1],item[0]))[:top]]
    selected=set(words)
    pair_counts=Counter()
    for terms in doc_sets:
        for pair in combinations(sorted(terms&selected),2):
            pair_counts[pair]+=1
    matrix=pd.DataFrame(0,index=words,columns=words,dtype=int)
    for word in words:
        matrix.loc[word,word]=counts[word]
    rows=[]
    for (a,b), count in sorted(pair_counts.items(),key=lambda item:(-item[1],item[0])):
        matrix.loc[a,b]=matrix.loc[b,a]=count
        rows.append({"키워드 A":a,"키워드 B":b,"동시출현 문서 수":count,
                     "Jaccard":count/(counts[a]+counts[b]-count)})
    edges=pd.DataFrame(rows,columns=["키워드 A","키워드 B","동시출현 문서 수","Jaccard"])
    nodes=pd.DataFrame({"키워드":words,"등장 문서 수":[counts[w] for w in words]})
    return {"matrix":matrix,"edges":edges,"nodes":nodes}


def _identity(value):
    return value


def lda_topics(records: pd.DataFrame, n_topics=5, min_df=2, top_words=10):
    """Count 기반 LDA. 필터링 이후 토큰이 없는 문서는 모델링에서 제외한다."""
    documents=records["토큰_목록"].tolist()
    if len(documents)<n_topics:
        raise ValueError("토픽 수보다 분석 문서가 적습니다. 토픽 수를 줄여 주세요.")
    vectorizer=CountVectorizer(analyzer=_identity,token_pattern=None,lowercase=False,
                               min_df=min_df,max_features=3000)
    try:
        counts=vectorizer.fit_transform(documents)
    except ValueError as exc:
        raise ValueError("토픽 모델링에 사용할 단어가 부족합니다. 최소 등장 문서 수를 낮춰 주세요.") from exc
    included=counts.getnnz(axis=1)>0
    if counts.shape[1]<n_topics or int(included.sum())<n_topics:
        raise ValueError("남은 단어 또는 문서가 토픽 수보다 적습니다. 토픽 수 또는 최소 등장 문서 수를 줄여 주세요.")
    model=LatentDirichletAllocation(n_components=n_topics,random_state=42,max_iter=20,
                                    learning_method="batch",n_jobs=1)
    probabilities=model.fit_transform(counts[included])
    vocab=vectorizer.get_feature_names_out()
    assignment=np.argmax(probabilities,axis=1)
    labels=[]
    terms=[]
    for i, weights in enumerate(model.components_):
        distribution=weights/weights.sum()
        ranked=sorted(range(len(vocab)),key=lambda j:(-distribution[j],vocab[j]))[:top_words]
        labels.append({"토픽":f"토픽 {i+1}","핵심 키워드":", ".join(vocab[j] for j in ranked),
                       "대표 문서 수":int((assignment==i).sum()),
                       "평균 토픽 비중(%)":float(probabilities[:,i].mean()*100)})
        for rank,j in enumerate(ranked,1):
            terms.append({"토픽":f"토픽 {i+1}","순위":rank,"키워드":vocab[j],"토픽 내 가중치":float(distribution[j])})
    doc_result=pd.DataFrame({"문서_ID":records.loc[included,"문서_ID"].to_numpy(),
                             "대표 토픽":[f"토픽 {i+1}" for i in assignment],
                             "대표 토픽 확률":probabilities.max(axis=1)})
    for i in range(n_topics):
        doc_result[f"토픽 {i+1} 비중"]=probabilities[:,i]
    return {"summary":pd.DataFrame(labels),"terms":pd.DataFrame(terms),"documents":doc_result,
            "included":int(included.sum()),"excluded":int((~included).sum()),"vocab_size":len(vocab)}


def extract_year(value):
    """사용자가 지정한 발행정보에서 명확한 4자리 연도만 추출."""
    if value is None or pd.isna(value):
        return None
    match=re.search(r"(?<!\d)(?:19|20)\d{2}(?!\d)",str(value))
    return int(match.group(0)) if match else None


def year_trend(records: pd.DataFrame):
    if "발행정보" not in records.columns:
        return None
    years=records["발행정보"].map(extract_year)
    valid=years.notna()
    if not valid.any():
        return None
    count=years[valid].astype(int).value_counts().sort_index()
    annual=pd.DataFrame({"발행연도":count.index.astype(str),"문서 수":count.to_numpy()})
    return {"annual":annual,"with_year":int(valid.sum()),"missing":int((~valid).sum())}
