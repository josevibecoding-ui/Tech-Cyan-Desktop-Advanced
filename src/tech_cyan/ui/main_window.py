"""Ventana principal CustomTkinter para Tech Cyan Desktop Advanced."""

import customtkinter as ctk
from pathlib import Path
from typing import Optional
import threading
import queue

# Añadir vendor al path para importar el adapter
import sys
VENDOR_PATH = Path(__file__).parent.parent.parent.parent / "vendor" / "document_engine" / "src"
if str(VENDOR_PATH) not in sys.path:
    sys.path.insert(0, str(VENDOR_PATH))

from documental.document_engine_adapter import DocumentEngineAdapter
from documental.models import OperationResult


class MainWindow(ctk.CTk):
    """Ventana principal de la aplicación Tech Cyan."""

    def __init__(self):
        super().__init__()
        self.title("Tech Cyan Desktop Advanced")
        self.geometry("1000x700")
        self.minsize(800, 600)

        # Adapter del motor documental
        self.adapter: Optional[DocumentEngineAdapter] = None
        self._init_adapter()

        # Cola para comunicación thread-safe
        self._job_queue: queue.Queue = queue.Queue()
        self._job_results: dict = {}

        # Configurar UI
        self._setup_ui()
        self._load_initial_data()

        # Procesar cola de jobs periódicamente
        self.after(100, self._process_job_queue)

    def _init_adapter(self):
        """Inicializar DocumentEngineAdapter."""
        try:
            self.adapter = DocumentEngineAdapter()
        except Exception as e:
            self._show_error(f"Error inicializando adapter: {e}")

    def _setup_ui(self):
        """Configurar interfaz de usuario."""
        # Grid principal
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Barra lateral izquierda - Navegación
        self.sidebar = ctk.CTkFrame(self, width=200, corner_radius=0)
        self.sidebar.grid(row=0, column=0, rowspan=3, sticky="nsew")
        self.sidebar.grid_rowconfigure(4, weight=1)

        # Logo/Título
        self.logo_label = ctk.CTkLabel(
            self.sidebar, text="Tech Cyan", font=ctk.CTkFont(size=20, weight="bold")
        )
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10))

        # Botones de navegación
        self.btn_documents = ctk.CTkButton(
            self.sidebar, text="Documentos", command=self._show_documents
        )
        self.btn_documents.grid(row=1, column=0, padx=20, pady=10, sticky="ew")

        self.btn_search = ctk.CTkButton(
            self.sidebar, text="Buscar", command=self._show_search
        )
        self.btn_search.grid(row=2, column=0, padx=20, pady=10, sticky="ew")

        self.btn_jobs = ctk.CTkButton(
            self.sidebar, text="Jobs", command=self._show_jobs
        )
        self.btn_jobs.grid(row=3, column=0, padx=20, pady=10, sticky="ew")

        self.btn_ask = ctk.CTkButton(
            self.sidebar, text="Preguntar", command=self._show_ask
        )
        self.btn_ask.grid(row=4, column=0, padx=20, pady=10, sticky="ew")

        self.btn_maintenance = ctk.CTkButton(
            self.sidebar, text="Mantenimiento", command=self._show_maintenance
        )
        self.btn_maintenance.grid(row=5, column=0, padx=20, pady=10, sticky="ew")

        # Área de contenido principal
        self.content_frame = ctk.CTkFrame(self, corner_radius=0)
        self.content_frame.grid(row=0, column=1, rowspan=3, sticky="nsew", padx=20, pady=20)
        self.content_frame.grid_columnconfigure(0, weight=1)
        self.content_frame.grid_rowconfigure(1, weight=1)

        # Barra de herramientas superior
        self.toolbar = ctk.CTkFrame(self.content_frame, height=50)
        self.toolbar.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 5))
        self.toolbar.grid_columnconfigure(1, weight=1)

        self.btn_refresh = ctk.CTkButton(
            self.toolbar, text="Actualizar", width=100, command=self._refresh_documents
        )
        self.btn_refresh.grid(row=0, column=0, padx=5, pady=5)

        self.search_entry = ctk.CTkEntry(
            self.toolbar, placeholder_text="Buscar documentos..."
        )
        self.search_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        self.search_entry.bind("<Return>", lambda e: self._on_search())

        self.btn_search_action = ctk.CTkButton(
            self.toolbar, text="Buscar", width=80, command=self._on_search
        )
        self.btn_search_action.grid(row=0, column=2, padx=5, pady=5)

        # Vista de Preguntar (inicialmente oculta)
        self.ask_frame = ctk.CTkFrame(self.content_frame)
        self.ask_frame.grid_columnconfigure(0, weight=1)
        self.ask_frame.grid_rowconfigure(2, weight=1)

        self.ask_label = ctk.CTkLabel(
            self.ask_frame, text="Haz una pregunta sobre tus documentos",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.ask_label.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")

        self.ask_entry = ctk.CTkTextbox(self.ask_frame, height=80)
        self.ask_entry.grid(row=1, column=0, padx=20, pady=5, sticky="ew")

        self.btn_ask_submit = ctk.CTkButton(
            self.ask_frame, text="Preguntar", width=120, command=self._on_ask
        )
        self.btn_ask_submit.grid(row=1, column=1, padx=20, pady=5, sticky="e")

        self.ask_result = ctk.CTkTextbox(self.ask_frame, wrap="word")
        self.ask_result.grid(row=2, column=0, columnspan=2, padx=20, pady=(5, 20), sticky="nsew")
        self.ask_result.configure(state="disabled")

        # Vista de Mantenimiento (inicialmente oculta)
        self.maintenance_frame = ctk.CTkFrame(self.content_frame)
        self.maintenance_frame.grid_columnconfigure(0, weight=1)

        self.maintenance_label = ctk.CTkLabel(
            self.maintenance_frame, text="Operaciones de Mantenimiento",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.maintenance_label.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")

        # Botones de mantenimiento
        self.btn_validate = ctk.CTkButton(
            self.maintenance_frame, text="Validar Motor", width=180,
            command=lambda: self._run_maintenance("validate_engine")
        )
        self.btn_validate.grid(row=1, column=0, padx=20, pady=10, sticky="ew")

        self.btn_reindex = ctk.CTkButton(
            self.maintenance_frame, text="Reindexar Colección", width=180,
            command=lambda: self._run_maintenance("reindex_collection")
        )
        self.btn_reindex.grid(row=2, column=0, padx=20, pady=10, sticky="ew")

        self.btn_clean = ctk.CTkButton(
            self.maintenance_frame, text="Limpiar Datos Derivados", width=180,
            command=lambda: self._run_maintenance("clean_derived_data"),
            fg_color="#C0392B", hover_color="#A93226",
            state="disabled"  # No implementado (auditoría 26/11/2026, Must Fix #2)
        )
        self.btn_clean.grid(row=3, column=0, padx=20, pady=10, sticky="ew")

        # Área de resultado
        self.maintenance_result = ctk.CTkTextbox(self.maintenance_frame, wrap="word", height=200)
        self.maintenance_result.grid(row=4, column=0, padx=20, pady=(5, 20), sticky="nsew")
        self.maintenance_result.configure(state="disabled")
        self.maintenance_frame.grid_rowconfigure(4, weight=1)

        # Área de lista de documentos (scrollable)
        self.doc_list_frame = ctk.CTkScrollableFrame(self.content_frame)
        self.doc_list_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=(5, 10))
        self.doc_list_frame.grid_columnconfigure(0, weight=1)

        # Barra de estado inferior
        self.status_bar = ctk.CTkFrame(self, height=30, corner_radius=0)
        self.status_bar.grid(row=2, column=1, sticky="ew", padx=20, pady=(0, 20))
        self.status_bar.grid_columnconfigure(0, weight=1)

        self.status_label = ctk.CTkLabel(
            self.status_bar, text="Listo", anchor="w"
        )
        self.status_label.grid(row=0, column=0, padx=10, sticky="w")

        self.progress_bar = ctk.CTkProgressBar(self.status_bar, width=200)
        self.progress_bar.grid(row=0, column=1, padx=10, sticky="e")
        self.progress_bar.set(0)

        # Vista actual
        self.current_view = "documents"

    def _load_initial_data(self):
        """Cargar datos iniciales."""
        self._refresh_documents()

    def _refresh_documents(self):
        """Actualizar lista de documentos usando adapter."""
        if not self.adapter:
            return

        # Verificar que la colección esté configurada antes de escanear
        collection_root = self.adapter._get_tcda_collection_root()
        if not collection_root and not self.adapter.repo.get_meta("collection_root"):
            self._job_queue.put(("error", "Configure la colección en Ajustes"))
            return

        def load_docs():
            try:
                result = self.adapter.scan_collection()
                self._job_queue.put(("documents_loaded", result))
            except Exception as e:
                self._job_queue.put(("error", str(e)))

        threading.Thread(target=load_docs, daemon=True).start()
        self.status_label.configure(text="Cargando documentos...")
        self.progress_bar.set(0.3)

    def _on_search(self):
        """Ejecutar búsqueda."""
        query = self.search_entry.get().strip()
        if not query or not self.adapter:
            return

        def do_search():
            try:
                result = self.adapter.search_documents(query, limit=20)
                self._job_queue.put(("search_results", result))
            except Exception as e:
                self._job_queue.put(("error", str(e)))

        threading.Thread(target=do_search, daemon=True).start()
        self.status_label.configure(text=f"Buscando: {query}...")
        self.progress_bar.set(0.3)

    def _on_ask(self):
        """Enviar pregunta al motor documental."""
        question = self.ask_entry.get("1.0", "end").strip()
        if not question or not self.adapter:
            return

        def do_ask():
            try:
                result = self.adapter.ask_document_question(question)
                self._job_queue.put(("ask_result", result))
            except Exception as e:
                self._job_queue.put(("error", str(e)))

        threading.Thread(target=do_ask, daemon=True).start()
        self.status_label.configure(text="Procesando pregunta...")
        self.progress_bar.set(0.3)
        self.btn_ask_submit.configure(state="disabled")

    def _run_maintenance(self, operation: str):
        """Ejecutar operación de mantenimiento en hilo separado."""
        if not self.adapter:
            return

        op_map = {
            "validate_engine": self.adapter.validate_engine,
            "reindex_collection": self.adapter.reindex_collection,
            "clean_derived_data": self.adapter.clean_derived_data,
        }
        op_func = op_map.get(operation)
        if not op_func:
            return

        def do_maintenance():
            try:
                result = op_func()
                self._job_queue.put(("maintenance_result", (operation, result)))
            except Exception as e:
                self._job_queue.put(("error", str(e)))

        # Deshabilitar botones durante la operación
        self.btn_validate.configure(state="disabled")
        self.btn_reindex.configure(state="disabled")
        # btn_clean ya está deshabilitado permanentemente (no implementado)

        threading.Thread(target=do_maintenance, daemon=True).start()
        self.status_label.configure(text=f"Ejecutando {operation}...")
        self.progress_bar.set(0.1)

        # Limpiar resultado anterior
        self.maintenance_result.configure(state="normal")
        self.maintenance_result.delete("1.0", "end")
        self.maintenance_result.insert("1.0", f"Ejecutando {operation}...")
        self.maintenance_result.configure(state="disabled")

    def _process_job_queue(self):
        """Procesar resultados de jobs en hilo principal."""
        try:
            while True:
                msg_type, data = self._job_queue.get_nowait()
                if msg_type == "documents_loaded":
                    self._display_documents(data)
                elif msg_type == "search_results":
                    self._display_search_results(data)
                elif msg_type == "ask_result":
                    self._display_ask_result(data)
                elif msg_type == "maintenance_result":
                    self._display_maintenance_result(data)
                elif msg_type == "error":
                    self._show_error(data)
                elif msg_type == "job_progress":
                    self.progress_bar.set(data.get("progress", 0))
                    self.status_label.configure(text=data.get("message", ""))
                elif msg_type == "job_completed":
                    self.progress_bar.set(1.0)
                    self.status_label.configure(text=data.get("message", "Completado"))
                    self._refresh_documents()
        except queue.Empty:
            pass
        finally:
            self.after(100, self._process_job_queue)

    def _display_documents(self, result: OperationResult):
        """Mostrar lista de documentos en la UI."""
        # Limpiar lista actual
        for widget in self.doc_list_frame.winfo_children():
            widget.destroy()

        if not result.success:
            error_label = ctk.CTkLabel(
                self.doc_list_frame, text=f"Error: {result.message}", text_color="red"
            )
            error_label.grid(row=0, column=0, padx=10, pady=10)
            self.status_label.configure(text="Error cargando documentos")
            self.progress_bar.set(0)
            return

        docs = result.data.get("documents", []) if result.data else []
        if not docs:
            empty_label = ctk.CTkLabel(
                self.doc_list_frame, text="No hay documentos en la colección"
            )
            empty_label.grid(row=0, column=0, padx=10, pady=20)
        else:
            for i, doc in enumerate(docs):
                doc_frame = ctk.CTkFrame(self.doc_list_frame)
                doc_frame.grid(row=i, column=0, sticky="ew", padx=5, pady=5)
                doc_frame.grid_columnconfigure(1, weight=1)

                # Nombre del archivo
                name_label = ctk.CTkLabel(
                    doc_frame, text=doc.get("filename", "Desconocido"), anchor="w"
                )
                name_label.grid(row=0, column=0, padx=10, pady=5, sticky="w")

                # Metadatos
                meta_text = f"Páginas: {doc.get('page_count', 0)} | Tamaño: {doc.get('file_size', 0)} bytes"
                meta_label = ctk.CTkLabel(
                    doc_frame, text=meta_text, font=ctk.CTkFont(size=11), text_color="gray"
                )
                meta_label.grid(row=0, column=1, padx=10, pady=5, sticky="e")

        self.status_label.configure(text=f"{len(docs)} documentos cargados")
        self.progress_bar.set(1.0)

    def _display_search_results(self, result: OperationResult):
        """Mostrar resultados de búsqueda."""
        self._display_documents(result)  # Reusa la misma lógica de visualización
        if result.success:
            count = len(result.data.get("documents", [])) if result.data else 0
            self.status_label.configure(text=f"Búsqueda: {count} resultados")
        else:
            self.status_label.configure(text=f"Error en búsqueda: {result.message}")

    def _display_ask_result(self, result: OperationResult):
        """Mostrar resultado de pregunta con respuesta y citas."""
        self.ask_result.configure(state="normal")
        self.ask_result.delete("1.0", "end")

        if not result.success:
            self.ask_result.insert("1.0", f"Error: {result.message}")
            self.status_label.configure(text=f"Error: {result.message}")
            self.progress_bar.set(0)
        else:
            data = result.data or {}
            answer = data.get("answer", "Sin respuesta")
            evidence = data.get("evidence", [])
            citations = data.get("citations", {})
            provider = data.get("provider", "mock")
            warnings = data.get("warnings", [])

            # Formatear respuesta
            output = [f"Modo: {provider}", "", answer]

            if evidence:
                output.append("")
                output.append("Evidencia:")
                for e in evidence:
                    eid = e.get("id", "?")
                    text = e.get("text", "")[:300]
                    output.append(f"  [{eid}] {text}")

            if citations.get("invalid"):
                output.append("")
                output.append(f"⚠ Citas inválidas: {', '.join(citations['invalid'])}")

            if warnings:
                output.append("")
                output.append("Avisos: " + "; ".join(warnings))

            self.ask_result.insert("1.0", "\n".join(output))
            self.status_label.configure(text="Respuesta generada")
            self.progress_bar.set(1.0)

        self.ask_result.configure(state="disabled")
        self.btn_ask_submit.configure(state="normal")

    def _display_maintenance_result(self, data: tuple):
        """Mostrar resultado de operación de mantenimiento."""
        operation, result = data
        self.maintenance_result.configure(state="normal")
        self.maintenance_result.delete("1.0", "end")

        if not result.success:
            self.maintenance_result.insert("1.0", f"Error en {operation}: {result.message}")
            self.status_label.configure(text=f"Error: {result.message}")
            self.progress_bar.set(0)
        else:
            res_data = result.data or {}
            output = [f"Operación: {operation}", f"Estado: {'Éxito' if result.success else 'Fallo'}", ""]

            if operation == "validate_engine":
                output.append("Reporte de validación:")
                output.append(f"  Integridad SQLite: {res_data.get('integrity_sqlite', 'N/A')}")
                output.append(f"  Problemas FK: {res_data.get('foreign_key_issues', 0)}")
                output.append(f"  Coherencia FTS: {'OK' if res_data.get('fts_coherence') else 'FALLA'}")
                output.append(f"  Docs sin hash: {res_data.get('documents_without_hash', 0)}")
                output.append(f"  Páginas OCR pendientes: {res_data.get('pending_ocr_pages', 0)}")
                if res_data.get('quality_distribution'):
                    output.append("  Calidad páginas:")
                    for k, v in res_data['quality_distribution'].items():
                        output.append(f"    {k}: {v}")

            elif operation == "reindex_collection":
                output.append("Reindexación completada:")
                output.append(f"  FTS5 rebuild: {res_data.get('fts_rebuild', 'N/A')}")
                output.append(f"  OCR procesado: {res_data.get('ocr_processed', 'N/A')}")
                output.append(f"  Validación: {res_data.get('validation', 'N/A')}")

            elif operation == "clean_derived_data":
                output.append("Limpieza de datos derivados:")
                output.append(f"  Detalle: {res_data.get('detail', result.message)}")

            self.maintenance_result.insert("1.0", "\n".join(output))
            self.status_label.configure(text=f"{operation} completado")
            self.progress_bar.set(1.0)

        self.maintenance_result.configure(state="disabled")
        # Re-habilitar botones
        self.btn_validate.configure(state="normal")
        self.btn_reindex.configure(state="normal")
        # btn_clean permanece deshabilitado (no implementado)

    def _show_documents(self):
        """Mostrar vista de documentos."""
        self.current_view = "documents"
        self.ask_frame.grid_remove()
        self.maintenance_frame.grid_remove()
        self.doc_list_frame.grid()
        self.toolbar.grid()
        self._refresh_documents()

    def _show_search(self):
        """Mostrar vista de búsqueda (enfoca el campo)."""
        self.current_view = "search"
        self.ask_frame.grid_remove()
        self.maintenance_frame.grid_remove()
        self.doc_list_frame.grid()
        self.toolbar.grid()
        self.search_entry.focus()

    def _show_jobs(self):
        """Mostrar vista de jobs."""
        self.current_view = "jobs"
        self.ask_frame.grid_remove()
        self.maintenance_frame.grid_remove()
        self.doc_list_frame.grid()
        self.toolbar.grid()
        # TODO: Implementar vista de jobs con job_history
        self.status_label.configure(text="Vista de jobs - pendiente de implementar")

    def _show_ask(self):
        """Mostrar vista de preguntar."""
        self.current_view = "ask"
        self.toolbar.grid_remove()
        self.doc_list_frame.grid_remove()
        self.maintenance_frame.grid_remove()
        self.ask_frame.grid(row=0, column=0, rowspan=3, sticky="nsew", padx=20, pady=20)
        self.ask_entry.focus()

    def _show_maintenance(self):
        """Mostrar vista de mantenimiento."""
        self.current_view = "maintenance"
        self.toolbar.grid_remove()
        self.doc_list_frame.grid_remove()
        self.ask_frame.grid_remove()
        self.maintenance_frame.grid(row=0, column=0, rowspan=3, sticky="nsew", padx=20, pady=20)

    def _show_error(self, message: str):
        """Mostrar error en la UI."""
        self.status_label.configure(text=f"Error: {message}", text_color="red")
        self.progress_bar.set(0)

    def on_closing(self):
        """Manejar cierre de ventana."""
        if self.adapter:
            self.adapter.close()
        self.destroy()


def main():
    """Punto de entrada de la aplicación UI."""
    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")

    app = MainWindow()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()


if __name__ == "__main__":
    main()