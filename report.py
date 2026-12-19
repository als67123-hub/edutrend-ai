"""계산 결과만 이용하는 자동 보고서 생성기. 외부 API나 생성형 모델을 사용하지 않는다."""
from __future__ import annotations
from html import escape
from itertools import zip_longest
import re
from typing import Any


def _short(value: Any, maximum: int = 100) -> str:
    value = re.sub(r"\s+", " ", str(value)).strip()
    return value[:maximum-1] + "…" if len(value) > maximum else value


def _number(value) -> str:
    return f"{int(value):,}"


def build_report(*, topic, filename, raw_count, stats, settings, prep, basic, cooc=None, lda=None, trend=None, cooc_signature=None, lda_signature=None):
    """화면과 HTML에서 동일하게 사용하는 보고서 내용."""
    mode = settings.mode
    count = len(prep)
    token_count = int(prep["토큰_수"].sum())
    distinct = len(basic["frequency"])
    input_count = int(stats.get("input",count))
    missing = max(0,int(raw_count)-input_count)
    duplicate = int(stats.get("duplicate",0))
    empty_cleaned = int(stats.get("empty_cleaned",0))
    empty_tokens = int(stats.get("empty_tokens",0))
    topic_label = _short(topic or "교육 연구 동향 분석",160)
    source = _short(filename or "사용자 업로드 데이터",160)
    mode_label = "기존 키워드 유지" if mode=="keywords" else "한국어 형태소 분석(Kiwi)"
    flags = []
    if settings.drop_duplicates: flags.append("동일 문서 제거")
    if settings.remove_urls: flags.append("URL·이메일 제거")
    if settings.remove_symbols: flags.append("특수기호 제거")
    if settings.lower_english: flags.append("영문 대소문자 통일")
    if settings.stopwords: flags.append(f"불용어 {len(settings.stopwords)}개")
    flags.append(f"최소 길이 {settings.min_length}자")
    if mode=="morphology":
        pos=[label for enabled,label in ((settings.noun,"명사"),(settings.english,"영문"),
              (settings.verb_adj,"동사·형용사"),(settings.number,"숫자")) if enabled]
        flags.append("추출 품사: " + ", ".join(pos))
        if settings.user_words: flags.append(f"사용자 사전 {len(settings.user_words)}개")

    blocks=[]
    def heading(text): blocks.append(("heading",text))
    def paragraph(text): blocks.append(("paragraph",str(text)))
    def table(headers,rows): blocks.append(("table",(list(headers),[[str(v) for v in row] for row in rows])))

    paragraph(f"연구 주제: {topic_label}")
    paragraph(f"분석 자료: {source}")
    heading("1. 분석 개요")
    paragraph(f"교육 관련 문서의 텍스트를 정제하고 키워드 출현 빈도, 인접 조합, TF-IDF 및 실행된 고급 분석 결과를 정리하였다. 전처리 방식은 {mode_label}이며, 적용 기준은 {', '.join(flags)}이다.")
    table(["항목","결과"],[
        ["원본 문서 수",f"{_number(raw_count)}편"],
        ["분석할 텍스트가 없는 문서",f"{_number(missing)}편"],
        ["전처리 전 분석 대상",f"{_number(input_count)}편"],
        ["전처리 제외",f"{_number(duplicate+empty_cleaned+empty_tokens)}편 (동일 문서 {_number(duplicate)}, 빈 정제 텍스트 {_number(empty_cleaned)}, 미추출 {_number(empty_tokens)})"],
        ["최종 분석 문서",f"{_number(count)}편"],
        ["전체 추출 토큰 / 고유 키워드",f"{_number(token_count)}개 / {_number(distinct)}개"],
    ])
    if count<100:
        paragraph("참고: 최종 분석 문서가 100편 미만이므로 과제에서 요구하는 자료 수를 추가 확보할 필요가 있다.")

    heading("2. 핵심 키워드 분석")
    f=basic["frequency"]
    tf=basic["tfidf"]
    if len(f):
        top=f.iloc[0]
        paragraph(f"가장 많이 등장한 키워드는 '{_short(top['키워드'])}'로, 출현 빈도 {_number(top['빈도'])}회, 등장 문서 {_number(top['등장 문서 수'])}편(전체 문서의 {float(top['문서 비율(%)']):.2f}%)이다.")
    if len(tf):
        top=tf.iloc[0]
        paragraph(f"전체 문서 평균 TF-IDF가 가장 높은 키워드는 '{_short(top['키워드'])}'이며, 평균값은 {float(top['평균 TF-IDF']):.6f}이다. TF-IDF는 문서별 L2 정규화 및 smooth IDF를 적용한 값을, 해당 키워드가 없는 문서의 0을 포함하여 평균하였다.")
    rows=[]
    for rank,(freq,tfidf) in enumerate(zip_longest(f.head(3).to_dict("records"),tf.head(3).to_dict("records")),1):
        rows.append([rank,_short(freq["키워드"]) if freq else "—",_number(freq["빈도"]) if freq else "—",
                     _short(tfidf["키워드"]) if tfidf else "—",f"{float(tfidf['평균 TF-IDF']):.6f}" if tfidf else "—"])
    if rows: table(["순위","빈도 상위 키워드","출현 횟수","TF-IDF 상위 키워드","평균 TF-IDF"],rows)

    heading("3. 인접 키워드 및 관계 분석")
    if mode=="keywords":
        paragraph("2-gram·3-gram은 사전에 추출된 키워드 목록의 나열 순서를 바탕으로 계산하였다. 따라서 원문 문장의 인접 단어 또는 실제 구문으로 해석할 수 없다.")
    else:
        paragraph("2-gram·3-gram은 전처리 후 같은 문서의 같은 문장 구간에서 순차적으로 나타난 토큰의 조합을 집계하였다. 불용어 제거 후의 인접 관계이다.")
    rows=[]
    for n,key in [(2,"ngram2"),(3,"ngram3")]:
        df=basic[key]
        if len(df):
            for rank,row in enumerate(df.head(2).to_dict("records"),1):
                rows.append([f"{n}-gram",rank,_short(row["조합"]),_number(row["빈도"])])
        else:
            rows.append([f"{n}-gram","—","추출된 조합 없음","—"])
    table(["분석","순위","인접 조합","빈도"],rows)
    if cooc is not None:
        paragraph(f"동시출현 분석은 등장 문서 수 상위 {len(cooc['nodes'])}개 키워드를 대상으로 두 키워드가 같은 문서에 함께 존재한 횟수를 집계하였다.")
        edges=cooc["edges"]
        if len(edges):
            table(["키워드 A","키워드 B","함께 등장한 문서","Jaccard 유사도"],
                  [[_short(x["키워드 A"]),_short(x["키워드 B"]),f"{_number(x['동시출현 문서 수'])}편",f"{float(x['Jaccard']):.3f}"] for x in edges.head(3).to_dict("records")])
        else:
            paragraph("대상 키워드에서 공동 등장한 쌍이 확인되지 않았다.")
    else:
        paragraph("동시출현 분석은 아직 실행되지 않았다.")

    heading("4. 주요 잠재 연구 주제")
    if lda is not None:
        summary=lda["summary"]
        paragraph(f"LDA 토픽 모델링은 어휘 필터링 후 {_number(lda['included'])}편을 대상으로 {len(summary)}개의 잠재 토픽을 도출하였다. 필터로 제외된 문서는 {_number(lda['excluded'])}편이다.")
        rows=[]
        for row in summary.to_dict("records"):
            terms=lda["terms"].loc[lda["terms"]["토픽"]==row["토픽"],"키워드"].head(5).tolist()
            rows.append([row["토픽"],", ".join(_short(t,35) for t in terms),f"{_number(row['대표 문서 수'])}편",f"{float(row['평균 토픽 비중(%)']):.2f}%"])
        table(["토픽","핵심 키워드(상위 5개)","대표 문서 수","평균 토픽 비중"],rows)
        paragraph("대표 문서 수는 확률이 가장 큰 토픽에 배정한 결과이며, 토픽명과 의미는 상위 키워드 및 원문을 검토한 뒤 연구자가 해석해야 한다.")
    else:
        paragraph("LDA 토픽 모델링은 아직 실행되지 않았다.")

    heading("5. 연도별 추이")
    if trend is None:
        paragraph("유효한 발행연도를 확인할 수 없어 시계열 추이를 분석하지 않았다.")
    else:
        annual=trend["annual"]
        highest=annual.sort_values(["문서 수","발행연도"],ascending=[False,True]).iloc[0]
        paragraph(f"연도를 확인할 수 있는 자료는 {_number(trend['with_year'])}편이다. 해당 자료의 범위는 {annual.iloc[0]['발행연도']}년부터 {annual.iloc[-1]['발행연도']}년까지이며, {_short(highest['발행연도'])}년에 가장 많이 분포하였다({_number(highest['문서 수'])}편). 연도 미확인 자료 {_number(trend['missing'])}편은 제외하였다.")
        table(["발행연도","문서 수"], [[r["발행연도"],_number(r["문서 수"])] for r in annual.tail(10).to_dict("records")])
        if len(annual)>10: paragraph("표에는 최근 10개 관측 연도를 표시하였다. 전체 결과는 엑셀 파일에서 확인할 수 있다.")

    heading("6. 종합 해석 및 한계")
    if len(f) and len(tf):
        freq_word,tfidf_word=f.iloc[0]["키워드"],tf.iloc[0]["키워드"]
        if freq_word==tfidf_word:
            paragraph(f"본 분석에서는 '{_short(freq_word)}'가 출현 빈도와 전체 문서 평균 TF-IDF의 두 기준에서 모두 최상위로 나타났다. 이는 수집된 자료에서 해당 표현이 핵심적으로 등장한다는 점을 보여준다.")
        else:
            paragraph(f"출현 빈도 기준에서는 '{_short(freq_word)}', 평균 TF-IDF 기준에서는 '{_short(tfidf_word)}'가 가장 높았다. 두 기준을 비교하면 자주 언급되는 표현과 평균 가중치가 높은 표현을 구분해 탐색할 수 있다.")
        if cooc is not None and len(cooc["edges"]):
            edge=cooc["edges"].iloc[0]
            paragraph(f"관찰된 동시출현 상위 쌍은 '{_short(edge['키워드 A'])}'와 '{_short(edge['키워드 B'])}'로 {_number(edge['동시출현 문서 수'])}편의 문서에 함께 등장하였다. 관련 텍스트를 함께 검토할 단서가 된다.")
        if lda is not None and len(lda["summary"]):
            largest=lda["summary"].sort_values("대표 문서 수",ascending=False).iloc[0]
            paragraph(f"대표 문서 수가 가장 많은 잠재 주제는 {largest['토픽']}({_number(largest['대표 문서 수'])}편)이며, 해당 토픽의 키워드를 바탕으로 후속 내용 분석을 진행할 수 있다.")
    else:
        paragraph(f"본 분석은 {_number(count)}편의 유효 자료를 대상으로 이루어졌다.")
    limitations=["수집 자료의 범위와 전처리 설정에 따라 결과가 달라질 수 있다","키워드 빈도나 동시출현으로 정책의 효과, 인과관계 또는 긍정·부정 인식을 단정할 수 없다"]
    if mode=="keywords": limitations.append("키워드 목록의 원문 문맥을 확인할 수 없다")
    if trend is None: limitations.append("연도별 변화는 판단할 수 없다")
    if cooc is None or lda is None: limitations.append("미실행 분석은 보고서에서 제외하였다")
    paragraph("분석의 한계: " + "; ".join(limitations) + ".")
    paragraph("※ 본 보고서는 프로그램에서 계산한 분석 결과에 기반하여 자동 작성되었으며, 연구자의 검토와 해석이 필요하다.")
    return {"title":"교육 연구 동향 분석 보고서","blocks":blocks}


