"""Tk editor for Flow MP4s. FFmpeg runs locally. Only the main thread touches Tk."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from flow_finish import inspect, preview, render

INK, MUTED, PANEL, PAPER, TEAL = "#142b35", "#496371", "#f0f5f6", "#ffffff", "#006e62"
LABELS = {"Cân bằng": "balanced", "Giữ vân vải": "fabric", "Giảm nhiễu": "soft"}


def region(start, end, view_width, info):
    """Translate a drag in either direction into a source-pixel delogo box."""
    def axis(a, b, limit, pixels):
        low, high = sorted(max(2, min(pixels - 2, round(v * pixels / limit))) for v in (a, b))
        return low, high - low

    x, w = axis(start[0], end[0], view_width, info["width"])
    y, h = axis(start[1], end[1], view_width * 16 // 9, info["height"])
    return (x, y, w, h) if min(w, h) >= 4 else None


class Editor:
    def __init__(self, root, preset="balanced", size=1080):
        self.root = root
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.src = self.info = self.box = self.origin = self.photo = None
        self.request = self.pending = None
        self.saving = False
        root.title("TikTok Shop  ·  Hậu kỳ Flow")
        root.configure(bg=PANEL)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.option_add("*Font", "{Segoe UI} 10")
        root.resizable(False, False)
        self.w = max(198, min(396, 18 * ((root.winfo_screenheight() - 245) // 32)))
        self.h = self.w * 16 // 9

        def label(parent, title, color=INK, bg=PANEL, **kw):
            return tk.Label(parent, text=title, fg=color, bg=bg, anchor="w", justify="left", **kw)

        def button(parent, title, action, accent=False):
            return tk.Button(parent, text=title, command=action, bd=0, padx=14, pady=8,
                             cursor="hand2", bg=TEAL if accent else "#dfecea",
                             fg=PAPER if accent else INK, activebackground="#c7e7e1",
                             activeforeground=INK, font=("Segoe UI", 10, "bold"))

        self.bar = bar = tk.Frame(root, bg=INK, padx=18, pady=11)
        bar.pack(fill="x")
        label(bar, "Hậu kỳ Flow", PAPER, INK, font=("Segoe UI", 15, "bold")).pack(side="left")
        label(bar, "   /   TikTok Shop", "#a0dcd3", INK).pack(side="left")
        self.open_btn = button(bar, "Mở video…", self.choose)
        self.open_btn.pack(side="right")
        body = tk.Frame(root, bg=PANEL, padx=18, pady=12)
        body.pack()
        left = tk.Frame(body, bg=PANEL)
        left.pack(side="left", anchor="n")
        headers = tk.Frame(left, bg=PANEL, width=self.w * 2, height=28)
        headers.pack()
        for i, title in enumerate(("GỐC   /   Khoanh logo", "XEM TRƯỚC")):
            header = label(headers, title, TEAL if i else MUTED, font=("Segoe UI", 9, "bold"))
            header.place(x=i*self.w+2, y=0)
            if i:
                self.preview_title = header
        self.canvas = tk.Canvas(left, width=self.w*2, height=self.h, highlightthickness=0,
                                bg="#1e3640", cursor="crosshair")
        self.canvas.pack()
        self.canvas.create_text(self.w, self.h//2, fill=PAPER, font=("Segoe UI", 12, "bold"),
                                text="Mở video dọc 9:16 để bắt đầu")
        self.canvas.bind("<Button-1>", self.begin)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        row = tk.Frame(left, bg=PANEL)
        row.pack(fill="x", pady=(8, 0))
        self.clock = label(row, "0.0 s", MUTED, width=8)
        self.clock.pack(side="right", padx=(10, 0))
        self.time = tk.DoubleVar(value=0)
        self.timeline = ttk.Scale(row, from_=0, to=1, variable=self.time,
                                  command=self.refresh, state="disabled")
        self.timeline.pack(side="left", fill="x", expand=True)
        self.side = side = tk.Frame(body, bg=PAPER, padx=18, pady=14)
        side.pack(side="left", anchor="n", padx=(16, 0), fill="y")
        self.info_text = label(side, "Chưa chọn video", INK, PAPER, wraplength=240,
                               font=("Segoe UI", 10, "bold"))
        self.info_text.pack(fill="x")
        self.details = label(side, "MP4  ·  MOV  ·  WebM", MUTED, PAPER)
        self.details.pack(fill="x", pady=(2, 10))
        label(side, "Chất lượng hình ảnh", INK, PAPER).pack(fill="x")
        self.look = ttk.Combobox(side, width=26, values=list(LABELS), state="readonly")
        self.look.set(next(k for k, v in LABELS.items() if v == preset))
        self.look.pack(fill="x", pady=(4, 8))
        self.look.bind("<<ComboboxSelected>>", self.refresh)
        label(side, "Kích thước xuất", INK, PAPER).pack(fill="x")
        self.size = ttk.Combobox(side, width=26, values=["1080 × 1920", "720 × 1280"], state="readonly")
        self.size.current(0 if size == 1080 else 1)
        self.size.pack(fill="x", pady=(4, 10))
        self.size.bind("<<ComboboxSelected>>", self.refresh)
        label(side, "Logo cố định", INK, PAPER, font=("Segoe UI", 10, "bold")).pack(fill="x")
        self.guide = label(side, "Kéo trên ảnh trái, chừa 2–3 px quanh logo. Kiểm tra đầu, giữa và cuối clip.",
                           MUTED, PAPER, wraplength=234)
        self.guide.pack(fill="x", pady=(2, 6))
        self.coords = label(side, "Giữ nguyên logo", TEAL, PAPER)
        self.coords.pack(fill="x")
        self.clear_btn = button(side, "Bỏ vùng chọn", self.clear)
        self.clear_btn.pack(fill="x", pady=(6, 12))
        self.export_btn = button(side, "Xuất MP4…", self.export, True)
        self.export_btn.config(state="disabled")
        self.export_btn.pack(fill="x", side="bottom")
        self.progress = ttk.Progressbar(side, mode="indeterminate")
        self.progress.pack(fill="x", side="bottom", pady=(0, 8))
        self.status = label(root, "Xử lý trên máy  ·  Không tốn credit hậu kỳ  ·  Giữ nguyên tệp gốc", MUTED)
        self.status.pack(anchor="w", padx=18, pady=(0, 12))

    def choose(self, path=None):
        if self.saving:
            return
        path = path or filedialog.askopenfilename(filetypes=[("Video", "*.mp4 *.mov *.mkv *.webm")])
        if not path:
            return
        try:
            info = inspect(Path(path))
        except (ValueError, OSError) as exc:
            messagebox.showerror("Không mở được video", str(exc))
            return
        self.src, self.info = Path(path).resolve(), info
        self.info_text.config(text=self.src.name[:42])
        self.details.config(text=f"{info['width']} × {info['height']}  ·  {info['duration_sec']:g} s  ·  {info['fps']:g} fps")
        self.canvas.delete("all")
        self.photo = None
        self.time.set(0)
        self.timeline.configure(to=max(0, info["duration_sec"] - max(.12, 2/info["fps"])), state="normal")
        self.clear()

    def begin(self, e):
        if self.photo and e.x < self.w and not self.saving:
            self.origin = (e.x, e.y)

    def drag(self, e):
        if self.origin:
            self.canvas.delete("box")
            self.canvas.create_rectangle(*self.origin, max(0, min(e.x, self.w-1)), max(0, min(e.y, self.h-1)),
                                         outline="#00ffcb", width=2, tags="box")

    def release(self, e):
        if self.origin:
            self.box = region(self.origin, (e.x, e.y), self.w, self.info)
            self.origin = None
            self.refresh()

    def clear(self):
        self.box = self.origin = None
        self.refresh()

    def options(self):
        return LABELS[self.look.get()], (1080, 720)[self.size.current()], self.box

    def refresh(self, _event=None):
        if not self.src or self.saving:
            return
        self.clock.config(text=f"{self.time.get():.1f} s")
        self.coords.config(text="Vùng  " + "  ".join(map(str, self.box)) if self.box else "Giữ nguyên logo")
        self.export_btn.config(state="disabled")
        self.status.config(text="Đang cập nhật hình xem trước…")
        if self.request:
            self.root.after_cancel(self.request)
        if self.pending:
            self.pending.cancel()
            self.pending = None
        self.request = self.root.after(130, self.show)

    def show(self):
        self.request = None
        self.pending = self.pool.submit(preview, self.src, self.info, *self.options(), self.time.get(), self.w)
        self.poll(self.pending)

    def poll(self, task):
        if task is not self.pending:
            return
        if not task.done():
            self.root.after(50, self.poll, task)
            return
        self.pending = None
        if self.saving:
            self.saving = False
            self.progress.stop()
            self.controls(False)
            try:
                result = task.result()
            except Exception as exc:
                self.status.config(text="Xuất thất bại. Tệp gốc vẫn được giữ nguyên.")
                messagebox.showerror("Không thể xuất", str(exc))
            else:
                self.status.config(text="Đã lưu bản mới. Khi đăng, nhớ khai báo nội dung do AI tạo.")
                messagebox.showinfo("Đã xuất MP4", f"Đã lưu tại\n{result}")
            return
        try:
            self.display(task.result())
        except Exception as exc:
            self.status.config(text="Lỗi xem trước. Thử chọn thời điểm khác.")
            messagebox.showerror("Không xem trước được", str(exc))
            return

    def display(self, image):
        self.photo = tk.PhotoImage(data=image)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self.photo)
        self.canvas.create_line(self.w, 0, self.w, self.h, fill="#83949b")
        if self.box:
            x, y, w, h = self.box
            sx, sy = self.w / self.info["width"], self.h / self.info["height"]
            self.canvas.create_rectangle(x*sx, y*sy, (x+w)*sx, (y+h)*sy, tags="box", outline="#00ffcb", width=2)
        self.status.config(text="Kéo thanh thời gian để kiểm tra. Vùng logo có thể mờ khi sản phẩm đi qua.")
        self.export_btn.config(state="normal")

    def controls(self, busy):
        for widget in (self.open_btn, self.clear_btn, self.timeline, self.export_btn):
            widget.config(state="disabled" if busy else "normal")
        for widget in (self.look, self.size):
            widget.config(state="disabled" if busy else "readonly")

    def export(self):
        preset, size, logo = self.options()
        path = filedialog.asksaveasfilename(
            initialdir=self.src.parent, initialfile=f"{self.src.stem}.{preset}.{size}p.mp4",
            defaultextension=".mp4", filetypes=[("MP4", "*.mp4")])
        if path:
            if Path(path).exists():
                messagebox.showwarning("Giữ nguyên tệp cũ", "Tên này đã có. Hãy chọn tên mới.")
                return
            self.saving = True
            self.controls(True)
            self.progress.start()
            self.status.config(text="Đang xuất và kiểm tra video. Vui lòng giữ cửa sổ mở.")
            self.pending = self.pool.submit(render, self.src, Path(path), preset, size, logo)
            self.poll(self.pending)

    def close(self):
        if self.saving:
            messagebox.showinfo("Đang xuất MP4", "Hãy chờ xuất xong trước khi đóng cửa sổ.")
            return
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


def start(src=None, preset="balanced", size=1080):
    root = tk.Tk()
    editor = Editor(root, preset, size)
    if src:
        editor.choose(src)
    root.mainloop()
