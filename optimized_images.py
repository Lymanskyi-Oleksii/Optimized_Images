import os
from PIL import Image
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

os.makedirs(output_folder, exist_ok=True)

for filename in os.listdir(input_folder):
    if not filename.lower().endswith((".jpg", ".jpeg", ".png", ".heic", ".webp")):
        continue

    input_path = os.path.join(input_folder, filename)
    original_size_kb = os.path.getsize(input_path) / 1024
    is_webp = filename.lower().endswith(".webp")

    output_name = os.path.splitext(filename)[0] + ".webp"
    output_path = os.path.join(output_folder, output_name)

    try:
        img = Image.open(input_path).convert("RGB")

        # 🟦 визначаємо іконку
        is_icon = img.width <= icon_max_size and img.height <= icon_max_size

        # 🟢 webp і вже < 300 KB — пропускаємо
        if is_webp and original_size_kb <= max_size_kb:
            print(f"⏭ {filename} вже ≤300 KB — пропущено")
            continue

        # =======================
        # 🎨 ІКОНКИ / ЛОГОТИПИ
        # =======================
        if is_icon:
            quality = icon_start_quality

            while quality >= icon_min_quality:
                img.save(
                    output_path,
                    "webp",
                    quality=quality,
                    method=6,
                    optimize=True
                )
                size_kb = os.path.getsize(output_path) / 1024

                if size_kb <= max_size_kb:
                    print(f"🟦 Іконка {filename} → {int(size_kb)} KB (q={quality})")
                    break

                quality -= 5

            if quality < icon_min_quality:
                print(f"⚠️ Іконку {filename} не вдалося стиснути до 300 KB")

            continue

        # =======================
        # 📸 ФОТО
        # =======================

        # обмеження стартового розміру
        if img.width > max_width:
            ratio = max_width / img.width
            img = img.resize(
                (max_width, int(img.height * ratio)),
                Image.LANCZOS
            )

        success = False

        while img.width > 300:
            quality = photo_start_quality

            while quality >= photo_min_quality:
                img.save(output_path, "webp", quality=quality, optimize=True)
                size_kb = os.path.getsize(output_path) / 1024

                if size_kb <= max_size_kb:
                    print(f"✅ Фото {filename} → {int(size_kb)} KB")
                    success = True
                    break

                quality -= 5

            if success:
                break

            # 🔽 зменшення розміру (НЕ crop!)
            new_w = int(img.width * resize_step)
            new_h = int(img.height * resize_step)
            img = img.resize((new_w, new_h), Image.LANCZOS)

        if not success:
            print(f"❌ Фото {filename} не вдалося довести до 300 KB")

    except Exception as e:
        print(f"❌ Помилка з {filename}: {e}")

print("\n✅ Завершено!)))")
