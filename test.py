import json
import requests
from bs4 import BeautifulSoup

# --- CONFIGURACIÓN DE DETECCIÓN DE CATEGORÍAS ---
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

def categorize_detail(text):
    t = text.lower()
    for key, cat in CATEGORY_MAP.items():
        if key in t:
            return cat
    return "other"

# --- LECTURA DEL ARCHIVO CON URLs ---
with open("./data/products_20251015_073319.json", "r", encoding="utf-8") as f:
    products = json.load(f)

# Tomamos el primer producto como prueba
product = products[0]
url = product.get("url")
category = product.get("category", "Male")  # Valor por defecto si no viene definido

print(f"🔗 Probando con URL: {url}")

# --- DESCARGA DEL HTML ---
headers = {"User-Agent": "Mozilla/5.0"}
response = requests.get(url, headers=headers)
if response.status_code != 200:
    raise Exception(f"Error al descargar la página: {response.status_code}")
soup = BeautifulSoup(response.text, "html.parser")

# --- TITULO, PRECIO, VENDEDOR ---
title = soup.select_one(".ProductMeta__Title")
price = soup.select_one(".ProductMeta__Price")
vendor = soup.select_one(".ProductMeta__Vendor")

# --- IMAGEN PRINCIPAL ---
img_tag = soup.select_one(".ProductItem__Image, .Product__Slideshow img")
img_url = None
if img_tag and img_tag.get("srcset"):
    img_url = "https:" + img_tag["srcset"].split(" ")[0]
elif img_tag and img_tag.get("src"):
    img_url = "https:" + img_tag["src"]

# --- DESCRIPCIÓN ---
desc_blocks = soup.select(".ProductMeta__Description p, .ProductMeta__Description span")
description = " ".join(el.get_text(" ", strip=True) for el in desc_blocks).strip()

# --- PRODUCT INDIVIDUAL DETAIL ---
product_details = {}
for div in soup.select(".product-indiviual-detail"):
    p = div.select_one("p")
    if not p:
        continue
    text = p.get_text(strip=True)
    category_detected = categorize_detail(text)
    if category_detected not in product_details:
        product_details[category_detected] = text

# --- COLLAPSIBLE ITEMS ---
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

# --- Combinar duplicados en listas unificadas ---
items_final = {k: ", ".join(v) if len(v) > 1 else v[0] for k, v in items_dict.items()}

# --- Unificar detalles e items ---
merged_details = {**items_final, **product_details}
# Priorizar los datos de product_details
for k, v in product_details.items():
    merged_details[k] = v

# --- ESTRUCTURA FINAL ---
product_data = {
    "category": category,
    "title": title.get_text(strip=True) if title else None,
    "url": url,
    "vendor": vendor.get_text(strip=True) if vendor else None,
    "price": price.get_text(strip=True) if price else None,
    "img": img_url,
    "description": description,
    "product_details": merged_details
}

# --- MOSTRAR RESULTADO FINAL ---
print("\n📦 RESULTADO FINAL:")
print(json.dumps(product_data, indent=2, ensure_ascii=False))
