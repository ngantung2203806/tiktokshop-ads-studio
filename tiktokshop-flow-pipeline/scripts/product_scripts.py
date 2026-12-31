"""Five offline, product-led storyboards for the operator's own reference photos."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from flow_plan import LOW_RES_DIRECTION, OMNI, batch_plan, omni_price, policy, require, sources
from product_vision import DETAILS, TYPES, analyze

LOCAL_CODE = re.compile(r"P[0-9]{3,}")
ORDINALS = ("first", "second", "third", "fourth", "fifth", "sixth")
CTA = "Chạm giỏ hàng để xem thêm chi tiết"
# Category hints choose a setting and camera subject, never an unverified feature or benefit.
CATEGORIES = (
    ("túi|balo|ba lô|ví|handbag|backpack", "bag or wallet", "phom dáng", "outline", "on an entryway bench"),
    ("giày|dép|sneaker|sandal|boots", "footwear", "dáng giày dép", "profile", "on a low shoe display"),
    ("áo|quần|váy|đầm|hoodie|sơ mi|sweater|blazer|set đồ", "garment", "phom dáng", "silhouette",
     "in a sunlit dressing room"),
    ("đồng hồ|vòng|nhẫn|dây chuyền|bông tai", "accessory", "đường nét", "contour", "on a felt-lined tray"),
    ("son|kem|serum|mỹ phẩm|dầu gội|nước hoa", "beauty product", "thiết kế bên ngoài", "exterior",
     "on a quiet vanity"),
    ("bình|cốc|ly|ấm|chén|nồi|chảo", "kitchen item", "kiểu dáng", "profile", "on a kitchen counter"),
    ("tai nghe|loa|điện thoại|bàn phím|sạc|đèn bàn", "device", "đường nét", "outline", "on an uncluttered desk"),
)
DEFAULT = ("item", "hình dáng", "outline", "on a simple studio display")


def product_name(value):
    require(isinstance(value, str) and not re.search(r"[\x00-\x1f\u202a-\u202e\u2066-\u2069]", value),
            "Nhập tên sản phẩm trên một dòng.")
    name = unicodedata.normalize("NFC", " ".join(value.split()))
    require(1 <= len(name) <= 80 and any(c.isalnum() for c in name),
            "Nhập tên sản phẩm từ 1 đến 80 ký tự.")
    require(not re.search(r"https?://|www\.|\d\s*(?:đ\b|đồng\b|vnđ\b|vnd\b|₫)", name, re.I),
            "Chỉ nhập tên sản phẩm, bỏ giá và liên kết.")
    policy([("Tên sản phẩm", name)])
    return name


def category(name):
    for pattern, *description in CATEGORIES:
        if re.search(r"\b(?:"+pattern+r")\b", name, re.I):
            return description
    return DEFAULT


def stories(name, item_hint=None):
    item, detail, _, _ = category(name)
    if item_hint:
        item, detail, _, _ = next((row[1:] for row in CATEGORIES if row[1]==item_hint), DEFAULT)
    subject = name[0].lower()+name[1:] if name[1:2].islower() else name
    context = {
        "bag or wallet": "Trước khi ra cửa, bạn thường mang gì theo?",
        "footwear": "Chuẩn bị ra phố, bạn sẽ chọn đôi nào?",
        "garment": "Mở tủ đồ sáng nay, bạn sẽ chọn gì?",
        "accessory": "Bạn chọn phụ kiện trước hay chọn trang phục trước?",
        "beauty product": "Bạn để gì trong góc làm đẹp của mình?",
        "kitchen item": "Góc bếp buổi sáng của bạn trông thế nào?",
        "device": "Có gì trên bàn làm việc của bạn?",
    }.get(item, "Đặt vào một góc quen thuộc, bạn thấy thế nào?")
    return [
        ("Từ chi tiết đến toàn cảnh", "Nhìn gần thế này, bạn đoán đây là gì?",
         f"Lùi lại một chút là thấy trọn {detail} của {subject}."),
        ("Một góc đời thường", context, f"Hôm nay mình chọn {subject}. Cùng nhìn kỹ dưới ánh sáng tự nhiên nhé."),
        ("Đổi góc nhìn", "Góc chính diện hay góc nghiêng?",
         f"Chỉ cần dịch máy một chút là thấy {detail} của {subject} ở một góc khác."),
        ("Cận cảnh không lời", f"Cận cảnh {name}", "Giữ máy sát bề mặt, lấy nét chậm theo đường viền."),
        ("Màu sắc hay kiểu dáng?", f"Điều gì khiến bạn để ý đến {subject}?",
         f"Màu sắc hay {detail}? Xem lại một lần rồi chọn nhé."),
    ]


def direction(name, ref):
    """Use the first reference's framing and luminance without guessing its material or color."""
    from PIL import Image, ImageStat
    item, _, focus, setting = category(name)
    with Image.open(ref) as photo:
        w, h = photo.size
        photo.thumbnail((96, 96))
        frame = photo.convert("RGBA")
        white = Image.new("RGB", frame.size, "white")
        white.paste(frame, mask=frame.getchannel("A"))
        brightness = ImageStat.Stat(white.convert("L")).mean[0]
    backdrop = "muted slate" if brightness > 165 else "soft ivory"
    framing = "Allow space at both sides" if w > h else "Leave room above and below"
    return item, focus, setting, f"Use a {backdrop} backdrop. {framing} to keep the full product visible."


