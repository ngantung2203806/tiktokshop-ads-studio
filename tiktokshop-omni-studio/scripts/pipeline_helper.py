#!/usr/bin/env python3
"""
TikTok Shop Omni Flash 15s — Pipeline Helper & Pre-flight Validator.
Zero external dependencies (Python 3.10+ standard library only).

Commands:
  python scripts/pipeline_helper.py status
  python scripts/pipeline_helper.py init S04
  python scripts/pipeline_helper.py scan S10
  python scripts/pipeline_helper.py validate S10
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
MODELS_DIR = ROOT / "00_MODELS"
PRODUCTS_DIR = ROOT / "products"
FLOW_DIR = ROOT.parent / "tiktokshop-google-flow"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
FORBIDDEN_PROMPT_PATTERNS = [
    r"<FIRST_FRAME>",
    r"<LAST_FRAME>",
    r"<IMAGE_REF_\d+>",
    r"<VIDEO_REF_\d+>",
    r"\[# Sources",
    r"\bk-?pop\s+idol\b",
    r"\bcelebrity\b",
    r"\bsupermodel\b",
]


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_product(code: str) -> dict:
    reg = load_json(CONFIG_DIR / "products_registry.json")
    code_up = code.strip().upper()
    for p in reg["products"]:
        if p["code"].upper() == code_up:
            return p
    raise SystemExit(f"[ERROR] Khong tim thay ma san pham '{code}' trong config/products_registry.json")


@dataclass(frozen=True)
class ProductFiles:
    jobs: Path
    assets: Path
    script: Path
    outputs: Path


def product_files(product: dict) -> ProductFiles:
    """Use the active Flow batch first. Relative images belong to the JSON's directory."""
    code = product["code"]
    folder = FLOW_DIR / code
    scripts = folder / "02_scripts_prompts"
    batch = scripts / f"{code}-jobs.json"
    if batch.is_file():
        return ProductFiles(batch, folder / "01_images", scripts / f"{code}-Kich-ban.txt", folder / "outputs")
    folder = PRODUCTS_DIR / product["slug"]
    return ProductFiles(folder / "jobs.json", folder / "assets", folder / "kich_ban_5_video_15s.md",
                        folder / "outputs")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def classify_asset(filename: str) -> str:
    upper = filename.upper()
    if "MODEL_" in upper:
        return "MODEL"
    for prefix in ("SP", "TK", "CT", "MD", "QC", "VD"):
        if re.search(rf"(^|[-_ ]){prefix}\d+", upper):
            return prefix
    return "OTHER"


