// Telegram webhook + zamanlayıcı -> GitHub Actions workflow_dispatch. Bağımlılık yok.
// Sırlar (wrangler secret): TG_TOKEN, TG_CHAT_ID (isteğe bağlı), GH_TOKEN, WEBHOOK_SECRET.

const ACK = "🛠 Tamam, birkaç dakika içinde 1 video üretiyorum.";
const FAIL = "⚠️ GitHub tetiklenemedi, sonra tekrar denerim.";
const seen = new Map();   // çok hafif tekrar önleme (isolate ömrü kadar): update_id -> zaman

// Actions'ı tetikler; 204 = başarı. Hata durumunda yalnızca durum kodunu günlükler (token yok).
async function dispatch(env, inputs) {
  const repo = env.GITHUB_REPO, wf = env.GITHUB_WORKFLOW;
  try {
    const r = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${wf}/dispatches`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GH_TOKEN}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "fabrika-telegram-dispatch",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ ref: env.GITHUB_REF || "main", inputs }),
    });
    if (r.status !== 204) console.log("github dispatch hata:", r.status);
    return r.status === 204;
  } catch (e) {
    console.log("github dispatch istisna:", e.name);
    return false;
  }
}

// Aynı concurrency grubunda kuyruktaki ikinci çalışma, bekleyen /uret tetiklemesini düşürebilir.
// Cron, zaten çalışan veya kuyruktaki bir fabrika işi varken tetiklemez.
async function busy(env) {
  const repo = env.GITHUB_REPO, wf = env.GITHUB_WORKFLOW;
  const headers = {
    Authorization: `Bearer ${env.GH_TOKEN}`,
    Accept: "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "fabrika-telegram-dispatch",
  };
  try {
    for (const status of ["in_progress", "queued"]) {
      const r = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${wf}/runs?status=${status}&per_page=1`, { headers });
      if (!r.ok) { console.log("github runs hata:", r.status); return false; }
      const j = await r.json();
      if ((j.total_count || 0) > 0) return true;
    }
  } catch (e) {
    console.log("github runs istisna:", e.name);
    return false;
  }
  return false;
}

async function send(env, chatId, text) {
  try {
    const r = await fetch(`https://api.telegram.org/bot${env.TG_TOKEN}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: chatId, text }),
    });
    if (!r.ok) console.log("telegram sendMessage hata:", r.status);
    return r.ok;
  } catch (e) {
    console.log("telegram sendMessage istisna:", e.name);
    return false;
  }
}

// Update'in geldiği sohbet: mesaj, kanal gönderisi ya da callback'in bağlı olduğu mesaj.
function chatOf(u) {
  const m = u.message || u.callback_query?.message;
  return m?.chat;
}

function isUret(u) {
  const t = (u.message?.text || "").trim();
  if (!t.startsWith("/")) return false;
  const cmd = t.split(/\s+/)[0].slice(1).split("@")[0].toLowerCase();
  return cmd === "uret" || cmd === "üret";
}

async function onTelegram(request, env, ctx) {
  if (!env.WEBHOOK_SECRET || request.headers.get("X-Telegram-Bot-Api-Secret-Token") !== env.WEBHOOK_SECRET) {
    return new Response("forbidden", { status: 403 });
  }
  let u;
  try { u = await request.json(); } catch { return new Response("ok"); }
  const chat = chatOf(u);
  if (!chat) return new Response("ok");
  if (env.TG_CHAT_ID) {
    if (String(chat.id) !== String(env.TG_CHAT_ID)) return new Response("ok");
  } else if (chat.type !== "private") {
    return new Response("ok");
  }
  if (u.update_id != null) {
    const now = Date.now();
    if (seen.has(u.update_id)) return new Response("ok");
    for (const [k, t] of seen) if (now - t > 600000) seen.delete(k);
    seen.set(u.update_id, now);
  }
  const uret = isUret(u);
  // Telegram'a hızlı 200 dönmek için işi arka plana bırak; ack hemen, Actions'ı beklemeden.
  ctx.waitUntil((async () => {
    if (uret) await send(env, chat.id, ACK);
    const ok = await dispatch(env, { step: "auto", telegram_update: JSON.stringify(u) });
    if (!ok && uret) await send(env, chat.id, FAIL);
  })());
  return new Response("ok");
}

export default {
  async fetch(request, env, ctx) {
    const { pathname } = new URL(request.url);
    if (request.method === "GET" && pathname === "/health") return new Response("ok");
    if (request.method === "POST" && pathname === "/telegram") return onTelegram(request, env, ctx);
    return new Response("not found", { status: 404 });
  },

  // Güvenilir zamanlayıcı: telegram_update olmadan step=auto (kuyruk + yayın + gerekirse üretim).
  async scheduled(event, env, ctx) {
    ctx.waitUntil((async () => {
      if (await busy(env)) { console.log("cron atlandı: fabrika zaten çalışıyor veya kuyrukta"); return; }
      await dispatch(env, { step: "auto" });
    })());
  },
};
