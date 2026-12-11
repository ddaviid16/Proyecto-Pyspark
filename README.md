# Proyecto PySpark: recomendador de libros de Project Gutenberg

Proyecto de la materia de Sistemas Distribuidos: una aplicación web que descarga libros
de los más descargados de [Project Gutenberg](https://www.gutenberg.org/), usa
**PySpark** para describir cada libro con sus palabras más representativas y recomienda
libros parecidos al que le guste al usuario.

## Tecnologías

- Python 3
- PySpark (necesita Java 17 o superior)
- Flask
- requests y BeautifulSoup
- nltk

## La aplicación

La página tiene cuatro botones; cada uno llama a una función de Python:

1. **Descargar libros**: una caja para indicar cuántos libros (*n*) y un botón que
   descarga en txt los primeros *n* del top 100 a 'libros/'.
2. **Calcular matriz**: con PySpark calcula los vectores de pesos TF-IDF y la matriz de
   similitud coseno y los guarda en la carpeta 'modelo/'. La matriz se muestra como un mapa de calor.
3. **Describir**: lista desplegable de libros, caja con cuántas palabras (*k*) y botón que
   muestra las *k* palabras más representativas leyendo de disco el vector de pesos.
4. **Recomendar**: lista desplegable con el libro que le gusta al usuario, caja con cuántos
   libros (*n*) y botón que muestra los *n* más parecidos leyendo de disco la matriz.

## Detalles de cada paso

### Paso 1: descarga de libros

"gutenberg.descargar_libros(n)" lee con BeautifulSoup la lista *Top 100 EBooks yesterday*
y descarga en txt los primeros *n* libros a la carpeta 'libros/'. Si un libro no tiene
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

### Paso 3: palabras representativas

'modelo.palabras_representativas(libro, k)' lee de disco el vector de pesos del libro y
regresa sus *k* palabras con mayor peso. No necesita Spark: solo lee lo que guardó el paso 2.

### Paso 4: recomendación

'modelo.recomendar(libro, n)' lee de disco la matriz de similitudes y regresa los *n*
libros más parecidos al indicado (el renglón del libro ordenado de mayor a menor, sin
contarse a sí mismo).

### Servidor web

'app.py' expone una ruta por cada botón; cada ruta llama a la función de Python del paso
que corresponde y responde en JSON. La página está en 'templates/index.html' y sus
estilos y el script de JavaScript en 'static/estilos.css' y 'static/principal.js'.

| Ruta | Datos que recibe | Función que llama |
|---|---|---|
| `POST /api/descargar` | `{"n": 10}` | `gutenberg.descargar_libros(n)` |
| `POST /api/similitudes` | — | `modelo.calcular_modelo()` |
| `POST /api/palabras` | `{"libro": "...", "k": 10}` | `modelo.palabras_representativas(libro, k)` |
| `POST /api/recomendar` | `{"libro": "...", "n": 5}` | `modelo.recomendar(libro, n)` |
| `GET /api/estado` | — | libros descargados y libros en el modelo |

## Cómo correrlo

Requisitos: Python 3 y Java 17 o superior (para Spark).

powershell
1. pip install -r requirements.txt
2. python -c "import nltk; nltk.download('stopwords')"
3. python gutenberg.py
4. python modelo.py

Abrir <http://localhost:8000> y seguir los botones en orden: descargar, calcular la
matriz, y después describir o recomendar.