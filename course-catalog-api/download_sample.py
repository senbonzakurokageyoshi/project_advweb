"""Download a real playable sample MP4 and replace seed videos."""
import urllib.request
import os
import shutil

# Small public domain test video ~100KB, known to play in all browsers
URLS = [
    "https://www.w3schools.com/html/mov_bbb.mp4",
    "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4",
]

seed_path = os.path.join(os.path.dirname(__file__), "seed", "sample.mp4")
os.makedirs(os.path.dirname(seed_path), exist_ok=True)

downloaded = False
for url in URLS:
    try:
        print(f"Trying {url}...")
        urllib.request.urlretrieve(url, seed_path)
        size = os.path.getsize(seed_path)
        print(f"Downloaded {size:,} bytes")
        downloaded = True
        break
    except Exception as e:
        print(f"  Failed: {e}")

if not downloaded:
    print("All downloads failed, keeping existing file")
else:
    # Replace all seed videos in VIDEO_DIR
    from config import settings
    video_dir = settings.video_dir
    if os.path.exists(video_dir):
        replaced = 0
        for fname in os.listdir(video_dir):
            if fname.endswith(".mp4"):
                dest = os.path.join(video_dir, fname)
                shutil.copy2(seed_path, dest)
                replaced += 1
        print(f"Replaced {replaced} video files in {video_dir}")
    print("Done ✓")
