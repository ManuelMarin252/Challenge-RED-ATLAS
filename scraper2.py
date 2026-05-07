import json
import httpx
import asyncio
from loguru import logger
from database import DatabaseManager
from scraper import parse_listing_data

async def main():
    """
    Scraper Bonus (HTTP-Only):
    Lee los headers y cookies interceptados por scraper.py y hace la petición HTTP
    directamente al backend de Zillow, eludiendo la necesidad de abrir Playwright.
    """
    logger.info("Iniciando Scraper Bonus (HTTP-Only)")
    
    try:
        with open("intercepted_headers.json", "r", encoding="utf-8") as f:
            requests_data = json.load(f)
    except FileNotFoundError:
        logger.error("No se encontró intercepted_headers.json. Por favor, corre scraper.py primero.")
        return
    except json.JSONDecodeError:
        logger.error("intercepted_headers.json está corrupto. Corre scraper.py de nuevo.")
        return

    if not requests_data:
        logger.error("El archivo de headers está vacío.")
        return

    db = DatabaseManager()

    # Usamos httpx para hacer peticiones HTTP asíncronas de alta velocidad
    async with httpx.AsyncClient() as client:
        for req in requests_data:
            url = req.get("url")
            method = req.get("method")
            headers = req.get("headers", {})
            body = req.get("body")
            
            # Remover pseudo-headers de HTTP/2 y codificaciones problemáticas
            clean_headers = {}
            for k, v in headers.items():
                if not k.startswith(":") and k.lower() not in ["accept-encoding", "content-length"]:
                    clean_headers[k] = v
            
            logger.info(f"Ejecutando petición {method} HTTP-Only a: {url[:80]}...")
            
            try:
                if method.upper() == "GET":
                    response = await client.get(url, headers=clean_headers, timeout=30.0)
                else:
                    response = await client.request(method, url, headers=clean_headers, content=body, timeout=30.0)
                
                response.raise_for_status()
                data = response.json()
                
                results = data.get("cat1", {}).get("searchResults", {}).get("mapResults", [])
                logger.success(f"¡Extracción exitosa HTTP-Only! {len(results)} propiedades encontradas.")
                
                for item in results:
                    # Usamos el mismo parser del scraper principal
                    listing = parse_listing_data(item)
                    
                    # Chequear duplicados (Resume logic simulada) como en el scraper principal
                    existing = db.get_listing(listing.zpid)
                    if existing and existing['status'] == 'done':
                        logger.debug(f"ZPID {listing.zpid} ya existe y está finalizado. Omitiendo.")
                        continue
                        
                    db.upsert_listing(listing)
                    logger.info(f"Guardado ZPID {listing.zpid} en BD (Vía HTTP-Only).")
                    
            except httpx.HTTPStatusError as e:
                logger.error(f"Zillow rechazó la petición HTTP pura ({e.response.status_code}). ¿Cookie caducada o PerimeterX bloqueando HTTP?")
            except Exception as e:
                logger.error(f"Fallo la extracción HTTP-Only: {e}")

if __name__ == "__main__":
    asyncio.run(main())
