// Собрано из ui/services.json (tools/gen_services.py), руками не править.
const YTDL_SITES = [
  {"id": "vk", "name": "VK Видео", "domains": ["vk.com", "vk.ru", "vkvideo.ru"], "page": "^/(video|clip)-?\\d+_\\d+|[?&]z=(video|clip)-?\\d+_\\d+"},
  {"id": "rutube", "name": "Rutube", "domains": ["rutube.ru"], "page": "^/(video|shorts)/[0-9a-f]{20,}"},
  {"id": "ok", "name": "Одноклассники", "domains": ["ok.ru", "odnoklassniki.ru"], "page": "^/video/\\d+"},
  {"id": "dzen", "name": "Дзен", "domains": ["dzen.ru", "zen.yandex.ru"], "page": "^/(video/watch|shorts)/"},
  {"id": "mailru", "name": "Mail.ru Видео", "domains": ["my.mail.ru"], "page": "/video/"},
  {"id": "yamusic", "name": "Яндекс Музыка", "domains": ["music.yandex.ru", "music.yandex.com"]},
  {"id": "yadisk", "name": "Яндекс Диск", "domains": ["disk.yandex.ru", "disk.360.yandex.ru", "disk.yandex.com", "yadi.sk"]},
  {"id": "smotrim", "name": "Смотрим", "domains": ["smotrim.ru"]},
  {"id": "1tv", "name": "Первый канал", "domains": ["1tv.ru", "1tv.com"]},
  {"id": "ntv", "name": "НТВ", "domains": ["ntv.ru"], "page": "^/(video|novosti)/"},
  {"id": "matchtv", "name": "Матч ТВ", "domains": ["matchtv.ru"], "page": "\\d{5,}"},
  {"id": "tvigle", "name": "Tvigle", "domains": ["tvigle.ru"]},
  {"id": "coub", "name": "Coub", "domains": ["coub.com"], "page": "^/view/"},
  {"id": "telegram", "name": "Telegram", "domains": ["t.me", "telegram.me"]},
  {"id": "boosty", "name": "Boosty", "domains": ["boosty.to"], "page": "/posts/"},
  {"id": "vkplay", "name": "VK Play Live", "domains": ["vkplay.live", "live.vkplay.ru", "live.vkvideo.ru"]},
  {"id": "goodgame", "name": "GoodGame", "domains": ["goodgame.ru"]},
  {"id": "youtube", "name": "YouTube", "domains": ["youtube.com", "youtu.be", "youtube-nocookie.com"], "page": "^/(watch|shorts/)"},
  {"id": "tiktok", "name": "TikTok", "domains": ["tiktok.com"], "page": "/video/\\d+"},
  {"id": "instagram", "name": "Instagram", "domains": ["instagram.com"], "page": "^/([^/]+/)?(p|reel|reels|tv)/[\\w-]+"},
  {"id": "facebook", "name": "Facebook", "domains": ["facebook.com", "fb.watch", "fb.com"], "page": "/(watch|reel|videos)/|[?&]v=\\d+"},
  {"id": "x", "name": "X (Twitter)", "domains": ["x.com", "twitter.com"], "page": "/status/\\d+"},
  {"id": "reddit", "name": "Reddit", "domains": ["reddit.com", "redd.it"], "page": "/comments/"},
  {"id": "bluesky", "name": "Bluesky", "domains": ["bsky.app"], "page": "/post/"},
  {"id": "twitch", "name": "Twitch", "domains": ["twitch.tv"], "page": "^/videos/\\d+|/clip/"},
  {"id": "kick", "name": "Kick", "domains": ["kick.com"], "page": "/(clips|videos)/|[?&]clip="},
  {"id": "vimeo", "name": "Vimeo", "domains": ["vimeo.com"], "page": "^/(channels/[^/]+/)?\\d+"},
  {"id": "dailymotion", "name": "Dailymotion", "domains": ["dailymotion.com", "dai.ly"], "page": "^/video/"},
  {"id": "bilibili", "name": "Bilibili", "domains": ["bilibili.com", "b23.tv", "bilibili.tv"], "page": "^/video/"},
  {"id": "niconico", "name": "Niconico", "domains": ["nicovideo.jp", "nico.ms"], "page": "^/watch/"},
  {"id": "rumble", "name": "Rumble", "domains": ["rumble.com"], "page": "^/v[0-9a-z]+-"},
  {"id": "odysee", "name": "Odysee", "domains": ["odysee.com", "lbry.tv"], "page": "^/@[^/]+/.+"},
  {"id": "pinterest", "name": "Pinterest", "domains": ["pinterest.com", "pin.it", "pinterest.ru", "pinterest.co.uk", "pinterest.de", "pinterest.fr"], "page": "^/pin/"},
  {"id": "tumblr", "name": "Tumblr", "domains": ["tumblr.com"], "page": "/\\d{9,}"},
  {"id": "linkedin", "name": "LinkedIn", "domains": ["linkedin.com"]},
  {"id": "snapchat", "name": "Snapchat", "domains": ["snapchat.com"]},
  {"id": "likee", "name": "Likee", "domains": ["likee.video", "likee.com"]},
  {"id": "weibo", "name": "Weibo", "domains": ["weibo.com", "weibo.cn"]},
  {"id": "douyin", "name": "Douyin", "domains": ["douyin.com"]},
  {"id": "9gag", "name": "9GAG", "domains": ["9gag.com"], "page": "^/gag/"},
  {"id": "imgur", "name": "Imgur", "domains": ["imgur.com"]},
  {"id": "streamable", "name": "Streamable", "domains": ["streamable.com"], "page": "^/[a-z0-9]{4,}$"},
  {"id": "ted", "name": "TED", "domains": ["ted.com"], "page": "^/talks/."},
  {"id": "archive", "name": "Archive.org", "domains": ["archive.org"], "page": "^/details/."},
  {"id": "loom", "name": "Loom", "domains": ["loom.com"], "page": "^/share/"},
  {"id": "medal", "name": "Medal.tv", "domains": ["medal.tv"], "page": "/clips/"},
  {"id": "steam", "name": "Steam", "domains": ["steampowered.com", "steamcommunity.com"]},
  {"id": "newgrounds", "name": "Newgrounds", "domains": ["newgrounds.com"]},
  {"id": "flickr", "name": "Flickr", "domains": ["flickr.com"]},
  {"id": "bbc", "name": "BBC", "domains": ["bbc.co.uk", "bbc.com"]},
  {"id": "cnn", "name": "CNN", "domains": ["cnn.com"]},
  {"id": "dropbox", "name": "Dropbox", "domains": ["dropbox.com"]},
  {"id": "gdrive", "name": "Google Drive", "domains": ["drive.google.com"]},
  {"id": "soundcloud", "name": "SoundCloud", "domains": ["soundcloud.com"], "page": "^/(?!you|discover|search|stream|upload|settings)[^/]+/(?!sets$|likes$|tracks$|albums$|reposts$)[^/]+"},
  {"id": "bandcamp", "name": "Bandcamp", "domains": ["bandcamp.com"], "page": "^/(track|album)/"},
  {"id": "mixcloud", "name": "Mixcloud", "domains": ["mixcloud.com"], "page": "^/(?!discover|live)[^/]+/[^/]+/"},
  {"id": "audiomack", "name": "Audiomack", "domains": ["audiomack.com"]},
  {"id": "applepod", "name": "Apple Podcasts", "domains": ["podcasts.apple.com"], "page": "[?&]i=\\d+"},
  {"id": "audius", "name": "Audius", "domains": ["audius.co"], "page": "^/[^/]+/[^/]+"},
  {"id": "hearthis", "name": "HearThis", "domains": ["hearthis.at"], "page": "^/[^/]+/[^/]+"},
  {"id": "jamendo", "name": "Jamendo", "domains": ["jamendo.com"], "page": "^/track/"},
  {"id": "clyp", "name": "Clyp", "domains": ["clyp.it"]}
];
function ytdlService(url) {
  try {
    const u = new URL(url), h = u.hostname.toLowerCase();
    if (!/^https?:$/.test(u.protocol)) return null;
    return YTDL_SITES.find((s) => s.domains.some((d) => h === d || h.endsWith("." + d))) || null;
  } catch (e) { return null; }
}
// Страница одного видео/трека (а не лента): только там адрес можно отправить в программу.
function ytdlIsVideoPage(url) {
  const s = ytdlService(url);
  if (!s || !s.page) return false;
  const u = new URL(url);
  return new RegExp(s.page).test(u.pathname) || (!!u.search && new RegExp(s.page).test(u.search));
}
const YTDL_ERR = {
  offline: "Запустите программу YouTube Downloader", drm: "Сервис защищён от копирования",
  service_off: "Этот сервис выключен в программе", unknown_site: "Сайта нет в списке: включите в программе «Любые другие сайты»",
  window: "Откройте окно программы", bad_url: "Это не ссылка на видео",
};
const ytdlErr = (r) => YTDL_ERR[(r && r.error) || "offline"] || "Не получилось";
