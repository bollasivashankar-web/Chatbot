import re


def normalize_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def count_tokens_approximately(value: str) -> int:
    return len(value.split())

