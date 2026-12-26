# -*- coding: utf-8 -*-
"""Ventana de LightSeeAI: textos y hashtags con el motor de CaptionAI.

La ventana usa la foto elegida en la lista y escribe el texto en la caja del
post. El motor (carpeta «captionai») hace el trabajo.
"""

import queue
import threading
from pathlib import Path

import tkinter as tk
from tkinter import messagebox, ttk

MOTORES = {"Auto": "auto", "Local AI": "local", "Demo": "demo", "API": "api"}
IDIOMAS = {"English": "en", "Spanish": "es", "Swedish": "sv"}
TONOS = {
    "Artistic": "artistic",
    "Professional": "professional",
    "Emotional": "emotional",
    "Documentary": "documentary",
    "Funny": "funny",
}


def etiqueta_de(mapa, valor, reserva):
    """La etiqueta que muestra el código guardado, o la de reserva."""
    for etiqueta, codigo in mapa.items():
        if codigo == valor:
            return etiqueta
    return reserva


def con_almohadilla(texto):
    """Pone el símbolo # a cada hashtag que no lo tenga."""
    partes = []
    for trozo in str(texto or "").split():
        limpio = trozo.strip().lstrip("#")
        if limpio:
            partes.append("#" + limpio)
    return " ".join(partes)


def entero(valor, reserva, minimo, maximo):
    """Un texto como número, dentro de los límites."""
    try:
        return max(minimo, min(maximo, int(valor)))
    except (TypeError, ValueError):
        return reserva


