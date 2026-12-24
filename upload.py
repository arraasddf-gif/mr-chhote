"""Upload stubs: YouTube Data API + Instagram Graph API. Tokens env se, code me nahi.
Browser chalane ki jagah API - free quota, bot block nahi."""
import os

def upload_youtube(video_path, title, description):
    """Setup: Google Cloud Console -> YouTube Data API v3 on -> OAuth client -> refresh token.
    Env: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN. Free quota ~6 upload/din."""
    if not all(os.environ.get(k) for k in ("YT_CLIENT_ID","YT_CLIENT_SECRET","YT_REFRESH_TOKEN")):
        return "YouTube token set nahi. README me setup dekho. Video ready hai, manual upload kar sakte ho."
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"],
                        client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                        token_uri="https://oauth2.googleapis.com/token")
    yt = build("youtube", "v3", credentials=creds)
    req = yt.videos().insert(part="snippet,status",
        body={"snippet":{"title":title,"description":description},
              "status":{"privacyStatus":"public","selfDeclaredMadeForKids":False}},
        media_body=MediaFileUpload(video_path, resumable=True))
    resp = req.execute()
    return f"YouTube upload ho gaya: https://youtu.be/{resp['id']}"

def upload_instagram(video_url, caption):
    """Instagram Graph API ko video ka public URL chahiye (file nahi).
    Env: IG_USER_ID, IG_ACCESS_TOKEN. Account Business/Creator + Facebook Page linked ho."""
    import requests
    uid, tok = os.environ.get("IG_USER_ID"), os.environ.get("IG_ACCESS_TOKEN")
    if not (uid and tok):
        return "Instagram token set nahi. README dekho."
    r = requests.post(f"https://graph.facebook.com/v21.0/{uid}/media",
                      data={"media_type":"REELS","video_url":video_url,"caption":caption,"access_token":tok}, timeout=60)
    r.raise_for_status(); cid = r.json()["id"]
    r2 = requests.post(f"https://graph.facebook.com/v21.0/{uid}/media_publish",
                       data={"creation_id":cid,"access_token":tok}, timeout=60)
    r2.raise_for_status()
    return f"Instagram publish ho gaya, id {r2.json().get('id')}"
