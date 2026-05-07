import asyncio
import json
import os
from datetime import datetime
from urllib.parse import urlparse
from loguru import logger
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

from config import get_target_urls, HEADLESS, MAX_RETRIES
from database import DatabaseManager
from models import ListingCreate

# Configuración de Logging
logger.add("logs/scraper_{time}.log", rotation="10 MB", level="INFO")

db = DatabaseManager()

def parse_listing_data(property_data: dict) -> ListingCreate:
    """
    Extrae los campos requeridos del JSON devuelto por Zillow.
    Dado que la estructura de Zillow puede variar, se utiliza un enfoque defensivo (get).
    """
    zpid = str(property_data.get("zpid", ""))
    
    # Extraer información básica (puede estar en la raíz o dentro de hdpData)
    hdp_data = property_data.get("hdpData", {}).get("homeInfo", {})
    
    url = property_data.get("detailUrl", "")
    if url and not url.startswith("http"):
        url = f"https://www.zillow.com{url}"
        
    price_str = str(property_data.get("price", "0")).replace("$", "").replace(",", "").replace("+", "").replace("/mo", "").strip()
    price = int(price_str) if price_str.isdigit() else 0
    
    latitude = property_data.get("latLong", {}).get("latitude") or hdp_data.get("latitude")
    longitude = property_data.get("latLong", {}).get("longitude") or hdp_data.get("longitude")
    
    return ListingCreate(
        zpid=zpid,
        url=url,
        listing_status=property_data.get("statusType") or hdp_data.get("homeStatus", ""),
        property_type=property_data.get("homeType") or hdp_data.get("homeType", ""),
        latitude=latitude,
        longitude=longitude,
        price=price,
        bedrooms=int(property_data.get("beds", 0)),
        bathrooms=float(property_data.get("baths", 0.0)),
        living_area=int(property_data.get("area", 0)),
        address=property_data.get("address", ""),
        description=hdp_data.get("description", "")[:2000],  # Truncar a 2000 chars
        photo_url=property_data.get("imgSrc", ""),
        data=json.dumps(property_data),
        scraped_at=datetime.utcnow().isoformat(),
        status="done"
    )

