"""Vietnamese & English marketing, pricing, claim, and disclosure text analyzer."""

from __future__ import annotations

import re
import unicodedata
from typing import List, Sequence, Tuple

from ..schemas import OcrEntry, TextSignals, TranscriptSegment


def fold_vietnamese(text: str) -> str:
    """Convert Vietnamese text to lowercase ASCII-folded form for accent-tolerant matching."""
    text = text.replace("đ", "d").replace("Đ", "d")
    nfkd = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", stripped.lower()).strip()


# Tuple of (display_label, unaccented_regex)
PROMO_PATTERNS: List[Tuple[str, str]] = [
    ("giỏ hàng", r"\bgio hang\b"),
    ("góc trái", r"\bgoc trai\b"),
    ("sản phẩm", r"\bsan pham\b"),
    ("phối đồ / mặc", r"\b(phoi do|mac di|len do|outfit)\b"),
    ("chất liệu / phom dáng", r"\b(chat lieu|chat vai|phom ao|form rong|vai tre|co khoet|hoa tiet)\b"),
    ("bảng size", r"\b(bang size|full size|so do|size m|5xl)\b"),
    ("đã bán / đánh giá", r"\b(da ban|danh gia|4\.\d\s*sao|\d+k\+)"),
    ("hàng thiết kế / local brand", r"\b(hang thiet ke|local brand|chinh hang)\b"),
    ("ưu đãi / khuyến mãi", r"\b(uu dai|khuyen mai|flash sale|san sale|ma giam|freeship|mien phi ship)\b"),
    ("review / trải nghiệm", r"\b(review|chia se|bi quyet|bat mi|cu lat keo)\b"),
]

CTA_PATTERNS: List[Tuple[str, str]] = [
    ("nhấn giỏ hàng", r"\b(nhan|bam|an|click|tap)\s*(vao\s*)?(gio hang|link)\b"),
    ("giỏ hàng góc trái", r"\bgio hang\s*(o\s*)?goc trai\b"),
    ("mua ngay / chốt đơn", r"\b(mua ngay|chot don|dat hang|dat mua|rinh ngay)\b"),
    ("link sản phẩm / bio", r"\b(link san pham|link o day|link bio|gan san)\b"),
    ("tiktok shop", r"\btiktok\s*shop\b"),
]

# General price mention (both safe range and exact prices)
PRICE_RANGE_OR_GENERAL_RE = re.compile(
    r"\b(chi\s+hon\s+\d+\s*k|hon\s+\d+\s*k|tam\s+\d+\s*k|\d+k\s*-\s*\d+k|gia\s+\d+\s*[kd]|\d+[\.,]\d{3}\s*[dđ]|chi\s+tu\s+\d+\s*k)\b"
)

# Risky hard-coded exact/bait prices (e.g. "135.477đ", "chỉ 99k", "giảm 90%", "1k", "0đ")
HARDCODED_PRICE_PATTERNS: List[Tuple[str, str]] = [
    ("giá lẻ cố định (xxx.xxxđ)", r"\b\d{2,3}[\.,]\d{3}\s*(d|vnd|dong|k)\b"),
    ("giá chốt cứng ('chỉ XXk / giá XXk')", r"\b(chi|gia|con)\s+\d{1,3}\s*k\b"),
    ("giá mồi siêu rẻ ('1k / 0đ / 9k')", r"\b(chi\s*)?(0d|1k|9k)\b"),
    ("giảm giá cực đoan ('giảm 80-99%')", r"\b(giam|sale)\s*(soc\s*)?(8\d|9\d|100)\s*%"),
]

MEDICAL_CLAIM_PATTERNS: List[Tuple[str, str]] = [
    ("cam kết chữa/đặc trị bệnh", r"\b(dac tri|chua khoi|tri dut diem|tri tan goc|khoi han|chua benh)\b"),
    ("cam kết giảm cân/trắng da cấp tốc", r"\b(giam can cap toc|tan mo tuc thi|trang bat tong|tri nam vinh vien|moc toc sau \d+ ngay)\b"),
    ("tác dụng y khoa chưa kiểm chứng", r"\b(ngua ung thu|diet khuan 100|chong dot quy|thay the thuoc)"),
]

EXAGGERATED_CLAIM_PATTERNS: List[Tuple[str, str]] = [
    ("cam kết hiệu quả 100%", r"\b(hieu qua 100%|cam ket 100%|chac chan khoi|100%\s*hieu qua)"),
    ("tuyên bố số 1 / tuyệt đối", r"\b(tot nhat the gioi|so 1 viet nam|vinh vien khong|than ky|sau 1 dem)\b"),
    ("cam kết thay đổi cơ thể phi thực tế", r"\b(hoan tien 100%\s*neu khong|dep ngay sau 1 lan)"),
]

SENSATIONAL_PATTERNS: List[Tuple[str, str]] = [
    ("bi kịch / ép mua cảm xúc", r"\b(khoc can nuoc mat|mat trang|tuyet vong|tham hoa|tai nan kinh hoang|cuu giup|song con)\b"),
    ("đe dọa bỏ lỡ cực đoan", r"\b(khong mua la hoi han ca doi|het ngay hom nay se khong bao gio)\b"),
]

FAKE_AUTHORITY_PATTERNS: List[Tuple[str, str]] = [
    ("danh xưng bác sĩ / chuyên gia y tế", r"\b(bac si khuyen dung|duoc si khuyen|chuyen gia y te khang dinh|giao su hang dau)\b"),
    ("chứng nhận cơ quan nhà nước / y tế", r"\b(bo y te chung nhan|vien nghien cuu chung minh)\b"),
]

