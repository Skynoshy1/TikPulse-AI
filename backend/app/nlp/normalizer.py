import re
import unicodedata

# Common Vietnamese teencode & social media abbreviations (RF-03, R-03)
TEENCODE_MAP: dict[str, str] = {
    "ko": "không",
    "k": "không",
    "kh": "không",
    "khum": "không",
    "hong": "không",
    "hông": "không",
    "dc": "được",
    "đc": "được",
    "dk": "được",
    "đk": "được",
    "mn": "mọi người",
    "mng": "mọi người",
    "ng": "người",
    "ngta": "người ta",
    "mk": "mình",
    "mik": "mình",
    "bn": "bạn",
    "b": "bạn",
    "vs": "với",
    "v": "vậy",
    "z": "vậy",
    "ntn": "như thế nào",
    "j": "gì",
    "ji": "gì",
    "cx": "cũng",
    "cux": "cũng",
    "r": "rồi",
    "rùi": "rồi",
    "oy": "rồi",
    "nhìu": "nhiều",
    "nhiu": "nhiều",
    "iu": "yêu",
    "bik": "biết",
    "bt": "biết",
    "hok": "không",
    "tks": "cảm ơn",
    "thanks": "cảm ơn",
    "ad": "admin",
    "ib": "nhắn tin",
    "cmt": "bình luận",
    "bl": "bình luận",
    "fl": "theo dõi",
    "sp": "sản phẩm",
    "qc": "quảng cáo",
    "sd": "sử dụng",
    "hd": "hướng dẫn",
    "tt": "thông tin",
    "klq": "không liên quan",
    "t": "tôi",
    "e": "em",
    "a": "anh",
    "cj": "chị",
    "ae": "anh em",
    "ny": "người yêu",
    "đag": "đang",
    "đg": "đang",
    "trc": "trước",
    "lun": "luôn",
    "luon": "luôn",
    "wa": "quá",
    "nc": "nói chuyện",
    "đt": "điện thoại",
    "vid": "video",
}

MENTION_RE = re.compile(r"@[0-9A-Za-z._]+")
URL_RE = re.compile(r"https?://\S+|www\.\S+")
HASHTAG_RE = re.compile(r"#([0-9A-Za-zÀ-ỹ_]+)")
EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F9FF"
    "\U0001FA00-\U0001FAFF"
    "\U00002700-\U000027BF"
    "\U00002600-\U000026FF"
    "\U0000FE0F"
    "]+",
    flags=re.UNICODE,
)
MULTI_PUNCT_RE = re.compile(r"([!?.,])\1+")
NON_WORD_NOISE_RE = re.compile(r"[^\w\sÀ-ỹ.,!?-]", flags=re.UNICODE)
WHITESPACE_RE = re.compile(r"\s+")


def normalize_vietnamese_text(text: str | None) -> str:
    """Normalize Vietnamese TikTok transcript/caption for embedding without inventing content."""
    if not text:
        return ""

    s = unicodedata.normalize("NFC", text).lower()
    s = URL_RE.sub(" ", s)
    s = MENTION_RE.sub(" ", s)
    s = HASHTAG_RE.sub(lambda m: " " + m.group(1).replace("_", " ") + " ", s)
    s = EMOJI_RE.sub(" ", s)
    s = MULTI_PUNCT_RE.sub(r"\1", s)
    s = NON_WORD_NOISE_RE.sub(" ", s)

    tokens = s.split()
    normalized_tokens: list[str] = []
    for tok in tokens:
        match = re.match(r"^([a-z0-9à-ỹ-]+)([.,!?]*)$", tok, flags=re.IGNORECASE)
        if match:
            word, punct = match.group(1), match.group(2)
            mapped = TEENCODE_MAP.get(word, word)
            normalized_tokens.append(f"{mapped}{punct}")
        else:
            normalized_tokens.append(tok)

    result = " ".join(normalized_tokens)
    return WHITESPACE_RE.sub(" ", result).strip()


def fuse_video_text(
    caption: str | None,
    hashtags: list[str] | None,
    transcript: str | None,
) -> str:
    """Combine cleaned transcript, caption, and hashtags for Channel DNA embedding (RF-03)."""
    parts: list[str] = []
    clean_transcript = normalize_vietnamese_text(transcript)
    clean_caption = normalize_vietnamese_text(caption)
    clean_tags = " ".join(
        normalize_vietnamese_text(f"#{t.lstrip('#')}") for t in (hashtags or []) if t.strip()
    ).strip()

    if clean_transcript:
        parts.append(clean_transcript)
    if clean_caption:
        parts.append(clean_caption)
    if clean_tags:
        parts.append(clean_tags)

    return " | ".join(parts)
