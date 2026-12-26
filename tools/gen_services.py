"""ui/services.json -> extension/sites.js + the site list in extension/manifest.json (run after editing the catalogue)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
cat = json.loads((ROOT / "ui" / "services.json").read_text(encoding="utf-8"))

rows = [{k: s[k] for k in ("id", "name", "domains", "page") if k in s} for s in cat["services"]]
(ROOT / "extension" / "sites.js").write_text(
    "// Собрано из ui/services.json (tools/gen_services.py), руками не править.\n"
    "const YTDL_SITES = [\n" + ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in rows) + "\n];\n"
    """function ytdlService(url) {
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
""", encoding="utf-8", newline="\n")

mf = ROOT / "extension" / "manifest.json"
m = json.loads(mf.read_text(encoding="utf-8"))
m["content_scripts"][0]["matches"] = [f"https://*.{d}/*" for r in rows if "page" in r for d in r["domains"]]
m["content_scripts"][0]["js"] = ["sites.js", "content.js"]
mf.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
apk = ROOT.parent / "yt-downloader-android" / "app" / "src" / "main" / "assets" / "services.json"
if apk.parent.exists():
    apk.write_bytes((ROOT / "ui" / "services.json").read_bytes())
print(len(rows), "services,", len(m["content_scripts"][0]["matches"]), "site patterns")
