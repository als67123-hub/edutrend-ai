# EduTrend AI
교육 관련 논문·기사 목록을 업로드하여 텍스트 전처리부터 데이터 분석, 시각화, 요약 보고서 자동 작성까지 수행하는 Streamlit 웹 앱입니다.

## 실행 (Windows)
기존 프로젝트에 파일을 덮어쓰거나 신규 폴더에서 가상환경을 만들고 실행합니다.
```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## 사용 순서
1. Excel(XLSX/XLS) 또는 CSV 업로드 → 분석할 텍스트 열, 선택적으로 발행정보 열 선택 → 분석 대상 확정
2. 데이터 전처리 → 키워드 보존 또는 Kiwi 한국어 형태소 분석
3. 기본 분석 → 출현 빈도, 2-gram, 3-gram, TF-IDF, 워드클라우드
4. 고급 분석 실행 → 관계 분석, 히트맵, 네트워크, LDA, 발행정보가 있는 경우 연도별 추이
5. 종합 결과 → 자동 보고서 확인, HTML 보고서 및 Excel 전체 분석표 저장

분석된 수치에 기반한 보고서를 자동으로 구성하며 외부 생성형 AI API가 필요하지 않습니다.
키워드 목록의 N-gram은 목록 내 인접 순서이며 문장 원문의 구문으로 해석할 수 없습니다. 결과의 연구적 해석은 원문 및 수집 조건을 검토해야 합니다.
자료와 분석 결과는 현재 세션에서 처리하며 프로젝트 파일로 영구 보존하지 않습니다. 민감한 자료는 공개 앱에 업로드하지 마세요.

## Streamlit Community Cloud 배포
1. GitHub에서 새 저장소(예: edutrend-ai)를 만듭니다.
2. 이 압축 파일을 풀고 소스코드 전체(app.py, 기타 .py 모듈, requirements.txt, packages.txt, .streamlit/config.toml, .gitignore, README.md)를 저장소 루트에 업로드합니다. 압축파일 자체, .venv, 원본 학술 데이터는 업로드하지 않습니다.
3. https://share.streamlit.io 에 로그인하고 Create app → 기존 앱 배포를 선택합니다.
4. Repository: 본인의 GitHub 저장소, Branch: main, Main file path: app.py 로 설정합니다.
5. Advanced settings에서 Python 3.12를 선택합니다(해당 버전이 지원 목록에 있다면).
6. Deploy를 누르고 시작 로그를 확인합니다. packages.txt로 Linux의 한글 글꼴을 설치합니다.
7. 배포 결과 주소에서 파일 업로드, 전처리, 분석 및 보고서 저장을 확인합니다.

GitHub에 코드를 업로드하기 전에 저장소 공개 범위를 결정하고, 원본 데이터 및 비밀정보는 게시하지 마세요.
