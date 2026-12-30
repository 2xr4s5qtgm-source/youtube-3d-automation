import os, json, subprocess, pathlib, datetime, re, sys
import requests

ROOT = pathlib.Path(__file__).parent.resolve()
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)

def run(cmd):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run(list(map(str, cmd)), check=True)

def generate_story():
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("Missing GEMINI_API_KEY")
    cfg = json.loads((ROOT / "config.json").read_text())
    prompt = f"""
Write one original, suspenseful, family-friendly mystery story for a vertical YouTube Short.
Theme: {cfg['channel_theme']}. Maximum {cfg['max_story_words']} spoken words.
It must have a strong first-line hook, escalating tension, and a satisfying twist or cliffhanger.
Do not use existing copyrighted characters, franchises, or real people's private information.
Return ONLY valid JSON with this schema:
{{
 "title":"short clickable title",
 "description":"2-sentence description plus 3 relevant hashtags",
 "narration":"the exact spoken narration",
 "scenes":[
   {{"visual":"short description of a 3D environment and action","mood":"mysterious|tense|surprised","accent":"blue|purple|red|amber"}}
 ]
}}
Use exactly 3 scenes. No markdown fences.
"""
    # Gemini REST API; model availability/free quotas may change.
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    r = requests.post(url, params={"key": key},
        json={"contents":[{"parts":[{"text":prompt}]}],
              "generationConfig":{"responseMimeType":"application/json","temperature":0.9}},
        timeout=90)
    r.raise_for_status()
    text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
    data = json.loads(text)
    if not data.get("narration") or len(data.get("scenes", [])) != 3:
        raise ValueError("Gemini response did not match expected story format")
    return data

def make_voice(text):
    wav = OUT / "voice.wav"
    # espeak-ng is open-source and runs without an external paid service.
    run(["espeak-ng", "-v", "en-us", "-s", "155", "-w", wav, text])
    return wav

def render_blender(story):
    story_path = OUT / "story.json"
    story_path.write_text(json.dumps(story, ensure_ascii=False, indent=2))
    cfg = json.loads((ROOT / "config.json").read_text())
    # Blender reads the story JSON and creates/render a procedural 3D animation.
    run(["blender", "-b", "--python", ROOT / "blender_scene.py", "--",
         "--story", story_path, "--output", OUT / "silent.mp4",
         "--duration", str(cfg["duration_seconds"]), "--fps", str(cfg["fps"]),
         "--width", str(cfg["resolution_x"]), "--height", str(cfg["resolution_y"])])
    return OUT / "silent.mp4"

def mux_audio(video, wav):
    final = OUT / "final.mp4"
    run(["ffmpeg", "-y", "-i", video, "-i", wav, "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest",
         "-movflags", "+faststart", final])
    return final

def make_thumbnail(story):
    # Reuse a rendered frame as thumbnail; no separate paid image service.
    thumb = OUT / "thumbnail.jpg"
    run(["ffmpeg", "-y", "-ss", "2", "-i", OUT / "silent.mp4", "-frames:v", "1",
         "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
         thumb])
    return thumb

def upload_youtube(video, thumb, story):
    if os.environ.get("UPLOAD_TO_YOUTUBE", "false").lower() != "true":
        print("Upload disabled. Video generated at:", video)
        return
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    client_id = os.environ["YOUTUBE_CLIENT_ID"]
    client_secret = os.environ["YOUTUBE_CLIENT_SECRET"]
    refresh_token = os.environ["YOUTUBE_REFRESH_TOKEN"]
    creds = Credentials(
        None, refresh_token=refresh_token, token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id, client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"])
    youtube = build("youtube", "v3", credentials=creds)
    cfg = json.loads((ROOT / "config.json").read_text())
    status = {"privacyStatus": cfg.get("visibility", "private"), "selfDeclaredMadeForKids": False}
    days = int(cfg.get("schedule_days_ahead", 1))
    if days > 0:
        publish_at = (datetime.datetime.now(datetime.timezone.utc) +
                      datetime.timedelta(days=days)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        status["privacyStatus"] = "private"
        status["publishAt"] = publish_at
    body = {"snippet": {"title": story["title"][:100],
                        "description": story.get("description", "")[:5000],
                        "categoryId": cfg.get("category_id", "24"),
                        "defaultLanguage": cfg.get("language", "en")},
            "status": status}
    media = MediaFileUpload(str(video), mimetype="video/mp4", resumable=True)
    result = youtube.videos().insert(part="snippet,status", body=body, media_body=media).execute()
    video_id = result["id"]
    try:
        youtube.thumbnails().set(videoId=video_id,
            media_body=MediaFileUpload(str(thumb), mimetype="image/jpeg")).execute()
    except Exception as e:
        print("Thumbnail upload skipped:", e)
    print("Uploaded video ID:", video_id)

def main():
    story = generate_story()
    (OUT / "metadata.json").write_text(json.dumps(story, indent=2))
    voice = make_voice(story["narration"])
    silent = render_blender(story)
    final = mux_audio(silent, voice)
    thumb = make_thumbnail(story)
    upload_youtube(final, thumb, story)

if __name__ == "__main__":
    main()
