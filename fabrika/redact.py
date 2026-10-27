"""stdin'deki metinden ortam değişkenlerindeki gizli değerleri siler, son N satırı basar."""
import os, sys
SECRET_HINTS = ("TOKEN", "KEY", "SECRET", "REFRESH")
vals = [v for k, v in os.environ.items() if any(h in k for h in SECRET_HINTS) and len(v) >= 6]
text = sys.stdin.read()
for v in sorted(vals, key=len, reverse=True):
    text = text.replace(v, "***")
print("\n".join(text.splitlines()[-int(sys.argv[1] if len(sys.argv) > 1 else 80):]))
