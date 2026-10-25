"""Fikir/senaryo üretimi. Öncelik: Claude aboneliği (CLAUDE_CODE_OAUTH_TOKEN, `claude -p`).
Token yoksa ANTHROPIC_API_KEY ile SDK'ya düşer."""
import json, os, subprocess


def _ask(prompt):
    if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        cmd = ["claude", "-p", prompt, "--output-format", "text", "--max-turns", "1"]
        if os.environ.get("FABRIKA_MODEL"):
            cmd += ["--model", os.environ["FABRIKA_MODEL"]]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"claude CLI hata: {r.stderr[:500]}")
        return r.stdout
    import anthropic
    r = anthropic.Anthropic().messages.create(
        model=os.environ.get("FABRIKA_MODEL", "claude-sonnet-5-5"), max_tokens=1200,
        messages=[{"role": "user", "content": prompt}])
    return r.content[0].text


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
    text = _ask(prompt)
    return json.loads(text[text.index("{"): text.rindex("}") + 1])
