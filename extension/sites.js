// Сайты, ссылки с которых принимает программа (тот же список, что SITES в yt_downloader.py).
const YTDL_SITES = ["youtube.com", "youtu.be", "vk.com", "vk.ru", "vkvideo.ru", "rutube.ru", "ok.ru", "dzen.ru", "vimeo.com",
  "tiktok.com", "soundcloud.com", "dailymotion.com", "twitch.tv", "x.com", "twitter.com", "instagram.com",
  "facebook.com", "fb.watch", "bandcamp.com", "reddit.com", "bilibili.com", "music.yandex.ru", "pinterest.com"];
function ytdlSupported(url) {
  try {
    const u = new URL(url);
    if (!/^https?:$/.test(u.protocol)) return false;
    const h = u.hostname.toLowerCase();
    return YTDL_SITES.some((s) => h === s || h.endsWith("." + s));
  } catch (e) { return false; }
}
