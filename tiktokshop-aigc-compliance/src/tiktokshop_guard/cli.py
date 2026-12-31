"""Rich CLI for TikTok Shop video marketing & AIGC compliance auditing, auto-remediation, feedback learning, appeal kits, and web serving."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .appeal import generate_appeal_kit
from .feedback import append_feedback, feedback_summary, parse_violation_ticket_image, parse_violation_ticket_text
from .ml import CATEGORY_LABELS_VI, load_or_train_bundle, train_and_save_models
from .pipeline import audit_video
from .remediation import remediate_video
from .schemas import AppealRequest, AuditReport, RemediationOptions

console = Console()


STATUS_STYLE = {
    "SAFE": "bold green",
    "WARNING": "bold yellow",
    "HIGH_RISK": "bold dark_orange",
    "CRITICAL": "bold red",
}

RISK_MODE_LABELS = {
    "standard": "Tiêu chuẩn (CHR ≥ 160)",
    "strict": "Siết chặt (CHR 120–159)",
    "recovery": "Khôi phục kênh (CHR < 120)",
}


def _print_report(report: AuditReport) -> None:
    style = STATUS_STYLE.get(report.overall_status, "bold white")
    promo_txt = f"CÓ ({report.tiktokshop_promo_confidence:.0%})" if report.is_tiktokshop_promo else f"KHÔNG ({report.tiktokshop_promo_confidence:.0%})"
    aigc_txt = f"CÓ ({report.aigc_confidence:.0%})" if report.is_aigc_present else f"KHÔNG ({report.aigc_confidence:.0%})"

    header = (
        f"[bold]File:[/bold] {report.video_filename} ({report.metadata.duration_sec}s, {report.metadata.width}x{report.metadata.height})\n"
        f"[bold]Chế độ phân tích:[/bold] {report.analysis_mode} | [bold]Bảo vệ:[/bold] {RISK_MODE_LABELS.get(report.risk_mode, report.risk_mode)} (CHR={report.chr_score})\n"
        f"[bold]Đã khai báo AI toggle:[/bold] {'Có' if report.declared_aigc_toggle else 'Chưa'} | [bold]Mức xử lý đề xuất:[/bold] {report.remediation_tier}\n"
        f"[bold]Video Tiếp thị TikTok Shop:[/bold] {promo_txt}\n"
        f"[bold]Phát hiện nội dung AI (AIGC):[/bold] {aigc_txt}\n"
        f"[bold]Trạng thái rủi ro:[/bold] [{style}]{report.overall_status} — {report.risk_score}/100[/{style}]\n"
        f"[bold]Dự báo trừ điểm:[/bold] {report.estimated_violation_points_range[0]}–{report.estimated_violation_points_range[1]} điểm\n"
        f"{report.chr_impact_summary_vi}"
    )
    console.print(Panel(header, title="TikTok Shop AIGC Compliance Guard v2", border_style="cyan"))

    if report.ml_prediction.category_risk_probs:
        cat_table = Table(title="Dự báo xác suất rủi ro theo nhóm lỗi (ML Multi-Label)")
        cat_table.add_column("Nhóm lỗi")
        cat_table.add_column("Xác suất", justify="right")
        for k, prob in report.ml_prediction.category_risk_probs.items():
            cat_table.add_row(CATEGORY_LABELS_VI.get(k, k), f"{prob:.1%}")
        console.print(cat_table)

    if report.findings:
        table = Table(title="Chi tiết cảnh báo & vi phạm chính sách", show_lines=True)
        table.add_column("Mã", style="bold cyan", width=9)
        table.add_column("Mức độ", width=10)
        table.add_column("Điểm", width=8)
        table.add_column("Bằng chứng & Mốc thời gian")
        table.add_column("Cách khắc phục")
        for f in report.findings:
            ts = f"@{f.timestamp_sec:.1f}s " if f.timestamp_sec is not None else ""
            table.add_row(
                f.rule_id,
                f.severity.upper(),
                f"{f.estimated_points_min}-{f.estimated_points_max}",
                f"{ts}{f.evidence_text}",
                f.remediation_vi,
            )
        console.print(table)
    else:
        console.print("[green]Không phát hiện lỗi vi phạm chính sách nào.[/green]")

    console.print("\n[bold]Checklist hành động trước khi đăng:[/bold]")
    for idx, step in enumerate(report.action_checklist_vi, start=1):
        console.print(f"  {idx}. {step}")


def _cmd_audit(args: argparse.Namespace) -> int:
    report = audit_video(
        video_path=args.video,
        declared_aigc_toggle=args.declared_ai,
        enable_asr=not args.no_asr,
        enable_ocr=not args.no_ocr,
        whisper_model=args.whisper_model,
        gemini_api_key=args.gemini_key,
        use_gemini=args.gemini or bool(args.gemini_key),
        llm_provider=args.llm_provider,
        openai_api_key=args.openai_key,
        openai_model=args.openai_model,
        chr_score=args.chr_score,
        risk_mode=args.risk_mode,
    )

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        console.print(f"[cyan]Đã lưu JSON tại:[/cyan] {out_path}")

    if args.json:
        print(report.model_dump_json(indent=2))
    else:
        _print_report(report)

    return 2 if report.overall_status in ("HIGH_RISK", "CRITICAL") else 0


def _cmd_fix(args: argparse.Namespace) -> int:
    opts = RemediationOptions(
        strip_metadata=not args.keep_metadata,
        crop_corners=not args.no_crop,
        add_ai_disclosure_badge=not args.no_badge,
        disclosure_badge_text=args.badge_text,
        mute_risky_audio=not args.no_mute,
        refresh_fingerprint=args.refresh_fingerprint,
        interleave_real_clips=bool(args.real_clip),
        re_audit=not args.no_reaudit,
    )
    console.print(f"[cyan]Đang phân tích & tự động sửa video:[/cyan] {args.video}")
    res = remediate_video(
        video_path=args.video,
        output_path=args.out,
        options=opts,
        real_clip_paths=args.real_clip or [],
        declared_aigc_toggle=args.declared_ai,
        enable_asr=not args.no_asr,
        enable_ocr=not args.no_ocr,
        chr_score=args.chr_score,
        risk_mode=args.risk_mode,
    )

    if args.json:
        print(res.model_dump_json(indent=2))
        return 0

    summary = (
        f"[bold]File gốc:[/bold] {res.source_filename}\n"
        f"[bold]File sau khi sửa:[/bold] {res.output_video_path}\n"
        f"[bold]Rủi ro TRƯỚC -> SAU:[/bold] {res.before_status} ({res.before_risk_score}/100)  -->  {res.after_status} ({res.after_risk_score}/100)\n"
        f"[bold]Lỗi đã xử lý xong:[/bold] {', '.join(res.resolved_rule_ids) or 'Không có'}\n"
        f"[bold]Lỗi còn lại:[/bold] {', '.join(res.remaining_rule_ids) or 'Không có'}"
    )
    console.print(Panel(summary, title="Kết quả Tự động Khắc phục Video (Auto-Fix)", border_style="green"))
    console.print("[bold]Các bước đã thực hiện:[/bold]")
    for act in res.applied_actions:
        console.print(f"  - {act}")
    if res.manual_actions_remaining_vi:
        console.print("\n[bold yellow]Lưu ý thao tác bổ sung:[/bold yellow]")
        for note in res.manual_actions_remaining_vi:
            console.print(f"  * {note}")
    return 0


def _cmd_feedback(args: argparse.Namespace) -> int:
    parsed = None
    if args.ticket_image:
        parsed = parse_violation_ticket_image(args.ticket_image)
        console.print(f"[cyan]OCR thông báo phạt:[/cyan] {parsed.summary_vi}")
    elif args.reason:
        parsed = parse_violation_ticket_text(args.reason)

    rules = [r.strip().upper() for r in (args.rules or "").split(",") if r.strip()]
    if not rules and parsed:
        rules = parsed.mapped_rule_ids
    points = args.points if args.points is not None else (parsed.detected_points_deducted if parsed else 0)
    outcome = args.outcome or (parsed.suggested_outcome if parsed else "points_deducted")
    raw_reason = args.reason or (parsed.raw_text if parsed else "")

    rep = audit_video(
        args.video,
        declared_aigc_toggle=args.declared_ai,
        enable_asr=not args.no_asr,
        enable_ocr=not args.no_ocr,
    )
    rec = append_feedback(
        video_filename=rep.video_filename,
        tiktok_outcome=outcome,
        feature_vector=rep.feature_vector,
        points_deducted=points,
        tiktok_reason_raw=raw_reason,
        mapped_rule_ids=rules,
        is_false_positive_appeal=args.false_positive,
        declared_aigc_toggle=args.declared_ai,
    )
    console.print(
        f"[green]Đã lưu phản hồi án phạt thật (ID={rec.feedback_id}, outcome={rec.tiktok_outcome}, rules={rec.mapped_rule_ids}, weight={rec.sample_weight}).[/green]"
    )

    if args.retrain:
        console.print("[cyan]Đang huấn luyện lại mô hình ML với dữ liệu án phạt mới...[/cyan]")
        metrics = train_and_save_models(n_samples=args.samples)
        console.print(
            f"[green]Hoàn tất retrain! Tổng mẫu: {metrics['dataset_total_samples']} (gồm {metrics['real_feedback_samples']} mẫu thực tế).[/green]"
        )
    else:
        summ = feedback_summary()
        console.print(f"Tổng số phản hồi thật đã lưu: {summ['total_records']} (chạy `tiktokshop-guard train` để cập nhật mô hình).")
    return 0


def _cmd_appeal(args: argparse.Namespace) -> int:
    rep = audit_video(
        args.video,
        declared_aigc_toggle=args.declared_ai,
        enable_asr=not args.no_asr,
        enable_ocr=not args.no_ocr,
    )
    req = AppealRequest(
        ticket_id=args.ticket_id or "",
        violation_reason_vi=args.reason or "",
        mapped_rule_ids=[r.strip().upper() for r in (args.rules or "").split(",") if r.strip()],
        creator_or_shop_name=args.shop or "",
        product_name=args.product or "",
        listing_price_vnd=args.price or "",
        shooting_notes_vi=args.notes or "",
    )
    kit = generate_appeal_kit(rep, req)
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(kit.markdown_document, encoding="utf-8")
        console.print(f"[green]Đã xuất Hồ sơ Kháng nghị tại:[/green] {out_p}")
    else:
        console.print(kit.markdown_document)
    return 0


def _cmd_batch(args: argparse.Namespace) -> int:
    target_dir = Path(args.directory)
    if not target_dir.is_dir():
        console.print(f"[red]Không tìm thấy thư mục:[/red] {target_dir}")
        return 1

    videos: List[Path] = sorted(
        p for p in target_dir.rglob("*") if p.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm")
    )
    if not videos:
        console.print("[yellow]Không có video nào trong thư mục.[/yellow]")
        return 0

    results = []
    table = Table(title=f"Kết quả quét hàng loạt ({len(videos)} video)")
    table.add_column("Video")
    table.add_column("TikTok Shop?")
    table.add_column("AIGC?")
    table.add_column("Risk")
    table.add_column("Trạng thái")
    table.add_column("Lỗi chính")

    for vp in videos:
        rep = audit_video(
            str(vp),
            declared_aigc_toggle=args.declared_ai,
            enable_asr=not args.no_asr,
            enable_ocr=not args.no_ocr,
            gemini_api_key=args.gemini_key,
            use_gemini=args.gemini or bool(args.gemini_key),
            chr_score=args.chr_score,
            risk_mode=args.risk_mode,
        )
        results.append(rep.model_dump(exclude={"visual": {"sampled_keyframes"}}))
        codes = ", ".join(f.rule_id for f in rep.findings) or "-"
        table.add_row(
            vp.name,
            f"Có ({rep.tiktokshop_promo_confidence:.0%})" if rep.is_tiktokshop_promo else "Không",
            f"Có ({rep.aigc_confidence:.0%})" if rep.is_aigc_present else "Không",
            f"{rep.risk_score}/100",
            rep.overall_status,
            codes,
        )

    console.print(table)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        console.print(f"[cyan]Đã xuất báo cáo batch JSON:[/cyan] {args.json_out}")
    return 0


def _cmd_train(args: argparse.Namespace) -> int:
    console.print(f"[cyan]Đang huấn luyện bộ mô hình ML ({args.samples} mẫu chuẩn + dữ liệu phản hồi thực tế)...[/cyan]")
    metrics = train_and_save_models(
        n_samples=args.samples,
        seed=args.seed,
        extra_jsonl_path=args.extra_data,
    )
    table = Table(title=f"Kết quả đánh giá mô hình ML (5-Fold CV & Holdout Test | Phản hồi thật: {metrics.get('real_feedback_samples', 0)})")
    table.add_column("Tác vụ")
    table.add_column("CV F1")
    table.add_column("CV AUC")
    table.add_column("Test Acc")
    table.add_column("Test F1")
    table.add_column("Test AUC")
    for key, task in metrics["tasks"].items():
        cv = task["cv_5fold"]
        ht = task["holdout_test"]
        table.add_row(
            key,
            f"{cv['f1']:.4f}",
            f"{cv['roc_auc']:.4f}",
            f"{ht['accuracy']:.4f}",
            f"{ht['f1']:.4f}",
            f"{ht['roc_auc']:.4f}",
        )
    console.print(table)

    if metrics.get("category_models"):
        ct = Table(title="Mô hình dự đoán theo từng nhóm lỗi TikTok Shop")
        ct.add_column("Nhóm lỗi")
        ct.add_column("Test F1")
        ct.add_column("Test AUC")
        for ck, cm in metrics["category_models"].items():
            ct.add_row(cm["label_vi"], f"{cm['test_f1']:.4f}", f"{cm['test_roc_auc']:.4f}")
        console.print(ct)

    console.print(f"[green]Đã lưu bundle mô hình tại:[/green] {metrics['bundle_path']}")
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    _, metrics = load_or_train_bundle()
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    return 0


def _cmd_export_sample(args: argparse.Namespace) -> int:
    rep = audit_video(
        args.video,
        declared_aigc_toggle=args.declared_ai,
        enable_asr=not args.no_asr,
        enable_ocr=not args.no_ocr,
    )
    record = {
        "video_filename": rep.video_filename,
        "is_tiktokshop_promo": int(args.label_promo),
        "is_aigc_present": int(args.label_aigc),
        "has_policy_violation": int(args.label_violation),
        "archetype": args.archetype,
        "features": rep.feature_vector,
    }
    out_file = Path(args.out)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    console.print(f"[green]Đã thêm mẫu gán nhãn vào {out_file}[/green]")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    os.environ.setdefault("TIKTOK_GUARD_HOST", args.host)
    os.environ.setdefault("TIKTOK_GUARD_PORT", str(args.port))
    console.print(f"[cyan]Khởi động Web Dashboard tại http://{args.host}:{args.port}[/cyan]")
    uvicorn.run("tiktokshop_guard.web.app:app", host=args.host, port=args.port, reload=False)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tiktokshop-guard",
        description="Mô hình nhận diện video tiếp thị TikTok Shop, kiểm tra & tự sửa vi phạm chính sách AIGC.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="Kiểm tra 1 file video MP4")
    p_audit.add_argument("video", help="Đường dẫn tới file video MP4")
    p_audit.add_argument("--declared-ai", action="store_true", help="Xác nhận sẽ bật nút 'Nội dung do AI tạo' khi đăng")
    p_audit.add_argument("--chr-score", type=int, default=200, help="Điểm sức khỏe kênh hiện tại (0-200)")
    p_audit.add_argument("--risk-mode", choices=["auto", "standard", "strict", "recovery"], default="auto")
    p_audit.add_argument("--no-asr", action="store_true", help="Bỏ qua nhận dạng giọng nói Whisper")
    p_audit.add_argument("--no-ocr", action="store_true", help="Bỏ qua OCR chữ trên màn hình")
    p_audit.add_argument("--whisper-model", default=None, help="Kích thước model faster-whisper (tiny/base/small)")
    p_audit.add_argument("--gemini", action="store_true", help="Bật phân tích sâu qua Gemini API (dùng GEMINI_API_KEY)")
    p_audit.add_argument("--gemini-key", default=None, help="Gemini API Key tùy chọn")
    p_audit.add_argument("--llm-provider", choices=["auto", "gemini", "openai", "none"], default="auto", help="Chọn nhà cung cấp AI đám mây (Gemini hoặc OpenAI Vision)")
    p_audit.add_argument("--openai-key", default=None, help="OpenAI API Key tùy chọn")
    p_audit.add_argument("--openai-model", default=None, help="Tên model OpenAI Vision (vd: gpt-4o-mini)")
    p_audit.add_argument("--json", action="store_true", help="In JSON ra stdout")
    p_audit.add_argument("--json-out", default=None, help="Lưu kết quả JSON ra file")
    p_audit.set_defaults(func=_cmd_audit)

    p_fix = sub.add_parser("fix", help="Tự động sửa file video bị cảnh báo/vi phạm (FFmpeg Auto-Fix)")
    p_fix.add_argument("video", help="Đường dẫn tới file video MP4 cần sửa")
    p_fix.add_argument("--out", default=None, help="Đường dẫn file MP4 đầu ra")
    p_fix.add_argument("--real-clip", action="append", default=[], help="Clip quay sản phẩm thật để chèn xen kẽ (có thể truyền nhiều lần)")
    p_fix.add_argument("--keep-metadata", action="store_true", help="Giữ nguyên metadata gốc")
    p_fix.add_argument("--no-crop", action="store_true", help="Không zoom-crop góc/viền")
    p_fix.add_argument("--no-badge", action="store_true", help="Không chèn nhãn khai báo AI trên màn hình")
    p_fix.add_argument("--badge-text", default="Nội dung có sử dụng AI · Xem sản phẩm tại giỏ hàng")
    p_fix.add_argument("--no-mute", action="store_true", help="Không tự tắt tiếng đoạn lời thoại vi phạm")
    p_fix.add_argument("--refresh-fingerprint", action="store_true", help="Làm mới màu/nhịp chống gắn cờ Unoriginal")
    p_fix.add_argument("--declared-ai", action="store_true")
    p_fix.add_argument("--chr-score", type=int, default=200)
    p_fix.add_argument("--risk-mode", choices=["auto", "standard", "strict", "recovery"], default="auto")
    p_fix.add_argument("--no-asr", action="store_true")
    p_fix.add_argument("--no-ocr", action="store_true")
    p_fix.add_argument("--no-reaudit", action="store_true")
    p_fix.add_argument("--json", action="store_true")
    p_fix.set_defaults(func=_cmd_fix)

    p_fb = sub.add_parser("feedback", help="Ghi nhận thông báo vi phạm thực tế từ TikTok Shop để dạy lại AI")
    p_fb.add_argument("video", help="File video đã đăng lên TikTok Shop")
    p_fb.add_argument("--outcome", choices=["passed", "low_reach", "cart_removed", "points_deducted", "account_restricted"], default=None)
    p_fb.add_argument("--points", type=int, default=None, help="Số điểm bị TikTok trừ")
    p_fb.add_argument("--reason", default="", help="Nội dung thông báo lỗi từ TikTok Shop")
    p_fb.add_argument("--ticket-image", default=None, help="Ảnh chụp màn hình thông báo phạt TikTok Shop (OCR tự động)")
    p_fb.add_argument("--rules", default="", help="Mã lỗi cách nhau bằng dấu phẩy (vd: AIGC-01,AIGC-03)")
    p_fb.add_argument("--false-positive", action="store_true", help="Đánh dấu video bị quét oan / đã kháng nghị thành công")
    p_fb.add_argument("--declared-ai", action="store_true")
    p_fb.add_argument("--no-asr", action="store_true")
    p_fb.add_argument("--no-ocr", action="store_true")
    p_fb.add_argument("--retrain", action="store_true", help="Huấn luyện lại mô hình ML ngay sau khi lưu")
    p_fb.add_argument("--samples", type=int, default=1800)
    p_fb.set_defaults(func=_cmd_feedback)

    p_app = sub.add_parser("appeal", help="Tạo Hồ sơ Kháng nghị (Appeal Kit) khi bị TikTok Shop quét nhầm")
    p_app.add_argument("video", help="File video cần kháng nghị")
    p_app.add_argument("--ticket-id", default="")
    p_app.add_argument("--reason", default="")
    p_app.add_argument("--rules", default="")
    p_app.add_argument("--shop", default="")
    p_app.add_argument("--product", default="")
    p_app.add_argument("--price", default="")
    p_app.add_argument("--notes", default="")
    p_app.add_argument("--declared-ai", action="store_true")
    p_app.add_argument("--no-asr", action="store_true")
    p_app.add_argument("--no-ocr", action="store_true")
    p_app.add_argument("--out", default=None, help="Lưu file Markdown Hồ sơ kháng nghị")
    p_app.set_defaults(func=_cmd_appeal)

    p_batch = sub.add_parser("batch", help="Quét hàng loạt tất cả video trong thư mục")
    p_batch.add_argument("directory", help="Thư mục chứa các file video")
    p_batch.add_argument("--declared-ai", action="store_true")
    p_batch.add_argument("--chr-score", type=int, default=200)
    p_batch.add_argument("--risk-mode", choices=["auto", "standard", "strict", "recovery"], default="auto")
    p_batch.add_argument("--no-asr", action="store_true")
    p_batch.add_argument("--no-ocr", action="store_true")
    p_batch.add_argument("--gemini", action="store_true")
    p_batch.add_argument("--gemini-key", default=None)
    p_batch.add_argument("--json-out", default=None)
    p_batch.set_defaults(func=_cmd_batch)

    p_train = sub.add_parser("train", help="Huấn luyện và lưu mô hình ML phân loại")
    p_train.add_argument("--samples", type=int, default=1800)
    p_train.add_argument("--seed", type=int, default=42)
    p_train.add_argument("--extra-data", default=None, help="File JSONL chứa mẫu video thật đã gán nhãn")
    p_train.set_defaults(func=_cmd_train)

    p_eval = sub.add_parser("eval", help="Xem chỉ số đánh giá mô hình ML hiện tại")
    p_eval.set_defaults(func=_cmd_eval)

    p_exp = sub.add_parser("export-sample", help="Trích xuất đặc trưng 1 video thật và lưu nhãn vào file JSONL để retrain")
    p_exp.add_argument("video")
    p_exp.add_argument("--label-promo", type=int, choices=[0, 1], required=True)
    p_exp.add_argument("--label-aigc", type=int, choices=[0, 1], required=True)
    p_exp.add_argument("--label-violation", type=int, choices=[0, 1], required=True)
    p_exp.add_argument("--archetype", default="real_labeled")
    p_exp.add_argument("--declared-ai", action="store_true")
    p_exp.add_argument("--no-asr", action="store_true")
    p_exp.add_argument("--no-ocr", action="store_true")
    p_exp.add_argument("--out", default="data/real_labeled_samples.jsonl")
    p_exp.set_defaults(func=_cmd_export_sample)

    p_serve = sub.add_parser("serve", help="Mở giao diện Web Dashboard kiểm tra video")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8090)
    p_serve.set_defaults(func=_cmd_serve)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
