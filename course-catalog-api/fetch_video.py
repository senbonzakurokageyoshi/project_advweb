"""Try multiple public sources for a small test MP4."""
import urllib.request, shutil, os

URLS = [
    # Small public domain clips
    ("https://filesamples.com/samples/video/mp4/sample_640x360.mp4", "filesamples"),
    ("https://samplelib.com/lib/preview/mp4/sample-5s.mp4", "samplelib"),
    ("https://download.samplelib.com/mp4/sample-5s.mp4", "samplelib2"),
    ("https://media.w3.org/2010/05/sintel/trailer.mp4", "w3-sintel"),
    ("https://techslides.com/demos/sample-videos/small.mp4", "techslides"),
    ("https://sample-videos.com/video321/mp4/240/big_buck_bunny_240p_1mb.mp4", "bbb"),
]

seed_path = os.path.join(os.path.dirname(__file__), "seed", "sample.mp4")

for url, name in URLS:
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        print(f"Trying {name}: {url}")
        with urllib.request.urlopen(req, timeout=10) as r:
            data = r.read(2 * 1024 * 1024)  # max 2MB
        if len(data) > 10000 and data[4:8] == b"ftyp":
            with open(seed_path, "wb") as f:
                f.write(data)
            print(f"  ✓ Downloaded {len(data):,} bytes, valid MP4")

            from config import settings
            vd = settings.video_dir
            replaced = 0
            if os.path.exists(vd):
                for fname in os.listdir(vd):
                    if fname.endswith(".mp4"):
                        shutil.copy2(seed_path, os.path.join(vd, fname))
                        replaced += 1
            print(f"  Replaced {replaced} files in {vd}")
            break
        else:
            print(f"  Skip: size={len(data)}, sig={data[4:8]}")
    except Exception as e:
        print(f"  Fail: {e}")
else:
    print("All sources failed.")
    print("SOLUTION: manually place any .mp4 file into C:/videos/ and seed/sample.mp4")
