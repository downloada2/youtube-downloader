"""Probe every service of ui/services.json with real links (yt-dlp's own test URLs) -> docs/services-status.md

    python tools/check_services.py [id ...]     # all or only the given services

Only metadata is fetched; a service is "ok" when at least one link resolves to a downloadable format.
Results depend on the network the script runs from (GitHub's servers are abroad: Russian sites differ).
"""
import concurrent.futures as cf
import datetime
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import yt_dlp  # noqa: E402
import yt_dlp.extractor as ex  # noqa: E402

import yt_downloader as core  # noqa: E402

LABEL = {"ok": "работает", "login": "нужен вход", "geo": "недоступен в этой стране", "network": "нет связи с сайтом",
         "gone": "тестовые ссылки удалены", "rate": "ограничил частоту", "drm": "защищён", "unknown": "ошибка", "noaudio": "без звука", "live": "нет эфира", "nomedia": "видео не найдено", "blocked": "сайт отклонил запрос", "outdated": "сайт изменился", "disk": "диск"}


def test_urls(ie_names, n=6):
    out = []
    for name in ie_names:
        try:
            tests = list(ex.get_info_extractor(name)().get_testcases(include_onlymatching=True))
        except Exception:  # noqa: BLE001
            continue
        tests.sort(key=lambda t: bool(t.get("only_matching")) + 2 * bool(t.get("skip")))
        out += [t["url"] for t in tests if t["url"].startswith("http")][:n]
    return out


def probe(s):
    last = ("unknown", "no test links")
    for url in s.get("test") or test_urls(s["ie"]):
        try:
            info = core.run_ydl(url, {"quiet": True, "no_warnings": True, "noprogress": True, "skip_download": True,
                                      "socket_timeout": 15, "retries": 1, "extractor_retries": 1, "noplaylist": True,
                                      "playlist_items": "1", "logger": Quiet()}, False)
            e = next(iter(info.get("entries") or []), None) if info.get("_type") == "playlist" else info
            if e and (e.get("formats") or e.get("url")):
                return s, "ok", url
            last = ("unknown", "no formats")
        except Exception as err:  # noqa: BLE001
            msg = core.ANSI.sub("", str(err)).replace("ERROR: ", "")
            code = core.explain(msg)
            if last[0] in ("unknown", "gone") or code not in ("unknown", "gone"):
                last = (code, msg)
    return s, last[0], re.sub(r"\s+", " ", last[1])[:160]


class Quiet:
    def debug(self, m): pass
    info = warning = error = debug


def main():
    want = set(sys.argv[1:])
    svc = [s for s in core.SERVICES if not want or s["id"] in want]
    with cf.ThreadPoolExecutor(8) as pool:
        res = list(pool.map(probe, svc))
    for s, code, note in res:
        print(f"{code:8} {s['id']:12} {note}")
    ok = sum(c == "ok" for _, c, _ in res)
    print(f"\n{ok}/{len(res)} ok")
    if want:
        return
    names = {"ru": "Российские", "world": "Зарубежные", "music": "Музыка и подкасты"}
    md = [f"# Проверка сервисов\n\n{datetime.date.today()}, yt-dlp {yt_dlp.version.__version__}: работает {ok} из {len(res)}.\n",
          "Проверяется получение ссылки на файл по тестовым адресам yt-dlp. Результат зависит от сети, из которой идёт проверка.\n"]
    for g, title in names.items():
        md += [f"\n## {title}\n", "| Сервис | Результат |", "|---|---|"]
        md += [f"| {s['name']} | {LABEL[c]} |" for s, c, _ in res if s["group"] == g]
    (ROOT / "docs" / "services-status.md").write_text("\n".join(md) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
