"""Project configuration. Preserve the channel list and keyword rules from Untitled1.ipynb."""
CHANNELS = [
    {"country": "韩国", "name": "maker-daeun", "handle": "@maker-daeun"},
    {"country": "日本", "name": "Kakeru-Cobo", "handle": "@Kakeru-Cobo"},
    {"country": "日本", "name": "tokyomakers", "handle": "@tokyomakers"},
    {"country": "日本", "name": "mokeppi-mokegadget", "handle": "@mokeppi-mokegadget"},
    {"country": "泰国", "name": "UCVxKTTcLh_WKd30l8JjM12A", "channel_id": "UCVxKTTcLh_WKd30l8JjM12A"},
    {"country": "泰国", "name": "ครูเต้ยณัฐพงษ์", "channel_id": "UCg7hQrtuh1Qp1LcMAKsd7QQ"},
    {"country": "泰国", "name": "Payo-TensileCreator", "handle": "@Payo-TensileCreator"},
]

# First run collects videos from this date onward; subsequent runs only scan recent uploads.
INITIAL_START_DATE = "2026-06-21"
NEW_VIDEO_LOOKBACK_DAYS = 14
REPLY_AUDIT_DAYS = 90

KEYWORDS = [
    "3d printer", "3d printing", "3d print", "fdm printer", "resin printer",
    "filament printer", "3d printer review", "3d printing review",
    "3d printing tutorial", "3d scanner", "3d scanning", "3d scan",
    "3d scanner review", "creality", "bambu lab", "bambulab", "anycubic",
    "elegoo", "prusa", "snapmaker", "qidi", "flashforge", "revopoint",
    "shining 3d", "einscan", "einstar", "orca slicer", "bambu studio",
    "3dプリンター", "3dプリンタ", "3dプリント", "光造形", "3dスキャナー",
    "3dスキャン", "3d造形", "フィラメント", "積層", "ノズル", "レベリング",
    "3d프린터", "3d 프린터", "3d프린팅", "3d 프린팅", "3d스캐너",
    "3d 스캐너", "3d스캔", "3d 스캔", "레진 프린터", "필라멘트",
    "노즐", "베드 레벨링", "เครื่องพิมพ์ 3 มิติ", "เครื่องสแกน 3 มิติ",
    "เครื่องพิมพ์สามมิติ", "เครื่องสแกนสามมิติ", "ปริ้น 3d",
    "ปริ้นสามมิติ", "เครื่องปริ้น 3d",
]
