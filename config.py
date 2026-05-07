import os
from dotenv import load_dotenv

# Cargar las variables desde el archivo .env
load_dotenv()

ZILLOW_SALE_URL = os.getenv("ZILLOW_SALE_URL")
ZILLOW_RENT_URL = os.getenv("ZILLOW_RENT_URL")
HEADLESS = os.getenv("HEADLESS", "False").lower() in ('true', '1', 't')
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))

# Validación básica
if not ZILLOW_SALE_URL or ZILLOW_SALE_URL == "INGRESA_AQUI_URL_VENTA_PR":
    print("WARNING: ZILLOW_SALE_URL no ha sido configurada correctamente en el .env")

if not ZILLOW_RENT_URL or ZILLOW_RENT_URL == "INGRESA_AQUI_URL_ALQUILER_PR":
    print("WARNING: ZILLOW_RENT_URL no ha sido configurada correctamente en el .env")

def get_target_urls():
    urls = []
    if ZILLOW_SALE_URL and "INGRESA" not in ZILLOW_SALE_URL:
        urls.append(ZILLOW_SALE_URL)
    if ZILLOW_RENT_URL and "INGRESA" not in ZILLOW_RENT_URL:
        urls.append(ZILLOW_RENT_URL)
    return urls
