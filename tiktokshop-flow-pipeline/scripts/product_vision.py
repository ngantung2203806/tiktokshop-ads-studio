"""Local CLIP image analysis. All visual cues come from a bounded bilingual vocabulary."""
from __future__ import annotations

from functools import lru_cache
from collections import OrderedDict
import colorsys
from importlib.util import find_spec
from pathlib import Path
import re
import sys
from threading import RLock

from setup_product_vision import ROOT, FILES, verified

# An unpacked desktop installation may supply the two runtime wheels alongside the weights.
if (ROOT / "runtime").is_dir():
    sys.path.append(str(ROOT / "runtime"))

MODEL = "CLIP ViT-B/32"
LOCK = RLock()

# Items compete across categories. No labels for brands, materials, people or efficacy.
TYPES = {
    "garment": ("trang phục", "clothing", ["jacket", "button up shirt", "sweater", "t-shirt", "dress",
                                       "hoodie", "trousers", "skirt", "coat", "cardigan"]),
    "footwear": ("giày dép", "footwear", ["pair of shoes", "sneakers", "sandals", "boots"]),
    "bag or wallet": ("túi hoặc ví", "bag or wallet", ["handbag", "backpack", "wallet", "shoulder bag"]),
    "accessory": ("phụ kiện", "accessory", ["wristwatch", "bracelet", "necklace", "earrings", "ring"]),
    "beauty product": ("mỹ phẩm", "beauty product", ["lipstick", "skin care cosmetics", "perfume bottle"]),
    "kitchen item": ("đồ dùng bếp", "kitchen item", ["drinking cup", "water bottle", "kitchen cookware", "mug"]),
    "device": ("thiết bị", "device", ["smartphone", "headphones", "computer keyboard", "speaker", "desk lamp"]),
    "other": ("chưa rõ nhóm", "item", ["unrelated object", "landscape", "blank image", "food", "furniture",
                                     "book", "toy", "flower", "person's face", "abstract pattern", "poster"]),
}
VIEWS = {
    "flat": ("Ảnh sản phẩm", "a catalog product photo of a single object isolated on a plain background"),
    "worn": ("Ảnh mặc thử", "a fashion photograph of a person wearing clothing, torso, arms or legs visible"),
    "detail": ("Cận cảnh", "an extreme macro close up photograph of a tiny detail of an object"),
    "scene": ("Trong bối cảnh", "a lifestyle photo of a product in a room with other objects"),
    "poster": ("Ảnh đồ họa", "an advertising poster full of text and graphics or a size chart"),
}
COLORS = {
    "black": "đen", "white": "trắng", "gray": "xám", "brown": "nâu", "beige": "be",
    "red": "đỏ", "orange": "cam", "yellow": "vàng", "green": "xanh lá",
    "blue": "xanh dương", "navy blue": "xanh đậm", "pink": "hồng", "purple": "tím",
}
# Each key has both a safe shot description and a short label for Vietnamese editing.
DETAILS = {
    "buttons": ("hàng nút", "row of buttons"),
    "zipper": ("khóa kéo", "zipper"),
    "stripes": ("các đường kẻ sọc", "striped pattern"),
    "checks": ("họa tiết ô vuông", "checked pattern"),
    "floral": ("họa tiết hoa", "floral pattern"),
    "hood": ("phần mũ áo", "hood"),
    "flecks": ("những chấm sáng nhỏ", "tiny flecks of light on the surface"),
    "collar": ("phần cổ bẻ", "folded collar"),
    "laces": ("dây giày", "shoelaces"),
    "heel": ("phần gót", "heel"),
    "strap": ("quai đeo", "strap"),
    "handles": ("tay cầm", "handles"),
    "dial": ("mặt đồng hồ", "watch face"),
    "chain": ("các mắt xích", "chain links"),
    "cap": ("phần nắp", "cap"),
    "pump": ("đầu nhấn", "pump dispenser"),
    "handle": ("phần tay cầm", "handle"),
    "lid": ("phần nắp", "lid"),
    "keys": ("các phím", "keys"),
    "earcups": ("hai bên tai nghe", "ear cups"),
}
FEATURES = {
    "garment": [
        {"buttons":"a button front garment with a row of visible buttons",
         "zipper":"a zip up jacket with a visible zipper on the front",
         "none":"a plain pullover shirt with no fasteners or openings on the front"},
        {"stripes":"striped clothing", "checks":"plaid checkered clothing", "floral":"a floral print fabric",
         "none":"plain solid colored clothing without any pattern"},
        {"hood":"a hoodie with a large visible hood", "none":"a garment with a plain neckline without a hood"},
    ],
    "footwear": [{"laces":"lace up shoes with visible laces", "heel":"high heel shoes",
                  "none":"slip on shoes without laces"}],
    "bag or wallet": [{"strap":"a bag with a long shoulder strap", "handles":"a handbag with two short handles",
                       "none":"a clutch or wallet without straps"}],
    "accessory": [{"dial":"a wristwatch with a visible dial", "chain":"a chain necklace with links",
                   "none":"a ring or small piece of jewelry"}],
    "beauty product": [{"cap":"a cosmetic bottle with a cap", "pump":"a pump dispenser bottle",
                        "none":"makeup palette or lipstick"}],
    "kitchen item": [{"handle":"a cup with a handle", "lid":"a container with a visible lid",
                      "none":"an open round bowl or glass"}],
    "device": [{"keys":"a computer keyboard with keys", "earcups":"over ear headphones",
                "none":"a smartphone or small electronic gadget"}],
}
LABELS = {
    "type": {s: "a product photograph of a " + s for _, _, examples in TYPES.values() for s in examples},
    "view": {k: v[1] for k, v in VIEWS.items()},
    "texture": {"flecks":"garment fabric with small shiny silver sparkles",
                "plain":"plain monochrome smooth clothing", "floral":"a colorful floral design",
                "stripes":"a striped pattern", "checks":"a plaid pattern", "logo":"a design printed on a shirt"},
    "neck": {k:"a "+v+" on a garment" for k,v in {
        "round":"round collarless neckline", "collar":"a fold over shirt collar", "v":"v neck",
        "hood":"hood", "plain":"plain neckline", "standing":"standing collar"}.items()},
    "style": {k:"a photo of a "+k for k in ("jacket", "sweater", "cardigan", "sweatshirt", "t-shirt",
              "dress", "polo shirt", "trousers", "hoodie", "shirt")},
    **{f"{k}_{i}": {tag:"a photograph of "+text for tag,text in group.items()}
       for k, groups in FEATURES.items() for i,group in enumerate(groups)},
}


