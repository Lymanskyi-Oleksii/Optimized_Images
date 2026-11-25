import os
import shutil
import subprocess
from PIL import Image, ImageOps
import pillow_heif

pillow_heif.register_heif_opener()

input_folder = "input_photos"
output_folder = "output_photos"

max_size_kb = 300
max_width = 1920

# фото
photo_start_quality = 85
photo_min_quality = 40
resize_step = 0.9

# іконки / логотипи
icon_max_size = 1024
icon_start_quality = 95
icon_min_quality = 80

# відео (потребує встановленого ffmpeg)
video_extensions = (".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v")
video_max_width = 1280      # обмеження ширини для веб-відео
video_crf = 28              # якість: менше число = краще якість, більший файл (18-32 типовий діапазон)
video_preset = "medium"     # швидкість кодування: ultrafast..veryslow (повільніше = менший файл при тій самій якості)
video_audio_bitrate = "128k"

FFMPEG_AVAILABLE = shutil.which("ffmpeg") is not None

os.makedirs(output_folder, exist_ok=True)


def compress_video(input_path, output_path):
    """Стискає відео в MP4 (H.264) з обмеженням ширини та CRF-якістю."""
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-vf", f"scale='min({video_max_width},iw)':-2",
        "-c:v", "libx264", "-crf", str(video_crf), "-preset", video_preset,
        "-c:a", "aac", "-b:a", video_audio_bitrate,
        "-movflags", "+faststart",  # для швидкого старту відтворення на сайті
        output_path,
    ]
    result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    return result.returncode == 0, result.stderr


def has_alpha(img):
    return img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)


def load_image(path):
    img = Image.open(path)
    # застосовуємо EXIF-орієнтацію (важливо для фото з телефону)
    img = ImageOps.exif_transpose(img)
    return img


for filename in os.listdir(input_folder):
    lower_name = filename.lower()

    # =======================
    # 🎬 ВІДЕО
    # =======================
    if lower_name.endswith(video_extensions):
        if not FFMPEG_AVAILABLE:
            print(f"⚠️ {filename} — ffmpeg не знайдено в системі, відео пропущено")
            continue

        input_path = os.path.join(input_folder, filename)
        output_name = os.path.splitext(filename)[0] + ".mp4"
        output_path = os.path.join(output_folder, output_name)
        original_size_mb = os.path.getsize(input_path) / (1024 * 1024)

        ok, err = compress_video(input_path, output_path)
        if ok and os.path.exists(output_path):
            new_size_mb = os.path.getsize(output_path) / (1024 * 1024)
            print(f"🎬 {filename}: {original_size_mb:.1f} MB → {new_size_mb:.1f} MB ({output_name})")
        else:
            print(f"❌ Помилка стиснення відео {filename}: {err[-300:] if err else 'невідома помилка'}")
        continue

    if not lower_name.endswith((".jpg", ".jpeg", ".png", ".heic", ".webp")):
        continue

    input_path = os.path.join(input_folder, filename)
    original_size_kb = os.path.getsize(input_path) / 1024
    is_webp = lower_name.endswith(".webp")

    output_name = os.path.splitext(filename)[0] + ".webp"
    output_path = os.path.join(output_folder, output_name)

    try:
        img = load_image(input_path)
        alpha = has_alpha(img)
        img = img.convert("RGBA") if alpha else img.convert("RGB")

        # іконка визначається за малим розміром І наявністю прозорості
        # (просте фото рідко має альфа-канал; це надійніше, ніж лише розмір)
        is_icon = alpha and img.width <= icon_max_size and img.height <= icon_max_size

        # вже webp і вже ≤300 KB — просто копіюємо, не перестискаємо
        if is_webp and original_size_kb <= max_size_kb:
            shutil.copy2(input_path, output_path)
            print(f"⏭ {filename} вже ≤300 KB — скопійовано без змін")
            continue

        # =======================
        # 🎨 ІКОНКИ / ЛОГОТИПИ (з прозорістю)
        # =======================
        if is_icon:
            quality = icon_start_quality
            while quality >= icon_min_quality:
                img.save(output_path, "webp", quality=quality, method=6, optimize=True)
                size_kb = os.path.getsize(output_path) / 1024
                if size_kb <= max_size_kb:
                    print(f"🟦 Іконка {filename} → {int(size_kb)} KB (q={quality})")
                    break
                quality -= 5
            else:
                print(f"⚠️ Іконку {filename} не вдалося стиснути до 300 KB (лишилось q={icon_min_quality})")
            continue

        # =======================
        # 📸 ФОТО
        # =======================
        if alpha:
            # рідкісний випадок: велике зображення з прозорістю, що не підпадає під "іконку"
            img = Image.alpha_composite(Image.new("RGBA", img.size, (255, 255, 255, 255)), img).convert("RGB")

        if img.width > max_width:
            ratio = max_width / img.width
            img = img.resize((max_width, int(img.height * ratio)), Image.LANCZOS)

        success = False
        while img.width > 300:
            quality = photo_start_quality
            while quality >= photo_min_quality:
                img.save(output_path, "webp", quality=quality, optimize=True)
                size_kb = os.path.getsize(output_path) / 1024
                if size_kb <= max_size_kb:
                    print(f"✅ Фото {filename} → {int(size_kb)} KB (q={quality}, w={img.width})")
                    success = True
                    break
                quality -= 5

            if success:
                break

            new_w = int(img.width * resize_step)
            new_h = int(img.height * resize_step)
            img = img.resize((new_w, new_h), Image.LANCZOS)

        if not success:
            print(f"❌ Фото {filename} не вдалося довести до 300 KB навіть після зменшення розміру")

    except Exception as e:
        print(f"❌ Помилка з {filename}: {e}")

print("\n✅ Завершено!)))")