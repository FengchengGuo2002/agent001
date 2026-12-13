"""极简检索：字符 2-gram + 平滑 IDF 加权，只用标准库。"""
import math
import re
from dataclasses import dataclass

from app.data.knowledge import KNOWLEDGE


@dataclass(frozen=True)
class Hit:
    doc_id: str
    title: str
    text: str
    score: float


_UNIT = r"(?:小时|分钟|天|年|月|日|周|秒|元|折|公斤|千克|克|米|寸|度)"
_NUMBER_WITH_UNIT = re.compile(rf"(?<![\d.])\d+(?:\.\d+)?\s*{_UNIT}")

def _tokens(text: str) -> list[str]:
    """中文按 2-gram 切，英文数字按整词切。"""
    text = text.lower()
    # 匹配如：30天、19公斤   数字+单位
    result = [match.replace(" ", "") for match in _NUMBER_WITH_UNIT.findall(text)]
    # 把匹配的部分换成空格
    rest = _NUMBER_WITH_UNIT.sub(" ", text)
    result.extend(re.findall(r"[a-z0-9]+", rest))
    for run in re.findall(r"[\u4e00-\u9fff]+", rest):
        if len(run) == 1:
            result.append(run)
        for index in range(len(run) - 1):
            result.append(run[index:index + 2])
    return result


def _build_idf(docs: list[list[str]]) -> dict[str, float]:
    total = len(docs)
    doc_freq: dict[str, int] = {}
    for doc_tokens in docs:
        for token in set(doc_tokens):
            doc_freq[token] = doc_freq.get(token, 0) + 1
    idf = {}
    for token, count in doc_freq.items():
        idf[token] = math.log((total + 1) / (count + 1)) + 1
    return idf


_DOC_TOKENS = [_tokens(doc["title"] + doc["text"]) for doc in KNOWLEDGE]
_IDF = _build_idf(_DOC_TOKENS)


def search(query: str, k: int = 3) -> list[Hit]:
    """按 IDF 加权命中数排序，返回前 k 条。"""
    if not query:
        return []
    query_tokens = set(_tokens(query))

    hits = []
    for doc, doc_tokens in zip(KNOWLEDGE, _DOC_TOKENS):
        overlap = query_tokens & set(doc_tokens)
        if not overlap:
            continue
        score = sum(_IDF[token] for token in overlap)
        hits.append(Hit(doc["id"], doc["title"], doc["text"], round(score, 2)))

    hits.sort(key=lambda hit: hit.score, reverse=True)
    return hits[:k]