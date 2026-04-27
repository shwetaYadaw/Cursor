import re
from dateutil import parser
from typing import Any, Dict, List, Optional, Tuple


CURRENCY_PATTERN = r"\$?\s*([0-9]+(?:[\.,][0-9]{2})?)"
DATE_PATTERNS = [
    r"\b(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})\b",
    r"\b(\d{4}[\/\-]\d{1,2}[\/\-]\d{1,2})\b",
    r"\b([A-Za-z]{3,9} \d{1,2},? \d{4})\b",
]
TOTAL_KEYWORDS = [
    "grand total",
    "amount due",
    "amount paid",
    "total amount",
    "total",
    "balance",
    "subtotal",
]
STORE_FILTER_KEYWORDS = [
    "receipt",
    "invoice",
    "tax",
    "gst",
    "vat",
    "subtotal",
    "total",
    "amount",
    "balance",
    "change",
    "cash",
    "card",
]
ITEM_PRICE_LINE = re.compile(rf"^(?P<name>.+?)(?:\s{{2,}}|\s+)(?P<price>{CURRENCY_PATTERN})$")
PRICE_AT_END = re.compile(rf"(?P<name>.+?)\s+(?P<price>{CURRENCY_PATTERN})$")
PRICE_ONLY = re.compile(rf"{CURRENCY_PATTERN}")


def normalize_text(text: str) -> str:
    return text.strip().replace("\xa0", " ").replace("’", "'")


def parse_date(text: str) -> Optional[str]:
    for pattern in DATE_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            candidate = match.group(1)
            try:
                parsed = parser.parse(candidate, dayfirst=False, fuzzy=True)
                return parsed.strftime("%Y-%m-%d")
            except (parser.ParserError, ValueError):
                continue
    try:
        parsed = parser.parse(text, fuzzy=True)
        return parsed.strftime("%Y-%m-%d")
    except (parser.ParserError, ValueError):
        return None


def parse_amount(text: str) -> Optional[float]:
    match = PRICE_ONLY.search(text.replace(",", "."))
    if not match:
        return None
    try:
        return float(match.group(1).replace(" ", ""))
    except ValueError:
        return None


def compute_confidence(scores: List[float]) -> float:
    if not scores:
        return 0.0
    return min(max(sum(scores) / len(scores), 0.0), 1.0)


def assign_confidence(base_confidence: float, pattern_bonus: float = 0.0) -> float:
    return min(max(base_confidence + pattern_bonus, 0.0), 1.0)


def build_json_field(value: Any, confidence: float) -> Dict[str, Any]:
    return {"value": value, "confidence": round(confidence, 3)}


