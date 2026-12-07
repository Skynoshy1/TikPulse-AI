import pytest

from app.nlp.normalizer import fuse_video_text, normalize_vietnamese_text

TEST_CASES: list[tuple[str, str]] = [
    # 1-5: Normal Vietnamese
    ("Xin chào mọi người, hôm nay mình đi siêu thị.", "xin chào mọi người, hôm nay mình đi siêu thị."),
    ("  Cách   học   tiếng Anh   hiệu quả   ", "cách học tiếng anh hiệu quả"),
    ("Video này chia sẻ 3 mẹo làm việc nhanh hơn!!!", "video này chia sẻ 3 mẹo làm việc nhanh hơn!"),
    ("Bạn đã thử công thức này chưa???", "bạn đã thử công thức này chưa?"),
    ("Hôm nay trời đẹp quá...", "hôm nay trời đẹp quá."),
    # 6-15: Teencode & social media abbreviations
    ("mn ơi sp này dùng có dc ko?", "mọi người ơi sản phẩm này dùng có được không?"),
    ("mk thấy cái này cx oke lun á", "mình thấy cái này cũng oke luôn á"),
    ("bn nào bik cách làm thì cmt bên dưới nha", "bạn nào biết cách làm thì bình luận bên dưới nha"),
    ("ko có j đâu, tks ae nhìu nha", "không có gì đâu, cảm ơn anh em nhiều nha"),
    ("mng nhớ fl kênh để xem thêm vid mới nhé", "mọi người nhớ theo dõi kênh để xem thêm video mới nhé"),
    ("hông bt sao máy đt mình bị lag wa", "không biết sao máy điện thoại mình bị lag quá"),
    ("khum có qc đâu nha mn, mk tự mua đó", "không có quảng cáo đâu nha mọi người, mình tự mua đó"),
    ("ai cần tt chi tiết thì ib cho ad nhé", "ai cần thông tin chi tiết thì nhắn tin cho admin nhé"),
    ("ngta làm dc rùi mà mình vẫn đag thử", "người ta làm được rồi mà mình vẫn đang thử"),
    ("trc khi đi ngủ nhớ ôn bài nha bn", "trước khi đi ngủ nhớ ôn bài nha bạn"),
    # 16-20: Vietnamese-English code-switching (keep tech terms intact)
    ("Hôm nay mình review setup laptop cho lập trình viên", "hôm nay mình review setup laptop cho lập trình viên"),
    ("Dùng ChatGPT và Gemini để tối ưu workflow backend", "dùng chatgpt và gemini để tối ưu workflow backend"),
    ("Prompt engineering giúp AI trả lời chính xác hơn", "prompt engineering giúp ai trả lời chính xác hơn"),
    ("So sánh hiệu năng API giữa FastAPI và Node.js", "so sánh hiệu năng api giữa fastapi và node.js"),
    ("Hướng dẫn deploy ứng dụng bằng Docker trên PC", "hướng dẫn deploy ứng dụng bằng docker trên pc"),
    # 21-25: Hashtags & Mentions
    ("Mẹo hay mỗi ngày #congnghe #AI_Tools", "mẹo hay mỗi ngày congnghe ai tools"),
    ("Cảm ơn @khoailangthang đã gợi ý quán ngon #review_amthuc", "cảm ơn đã gợi ý quán ngon review amthuc"),
    ("Xem thêm tại https://example.com #hoc_tieng_anh", "xem thêm tại hoc tieng anh"),
    ("#TikTokShop #giamgia mua ngay kẻo lỡ @shop_abc", "tiktokshop giamgia mua ngay kẻo lỡ"),
    ("Kỹ năng mềm cho sinh viên #kynangmem #IELTS", "kỹ năng mềm cho sinh viên kynangmem ielts"),
    # 26-28: Emojis & noise characters
    ("Quá đỉnh luôn mọi người ơi 🔥🔥🔥😍😍", "quá đỉnh luôn mọi người ơi"),
    ("Ăn thử bánh canh Thái Lan 🍜🇹🇭 ngon xỉu!!!", "ăn thử bánh canh thái lan ngon xỉu!"),
    ("Link sản phẩm ở đây 👇👇👇 ✨✨", "link sản phẩm ở đây"),
    # 29-31: Mild ASR errors (preserve text without inventing new facts)
    ("mời mọi người cùng khai mình đi suy thịa thái lan", "mời mọi người cùng khai mình đi suy thịa thái lan"),
    ("cái này dùng để làm gì v mọi người ơi", "cái này dùng để làm gì vậy mọi người ơi"),
    ("hôm nay mình sẽ hd cách tạo prompt cho ai", "hôm nay mình sẽ hướng dẫn cách tạo prompt cho ai"),
    # 32-35: Real @khoailangthang ASR snippets & preservation of numbers, negations, brand names
    (
        "Mời mọi người cùng khai, mình đi suy thịa thái lan, mình mua đồ dễ nó bánh canh nhà",
        "mời mọi người cùng khai, mình đi suy thịa thái lan, mình mua đồ dễ nó bánh canh nhà",
    ),
    (
        "Không phải quán nào 500k cũng ngon đâu nha mn, iPhone 16 Pro Max chưa chắc hợp!",
        "không phải quán nào 500k cũng ngon đâu nha mọi người, iphone 16 pro max chưa chắc hợp!",
    ),
]


@pytest.mark.parametrize("raw,expected", TEST_CASES)
def test_normalize_vietnamese_text_31_cases(raw: str, expected: str) -> None:
    assert normalize_vietnamese_text(raw) == expected


def test_normalize_empty_and_none() -> None:
    assert normalize_vietnamese_text(None) == ""
    assert normalize_vietnamese_text("   ") == ""


def test_fuse_video_text() -> None:
    fused = fuse_video_text(
        caption="Review setup bàn làm việc 🔥 #setup",
        hashtags=["tech_ai", "workspace"],
        transcript="mn ơi hôm nay mk review bàn làm việc",
    )
    assert "mọi người ơi hôm nay mình review bàn làm việc" in fused
    assert "review setup bàn làm việc setup" in fused
    assert "tech ai workspace" in fused
