"""분석 시각화: 인터랙티브 막대그래프와 한글 워드클라우드."""
from __future__ import annotations
from io import BytesIO
from pathlib import Path
import os
import pandas as pd

def horizontal_bar(df: pd.DataFrame, label: str, value: str, top: int):
    import plotly.express as px
    shown=df.head(top).copy()
    fig=px.bar(shown, x=value, y=label, orientation="h",
               hover_data={col:True for col in shown.columns if col not in (label,value)},
               color_discrete_sequence=["#2459A8"], template="plotly_white")
    fig.update_yaxes(autorange="reversed", title=None, automargin=True)
    fig.update_xaxes(title=value, gridcolor="#E3E9F0")
    if "TF-IDF" in value:
        fig.update_xaxes(tickformat=".4f")
    fig.update_layout(showlegend=False, height=max(350,len(shown)*25+100),
                      margin=dict(l=15,r=22,t=12,b=16), font=dict(color="#192B43",size=13))
    return fig


def korean_font() -> str | None:
    candidates = [
        Path(os.environ.get("WINDIR",r"C:\Windows"))/"Fonts"/"malgun.ttf",
        Path(os.environ.get("WINDIR",r"C:\Windows"))/"Fonts"/"malgunbd.ttf",
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/nanum/NanumGothic.ttf"),
        Path("/System/Library/Fonts/AppleSDGothicNeo.ttc"),
    ]
    return next((str(path) for path in candidates if path.is_file()),None)


def wordcloud_png(frequencies: dict[str, int], top: int=100) -> bytes:
    from wordcloud import WordCloud
    font = korean_font()
    if font is None:
        raise FileNotFoundError("한글 글꼴을 찾을 수 없습니다. 맑은 고딕 또는 Noto Sans CJK를 설치하고 다시 실행하세요.")
    words=dict(sorted(frequencies.items(),key=lambda pair:(-pair[1],pair[0]))[:top])
    if not words:
        raise ValueError("워드클라우드에 표시할 키워드가 없습니다.")
    cloud=WordCloud(font_path=font, width=1200, height=620, background_color="white",
                    colormap="Blues", prefer_horizontal=0.9, max_words=top,
                    random_state=42, collocations=False)
    cloud.generate_from_frequencies(words)
    buf=BytesIO()
    cloud.to_image().save(buf, format="PNG")
    return buf.getvalue()


def heatmap(matrix: pd.DataFrame):
    import plotly.graph_objects as go
    fig=go.Figure(go.Heatmap(z=matrix.to_numpy(), x=list(matrix.columns), y=list(matrix.index),
                              colorscale="Blues", colorbar=dict(title="문서 수"),
                              hovertemplate="%{y} / %{x}<br>문서 수: %{z}<extra></extra>"))
    fig.update_layout(template="plotly_white",height=max(430,min(900,len(matrix)*24+180)),
                      margin=dict(l=20,r=20,t=15,b=20),font=dict(size=12,color="#192B43"))
    fig.update_yaxes(autorange="reversed",automargin=True)
    fig.update_xaxes(tickangle=-45,automargin=True)
    return fig


def network_chart(nodes: pd.DataFrame, edges: pd.DataFrame, max_edges: int=100):
    import networkx as nx
    import plotly.graph_objects as go
    G=nx.Graph()
    for word,count in nodes[["키워드","등장 문서 수"]].itertuples(index=False,name=None):
        G.add_node(word,count=int(count))
    for a,b,count,_ in edges.head(max_edges).itertuples(index=False,name=None):
        G.add_edge(a,b,weight=int(count))
    positions=nx.spring_layout(G,seed=42,weight="weight",k=1.1/max(1,len(G))**0.5)
    fig=go.Figure()
    max_weight=max((d["weight"] for _,_,d in G.edges(data=True)),default=1)
    midx,midy,midtext=[],[],[]
    for a,b,d in G.edges(data=True):
        x1,y1=positions[a];x2,y2=positions[b]; w=d["weight"]
        fig.add_trace(go.Scatter(x=[x1,x2],y=[y1,y2],mode="lines",hoverinfo="skip",
                                 line=dict(width=0.8+3*w/max_weight,color="rgba(95,132,175,0.45)"),
                                 showlegend=False))
        midx.append((x1+x2)/2);midy.append((y1+y2)/2);midtext.append(f"{a} · {b}<br>동시출현: {w}편")
    if midx:
        fig.add_trace(go.Scatter(x=midx,y=midy,mode="markers",marker=dict(size=9,color="rgba(90,130,170,0.07)"),
                                 text=midtext,hovertemplate="%{text}<extra></extra>",showlegend=False))
    words=list(G)
    max_count=max((G.nodes[w]["count"] for w in words),default=1)
    sizes=[15+22*(G.nodes[w]["count"]/max_count)**0.5 for w in words]
    fig.add_trace(go.Scatter(x=[positions[w][0] for w in words],y=[positions[w][1] for w in words],mode="markers+text",
                             text=words,textposition="top center",textfont=dict(size=12,color="#192B43"),
                             marker=dict(size=sizes,color=[G.nodes[w]["count"] for w in words],colorscale="Blues",
                                         line=dict(width=1.2,color="#2459A8"),showscale=True,colorbar=dict(title="등장 문서 수")),
                             customdata=[G.nodes[w]["count"] for w in words],
                             hovertemplate="%{text}<br>등장 문서 수: %{customdata}<extra></extra>",showlegend=False))
    fig.update_layout(template="plotly_white",height=650,margin=dict(l=20,r=30,t=20,b=20),
                      xaxis=dict(visible=False),yaxis=dict(visible=False,scaleanchor="x"),
                      plot_bgcolor="white")
    return fig


def trend_chart(annual: pd.DataFrame):
    import plotly.express as px
    fig=px.line(annual,x="발행연도",y="문서 수",markers=True,template="plotly_white",
                color_discrete_sequence=["#2459A8"])
    fig.update_xaxes(type="category")
    fig.update_yaxes(rangemode="tozero")
    fig.update_layout(height=400,margin=dict(l=20,r=20,t=15,b=20))
    return fig