def abrir_ventana(app):
    """Abre (o trae al frente) la ventana de textos con IA."""
    from publicar_instagram import (
        ACENTO, ACENTO_TEXTO, BORDE, CIAN, ERROR, EXITO, FUENTE, MAX_TEXTO, TARJETA,
        TARJETA_ALT, TEXTO, TEXTO_SUAVE, motor_caption,
    )

    if app._ventana_caption is not None:
        try:
            if app._ventana_caption.winfo_exists():
                app._ventana_caption.deiconify()
                app._ventana_caption.lift()
                app._ventana_caption.focus_force()
                return
        except tk.TclError:
            pass

    motor = motor_caption()
    if motor is None:
        messagebox.showerror(
            "LightSeeAI",
            "The caption engine did not start. The folder «captionai» is "
            "missing or broken.",
            parent=app.raiz,
        )
        return

    ajustes = motor["cargar"]()
    ajustes.style_samples = app._texto_voz()
    servicio = motor["servicio"].CaptionService(ajustes, motor["HistoryStore"]())

    ventana, marco = app._ventana_secundaria("LightSeeAI captions")
    app._ventana_caption = ventana

    def rotulo(padre, texto):
        return tk.Label(padre, text=texto, bg=TARJETA, fg=TEXTO_SUAVE,
                        font=(FUENTE, 9))

    etiqueta_foto = tk.Label(
        marco, text="", bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 9),
        anchor="w", justify="left", wraplength=560,
    )
    etiqueta_foto.grid(row=2, column=0, sticky="ew")

    controles = tk.Frame(marco, bg=TARJETA)
    controles.grid(row=3, column=0, sticky="ew", pady=(12, 0))

    var_motor = tk.StringVar(
        value=etiqueta_de(MOTORES, ajustes.engine, "Auto")
    )
    var_idioma = tk.StringVar(
        value=etiqueta_de(IDIOMAS, ajustes.language, "English")
    )
    var_tono = tk.StringVar(value=etiqueta_de(TONOS, ajustes.tone, "Artistic"))
    var_cantidad = tk.StringVar(value=str(ajustes.caption_count))
    var_etiquetas = tk.StringVar(value=str(ajustes.hashtag_count))

    for columna, texto, variable, valores, ancho in (
        (0, "Engine", var_motor, list(MOTORES), 12),
        (2, "Text in", var_idioma, list(IDIOMAS), 10),
        (4, "Tone", var_tono, list(TONOS), 12),
    ):
        rotulo(controles, texto).grid(
            row=0, column=columna, sticky="w", pady=(0, 8)
        )
        ttk.Combobox(
            controles, textvariable=variable, state="readonly",
            values=valores, width=ancho,
        ).grid(row=0, column=columna + 1, padx=(6, 18), pady=(0, 8), sticky="w")

    rotulo(controles, "Captions").grid(row=1, column=0, sticky="w")
    ttk.Spinbox(
        controles, from_=1, to=5, width=4, textvariable=var_cantidad,
        style="Pausa.TSpinbox",
    ).grid(row=1, column=1, padx=(6, 18), sticky="w")
    rotulo(controles, "Hashtags").grid(row=1, column=2, sticky="w")
    ttk.Spinbox(
        controles, from_=5, to=30, width=4, textvariable=var_etiquetas,
        style="Pausa.TSpinbox",
    ).grid(row=1, column=3, padx=(6, 18), sticky="w")

    fila_botones = tk.Frame(marco, bg=TARJETA)
    fila_botones.grid(row=4, column=0, sticky="ew", pady=(10, 0))

    caja = tk.Frame(marco, bg=TARJETA)
    caja.grid(row=5, column=0, sticky="ew", pady=(10, 0))
    lista = tk.Listbox(
        caja, height=5, width=58, activestyle="none", bg=TARJETA_ALT,
        fg=TEXTO, selectbackground=ACENTO, selectforeground=ACENTO_TEXTO,
        highlightthickness=1, highlightbackground=BORDE, bd=0,
        font=(FUENTE, 10), exportselection=False,
    )
    lista.pack(side="left", fill="both", expand=True)
    barra = ttk.Scrollbar(caja, orient="vertical", command=lista.yview)
    barra.pack(side="right", fill="y")
    lista.configure(yscrollcommand=barra.set)

    etiqueta_nota = tk.Label(
        marco,
        text="Press «Write captions». The photo is the one you choose in the list.",
        bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8), anchor="w",
        justify="left", wraplength=560,
    )
    etiqueta_nota.grid(row=6, column=0, sticky="ew", pady=(8, 0))

    rotulo(marco, "Hashtags").grid(row=7, column=0, sticky="w", pady=(8, 0))
    caja_tags = tk.Text(
        marco, height=3, width=58, wrap="word", bg=TARJETA_ALT, fg=TEXTO,
        insertbackground=TEXTO, relief="flat", bd=0, font=(FUENTE, 9),
        padx=8, pady=6, highlightthickness=1, highlightbackground=BORDE,
        highlightcolor=ACENTO,
    )
    caja_tags.grid(row=8, column=0, sticky="ew")
    app._menu_de_texto(caja_tags)

    fila_local = tk.Frame(marco, bg=TARJETA)
    fila_local.grid(row=9, column=0, sticky="ew", pady=(10, 0))
    etiqueta_local = tk.Label(
        fila_local, text="", bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8),
        anchor="w", justify="left", wraplength=380,
    )
    etiqueta_local.pack(side="left")
    boton_local = ttk.Button(fila_local, text="Download local AI")
    boton_local.pack(side="right")

    tarjeta_api = tk.Frame(marco, bg=TARJETA_ALT, padx=12, pady=10)
    tarjeta_api.grid(row=10, column=0, sticky="ew", pady=(10, 0))
    rotulo(tarjeta_api, "API key").grid(row=0, column=0, sticky="w")
    entrada_clave = ttk.Entry(tarjeta_api, width=30, show="\u2022")
    entrada_clave.grid(row=0, column=1, sticky="w", padx=(8, 16))
    if ajustes.resolved_key():
        entrada_clave.insert(0, ajustes.resolved_key())
    rotulo(tarjeta_api, "Address").grid(row=1, column=0, sticky="w", pady=(6, 0))
    entrada_base = ttk.Entry(tarjeta_api, width=30)
    entrada_base.grid(row=1, column=1, sticky="w", padx=(8, 16), pady=(6, 0))
    entrada_base.insert(0, ajustes.api_base_url)
    rotulo(tarjeta_api, "Model").grid(row=2, column=0, sticky="w", pady=(6, 0))
    entrada_modelo = ttk.Entry(tarjeta_api, width=30)
    entrada_modelo.grid(row=2, column=1, sticky="w", padx=(8, 16), pady=(6, 0))
    entrada_modelo.insert(0, ajustes.api_model)
    etiqueta_api = tk.Label(
        tarjeta_api,
        text="Any OpenAI-compatible address. The key stays on this PC.",
        bg=TARJETA_ALT, fg=TEXTO_SUAVE, font=(FUENTE, 8), anchor="w",
        justify="left", wraplength=380,
    )
    etiqueta_api.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))

    fila_cerrar = tk.Frame(marco, bg=TARJETA)
    fila_cerrar.grid(row=11, column=0, sticky="ew", pady=(12, 0))
    ttk.Button(fila_cerrar, text="Close", command=ventana.destroy).pack(side="right")

    cola = queue.Queue()
    cola_local = queue.Queue()
    cola_api = queue.Queue()

    def ajustes_texto():
        """Lee los controles de la ventana a los ajustes del motor."""
        ajustes.engine = MOTORES.get(var_motor.get(), "auto")
        ajustes.language = IDIOMAS.get(var_idioma.get(), "en")
        ajustes.tone = TONOS.get(var_tono.get(), "artistic")
        ajustes.caption_count = entero(var_cantidad.get(), 1, 1, 5)
        ajustes.hashtag_count = entero(var_etiquetas.get(), 12, 5, 30)
        ajustes.api_key = entrada_clave.get().strip()
        ajustes.api_base_url = entrada_base.get().strip() or motor["base"]
        ajustes.api_model = entrada_modelo.get().strip() or motor["modelo"]
        return ajustes

    def actualizar_foto():
        ruta = app.foto_caption()
        etiqueta_foto.configure(
            text=(f"Photo: {Path(ruta).name}" if ruta
                  else "No photo in the list. Add one first.")
        )

    def revisar_texto():
        try:
            tipo, dato = cola.get_nowait()
        except queue.Empty:
            if ventana.winfo_exists():
                ventana.after(150, revisar_texto)
            return
        if not ventana.winfo_exists():
            return
        ventana.configure(cursor="")
        boton_escribir.configure(state="normal")
        if tipo == "error":
            etiqueta_nota.configure(text=f"Could not write the captions: {dato}")
            app.escribir(f"LightSeeAI: could not write the captions: {dato}")
            return
        lista.delete(0, "end")
        for texto in dato.captions:
            lista.insert("end", texto)
        if dato.captions:
            lista.selection_set(0)
            boton_usar.configure(state="normal")
        caja_tags.delete("1.0", "end")
        caja_tags.insert("1.0", con_almohadilla(" ".join(dato.hashtags)))
        partes = [f"Engine: {dato.engine}"]
        if dato.note:
            partes.append(dato.note)
        if dato.warning:
            partes.append(dato.warning)
        etiqueta_nota.configure(text="  ·  ".join(partes))
        app.escribir(
            f"LightSeeAI: {len(dato.captions)} caption(s) and "
            f"{len(dato.hashtags)} hashtags for {Path(dato.info.path).name}."
        )

    def escribir():
        ruta = app.foto_caption()
        if not ruta:
            messagebox.showinfo("LightSeeAI", "Add a photo first.", parent=ventana)
            return
        actualizar_foto()
        texto_ajustes = ajustes_texto()
        motor["guardar"](texto_ajustes)
        if hasattr(app, "_poner_controles_ia"):
            app._poner_controles_ia(texto_ajustes)
        if hasattr(app, "_texto_voz"):
            texto_ajustes.style_samples = app._texto_voz()
        servicio.update_settings(texto_ajustes)
        boton_escribir.configure(state="disabled")
        etiqueta_nota.configure(
            text="Writing. The local AI takes a few seconds for each photo."
        )
        ventana.configure(cursor="watch")

        def trabajo():
            try:
                cola.put(("texto", servicio.generate(ruta, save=True)))
            except Exception as error:  # noqa: BLE001 - se muestra en el aviso
                cola.put(("error", error))

        threading.Thread(target=trabajo, daemon=True).start()
        revisar_texto()

    def usar(con_hashtags):
        seleccion = lista.curselection()
        if not seleccion:
            messagebox.showinfo(
                "LightSeeAI", "Choose a caption in the list first.", parent=ventana
            )
            return
        texto = lista.get(seleccion[0]).strip()
        etiquetas = con_almohadilla(caja_tags.get("1.0", "end"))
        if con_hashtags and etiquetas:
            texto = f"{texto}\n\n{etiquetas}"
        app._poner_texto(texto[:MAX_TEXTO])
        app.escribir("LightSeeAI: the text is in the post text box.")
        app.estado("The text is in the post text box.", CIAN)

    def revisar_estado():
        situacion = motor["local_ai"].status()
        if not situacion.server:
            etiqueta_local.configure(
                text="Local AI: the server is not in this copy. Use Demo or API."
            )
            boton_local.configure(state="disabled")
        elif situacion.ready:
            etiqueta_local.configure(
                text=f"Local AI: ready ({motor['modelo_local']}) on this PC."
            )
            boton_local.configure(state="disabled")
        else:
            etiqueta_local.configure(
                text="Local AI: the model is not installed. It works with no "
                "key and no network after the download."
            )
            boton_local.configure(state="normal")

    def revisar_local():
        try:
            dato = cola_local.get_nowait()
        except queue.Empty:
            if ventana.winfo_exists():
                ventana.after(150, revisar_local)
            return
        if not ventana.winfo_exists():
            return
        if dato[0] == "progreso":
            _, nombre, hecho, total = dato
            porciento = 0 if not total else int(hecho * 100 / total)
            etiqueta_local.configure(text=f"Downloading {nombre}: {porciento}%")
            ventana.after(100, revisar_local)
            return
        if dato[0] == "fin":
            app.escribir("LightSeeAI: the local AI is ready.")
            revisar_estado()
            return
        etiqueta_local.configure(
            text=f"Could not download the local AI: {dato[1]}"
        )
        boton_local.configure(state="normal")

    def descargar_local():
        boton_local.configure(state="disabled")
        etiqueta_local.configure(
            text="Downloading the local AI. Keep the app open."
        )
        idioma = ajustes.language

        def progreso(nombre, hecho, total):
            cola_local.put(("progreso", nombre, hecho, total))

        def trabajo():
            try:
                motor["local_ai"].download(progreso, None, idioma)
                cola_local.put(("fin", ""))
            except Exception as error:  # noqa: BLE001 - se muestra en el aviso
                cola_local.put(("fallo", error))

        threading.Thread(target=trabajo, daemon=True).start()
        revisar_local()

    def revisar_api():
        try:
            bien, texto = cola_api.get_nowait()
        except queue.Empty:
            if ventana.winfo_exists():
                ventana.after(150, revisar_api)
            return
        if not ventana.winfo_exists():
            return
        etiqueta_api.configure(text=texto, fg=EXITO if bien else ERROR)

    def probar_api():
        texto_ajustes = ajustes_texto()
        etiqueta_api.configure(text="Testing the API…", fg=TEXTO_SUAVE)

        def trabajo():
            bien, texto = motor["check_api"](
                texto_ajustes.api_base_url,
                texto_ajustes.resolved_key(),
                texto_ajustes.api_model,
                texto_ajustes.language,
            )
            cola_api.put((bien, texto))

        threading.Thread(target=trabajo, daemon=True).start()
        revisar_api()

    boton_escribir = ttk.Button(
        fila_botones, text="Write captions", command=escribir,
        style="Acento.TButton",
    )
    boton_escribir.pack(side="left")
    boton_usar = ttk.Button(
        fila_botones, text="Use caption + hashtags",
        command=lambda: usar(True), state="disabled",
    )
    boton_usar.pack(side="left", padx=(10, 0))
    ttk.Button(
        fila_botones, text="Use caption only", command=lambda: usar(False),
    ).pack(side="left", padx=(10, 0))
    boton_local.configure(command=descargar_local)
    ttk.Button(
        tarjeta_api, text="Test the API", command=probar_api,
    ).grid(row=0, column=2, sticky="e")

    actualizar_foto()
    revisar_estado()