def available():
    return all((ROOT / Path(f).name).is_file() for f in FILES) and all(
        find_spec(module) is not None for module in ("numpy", "tokenizers", "onnxruntime"))


def normalize(matrix):
    import numpy as np
    return matrix / np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-8)


@lru_cache(maxsize=1)
def engine():
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    for file, digest in FILES.items():
        if not verified(ROOT / Path(file).name, digest):
            raise ValueError("Cần cài lại bộ mô hình CLIP.")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")

    def session(kind):
        return ort.InferenceSession(str(ROOT / f"{kind}_model_quantized.onnx"), options,
                                    providers=["CPUExecutionProvider"])

    tok = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
    tok.enable_padding(pad_id=49407, pad_token="<|endoftext|>")
    text = session("text")
    prompts = [phrase for group in LABELS.values() for phrase in group.values()]
    features = []
    for i in range(0, len(prompts), 12):
        tokens = tok.encode_batch(prompts[i:i+12])
        ids = np.array([entry.ids for entry in tokens], dtype=np.int64)
        features.append(text.run(["text_embeds"], {"input_ids": ids})[0])
    del text
    return session("vision"), normalize(np.concatenate(features))


def pixels(path):
    from PIL import Image, ImageOps
    with Image.open(path) as src:
        src.thumbnail((672, 672))
        rgba = src.convert("RGBA")
        image = Image.new("RGB", src.size, "white")
        image.paste(rgba, mask=rgba.getchannel("A"))
    # Include the full outline for portrait references as well as CLIP's standard center crop.
    frames = [ImageOps.fit(image, (224,224), method=Image.Resampling.BICUBIC)]
    if min(image.size) < .9*max(image.size):
        frames.append(ImageOps.pad(image, (224,224), method=Image.Resampling.BICUBIC, color="white"))
    center = ImageOps.fit(image, (448,448), method=Image.Resampling.BICUBIC)
    frames.append(center.crop((112,112,336,336)))
    return clip_input(frames), frames[0], frames[-1]


