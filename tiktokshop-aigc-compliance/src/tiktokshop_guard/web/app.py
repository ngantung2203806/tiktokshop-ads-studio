"""FastAPI backend serving the TikTok Shop AIGC Guard v2 Dashboard, Auto-Fix, Feedback Loop, and Appeal Kit APIs."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ..appeal import generate_appeal_kit
from ..feedback import (
    append_feedback,
    delete_feedback,
    feedback_summary,
    list_feedback,
    parse_violation_ticket_image,
    parse_violation_ticket_text,
)
from ..ml import get_cached_bundle, train_and_save_models
from ..pipeline import audit_video
from ..policies import load_policy_catalog
from ..remediation import DEFAULT_REMEDIATED_DIR, remediate_video
from ..schemas import AppealRequest, AuditReport, RemediationOptions

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="TikTok Shop AIGC Compliance Guard v2",
    version="2.0.0",
    description="API kiểm tra video tiếp thị TikTok Shop, học từ án phạt thật, tự động sửa video (FFmpeg) và tạo Hồ sơ Kháng nghị.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def serve_dashboard():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Dashboard UI not found")
    return FileResponse(str(index_path))


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "tiktokshop-aigc-guard", "version": "2.0.0"}


@app.get("/api/policies")
async def get_policies():
    return JSONResponse(load_policy_catalog())


@app.get("/api/model-info")
async def get_model_info():
    _, metrics = await run_in_threadpool(get_cached_bundle)
    return JSONResponse(metrics)


@app.post("/api/train")
async def retrain_models(samples: int = Form(1800), seed: int = Form(42)):
    samples = max(300, min(10000, int(samples)))
    metrics = await run_in_threadpool(train_and_save_models, n_samples=samples, seed=seed)
    await run_in_threadpool(get_cached_bundle, None, True)
    return JSONResponse(metrics)


@app.post("/api/audit")
async def audit_uploaded_video(
    video: UploadFile = File(...),
    declared_aigc_toggle: bool = Form(False),
    enable_asr: bool = Form(True),
    enable_ocr: bool = Form(True),
    use_gemini: bool = Form(False),
    gemini_api_key: Optional[str] = Form(None),
    llm_provider: str = Form("auto"),
    openai_api_key: Optional[str] = Form(None),
    openai_model: Optional[str] = Form(None),
    whisper_model: Optional[str] = Form(None),
    chr_score: int = Form(200),
    risk_mode: str = Form("auto"),
):
    filename = video.filename or "upload.mp4"
    ext = Path(filename).suffix.lower() or ".mp4"
    if ext not in (".mp4", ".mov", ".mkv", ".webm", ".avi"):
        raise HTTPException(status_code=400, detail="Định dạng file không hỗ trợ. Vui lòng tải lên .mp4, .mov, .mkv hoặc .webm.")

    tmp_dir = tempfile.mkdtemp(prefix="tts_guard_")
    tmp_path = os.path.join(tmp_dir, f"input{ext}")
    try:
        with open(tmp_path, "wb") as out_f:
            shutil.copyfileobj(video.file, out_f)

        report = await run_in_threadpool(
            audit_video,
            video_path=tmp_path,
            declared_aigc_toggle=declared_aigc_toggle,
            enable_asr=enable_asr,
            enable_ocr=enable_ocr,
            whisper_model=whisper_model or None,
            gemini_api_key=gemini_api_key or None,
            use_gemini=use_gemini,
            llm_provider=llm_provider,
            openai_api_key=openai_api_key or None,
            openai_model=openai_model or None,
            chr_score=chr_score,
            risk_mode=risk_mode,
        )
        report.video_filename = filename
        return JSONResponse(report.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi phân tích video: {exc}") from exc
    finally:
        await video.close()
        shutil.rmtree(tmp_dir, ignore_errors=True)


# --- UPGRADE 1: FEEDBACK LOOP & VIOLATION TICKET PARSER ---


@app.post("/api/feedback/parse-ticket")
async def parse_ticket_endpoint(
    ticket_text: str = Form(""),
    ticket_image: Optional[UploadFile] = File(None),
):
    if ticket_image is not None and ticket_image.filename:
        ext = Path(ticket_image.filename).suffix.lower() or ".png"
        tmp_dir = tempfile.mkdtemp(prefix="tts_ticket_")
        tmp_img = os.path.join(tmp_dir, f"ticket{ext}")
        try:
            with open(tmp_img, "wb") as out_f:
                shutil.copyfileobj(ticket_image.file, out_f)
            parsed = await run_in_threadpool(parse_violation_ticket_image, tmp_img)
            return JSONResponse(parsed.model_dump())
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Không thể đọc ảnh thông báo: {exc}") from exc
        finally:
            await ticket_image.close()
            shutil.rmtree(tmp_dir, ignore_errors=True)

    if not ticket_text.strip():
        raise HTTPException(status_code=400, detail="Vui lòng nhập nội dung hoặc tải lên ảnh thông báo vi phạm.")
    parsed = await run_in_threadpool(parse_violation_ticket_text, ticket_text)
    return JSONResponse(parsed.model_dump())


@app.get("/api/feedback")
async def get_feedback_list():
    records = await run_in_threadpool(list_feedback, None, 100)
    summary = await run_in_threadpool(feedback_summary, None)
    return JSONResponse({
        "summary": summary,
        "records": [r.model_dump() for r in records],
    })


@app.delete("/api/feedback/{feedback_id}")
async def remove_feedback_item(feedback_id: str):
    ok = await run_in_threadpool(delete_feedback, feedback_id, None)
    if not ok:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi phản hồi.")
    return JSONResponse({"deleted": True, "feedback_id": feedback_id})


@app.post("/api/feedback")
async def submit_feedback(
    tiktok_outcome: str = Form(...),
    points_deducted: int = Form(0),
    tiktok_reason_raw: str = Form(""),
    mapped_rule_ids: str = Form(""),
    is_false_positive_appeal: bool = Form(False),
    declared_aigc_toggle: bool = Form(False),
    video_filename: str = Form("uploaded_video.mp4"),
    feature_vector_json: Optional[str] = Form(None),
    video: Optional[UploadFile] = File(None),
    auto_retrain: bool = Form(True),
):
    valid_outcomes = ("passed", "low_reach", "cart_removed", "points_deducted", "account_restricted")
    if tiktok_outcome not in valid_outcomes:
        raise HTTPException(status_code=400, detail=f"tiktok_outcome phải thuộc {valid_outcomes}")

    feat_dict = {}
    resolved_filename = video_filename
    if feature_vector_json and feature_vector_json.strip():
        try:
            feat_dict = json.loads(feature_vector_json)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"feature_vector_json không hợp lệ: {exc}") from exc
    elif video is not None and video.filename:
        resolved_filename = video.filename
        ext = Path(video.filename).suffix.lower() or ".mp4"
        tmp_dir = tempfile.mkdtemp(prefix="tts_fb_")
        tmp_path = os.path.join(tmp_dir, f"fb{ext}")
        try:
            with open(tmp_path, "wb") as out_f:
                shutil.copyfileobj(video.file, out_f)
            rep = await run_in_threadpool(
                audit_video,
                video_path=tmp_path,
                declared_aigc_toggle=declared_aigc_toggle,
                enable_asr=False,
                enable_ocr=False,
            )
            feat_dict = rep.feature_vector
        finally:
            await video.close()
            shutil.rmtree(tmp_dir, ignore_errors=True)
    else:
        raise HTTPException(status_code=400, detail="Cần gửi kèm file video hoặc feature_vector_json từ báo cáo vừa kiểm tra.")

    rules = [r.strip().upper() for r in mapped_rule_ids.split(",") if r.strip()]
    rec = await run_in_threadpool(
        append_feedback,
        video_filename=resolved_filename,
        tiktok_outcome=tiktok_outcome,  # type: ignore[arg-type]
        feature_vector=feat_dict,
        points_deducted=points_deducted,
        tiktok_reason_raw=tiktok_reason_raw,
        mapped_rule_ids=rules,
        is_false_positive_appeal=is_false_positive_appeal,
        declared_aigc_toggle=declared_aigc_toggle,
    )

    retrained_metrics = None
    if auto_retrain:
        retrained_metrics = await run_in_threadpool(train_and_save_models, n_samples=1800)
        await run_in_threadpool(get_cached_bundle, None, True)

    summary = await run_in_threadpool(feedback_summary, None)
    return JSONResponse({
        "record": rec.model_dump(),
        "summary": summary,
        "retrained_metrics": retrained_metrics,
    })


# --- UPGRADE 2: AUTO-FIX VIDEO REMEDIATION ---


@app.post("/api/remediate")
async def remediate_uploaded_video(
    video: UploadFile = File(...),
    real_clips: Optional[List[UploadFile]] = File(None),
    strip_metadata: bool = Form(True),
    crop_corners: bool = Form(True),
    add_ai_disclosure_badge: bool = Form(True),
    disclosure_badge_text: str = Form("Nội dung có sử dụng AI · Xem sản phẩm tại giỏ hàng"),
    mute_risky_audio: bool = Form(True),
    refresh_fingerprint: bool = Form(False),
    declared_aigc_toggle: bool = Form(False),
    enable_asr: bool = Form(True),
    enable_ocr: bool = Form(True),
    re_audit: bool = Form(True),
    chr_score: int = Form(200),
    risk_mode: str = Form("auto"),
):
    filename = video.filename or "upload.mp4"
    ext = Path(filename).suffix.lower() or ".mp4"
    tmp_dir = tempfile.mkdtemp(prefix="tts_rem_")
    src_path = os.path.join(tmp_dir, f"src{ext}")
    clip_paths: List[str] = []

    try:
        with open(src_path, "wb") as out_f:
            shutil.copyfileobj(video.file, out_f)

        for idx, clip in enumerate(real_clips or []):
            if not clip or not clip.filename:
                continue
            cext = Path(clip.filename).suffix.lower() or ".mp4"
            cpath = os.path.join(tmp_dir, f"real_clip_{idx}{cext}")
            with open(cpath, "wb") as cf:
                shutil.copyfileobj(clip.file, cf)
            clip_paths.append(cpath)

        opts = RemediationOptions(
            strip_metadata=strip_metadata,
            crop_corners=crop_corners,
            add_ai_disclosure_badge=add_ai_disclosure_badge,
            disclosure_badge_text=disclosure_badge_text,
            mute_risky_audio=mute_risky_audio,
            refresh_fingerprint=refresh_fingerprint,
            interleave_real_clips=len(clip_paths) > 0,
            re_audit=re_audit,
        )

        result = await run_in_threadpool(
            remediate_video,
            video_path=src_path,
            output_path=None,
            options=opts,
            real_clip_paths=clip_paths,
            declared_aigc_toggle=declared_aigc_toggle,
            enable_asr=enable_asr,
            enable_ocr=enable_ocr,
            chr_score=chr_score,
            risk_mode=risk_mode,
        )
        result.source_filename = filename
        payload = result.model_dump()
        payload["download_url"] = f"/api/remediated/{result.output_filename}"
        return JSONResponse(payload)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi tự động sửa video: {exc}") from exc
    finally:
        await video.close()
        for clip in real_clips or []:
            try:
                await clip.close()
            except Exception:
                pass
        shutil.rmtree(tmp_dir, ignore_errors=True)


@app.get("/api/remediated/{filename}")
async def download_remediated_video(filename: str):
    if Path(filename).name != filename or not filename.endswith(".mp4"):
        raise HTTPException(status_code=400, detail="Tên file không hợp lệ.")
    target = DEFAULT_REMEDIATED_DIR / filename
    if not target.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy file video đã sửa.")
    return FileResponse(str(target), media_type="video/mp4", filename=filename)


# --- UPGRADE 3: TIKTOK SHOP APPEAL KIT ---


@app.post("/api/appeal")
async def create_appeal_kit(
    ticket_id: str = Form(""),
    violation_reason_vi: str = Form(""),
    mapped_rule_ids: str = Form(""),
    creator_or_shop_name: str = Form(""),
    product_name: str = Form(""),
    listing_price_vnd: str = Form(""),
    shooting_notes_vi: str = Form(""),
    report_json: Optional[str] = Form(None),
    video: Optional[UploadFile] = File(None),
    declared_aigc_toggle: bool = Form(False),
):
    report: Optional[AuditReport] = None
    if report_json and report_json.strip():
        try:
            report = AuditReport.model_validate_json(report_json)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"report_json không hợp lệ: {exc}") from exc
    elif video is not None and video.filename:
        ext = Path(video.filename).suffix.lower() or ".mp4"
        tmp_dir = tempfile.mkdtemp(prefix="tts_app_")
        tmp_path = os.path.join(tmp_dir, f"appeal{ext}")
        try:
            with open(tmp_path, "wb") as out_f:
                shutil.copyfileobj(video.file, out_f)
            report = await run_in_threadpool(
                audit_video,
                video_path=tmp_path,
                declared_aigc_toggle=declared_aigc_toggle,
                enable_asr=False,
                enable_ocr=False,
            )
            report.video_filename = video.filename
        finally:
            await video.close()
            shutil.rmtree(tmp_dir, ignore_errors=True)
    else:
        raise HTTPException(status_code=400, detail="Cần gửi report_json hoặc file video để tạo Hồ sơ Kháng nghị.")

    req = AppealRequest(
        ticket_id=ticket_id,
        violation_reason_vi=violation_reason_vi,
        mapped_rule_ids=[r.strip().upper() for r in mapped_rule_ids.split(",") if r.strip()],
        creator_or_shop_name=creator_or_shop_name,
        product_name=product_name,
        listing_price_vnd=listing_price_vnd,
        shooting_notes_vi=shooting_notes_vi,
    )
    kit = await run_in_threadpool(generate_appeal_kit, report, req)
    return JSONResponse(kit.model_dump())
