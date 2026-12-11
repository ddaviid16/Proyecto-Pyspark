// Lógica de la página.
// Cada formulario se manda a una ruta de Flask (app.py) y luego se muestra la respuesta.

const URL_LIBRO_GUTENBERG = "https://www.gutenberg.org/ebooks/";
const LARGO_MAXIMO_TITULO = 26;

// Estado de la página: libros descargados y libros que ya están en el modelo.
// Flask lo manda la primera vez como JSON dentro del HTML
let estado = JSON.parse(document.getElementById("estado-inicial").textContent);

/* Funciones de apoyo */

// Puse textContent en lugar de innerHTML para que el texto no lo tome como HTML.
function crearElemento(etiqueta, texto = "", clase = "") {
    const elemento = document.createElement(etiqueta);
    elemento.textContent = texto;
    if (clase) {
        elemento.className = clase;
    }
    return elemento;
}

function acortar(texto, maximo) {
    if (texto.length <= maximo) {
        return texto;
    }
    return texto.slice(0, maximo - 1) + "…";
}

// "1342_Pride and Prejudice" trae el enlace a https://www.gutenberg.org/ebooks/1342
function crearEnlaceLibro(libro) {
    const idGutenberg = libro.id.split("_")[0];
    const enlace = crearElemento("a", libro.titulo);
    enlace.href = URL_LIBRO_GUTENBERG + idGutenberg;
    enlace.target = "_blank";
    return enlace;
}

function crearListaNumerada(elementos) {
    const lista = crearElemento("ol", "", "lista-libros");
    for (const elemento of elementos) {
        const renglon = document.createElement("li");
        renglon.append(...elemento);
        lista.append(renglon);
    }
    return lista;
}

function mostrarMensaje(caja, texto, clase) {
    caja.replaceChildren(crearElemento("p", texto, clase));
}

// Estado de la página

function actualizarListasDesplegables() {
    for (const lista of document.querySelectorAll(".lista-modelo")) {
        const seleccionado = lista.value;
        lista.replaceChildren();

        if (estado.modelo.length === 0) {
            lista.append(new Option("- primero calcula la matriz (paso 2) -", ""));
            continue;
        }
        for (const libro of estado.modelo) {
            lista.append(new Option(libro.titulo, libro.id));
        }
        // Si el libro que estaba elegido sigue en el modelo, se conserva
        if (estado.modelo.some((libro) => libro.id === seleccionado)) {
            lista.value = seleccionado;
        }
    }
}

function actualizarMigas() {
    document.getElementById("miga-descargados").textContent =
        `${estado.descargados.length} libros descargados`;
    document.getElementById("miga-modelo").textContent =
        `${estado.modelo.length} en el modelo`;
}

function mostrarLibrosDescargados() {
    const caja = document.getElementById("estado");

    if (estado.descargados.length === 0) {
        mostrarMensaje(caja, "Todavía no hay libros. Empieza por el paso 1.", "nota");
        return;
    }

    caja.replaceChildren();
    if (estado.desactualizado) {
        caja.append(crearElemento("p",
            "Hay libros que aún no están en la matriz: vuelve a ejecutar el paso 2.", "error"));
    }
    caja.append(crearListaNumerada(estado.descargados.map((libro) => [crearEnlaceLibro(libro)])));
}

function actualizarPagina(nuevoEstado) {
    estado = nuevoEstado;
    actualizarListasDesplegables();
    actualizarMigas();
    mostrarLibrosDescargados();
}

/* Comunicación con Flask */

// Manda los datos a una ruta de Flask y regresa la respuesta ya convertida del JSON.
async function enviar(ruta, datos) {
    const respuesta = await fetch(ruta, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(datos),
    });
    const contenido = await respuesta.json();
    if (!respuesta.ok) {
        throw new Error(contenido.error || "Error desconocido");
    }
    return contenido;
}

// Conecta un formulario con su ruta de Flask.
//"mostrar" recibe la respuesta del servidor y regresa el elemento con el resultado.
function conectarFormulario({ formulario, ruta, resultado, mensajeEspera, mostrar }) {
    const form = document.getElementById(formulario);
    const caja = document.getElementById(resultado);
    const boton = form.querySelector("button");

    form.addEventListener("submit", async (evento) => {
        evento.preventDefault();
        boton.disabled = true;
        mostrarMensaje(caja, mensajeEspera, "procesando");

        try {
            const datos = Object.fromEntries(new FormData(form));
            const respuesta = await enviar(ruta, datos);
            if (respuesta.estado) {
                actualizarPagina(respuesta.estado);
            }
            caja.replaceChildren(mostrar(respuesta));
        } catch (error) {
            mostrarMensaje(caja, error.message, "error");
        } finally {
            boton.disabled = false;
        }
    });
}

/* Resultado de cada botón */

