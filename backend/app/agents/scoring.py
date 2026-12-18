"""Deterministic local scoring using only standard library facilities."""
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from statistics import fmean

from app.domain.entities import CAMPUS_ZONES, ItemEntity, valid_slot as valid_slot


_COLORS = {
    "black": "黑", "white": "白", "red": "红", "green": "绿", "blue": "蓝",
    "pink": "粉", "yellow": "黄", "purple": "紫", "grey": "灰", "gray": "灰",
    "silver": "银", "gold": "金", "brown": "棕", "orange": "橙", "咖啡": "棕",
}
_COMPATIBLE = {frozenset(("card", "bag")), frozenset(("electronics", "other"))}


def _normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold().strip()


def _color(text: str) -> str:
    value = _normalize(text).removesuffix("色")
    return _COLORS.get(value, value)


def _grams(text: str) -> list[str]:
    return [text[i:i + 2] for i in range(len(text) - 1)]


def _cosine(left: Counter[str], right: Counter[str]) -> float:
    dot = sum(v * right[k] for k, v in left.items())
    length_sq = sum(v*v for v in left.values()) * sum(v*v for v in right.values())
    return dot / math.sqrt(length_sq) if length_sq else 0.


def _features(item: ItemEntity) -> Counter[str]:
    text = _normalize(" ".join((item.title, item.public_summary, *item.tags)))
    words = re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", text)
    return Counter(words + [g for word in words for g in _grams(word)])


def _canonical(text: str) -> str:
    value = "".join(ch for ch in _normalize(text) if ch.isalnum())
    return value.replace("猫咪", "小猫").replace("狗狗", "小狗").replace("贴画", "贴纸")


def answer_similarity(expected: str, answer: str) -> float:
    """Containment is directional. A guessed prefix cannot verify the whole answer."""
    key, response = _canonical(expected), _canonical(answer)
    if not key or not response:
        return 0.
    if key == response:
        return 1.
    tokens = re.compile(r"[a-z0-9]+|[\u3400-\u9fff]|[^\x00-\x7f]")
    left, right = Counter(tokens.findall(key)), Counter(tokens.findall(response))
    overlap = (left & right).total() / max(left.total(), right.total(), 1)
    grams = _cosine(Counter(_grams(key)), Counter(_grams(response)))
    score = .6 * overlap + .4 * grams
    return max(.85, score) if key in response else score


@dataclass(frozen=True)
class MatchCandidate:
    found_item: ItemEntity
    total_score: float
    breakdown: dict[str, float]
    explanation: str


class HybridMatchingEngine:
    @staticmethod
    def temporal(hours: float) -> float:
        if hours < -24:
            return .10
        if hours < -2:
            return .45
        return math.exp(-max(0, hours) / 72)

    @staticmethod
    def attributes(lost: ItemEntity, found: ItemEntity) -> float:
        comparisons = (
            (_color(lost.color), _color(found.color)),
            (_normalize(lost.brand), _normalize(found.brand)),
        )
        scores = [float(a == b) for a, b in comparisons if a or b]
        left = {_normalize(t) for t in lost.tags if t.strip()}
        right = {_normalize(t) for t in found.tags if t.strip()}
        if left or right:
            scores.append(len(left & right) / len(left | right))
        return fmean(scores) if scores else .50

    def score(self, lost: ItemEntity, found: ItemEntity) -> MatchCandidate:
        pair = frozenset((lost.category, found.category))
        category = 1. if len(pair) == 1 else .25 if pair in _COMPATIBLE else 0.
        text = _cosine(_features(lost), _features(found))
        a, b = CAMPUS_ZONES[lost.campus_zone], CAMPUS_ZONES[found.campus_zone]
        distance_sq = (a["x"] - b["x"])**2 + (a["y"] - b["y"])**2
        spatial = math.exp(-distance_sq / (2 * .35**2))
        temporal = self.temporal((found.event_time - lost.event_time).total_seconds() / 3600)
        attr = self.attributes(lost, found)
        total = math.fsum((.25*category, .30*text, .20*spatial, .15*temporal, .10*attr))
        breakdown = dict(category_score=category, text_score=text, spatial_score=spatial,
                         temporal_score=temporal, attribute_score=attr)
        reason = "类别一致" if category == 1 else "类别相近" if category else "类别不同"
        explanation = (f"{reason}，描述相似度 {text:.0%}，地点接近度 {spatial:.0%}，"
                       f"时间相符度 {temporal:.0%}，属性匹配度 {attr:.0%}。")
        return MatchCandidate(found, total, breakdown, explanation)
