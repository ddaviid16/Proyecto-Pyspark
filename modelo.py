# Paso 2: vectores de pesos (TF-IDF) y matriz de similitudes con PySpark.
# Pasos 3 y 4: leer de disco esos resultados para describir un libro y recomendar libros.

# Fórmulas (son las mismas de la tarea del sistema de recomendación):
#   TF_ij = frecuencia de la palabra i en el libro j / total de palabras del libro j
#   DF_i  = libros donde aparece i / N
#   W_ij  = TF_ij * ln(1 / DF_i + 1)
#   S_ij  = (V_i · V_j) / (||V_i|| ||V_j||)
#
# Todo el cálculo usa DataFrames con funciones propias de Spark (regexp_replace, split,
# explode, groupBy, join...), como lo que hicimos en el notebook de frecuencias en Colab.
# De esa forma el trabajo corre dentro de Spark y no hace falta lanzar procesos de Python
# para cada tarea (porque eso lo hace muy lento).

import json
import math
import os
import shutil
import string
import sys
import time

# "python" puede apuntar a la Microsoft Store, con esto Spark usa
# el mismo intérprete que está corriendo la aplicación.
os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from gutenberg import CARPETA_LIBROS, libros_descargados

BASE = os.path.dirname(os.path.abspath(__file__))
CARPETA_MODELO = os.path.join(BASE, "modelo")
CARPETA_PESOS = os.path.join(CARPETA_MODELO, "pesos")
ARCHIVO_SIMILITUDES = os.path.join(CARPETA_MODELO, "similitudes.json")

# Expresión con todos los caracteres de string.punctuation
REGEX_PUNTUACION = "[" + "".join("\\" + c for c in string.punctuation) + "]"
# Separar por cualquier espacio en blanco
REGEX_ESPACIOS = r"(?U)[\s\x1c-\x1f]+"


def cargar_stopwords():
    from nltk.corpus import stopwords
    try:
        return sorted(set(stopwords.words("english")))
    except LookupError:
        import nltk
        nltk.download("stopwords", quiet=True)
        return sorted(set(stopwords.words("english")))


def titulo(libro):
    # "1342_Pride and Prejudice" -> "Pride and Prejudice"
    return libro.split("_", 1)[1] if "_" in libro else libro


_spark = None


def revisar_java():
    # PySpark arranca por debajo el motor de Spark, que está hecho en Java.
    # Si no encontrara Java se queda esperando, mejor se avisa desde antes.
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        if not os.path.isdir(os.path.join(java_home, "bin")):
            raise RuntimeError(f"JAVA_HOME apunta a una carpeta que no existe: {java_home}")
    elif shutil.which("java") is None:
        raise RuntimeError("No se encontró Java. Spark necesita Java 17 o superior "
                           "(JAVA_HOME o java en el PATH).")


def obtener_spark():
    global _spark
    if _spark is None:
        revisar_java()
        _spark = (SparkSession.builder
                  .appName("ProyectoPySpark")
                  .master("local[*]")
                  .config("spark.driver.memory", "2g")
                  .config("spark.sql.shuffle.partitions", "8")
                  .config("spark.ui.showConsoleProgress", "false")
                  .getOrCreate())
        _spark.sparkContext.setLogLevel("ERROR")
    return _spark


def leer(ruta):
    # "utf-8-sig" quita el BOM que traen algunos txt de Gutenberg al inicio
    with open(ruta, encoding="utf-8-sig", errors="ignore") as f:
        return f.read()

# Paso 2: cálculo con Spark

def palabras_por_libro(df_libros, stopwords):
    #(libro, texto) -> (libro, palabra), una fila por cada palabra del libro.
    #minúsculas -> quitar string.punctuation -> separar en palabras -> quitar stopwords
    
    return (df_libros
            .withColumn("texto", F.regexp_replace(F.lower("texto"), REGEX_PUNTUACION, ""))
            .select("libro", F.explode(F.split("texto", REGEX_ESPACIOS)).alias("palabra"))
            .where((F.col("palabra") != "") & ~F.col("palabra").isin(stopwords)))