// Botón del Paso 1
function mostrarDescarga({ resumen }) {
    const contenido = document.createDocumentFragment();
    contenido.append(crearElemento("p",
        `Descargados: ${resumen.descargados.length} · ` +
        `ya estaban en la carpeta: ${resumen.existentes.length}`, "ok"));

    if (resumen.sin_txt.length > 0) {
        contenido.append(crearElemento("p",
            "Sin versión txt (se saltaron): " + resumen.sin_txt.join(", "), "nota"));
    }
    for (const error of resumen.errores) {
        contenido.append(crearElemento("p", error, "error"));
    }
    return contenido;
}

// Botón del Paso 2
//Entre más se parezcan dos libros, se pone más intenso el color de la celda.
function pintarCeldaSimilitud(celda, similitud) {
    const intensidad = Math.min(1, similitud * 1.6);
    celda.style.background = `rgba(66, 126, 148, ${intensidad})`;
    celda.style.color = similitud > 0.35 ? "#fff" : "#222";
}

function crearEncabezadoMatriz(titulos) {
    const renglon = document.createElement("tr");
    renglon.append(document.createElement("th"));  // la esquina de la izquierad, va vacía
    for (const titulo of titulos) {
        const celda = crearElemento("th", acortar(titulo, LARGO_MAXIMO_TITULO));
        celda.title = titulo;
        renglon.append(celda);
    }
    const encabezado = document.createElement("thead");
    encabezado.append(renglon);
    return encabezado;
}

function crearRenglonMatriz(titulos, fila, i) {
    const renglon = document.createElement("tr");
    const nombre = crearElemento("th", acortar(titulos[i], LARGO_MAXIMO_TITULO));
    nombre.title = titulos[i];
    renglon.append(nombre);

    fila.forEach((similitud, j) => {
        if (i === j) {
            renglon.append(crearElemento("td", "1", "diagonal"));
            return;
        }
        const celda = crearElemento("td", similitud.toFixed(2));
        celda.title = `${titulos[i]} · ${titulos[j]}`;
        pintarCeldaSimilitud(celda, similitud);
        renglon.append(celda);
    });
    return renglon;
}

function crearTablaMatriz(titulos, matriz) {
    const cuerpo = document.createElement("tbody");
    matriz.forEach((fila, i) => cuerpo.append(crearRenglonMatriz(titulos, fila, i)));

    const tabla = crearElemento("table", "", "matriz");
    tabla.append(crearEncabezadoMatriz(titulos), cuerpo);

    const caja = crearElemento("div", "", "matriz-caja");
    caja.append(tabla);
    return caja;
}

function mostrarMatriz({ resultado }) {
    const vocabulario = resultado.vocabulario.toLocaleString("es-MX");
    const resumen = crearElemento("p",
        `Listo en ${resultado.segundos} s: ${resultado.libros} libros, ` +
        `vocabulario de ${vocabulario} palabras. ` +
        "Vectores y matriz guardados en la carpeta modelo/.", "ok");

    const contenido = document.createDocumentFragment();
    contenido.append(resumen, crearTablaMatriz(resultado.titulos, resultado.matriz));
    return contenido;
}

// Botón del Paso 3
function crearRenglonTabla(celdas, etiqueta) {
    const renglon = document.createElement("tr");
    for (const [texto, clase] of celdas) {
        renglon.append(crearElemento(etiqueta, texto, clase));
    }
    return renglon;
}

function mostrarPalabras({ palabras }) {
    const tabla = crearElemento("table", "", "bibrec");
    tabla.append(crearRenglonTabla([["#", "num"], ["Palabra"], ["Peso", "num"]], "th"));

    palabras.forEach(([palabra, peso], i) => {
        tabla.append(crearRenglonTabla(
            [[String(i + 1), "num"], [palabra], [peso.toFixed(5), "num"]], "td"));
    });
    return tabla;
}

// Botón del Paso 4
function mostrarRecomendaciones({ libros }) {
    const renglones = libros.map((libro) => [
        crearEnlaceLibro(libro),
        " ",
        crearElemento("span", `(similitud ${libro.similitud.toFixed(3)})`, "sim"),
    ]);
    return crearListaNumerada(renglones);
}

// Inicio

conectarFormulario({
    formulario: "f-descargar",
    ruta: "/api/descargar",
    resultado: "r-descargar",
    mensajeEspera: "Descargando de Project Gutenberg, por favor espera...",
    mostrar: mostrarDescarga,
});

conectarFormulario({
    formulario: "f-similitudes",
    ruta: "/api/similitudes",
    resultado: "r-similitudes",
    mensajeEspera: "Spark está calculando los pesos TF-IDF y las similitudes...",
    mostrar: mostrarMatriz,
});

conectarFormulario({
    formulario: "f-palabras",
    ruta: "/api/palabras",
    resultado: "r-palabras",
    mensajeEspera: "Leyendo el vector de pesos...",
    mostrar: mostrarPalabras,
});

conectarFormulario({
    formulario: "f-recomendar",
    ruta: "/api/recomendar",
    resultado: "r-recomendar",
    mensajeEspera: "Leyendo la matriz de similitudes...",
    mostrar: mostrarRecomendaciones,
});

actualizarPagina(estado);
