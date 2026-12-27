"""Video Downloader (ex "YouTube Downloader") for Windows and macOS: audio (MP3) or video (MP4).

One app, one switch - just yt-dlp + ffmpeg, no stem separation. The window is
an Edge WebView2 page (ui/index.html) in the same visual language as AI Music
Splitter; this file is the engine behind it. Every Api attribute that the page
must NOT call is `_`-prefixed (pywebview exposes the rest).
"""
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path


def _app_home() -> Path:
    """Settings folder. Up to 3.3 the app was called YouTube Downloader: take that folder over, once."""
    if os.environ.get("YTDL_HOME"):  # tests
        return Path(os.environ["YTDL_HOME"])
    new, old = Path.home() / "Video Downloader", Path.home() / "YouTube Downloader"
    if new.exists() or not (old / "config.json").is_file():
        return new
    ours = {"config.json", "app.log", "engine", ".webview"}
    if not getattr(sys, "frozen", False) or "--selftest" in sys.argv or any(p.name not in ours for p in old.iterdir()):
        return old
    try:
        old.rename(new)
        return new
    except OSError:  # the old version is still running
        return old


APP_HOME = _app_home()

# A --windowed exe has no stdout/stderr, and yt-dlp writes to them.
if sys.stdout is None or sys.stderr is None:
    try:
        APP_HOME.mkdir(parents=True, exist_ok=True)
        _f = open(APP_HOME / "app.log", "a", encoding="utf-8", buffering=1)
    except OSError:
        _f = open(os.devnull, "w")
    sys.stdout = sys.stdout or _f
    sys.stderr = sys.stderr or _f

ENGINE_DIR = APP_HOME / "engine"


def _load_engine():
    """Use a newer yt-dlp downloaded by the auto-updater (APP_HOME/engine) instead of the bundled one."""
    import importlib.abc
    import zipimport
    try:
        cur = (ENGINE_DIR / "current.txt").read_text(encoding="utf-8").strip()
        zp = ENGINE_DIR / cur
        if "--bundled-engine" in sys.argv or not cur or not zp.is_file():
            raise OSError
    except OSError:
        import yt_dlp as m
        return m

    class _ZipFirst(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name.split(".")[0] not in ("yt_dlp", "yt_dlp_ejs"):  # the JS solver must match its yt-dlp
                return None
            sub = "/".join(name.split(".")[:-1])
            try:
                return zipimport.zipimporter(str(zp) + ("/" + sub + "/" if sub else "")).find_spec(name)
            except Exception:  # noqa: BLE001
                return None

    finder = _ZipFirst()
    sys.meta_path.insert(0, finder)
    try:
        import yt_dlp as m
        import yt_dlp.postprocessor  # noqa: F401 - prove the archive is complete
        return m
    except Exception:  # noqa: BLE001 - broken download: fall back to the bundled engine
        sys.meta_path.remove(finder)
        for k in [k for k in sys.modules if k == "yt_dlp" or k.startswith("yt_dlp.")]:
            del sys.modules[k]
        try:
            (ENGINE_DIR / "current.txt").unlink()
        except OSError:
            pass
        import yt_dlp as m
        return m


yt_dlp = _load_engine()
import yt_dlp.utils  # noqa: E402
from yt_dlp.postprocessor.metadataparser import MetadataParserPP  # noqa: E402

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
TITLE = "Video Downloader"
VERSION = "3.4.1"
REPO = "downloada2/youtube-downloader"
AUDIO_Q = ["320 kbps", "192 kbps", "128 kbps"]
VIDEO_Q = ["best", "1080p", "720p", "480p", "360p"]
AUDIO_FMT = ["mp3", "m4a", "opus", "flac"]
OPT_DEFAULTS = {"fmt": "mp3", "norm": False, "chapters": False, "sponsor": False, "name": "title", "rate": "0",
                "notify": True, "clip": True, "any": True, "folders": False, "login": False}
NAME_TPL = {"title": "%(title).150s", "artist": "%(uploader).60s - %(title).120s", "date": "%(upload_date>%Y-%m-%d)s %(title).140s"}
ANSI = re.compile(r"\x1b\[[0-9;]*m")
# Catalogue of services (ui/services.json) - the single source for the app, extension, web and Android.
_CAT = json.loads((ROOT / "ui" / "services.json").read_text(encoding="utf-8"))
SERVICES, DRM = _CAT["services"], _CAT["drm"]


def _host(url: str) -> str:
    from urllib.parse import urlparse
    try:
        u = urlparse(str(url))
        return (u.hostname or "").lower() if u.scheme in ("http", "https") else ""
    except ValueError:
        return ""


def _match(host: str, domains) -> bool:
    return any(host == d or host.endswith("." + d) for d in domains)


def service_of(url: str):
    """Catalogue entry the link belongs to, or None. The longest matching domain wins (live.vkvideo.ru vs vkvideo.ru)."""
    h = _host(url)
    hits = [(len(d), s) for s in SERVICES for d in s["domains"] if _match(h, [d])]
    return max(hits, key=lambda x: x[0])[1] if hits else None


def supported(url: str) -> bool:
    return service_of(url) is not None


def link_block(url: str, off=(), any_site=True) -> str:
    """'' = the link may be downloaded, otherwise the reason: bad_url / drm / service_off / unknown_site."""
    h = _host(url)
    if not h:
        return "bad_url"
    if _match(h, DRM):
        return "drm"
    s = service_of(url)
    if s:
        return "service_off" if s["id"] in off else ""
    return "" if any_site else "unknown_site"


# yt-dlp error text -> reason the page can explain in plain words. Order matters.
_ERRORS = [
    ("drm", r"\bDRM\b"),
    ("noaudio", r"unable to obtain file audio codec|does not contain any stream|matches no streams"),
    ("geo", r"geo.?restrict|not available (?:in|from) your (?:country|location|region)|blocked .{0,30}in your country|HTTP Error 451"),
    ("rate", r"HTTP Error 429|too many requests|rate.?limit|confirm you.re not a bot"),
    ("live", r"live event will begin|premieres in|is offline|not currently live|is not live"),
    ("login", r"log.?in|sign in|registered users|cookies|authenticat|private|only available for|members.only|subscriber|subscription|"
              r"password|HTTP Error 401|age.restrict|confirm your age|account credentials"),
    ("gone", r"HTTP Error 4(?:04|10)|not exist|no longer|removed|deleted|unavailable|not found|not available|terminated"),
    ("network", r"timed? ?out|connection|getaddrinfo|resolve|reset by peer|SSL|unreachable|Remote end closed|IncompleteRead"),
    ("nomedia", r"no video|Unsupported URL|no media|There.s no|no formats|Requested format"),
    ("blocked", r"HTTP Error 403|Forbidden|Cloudflare"),
    ("outdated", r"Unable to extract|please report this issue|Failed to parse JSON|KeyError|HTTP Error 400|HTTP Error 5\d\d"),
    ("disk", r"No space left|Permission denied|Errno 28|Errno 13"),
]


LOGIN_CODES = ("login", "rate", "blocked")  # worth another try as a signed-in user


def explain(msg: str) -> str:
    return next((code for code, rx in _ERRORS if re.search(rx, msg or "", re.I)), "unknown")


def notify(title: str, text: str):
    """Native 'download finished' notification (best effort, no extra packages)."""
    try:
        if IS_MAC:
            esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')  # noqa: E731
            subprocess.Popen(["osascript", "-e", f'display notification "{esc(text)}" with title "{esc(title)}"'])
        elif IS_WIN:
            x = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "''")  # noqa: E731
            ps = ("[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime] | Out-Null;"
                  "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType=WindowsRuntime] | Out-Null;"
                  "$d = New-Object Windows.Data.Xml.Dom.XmlDocument;"
                  f"$d.LoadXml('<toast><visual><binding template=\"ToastGeneric\"><text>{x(title)}</text><text>{x(text)}</text></binding></visual></toast>');"
                  "$id = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe';"
                  "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show("
                  "(New-Object Windows.UI.Notifications.ToastNotification $d))")
            subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                             creationflags=0x08000000)  # CREATE_NO_WINDOW
    except Exception:  # noqa: BLE001
        pass