def visual_script(name, letter, report, item, focus, setting, story, bindings):
    """Translate approved evidence into camera direction and Vietnamese editing copy."""
    if report["status"] != "ready":
        return item, focus, setting, story, bindings
    group = report["group"]
    if item == "item":
        item, _, focus, setting = next(row[1:] for row in CATEGORIES if row[1]==group)
        story = stories(name, group)["ABCDE".index(letter)]
    item = TYPES[group][1]
    title, hook, body = story
    subject = name[0].lower()+name[1:] if name[1:2].islower() else name
    disabled = report["disabled"]
    color = report["color"] if "color" not in disabled else ""
    detail = report["detail"] if "detail" not in disabled else ""
    vi_color = report["color_vi"] if color else ""
    vi_detail = report["detail_vi"] if detail else ""
    if color:
        bindings += f"Keep the main {color} tone from the first image under neutral light. "
    if detail:
        focus = DETAILS[detail][1]
        ref = ORDINALS[report["source"]]
        bindings += f"Match the {focus} visible in the {ref} image. Keep its precise placement and scale. "
    for i, view in enumerate(report["views"]):
        word = ORDINALS[i]
        if view == "worn" and group == "garment":
            bindings += f"Use the {word} image for drape and proportions only. Do not reproduce the person. "
        elif view == "detail":
            bindings += f"Use the {word} image for close-up scale and visible surface details only. "
    if letter == "A":
        if detail:
            hook = f"Nhìn {vi_detail}, bạn đoán được đây là gì không?"
            body = f"Lùi lại một chút là thấy toàn bộ {subject}."
        elif color:
            hook = f"Nhìn mảng màu {vi_color} này, bạn đoán đây là gì?"
    elif letter == "B":
        if color:
            body = f"Đưa {subject} ra gần cửa sổ để nhìn rõ sắc {vi_color} dưới ánh sáng tự nhiên."
        elif detail:
            body = f"Đến gần một chút, bạn sẽ thấy rõ {vi_detail} dưới ánh sáng tự nhiên."
    elif letter == "C":
        if group == "garment" and "worn" in report["views"]:
            body = "Cùng nhìn đường nét và độ rủ từ góc chính diện đến góc nghiêng nhẹ."
        elif detail:
            body = f"Để ý {vi_detail} nhé. Khi nhìn nghiêng, bạn thấy có gì khác?"
        elif color:
            body = f"Cùng một sắc {vi_color}, bạn thích góc nghiêng hay chính diện?"
    elif letter == "D" and (detail or color):
        hook = f"Cận cảnh {vi_detail or ('mảng màu ' + vi_color)}"
        body = "Giữ nguyên ánh sáng, chuyển nét chậm từ chi tiết sang bề mặt bên cạnh."
    elif letter == "E" and (detail or color):
        first = f"Màu {vi_color}" if color else "Kiểu dáng"
        body = f"{first} hay {vi_detail or 'đường nét tổng thể'}? Nhìn lại một lần rồi chọn nhé."
    return item, focus, setting, (title, hook, body), bindings


