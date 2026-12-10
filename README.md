# Proyecto PySpark: recomendador de libros de Project Gutenberg

Proyecto de la materia de Sistemas Distribuidos. El objetivo es una aplicación web que:

- descargue libros en formato txt de la lista de los más descargados de
  [Project Gutenberg](https://www.gutenberg.org/),
- use **PySpark** para describir cada libro con sus palabras más representativas,
- y recomiende libros parecidos al que le guste al usuario.

## Tecnologías

- Python 3
- PySpark (necesita Java 17 o superior)
- Flask
- requests y BeautifulSoup
- nltk

## Avance

- [x] **Paso 1: descarga de libros** (`gutenberg.py`)
- [x] **Paso 2: matriz de similitudes con PySpark** (`modelo.py`)
- [ ] Paso 3: palabras representativas de un libro
- [ ] Paso 4: recomendación de libros
- [ ] Aplicación web

### Paso 1: descarga de libros

"gutenberg.descargar_libros(n)" lee con BeautifulSoup la lista *Top 100 EBooks yesterday*
y descarga en txt los primeros *n* libros a la carpeta `libros/`. Si un libro no tiene
versión txt, se salta y se toma el siguiente.

Los archivos se guardan como "libros/<id>_<titulo>.txt".

### Paso 2: vectores de pesos y matriz de similitudes

"modelo.calcular_modelo()" usa PySpark (DataFrames) para calcular el vector de pesos
TF-IDF de cada libro y la matriz de similitud coseno entre todos los libros.

**Preprocesado:** minúsculas -> quitar los caracteres de `string.punctuation` -> separar
en palabras -> quitar las stopwords en inglés de "nltk".

> **Nota sobre los resultados.** Hay algunas pqalabras que pueden parecer como "sucias":
>
> - **Comillas tipográficas pegadas a la palabra** (`“i`, `tellson’s`, `don’t`).
>   `string.punctuation` solo contiene signos ASCII, pero muchos libros de Gutenberg usan
>   comillas curvas diferentes (`“ ” ‘ ’`) y rayas (`—`), que no están en ese conjunto,
>   entonces no lo eliminamos. Así `“i` ya no es igual a la stopword `i` y no se filtra.
>
> Podríamos normalizar estas comillas para tener palabras más limpias, pero en ese sentido
> se pierde el formato que ya viene de Gutenberg.

**Fórmulas:**

- TF<sub>ij</sub> = frecuencia de la palabra *i* en el libro *j* / palabras del libro *j*
- DF<sub>i</sub> = libros donde aparece *i* / N
- W<sub>ij</sub> = TF<sub>ij</sub> · ln(1 / DF<sub>i</sub> + 1)
- S<sub>ij</sub> = (V<sub>i</sub> · V<sub>j</sub>) / (‖V<sub>i</sub>‖ ‖V<sub>j</sub>‖)

## Cómo probarlo

powershell
1. pip install -r requirements.txt
2. python -c "import nltk; nltk.download('stopwords')"
3. python gutenberg.py
4. python modelo.py

'gutenberg.py' descarga 3 libros y 'modelo.py' calcula e imprime la matriz de similitudes.
