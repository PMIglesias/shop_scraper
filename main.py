import requests
from bs4 import BeautifulSoup
import pandas as pd
import sqlite3
import time
import random
from datetime import datetime
from tqdm import tqdm
from urllib.parse import urljoin
import os

# -------------------------
# Configuración
# -------------------------
BASE_URL = "https://www.shoepassion.eu/collections/mens-shoes?page={}"
BASE_DOMAIN = "https://www.shoepassion.eu"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

# Carpeta de guardado
DATA_FOLDER = "data"
os.makedirs(DATA_FOLDER, exist_ok=True)

# -------------------------
# Funciones
# -------------------------
def get_total_pages():
    """Obtiene el número total de páginas desde la primera página."""
    response = requests.get(BASE_URL.format(1), headers=HEADERS)
    soup = BeautifulSoup(response.text, "html.parser")

    pagination = soup.select_one(".Pagination__Nav")
    if not pagination:
        return 1

    pages = [int(a.text) for a in pagination.select("a.Pagination__NavItem") if a.text.isdigit()]
    return max(pages) if pages else 1

def extract_image_url(image_tag, default_width=600):
    """Extrae la mejor URL de imagen disponible y reemplaza {width} por un número concreto."""
    if not image_tag:
        return ""
    
    url = ""
    
    # Prioridad: data-srcset -> srcset -> data-src -> src
    if image_tag.has_attr("data-srcset"):
        urls = [u.split()[0] for u in image_tag["data-srcset"].split(",")]
        url = urls[-1]  # última resolución
    elif image_tag.has_attr("srcset"):
        urls = [u.split()[0] for u in image_tag["srcset"].split(",")]
        url = urls[-1]
    elif image_tag.has_attr("data-src"):
        url = image_tag["data-src"]
    elif image_tag.has_attr("src"):
        url = image_tag["src"]

    # Reemplazar placeholder {width} si existe
    if "{width}" in url:
        url = url.replace("{width}", str(default_width))

    # Limpiar // y parámetros ?v=
    url = url.lstrip("//")
    full_url = urljoin("https://", url)
    if "?v=" in full_url:
        full_url = full_url.split("?v=")[0]

    return full_url

def clean_url(url):
    """Devuelve URL completa del producto."""
    if not url:
        return ""
    return urljoin(BASE_DOMAIN, url.strip())

def scrape_page(page_number):
    """Extrae los datos de una sola página."""
    url = BASE_URL.format(page_number)
    response = requests.get(url, headers=HEADERS)
    soup = BeautifulSoup(response.text, "html.parser")

    products = []
    items = soup.select(".ProductItem")

    for item in items:
        vendor = item.select_one(".ProductItem__Vendor")
        title = item.select_one(".ProductItem__Title")
        price = item.select_one(".ProductItem__Price")
        link = item.select_one(".ProductItem__ImageWrapper a")

        # Manejo de imagen
        image_tag = item.select_one(".ProductItem__ImageWrapper img")
        image_url = extract_image_url(image_tag, default_width=600)

        products.append({
            "vendor": vendor.text.strip() if vendor else "",
            "title": title.text.strip() if title else "",
            "price": price.text.strip() if price else "",
            "url": clean_url(link["href"]) if link and link.has_attr("href") else "",
            "image": image_url
        })

    # Verificación rápida de ejemplo
    if products:
        print(f"🔎 Ejemplo producto página {page_number}:")
        print(products[0])

    return products

def save_to_files(data):
    """Guarda los resultados en CSV, JSON y SQLite con fecha/hora."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # CSV
    csv_filename = os.path.join(DATA_FOLDER, f"products_{timestamp}.csv")
    pd.DataFrame(data).to_csv(csv_filename, index=False)
    print(f"✅ Archivo CSV guardado: {csv_filename}")

    # JSON
    json_filename = os.path.join(DATA_FOLDER, f"products_{timestamp}.json")
    pd.DataFrame(data).to_json(json_filename, orient="records", indent=2)
    print(f"✅ Archivo JSON guardado: {json_filename}")

    # SQLite
    db_filename = os.path.join(DATA_FOLDER, f"products_{timestamp}.db")
    conn = sqlite3.connect(db_filename)
    pd.DataFrame(data).to_sql("products", conn, if_exists="replace", index=False)
    conn.close()
    print(f"✅ Base de datos SQLite creada: {db_filename}")

# -------------------------
# Main
# -------------------------
def main():
    print("🔍 Iniciando scraping...")
    total_pages = get_total_pages()
    print(f"📄 Total de páginas detectadas: {total_pages}")

    all_products = []

    # Recorrido con barra de progreso
    for page in tqdm(range(1, total_pages + 1), desc="Scraping páginas", unit="página"):
        products = scrape_page(page)
        all_products.extend(products)

        # Espera aleatoria entre 3 y 6 segundos
        sleep_time = random.uniform(3, 6)
        time.sleep(sleep_time)

    print("\n✅ Scraping completado.")
    print(f"📦 Total de productos recopilados: {len(all_products)}")

    save_to_files(all_products)

if __name__ == "__main__":
    main()