def _md(value):
    # 사용자 데이터에서 Markdown 문법이 활성화되지 않도록 문자를 보호한다.
    return re.sub(r"([\\`*_{\}\[\]()#+!|<>~])",r"\\\1",str(value).replace("\n"," "))


def report_markdown(report):
    parts=[f"## {_md(report['title'])}"]
    for kind,content in report["blocks"]:
        if kind=="heading": parts.append(f"### {_md(content)}")
        elif kind=="paragraph": parts.append(_md(content))
        elif kind=="table":
            headers,rows=content
            parts.append("\n".join(["| "+" | ".join(map(_md,headers))+" |",
                                 "| "+" | ".join("---" for _ in headers)+" |",
                                 *["| "+" | ".join(map(_md,row))+" |" for row in rows]]))
    return "\n\n".join(parts)


def report_html(report):
    """브라우저에서 읽거나 인쇄/PDF로 저장할 수 있는 독립 HTML 파일."""
    fragments=[f"<header><h1>{escape(report['title'])}</h1></header>"]
    for kind,content in report["blocks"]:
        if kind=="heading": fragments.append(f"<h2>{escape(content)}</h2>")
        elif kind=="paragraph": fragments.append(f"<p>{escape(content)}</p>")
        elif kind=="table":
            headers,rows=content
            head="<thead><tr>"+"".join(f"<th>{escape(h)}</th>" for h in headers)+"</tr></thead>"
            body="<tbody>"+"".join("<tr>"+"".join(f"<td>{escape(v)}</td>" for v in row)+"</tr>" for row in rows)+"</tbody>"
            fragments.append("<table>"+head+body+"</table>")
    style="""
:root{color-scheme:light}*{box-sizing:border-box}body{font-family:Arial,'Malgun Gothic','Noto Sans CJK KR',sans-serif;color:#192b43;background:#f2f5fa;font-size:14px;line-height:1.65;margin:0}main{background:#fff;max-width:960px;margin:24px auto;padding:32px 40px;border:1px solid #dce3ed;border-radius:10px}header{border-bottom:3px solid #2459a8;margin-bottom:20px}h1{font-size:28px;margin:0 0 14px}h2{font-size:19px;color:#2459a8;margin:24px 0 10px}p{margin:8px 0}table{width:100%;border-collapse:collapse;margin:12px 0 18px;font-size:13px}th,td{text-align:left;padding:8px 10px;border:1px solid #dce3ed;overflow-wrap:anywhere;vertical-align:top}th{background:#eef3fa;color:#192b43}tr:nth-child(even){background:#f8fafd}@media(max-width:640px){main{padding:18px;margin:0;border-radius:0}h1{font-size:23px}th,td{padding:6px;font-size:12px}}@media print{body{background:#fff}main{border:0;padding:0;margin:0;max-width:none}h2{break-after:avoid}tr{break-inside:avoid}thead{display:table-header-group}}
"""
    return "<!doctype html><html lang='ko'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>"+escape(report["title"])+"</title><style>"+style+"</style></head><body><main>"+"\n".join(fragments)+"</main></body></html>"
