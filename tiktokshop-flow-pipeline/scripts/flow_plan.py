"""Turn the existing two storyboard formats into ordered Google Flow Web actions."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from check_policy import check_entries, extract_text_entries, job_text_entries

PIPELINE = Path(__file__).resolve().parents[1]
ROOT = PIPELINE.parent
sys.path.insert(0, str(ROOT / "tiktokshop-omni-studio" / "scripts"))
from pipeline_helper import (CONFIG_DIR, FLOW_DIR, FORBIDDEN_PROMPT_PATTERNS, classify_asset,
                             get_product, load_json, product_files, sha256_file)

FLOW_URL = "https://flow.google.com/"
OMNI = "Omni Flash 1.2"
VEO = "Veo 3.1 Lite"
PROFILE = load_json(CONFIG_DIR / "shop_profile.json")["omni_flash"]
LOW_RES_DIRECTION = (
    "Keep the featured garment or detail large and in focus within each planned shot. "
    "Use a quiet background, steady exposure and controlled movement without motion smear. "
    "Preserve the reference colors, seams and texture. Avoid added grain, flicker and sharpening halos. "
    "Keep garment details and hands away from the lower right corner."
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def clean_id(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,119}", value),
            f"Mã không hợp lệ: {value!r}")
    return value


def text_field(obj, name):
    val = obj.get(name)
    require(isinstance(val, str) and val.strip(), f"Thiếu {name}")
    return val.strip()


def image_extension(path: Path) -> str:
    """Only stage ordinary named image files. No URLs, QC posters or renamed secrets."""
    require(not path.is_symlink() and path.is_file(), f"Thiếu ảnh hoặc liên kết không hợp lệ: {path}")
    require(classify_asset(path.name) != "QC", f"Không dùng poster QC: {path.name}")
    with path.open("rb") as src:
        head = src.read(12)
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    raise ValueError(f"Ảnh không đúng định dạng PNG, JPG hoặc WebP: {path.name}")


def sources(paths: list[Path]) -> list[dict]:
    require(1 <= len(paths) <= min(6, PROFILE["max_reference_images"]), "Cần từ 1 đến 6 ảnh.")
    inputs = []
    hashes = set()
    for path in paths:
        ext = image_extension(path)
        require(path.suffix.lower().replace(".jpeg", ".jpg") == ext, f"Sai đuôi tệp: {path.name}")
        img = path.resolve()
        digest = sha256_file(img)
        require(digest not in hashes, f"Ảnh trùng nội dung: {path.name}")
        hashes.add(digest)
        inputs.append({"path": str(img), "sha256": digest})
    return inputs


def omni_price(seconds: int, resolution: str) -> int:
    # Google Flow Help 16526234. The displayed price in the project is authoritative.
    require(type(seconds) is int and 3 <= seconds <= 15, "Omni Flash cần thời lượng 3–15 giây.")
    require(resolution in {"360p", "720p"}, "Chỉ tạo ở 360p hoặc 720p. Nâng độ phân giải là bước riêng.")
    return (seconds + max(0, seconds - 10)) * (3 if resolution == "720p" else 1)


def policy(entries):
    errors, warnings = check_entries(entries)
    require(not errors, "Lỗi nội dung: " + ", ".join(f"{x['location']} {x['match']}" for x in errors))
    return [f"{x['location']}: {x['reason']}" for x in warnings]


def product_tasks(code: str, variant: str, resolution: str | None):
    product = get_product(code)
    files = product_files(product)
    require(files.jobs.is_file(), f"{code} chưa có jobs.json. Hãy chuẩn bị ảnh và kịch bản trước.")
    jobs = load_json(files.jobs)
    require(isinstance(jobs, list) and jobs and all(isinstance(j, dict) for j in jobs),
            "Batch phải là danh sách kịch bản.")
    require(variant in ("ALL", "A", "B", "C", "D", "E"), "Chọn A–E hoặc ALL.")
    tasks = []
    selected = []
    allowed = (files.assets.resolve(), (FLOW_DIR / "00_shared_models").resolve(),
               (CONFIG_DIR.parent / "00_MODELS").resolve())
    for i, job in enumerate(jobs, 1):
        output = Path(text_field(job, "output")).name
        # Some S10 exports have no ID. Keep KB numbers stable even after reordering.
        kb = re.search(r"(?:^|-)KB([1-5])(?:[-.]|$)", output, re.I)
        number = int(kb[1]) if kb else i
        require(number <= 5, f"Không xác định được KB cho {output}")
        letter = "ABCDE"[number-1]
        if variant not in ("ALL", letter):
            continue
        key = f"{product['code']}-KB{number}-{letter}"
        require(job.get("id", key) == key, f"Mã KB và tên tệp không khớp: {key}")
        require(output.endswith(".mp4") and clean_id(output[:-4]), f"Tên video không hợp lệ: {output}")
        require(job.get("aspect_ratio") == "9:16", f"{key} cần khung dọc 9:16.")
        require(not job.get("first_frame") and not job.get("last_frame"),
                f"{key} dùng Ingredients, không trộn với Frames.")
        require(job.get("model", PROFILE["model"]) == "gemini-omni-1.2-flash",
                f"Chưa hỗ trợ mô hình trong {key}.")
        prompt = text_field(job, "prompt")
        require(not any(re.search(pat, prompt, re.I) for pat in FORBIDDEN_PROMPT_PATTERNS),
                f"Cần sửa từ hoặc thẻ tham chiếu trong {key}.")
        raw = job.get("image")
        refs = [raw] if isinstance(raw, str) else raw
        require(isinstance(refs, list) and all(isinstance(p, str) for p in refs), f"Sai danh sách ảnh {key}.")
        paths = []
        for ref in refs:
            path = files.jobs.parent / ref
            resolved = path.resolve()
            require(not Path(ref).is_absolute() and resolved.is_relative_to(ROOT)
                    and any(resolved.is_relative_to(base) for base in allowed),
                    f"Ảnh ngoài thư mục sản phẩm hoặc model: {ref}")
            paths.append(path)
        src_res = job.get("resolution", PROFILE["default_resolution"])
        require(src_res in {"360p", "720p", "1080p"}, f"Độ phân giải không hợp lệ: {src_res}")
        # Legacy 1080p is a delivery target, not a native Flow generation option.
        res = resolution or (PROFILE["default_resolution"] if src_res == "1080p" else src_res)
        seconds = job.get("duration")
        tasks.append(dict(id=key, mode="Ingredients", model=OMNI, prompt=prompt, inputs=sources(paths),
                          duration=seconds, resolution=res, source_resolution=src_res,
                          estimated_credits=omni_price(seconds, res), output=output))
        selected.append(job)
    require(tasks, f"Không tìm thấy kịch bản {variant} của {code}.")
    return tasks, policy(job_text_entries(selected))


def campaign_tasks(source: Path, hook: str | None, photos: list[Path], resolution: str | None):
    """Keyframe → Frames, one selected opening plus the shared body."""
    data = load_json(source)
    require(isinstance(data, dict) and data.get("aspect_ratio") == "9:16", "Cần chiến dịch dọc 9:16.")
    hooks, body = data.get("hooks"), data.get("body_scenes")
    require(isinstance(hooks, list) and isinstance(body, list) and
            all(isinstance(s, dict) for s in hooks + body), "Kiểm tra hooks và body_scenes.")
    chosen = [s for s in hooks if s.get("hook_id") == hook] if hook else hooks[:1]
    require(len(chosen) == 1 or (not hook and not hooks and body), "Không tìm thấy một hook duy nhất.")
    model = data.get("recommended_flow_model", "veo-3.1-lite")
    require(model in ("veo-3.1-lite", "gemini-omni-1.2-flash"), f"Chưa hỗ trợ {model}.")
    veo = model == "veo-3.1-lite"
    res = resolution or ("720p" if veo else "360p")
    refs = sources(photos)
    warnings = policy(extract_text_entries(source))
    warnings += policy([(str(i), text_field(s, key)) for i, s in enumerate(chosen + body, 1)
                        for key in ("image_prompt", "video_prompt")])
    images, clips = [], []
    for scene in chosen + body:
        sid = clean_id(scene.get("hook_id", scene.get("scene_id")))
        duration = scene.get("duration_sec")
        require(type(duration) is int and duration > 0, f"Thời lượng sai: {sid}")
        if veo:
            require(duration <= 8 and res == "720p", "Veo 3.1 Lite dùng Frames ở 720p, tối đa 8 giây.")
            seconds = next(n for n in (4, 6, 8) if n >= duration)
            price = 10  # Pro baseline. Use the lower quote for eligible accounts.
        else:
            seconds = duration
            price = omni_price(seconds, res)
        images.append(dict(id=f"image-{sid}", mode="Image", model="Nano Banana",
                           prompt=text_field(scene, "image_prompt"), inputs=refs,
                           estimated_credits=0, output=f"{sid}.png"))
        clips.append(dict(id=f"video-{sid}", mode="Frames", model=VEO if veo else OMNI,
                          prompt=text_field(scene, "video_prompt"), inputs=[{"from": f"image-{sid}"}],
                          duration=seconds, trim_to=duration, resolution=res,
                          estimated_credits=price, output=f"{sid}.mp4"))
    return images + clips, warnings


def plan(args):
    economy = getattr(args, "economy", None)
    optimize = getattr(args, "optimize_360p", False) or bool(economy)
    if optimize:
        require(not args.campaign and args.resolution in (None, "360p"),
                "--optimize-360p chỉ dành cho mã hàng ở 360p.")
    if args.campaign:
        require(not args.code and not args.variant, "Chọn mã sản phẩm hoặc chiến dịch.")
        tasks, warnings = campaign_tasks(args.campaign, args.hook, args.reference, args.resolution)
    else:
        require(args.code and not args.hook and not args.reference, "Cần mã sản phẩm hoặc --campaign.")
        tasks, warnings = product_tasks(args.code, args.variant or "A",
                                        "360p" if optimize else args.resolution)
        if economy:
            from flow_savings import adapt
            tasks, messages = adapt(tasks, args.code, economy)
            warnings += messages
    result = batch_plan(tasks, warnings, budget=args.budget, optimize=optimize, economy=economy)
    if args.campaign:
        data = load_json(args.campaign)
        result["campaign_id"] = clean_id(data.get("campaign_id") or args.campaign.stem)
        result["variant"] = clean_id(args.hook or (data["hooks"][0]["hook_id"] if data["hooks"] else "main"))
    return result


def batch_plan(tasks, warnings, *, budget=None, optimize=False, economy=None, direction=LOW_RES_DIRECTION):
    """Use the same credit calculation and draft guardrails for every storyboard source."""
    require(len({t["id"] for t in tasks}) == len({t["output"] for t in tasks}) == len(tasks),
            "Trùng mã tác vụ hoặc tệp đầu ra.")
    require(PROFILE["provider"] == "google_flow_web" and PROFILE["outputs_per_prompt"] == 1,
            "Cấu hình yêu cầu Google Flow Web và một kết quả mỗi lần.")
    estimate = sum(t["estimated_credits"] for t in tasks)
    require(budget is None or budget >= estimate, f"Vượt ngân sách. Ước tính {estimate} credit.")
    result = {"provider": PROFILE["provider"], "url": FLOW_URL, "aspect_ratio": "9:16", "outputs": 1,
              "budget": budget, "estimated_credits": estimate, "warnings": warnings, "tasks": tasks}
    if optimize:
        for task in tasks:
            task["prompt"] += "\n" + direction
        originals = [t for t in tasks if t["mode"] != "Extend"]
        high = sum(omni_price(15 if economy else t["duration"], "720p") for t in originals)
        result["credit_comparison"] = {
            "native_720p": high, "saved_vs_720p": high - estimate,
            "local_finish": 0,
            "optional_flow_upscale_1080p": sum(max(0, t["duration"] - 10) for t in tasks),
            "note": "Chỉ ước tính. Xem báo giá trên Flow. Không tự mua hoặc nâng độ phân giải.",
        }
        if economy:
            result["economy"] = economy
            result["deliverables"] = len(originals)
            result["credit_comparison"].update(
                saved_vs_360p=omni_price(15, "360p")*len(originals)-estimate,
                optional_flow_upscale_1080p=5*len(originals) if economy == "extend" else 0)
        elif all(t["duration"] == 15 for t in tasks):
            result["credit_comparison"]["manual_10s_plus_extend_5s"] = (omni_price(10, "360p") + 5) * len(tasks)
    return result
