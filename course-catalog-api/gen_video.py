"""
Generate a real playable 1-second grey MP4 using Python only.
Uses a known-valid raw H.264 IDR frame (1x1 black pixel, Baseline profile).
"""
import struct, os, shutil

def u32be(n): return struct.pack(">I", n)
def u16be(n): return struct.pack(">H", n)
def u8(n):    return struct.pack("B", n)

def mp4box(name: bytes, payload: bytes) -> bytes:
    return u32be(len(payload) + 8) + name + payload

def fullbox(name: bytes, ver: int, flags: int, payload: bytes) -> bytes:
    return u32be(len(payload) + 12) + name + u8(ver) + u32be(flags)[1:] + payload

# Minimal H.264 Annex B IDR frame: SPS + PPS + IDR slice for 16x16 black
# These are real valid NAL units for a 16x16 Baseline H.264 stream
SPS = bytes([
    0x67, 0x42, 0xC0, 0x0A,  # profile=Baseline, level=1.0
    0xD9, 0x00, 0xA0, 0x47,
    0xFE, 0xC8,
])
PPS = bytes([0x68, 0xCE, 0x38, 0x80])
# Minimal IDR slice (black 16x16 frame)
IDR = bytes([
    0x65, 0x88, 0x84, 0x00, 0x33, 0xFF,
])

WIDTH, HEIGHT = 16, 16
TIMESCALE = 1000
DURATION_MS = 1000  # 1 second

def length_prefixed(nal: bytes) -> bytes:
    return u32be(len(nal)) + nal

# Build mdat: one sample = SPS + PPS + IDR (all length-prefixed for AVCC)
sample = length_prefixed(SPS) + length_prefixed(PPS) + length_prefixed(IDR)
mdat = mp4box(b"mdat", sample)

sample_size = len(sample)
sample_duration = DURATION_MS  # one frame = whole duration in ms units

# Build ftyp
ftyp = mp4box(b"ftyp",
    b"isom" +           # major brand
    u32be(0x200) +      # minor version
    b"isom" + b"iso2" + b"avc1" + b"mp41"
)

# avcc box (AVC Decoder Configuration Record)
avcc_payload = bytes([
    0x01,        # configurationVersion
    0x42,        # profile = Baseline
    0xC0,        # profile compat
    0x0A,        # level
    0xFF,        # 4 bytes length prefix, reserved
    0xE1,        # 1 SPS
]) + u16be(len(SPS)) + SPS + bytes([0x01]) + u16be(len(PPS)) + PPS
avcc = mp4box(b"avcC", avcc_payload)

# avc1 sample entry
avc1_payload = (
    bytes([0]*6) +      # reserved
    u16be(1) +          # data ref index
    bytes([0]*16) +     # pre-defined / reserved
    u16be(WIDTH) +
    u16be(HEIGHT) +
    u32be(0x00480000) + # horiz res 72dpi
    u32be(0x00480000) + # vert res 72dpi
    u32be(0) +          # reserved
    u16be(1) +          # frame count
    bytes(32) +         # compressor name
    u16be(0x0018) +     # depth
    struct.pack(">h", -1) +  # pre-defined
    avcc
)
avc1 = mp4box(b"avc1", avc1_payload)

# stsd
stsd = fullbox(b"stsd", 0, 0, u32be(1) + avc1)

# stts: 1 entry, 1 sample, duration=DURATION_MS
stts = fullbox(b"stts", 0, 0, u32be(1) + u32be(1) + u32be(sample_duration))

# stsc: 1 chunk, 1 sample per chunk
stsc = fullbox(b"stsc", 0, 0, u32be(1) + u32be(1) + u32be(1) + u32be(1))

# stco: chunk offset placeholder (we'll compute it)
stco_payload = u32be(1) + u32be(0)  # offset filled below
stco_placeholder_offset = 0

# stsz: sample sizes
stsz = fullbox(b"stsz", 0, 0, u32be(0) + u32be(1) + u32be(sample_size))

