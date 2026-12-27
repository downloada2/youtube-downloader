const BASE = "http://127.0.0.1:47653";

async function call(path, body) {
  try {
    const r = await fetch(BASE + path, body ? {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    } : {});
    return await r.json();
  } catch (e) {
    return { ok: false, error: "offline" };
  }
}

chrome.runtime.onMessage.addListener((msg, _sender, send) => {
  // Программа до 3.4.1 отвечает на ping отказом (Chrome не шлёт Origin), но раз ответила, значит запущена.
  if (msg.type === "ping") call("/ping").then((r) => send(r.error === "offline" ? r : { ...r, ok: true }));
  else if (msg.type === "download") call("/download", { url: msg.url, mode: msg.mode }).then(send);
  else return false;
  return true;
});

// Правый клик по ссылке или странице любого сайта: «Скачать MP3 / MP4». Подходит ли сайт, решает программа.
const ANY = ["http://*/*", "https://*/*"];
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    for (const [id, title] of [["audio", "Скачать MP3"], ["video", "Скачать MP4"]]) {
      chrome.contextMenus.create({ id: "link-" + id, title, contexts: ["link"], targetUrlPatterns: ANY });
      chrome.contextMenus.create({ id: "page-" + id, title, contexts: ["page", "video", "audio"], documentUrlPatterns: ANY });
    }
  });
});
chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  const url = info.menuItemId.startsWith("link-") ? info.linkUrl : (tab && tab.url) || info.pageUrl;
  if (!/^https?:/.test(url || "")) return;
  const r = await call("/download", { url, mode: info.menuItemId.endsWith("video") ? "video" : "audio" });
  chrome.action.setBadgeBackgroundColor({ color: r.ok ? "#10b981" : "#ef4444" });
  chrome.action.setBadgeText({ text: r.ok ? "✓" : "!" });
  setTimeout(() => chrome.action.setBadgeText({ text: "" }), 3000);
});