class ZillowScraper:
    def __init__(self):
        self.intercepted_data = []
        self.headers_saved = False

    async def handle_request(self, request):
        """
        Intercepta la petición y guarda los headers (Cookies, User-Agent, etc.)
        para un futuro backend 100% automático sin navegador.
        """
        if "async-create-search-page-state" in request.url or "GetSearchPageState" in request.url:
            try:
                headers = await request.all_headers()
                
                # Leer el archivo existente para agregar las dos peticiones (Venta y Alquiler)
                try:
                    with open("intercepted_headers.json", "r", encoding="utf-8") as f:
                        saved_data = json.load(f)
                    if isinstance(saved_data, dict):
                        saved_data = []  # Resetear si es el formato viejo
                except (FileNotFoundError, json.JSONDecodeError):
                    saved_data = []
                    
                body = request.post_data
                
                # Evitar duplicados exactos considerando la URL y el Body
                if not any(d.get("url") == request.url and d.get("body") == body for d in saved_data):
                    saved_data.append({
                        "url": request.url,
                        "method": request.method,
                        "headers": headers,
                        "body": body
                    })
                    
                    with open("intercepted_headers.json", "w", encoding="utf-8") as f:
                        json.dump(saved_data, f, indent=4)
                    logger.info("Headers completos (incluyendo Cookies) guardados en intercepted_headers.json")
            except Exception as e:
                logger.error(f"Error interceptando headers: {e}")

    async def handle_response(self, response):
        """
        Intercepta la respuesta y extrae el JSON directo (API interna sobre DOM).
        """
        if "async-create-search-page-state" in response.url and response.status == 200:
            logger.info("¡Respuesta de API de búsqueda interceptada!")
            try:
                data = await response.json()
                # Zillow comúnmente guarda los resultados en cat1 -> searchResults -> listResults
                # u objects parecidos. Depende del tipo de búsqueda.
                results = data.get("cat1", {}).get("searchResults", {}).get("listResults", [])
                if not results:
                    # Alternativa común
                    results = data.get("cat1", {}).get("searchResults", {}).get("mapResults", [])
                
                logger.info(f"Se encontraron {len(results)} propiedades en la respuesta JSON.")
                self.intercepted_data.extend(results)
            except Exception as e:
                logger.error(f"Error parseando el JSON de la respuesta: {e}")

    @retry(
        wait=wait_exponential(multiplier=2, min=2, max=10),
        stop=stop_after_attempt(MAX_RETRIES),
        retry=retry_if_exception_type(PlaywrightTimeoutError)
    )
    async def scrape_url(self, context, url):
        """
        Navega a la URL, extrae datos y cierra la página. Mantiene el contexto abierto
        para preservar la sesión y las cookies de PerimeterX.
        """
        logger.info(f"Iniciando scrapeo de URL: {url}")
        
        page = await context.new_page()
        
        # Resetear datos por URL
        self.intercepted_data = []
        
        # 3. Intercepción de Tráfico de Red (API interna)
        page.on("request", self.handle_request)
        page.on("response", self.handle_response)
        
        try:
            # Ir a la página y esperar a que el DOM cargue
            await page.goto(url, wait_until="domcontentloaded")
            
            # Pausa breve inicial
            await page.wait_for_timeout(3000)
            
            # 4. Evasión Híbrida: Detección de Captcha "Press and Hold"
            captcha_locator = page.locator("#px-captcha")
            try:
                if await captcha_locator.is_visible(timeout=2000):
                    logger.warning("⚠️ Captcha de PerimeterX detectado. Tienes 60 segundos para resolver el 'Press and Hold' en el navegador...")
                    await captcha_locator.wait_for(state="hidden", timeout=60000)
                    logger.success("Captcha resuelto. Esperando recarga de datos...")
                    await page.wait_for_timeout(5000)  # Esperar a que recargue el JSON
            except PlaywrightTimeoutError:
                pass  # El check falló o no desapareció, seguimos intentando
            
            # Pausa adicional dinámica para esperar el XHR post-captcha o redes lentas
            wait_cycles = 0
            while not self.intercepted_data and wait_cycles < 15:
                await page.wait_for_timeout(2000)
                wait_cycles += 1
            
            if not self.intercepted_data:
                logger.warning(f"No se detectaron propiedades para la URL. ¿Bloqueo de PerimeterX o JSON diferente?")
            else:
                logger.success(f"Extracción finalizada para URL. Total crudo: {len(self.intercepted_data)}")
                
                # Procesar y guardar en Base de Datos
                for item in self.intercepted_data:
                    try:
                        listing = parse_listing_data(item)
                        
                        # No duplicados (Resume logic simulada)
                        existing = db.get_listing(listing.zpid)
                        if existing and existing['status'] == 'done':
                            logger.debug(f"ZPID {listing.zpid} ya existe y está finalizado. Omitiendo.")
                            continue
                            
                        db.upsert_listing(listing)
                        logger.info(f"Guardado ZPID {listing.zpid} en BD.")
                    except Exception as e:
                        logger.error(f"Error procesando item: {e}")
                        
        except PlaywrightTimeoutError as e:
            logger.error(f"Timeout al navegar a {url}. Reintentando...")
            raise e
        finally:
            # Gestión de Memoria: Cerrar página, pero MANTENER contexto
            await page.close()
            logger.info("Página cerrada (Memory freed, Context preserved).")

async def main():
    target_urls = get_target_urls()
    if not target_urls:
        logger.error("No se han configurado las URLs en el archivo .env. Scraper abortado.")
        return

    scraper = ZillowScraper()
    
    async with async_playwright() as p:
        try:
            # Usar un perfil persistente local. Esto guarda cookies, captchas y sesión 
            # de manera permanente sin interferir con tu Chrome principal.
            logger.info("Lanzando Chromium con Perfil Persistente local...")
            context = await p.chromium.launch_persistent_context(
                user_data_dir="./chrome_profile",
                headless=HEADLESS,
                viewport={"width": 1920, "height": 1080},
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--disable-infobars'
                ]
            )
            logger.success("Navegador persistente iniciado exitosamente.")
        except Exception as e:
            logger.error(f"Error al lanzar el navegador persistente: {e}")
            return
            
        for url in target_urls:
            try:
                await scraper.scrape_url(context, url)
            except Exception as e:
                logger.error(f"Fallo definitivo al procesar {url} después de los reintentos permitidos: {e}")
                
        await context.close()
        logger.info("Proceso de extracción finalizado completamente. Sesión guardada en ./chrome_profile.")

if __name__ == "__main__":
    asyncio.run(main())
