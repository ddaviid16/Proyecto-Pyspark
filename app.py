
# aplicación web del proyecto.
# cada botón de la página llama a una ruta, y cada ruta llama a una función de Python:
#   1. Descargar libros       --> gutenberg.descargar_libros(n)
#   2. Matriz de similitudes  --> modelo.calcular_modelo()
#   3. Palabras del libro     --> modelo.palabras_representativas()
#   4. Recomendar libros      --> modelo.recomendar()


import os
import threading

from flask import Flask, jsonify, render_template, request

import gutenberg
import modelo

app = Flask(__name__)

# evita que dos descargas o dos cálculos corran al mismo tiempo en las mismas carpetas
candado = threading.Lock()


def estado():
    descargados = [os.path.splitext(a)[0] for a in gutenberg.libros_descargados()]
    en_modelo = modelo.libros_modelo()
    return {
        "descargados": [{"id": l, "titulo": modelo.titulo(l)} for l in descargados],
        "modelo": [{"id": l, "titulo": modelo.titulo(l)} for l in en_modelo],
        # True si hay libros descargados que todavía no entran en la matriz
        "desactualizado": set(descargados) != set(en_modelo),
    }


def entero(valor, minimo, maximo):
    n = int(valor)
    if not minimo <= n <= maximo:
        raise ValueError(f"El número debe estar entre {minimo} y {maximo}.")
    return n


@app.route("/")
def inicio():
    return render_template("index.html", estado=estado())


@app.get("/api/estado")
def api_estado():
    return jsonify(estado())


@app.post("/api/descargar")
def api_descargar():
    try:
        n = entero(request.json.get("n"), 1, 100)
        with candado:
            resumen = gutenberg.descargar_libros(n)
    except Exception as e:
        return jsonify(error=str(e)), 400
    return jsonify(resumen=resumen, estado=estado())


@app.post("/api/similitudes")
def api_similitudes():
    try:
        with candado:
            resultado = modelo.calcular_modelo()
    except Exception as e:
        return jsonify(error=str(e)), 400
    return jsonify(resultado=resultado, estado=estado())


@app.post("/api/palabras")
def api_palabras():
    try:
        datos = request.json
        k = entero(datos.get("k"), 1, 500)
        palabras = modelo.palabras_representativas(datos.get("libro"), k)
    except Exception as e:
        return jsonify(error=str(e)), 400
    return jsonify(palabras=palabras)


@app.post("/api/recomendar")
def api_recomendar():
    try:
        datos = request.json
        n = entero(datos.get("n"), 1, 99)
        libros = modelo.recomendar(datos.get("libro"), n)
    except Exception as e:
        return jsonify(error=str(e)), 400
    return jsonify(libros=[{"id": l, "titulo": modelo.titulo(l), "similitud": s} for l, s in libros])


if __name__ == "__main__":
    app.run(port=8000, debug=False)