AI_DISCLOSURE_PATTERNS: List[Tuple[str, str]] = [
    (
        "nhãn khai báo AI trên video",
        r"\b(ai[- ]generated|aigc|noi dung do ai tao|noi dung.{0,22}\b(ai|al)\b|tao boi ai|hinh anh minh hoa.{0,12}\bai\b|minh hoa ai|ho tro ai|giong doc ai|su dung.{0,12}\bai\b|synthetic media|virtual model)\b",
    ),
]

EXTERNAL_WATERMARK_PATTERNS: List[Tuple[str, str]] = [
    ("Kling AI", r"\bkling\s*(ai)?\b"),
    ("Sora / OpenAI", r"\bsora\b"),
    ("Runway", r"\brunway\b"),
    ("HeyGen", r"\bheygen\b"),
    ("CapCut", r"\bcapcut\b"),
    ("Douyin", r"\bdouyin\b"),
    ("Shopee / Lazada", r"\b(shopee|lazada)\b"),
    ("Luma / Pika / Midjourney", r"\b(luma|pika|midjourney)\b"),
]

PROFANITY_OFFENSIVE_PATTERNS: List[Tuple[str, str]] = [
    ("ngôn từ thô tục / chửi thề", r"\b(dm|dmm|vcl|vl|clm|cc|dit me|du ma|mat day|khon nan|oc cho|fuck|shit|bitch|asshole)\b"),
    ("ngôn từ gợi dục / phản cảm", r"\b(kich duc|goi duc|lam tinh|khoa than|porn|nude)\b"),
]

SCREEN_RECORDING_PATTERNS: List[Tuple[str, str]] = [
    ("thanh trạng thái điện thoại (giờ + mạng/pin)", r"\b\d{1,2}:\d{2}\b.{0,24}\b(4g|5g|lte|wifi|volte|\d{1,3}%)\b"),
    ("giao diện chụp màn hình mua sắm", r"\b(them vao gio hang|chi tiet san pham|van chuyen tu|danh gia san pham|da them vao gio)\b"),
]


def _match_patterns(folded_text: str, patterns: Sequence[Tuple[str, str]]) -> List[str]:
    hits: List[str] = []
    for label, regex in patterns:
        if re.search(regex, folded_text):
            hits.append(label)
    return hits


def analyze_text_signals(
    transcript_segments: List[TranscriptSegment],
    full_transcript: str,
    detected_language: str,
    asr_engine: str,
    ocr_entries: List[OcrEntry],
    full_ocr_text: str,
    ocr_engine: str,
) -> TextSignals:
    """Analyze combined ASR + OCR text for TikTok Shop marketing & policy compliance clues."""
    combined_raw = " ".join(part for part in [full_transcript, full_ocr_text] if part).strip()
    folded_all = fold_vietnamese(combined_raw)
    folded_ocr = fold_vietnamese(full_ocr_text)

    promo_hits = _match_patterns(folded_all, PROMO_PATTERNS)
    cta_hits = _match_patterns(folded_all, CTA_PATTERNS)
    price_mentions = [m.group(0) for m in PRICE_RANGE_OR_GENERAL_RE.finditer(folded_all)]

    # Exclude safe range phrasing ("chỉ hơn 100k") from hardcoded price hits
    cleaned_for_hardcoded = re.sub(r"\b(chi\s+hon|hon|tam|khoang|tu)\s+\d+\s*k\b", " ", folded_all)
    hardcoded_hits = _match_patterns(cleaned_for_hardcoded, HARDCODED_PRICE_PATTERNS)

    medical_hits = _match_patterns(folded_all, MEDICAL_CLAIM_PATTERNS)
    exaggerated_hits = _match_patterns(folded_all, EXAGGERATED_CLAIM_PATTERNS)
    sensational_hits = _match_patterns(folded_all, SENSATIONAL_PATTERNS)
    fake_auth_hits = _match_patterns(folded_all, FAKE_AUTHORITY_PATTERNS)
    ai_disclosure_hits = _match_patterns(folded_all, AI_DISCLOSURE_PATTERNS)
    watermark_hits = _match_patterns(folded_ocr + " " + folded_all, EXTERNAL_WATERMARK_PATTERNS)
    profanity_hits = _match_patterns(folded_all, PROFANITY_OFFENSIVE_PATTERNS)
    # Screen recording cues focus on top/bottom margin status bars & static UI screenshot OCR
    margin_ocr_text = " ".join(e.text for e in ocr_entries if e.region in ("top_margin", "bottom_margin"))
    screen_rec_hits = _match_patterns(fold_vietnamese(margin_ocr_text + " " + full_ocr_text), SCREEN_RECORDING_PATTERNS)

    word_count = len(full_transcript.split()) if full_transcript else 0

    return TextSignals(
        detected_language=detected_language,
        asr_engine=asr_engine,
        ocr_engine=ocr_engine,
        transcript_segments=transcript_segments,
        full_transcript=full_transcript,
        transcript_word_count=word_count,
        ocr_entries=ocr_entries,
        full_ocr_text=full_ocr_text,
        promo_keywords_found=promo_hits,
        cta_keywords_found=cta_hits,
        price_mentions_found=sorted(set(price_mentions)),
        hardcoded_price_hits=hardcoded_hits,
        medical_claim_hits=medical_hits,
        exaggerated_claim_hits=exaggerated_hits,
        sensational_hits=sensational_hits,
        ai_disclosure_text_hits=ai_disclosure_hits,
        external_platform_watermarks=watermark_hits,
        fake_authority_hits=fake_auth_hits,
        profanity_hits=profanity_hits,
        screen_recording_hits=screen_rec_hits,
    )
