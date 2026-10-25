import json, os, anthropic

client = anthropic.Anthropic()  # ANTHROPIC_API_KEY ortam değişkeni
MODEL = os.environ.get("FABRIKA_MODEL", "claude-sonnet-5-5")


def make_idea(ch, history):
    prompt = f"""Kısa dikey video için içerik üret.
Niş: {ch['niche']}
Dil: {ch['language']}   Ton: {ch['tone']}
Süre: {ch['video']['duration_sec']} sn   Görsel stil: {ch['video']['style']}
Daha önce kullanılan başlıklar (tekrar etme): {history}

Sadece JSON döndür:
{{"title": "...", "script": "seslendirme metni, ilk cümle güçlü hook",
  "visual_prompt": "AI video modeli için İngilizce sahne tarifi",
  "caption": "...", "hashtags": ["#..."]}}
Gerçek dışı/uydurma bilgi verme; emin olmadığın rakamı yazma."""
    r = client.messages.create(model=MODEL, max_tokens=1200,
                               messages=[{"role": "user", "content": prompt}])
    text = r.content[0].text.strip().removeprefix("```json").removesuffix("```").strip()
    return json.loads(text)
