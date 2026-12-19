"""문서 단위 데이터 크리닝 및 한국어 텍스트 전처리."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Callable
import re
import unicodedata
import pandas as pd

DEFAULT_STOPWORDS = "것, 수, 등, 및, 대한, 관련, 경우, 통해, 위해, 바, 때, 중, 있다, 없다, 하다, 되다"


@dataclass(frozen=True)
class Settings:
    mode: str = "morphology"
    drop_duplicates: bool = True
    remove_urls: bool = True
    remove_symbols: bool = True
    lower_english: bool = True
    noun: bool = True
    english: bool = True
    verb_adj: bool = False
    number: bool = False
    min_length: int = 2
    stopwords: tuple[str, ...] = ()
    user_words: tuple[str, ...] = ()


def parse_words(value: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(
        re.sub(r"\s+", " ", part).strip()
        for part in re.split(r"[,;\n]+", value)
        if part.strip()
    ))


def _canonical(text: str, settings: Settings) -> str:
    value = unicodedata.normalize("NFKC", str(text)).strip()
    value = re.sub(r"\s+", " ", value)
    return value.casefold() if settings.lower_english else value


def _clean_base(text: str, settings: Settings) -> str:
    value = unicodedata.normalize("NFKC", str(text)).replace("\r\n", "\n").replace("\r", "\n")
    # 접촉 정보 등 URL/이메일을 토큰으로 취급하지 않도록 한다.
    if settings.remove_urls:
        value = re.sub(r"(?i)\b(?:https?://|www\.)[^\s,;]+", " ", value)
        value = re.sub(r"(?i)[\w.+-]+@[\w.-]+\.[a-z]{2,}", " ", value)
    value = "".join(ch if ch == "\n" or not unicodedata.category(ch).startswith("C") else " " for ch in value)
    return "\n".join(re.sub(r"[^\S\n]+", " ", line).strip() for line in value.split("\n")).strip()


def _clean_chunk(value: str, settings: Settings) -> str:
    if settings.remove_symbols:
        # 문자·숫자·결합문자 및 공백은 보존하고, 기호는 공백으로 치환한다.
        value = "".join(
            ch if ch.isspace() or unicodedata.category(ch)[0] in "LNM" else " "
            for ch in value
        )
    return _canonical(value, settings)


def _segments(text: str, settings: Settings) -> list[str]:
    base = _clean_base(text, settings)
    if settings.mode == "keywords":
        # 키워드 열에 들어 있는 다단어 표현을 하나의 단위로 보존한다.
        parts = re.split(r"[,;\n|]+", base)
    else:
        # 원본 열 구분(개행)과 일반적인 문장 종결부호 뒤 공백에서 경계를 유지한다.
        parts = re.split(r"\n+|(?<=[.!?。！？])\s+", base)
    return [clean for part in parts if (clean := _clean_chunk(part, settings))]


def make_tokenizer(settings: Settings):
    if settings.mode == "keywords":
        return None
    from kiwipiepy import Kiwi
    kiwi = Kiwi()
    for word in settings.user_words:
        normalized = _clean_chunk(word, settings)
        if normalized:
            kiwi.add_user_word(normalized, "NNP")
    return kiwi


def _allowed_token(token, settings: Settings) -> str | None:
    tag = token.tag.split("-")[0]
    if settings.noun and tag in {"NNG", "NNP"}:
        return token.form
    if settings.english and tag == "SL":
        return token.form
    if settings.verb_adj and tag in {"VV", "VA"}:
        return token.form + "다" if not token.form.endswith("다") else token.form
    if settings.number and tag == "SN":
        return token.form
    return None


def preprocess(
    documents: pd.DataFrame,
    settings: Settings,
    tokenizer=None,
    progress: Callable[[int, int], None] | None = None,
) -> tuple[pd.DataFrame, dict]:
    """원본 문서 ID를 유지하고, 정제 및 토큰 추출 기준을 명시한 결과를 반환한다."""
    if settings.mode not in {"morphology", "keywords"}:
        raise ValueError("지원하지 않는 분석 방식입니다.")
    if settings.min_length < 1:
        raise ValueError("최소 길이는 1 이상이어야 합니다.")
    if settings.mode == "morphology" and not any((settings.noun, settings.english, settings.verb_adj, settings.number)):
        raise ValueError("형태소 품사를 하나 이상 선택하세요.")
    if tokenizer is None and settings.mode == "morphology":
        tokenizer = make_tokenizer(settings)
    stopwords = {_canonical(word, settings) for word in settings.stopwords}
    seen: set[tuple[str, ...]] = set()
    rows: list[dict] = []
    stats = {"input": len(documents), "empty_cleaned": 0, "duplicate": 0,
             "empty_tokens": 0, "output": 0, "token_count": 0, "unique_tokens": 0}

    for i, record in enumerate(documents.to_dict("records"), start=1):
        chunks = _segments(record["원본_텍스트"], settings)
        if not chunks:
            stats["empty_cleaned"] += 1
        elif settings.drop_duplicates and tuple(chunks) in seen:
            stats["duplicate"] += 1
        else:
            seen.add(tuple(chunks))
            groups: list[list[str]] = []
            for chunk in chunks:
                if settings.mode == "keywords":
                    candidates = [chunk]
                else:
                    candidates = [
                        value for tok in tokenizer.tokenize(chunk)
                        if (value := _allowed_token(tok, settings)) is not None
                    ]
                tokens = []
                for candidate in candidates:
                    token = _canonical(candidate, settings)
                    # 공백을 제외한 문자 수로 최소 길이를 판단한다.
                    if len(token.replace(" ", "")) >= settings.min_length and token not in stopwords:
                        tokens.append(token)
                if tokens:
                    groups.append(tokens)
            all_tokens = [token for group in groups for token in group]
            if not all_tokens:
                stats["empty_tokens"] += 1
            else:
                rows.append({**record, "정제_텍스트": "\n".join(chunks),
                             "토큰_목록": all_tokens, "토큰_구간": groups,
                             "토큰_수": len(all_tokens)})
        if progress:
            progress(i, len(documents))

    columns = list(documents.columns) + ["정제_텍스트", "토큰_목록", "토큰_구간", "토큰_수"]
    result = pd.DataFrame(rows, columns=columns)
    stats["output"] = len(result)
    stats["token_count"] = sum(row["토큰_수"] for row in rows)
    stats["unique_tokens"] = len({token for row in rows for token in row["토큰_목록"]})
    return result, stats