def cmd_status(_args: argparse.Namespace) -> int:
    profile = load_json(CONFIG_DIR / "shop_profile.json")
    reg = load_json(CONFIG_DIR / "products_registry.json")

    model_nu = MODELS_DIR / profile["shared_models"]["female"]["filename"]
    model_nam = MODELS_DIR / profile["shared_models"]["male"]["filename"]

    print("=== TIKTOK SHOP OMNI FLASH 15s STUDIO STATUS ===")
    print(f"Workspace : {ROOT}")
    print(f"MODEL_NU  : {'[OK]' if model_nu.exists() else '[MISSING]'} {model_nu.relative_to(ROOT)}")
    print(f"MODEL_NAM : {'[OK]' if model_nam.exists() else '[MISSING]'} {model_nam.relative_to(ROOT)}")
    print()

    header = f"{'Ma':<5} {'Dot':<16} {'Loai':<7} {'Local Img':<10} {'Kich ban':<9} {'jobs.json':<10} {'MP4':<5} Ten san pham"
    print(header)
    print("-" * len(header))

    for p in reg["products"]:
        files = product_files(p)
        assets_dir = files.assets
        outputs_dir = files.outputs
        img_count = sum(1 for x in assets_dir.iterdir() if x.is_file() and x.suffix.lower() in IMAGE_EXTS) if assets_dir.exists() else 0
        kb_ok = "YES" if files.script.is_file() else "-"
        jobs_ok = "YES" if files.jobs.is_file() else "-"
        mp4_count = sum(1 for x in outputs_dir.glob("*.mp4")) if outputs_dir.exists() else 0
        print(f"{p['code']:<5} {p['wave']:<16} {p['category']:<7} {img_count:<10} {kb_ok:<9} {jobs_ok:<10} {mp4_count:<5} {p['name']}")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    p = get_product(args.code)
    pdir = PRODUCTS_DIR / p["slug"]
    (pdir / "assets").mkdir(parents=True, exist_ok=True)
    (pdir / "outputs").mkdir(parents=True, exist_ok=True)

    meta_path = pdir / "product_meta.json"
    if not meta_path.exists():
        meta_path.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[OK] Da khoi tao thu muc san pham: {pdir}")
    print(f"  - Assets : {pdir / 'assets'}")
    print(f"  - Outputs: {pdir / 'outputs'}")
    print(f"  - Drive ID: {p['drive_folder_id']}")
    print(f"  - Lenh kiem tra Drive: gdrive readonly ls {p['drive_folder_id']} --json")
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    p = get_product(args.code)
    assets_dir = product_files(p).assets
    if not assets_dir.exists():
        print(f"[WARN] Chua co thu muc {assets_dir}. Chay 'init {p['code']}' truoc.")
        return 1

    files = sorted(x for x in assets_dir.iterdir() if x.is_file() and x.suffix.lower() in IMAGE_EXTS)
    print(f"=== SCAN ASSETS: {p['code']} ({p['name']}) — {len(files)} anh ===")

    by_hash: dict[str, list[str]] = {}
    usable, ref_only, excluded = [], [], []

    for f in files:
        tag = classify_asset(f.name)
        h = sha256_file(f)
        by_hash.setdefault(h, []).append(f.name)
        if tag in ("SP", "TK", "CT", "OTHER"):
            usable.append((tag, f.name, f.stat().st_size))
        elif tag == "MD":
            ref_only.append((tag, f.name, f.stat().st_size))
        else:
            excluded.append((tag, f.name, f.stat().st_size))

    print(f"\n[+] Anh sach dung cho Omni Flash ({len(usable)}):")
    for tag, name, size in usable:
        print(f"    - [{tag}] {name} ({size/1024:.1f} KB)")

    if ref_only:
        print(f"\n[~] Anh mau cu chi tham khao ({len(ref_only)}):")
        for tag, name, size in ref_only:
            print(f"    - [{tag}] {name} ({size/1024:.1f} KB)")

    if excluded:
        print(f"\n[!] Anh QC loai tru khoi Omni Flash ({len(excluded)}):")
        for tag, name, size in excluded:
            print(f"    - [{tag}] {name} ({size/1024:.1f} KB)")

    dups = [names for names in by_hash.values() if len(names) > 1]
    if dups:
        print("\n[WARN] Phat hien anh trung noi dung 100% (tranh dua ca 2 vao cung 1 job):")
        for group in dups:
            print("    - " + " == ".join(group))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    profile = load_json(CONFIG_DIR / "shop_profile.json")
    p = get_product(args.code)
    jobs_path = product_files(p).jobs
    pdir = jobs_path.parent

    if not jobs_path.exists():
        print(f"[ERROR] Khong tim thay {jobs_path}")
        return 1

    try:
        jobs = load_json(jobs_path)
    except Exception as exc:
        print(f"[ERROR] Loi doc JSON: {exc}")
        return 1

    if not isinstance(jobs, list) or not jobs:
        print("[ERROR] jobs.json phai la mot mang JSON khong rong.")
        return 1

    errors: list[str] = []
    warnings: list[str] = []
    max_imgs = int(profile["omni_flash"]["max_reference_images"])

    print(f"=== PRE-FLIGHT VALIDATION: {p['code']} ({len(jobs)} jobs) ===")

    for idx, job in enumerate(jobs, 1):
        prefix = f"Job #{idx}"
        if not isinstance(job, dict):
            errors.append(f"{prefix}: Can mot object JSON.")
            continue
        prompt = str(job.get("prompt", "")).strip()
        if not prompt:
            errors.append(f"{prefix}: Thieu prompt.")
        else:
            for pat in FORBIDDEN_PROMPT_PATTERNS:
                if re.search(pat, prompt, flags=re.IGNORECASE):
                    warnings.append(f"{prefix}: Prompt chua tu/tag khong khuyen nghi khop mau '{pat}'.")
            if "literal starting frame" not in prompt.lower() and not job.get("first_frame"):
                warnings.append(f"{prefix}: Nen ghi ro 'rather than literal starting frames' khi dung R2V flat-lay.")

        ar = job.get("aspect_ratio")
        if ar != "9:16":
            errors.append(f"{prefix}: aspect_ratio='{ar}' (TikTok Shop bat buoc '9:16').")

        dur = job.get("duration")
        if not isinstance(dur, int) or dur < 3 or dur > 15:
            errors.append(f"{prefix}: duration='{dur}' (phai la so nguyen 3..15).")
        elif dur > 10 and job.get("first_frame") and job.get("last_frame"):
            errors.append(f"{prefix}: first_frame+last_frame chi ho tro toi da 10s (dang dat {dur}s).")

        imgs = job.get("image") or []
        if isinstance(imgs, str):
            imgs = [imgs]
        if not isinstance(imgs, list) or not all(isinstance(img, str) for img in imgs):
            errors.append(f"{prefix}: image khong hop le.")
            continue
        if len(imgs) > max_imgs:
            errors.append(f"{prefix}: Co {len(imgs)} anh tham chieu (vuot gioi han toi da {max_imgs} anh cua Omni Flash).")
        if len(imgs) == 0:
            warnings.append(f"{prefix}: Khong co anh tham chieu nao.")

        for img_rel in imgs:
            img_path = Path(img_rel)
            if not img_path.is_absolute():
                img_path = (pdir / img_rel).resolve()
            if not img_path.is_file():
                errors.append(f"{prefix}: Thieu tep anh '{img_rel}' -> {img_path}")

        default_res = str(profile["omni_flash"].get("default_resolution", "360p")).lower()
        res = str(job.get("resolution", default_res)).lower()
        if res not in {"360p", "720p", "1080p"}:
            errors.append(f"{prefix}: resolution='{res}' khong hop le.")
        elif res == "720p" and res != default_res:
            warnings.append(
                f"{prefix}: resolution='{res}' cao hon muc mac dinh tiet kiem '{default_res}' (can nhac giam ve '{default_res}' de tiet kiem credit)."
            )

    if warnings:
        print(f"\n[WARNINGS: {len(warnings)}]")
        for w in warnings:
            print(f"  - {w}")

    if errors:
        print(f"\n[ERRORS: {len(errors)}] — KHONG NEN RENDER TRUOC KHI SUA:")
        for e in errors:
            print(f"  - {e}")
        return 2

    print("\n[PASS] Tat ca dieu kien ky thuat deu HOP LE!")
    print("Google Flow Web via ChatGPT - preview only, no credits spent:")
    print(f'  cd "{ROOT.parent}"')
    print(f'  python tiktokshop-flow-pipeline/scripts/flow_direct.py plan {p["code"]} --variant A')
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="TikTok Shop Omni Flash 15s Pipeline Helper")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Xem trang thai toan bo S01-S11+ va 00_MODELS")

    p_init = sub.add_parser("init", help="Khoi tao thu muc cuc bo cho 1 ma san pham")
    p_init.add_argument("code", help="Ma san pham, vi du: S04, S10, S11")

    p_scan = sub.add_parser("scan", help="Quet va phan loai anh san pham (phat hien trung lap & QC)")
    p_scan.add_argument("code", help="Ma san pham, vi du: S10")

    p_val = sub.add_parser("validate", help="Kiem dinh pre-flight jobs.json truoc khi render")
    p_val.add_argument("code", help="Ma san pham, vi du: S10")

    args = parser.parse_args()
    if args.cmd == "status":
        return cmd_status(args)
    if args.cmd == "init":
        return cmd_init(args)
    if args.cmd == "scan":
        return cmd_scan(args)
    if args.cmd == "validate":
        return cmd_validate(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
