"""Vietnamese editor for reviewing individual logo suggestions before a local batch."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from queue import SimpleQueue
from threading import Event
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import webbrowser

from flow_ai import executable
from flow_batch import run, sources
from flow_editor import Editor, INK, PAPER, TEAL
from flow_finish import preview
from flow_quality import analyze


def frame(src, info, options, at, width, mode, analysis):
    if analysis is None:
        analysis, _ = analyze(src)
    return preview(src, info, *options, at, width, engine=mode), mode, analysis


class Studio(Editor):
    def __init__(self, root, preset="balanced", size=1080, engine="ffmpeg"):
        super().__init__(root, preset, size)
        root.title("Flow Studio  ·  TikTok Shop")
        self.paths = []
        self.boxes = {}
        self.scans = {}
        self.loading = False
        self.messages = SimpleQueue()
        self.stop = Event()
        self.open_btn.configure(text="Chọn video…")
        self.folder_btn = tk.Button(self.bar, text="Mở thư mục", command=self.open_folder,
                                    fg=PAPER, bg=INK, bd=0, cursor="hand2", padx=10)
        self.folder_btn.pack(side="right", padx=6)
        self.files = ttk.Combobox(self.bar, state="readonly", width=24)
        self.files.pack(side="right", padx=6)
        self.files.bind("<<ComboboxSelected>>", lambda _: self.select(self.files.current()))
        self.engine = ttk.Combobox(self.side, state="readonly", width=24,
                                   values=["FFmpeg  ·  Xuất nhanh", "AI  ·  Real-ESRGAN x4+"])
        self.engine.current(int(engine == "ai"))
        self.engine.pack(after=self.details, fill="x", pady=(0, 8))
        self.engine.bind("<<ComboboxSelected>>", self.refresh)
        self.guide.configure(text="Khung vàng là gợi ý. Kéo trên ảnh trái để chọn lại.")
        self.clear_btn.pack_forget()
        actions = tk.Frame(self.side, bg=PAPER)
        actions.pack(after=self.coords, fill="x", pady=(3, 8))
        self.use_btn = ttk.Button(actions, text="Dùng gợi ý", command=self.accept, state="disabled")
        self.use_btn.pack(side="left", fill="x", expand=True)
        self.clear_btn = ttk.Button(actions, text="Bỏ chọn", command=self.clear)
        self.clear_btn.pack(side="right", padx=(5, 0))
        self.more = ttk.Button(self.side, text="Xem thử 1 khung AI", command=self.try_ai, state="disabled")
        self.more.pack(after=actions, fill="x", pady=(0, 6))
        self.export_btn.configure(text="Xuất lô và báo cáo…")
        self.status.configure(text="Chọn một hoặc nhiều video. Mặc định giữ nguyên mọi logo.",
                              wraplength=2*self.w+245)

    def choose(self, path=None):
        if self.saving:
            return
        if path:
            self.load(sources(Path(path)))
        else:
            files = filedialog.askopenfilenames(filetypes=[("Video", "*.mp4 *.mov *.mkv *.webm")])
            if files:
                self.load([Path(f).resolve() for f in files])

    def open_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.choose(folder)

    def load(self, paths):
        if not paths:
            messagebox.showwarning("Thư mục trống", "Không có video trong thư mục.")
            return
        if len({p.name.casefold() for p in paths}) != len(paths):
            messagebox.showwarning("Tên trùng nhau", "Hãy tách các video trùng tên thành hai lô.")
            return
        self.paths = paths
        self.scans.clear()
        self.boxes.clear()
        self.files.configure(values=[f"{i}/{len(paths)}  {p.name}" for i, p in enumerate(paths, 1)])
        self.select(0)

    def select(self, index):
        if self.saving or index < 0:
            return
        self.files.current(index)
        self.loading = True
        try:
            self.src = self.photo = self.box = self.origin = None
            if self.request:
                self.root.after_cancel(self.request)
                self.request = None
            if self.pending:
                self.pending.cancel()
                self.pending = None
            self.canvas.delete("all")
            self.more.configure(state="disabled")
            self.use_btn.configure(state="disabled")
            super().choose(self.paths[index])
            if not self.src:
                self.info_text.configure(text="Không đọc được clip này")
                self.details.configure(text="Chọn clip khác trong danh sách")
                self.coords.configure(text="Giữ nguyên logo")
                self.export_btn.configure(state="normal" if len(self.paths) > 1 else "disabled")
                self.status.configure(text="Khi xuất lô, clip lỗi sẽ được ghi vào báo cáo.")
        finally:
            self.loading = False

    def clear(self):
        if self.saving:
            return
        self.origin = None
        self.box = self.boxes.get(self.src) if self.loading else None
        self.refresh()

    def accept(self):
        if not self.saving and self.src in self.scans:
            self.box = self.scans[self.src]["suggested_logo"]
            self.refresh()

    def refresh(self, _event=None):
        if not self.src or self.saving:
            return
        if self.box:
            self.boxes[self.src] = self.box
        else:
            self.boxes.pop(self.src, None)
        self.use_btn.configure(state="disabled")
        self.more.configure(state="disabled")
        super().refresh()

    def show(self, mode="ffmpeg"):
        self.request = None
        self.pending = self.pool.submit(frame, self.src, self.info, self.options(), self.time.get(),
                                        self.w, mode, self.scans.get(self.src))
        self.poll(self.pending)

    def try_ai(self):
        if not self.src or self.saving or self.request or self.pending:
            return
        try:
            executable()
        except (ValueError, OSError) as exc:
            messagebox.showwarning("Chưa có AI", str(exc))
            return
        self.more.configure(state="disabled")
        self.export_btn.configure(state="disabled")
        self.status.configure(text="Đang chạy Real-ESRGAN trên một khung hình…")
        self.show("ai")

    def display(self, result):
        image, mode, analysis = result
        self.scans[self.src] = analysis
        super().display(image)
        self.preview_title.configure(text="REAL-ESRGAN" if mode == "ai" else "XEM NHANH  /  FFmpeg")
        self.more.configure(state="normal")
        box = analysis["suggested_logo"]
        if box and not self.box:
            x, y, w, h = box
            sx, sy = self.w/self.info["width"], self.h/self.info["height"]
            self.canvas.create_rectangle(x*sx, y*sy, (x+w)*sx, (y+h)*sy, tags="box",
                                         outline="#f2a51b", width=2, dash=(5, 3))
            self.use_btn.configure(state="normal")
            self.coords.configure(text="Gợi ý chưa áp dụng")
        summary = " · ".join(analysis["warnings"]) or "Chưa thấy cảnh báo ở các khung mẫu"
        self.status.configure(text=f"{len(self.paths)} video  ·  {len(self.boxes)} vùng đã chọn  ·  {summary}")

    def controls(self, busy):
        super().controls(busy)
        state = "disabled" if busy else "normal"
        self.files.config(state="disabled" if busy else "readonly")
        self.engine.config(state="disabled" if busy else "readonly")
        self.folder_btn.config(state=state)
        self.more.config(state=state)
        self.use_btn.config(state="disabled" if busy or self.box or not
                            self.scans.get(self.src, {}).get("suggested_logo") else "normal")

    def export(self):
        if not self.paths or self.saving:
            return
        engine = ("ffmpeg", "ai")[self.engine.current()]
        preset, size, _ = self.options()
        if engine == "ai":
            try:
                executable()
            except (ValueError, OSError) as exc:
                messagebox.showwarning("Chưa có AI", str(exc))
                return
        folder = filedialog.askdirectory(title="Chọn nơi lưu thư mục kết quả")
        if not folder:
            return
        self.dest = Path(folder) / datetime.now().strftime("Flow-%Y%m%d-%H%M%S.flow-report")
        confirmed = {p.name: box for p, box in self.boxes.items()}
        text = (f"Xuất {len(self.paths)} video ở {size}p với {self.engine.get()}.\n"
                f"Chỉ xử lý logo trên {len(confirmed)} video đã chọn vùng.\n"
                "Các video còn lại giữ nguyên logo. Tiếp tục?")
        if not messagebox.askyesno("Xác nhận xuất", text):
            return
        self.saving = True
        self.stop.clear()
        self.controls(True)
        self.progress.start()
        self.export_btn.configure(text="Dừng xử lý", command=self.request_stop, state="normal")
        self.pending = self.pool.submit(run, list(self.paths), self.dest, preset=preset, size=size,
                                        engine=engine, boxes=confirmed, progress=self.messages.put,
                                        cancel=self.stop)
        self.poll(self.pending)

    def request_stop(self):
        self.stop.set()
        self.export_btn.configure(state="disabled")
        self.status.configure(text="Đang dừng. Các video đã lưu được giữ lại.")

    def poll(self, task):
        if not self.saving:
            if task is self.pending and task.done() and task.exception() is not None and self.photo:
                self.more.configure(state="normal")
                self.export_btn.configure(state="normal")
            super().poll(task)
            return
        if task is not self.pending:
            return
        while not self.messages.empty():
            self.status.configure(text=self.messages.get())
        if not task.done():
            self.root.after(120, self.poll, task)
            return
        self.pending = None
        self.saving = False
        self.progress.stop()
        self.controls(False)
        self.export_btn.configure(text="Xuất lô và báo cáo…", command=self.export)
        try:
            data = task.result()
        except Exception as exc:
            self.status.configure(text="Lỗi xuất lô. Xem thông báo để kiểm tra.")
            messagebox.showerror("Xuất lô", str(exc))
            return
        count = sum("output" in row for row in data["items"])
        errors = sum("error" in row for row in data["items"])
        status = "Đã dừng" if data["cancelled"] else "Đã xử lý"
        message = f"{status}  ·  Đã lưu {count}/{data['total']} video  ·  {errors} mục có lỗi"
        self.status.configure(text=message)
        if messagebox.askyesno("Báo cáo trước và sau", f"{message}\n{self.dest}\nMở báo cáo trên máy?"):
            webbrowser.open((self.dest / "index.html").resolve().as_uri())


def start(src=None, preset="balanced", size=1080, engine="ffmpeg"):
    root = tk.Tk()
    editor = Studio(root, preset, size, engine)
    if src:
        editor.choose(src)
    root.mainloop()


if __name__ == "__main__":
    start(sys.argv[1] if len(sys.argv) > 1 else None)