def clip_input(frames):
    """Shared by the reference photo analyzer and in-memory RGB video frames."""
    import numpy as np
    raw = np.asarray(frames, dtype=np.float32)/255
    x = (raw - np.array([.48145466,.4578275,.40821073], dtype=np.float32)) / np.array(
        [.26862954,.26130258,.27577711], dtype=np.float32)
    return np.ascontiguousarray(x.transpose(0,3,1,2))


def scores(path):
    import numpy as np
    session, text = engine()
    values, image, macro = pixels(path)
    out = session.run(["image_embeds"], {"pixel_values": values})[0]
    sims = normalize(np.stack([normalize(out[:-1]).mean(axis=0), out[-1]])) @ text.T
    if not np.isfinite(sims).all():
        raise ValueError("Không đọc được kết quả CLIP.")
    it = iter(zip(*sims.tolist()))
    groups = {k:{label:next(it)[int(k == "texture")] for label in group} for k,group in LABELS.items()}
    groups["type"] = {k:max(groups["type"][word] for word in words) for k,(_,_,words) in TYPES.items()}
    return groups, image, macro


def confident(values, minimum, gap):
    """Cosine score and runner-up margin are filters, not calibrated probabilities."""
    (best, score), (_, second) = sorted(values.items(), key=lambda p:-p[1])[:2]
    return best if score >= minimum and score-second >= gap else ""


def tone(rgb):
    r, g, b = rgb
    h, s, v = colorsys.rgb_to_hsv(r/255, g/255, b/255)
    degrees = h*360
    if v < .19 or v < .28 and s < .24:
        return "black"
    if s < .066:
        return "white" if v > .89 else "gray"
    if 20 <= degrees <= 55 and s < .40 and v > .64:
        return "beige"
    if s < .15:
        return "gray"
    if 12 <= degrees < 48 and v < .70:
        return "brown"
    if degrees >= 325 or degrees < 12:
        return "pink" if v > .74 and s < .54 else "red"
    if degrees < 43:
        return "orange"
    if degrees < 69:
        return "yellow"
    if degrees < 177:
        return "green"
    if degrees < 253:
        return "navy blue" if v < .48 else "blue"
    return "purple" if degrees < 305 else "pink"


def main_color(image):
    """Avoid assigning a plain studio background or an ambiguous multicolor palette."""
    import numpy as np
    px = np.asarray(image, dtype=np.float32)
    border = np.concatenate([px[:6].reshape(-1,3), px[-6:].reshape(-1,3), px[:, :6].reshape(-1,3),
                             px[:, -6:].reshape(-1,3)])
    center = px[44:180, 58:166].reshape(-1,3)
    background = np.median(border, axis=0)
    if np.median(np.linalg.norm(border-background, axis=1)) < 18:
        center = center[np.linalg.norm(center-background, axis=1)>24]
    if len(center) < 3500:
        return ""
    median = np.median(center, axis=0)
    if (np.linalg.norm(center-median, axis=1)<66).mean() < .54:
        return ""
    return tone(median)


def classify(path):
    import numpy as np
    groups, image, macro = scores(path)
    if np.asarray(image.convert("L")).std() < 5:
        return dict(group="", view="", color="", detail="")
    group = confident(groups["type"], .235, .010)
    if group == "other":
        group = ""
    view = confident(groups["view"], .219, .005)
    if view == "worn" and group not in ("garment", "footwear", "bag or wallet", "accessory"):
        view = ""
    detail = ""
    if group and view != "poster":
        for i in range(len(FEATURES[group])):
            feature = confident(groups[f"{group}_{i}"], .265, .018)
            if feature in DETAILS:
                detail = feature
                break
        if group == "garment" and not detail:
            if confident(groups["texture"], .267, .010) == "flecks" and np.asarray(macro.convert("L")).std() > 5:
                detail = "flecks"
            elif (confident(groups["neck"], .26, .010) == "collar" and
                  confident(groups["style"], .26, .003) in ("polo shirt", "shirt")):
                detail = "collar"
    color = main_color(image) if group and view not in ("poster", "detail", "scene") else ""
    return dict(group=group, view=view, color=color, detail=detail)


