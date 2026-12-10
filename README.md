# Proyecto PySpark: recomendador de libros de Project Gutenberg

## Integrantes

- Fuentes Rodríguez David
- Lopez Alvarez Christofer Jovani
- Pineda Armenta Kassandra Guadalupe
- Soto Pérez María Lorena
- Valadez Moyte Edgar Ivan

Proyecto de la materia de Sistemas Distribuidos. El objetivo es una aplicación web que:

- descargue libros en formato txt de la lista de los más descargados de
  [Project Gutenberg](https://www.gutenberg.org/),
- use **PySpark** para describir cada libro con sus palabras más representativas,
- y recomiende libros parecidos al que le guste al usuario.

## Tecnologías

- Python 3
- PySpark
- Flask
- requests y BeautifulSoup
- nltk

## Avance

- [x] **Paso 1: descarga de libros** ("gutenberg.py")
- [ ] Paso 2: matriz de similitudes con PySpark
- [ ] Paso 3: palabras representativas de un libro
- [ ] Paso 4: recomendación de libros
- [ ] Aplicación web

### Paso 1: descarga de libros

"gutenberg.descargar_libros(n)" lee con BeautifulSoup la lista *Top 100 EBooks yesterday*
y descarga en txt los primeros *n* libros a la carpeta 'libros/'. Si un libro no tiene
versión txt, se salta y se toma el siguiente.

Los archivos se guardan como "libros/<id>_<titulo>.txt".

Para probarlo desde la terminal (descarga 3 libros):

powershell
pip install -r requirements.txt
python gutenberg.py