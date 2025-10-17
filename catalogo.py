import os
import json
import requests
import pandas as pd
from bs4 import BeautifulSoup
from time import sleep
from random import uniform, choice
from datetime import datetime
from urllib.parse import urljoin, urlparse

# --- CONFIGURACIÓN ---
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

DATA_FOLDER = "data"
IMAGES_FOLDER = "images"
os.makedirs(DATA_FOLDER, exist_ok=True)
os.makedirs(IMAGES_FOLDER, exist_ok=True)

# --- FUNCIONES AUXILIARES ---

def get_total_pages(base_url):
    """Detecta el número total de páginas del catálogo."""
    r = requests.get(base_url, headers=HEADERS)
    soup = BeautifulSoup(r.text, "html.parser")
    pagination = soup.select_one(".Pagination__Nav")
    if not pagination:
        return 1
    pages = [int(a.text) for a in pagination.select("a.Pagination__NavItem") if a.text.isdigit()]
    return max(pages) if pages else 1

def extract_image_url(image_tag, default_width=600):
    """Extrae la mejor URL de imagen y la limpia."""
    if not image_tag:
        return ""
    url = ""
    if image_tag.has_attr("data-srcset"):
        urls = [u.split()[0] for u in image_tag["data-srcset"].split(",")]
        url = urls[-1]
    elif image_tag.has_attr("srcset"):
        urls = [u.split()[0] for u in image_tag["srcset"].split(",")]
        url = urls[-1]
    elif image_tag.has_attr("data-src"):
        url = image_tag["data-src"]
    elif image_tag.has_attr("src"):
        url = image_tag["src"]
    if "{width}" in url:
        url = url.replace("{width}", str(default_width))
    url = url.lstrip("//")
    full_url = urljoin("https://", url)
    if "?v=" in full_url:
        full_url = full_url.split("?v=")[0]
    return full_url

def clean_url(base, href):
    """Devuelve URL completa del producto."""
    return urljoin(base, href.strip())

def fix_image_url(src):
    """Corrige URL de miniatura a resolución 600x."""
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
            else:
                print(f"⚠️ {r.status_code} → {url}")
        except Exception as e:
            print(f"❌ Error {url}: {e}")

# --- FASE 1: CATALOGO ---
def scrape_catalog(category, base_url):
    all_products = []
    total_pages = get_total_pages(base_url)
    print(f"\n📄 Total de páginas detectadas: {total_pages}")

    for page in range(1, total_pages + 1):
        url = f"{base_url}?page={page}"
        print(f"🔎 Página {page}/{total_pages}: {url}")
        r = requests.get(url, headers=HEADERS)
        if r.status_code != 200:
            print(f"⚠️ Error {r.status_code}, saltando página {page}")
            continue

        soup = BeautifulSoup(r.text, "html.parser")
        items = soup.select(".ProductItem")

        for item in items:
            vendor = item.select_one(".ProductItem__Vendor")
            title = item.select_one(".ProductItem__Title")
            price = item.select_one(".ProductItem__Price")
            link = item.select_one(".ProductItem__ImageWrapper a")
            image_tag = item.select_one(".ProductItem__ImageWrapper img")
            image_url = extract_image_url(image_tag)

            all_products.append({
                "category": category,
                "vendor": vendor.text.strip() if vendor else "",
                "title": title.text.strip() if title else "",
                "price": price.text.strip() if price else "",
                "url": clean_url(base_url, link["href"]) if link and link.has_attr("href") else "",
                "image": image_url
            })

        sleep(uniform(2, 4))

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_filename = os.path.join(DATA_FOLDER, f"catalog_products_{timestamp}.json")

    with open(json_filename, "w", encoding="utf-8") as f:
        json.dump(all_products, f, indent=2, ensure_ascii=False)

    print(f"\n✅ {len(all_products)} productos guardados en {json_filename}")

    # Muestra resumen
    if all_products:
        print("\n📊 Resumen:")
        print(f"   Categoría: {category}")
        print(f"   Total: {len(all_products)} productos")
        print(f"   Ejemplo aleatorio:\n   {choice(all_products)}")

    return json_filename

# --- FASE 2: PRODUCTOS ---
def scrape_product_details(json_file):
    with open(json_file, "r", encoding="utf-8") as f:
        products = json.load(f)

    results = []
    for i, p in enumerate(products, 1):
        print(f"\n({i}/{len(products)}) Procesando {p['title']}...")
        r = requests.get(p["url"], headers=HEADERS)
        if r.status_code != 200:
            print(f"⚠️ Error {r.status_code} en {p['url']}")
            continue

        soup = BeautifulSoup(r.text, "html.parser")

        # Descripción
        desc_blocks = soup.select(".ProductMeta__Description p, .ProductMeta__Description span")
        description = " ".join(el.get_text(" ", strip=True) for el in desc_blocks).strip()

        # Detalles colapsables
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
        merged_details = {k: ", ".join(v) if len(v) > 1 else v[0] for k, v in items_dict.items()}

        # Imágenes
        img_tags = soup.select(".Product__SlideshowNavScroller img")
        img_urls = []
        for img in img_tags:
            src = img.get("src")
            if src:
                fixed_url = fix_image_url(src)
                if fixed_url not in img_urls:
                    img_urls.append(fixed_url)

        # Descargar imágenes
        product_id = os.path.basename(urlparse(p["url"]).path)
        folder = os.path.join(IMAGES_FOLDER, product_id)
        download_images(img_urls, folder)

        results.append({
            "category": p["category"],
            "vendor": p["vendor"],
            "title": p["title"],
            "price": p["price"],
            "url": p["url"],
            "img": img_urls,
            "description": description,
            "product_details": merged_details
        })

        sleep(uniform(2, 4))

    # Guardar resultado final
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file = os.path.join(DATA_FOLDER, f"full_products_{timestamp}.json")
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n✅ Datos detallados guardados en {out_file}")

# --- MAIN ---
def main():
    print("🔍 Iniciando scraping Shoepassion")
    base_url = input("➡️  Ingrese la URL del catálogo (ej: https://www.shoepassion.eu/collections/mens-shoes): ").strip()
    category = input("➡️  Ingrese el nombre de la categoría (ej: Men Shoes): ").strip()

    json_file = scrape_catalog(category, base_url)

    choice_input = input("\n¿Desea continuar con la descarga de detalles e imágenes? (S/N): ").strip().lower()
    if choice_input in ["s", "y"]:
        scrape_product_details(json_file)
    else:
        print("❎ Proceso finalizado solo con el catálogo.")

if __name__ == "__main__":
    main()
