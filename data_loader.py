"""입력 파일 읽기와 분석 대상 문서 선택. 자연어 전처리는 다음 모듈에서 수행."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import csv
import re
import unicodedata

import pandas as pd


def excel_sheets(content: bytes, filename: str) -> list[str]:
    engine = "xlrd" if Path(filename).suffix.lower() == ".xls" else "openpyxl"
    with pd.ExcelFile(BytesIO(content), engine=engine) as workbook:
        return list(workbook.sheet_names)


def read_table(content: bytes, filename: str, sheet: str | None = None) -> pd.DataFrame:
    """원본 행을 보존한 채 첫 행을 열 이름으로 읽는다."""
    suffix = Path(filename).suffix.lower()
    if suffix in {".xlsx", ".xls"}:
        engine = "xlrd" if suffix == ".xls" else "openpyxl"
        df = pd.read_excel(BytesIO(content), sheet_name=sheet or 0, engine=engine)
    elif suffix == ".csv":
        decoded = None
        for encoding in ("utf-8-sig", "cp949", "euc-kr"):
            try:
                decoded = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        if decoded is None:
            raise ValueError("CSV 파일의 문자 인코딩을 확인해 주세요. UTF-8 또는 CP949로 다시 저장해 보세요.")
        try:
            delimiter = csv.Sniffer().sniff(decoded[:16384], delimiters=",;\t").delimiter
        except csv.Error:
            delimiter = ","
        from io import StringIO
        df = pd.read_csv(StringIO(decoded), sep=delimiter)
    else:
        raise ValueError("지원하지 않는 파일 형식입니다.")
    if df.shape[1] == 0:
        raise ValueError("읽을 수 있는 열이 없습니다.")
    return df


def _name(value: str) -> str:
    return re.sub(r"[^\w]", "", unicodedata.normalize("NFKC", str(value)).casefold(), flags=re.UNICODE).replace("_", "")


def suggest_text_columns(columns) -> list[str]:
    aliases = {
        "제목", "논문명", "논문제목", "논문제목국문", "국문제목", "기사제목", "기사명",
        "title", "articletitle", "초록", "국문초록", "한글초록", "초록국문", "abstract",
        "요약", "본문", "내용", "article", "text", "content",
        "키워드", "국문키워드", "주제어", "국문주제어", "keywords", "keyword",
    }
    return [col for col in columns if _name(col) in aliases]


def suggest_year_column(columns) -> str | None:
    aliases = {"연도", "년도", "발행연도", "발행년도", "출판연도", "게재연도",
               "발행일", "출판일", "기사일자", "날짜", "year", "publicationyear", "date"}
    return next((col for col in columns if _name(col) in aliases), None)


def select_documents(df: pd.DataFrame, text_columns: list[str], year_column: str | None = None) -> pd.DataFrame:
    """한 행을 한 문서로 구성한다. 중복 제거 등은 아직 적용하지 않는다."""
    if not text_columns:
        raise ValueError("분석할 텍스트 열을 하나 이상 선택해 주세요.")
    # 열별 텍스트를 개행으로 이어 분석 대상에 포함하며, 원본 데이터는 수정하지 않는다.
    selected = df.loc[:, text_columns].astype("string").fillna("")
    selected = selected.apply(lambda col: col.str.strip())
    content = selected.apply(lambda row: "\n".join(v for v in row if v), axis=1) if len(df) else pd.Series(index=df.index, dtype="string")
    records = pd.DataFrame({
        "문서_ID": range(1, len(df) + 1),
        "원본_텍스트": content.tolist(),
    })
    if year_column is not None:
        records["발행정보"] = df[year_column].tolist()
    return records.loc[records["원본_텍스트"].str.strip().ne("")].reset_index(drop=True) if len(records) else records
