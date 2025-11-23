import time
import random
import requests
from abc import ABC, abstractmethod
from datetime import datetime
from bs4 import BeautifulSoup
from pymongo import MongoClient

# Selenium
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

# --- 1. Configuración de la Base de Datos (MongoDB) ---
class DatabaseHandler:
    def __init__(self, uri="mongodb://localhost:27017/", db_name="metro_cdmx_db"):
        self.client = MongoClient(uri)
        self.db = self.client[db_name]
        self.collection = self.db["quejas_y_comentarios"]

    def guardar_datos(self, data_list):
        if not data_list:
            print("⚠️ No hay datos para guardar.")
            return
        
        # Evitar duplicados simples verificando si el texto ya existe (opcional)
        nuevos_registros = []
        for item in data_list:
            if self.collection.count_documents({"texto": item["texto"]}) == 0:
                nuevos_registros.append(item)
        
        if nuevos_registros:
            self.collection.insert_many(nuevos_registros)
            print(f"✅ Se guardaron {len(nuevos_registros)} nuevos registros en MongoDB.")
        else:
            print("ℹ️ Todos los registros ya existían en la base de datos.")

# --- 2. Estructura Abstracta del Scraper ---
class MetroScraper(ABC):
    @abstractmethod
    def extraer_datos(self):
        pass

# --- 3. Fuente 1: Noticias y Reportes (BeautifulSoup - Estático) ---
class GoogleNewsScraper(MetroScraper):
    def __init__(self, query="Metro CDMX fallas quejas"):
        self.url = f"https://www.google.com/search?q={query}&tbm=nws"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }

    def extraer_datos(self):
        print(f"🔎 Buscando noticias en Google: {self.url}")
        response = requests.get(self.url, headers=self.headers)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        noticias = []
        # Google cambia sus clases a menudo, buscamos contenedores genéricos de texto
        # Nota: En un entorno real, las clases div suelen ser ofuscadas (ej: 'MBeuO').
        # Usamos selectores aproximados para este ejemplo.
        articulos = soup.find_all("div", role="heading") 
        
        for articulo in articulos:
            texto = articulo.get_text()
            # Intentamos buscar el tiempo relativo si existe en un div cercano
            noticias.append({
                "fuente": "Google News",
                "tipo": "Noticia/Reporte",
                "texto": texto,
                "fecha_extraccion": datetime.now(),
                "sentimiento": "Neutro/Negativo" # Esto se podría analizar con IA luego
            })
            
        return noticias

# --- 4. Fuente 2: Reddit - Comentarios de Usuarios (Selenium - Dinámico) ---
class RedditScraper(MetroScraper):
    def __init__(self, search_query="Metro CDMX"):
        # Buscamos en r/MexicoCity posts recientes sobre el metro
        self.url = f"https://www.reddit.com/r/MexicoCity/search/?q={search_query}&restrict_sr=1&sort=new"
        
        # Configurar Selenium (Modo Headless para que no abra ventana)
        chrome_options = Options()
        chrome_options.add_argument("--headless") 
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        # User agent para evitar bloqueos
        chrome_options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.93 Safari/537.36")
        
        self.driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)

    def extraer_datos(self):
        print(f"🔎 Navegando en Reddit: {self.url}")
        self.driver.get(self.url)
        
        # Esperar carga (sleep simple, idealmente usar WebDriverWait)
        time.sleep(5) 
        
        comentarios = []
        try:
            # Buscamos los títulos de los posts
            posts = self.driver.find_elements(By.TAG_NAME, "h3") # Reddit suele poner titulos en h3 o a
            
            for post in posts:
                titulo = post.text
                if titulo:
                    comentarios.append({
                        "fuente": "Reddit",
                        "tipo": "Usuario",
                        "texto": titulo,
                        "url_origen": self.url,
                        "fecha_extraccion": datetime.now()
                    })
        except Exception as e:
            print(f"❌ Error scraping Reddit: {e}")
        finally:
            self.driver.quit()
            
        return comentarios

# --- 5. Ejecución Principal ---
def main():
    # Inicializar base de datos
    db_handler = DatabaseHandler()

    # Lista de scrapers a ejecutar
    scrapers = [
        GoogleNewsScraper(query="Metro CDMX retrasos"),
        RedditScraper(search_query="Metro CDMX")
    ]

    print("--- INICIANDO PROCESO DE EXTRACCIÓN ---")
    
    for scraper in scrapers:
        try:
            datos = scraper.extraer_datos()
            print(f"   > Se encontraron {len(datos)} elementos en {scraper.__class__.__name__}")
            db_handler.guardar_datos(datos)
        except Exception as e:
            print(f"   > Error ejecutando {scraper.__class__.__name__}: {e}")
            
    print("--- PROCESO TERMINADO ---")
    print("Consulta tu base de datos MongoDB para ver los resultados.")

if __name__ == "__main__":
    main()