"""Extract container metadata, encoder tags, C2PA markers, and AI tool signatures."""

from __future__ import annotations

import json
import os
import re
import struct
import subprocess
from typing import Dict, List

from ..schemas import MetadataSignals

AI_TOOL_PATTERNS: Dict[str, re.Pattern[str]] = {
    "Kling AI": re.compile(r"\bkling(?:ai)?\b", re.IGNORECASE),
    "Runway Gen": re.compile(r"\brunway(?:ml)?\b|\bgen-[234]\b", re.IGNORECASE),
    "Sora": re.compile(r"\bsora\b", re.IGNORECASE),
    "OpenAI": re.compile(r"\bopenai\b", re.IGNORECASE),
    "HeyGen": re.compile(r"\bheygen\b", re.IGNORECASE),
    "Luma Dream Machine": re.compile(r"\bluma(?:labs)?\b|\bdream\s*machine\b", re.IGNORECASE),
    "Pika": re.compile(r"\bpika(?:labs)?\b", re.IGNORECASE),
    "Midjourney": re.compile(r"\bmidjourney\b", re.IGNORECASE),
    "Hailuo / MiniMax": re.compile(r"\bhailuo\b|\bminimax\b", re.IGNORECASE),
    "Veo / Google AI": re.compile(r"\bgoogle\s*veo\b|\bveo[-_\s]?[123]\b|\bgemini-omni\b|\blyria\b", re.IGNORECASE),
    "CapCut AI": re.compile(r"\bcapcut\b|\bjianying\b|\bbytedance\b", re.IGNORECASE),
    "ElevenLabs": re.compile(r"\belevenlabs\b", re.IGNORECASE),
    "Edge-TTS / Azure Neural": re.compile(r"\bedge[-_]?tts\b|\bmicrosoft\s*speech\b", re.IGNORECASE),
    "HyperFrames": re.compile(r"\bhyperframes\b", re.IGNORECASE),
}

C2PA_BYTE_MARKERS = [
    b"c2pa",
    b"jumb",
    b"c2ma",
    b"c2cl",
    b"TrainedAlgorithmicMedia",
    b"digitalCapture",
    b"c2pa.actions",
    b"c2pa.assertions",
    b"adobe:ns:meta",
]


def _read_mp4_metadata_atoms(video_path: str, max_meta_bytes: int = 4 * 1024 * 1024) -> bytes:
    """Walk top-level ISO BMFF / MP4 atoms and collect only non-mdat metadata boxes."""
    file_size = os.path.getsize(video_path)
    collected: List[bytes] = []
    total_read = 0

    with open(video_path, "rb") as f:
        pos = 0
        # Check if file starts with MP4/MOV atom header; if not (e.g. WebM/MKV), read small header
        head = f.read(12)
        if len(head) < 8 or head[4:8] not in (b"ftyp", b"moov", b"mdat", b"free", b"skip", b"wide", b"uuid", b"jumb"):
            f.seek(0)
            return f.read(min(file_size, 128 * 1024))

        while pos + 8 <= file_size and total_read < max_meta_bytes:
            f.seek(pos)
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            box_size, box_type = struct.unpack(">I4s", hdr)
            header_len = 8
            if box_size == 1:
                ext = f.read(8)
                if len(ext) < 8:
                    break
                box_size = struct.unpack(">Q", ext)[0]
                header_len = 16
            elif box_size == 0:
                box_size = file_size - pos

            if box_size < header_len or pos + box_size > file_size:
                break

            # Skip compressed media stream payloads to prevent random byte false positives
            if box_type not in (b"mdat", b"free", b"skip", b"wide"):
                to_read = min(box_size, max_meta_bytes - total_read)
                f.seek(pos)
                data = f.read(to_read)
                collected.append(data)
                total_read += len(data)

            pos += box_size

    return b"".join(collected)


