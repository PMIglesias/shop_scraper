import os
import json
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from time import sleep
from random import uniform

# --- Configuración base ---
HEADERS = {"User-Agent": "Mozilla/5.0"}

CATEGORY_MAP = {
    "spain": "country",
    "portugal": "country",
    "germany": "country",
    "italy": "country",
    "welted": "construction",
    "cemented": "construction",
    "leather": "material",
    "rubber": "sole",
    "cork": "insole",
    "crepe": "sole",
    "suede": "finish",
    "calf": "material",
    "cowhide": "material",
    "shell cordovan": "material",
    "normal": "fit",
    "boot": "other"
}

# --- Funciones utilitarias ---
def categorize_detail(text):
    t = text.lower()
    for key, cat in CATEGORY_MAP.items():
        if key in t:
            return cat
    return "other"

def fix_image_url(src: str) -> str:
    src = src.replace("_160x.", "_600x.")
    if src.startswith("//"):
        src = "https:" + src
    return src.split("?")[0]

def download_images(img_urls, folder_name):
    os.makedirs(folder_name, exist_ok=True)
    for url in img_urls:
        filename = os.path.basename(urlparse(url).path)
        path = os.path.join(folder_name, filename)
        if os.path.exists(path):
            continue
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            if r.status_code == 200:
                with open(path, "wb") as f:
                    f.write(r.content)
                print(f"  ✅ Imagen guardada: {filename}")
            else:
                print(f"  ⚠️ {r.status_code} → {url}")
        except Exception as e:
            print(f"  ❌ Error {url}: {e}")

def extract_product_data(url, category="Male"):
    """Extrae y devuelve un dict con los datos completos del producto"""
    r = requests.get(url, headers=HEADERS, timeout=20)
    if r.status_code != 200:
        print(f"⚠️ Error {r.status_code} en {url}")
        return None
    soup = BeautifulSoup(r.text, "html.parser")

    # --- datos básicos ---
    title = soup.select_one(".ProductMeta__Title")
    price = soup.select_one(".ProductMeta__Price")
    vendor = soup.select_one(".ProductMeta__Vendor")

    # --- descripción ---
    desc_blocks = soup.select(".ProductMeta__Description p, .ProductMeta__Description span")
    description = " ".join(el.get_text(" ", strip=True) for el in desc_blocks).strip()

    # --- detalles (SVG + p) ---
    product_details = {}
    for div in soup.select(".product-indiviual-detail"):
        p = div.select_one("p")
        if not p:
            continue
        text = p.get_text(strip=True)
        cat = categorize_detail(text)
        if cat not in product_details:
            product_details[cat] = text

    # --- colapsables ---
    items_dict = {}
    for item in soup.select(".Collapsible .Item"):
        name = item.select_one(".Name")
        value = item.select_one(".Value")
        if name and value:
            key = name.get_text(strip=True).lower()
            val = value.get_text(strip=True)
            if key in items_dict:
                if val not in items_dict[key]:
                    items_dict[key].append(val)
            else:
                items_dict[key] = [val]
    items_final = {k: ", ".join(v) if len(v) > 1 else v[0] for k, v in items_dict.items()}

    # --- combinar detalles ---
    merged_details = {**items_final, **product_details}
    for k, v in product_details.items():
        merged_details[k] = v  # prioriza detalles directos

    # --- imágenes ---
    img_tags = soup.select(".Product__SlideshowNavScroller img")
    img_urls = []
    for img in img_tags:
        src = img.get("src")
        if src:
            fixed_url = fix_image_url(src)
            if fixed_url not in img_urls:
                img_urls.append(fixed_url)

    # --- descarga imágenes ---
    product_id = os.path.basename(urlparse(url).path)
    img_folder = os.path.join("images", product_id)
    download_images(img_urls, img_folder)

    # --- estructura final ---
    return {
        "category": category,
        "title": title.get_text(strip=True) if title else None,
        "url": url,
        "vendor": vendor.get_text(strip=True) if vendor else None,
        "price": price.get_text(strip=True) if price else None,
        "img": img_urls,
        "description": description,
        "product_details": merged_details
    }

# --- Ejecución principal ---
def main():
    with open("products_urls.json", "r", encoding="utf-8") as f:
        urls = json.load(f)

    results = []
    for i, url in enumerate(urls, 1):
        print(f"\n🔹 ({i}/{len(urls)}) Procesando {url}")
        sleep(uniform(1.5, 3.5))  # pausa anti bloqueo
        data = extract_product_data(url)
        if data:
            results.append(data)

    with open("products_full_data.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Finalizado. {len(results)} productos guardados en products_full_data.json")

if __name__ == "__main__":
    main()