def generate(code, product, images, variant, mode):
    """Build fresh, unapproved tasks. Each variant can have a different saved photo order."""
    name = product_name(product["name"])
    data = images.read(code)
    refs = sources([images.path(code, key, data) for key in data["originals"]])
    economy = mode if mode in ("photo", "extend") else None
    seconds = 10 if economy else 15
    res = "720p" if mode == "hd" else "360p"
    tasks, checks = [], []
    layouts, reports = {}, {}
    for n, (letter, story) in enumerate(zip("ABCDE", stories(name)), 1):
        if variant not in (letter, "ALL"):
            continue
        title = story[0]
        key = f"{code}-KB{n}-{letter}"
        job = dict(id=key, mode="Ingredients", inputs=refs, title=title, model=OMNI, duration=seconds,
                   resolution=res, source_resolution=res, estimated_credits=omni_price(seconds, res),
                   output=f"{key}-{seconds}s.mp4")
        images.apply(code, [job], data)
        first = Path(job["inputs"][0]["path"])
        if first not in layouts:
            layouts[first] = direction(name, first)
        item, focus, setting, design = layouts[first]
        order = tuple(r["sha256"] for r in job["inputs"])
        if order not in reports:
            reports[order] = analyze(job["inputs"], item, name, data.get("visionDisabled", []))
        report = job["vision"] = reports[order]
        bindings = "Use the first image as the primary product reference. "
        for i, word in enumerate(ORDINALS[1:len(refs)], 1):
            if report["status"] == "ready" and not report["photos"][i]["used"]:
                bindings += f"Ignore the {word} image when determining design and color. "
            else:
                bindings += f"Use the {word} image only for matching visible details of the same item. "
        item, focus, setting, (_, hook, body), bindings = visual_script(
            name, letter, report, item, focus, setting, story, bindings)
        shots = {
            "A": (f"Start tight on the {focus} of the {item}. Let light trace its surface.",
                  "Dolly back smoothly until the entire product fills the center of the frame.",
                  "Settle on the complete product, keeping the opening detail visible."),
            "B": (f"Establish a real setting {setting}, with the {item} clearly visible in window light.",
                  f"Move slowly past a soft foreground edge and rack focus onto the {focus}.",
                  "Let the background fall out of focus as the camera comes to rest."),
            "C": (f"Open on a straight, eye-level view of the {item}, centered and still.",
                  f"Make a shallow camera arc to show the {focus} from a slight angle. Stay within the references.",
                  "Return to the initial viewpoint for a seamless visual comparison."),
            "D": (f"Begin with a steady macro shot of the visible surface of the {item}.",
                  f"Track the {focus} in close-up with a slow focus pull.",
                  "Pause in sharp focus on the same edge under soft side light."),
            "E": (f"Reveal the {item} from behind a moving foreground shadow, keeping its true color.",
                  f"Cut on motion from the {focus} to one distinctive visible detail, then back to a full view.",
                  "Repeat the opening light movement to make the end loop into the beginning."),
        }
        start, middle, end = shots[letter]
        sound = "Quiet tactile foley only." if letter == "D" else "Soft natural room tone."
        audio = f"{sound} No dialogue, no music, no on-screen text, captions or UI."
        prompt = ("Use all provided images strictly as character and garment reference images rather than "
                  "literal starting frames. "
                  f"Vertical 9:16 product film, {seconds} seconds total. {bindings}"
                  "Show only the referenced product. Preserve its proportions, color and construction. "
                  "Do not add people, extra parts, new lettering or unseen features. "
                  f"{design if letter != 'B' else 'Use a quiet, naturally lit background.'} "
                  f"[0–4s] {start} [4–10s] {middle} ")
        job["prompt"] = prompt + (f"[10–15s] {end} " if seconds == 15 else "End on a steady hold. ") + audio
        job["scenes_vi"] = [dict(start=a, end=b, text=text, voiceover_vi="" if letter == "D" else text)
                            for a, b, text in ((0, 4, hook), (4, 10, body), (10, 15, CTA))]
        if mode == "photo":
            job["outro"] = dict(seconds=5, image_index=0, caption=CTA, product=code, name=name,
                                output=f"{key}-15s.mp4")
        tasks.append(job)
        checks.extend((key, text) for text in (title, hook, body, CTA, job["prompt"]))
        if mode == "extend":
            continuation = f"Continue the same shot for five seconds. Preserve design and lighting. {end} {audio}"
            checks.append((key, continuation))
            tasks.append(dict(id=key+"-EXT", mode="Extend", source_id=key, model=OMNI, inputs=[],
                              prompt=continuation, resolution=res, duration=5, output_duration=15,
                              estimated_credits=omni_price(5, res), output=f"{key}-15s.mp4"))
    require(tasks, "Không tìm thấy kịch bản.")
    return batch_plan(tasks, policy(checks), optimize=res == "360p", economy=economy,
                      direction=LOW_RES_DIRECTION.replace("garment", "product"))
