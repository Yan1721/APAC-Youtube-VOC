import os, sys, time, logging
print("=== NEW MAIN.PY VERSION RUNNING ===", flush=True)
from datetime import datetime, timedelta, timezone
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import requests
from config import INITIAL_START_DATE, NEW_VIDEO_LOOKBACK_DAYS, REPLY_AUDIT_DAYS, KEYWORDS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("apac-voc")

YT_KEY = os.environ["YOUTUBE_API_KEY"]
SB_URL = os.environ["SUPABASE_URL"].rstrip("/")
SB_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
youtube = build("youtube", "v3", developerKey=YT_KEY, cache_discovery=False)
session = requests.Session()
session.headers.update({"apikey": SB_KEY, "Authorization": f"Bearer {SB_KEY}", "Content-Type": "application/json"})

def sb(method, table, *, params=None, data=None, prefer=None):
    headers = {}
    if prefer: headers["Prefer"] = prefer
    r = session.request(method, f"{SB_URL}/rest/v1/{table}", params=params, json=data, headers=headers, timeout=45)
    if not r.ok:
        raise RuntimeError(f"Supabase {method} {table} failed {r.status_code}: {r.text[:1000]}")
    return r.json() if r.text else []

def upsert(table, rows, conflict):
    if not rows: return
    for i in range(0, len(rows), 300):
        sb("POST", table, params={"on_conflict": conflict}, data=rows[i:i+300], prefer="resolution=merge-duplicates,return=minimal")

def yt(request, retries=4):
    for n in range(retries):
        try: return request.execute(num_retries=2)
        except HttpError as e:
            status = e.resp.status
            if status in (400, 401, 403, 404): raise
            if n == retries-1: raise
            time.sleep(2 ** n)

def relevant(title, description):
    text = f"{title} {description}".lower()
    return any(k.lower() in text for k in KEYWORDS)

def iso_now():
    return datetime.now(timezone.utc).isoformat()

def get_one(table, params):
    rows = sb("GET", table, params={**params, "select":"*", "limit":"1"})
    return rows[0] if rows else None

def resolve_channel(ch):
    if ch.get("channel_id"):
        req = youtube.channels().list(part="snippet,contentDetails", id=ch["channel_id"])
    else:
        req = youtube.channels().list(part="snippet,contentDetails", forHandle=ch["handle"])
    items = yt(req).get("items", [])
    if not items: raise ValueError(f"Channel not found: {ch}")
    x = items[0]
    return x["id"], x["snippet"]["title"], x["contentDetails"]["relatedPlaylists"]["uploads"]

def discover_videos(ch, channel_id, actual_name, uploads_id, cutoff):
    rows, token = [], None
    while True:
        res = yt(youtube.playlistItems().list(part="snippet,contentDetails", playlistId=uploads_id,
            maxResults=50, pageToken=token))
        items = res.get("items", [])
        if not items: break
        stop = False
        for item in items:
            s, cd = item["snippet"], item["contentDetails"]
            published = cd.get("videoPublishedAt") or s.get("publishedAt")
            dt = datetime.fromisoformat(published.replace("Z","+00:00"))
            if dt < cutoff:
                stop = True
                continue
            title, desc = s.get("title",""), s.get("description","")
            if not relevant(title, desc): continue
            vid = cd["videoId"]
            rows.append({
                "video_id": vid, "country": ch["country"], "channel_id": channel_id,
                "channel_name": actual_name, "title": title, "description": desc,
                "published_at": published, "video_url": f"https://www.youtube.com/watch?v={vid}",
                "updated_at": iso_now()
            })
        if stop: break
        token = res.get("nextPageToken")
        if not token: break
    return rows

def get_video(video_id):
    return get_one("videos", {"video_id":f"eq.{video_id}"})

def get_comment_count(parent_id):
    rows = sb("GET", "comments", params={"select":"comment_id", "parent_comment_id":f"eq.{parent_id}", "limit":"1"})
    # Exact count via Content-Range is awkward; retrieve all IDs for this parent.
    rows = sb("GET", "comments", params={"select":"comment_id", "parent_comment_id":f"eq.{parent_id}", "limit":"1000"})
    return len(rows)

def comment_row(comment, video, kind):
    sn = comment["snippet"]
    return {
        "comment_id": comment["id"],
        "parent_comment_id": sn.get("parentId"),
        "video_id": video["video_id"],
        "country": video["country"],
        "channel_id": video["channel_id"],
        "channel_name": video["channel_name"],
        "video_title": video["title"],
        "video_url": video["video_url"],
        "comment_type": kind,
        "author_name": sn.get("authorDisplayName",""),
        "text": sn.get("textDisplay",""),
        "like_count": sn.get("likeCount",0),
        "published_at": sn.get("publishedAt"),
        "updated_at": sn.get("updatedAt"),
        "collected_at": iso_now()
    }

def fetch_replies(parent_id, video):
    out, token = [], None
    while True:
        res = yt(youtube.comments().list(part="snippet", parentId=parent_id, maxResults=100,
            pageToken=token, textFormat="plainText"))
        out.extend(comment_row(c, video, "回复") for c in res.get("items", []))
        token = res.get("nextPageToken")
        if not token: break
    return out

