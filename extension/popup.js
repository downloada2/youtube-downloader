const $ = (s) => document.querySelector(s);
const state = $("#state"), st = $("#st");

chrome.runtime.sendMessage({ type: "ping" }, (r) => {
  if (r && r.ok) { state.textContent = "Программа запущена ✓"; state.className = "ok"; }
  else { state.textContent = "Программа не запущена — откройте YouTube Downloader"; state.className = "bad"; }
});

document.querySelectorAll("button").forEach((b) => b.addEventListener("click", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const url = tab && tab.url || "";
  if (!/^https?:/.test(url)) {
    st.textContent = "Откройте страницу видео: YouTube, VK, Rutube, TikTok…"; st.className = "bad"; return;
  }
  chrome.runtime.sendMessage({ type: "download", url, mode: b.dataset.m }, (r) => {
    const ok = r && r.ok;
    st.textContent = ok ? "Отправлено в программу ✓" : ytdlErr(r); st.className = ok ? "ok" : "bad";
  });
}));