def _scan_binary_markers(video_path: str) -> tuple[bool, List[str], List[str]]:
    """Scan container metadata atoms (excluding mdat) for C2PA JUMBF boxes, XMP, and AI generator strings."""
    blob = _read_mp4_metadata_atoms(video_path)
    if not blob:
        return False, [], []

    c2pa_hits: List[str] = []
    for marker in C2PA_BYTE_MARKERS:
        if marker in blob:
            c2pa_hits.append(marker.decode("ascii", errors="ignore"))

    has_c2pa = any(m in c2pa_hits for m in ("c2pa", "c2ma", "c2cl", "TrainedAlgorithmicMedia", "c2pa.actions"))

    ascii_text = re.sub(rb"[^\x20-\x7e]+", b" ", blob).decode("ascii", errors="ignore")
    tool_hits: List[str] = []
    for tool_name, pattern in AI_TOOL_PATTERNS.items():
        if pattern.search(ascii_text):
            tool_hits.append(tool_name)

    return has_c2pa, sorted(set(c2pa_hits)), sorted(set(tool_hits))


def _parse_fps(rate_str: str) -> float:
    if not rate_str or rate_str == "0/0":
        return 0.0
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        try:
            d = float(den)
            return round(float(num) / d, 3) if d > 0 else 0.0
        except ValueError:
            return 0.0
    try:
        return round(float(rate_str), 3)
    except ValueError:
        return 0.0


def extract_metadata_signals(video_path: str) -> MetadataSignals:
    """Run ffprobe + binary container atom scan on an MP4/MOV video file."""
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video not found: {video_path}")

    file_size = os.path.getsize(video_path)
    signals = MetadataSignals(file_size_bytes=file_size)

    try:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                video_path,
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=20,
        )
        probe = json.loads(proc.stdout)
    except Exception:
        probe = {}

    fmt = probe.get("format", {})
    streams = probe.get("streams", [])

    try:
        signals.duration_sec = round(float(fmt.get("duration", 0.0) or 0.0), 3)
    except ValueError:
        signals.duration_sec = 0.0

    try:
        signals.bitrate_kbps = round(float(fmt.get("bit_rate", 0.0) or 0.0) / 1000.0, 2)
    except ValueError:
        signals.bitrate_kbps = 0.0

    tags: Dict[str, str] = {}
    for k, v in (fmt.get("tags") or {}).items():
        tags[str(k)] = str(v)

    for s in streams:
        codec_type = s.get("codec_type")
        if codec_type == "video" and not signals.video_codec:
            signals.video_codec = str(s.get("codec_name", ""))
            signals.width = int(s.get("width", 0) or 0)
            signals.height = int(s.get("height", 0) or 0)
            signals.fps = _parse_fps(str(s.get("avg_frame_rate") or s.get("r_frame_rate") or "0"))
        elif codec_type == "audio" and not signals.audio_codec:
            signals.audio_codec = str(s.get("codec_name", ""))
        for k, v in (s.get("tags") or {}).items():
            tags[f"{codec_type}.{k}"] = str(v)

    if signals.width > 0 and signals.height > 0:
        signals.aspect_ratio = round(signals.width / signals.height, 4)
        signals.is_vertical_9_16 = signals.height > signals.width and 0.48 <= signals.aspect_ratio <= 0.65

    signals.encoder_tags = tags

    has_c2pa, c2pa_markers, binary_tools = _scan_binary_markers(video_path)
    signals.has_c2pa_manifest = has_c2pa
    signals.c2pa_markers = c2pa_markers

    tag_blob = " ".join(f"{k}={v}" for k, v in tags.items())
    tag_tools: List[str] = []
    for tool_name, pattern in AI_TOOL_PATTERNS.items():
        if pattern.search(tag_blob):
            tag_tools.append(tool_name)

    signals.creation_tool_hits = sorted(set(tag_tools + binary_tools))
    signals.detected_ai_tools = [
        t for t in signals.creation_tool_hits if t not in ("CapCut AI", "HyperFrames")
    ]

    return signals