def fetch_video_comments(video, existing_state):
    vid = video["video_id"]
    watermark = existing_state.get("last_top_comment_published_at") if existing_state else None
    audit_cutoff = datetime.now(timezone.utc) - timedelta(days=REPLY_AUDIT_DAYS)
    comments, token, newest = [], None, watermark
    while True:
        res = yt(youtube.commentThreads().list(part="snippet", videoId=vid, maxResults=100,
            order="time", textFormat="plainText", pageToken=token))
        items = res.get("items", [])
        if not items: break
        stop = False
        for thread in items:
            top = thread["snippet"]["topLevelComment"]
            top_sn = top["snippet"]
            published = top_sn.get("publishedAt")
            if published and (newest is None or published > newest): newest = published
            if watermark and published and published <= watermark:
                stop = True
            else:
                comments.append(comment_row(top, video, "一级评论"))
            # Reply auditing is limited to recent threads to avoid re-downloading all historical replies.
            dt = datetime.fromisoformat(published.replace("Z","+00:00")) if published else audit_cutoff
            if dt >= audit_cutoff:
                parent_id = top["id"]
                known_reply_count = get_comment_count(parent_id)
                current_reply_count = thread["snippet"].get("totalReplyCount", 0)
                if current_reply_count > known_reply_count:
                    comments.extend(fetch_replies(parent_id, video))
        if stop: break
        token = res.get("nextPageToken")
        if not token: break
    # Deduplicate within this run; database primary key/upsert handles cross-run duplicates.
    unique = {x["comment_id"]:x for x in comments}
    return list(unique.values()), newest

def main():
    initial_cutoff = datetime.fromisoformat(INITIAL_START_DATE).replace(tzinfo=timezone.utc)
    recent_cutoff = datetime.now(timezone.utc) - timedelta(days=NEW_VIDEO_LOOKBACK_DAYS)

    # 从 Supabase 读取所有启用的频道
    print("=== START READING CHANNELS ===", flush=True)

    try:
        channels = sb("GET", "channels", params={
            "select": "channel_id,country,channel_name,is_active,initial_backfill_complete",
            "is_active": "eq.true",
            "order": "country.asc",
            "limit": "1000"
        })
        print("=== CHANNELS LOADED ===", channels, flush=True)

    except Exception as e:
        print("=== CHANNEL READ FAILED ===", repr(e), flush=True)
        raise

    log.info("Loaded %d active channels from Supabase", len(channels))
    print("ACTIVE CHANNELS:", len(channels), [ch["channel_id"] for ch in channels], flush=True)

    # 逐个采集启用的频道
    for idx, ch in enumerate(channels, 1):
        channel_id = ch["channel_id"]
        channel_name = ch.get("channel_name") or channel_id

        log.info("[%s/%s] channel %s (%s)", idx, len(channels), channel_name, ch["country"])

        try:
            # 直接使用 Supabase 中保存的 Channel ID
            channel_config = {
                "channel_id": channel_id,
                "country": ch["country"],
                "name": channel_name
            }

            resolved_id, actual_name, uploads_id = resolve_channel(channel_config)

            # 首次采集使用初始日期，后续只扫描最近的视频
            initial_done = bool(ch.get("initial_backfill_complete"))
            cutoff = recent_cutoff if initial_done else initial_cutoff

            videos = discover_videos(
                channel_config, resolved_id, actual_name, uploads_id, cutoff
            )

            upsert("videos", videos, "video_id")

            # 视频发现和写入成功后，标记首次历史采集完成
            sb(
                "PATCH",
                "channels",
                params={"channel_id": f"eq.{channel_id}"},
                data={"initial_backfill_complete": True},
                prefer="return=minimal"
            )

            log.info("Discovered %d relevant videos", len(videos))

        except Exception:
            log.exception("Channel failed: %s", channel_name)

    # 处理近期视频评论及回复
    cutoff_iso = (
        datetime.now(timezone.utc) - timedelta(days=REPLY_AUDIT_DAYS)
    ).isoformat()

    videos = sb("GET", "videos", params={
        "select": "*",
        "published_at": f"gte.{INITIAL_START_DATE}T00:00:00Z",
        "order": "published_at.desc",
        "limit": "5000"
    })

    for i, video in enumerate(videos, 1):
        try:
            state = get_one("video_states", {
                "video_id": f"eq.{video['video_id']}"
            })

            # 已处理过的旧视频跳过
            if state and video["published_at"] < cutoff_iso:
                continue

            new_comments, newest = fetch_video_comments(video, state)

            upsert("comments", new_comments, "comment_id")

            state_row = {
                "video_id": video["video_id"],
                "last_top_comment_published_at": newest,
                "last_checked_at": iso_now(),
                "status": "success",
                "last_error": None
            }

            upsert("video_states", [state_row], "video_id")

            log.info(
                "[%d/%d] %s: upserted %d comments",
                i, len(videos), video["video_id"], len(new_comments)
            )

        except HttpError as e:
            message = str(e)
            status = "comments_disabled" if "commentsDisabled" in message else "error"

            upsert("video_states", [{
                "video_id": video["video_id"],
                "last_checked_at": iso_now(),
                "status": status,
                "last_error": message[:2000]
            }], "video_id")

            log.exception("Video failed: %s", video["video_id"])

            if "quotaExceeded" in message:
                raise

        except Exception as e:
            upsert("video_states", [{
                "video_id": video["video_id"],
                "last_checked_at": iso_now(),
                "status": "error",
                "last_error": str(e)[:2000]
            }], "video_id")

            log.exception("Video failed: %s", video["video_id"])

if __name__ == "__main__":
    main()
