"""YouTube başlığı ve açıklaması: kanca başlıkta, seri öneki ve #Shorts açıklamada."""
import re

TITLE_MAX = 100  # YouTube üst sınırı
_SERIES_PREFIX = re.compile(r"^.+?\s+#\d+:\s+")
_SHORTS_SUFFIX = re.compile(r"\s*#Shorts\s*$", re.I)


def youtube_title(item):
    """Kanca başlığı. Seri öneki ve #Shorts yok."""
    title = str(item.get("title") or "").strip()
    title = _SHORTS_SUFFIX.sub("", title).strip()
    if _SERIES_PREFIX.match(title):
        title = _SERIES_PREFIX.sub("", title).strip()
    if not title:
        title = "Bunu biliyor muydun?"
    return title[:TITLE_MAX]


def youtube_description(item):
    """Seri adı ve numara (varsa), açıklama, hashtag'ler, #Shorts."""
    parts = []
    series, no = item.get("series"), item.get("series_no")
    if series and no not in (None, ""):
        parts.append(f"{series} #{no}")
        parts.append("")
    cap = str(item.get("caption") or "").strip()
    if cap:
        parts.append(cap)
    tags = " ".join(h for h in (item.get("hashtags") or []) if h)
    if tags:
        if cap:
            parts.append("")
        parts.append(tags)
    parts.append("")
    parts.append("#Shorts")
    return "\n".join(parts)