def calcular_modelo(carpeta_libros=CARPETA_LIBROS, carpeta_modelo=CARPETA_MODELO):
    #Calcula con PySpark los vectores de pesos y la matriz de similitudes y los
    #guarda en disco.
    inicio = time.time()
    archivos = libros_descargados(carpeta_libros)
    if len(archivos) < 2:
        raise ValueError("Se necesitan al menos 2 libros descargados para comparar.")

    spark = obtener_spark()
    N = len(archivos)

    # DataFrame (libro, texto) con un renglón por libro.
    # Los textos se mandan a Spark en una sola partición para no hacerlo más tardado.
    # Ya dentro de spark se reparten en varias particiones para trabajar en paralelo.
    datos = [(os.path.splitext(a)[0], leer(os.path.join(carpeta_libros, a))) for a in archivos]
    df_libros = (spark.createDataFrame(spark.sparkContext.parallelize(datos, 1),
                                       "libro: string, texto: string")
                 .repartition(8))

    palabras = palabras_por_libro(df_libros, cargar_stopwords())

    # Frecuencia de cada palabra en cada libro (map-reduce: llave = (libro, palabra))
    frecuencias = palabras.groupBy("libro", "palabra").count()

    # Tamaño de cada libro (total de palabras) para normalizar el TF
    tamanos = frecuencias.groupBy("libro").agg(F.sum("count").alias("total"))

    # DF: en cuántos libros aparece cada palabra
    df_palabras = frecuencias.groupBy("palabra").agg(F.count("*").alias("df"))

    #formula: W = TF * ln(N / df + 1)
    pesos = (frecuencias
             .join(tamanos, "libro")
             .join(df_palabras, "palabra")
             .select("libro", "palabra",
                     ((F.col("count") / F.col("total")) *
                      F.log(F.lit(N) / F.col("df") + 1)).alias("peso"))
             .cache())

    # vectores de pesos: un renglón por libro con sus palabras ordenadas por peso
    # sort_array ordena de menor a mayor, por eso se guarda -peso
    vectores = (pesos
                .groupBy("libro")
                .agg(F.sort_array(F.collect_list(F.struct((-F.col("peso")).alias("menos_peso"),
                                                          "palabra"))).alias("vector"))
                .collect())

    if os.path.isdir(carpeta_modelo):
        shutil.rmtree(carpeta_modelo)
    carpeta_pesos = os.path.join(carpeta_modelo, "pesos")
    os.makedirs(carpeta_pesos)
    vocabulario = set()
    for fila in vectores:
        vector = [[p["palabra"], round(-p["menos_peso"], 8)] for p in fila["vector"]]
        vocabulario.update(w for w, _ in vector)
        with open(os.path.join(carpeta_pesos, fila["libro"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(vector, f, ensure_ascii=False)

    # matriz de similitudes
    normas = pesos.groupBy("libro").agg(F.sqrt(F.sum(F.col("peso") ** 2)).alias("norma"))

    a = pesos.select(F.col("libro").alias("libro_a"), "palabra", F.col("peso").alias("peso_a"))
    b = pesos.select(F.col("libro").alias("libro_b"), "palabra", F.col("peso").alias("peso_b"))
    productos = (a.join(b, "palabra")
                 .where(F.col("libro_a") < F.col("libro_b"))
                 .groupBy("libro_a", "libro_b")
                 .agg(F.sum(F.col("peso_a") * F.col("peso_b")).alias("punto")))

    na = normas.select(F.col("libro").alias("libro_a"), F.col("norma").alias("norma_a"))
    nb = normas.select(F.col("libro").alias("libro_b"), F.col("norma").alias("norma_b"))
    cosenos = (productos
               .join(na, "libro_a")
               .join(nb, "libro_b")
               .select("libro_a", "libro_b",
                       (F.col("punto") / (F.col("norma_a") * F.col("norma_b"))).alias("similitud"))
               .collect())

    libros = sorted(fila["libro"] for fila in vectores)
    indice = {libro: i for i, libro in enumerate(libros)}
    matriz = [[1.0 if i == j else 0.0 for j in range(len(libros))] for i in range(len(libros))]
    for fila in cosenos:
        i, j = indice[fila["libro_a"]], indice[fila["libro_b"]]
        matriz[i][j] = matriz[j][i] = round(fila["similitud"], 6)

    with open(os.path.join(carpeta_modelo, "similitudes.json"), "w", encoding="utf-8") as f:
        json.dump({"libros": libros, "matriz": matriz}, f, ensure_ascii=False)

    pesos.unpersist()

    return {
        "libros": len(libros),
        "vocabulario": len(vocabulario),
        "segundos": round(time.time() - inicio, 1),
        "titulos": [titulo(l) for l in libros],
        "matriz": matriz,
    }


# Pasos 3 y 4: solo leen lo que dejó el paso 2 en disco

def libros_modelo():
    # Libros que tienen vector de pesos y fila en la matriz
    if not os.path.exists(ARCHIVO_SIMILITUDES):
        return []
    with open(ARCHIVO_SIMILITUDES, encoding="utf-8") as f:
        return json.load(f)["libros"]


def palabras_representativas(libro, k):
    #Las k palabras con mayor peso TF-IDF del libro: [(palabra, peso), ...]
    if libro not in libros_modelo():
        raise ValueError("Ese libro no está en el modelo; calcula primero la matriz.")
    with open(os.path.join(CARPETA_PESOS, libro + ".json"), encoding="utf-8") as f:
        vector = json.load(f)  # ya viene ordenado de mayor a menor
    return [(w, x) for w, x in vector[:max(1, int(k))]]


def recomendar(libro, n):
    #Los n libros más parecidos al indicado según la matriz: [(libro, similitud), ...]
    with open(ARCHIVO_SIMILITUDES, encoding="utf-8") as f:
        datos = json.load(f)
    libros, matriz = datos["libros"], datos["matriz"]
    if libro not in libros:
        raise ValueError("Ese libro no está en el modelo; calcula primero la matriz.")

    fila = matriz[libros.index(libro)]
    candidatos = [(otro, s) for otro, s in zip(libros, fila) if otro != libro]
    candidatos.sort(key=lambda p: p[1], reverse=True)
    return candidatos[:max(1, int(n))]


if __name__ == "__main__":
    resultado = calcular_modelo()
    print(f"{resultado['libros']} libros, {resultado['vocabulario']} palabras, "
          f"{resultado['segundos']} s")
    for fila in resultado["matriz"]:
        print(" ".join(f"{s:.2f}" for s in fila))