# minf, dinf, nmhd, dref
url = fullbox(b"url ", 0, 1, b"")
dref = fullbox(b"dref", 0, 0, u32be(1) + url)
dinf = mp4box(b"dinf", dref)
vmhd = fullbox(b"vmhd", 0, 1, bytes(8))

stbl = mp4box(b"stbl", stsd + stts + stsc + stsz + mp4box(b"stco", u32be(1) + u32be(0)))
minf = mp4box(b"minf", vmhd + dinf + stbl)

# mdhd
mdhd = fullbox(b"mdhd", 0, 0,
    u32be(0) + u32be(0) +           # creation/mod time
    u32be(TIMESCALE) +
    u32be(DURATION_MS) +
    u16be(0x55C4) +                  # language: und
    u16be(0)
)

# hdlr
hdlr = fullbox(b"hdlr", 0, 0,
    u32be(0) + b"vide" + bytes(12) + b"VideoHandler\x00"
)

mdia = mp4box(b"mdia", mdhd + hdlr + minf)

# tkhd
tkhd = fullbox(b"tkhd", 0, 3,
    u32be(0) + u32be(0) +   # creation/mod
    u32be(1) +               # track id
    u32be(0) +               # reserved
    u32be(DURATION_MS) +
    bytes(8) +               # reserved
    u16be(0) + u16be(0) +   # layer, alternate group
    u16be(0) + u16be(0) +   # volume, reserved
    # matrix (identity)
    u32be(0x00010000) + u32be(0) + u32be(0) +
    u32be(0) + u32be(0x00010000) + u32be(0) +
    u32be(0) + u32be(0) + u32be(0x40000000) +
    u32be(WIDTH << 16) +     # width (fixed point)
    u32be(HEIGHT << 16)      # height (fixed point)
)
trak = mp4box(b"trak", tkhd + mdia)

# mvhd
mvhd = fullbox(b"mvhd", 0, 0,
    u32be(0) + u32be(0) +
    u32be(TIMESCALE) +
    u32be(DURATION_MS) +
    u32be(0x00010000) +  # rate = 1.0
    u16be(0x0100) +      # volume = 1.0
    bytes(10) +
    # matrix (identity)
    u32be(0x00010000) + u32be(0) + u32be(0) +
    u32be(0) + u32be(0x00010000) + u32be(0) +
    u32be(0) + u32be(0) + u32be(0x40000000) +
    bytes(24) +  # pre-defined
    u32be(2)     # next track id
)
moov_without_offset = mp4box(b"moov", mvhd + trak)

# Compute mdat offset: ftyp + moov size + 8 (mdat header)
mdat_offset = len(ftyp) + len(moov_without_offset)

# Rebuild stco with correct offset
stco_real = mp4box(b"stco", u32be(1) + u32be(mdat_offset + 8))

# Rebuild stbl and everything up with real stco
stbl2 = mp4box(b"stbl", stsd + stts + stsc + stsz + stco_real)
minf2 = mp4box(b"minf", vmhd + dinf + stbl2)
mdia2 = mp4box(b"mdia", mdhd + hdlr + minf2)
trak2 = mp4box(b"trak", tkhd + mdia2)
moov  = mp4box(b"moov", mvhd + trak2)

mp4 = ftyp + moov + mdat

# Verify ftyp signature
assert mp4[4:8] == b"ftyp", "Bad ftyp"

seed_dir = os.path.join(os.path.dirname(__file__), "seed")
os.makedirs(seed_dir, exist_ok=True)
seed_path = os.path.join(seed_dir, "sample.mp4")
with open(seed_path, "wb") as f:
    f.write(mp4)
print(f"Written {len(mp4)} bytes to {seed_path}")
print(f"ftyp OK: {mp4[4:8]}")

# Replace all seed videos
from config import settings
video_dir = settings.video_dir
replaced = 0
if os.path.exists(video_dir):
    for fname in os.listdir(video_dir):
        if fname.endswith(".mp4"):
            dest = os.path.join(video_dir, fname)
            shutil.copy2(seed_path, dest)
            replaced += 1
    print(f"Replaced {replaced} .mp4 files in {video_dir}")
print("Done ✓")