_CACHE = OrderedDict()


def detect(ref):
    """Cache predictions by verified content, not by the upload path or the name of the SKU."""
    key = ref["sha256"]
    with LOCK:
        if key not in _CACHE:
            _CACHE[key] = classify(Path(ref["path"]))
            if len(_CACHE) > 256:
                _CACHE.popitem(last=False)
        _CACHE.move_to_end(key)
        return _CACHE[key].copy()


def summarize(photos, expected, name, disabled):
    main = photos[0]
    group = main["group"]
    notes = []
    usable = []
    if main["view"] == "poster":
        notes.append("Ảnh chính có thể chứa nhiều chữ. Nên chọn ảnh sản phẩm rõ hơn.")
        group = ""
    if expected != "item" and group and group != expected:
        notes.append("Nhóm hàng trong ảnh chính khác tên sản phẩm. Kiểm tra lại trước khi tạo video.")
        group = ""
    if group:
        for i, photo in enumerate(photos):
            if photo["view"] == "poster" or (photo["group"] and photo["group"] != group):
                notes.append(f"Ảnh {i+1} có thể khác mẫu. Đã bỏ qua khi phân tích.")
                continue
            if i and photo["color"] and main["color"] and photo["color"] != main["color"]:
                notes.append(f"Ảnh {i+1} có màu khác ảnh chính. Kiểm tra các phiên bản màu.")
                continue
            usable.append(i)
    color = main["color"] if group else ""
    named_colors = {key for key, label in COLORS.items() if re.search(r"\b"+label+r"\b", name, re.I)}
    if color and named_colors and color not in named_colors:
        color = ""
        notes.append("Màu đo được khác tên sản phẩm. Kịch bản không tự thêm màu.")
    details = [(i, photos[i]["detail"]) for i in usable if photos[i]["detail"]]
    index, detail = details[0] if details else (None, "")
    if detail and any({detail, other} == {"buttons", "zipper"} for _,other in details):
        detail, index = "", None
        notes.append("Các ảnh gợi ý kiểu cài khác nhau. Đã bỏ chi tiết chưa chắc chắn.")
    if not group:
        notes.append("Ảnh chính chưa đủ rõ để dùng nhận diện. Đang dùng kịch bản theo tên.")
    accepted = [{"view":VIEWS[p["view"]][0] if p["view"] else "Chưa rõ góc chụp",
                 "used":i in usable} for i,p in enumerate(photos)]
    return dict(status="ready" if group else "uncertain", model=MODEL, disabled=disabled,
                group=group, label=TYPES[group][0] if group else "", color=color,
                color_vi=COLORS.get(color, ""), detail=detail, detail_vi=DETAILS.get(detail, ("",""))[0],
                source=index, views=[p["view"] if i in usable else "" for i,p in enumerate(photos)],
                photos=accepted, notes=notes)


def analyze(refs, expected, name, disabled):
    if "all" in disabled:
        return dict(status="off", disabled=disabled, notes=["Đã tắt AI cho sản phẩm này."])
    if not available():
        return dict(status="missing", disabled=disabled,
                    notes=["Chưa cài CLIP. Studio dùng mẫu theo tên sản phẩm."])
    try:
        photos = [detect(ref) for ref in refs]
    except Exception:
        # Runtime errors can include local paths. Keep the original script workflow usable.
        return dict(status="error", disabled=disabled,
                    notes=["Chưa chạy được CLIP. Kiểm tra bộ cài AI. Đang dùng mẫu theo tên."])
    return summarize(photos, expected, name, disabled)


if __name__ == "__main__":
    engine()
    print(f"{MODEL} · Đã nạp bộ nhận diện trên CPU.")