class ReceiptDataExtractor:
    def __init__(self, ocr_results: List[Tuple[List[List[float]], str, float]]):
        self.lines = [
            {
                "text": normalize_text(text),
                "confidence": float(confidence) if confidence is not None else 0.0,
                "bbox": bbox,
            }
            for bbox, text, confidence in ocr_results
            if text.strip()
        ]
        self.sorted_lines = self._sort_lines_top_to_bottom(self.lines)

    @staticmethod
    def _sort_lines_top_to_bottom(lines: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return sorted(lines, key=lambda item: sum(point[1] for point in item["bbox"]) / len(item["bbox"]))

    def _top_text_lines(self, count: int = 8) -> List[Dict[str, Any]]:
        return self.sorted_lines[:count]

    @staticmethod
    def _line_has_store_keywords(text: str) -> bool:
        lower = text.lower()
        return any(keyword in lower for keyword in STORE_FILTER_KEYWORDS)

    @staticmethod
    def _line_score_for_store(line: Dict[str, Any], index: int) -> float:
        text = line["text"].strip()
        lower = text.lower()
        score = 0.0
        if any(char.isdigit() for char in text):
            score -= 1.0
        if ReceiptDataExtractor._line_has_store_keywords(text):
            score -= 2.0
        if text.isupper():
            score += 0.5
        if 2 <= len(text.split()) <= 6:
            score += 0.4
        if len(text) < 20:
            score += 0.2
        score -= index * 0.1
        return score

    def extract_store_name(self) -> Dict[str, Any]:
        candidates = []
        for index, line in enumerate(self._top_text_lines(8)):
            if not line["text"]:
                continue
            score = self._line_score_for_store(line, index)
            candidates.append((score, line))
        if not candidates:
            return build_json_field("Unknown", 0.0)
        candidates.sort(key=lambda item: item[0], reverse=True)
        best_line = candidates[0][1]
        confidence = assign_confidence(best_line["confidence"], 0.15)
        store_text = best_line["text"]
        if best_line[0] < -1.0:
            store_text = self.sorted_lines[0]["text"]
            confidence = assign_confidence(self.sorted_lines[0]["confidence"], 0.05)
        return build_json_field(store_text, confidence)

    def extract_date(self) -> Dict[str, Any]:
        for line in self.sorted_lines[:15]:
            date_value = parse_date(line["text"])
            if date_value:
                match_bonus = 0.2 if re.search(r"\d", line["text"]) else 0.1
                confidence = assign_confidence(line["confidence"], match_bonus)
                return build_json_field(date_value, confidence)
        return build_json_field("", 0.0)

    def extract_items(self) -> List[Dict[str, Any]]:
        items = []
        for line in self.sorted_lines:
            text = line["text"].strip()
            lower = text.lower()
            if any(keyword in lower for keyword in TOTAL_KEYWORDS):
                continue
            if any(keyword in lower for keyword in ["tax", "subtotal", "change", "cash", "balance", "visa", "mastercard", "card"]):
                continue
            price = parse_amount(text)
            if price is None:
                continue
            name = ""
            match = ITEM_PRICE_LINE.match(text)
            if match:
                name = match.group("name").strip()
            else:
                end_match = PRICE_AT_END.match(text)
                if end_match:
                    name = end_match.group("name").strip()
                else:
                    name = re.sub(rf"{CURRENCY_PATTERN}$", "", text).strip()
            if not name or re.fullmatch(r"[\d\W]+", name):
                name = "Item"
            confidence = assign_confidence(line["confidence"], 0.05)
            items.append(
                {
                    "name": name,
                    "price": f"{price:.2f}",
                    "confidence": round(confidence, 3),
                }
            )
        return items

    def extract_total_amount(self) -> Dict[str, Any]:
        total_candidates: List[Tuple[float, Dict[str, Any], float]] = []
        for line in self.sorted_lines:
            lower = line["text"].lower()
            if any(keyword in lower for keyword in TOTAL_KEYWORDS):
                amount = parse_amount(line["text"])
                if amount is not None:
                    bonus = 0.25 if "total" in lower or "amount" in lower else 0.15
                    confidence = assign_confidence(line["confidence"], bonus)
                    total_candidates.append((amount, line, confidence))
        if total_candidates:
            best = max(total_candidates, key=lambda item: (item[2], item[0]))
            return build_json_field(f"{best[0]:.2f}", best[2])

        fallback = None
        for line in self.sorted_lines[-10:]:
            amount = parse_amount(line["text"])
            lower = line["text"].lower()
            if amount is None:
                continue
            if any(keyword in lower for keyword in ["tax", "subtotal", "change", "cash", "balance"]):
                continue
            if fallback is None or amount > fallback[0]:
                fallback = (amount, line)
        if fallback:
            amount, line = fallback
            confidence = assign_confidence(line["confidence"], 0.1)
            return build_json_field(f"{amount:.2f}", confidence)
        return build_json_field("", 0.0)

    @staticmethod
    def _find_price_near_keyword(text: str) -> Optional[float]:
        prices = PRICE_ONLY.findall(text.replace(",", "."))
        if not prices:
            return None
        try:
            return float(prices[-1][0])
        except ValueError:
            return None

    def extract_structured_data(self) -> Dict[str, Any]:
        store_name = self.extract_store_name()
        transaction_date = self.extract_date()
        items = self.extract_items()
        total_amount = self.extract_total_amount()
        return {
            "store_name": store_name,
            "date": transaction_date,
            "items": items,
            "total_amount": total_amount,
        }
