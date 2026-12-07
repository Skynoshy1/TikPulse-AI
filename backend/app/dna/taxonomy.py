from app.schemas.contracts import Niche

# Initial MVP taxonomy for the 3 approved niches (InSC-5)
NICHE_TAXONOMY: dict[Niche, dict[str, list[str]]] = {
    Niche.TECH_AI: {
        "AI Tools & Workflows": ["ai", "chatgpt", "gemini", "automation", "prompt", "workflow"],
        "Tech Reviews & Setup": ["review", "setup", "laptop", "pc", "gear", "unbox"],
        "Coding & Career": ["code", "lap trinh", "developer", "it", "software", "backend", "frontend"],
        "Tech News & Trends": ["tin cong nghe", "ra mat", "cap nhat", "xu huong", "benchmark"],
        "Tips & Productivity": ["meo", "thu thuat", "nang suat", "ung dung", "app"],
    },
    Niche.EDUCATION_SKILLS: {
        "Study Methods & Memory": ["hoc tap", "ghi nho", "pomodoro", "phuong phap", "on thi"],
        "Language Learning": ["tieng anh", "ielts", "tu vung", "giao tiep", "phat am"],
        "Soft Skills & Career": ["ky nang mem", "phong van", "cv", "giao tiep", "thuyet trinh"],
        "Digital & Office Skills": ["excel", "powerpoint", "canva", "notion", "tin hoc"],
        "Self-Improvement & Mindset": ["phat trien ban than", "thoi quen", "ky luat", "tu duy"],
    },
    Niche.LIFESTYLE_REVIEW: {
        "Product & Gadget Review": ["review", "unbox", "danh gia", "chat luong", "gia re"],
        "Food & Cafe Discovery": ["an uong", "quan ngon", "cafe", "mon ngon", "am thuc"],
        "Daily Vlog & Routine": ["vlog", "mot ngay", "routine", "sinh hoat", "cuoc song"],
        "Home & Decor": ["decor", "phong ngu", "nha cua", "don dep", "sap xep"],
        "Travel & Experience": ["du lich", "trai nghiem", "check in", "dia diem", "lich trinh"],
    },
}


def get_niche_pillars(niche: Niche) -> list[str]:
    return list(NICHE_TAXONOMY[niche].keys())