def _ffmpeg_duration(self, filepath, fatal=True):
    """ffprobe-free duration (we ship only ffmpeg): parse 'Duration: hh:mm:ss.xx' from `ffmpeg -i`."""
    try:
        exe = self.executable or "ffmpeg"
        r = subprocess.run([exe, "-hide_banner", "-i", str(filepath)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", creationflags=0x08000000 if IS_WIN else 0)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
        if m:
            return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    except Exception:  # noqa: BLE001
        pass
    if fatal:
        raise yt_dlp.utils.PostProcessingError("Unable to determine video duration")
    return None


try:  # SponsorBlock cutting (ModifyChapters) asks ffprobe for the duration
    from yt_dlp.postprocessor.ffmpeg import FFmpegPostProcessor as _FPP
    _FPP._get_real_video_duration = _ffmpeg_duration
except Exception:  # noqa: BLE001
    pass


def ffmpeg_location() -> str:
    if IS_WIN:
        return str(ROOT / "ffmpeg")
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


try:
    # Trimming asks FFmpegFD.available(), which ignores the ffmpeg_location option and looks in PATH only. The yt-dlp
    # command line sets this context variable; a default (not .set) also reaches the download threads.
    import contextvars
    _FPP._ffmpeg_location = contextvars.ContextVar("ffmpeg_location", default=ffmpeg_location())
except Exception:  # noqa: BLE001
    pass


def deno_path() -> str:
    """Bundled Deno: yt-dlp runs YouTube's player code in it. '' = not in this build (yt-dlp then looks in PATH)."""
    exe = "deno.exe" if IS_WIN else "deno"
    p = ROOT / "deno" / exe
    if p.is_file():
        return str(p)
    try:  # running from source: pip install deno
        import deno
        return str(deno.find_deno_bin())
    except Exception:  # noqa: BLE001
        return ""


def default_dir(video: bool) -> Path:
    p = Path.home() / (("Videos" if IS_WIN else "Movies") if video else "Music")
    return p if p.exists() else Path.home() / "Downloads"


def parse_time(t):
    """'1:20' / '01:02:03' / '75' -> seconds, '' -> None."""
    t = (t or "").strip()
    if not t:
        return None
    sec = 0.0
    for part in t.replace(",", ".").split(":"):
        sec = sec * 60 + float(part)
    return sec


def subs_opts(outdir: Path) -> dict:
    """Separate, best-effort pass: subtitles must never break the actual download (YouTube often answers 429)."""
    return {
        "outtmpl": str(outdir / "%(title).150s.%(ext)s"), "noplaylist": True, "quiet": True, "no_warnings": True,
        "noprogress": True, "windowsfilenames": True, "ffmpeg_location": ffmpeg_location(), "skip_download": True,
        "ignoreerrors": True, "writesubtitles": True, "writeautomaticsub": True,
        "subtitleslangs": ["ru", "en", r".*-orig"], "subtitlesformat": "srt/vtt/best",
        "postprocessors": [{"key": "FFmpegSubtitlesConvertor", "format": "srt", "when": "before_dl"}],
    }


def fetch_subs(url, outdir: Path, cookies=()) -> int:
    before = set(outdir.glob("*.srt"))
    try:
        _extract(url, subs_opts(outdir), True, cookies)
    except Exception:  # noqa: BLE001
        pass
    return len(set(outdir.glob("*.srt")) - before)


def build_opts(video: bool, quality: str, outdir: Path, playlist: bool, hook, extra=None) -> dict:
    extra = extra or {}
    name = NAME_TPL.get(extra.get("name"), NAME_TPL["title"])
    o = {
        "outtmpl": str(outdir / f"{name}.%(ext)s"),
        "noplaylist": not playlist,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "progress_hooks": [hook],
        "windowsfilenames": True,
        "ffmpeg_location": ffmpeg_location(),
        "writethumbnail": True,
        "retries": 15, "fragment_retries": 15, "extractor_retries": 3, "file_access_retries": 5,
        "continuedl": True, "socket_timeout": 30,
    }
    try:
        rl = int(extra.get("rate") or 0)  # MB/s, 0 = unlimited
    except (TypeError, ValueError):
        rl = 0
    if rl > 0:
        o["ratelimit"] = rl * 1024 * 1024
    else:
        o["concurrent_fragment_downloads"] = 4  # Rutube, VK, Twitch… serve hundreds of small pieces
    pps = []
    if extra.get("sponsor"):
        # SponsorBlock (YouTube only, other sites just skip it): cut sponsor/intro/self-promo segments.
        cats = ["sponsor", "selfpromo", "interaction", "intro", "outro", "music_offtopic"]
        pps.append({"key": "SponsorBlock", "categories": cats, "when": "after_filter"})
        pps.append({"key": "ModifyChapters", "remove_sponsor_segments": cats, "force_keyframes": False})
    pps.append({"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
    if video:
        h = quality.rstrip("p")
        cap = f"[height<={h}]" if h.isdigit() else ""
        o["format"] = f"bv*{cap}[ext=mp4]+ba[ext=m4a]/bv*{cap}+ba/b{cap}/b"
        o["merge_output_format"] = "mp4"
    else:
        fmt = extra.get("fmt") if extra.get("fmt") in AUDIO_FMT else "mp3"
        # No separate audio track: a small muxed file has the same sound, no need to fetch 1080p.
        small = "bestaudio/best[height<=480][acodec!=?none]/best[acodec!=?none]/best"
        o["format"] = "bestaudio[ext=m4a]/" + small if fmt == "m4a" else small
        pps.append({"key": "FFmpegExtractAudio", "preferredcodec": fmt,
                    "preferredquality": "0" if fmt == "flac" else quality.split()[0]})
        if extra.get("norm"):
            # EBU R128 loudness so tracks from different videos play at the same volume.
            o["postprocessor_args"] = {"extractaudio": ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000"]}
    # "Artist - Song" titles -> proper artist/title tags; otherwise the channel name is the artist.
    pps.append({"key": "MetadataParser", "when": "post_process",
                "actions": [(MetadataParserPP.interpretter, "title",
                             r"^(?P<artist>[^-\u2013\u2014]+?) [-\u2013\u2014] (?P<title>.+)$")]})
    pps.append({"key": "FFmpegMetadata", "add_metadata": True})
    pps.append({"key": "EmbedThumbnail", "already_have_thumbnail": False})
    a, b = parse_time(extra.get("start")), parse_time(extra.get("end"))
    if a is not None or b is not None:
        o["download_ranges"] = yt_dlp.utils.download_range_func(None, [(a or 0, b if b is not None else float("inf"))])
        o["force_keyframes_at_cuts"] = True
        o["outtmpl"] = str(outdir / "%(title).140s (%(section_start)d-%(section_end)d).%(ext)s")
    elif extra.get("chapters"):
        # Album/mix with chapters -> one file per chapter in a folder named after the video
        # (the whole file is kept as well, the split runs after tags + cover are embedded).
        pps.append({"key": "FFmpegSplitChapters", "force_keyframes": False})
        o["outtmpl"] = {"default": o["outtmpl"],
                        "chapter": str(outdir / "%(title).100s" / "%(section_number)02d - %(section_title).120s.%(ext)s")}
    o["postprocessors"] = pps
    return o


def _extract(url, opts, download=True, cookies=()):
    exe = "js_runtimes" not in opts and deno_path()
    if exe:
        opts = {**opts, "js_runtimes": {"deno": {"path": exe}}}
    with yt_dlp.YoutubeDL(opts) as y:
        for c in cookies:
            y.cookiejar.set_cookie(c)
        return y.extract_info(url, download=download)


def _run_once(url, opts, download, cookies=()):
    """extract_info; sites that turn away non-browsers get a second try that looks like Chrome (curl_cffi)."""
    try:
        return _extract(url, opts, download, cookies)
    except yt_dlp.utils.DownloadCancelled:
        raise
    except Exception as ex0:  # noqa: BLE001
        first = ex0
        if explain(str(first)) not in ("blocked", "network"):
            raise
        try:
            import curl_cffi  # noqa: F401
            from yt_dlp.networking.impersonate import ImpersonateTarget
        except ImportError:  # not in this build
            raise first from None
        for target in ("chrome", "safari"):
            try:
                return _extract(url, {**opts, "impersonate": ImpersonateTarget.from_str(target)}, download, cookies)
            except yt_dlp.utils.DownloadCancelled:
                raise
            except Exception as ex:  # noqa: BLE001
                first = ex
                if explain(str(ex)) not in ("blocked", "network"):
                    break
        raise first


def run_ydl(url, opts, download=True, login=None):
    """Anonymous first. Only when the site refuses, and the user has signed in to sites in this app
    (login() -> cookies), try once more with those cookies."""
    if (service_of(url) or {}).get("id") == "bilibili":
        opts = {**opts, "http_chunk_size": 5 << 20}  # its CDN answers 403 to a request for the whole file
    try:
        return _run_once(url, opts, download)
    except yt_dlp.utils.DownloadCancelled:
        raise
    except Exception as ex:  # noqa: BLE001
        cookies = login() if login and explain(str(ex)) in LOGIN_CODES else ()
        if not cookies:
            raise
    return _run_once(url, opts, download, cookies)


def _cut_local(path, a, b, video):
    """Cut a finished file (used when ffmpeg can't cut the site's stream on the fly). Returns the new path."""
    src = Path(path)
    out = src.with_name(f"{src.stem} ({int(a or 0)}-{int(b) if b is not None else 'end'}){src.suffix}")
    exe = str(Path(ffmpeg_location()) / "ffmpeg.exe") if IS_WIN and Path(ffmpeg_location()).is_dir() else ffmpeg_location()
    cmd = [exe, "-y", "-v", "error", "-ss", str(a or 0)] + (["-to", str(b)] if b is not None else []) + ["-i", str(src)]
    # audio: exact enough with stream copy; video: re-encode, a copy would start at the previous keyframe
    cmd += (["-map", "0:V:0", "-map", "0:a?", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-c:a", "aac", "-b:a", "192k"]
            if video else ["-map", "0:a", "-map", "0:v?", "-c", "copy"])
    r = subprocess.run(cmd + [str(out)], capture_output=True, creationflags=0x08000000 if IS_WIN else 0)
    if r.returncode or not out.exists() or not out.stat().st_size:
        out.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg cut failed: " + r.stderr.decode("utf-8", "replace")[-200:])
    src.unlink(missing_ok=True)
    return str(out)


def _clipboard_text() -> str:
    """Plain OS clipboard read (the WebView can't without a permission prompt)."""
    if not IS_WIN:
        return subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=3).stdout
    import ctypes
    from ctypes import wintypes
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    u32.GetClipboardData.argtypes = [wintypes.UINT]
    u32.GetClipboardData.restype = wintypes.HANDLE
    k32.GlobalLock.argtypes = [wintypes.HANDLE]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalUnlock.argtypes = [wintypes.HANDLE]
    if not u32.OpenClipboard(None):
        return ""
    try:
        h = u32.GetClipboardData(13)  # CF_UNICODETEXT
        if not h:
            return ""
        p = k32.GlobalLock(h)
        try:
            return ctypes.wstring_at(p) or ""
        finally:
            k32.GlobalUnlock(h)
    finally:
        u32.CloseClipboard()


def _tag_chapter(path, title, n, total, album):
    """A split chapter inherits the whole video's tags: give it its own title, track number and album."""
    try:
        import mutagen
        m = mutagen.File(path, easy=True)
        if m is None:
            return
        if m.tags is None:
            m.add_tags()
        if title:
            m["title"] = title
        m["tracknumber"] = f"{n}/{total}"
        if album:
            m["album"] = album
        m.save()
    except Exception:  # noqa: BLE001 - tags are a nicety
        pass


def _entries(info):
    """Yield (title, filepath) for a finished single video or playlist."""
    if not info:
        return
    items = info.get("entries") or [info]
    for e in items:
        if not e:
            continue
        rd = e.get("requested_downloads") or []
        path = (rd[0].get("filepath") if rd else None) or e.get("filepath")
        yield e.get("title") or "", path


class Api:
    def __init__(self):
        self._window = None
        self._login_win = None
        self._lock = threading.Lock()
        self._cfg_path = APP_HOME / "config.json"
        self._cfg = {}
        try:
            self._cfg = json.loads(self._cfg_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        self._history = list(self._cfg.get("history", []))
        self._exit_ok = False
        self._init_jobs()
        self._update = None
        self._upd_state = {}

    def _init_jobs(self):
        self._job = {"state": "idle"}
        self._cancel = False
        self._queue = []
        self._events = []
        self._worker = None

    # ---- config
    def _save(self):
        try:
            APP_HOME.mkdir(parents=True, exist_ok=True)
            self._cfg["history"] = self._history[:40]
            self._cfg_path.write_text(json.dumps(self._cfg, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def get_state(self):
        return {
            "theme": self._cfg.get("theme", "night"),
            "mode": self._cfg.get("mode", "audio"),
            "dirs": {
                "audio": self._cfg.get("dir_audio") or str(default_dir(False)),
                "video": self._cfg.get("dir_video") or str(default_dir(True)),
            },
            "history": [h for h in self._history if Path(h["path"]).exists()],
            "version": VERSION, "platform": "mac" if IS_MAC else "win", "lang": self._cfg.get("lang", ""),
            "subs": bool(self._cfg.get("subs")), "engine": yt_dlp.version.__version__,
            "audio_q": AUDIO_Q, "video_q": VIDEO_Q, "audio_fmt": AUDIO_FMT,
            "opts": {k: self._cfg.get("opt_" + k, d) for k, d in OPT_DEFAULTS.items()},
            "services": [{k: s.get(k) for k in ("id", "name", "group", "domains", "audio", "state")} for s in SERVICES],
            "off": self._off(),
        }

    def set_opt(self, key, value):
        if key in OPT_DEFAULTS:
            d = OPT_DEFAULTS[key]
            self._cfg["opt_" + key] = bool(value) if isinstance(d, bool) else str(value)[:20]
            self._save()

    # ---- services
    def _off(self):
        return [x for x in self._cfg.get("services_off", []) if isinstance(x, str)]

    def _block(self, url):
        return link_block(url, self._off(), bool(self._cfg.get("opt_any", True)))

    def set_service(self, sid, on):
        if not any(s["id"] == sid for s in SERVICES):
            return self._off()
        off = [x for x in self._off() if x != sid]
        self._cfg["services_off"] = off if on else off + [sid]
        self._save()
        return self._off()

    # ---- signing in to sites (off by default): the site's own page in a window of this app
    def _login_cookies(self):
        """Cookies the sites left in this app's own window profile. Nothing is read from Chrome & co., nothing is written to disk here."""
        if not self._cfg.get("opt_login") or not self._window:
            return []
        import http.cookiejar
        try:
            if IS_WIN:
                b = self._window.native.browser
                url, b.url = b.url, ""  # "" = every site of the profile, not just the page this window shows
                try:
                    raw = self._window.get_cookies()
                finally:
                    b.url = url
            else:
                raw = self._window.get_cookies()
        except Exception:  # noqa: BLE001
            return []
        out = []
        for sc in raw or []:
            for name, m in sc.items():
                d = m["domain"] or ""
                if not d or not name:
                    continue
                out.append(http.cookiejar.Cookie(0, name, m.value, None, False, d, True, d.startswith("."), m["path"] or "/", True,
                                                 bool(m["secure"]), None, True, None, None, {}))
        return out

    def login(self, url):
        """Open the site in a separate window (no access to this app's functions) so that the user can sign in there."""
        url = str(url or "").strip()
        if not _host(url) or _match(_host(url), DRM):
            return {"ok": False, "error": "bad_url"}
        self.set_opt("login", True)
        if self._login_win:
            self._login_win.load_url(url)
            return {"ok": True}
        import webview
        w = webview.create_window(f"{_host(url)} - {TITLE}", url=url, width=1000, height=680, min_size=(480, 480),
                                  **({"x": 80, "y": 40} if IS_WIN else {}))
        self._login_win = w

        def loaded():
            try:  # always show whose page this is
                w.set_title(f"{_host(w.get_current_url() or '')} - {TITLE}")
            except Exception:  # noqa: BLE001
                pass

        def closed():
            self._login_win = None
            if not self._exit_ok:
                threading.Thread(target=lambda: self._window.evaluate_js("window.loginDone && window.loginDone()"), daemon=True).start()

        w.events.loaded += loaded
        w.events.closed += closed
        return {"ok": True}

    def logout(self):
        """Forget every site the user signed in to."""
        if self._login_win:
            self._login_win.destroy()
        self._window.clear_cookies()
        self.set_opt("login", False)
        return {"ok": True}

    def probe(self, url):
        """What is behind the link: title, author, duration, cover, heights - without downloading."""
        url = str(url or "").strip()
        svc = service_of(url) or {}
        base = {"url": url, "service": svc.get("name", ""), "audio": bool(svc.get("audio"))}
        why = self._block(url)
        if why:
            return {**base, "error": why, "id": svc.get("id", "")}
        # The card must be quick: YouTube answers without Deno (5 s less). Low heights or an error = ask again with it.
        fast = {"js_runtimes": {}} if svc.get("id") == "youtube" else {}
        for last in (False, True):
            try:
                info = run_ydl(url, {**fast, "quiet": True, "no_warnings": True, "noprogress": True, "skip_download": True,
                                     "extract_flat": "in_playlist", "noplaylist": True, "playlistend": 200,
                                     "socket_timeout": 15, "extractor_retries": 1}, False, self._login_cookies)
                if fast and not last and (info or {}).get("formats") and max(f.get("height") or 0 for f in info["formats"]) <= 360:
                    fast = {}
                    continue
                break
            except Exception as ex:  # noqa: BLE001
                msg = ANSI.sub("", str(ex)).replace("ERROR: ", "").strip()
                code = explain(msg)
                if fast and not last:
                    fast = {}
                    continue
                if last or code not in ("unknown", "network"):
                    return {**base, "error": code, "detail": msg[:400] or repr(ex)[:400]}
        info = info or {}
        count = 0
        if info.get("_type") == "playlist":
            entries = [e for e in info.get("entries") or [] if e]
            count = len(entries)
            if count == 1:
                info = {**info, **{k: v for k, v in entries[0].items() if v}}
        fm = info.get("formats") or []
        thumbs = info.get("thumbnails") or []
        thumb = info.get("thumbnail") or (thumbs[-1].get("url") if thumbs else "") or ""
        return {**base, "title": info.get("title") or "", "author": info.get("uploader") or info.get("channel") or "",
                "duration": info.get("duration") or 0, "count": count, "live": bool(info.get("is_live")),
                "thumb": thumb if str(thumb).startswith("http") else "",
                "heights": sorted({int(f["height"]) for f in fm if f.get("height") and f.get("vcodec") != "none"})}

    def search(self, query, n=12):
        """Search YouTube by words -> [{id, url, title, channel, duration}] (flat, no download)."""
        q = str(query or "").strip()[:200]
        if not q:
            return []
        try:
            with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "extract_flat": "in_playlist",
                                   "skip_download": True}) as y:
                info = y.extract_info(f"ytsearch{int(n)}:{q}", download=False)
        except Exception as ex:  # noqa: BLE001
            return {"error": ANSI.sub("", str(ex)).replace("ERROR: ", "")[:200]}
        out = []
        for e in (info or {}).get("entries") or []:
            if not e or not e.get("id"):
                continue
            out.append({"id": e["id"], "url": f"https://www.youtube.com/watch?v={e['id']}",
                        "title": e.get("title") or "", "channel": e.get("channel") or e.get("uploader") or "",
                        "duration": e.get("duration") or 0})
        return out

    def set_theme(self, theme):
        self._cfg["theme"] = "classic" if theme == "classic" else "night"
        self._save()

    def set_lang(self, lang):
        self._cfg["lang"] = "en" if lang == "en" else "ru"
        self._save()

    def set_subs(self, on):
        self._cfg["subs"] = bool(on)
        self._save()

    def check_update(self):
        """Newer release of this app on GitHub -> {"version", "url"}; also refreshes yt-dlp in the background."""
        if self._update is None:
            self._update = {}
            threading.Thread(target=self._bg_updates, daemon=True).start()
        return self._update

    def _bg_updates(self):
        try:
            rel = _gh_json(f"https://api.github.com/repos/{REPO}/releases/latest")
            tag = (rel.get("tag_name") or "").lstrip("v")
            if _vtuple(tag) > _vtuple(VERSION):
                want = "Setup-Windows.exe" if IS_WIN else ("AppleSilicon.dmg" if platform.machine() == "arm64" else "Intel.dmg")
                asset = next((a for a in rel.get("assets", []) if a.get("name", "").endswith(want)), None)
                self._update = {"version": tag, "url": rel.get("html_url") or f"https://github.com/{REPO}/releases/latest",
                                "asset": asset.get("browser_download_url") if asset else "",
                                "size": asset.get("size", 0) if asset else 0}
        except Exception:  # noqa: BLE001 - offline, rate limit: just skip
            pass
        update_engine()

    def install_update(self):
        """Download the new installer and start it (one click). Progress via poll()['upd']."""
        u = self._update or {}
        if not u.get("asset") or self._upd_state.get("state") == "running":
            return {"ok": False}
        threading.Thread(target=self._dl_update, args=(u,), daemon=True).start()
        return {"ok": True}

    def _dl_update(self, u):
        import urllib.request
        self._upd_state = {"state": "running", "pct": 0}
        try:
            dst = Path(os.environ.get("TEMP", "/tmp")) / u["asset"].rsplit("/", 1)[-1]
            with urllib.request.urlopen(u["asset"], timeout=60) as r, open(dst, "wb") as f:
                total, got = int(r.headers.get("Content-Length") or u.get("size") or 0), 0
                while True:
                    b = r.read(1 << 18)
                    if not b:
                        break
                    f.write(b)
                    got += len(b)
                    if total:
                        self._upd_state["pct"] = got / total
            if total and got < total:
                raise OSError("incomplete download")
            if IS_WIN:
                # Inno Setup closes this app itself; /SILENT shows only the progress window.
                subprocess.Popen([str(dst), "/SILENT", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"])
            else:
                subprocess.Popen(["open", str(dst)])
            self._upd_state = {"state": "done"}
            if IS_WIN:
                time.sleep(1.5)
                self.exit_app()
        except Exception as ex:  # noqa: BLE001
            self._upd_state = {"state": "error", "error": str(ex)[:200]}

    def open_url(self, url):
        if str(url).startswith("https://github.com/"):
            import webbrowser
            webbrowser.open(url)

    def set_mode(self, mode):
        self._cfg["mode"] = "video" if mode == "video" else "audio"
        self._save()

    # ---- helpers for the page
    def paste(self):
        try:
            return _clipboard_text().strip()
        except Exception:  # noqa: BLE001
            return ""

    def pick_folder(self, current):
        import webview
        res = self._window.create_file_dialog(webview.FileDialog.FOLDER, directory=current or "")
        return res[0] if res else None

    def open_folder(self, path):
        p = Path(path)
        target = p if p.is_dir() else p.parent
        target.mkdir(parents=True, exist_ok=True)
        if IS_WIN:
            os.startfile(target)
        else:
            subprocess.Popen(["open", str(target)])

    def reveal(self, path):
        if not Path(path).exists():
            return self.open_folder(path)
        if IS_WIN:
            subprocess.Popen(["explorer", f"/select,{path}"])
        else:
            subprocess.Popen(["open", "-R", path])

    def open_file(self, path):
        if Path(path).exists():
            if IS_WIN:
                os.startfile(path)
            else:
                subprocess.Popen(["open", path])

    def clear_history(self):
        self._history = []
        self._save()

    def exit_app(self):
        self._exit_ok = True
        if self._login_win:
            self._login_win.destroy()
        self._window.destroy()

    # ---- download queue
    def start(self, url, mode, quality, playlist, outdir, extra=None):
        url = (url or "").strip()
        why = self._block(url)
        svc = service_of(url) or {}
        if why:
            return {"ok": False, "error": why, "id": svc.get("id", ""), "service": svc.get("name", ""), "url": url}
        video = mode == "video" and not svc.get("audio")  # SoundCloud & co. have no video at all
        out = Path(outdir)
        try:
            out.mkdir(parents=True, exist_ok=True)
        except OSError as ex:
            return {"ok": False, "error": f"folder: {ex}"}
        if (mode == "video") == video:
            self._cfg["dir_video" if video else "dir_audio"] = str(out)
        self._save()
        if self._cfg.get("opt_folders"):
            out = out / (svc.get("name") or _host(url).removeprefix("www.") or "Другое")
            out.mkdir(parents=True, exist_ok=True)
        if mode == "video" and not video:
            quality = AUDIO_Q[0]
        item = {"url": url, "video": video, "quality": quality, "playlist": bool(playlist), "out": out,
                "extra": dict(extra or {})}
        with self._lock:
            self._queue.append(item)
            if not (self._worker and self._worker.is_alive()):
                self._worker = threading.Thread(target=self._run_queue, daemon=True)
                self._worker.start()
            n = len(self._queue)
        return {"ok": True, "queued": n}

    def cancel(self):
        self._cancel = True

    def clear_queue(self):
        with self._lock:
            self._queue.clear()

    def poll(self):
        with self._lock:
            ev, self._events = self._events, []
            q = [{"url": i["url"], "mode": "video" if i["video"] else "audio"} for i in self._queue]
            return {"job": dict(self._job), "queue": q, "events": ev, "upd": dict(self._upd_state)}

    def _set(self, **kw):
        self._job.update(kw)

    def _run_queue(self):
        while True:
            with self._lock:
                if not self._queue:
                    self._job = {"state": "idle"}
                    self._worker = None
                    return
                it = self._queue.pop(0)
                self._cancel = False
                self._job = {"state": "running", "pct": 0.0, "stage": "connect", "detail": "", "title": "",
                             "mode": "video" if it["video"] else "audio", "started": time.time()}
            ev = self._work(it["url"], it["out"], it["video"], it["quality"], it["playlist"], it["extra"])
            with self._lock:
                self._events.append(ev)
                last = not self._queue
            if ev.get("state") == "done" and last and self._notify_ok():
                notify(TITLE, ev.get("title") or "Готово")

    def _notify_ok(self):
        return bool(self._cfg.get("opt_notify", True))

    def _work(self, url, outdir, video, quality, playlist, extra=None):
        def hook(d):
            if self._cancel:
                raise yt_dlp.utils.DownloadCancelled()
            info = d.get("info_dict") or {}
            idx, n = info.get("playlist_index") or 1, info.get("n_entries") or 1
            if d["status"] == "downloading":
                tot = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                p = (d["downloaded_bytes"] / tot) if tot else 0.0
                self._set(pct=((idx - 1) + p) / n, stage="download", title=info.get("title") or self._job.get("title", ""),
                          detail=(f"{idx}/{n}" if n > 1 else ""), speed=d.get("speed") or 0, eta=d.get("eta"))
            elif d["status"] == "finished":
                self._set(stage="convert", pct=idx / n, title=info.get("title") or self._job.get("title", ""))

        mode = "video" if video else "audio"
        try:
            ex = dict(extra or {})
            cut = parse_time(ex.get("start")), parse_time(ex.get("end"))
            try:
                info = run_ydl(url, build_opts(video, quality, outdir, playlist, hook, ex), login=self._login_cookies)
                cut = (None, None)
            except yt_dlp.utils.DownloadCancelled:
                raise
            except Exception as err:  # noqa: BLE001
                if cut == (None, None) or "ffmpeg exited" not in str(err):
                    raise
                # ffmpeg could not cut this site's stream: take the whole file and cut it here
                info = run_ydl(url, build_opts(video, quality, outdir, playlist, hook, {**ex, "start": "", "end": "", "chapters": False}),
                               login=self._login_cookies)
            got = [(t, p) for t, p in _entries(info) if p]
            if cut != (None, None):
                self._set(stage="convert")
                got = [(t, _cut_local(p, *cut, video)) for t, p in got]
            svc = (service_of(url) or {}).get("name", "")
            parts = []
            if (extra or {}).get("chapters"):
                for e in (info.get("entries") or [info]):
                    chs = [c for c in (e or {}).get("chapters") or [] if c.get("filepath")]
                    for n, c in enumerate(chs, 1):
                        parts.append(c["filepath"])
                        _tag_chapter(c["filepath"], c.get("title") or "", n, len(chs), (e or {}).get("title") or "")
            subs = None
            if (extra or {}).get("subs") and not playlist:
                self._set(stage="subs")
                subs = fetch_subs(url, outdir, self._login_cookies())
            for t, p in got:
                self._history.insert(0, {"title": t or Path(p).stem, "path": p, "mode": mode, "svc": svc,
                                         "size": Path(p).stat().st_size if Path(p).exists() else 0, "ts": int(time.time())})
            self._save()
            for cp in parts:
                if Path(cp).exists():
                    self._history.insert(0, {"title": Path(cp).stem, "path": cp, "mode": mode, "svc": svc,
                                             "size": Path(cp).stat().st_size, "ts": int(time.time())})
            self._save()
            return {"state": "done", "count": len(got), "parts": len(parts), "title": got[0][0] if got else "",
                    "path": got[0][1] if got else str(outdir), "mode": mode, "subs": subs, "history": self.history()}
        except yt_dlp.utils.DownloadCancelled:
            return {"state": "cancelled"}
        except Exception as ex:  # noqa: BLE001 - shown to the user
            if self._cancel:
                return {"state": "cancelled"}
            msg = ANSI.sub("", str(ex)).replace("ERROR: ", "").strip()
            code = explain(msg)
            if code == "outdated" and self._update_on_error():
                code = "outdated_new"
            return {"state": "error", "error": code, "detail": msg[:600], "url": url,
                    "service": (service_of(url) or {}).get("name") or _host(url)}

    def _update_on_error(self):
        """The site changed: fetch a newer yt-dlp right away (it is used from the next start)."""
        self._set(stage="engine")
        return update_engine()

    def history(self):
        return [h for h in self._history if Path(h["path"]).exists()]


def _vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4])


def _gh_json(url):
    import urllib.request
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "ytdl-app"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def update_engine():
    """True when a newer engine was fetched. Download the newest yt-dlp (pure-Python zipapp) into APP_HOME/engine; used from the next start."""
    import urllib.request
    import zipfile
    try:
        rel = _gh_json("https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest")
        tag = rel.get("tag_name") or ""
        if _vtuple(tag) <= _vtuple(yt_dlp.version.__version__):
            return False
        asset = next((x for x in rel.get("assets", []) if x.get("name") == "yt-dlp"), None)
        if not asset:
            return False
        ENGINE_DIR.mkdir(parents=True, exist_ok=True)
        name = f"yt-dlp-{tag}.zip"
        tmp = ENGINE_DIR / (name + ".part")
        with urllib.request.urlopen(asset["browser_download_url"], timeout=90) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        with zipfile.ZipFile(tmp) as z:
            if "yt_dlp/__init__.py" not in z.namelist() or z.testzip() is not None:
                raise ValueError("bad archive")
        tmp.replace(ENGINE_DIR / name)
        (ENGINE_DIR / "current.txt").write_text(name, encoding="utf-8")
        for old in ENGINE_DIR.glob("yt-dlp-*.zip"):
            if old.name != name:
                old.unlink(missing_ok=True)
        return True
    except Exception:  # noqa: BLE001
        return False


BRIDGE_PORT = 47653


def start_bridge(api):
    """Local 127.0.0.1 endpoint for the Chrome extension (only chrome-extension:// origins are accepted)."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _origin_ok(self):
            return (self.headers.get("Origin") or "").startswith("chrome-extension://")

        def _send(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", self.headers.get("Origin", ""))
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            self._send(204 if self._origin_ok() else 403, {})

        def _from_extension(self):
            # Chrome sends no Origin on an extension's GET. "Sec-Fetch-Site: none" cannot be set by a web page.
            return self._origin_ok() or (not self.headers.get("Origin") and self.headers.get("Sec-Fetch-Site") == "none"
                                         and self.headers.get("Sec-Fetch-Mode") == "cors")

        def do_GET(self):
            if not self._from_extension():
                return self._send(403, {"ok": False})
            self._send(200, {"ok": True, "app": "ytdl", "version": VERSION, "busy": self._busy(),
                             "off": api._off(), "any": bool(api._cfg.get("opt_any", True))})

        def _busy(self):
            return api._job.get("state") == "running"

        def do_POST(self):
            if not self._origin_ok():
                return self._send(403, {"ok": False})
            try:
                data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except ValueError:
                return self._send(400, {"ok": False, "error": "bad_json"})
            url = str(data.get("url", ""))
            why = api._block(url)
            if why:
                return self._send(200, {"ok": False, "error": why})
            mode = "video" if data.get("mode") == "video" else "audio"
            failed = []

            def tell():
                try:
                    api._window.evaluate_js(f"window.extDownload({json.dumps(url)}, {json.dumps(mode)})")
                except Exception as ex:  # noqa: BLE001
                    failed.append(ex)

            # On a busy PC the window can take long to answer; the link is already queued, so don't keep the button waiting
            th = threading.Thread(target=tell, daemon=True)
            th.start()
            th.join(4)
            self._send(200, {"ok": False, "error": "window"} if failed else {"ok": True})

    try:
        srv = ThreadingHTTPServer(("127.0.0.1", BRIDGE_PORT), H)
    except OSError:
        return
    threading.Thread(target=srv.serve_forever, daemon=True).start()


def _selftest_ffmpeg():
    r = subprocess.run([str(Path(ffmpeg_location()) / "ffmpeg.exe") if IS_WIN else ffmpeg_location(), "-version"],
                       capture_output=True, text=True)
    print(r.stdout.splitlines()[0] if r.stdout else r.stderr)
    return r.returncode


def _selftest_deno():
    r = subprocess.run([deno_path(), "eval", "console.log('deno', Deno.version.deno, [1,2,3].map(x => x * 2).join())"],
                       capture_output=True, text=True)
    print(r.stdout or r.stderr)
    return 0 if "2,4,6" in r.stdout else 1


def _selftest():
    """--selftest <url> [--video] [--subs] [--trim 0:05-0:15] -> files in %TEMP%/ytdl_selftest + selftest.ok"""
    url = sys.argv[sys.argv.index("--selftest") + 1]
    video = "--video" in sys.argv
    extra = {"subs": "--subs" in sys.argv}
    if "--trim" in sys.argv:
        extra["start"], extra["end"] = sys.argv[sys.argv.index("--trim") + 1].split("-")
    out = Path(os.environ.get("TEMP", "/tmp")) / "ytdl_selftest"
    out.mkdir(exist_ok=True)
    try:
        run_ydl(url, build_opts(video, (VIDEO_Q if video else AUDIO_Q)[-1], out, False, lambda d: None, extra))
    except Exception:  # noqa: BLE001 - a windowed exe has no console: leave the reason in a file
        import traceback
        (out / "selftest.err").write_text(traceback.format_exc(), encoding="utf-8")
        sys.exit(1)
    if extra["subs"]:
        fetch_subs(url, out)
    (out / "selftest.ok").write_text("OK " + yt_dlp.version.__version__ + " " + ",".join(p.name for p in out.iterdir()),
                                     encoding="utf-8")


def _drop_page_cache(api):
    """After an update WebView2 kept showing the previous version's page from its HTTP cache. Cookies are not touched."""
    if not IS_WIN or api._cfg.get("ver") == VERSION:
        return
    prof = APP_HOME / ".webview" / "EBWebView" / "Default"
    for d in ("Cache", "Code Cache"):
        shutil.rmtree(prof / d, ignore_errors=True)
    if not (prof / "Cache").exists():  # still locked by the old version: try again next time
        api._cfg["ver"] = VERSION
        api._save()


def main():
    if "--selftest-ffmpeg" in sys.argv:
        sys.exit(_selftest_ffmpeg())
    if "--selftest-deno" in sys.argv:
        sys.exit(_selftest_deno())
    if "--selftest" in sys.argv:
        _selftest()
        sys.exit(0)
    import webview
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = False  # "sign in with…" pop-ups must stay in the login window

    api = Api()
    _drop_page_cache(api)
    night = api._cfg.get("theme") != "classic"
    window = webview.create_window(
        TITLE, js_api=api,
        # macOS: a file:// URL keeps pywebview from starting a local HTTP server
        # (which triggers the "find devices on local networks" prompt).
        url=str(ROOT / "ui" / "index.html") if IS_WIN else (ROOT / "ui" / "index.html").as_uri(),
        width=1160, height=690 if IS_WIN else 740, min_size=(900, 560),
        # Windows at 225% DPI: pywebview centres off-screen, so pin the position.
        **({"x": 40, "y": 12} if IS_WIN else {}),
        background_color="#07060F" if night else "#F5F2FC", text_select=False,
    )
    api._window = window
    start_bridge(api)

    def on_closing():
        # Every close (X, Alt+F4, taskbar) asks "Выйти?" in the page first.
        if api._exit_ok:
            return True
        threading.Thread(target=lambda: window.evaluate_js("window.askExit && window.askExit()"), daemon=True).start()
        return False

    window.events.closing += on_closing
    def smoke():
        # CI check (YTDL_SMOKE=<file>): load the page, prove the JS bridge + fonts work, quit.
        time.sleep(8)
        try:
            res = window.evaluate_js(
                "JSON.stringify({api: !!window.pywebview, go: !!document.querySelector('#btnGo'),"
                " fonts: [...document.fonts].map(f => f.family + ':' + f.status)})")
        except Exception as ex:  # noqa: BLE001
            res = "ERR " + repr(ex)
        Path(os.environ["YTDL_SMOKE"]).write_text(str(res), encoding="utf-8")
        api._exit_ok = True
        window.destroy()

    webview.start(smoke if os.environ.get("YTDL_SMOKE") else None,
                  gui="edgechromium" if IS_WIN else None, debug="--debug" in sys.argv,
                  storage_path=str(APP_HOME / ".webview"), private_mode=False)


if __name__ == "__main__":
    main()
