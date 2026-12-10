
import os
import re
import time

import requests
from bs4 import BeautifulSoup

URL_TOP100 = "https://www.gutenberg.org/browse/scores/top"
URL_BASE = "https://www.gutenberg.org"
CARPETA_LIBROS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "libros")

HEADERS = {"User-Agent": "ProyectoPySpark-SistemasDistribuidos/1.0"}


def obtener_top100():
    respuesta = requests.get(URL_TOP100, headers=HEADERS, timeout=30)
    respuesta.raise_for_status()
    soup = BeautifulSoup(respuesta.text, "html.parser")

    titulo = soup.find("h2", string=re.compile("Top 100 EBooks yesterday"))
    lista = titulo.find_next("ol")

    libros = []
    for a in lista.find_all("a"):
        if "/ebooks/" in a["href"]:
            id_libro = a["href"].split("/ebooks/")[1]
            #el texto viene como "Titulo by Autor (1234)", pero nos interesa el título nada más
            nombre = re.sub(r"\s*\(\d+\)$", "", a.text).split(" by ")[0].strip()
            libros.append((id_libro, nombre))
    return libros[:100]


def url_txt(id_libro):
    #En la página del libro se busca el enlace de la opción "Plain Text"
    pagina = requests.get(f"{URL_BASE}/ebooks/{id_libro}", headers=HEADERS, timeout=30)
    pagina.raise_for_status()
    soup = BeautifulSoup(pagina.text, "html.parser")

    enlace = soup.find("a", type=re.compile(r"^text/plain"))
    if enlace is None:
        return None
    href = enlace["href"]
    return href if href.startswith("http") else URL_BASE + href


def nombre_archivo(id_libro, nombre):
    #Windows truena con estos caracteres en el nombre de un archivo
    limpio = re.sub(r'[\\/:*?"<>|\r\n]', "", nombre).strip()
    return f"{id_libro}_{limpio[:120]}.txt"


def libros_descargados(carpeta=CARPETA_LIBROS):
    if not os.path.isdir(carpeta):
        return []
    return sorted(f for f in os.listdir(carpeta) if f.endswith(".txt"))


def descargar_libros(n, carpeta=CARPETA_LIBROS):
    #En este punto descarga a 'carpeta' los primeros n libros del top 100 que tengan versión txt.
    #Luego se encarga de retornar esto, como un resumen: {"descargados": [...], "existentes": [...], "sin_txt": [...], "errores": [...]}
    n = max(1, min(int(n), 100))
    os.makedirs(carpeta, exist_ok=True)

    resumen = {"descargados": [], "existentes": [], "sin_txt": [], "errores": []}
    conseguidos = 0

    #Se recorre la lista en orden. Si un libro no tiene txt se salta y se sigue con el siguiente.
    for id_libro, nombre in obtener_top100():
        if conseguidos == n:
            break

        archivo = nombre_archivo(id_libro, nombre)
        ruta = os.path.join(carpeta, archivo)
        if os.path.exists(ruta):
            resumen["existentes"].append(nombre)
            conseguidos += 1
            continue
        try:
            url = url_txt(id_libro)
            if url is None:
                resumen["sin_txt"].append(nombre)
                continue

            texto = requests.get(url, headers=HEADERS, timeout=60)
            texto.raise_for_status()
            texto.encoding = "utf-8"
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(texto.text)

            resumen["descargados"].append(nombre)
            conseguidos += 1
        except Exception as e:
            resumen["errores"].append(f"{nombre}: {e}")

        time.sleep(1)  #esto es nomás una pausa para no saturar a Gutenberg

    return resumen

if __name__ == "__main__":
    print(descargar_libros(3))
