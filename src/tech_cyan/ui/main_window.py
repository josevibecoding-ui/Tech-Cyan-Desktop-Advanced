"""Ventana principal CustomTkinter para Tech Cyan Desktop Advanced — Modern Dark / Tech Cyan."""

import customtkinter as ctk
from pathlib import Path
from typing import Optional, List, Dict, Any
import threading
import queue
import logging
import time
import os
import sys
from datetime import datetime

from documental.document_engine_adapter import DocumentEngineAdapter
from documental.models import OperationResult

# Configurar logging al inicio
from tech_cyan.logging_setup import setup_logging, operation_log, generate_operation_id, get_operation_id
setup_logging()

# Logger para este módulo
logger = logging.getLogger(__name__)

# Logger específico para historial (permite filtrado por "historial")
historial_logger = logging.getLogger("tech_cyan.historial")


# ─── Paleta Modern Dark / Tech Cyan ───
COLORS = {
    "bg_primary":       "#0D1117",
    "bg_secondary":     "#161B22",
    "bg_card":          "#1D2835",
    "bg_card_hover":    "#24303D",
    "border":           "#2B3948",
    "border_focus":     "#00CFE8",
    "cyan_primary":     "#00CFE8",
    "cyan_secondary":   "#20AFC5",
    "cyan_dim":         "#1A5C66",
    "text_primary":     "#E8F0F7",
    "text_secondary":   "#A5B3C2",
    "text_muted":       "#6B7B8C",
    "success":          "#36C98F",
    "success_bg":       "#144D2E",
    "warning":          "#E9B44C",
    "warning_bg":       "#4D3A14",
    "error":            "#E66B73",
    "error_bg":         "#4D141A",
    "destructive":      "#C0392B",
    "destructive_hover": "#A93226",
    "destructive_bg":   "#4D141A",
}

# Identificadores estables de los botones de mantenimiento (no depender del texto visual).
_MAINT_BUTTON_ATTRS = {
    "Validar Motor": "btn_validar_motor",
    "Reindexar Colección": "btn_reindexar_coleccion",
    "Limpiar Datos Derivados": "btn_clean",
}
_MAINT_BUTTON_NAMES = tuple(_MAINT_BUTTON_ATTRS.values())

# ─── Tipografía (especificaciones, se crean en __init__) ───
FONT_SPECS = {
    "app_title":    ("Segoe UI", 22, "bold"),
    "view_title":   ("Segoe UI", 18, "bold"),
    "card_title":   ("Segoe UI", 14, "bold"),
    "body":         ("Segoe UI", 13, "normal"),
    "body_small":   ("Segoe UI", 11, "normal"),
    "label":        ("Segoe UI", 12, "bold"),
    "mono":         ("Consolas", 11, "normal"),
    "status":       ("Segoe UI", 12, "normal"),
    "button":       ("Segoe UI", 13, "bold"),
    "button_small": ("Segoe UI", 11, "bold"),
}


class ModernCard(ctk.CTkFrame):
    """Tarjeta moderna con hover y borde."""
    def __init__(self, master, **kwargs):
        super().__init__(
            master,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=10,
            **kwargs
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _on_enter(self, _):
        self.configure(fg_color=COLORS["bg_card_hover"], border_color=COLORS["cyan_primary"])

    def _on_leave(self, _):
        self.configure(fg_color=COLORS["bg_card"], border_color=COLORS["border"])


class ModernButton(ctk.CTkButton):
    """Botón moderno con estados visuales consistentes."""
    def __init__(self, master, variant="primary", font=None, tooltip=None, **kwargs):
        self.variant = variant
        colors = self._get_colors(variant)
        super().__init__(
            master,
            fg_color=colors["fg"],
            hover_color=colors["hover"],
            text_color=colors["text"],
            text_color_disabled=colors.get("text_disabled", colors["text"]),
            border_width=colors.get("border_width", 0),
            # customtkinter 6.x rechaza "transparent" en border_color.
            border_color=colors.get("border_color", COLORS["bg_primary"]),
            corner_radius=8,
            font=font,
            height=38,
            **kwargs
        )
        if tooltip:
            ToolTip(self, tooltip)

    def _get_colors(self, variant):
        variants = {
            "primary":      {"fg": COLORS["cyan_primary"],      "hover": COLORS["cyan_secondary"], "text": COLORS["bg_primary"], "text_disabled": COLORS["text_muted"]},
            "secondary":    {"fg": COLORS["bg_card"],           "hover": COLORS["bg_card_hover"],   "text": COLORS["text_primary"], "text_disabled": COLORS["text_muted"], "border_width": 1, "border_color": COLORS["border"]},
            "success":      {"fg": COLORS["success"],           "hover": "#2EB87A",                 "text": COLORS["bg_primary"], "text_disabled": COLORS["bg_primary"]},
            "warning":      {"fg": COLORS["warning"],           "hover": "#D4A03A",                 "text": COLORS["text_primary"], "text_disabled": COLORS["text_primary"]},
            "error":        {"fg": COLORS["error"],             "hover": "#D45A60",                 "text": COLORS["text_primary"], "text_disabled": COLORS["text_primary"]},
            "destructive":  {"fg": COLORS["destructive"],       "hover": COLORS["destructive_hover"], "text": COLORS["bg_primary"], "text_disabled": COLORS["bg_primary"]},
            "ghost":        {"fg": "transparent",               "hover": COLORS["bg_card"],         "text": COLORS["text_secondary"], "text_disabled": COLORS["text_muted"], "border_width": 1, "border_color": COLORS["border"]},
        }
        return variants.get(variant, variants["primary"])

    def set_loading(self, loading: bool):
        if loading:
            if not hasattr(self, "_original_text"):
                self._original_text = self.cget("text")
            self.configure(state="disabled", text="⏳ Procesando...")
        else:
            self.configure(state="normal")
            if hasattr(self, "_original_text"):
                self.configure(text=self._original_text)
                del self._original_text

class SidebarButton(ctk.CTkButton):
    """Botón de navegación lateral con estado activo."""
    def __init__(self, master, text, command, is_active=False, font=None, **kwargs):
        self.is_active = is_active
        super().__init__(
            master,
            text=text,
            command=command,
            fg_color=COLORS["cyan_primary"] if is_active else "transparent",
            hover_color=COLORS["cyan_dim"],
            text_color=COLORS["text_primary"] if is_active else COLORS["text_secondary"],
            text_color_disabled=COLORS["text_muted"],
            anchor="w",
            font=font,
            height=44,
            corner_radius=8,
            border_width=0,
            **kwargs
        )

    def set_active(self, active: bool):
        self.is_active = active
        self.configure(
            fg_color=COLORS["cyan_primary"] if active else "transparent",
            text_color=COLORS["text_primary"] if active else COLORS["text_secondary"],
        )


class StatusIndicator(ctk.CTkFrame):
    """Indicador de estado con punto de color y texto."""
    def __init__(self, master, text="", status="neutral", **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.dot = ctk.CTkLabel(self, text="●", font=ctk.CTkFont(size=10), text_color=self._get_color(status))
        self.dot.pack(side="left", padx=(0, 6))
        # StatusIndicator no comparte `self.FONTS` de MainWindow: usa la spec.
        self.label = ctk.CTkLabel(
            self, text=text,
            font=ctk.CTkFont(family=FONT_SPECS["body_small"][0], size=FONT_SPECS["body_small"][1]),
            text_color=COLORS["text_secondary"])
        self.label.pack(side="left")

    def _get_color(self, status):
        return {
            "success": COLORS["success"],
            "warning": COLORS["warning"],
            "error": COLORS["error"],
            "processing": COLORS["cyan_primary"],
            "neutral": COLORS["text_muted"],
        }.get(status, COLORS["text_muted"])

    def set_status(self, text: str, status: str):
        self.label.configure(text=text)
        self.dot.configure(text_color=self._get_color(status))

    def set_loading(self, loading: bool):
        if loading:
            self.label.configure(text="⏳ Cargando...")
            self.dot.configure(text_color=COLORS["cyan_primary"])
        else:
            # Status will be updated by set_status call after loading
            pass


class EmptyState(ctk.CTkFrame):
    """Estado vacío con icono y mensaje."""
    def __init__(self, master, icon="📄", title="", message="", action_text=None, action_cmd=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.grid_columnconfigure(0, weight=1)

        _font = lambda key: ctk.CTkFont(family=FONT_SPECS[key][0], size=FONT_SPECS[key][1])
        ctk.CTkLabel(self, text=icon, font=ctk.CTkFont(size=48)).grid(row=0, column=0, pady=(20, 10))
        ctk.CTkLabel(self, text=title, font=_font("view_title"), text_color=COLORS["text_primary"]).grid(row=1, column=0)
        ctk.CTkLabel(self, text=message, font=_font("body"), text_color=COLORS["text_secondary"], wraplength=300).grid(row=2, column=0, pady=(5, 20))

        if action_text and action_cmd:
            ModernButton(self, text=action_text, command=action_cmd, variant="primary", width=180, font=_font("button")).grid(row=3, column=0)


class MainWindow(ctk.CTk):
    """Ventana principal de la aplicación Tech Cyan — Modern Dark / Tech Cyan."""

    # RA-01: techo del polling de cierre. El worker es daemon y no se cancela;
    # al vencer el plazo se deja de sondear sin cerrar recursos que aún usa.
    _SHUTDOWN_TIMEOUT_S = 15.0

    # Defaults a nivel de clase para tests sin __init__
    _operation_token: int = 0
    _current_operation_token: int = 0
    _cleanup_auth_token: Optional[object] = None
    _last_completed_token: Optional[int] = None
    _outcome_communicated: bool = False
    _shutdown_deadline: Optional[float] = None
    _shutdown_timed_out: bool = False

    def __init__(self):
        super().__init__()
        self.title("Tech Cyan Desktop Advanced")
        self.geometry("1200x800")
        self.minsize(1000, 700)

        # Configurar tema base
        ctk.set_appearance_mode("dark")
        self.configure(fg_color=COLORS["bg_primary"])

        # Adapter del motor documental
        self.adapter: Optional[DocumentEngineAdapter] = None
        self._init_adapter()

        # Tipografías (creadas aquí porque necesitan root window)
        self.FONTS = {k: ctk.CTkFont(family=f, size=s, weight=w) for k, (f, s, w) in FONT_SPECS.items()}

        # Cola para comunicación thread-safe
        self._job_queue: queue.Queue = queue.Queue()
        self._job_results: dict = {}

        # Estado de mantenimiento y cierre
        self._maintenance_running: bool = False
        self._cleanup_confirmation_open: bool = False
        self._closing: bool = False
        self._shutdown_pending: bool = False
        self._shutdown_started: bool = False
        self._shutdown_retry_pending: bool = False
        self._shutdown_completed: bool = False
        self._shutdown_deadline: Optional[float] = None
        self._shutdown_timed_out: bool = False
        self._adapter_close_failed: bool = False
        self._adapter_close_error: Optional[Exception] = None
        self._shutdown_retry_error: Optional[Exception] = None
        self._worker_finished_event = threading.Event()
        self._shutdown_cancel_event = threading.Event()  # Para cancelación cooperativa (Grupo 5)
        self._maintenance_thread: Optional[threading.Thread] = None
        self._operation_token: int = 0
        self._current_operation_token: int = 0
        self._cleanup_auth_token: Optional[object] = None
        self._last_completed_token: Optional[int] = None
        self._outcome_communicated: bool = False
        self._engine_status_refreshing: bool = False
        self._operation_running: bool = False  # Lock unificado para operaciones de motor (procesamiento + mantenimiento)
        self._maintenance_running: bool = False  # Alias para compatibilidad con tests existentes
        self._proc_buttons: Dict[str, ModernButton] = {}  # Referencias a botones de procesamiento

        # Referencias a vistas y botones de navegación
        self._nav_buttons: Dict[str, SidebarButton] = {}
        self._view_frames: Dict[str, ctk.CTkFrame] = {}
        self.current_view = "inicio"

        # Configurar UI
        self._setup_ui()
        self._load_initial_data()

        # Procesar cola de jobs periódicamente
        self.after(100, self._process_job_queue)

    def wait_for_worker(self, timeout: float = 2.0) -> bool:
        """Esperar a que el worker termine.
        
        Args:
            timeout: Tiempo máximo de espera en segundos.
            
        Returns:
            True si el worker terminó, False si timeout.
        """
        return self._worker_finished_event.wait(timeout)

    # ─── Inicialización ───
    def _init_adapter(self):
        try:
            # Primero crear adapter (crea repo y SettingsService vendor por defecto)
            self.adapter = DocumentEngineAdapter()
            
            # Obtener el repo del adapter y crear SettingsService del proyecto con él
            from tech_cyan.settings_service import SettingsService as ProjectSettingsService
            repo = self.adapter.repo
            self.settings_service = ProjectSettingsService(repo)
            
            # Reemplazar el SettingsService del adapter por el del proyecto
            self.adapter._settings_service = self.settings_service
            
            # HistoryService para historial de conversaciones, búsquedas y operaciones
            from tech_cyan.history_service import HistoryService
            self.history_service = HistoryService(self.settings_service)
            
            # CredentialService para Windows Credential Manager (A8) - inyectar settings_service del proyecto
            from tech_cyan.settings_service import CredentialService
            self.credential_service = CredentialService(settings_service=self.settings_service)
            
            # Pasar CredentialService al adapter para autorización API (A8)
            self.adapter._credential_service = self.credential_service
            
            # Re-inyectar settings_service del proyecto en credential_service del adapter si existe
            if self.adapter._credential_service and hasattr(self.adapter._credential_service, 'set_settings_service'):
                self.adapter._credential_service.set_settings_service(self.settings_service)
            
            # Log de versión y fecha de compilación
            try:
                import tech_cyan
                version = getattr(tech_cyan, '__version__', 'desconocida')
            except Exception:
                version = 'desconocida'
            
            # Leer fecha de build desde archivo VERSION (generado en build)
            build_date = 'desconocida'
            try:
                version_file = Path(__file__).parent.parent.parent / 'VERSION'
                if version_file.exists():
                    build_date = version_file.read_text().strip()
                else:
                    build_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            except Exception:
                build_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            logger.info(f"=== Tech Cyan Desktop Advanced iniciado ===")
            logger.info(f"Versión: {version} | Build: {build_date}")
            logger.info(f"Python: {sys.version.split()[0]} | CustomTkinter: {ctk.__version__}")
        except Exception as e:
            self._show_error(f"Error inicializando adapter: {e}")

    def _setup_ui(self):
        # Grid principal: sidebar fija + contenido expansible
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ─── Sidebar ───
        self.sidebar = ctk.CTkFrame(self, width=240, corner_radius=0, fg_color=COLORS["bg_secondary"])
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(8, weight=1)

        # Logo / Título
        logo_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        logo_frame.grid(row=0, column=0, padx=20, pady=(24, 16), sticky="ew")
        logo_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(logo_frame, text="Tech Cyan", font=self.FONTS["app_title"], text_color=COLORS["cyan_primary"]).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(logo_frame, text="Desktop Advanced", font=self.FONTS["body_small"], text_color=COLORS["text_muted"]).grid(row=1, column=0, sticky="w")

        # Separador
        ctk.CTkFrame(self.sidebar, height=1, fg_color=COLORS["border"]).grid(row=1, column=0, padx=16, sticky="ew")

        # Botones de navegación
        nav_items = [
            ("inicio", "🏠  Inicio", self._show_inicio),
            ("busqueda", "🔍  Buscar documentos", self._show_busqueda),
            ("preguntar", "💬  Hacer consulta", self._show_preguntar),
            ("procesamiento", "⚙️  Procesamiento", self._show_procesamiento),
            ("historial", "🕘  Historial", self._show_historial),
            ("mantenimiento", "🛠️  Mantenimiento", self._show_mantenimiento),
            ("configuracion", "⚙️  Configuración", self._show_configuracion),
        ]

        for i, (key, text, cmd) in enumerate(nav_items):
            btn = SidebarButton(self.sidebar, text=text, command=cmd, is_active=(key == "inicio"))
            btn.grid(row=i+2, column=0, padx=16, pady=4, sticky="ew")
            self._nav_buttons[key] = btn

        # Version / status bar en sidebar
        self.sidebar_status = StatusIndicator(self.sidebar, "Motor: Inicializando...", "neutral")
        self.sidebar_status.grid(row=10, column=0, padx=16, pady=(0, 20), sticky="ew")

        # ─── Área de contenido principal ───
        self.content_frame = ctk.CTkFrame(self, corner_radius=0, fg_color=COLORS["bg_primary"])
        self.content_frame.grid(row=0, column=1, sticky="nsew", padx=24, pady=24)
        self.content_frame.grid_columnconfigure(0, weight=1)
        self.content_frame.grid_rowconfigure(0, weight=1)

        # Crear todas las vistas
        self._create_vista_inicio()
        self._create_vista_busqueda()
        self._create_vista_preguntar()
        self._create_vista_procesamiento()
        self._create_vista_mantenimiento()
        self._create_vista_configuracion()
        self._create_vista_historial()

        # Mostrar vista inicial
        self._switch_view("inicio")

    def _create_vista_inicio(self):
        frame = ctk.CTkScrollableFrame(self.content_frame, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        self._view_frames["inicio"] = frame

        # Header
        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 24))
        header.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(header, text="Panel de Control", font=self.FONTS["view_title"], text_color=COLORS["text_primary"]).grid(row=0, column=0, sticky="w")
        self.inicio_engine_status = StatusIndicator(header, "Consultando...", "processing")
        self.inicio_engine_status.grid(row=0, column=1, sticky="e")

        # Grid de tarjetas de estado
        cards_grid = ctk.CTkFrame(frame, fg_color="transparent")
        cards_grid.grid(row=1, column=0, sticky="ew", pady=(0, 24))
        cards_grid.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.stat_cards = {}
        stats = [
            ("docs", "📄", "Documentos", "0"),
            ("pages", "📃", "Páginas", "0"),
            ("indexed", "🔍", "Indexadas", "0"),
            ("ocr_pending", "🔤", "OCR Pendiente", "0"),
        ]
        for i, (key, icon, label, value) in enumerate(stats):
            card = self._create_stat_card(cards_grid, icon, label, value)
            card.grid(row=0, column=i, padx=8, sticky="ew")
            self.stat_cards[key] = card

        # Acciones rápidas
        actions_frame = ctk.CTkFrame(frame, fg_color="transparent")
        actions_frame.grid(row=2, column=0, sticky="ew", pady=(0, 24))
        actions_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        quick_actions = [
            ("Escanear colección", "primary", self._on_scan_collection),
            ("Actualizar colección", "secondary", self._on_update_collection),
            ("Buscar documentos", "secondary", lambda: self._switch_view("busqueda")),
            ("Hacer consulta", "secondary", lambda: self._switch_view("preguntar")),
        ]
        for i, (text, variant, cmd) in enumerate(quick_actions):
            ModernButton(actions_frame, text=text, variant=variant, command=cmd).grid(row=0, column=i, padx=8, sticky="ew")

        # Últimas operaciones
        ops_frame = ModernCard(frame)
        ops_frame.grid(row=3, column=0, sticky="ew", pady=(0, 16))
        ops_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(ops_frame, text="Últimas Operaciones", font=self.FONTS["card_title"], text_color=COLORS["text_primary"]).grid(row=0, column=0, padx=20, pady=(16, 8), sticky="w")
        self.inicio_ops_list = ctk.CTkTextbox(ops_frame, height=160, font=self.FONTS["mono"], fg_color=COLORS["bg_secondary"], text_color=COLORS["text_primary"], border_width=0)
        self.inicio_ops_list.grid(row=1, column=0, padx=20, pady=(0, 16), sticky="ew")
        self.inicio_ops_list.configure(state="disabled")

    def _create_stat_card(self, parent, icon, label, value):
        card = ModernCard(parent)
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(card, text=icon, font=ctk.CTkFont(size=28)).grid(row=0, column=0, pady=(16, 4))
        value_label = ctk.CTkLabel(card, text=value, font=ctk.CTkFont(size=28, weight="bold"), text_color=COLORS["cyan_primary"])
        value_label.grid(row=1, column=0)
        ctk.CTkLabel(card, text=label, font=self.FONTS["body_small"], text_color=COLORS["text_secondary"]).grid(row=2, column=0, pady=(0, 16))
        card.value_label = value_label
        return card

    def _create_vista_busqueda(self):
        frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)
        self._view_frames["busqueda"] = frame

        # Toolbar de búsqueda
        toolbar = ctk.CTkFrame(frame, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        toolbar.grid_columnconfigure(0, weight=1)

        search_frame = ctk.CTkFrame(toolbar, fg_color="transparent")
        search_frame.grid(row=0, column=0, sticky="ew")
        search_frame.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            search_frame,
            placeholder_text="Buscar en documentos...",
            font=self.FONTS["body"],
            height=44,
            fg_color=COLORS["bg_card"],
            border_color=COLORS["border"],
            text_color=COLORS["text_primary"],
            placeholder_text_color=COLORS["text_muted"]
        )
        self.search_entry.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.search_entry.bind("<Return>", lambda e: self._on_search())

        ModernButton(search_frame, text="Buscar", variant="primary", command=self._on_search, width=120).grid(row=0, column=1)
        ModernButton(search_frame, text="Limpiar", variant="ghost", command=self._clear_search, width=100).grid(row=0, column=2, padx=(8, 0))

        # Resultados
        self.search_results_frame = ctk.CTkScrollableFrame(frame, fg_color=COLORS["bg_secondary"], border_width=1, border_color=COLORS["border"], corner_radius=10)
        self.search_results_frame.grid(row=1, column=0, sticky="nsew")
        self.search_results_frame.grid_columnconfigure(0, weight=1)

        self.search_empty = EmptyState(
            self.search_results_frame,
            icon="🔍",
            title="Sin resultados",
            message="Ingresa un término de búsqueda para encontrar documentos."
        )
        self.search_empty.grid(row=0, column=0, sticky="nsew", padx=40, pady=60)

    def _create_vista_preguntar(self):
        frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(2, weight=1)
        self._view_frames["preguntar"] = frame

        # Header
        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        ctk.CTkLabel(header, text="Consulta tus Documentos", font=self.FONTS["view_title"], text_color=COLORS["text_primary"]).pack(side="left")

        # Input
        input_frame = ModernCard(frame)
        input_frame.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        input_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(input_frame, text="Realiza una consulta", font=self.FONTS["card_title"], text_color=COLORS["text_primary"]).grid(row=0, column=0, padx=20, pady=(16, 8), sticky="w")

        self.ask_entry = ctk.CTkTextbox(input_frame, height=100, font=self.FONTS["body"], fg_color=COLORS["bg_secondary"], text_color=COLORS["text_primary"], border_width=1, border_color=COLORS["border"])
        self.ask_entry.grid(row=1, column=0, padx=20, pady=(0, 12), sticky="ew")

        btn_frame = ctk.CTkFrame(input_frame, fg_color="transparent")
        btn_frame.grid(row=2, column=0, padx=20, pady=(0, 16), sticky="e")
        self.btn_ask_submit = ModernButton(btn_frame, text="💬 Consultar", variant="primary", command=self._on_ask, width=160)
        self.btn_ask_submit.pack(side="left", padx=8)
        ModernButton(btn_frame, text="Limpiar", variant="ghost", command=self._clear_ask, width=100).pack(side="left")

        # Provider selector
        provider_frame = ctk.CTkFrame(input_frame, fg_color="transparent")
        provider_frame.grid(row=3, column=0, padx=20, pady=(0, 16), sticky="w")
        ctk.CTkLabel(provider_frame, text="Proveedor:", font=self.FONTS["label"], text_color=COLORS["text_secondary"]).pack(side="left", padx=(0, 8))
        self.provider_var = ctk.StringVar(value="mock")
        self.provider_combo = ctk.CTkComboBox(
            provider_frame,
            values=["mock", "api"],
            variable=self.provider_var,
            width=120,
            height=32,
            font=self.FONTS["body_small"],
            fg_color=COLORS["bg_card"],
            border_color=COLORS["border"],
            button_color=COLORS["cyan_primary"],
            button_hover_color=COLORS["cyan_secondary"],
            dropdown_fg_color=COLORS["bg_card"],
            dropdown_hover_color=COLORS["bg_card_hover"],
            text_color=COLORS["text_primary"]
        )
        self.provider_combo.pack(side="left")

        # Resultado
        result_card = ModernCard(frame)
        result_card.grid(row=2, column=0, sticky="nsew")
        result_card.grid_columnconfigure(0, weight=1)
        result_card.grid_rowconfigure(1, weight=1)
        result_card.grid_rowconfigure(3, weight=1)

        # Área de respuesta (texto + avisos)
        ctk.CTkLabel(result_card, text="Respuesta", font=self.FONTS["card_title"], text_color=COLORS["text_primary"]).grid(row=0, column=0, padx=20, pady=(16, 8), sticky="w")
        self.ask_result = ctk.CTkTextbox(result_card, font=self.FONTS["body"], fg_color=COLORS["bg_secondary"], text_color=COLORS["text_primary"], border_width=0, wrap="word")
        self.ask_result.grid(row=1, column=0, padx=20, pady=(0, 16), sticky="nsew")
        self.ask_result.configure(state="disabled")

        # Área de evidencias (tarjetas clickeables con hover)
        ctk.CTkLabel(result_card, text="Evidencia", font=self.FONTS["card_title"], text_color=COLORS["text_primary"]).grid(row=2, column=0, padx=20, pady=(8, 8), sticky="w")
        self.ask_evidence_frame = ctk.CTkScrollableFrame(result_card, fg_color=COLORS["bg_secondary"], border_width=1, border_color=COLORS["border"], corner_radius=8)
        self.ask_evidence_frame.grid(row=3, column=0, padx=20, pady=(0, 16), sticky="nsew")
        self.ask_evidence_frame.grid_columnconfigure(0, weight=1)

    def _create_vista_procesamiento(self):
        frame = ctk.CTkScrollableFrame(self.content_frame, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        self._view_frames["procesamiento"] = frame

        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 24))
        ctk.CTkLabel(header, text="Procesamiento de Colección", font=self.FONTS["view_title"], text_color=COLORS["text_primary"]).pack(side="left")

        # Grid de acciones de procesamiento
        actions = [
            ("Escanear Colección", "Detecta PDFs nuevos en la carpeta configurada", "📁", "primary", self._on_scan_collection),
            ("Actualizar Colección", "Procesa documentos nuevos y modificados con extracción y OCR", "🔄", "primary", self._on_update_collection),
            ("Procesar OCR Pendiente", "Aplica OCR solo a páginas sin texto digital útil", "🔤", "secondary", self._on_process_ocr),
            ("Reconstruir Índice", "Rebuild completo del índice de búsqueda FTS5", "🔍", "secondary", self._on_rebuild_index),
        ]

        for i, (title, desc, icon, variant, cmd) in enumerate(actions):
            row, col = divmod(i, 2)
            card = self._create_action_card(frame, icon, title, desc, variant, cmd)
            card.grid(row=row+1, column=col, padx=8, pady=8, sticky="nsew")
        frame.grid_columnconfigure((0, 1), weight=1)

        # Progress area
        self.proc_progress_card = ModernCard(frame)
        self.proc_progress_card.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(16, 0))
        self.proc_progress_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.proc_progress_card, text="Progreso", font=self.FONTS["card_title"], text_color=COLORS["text_primary"]).grid(row=0, column=0, padx=20, pady=(16, 8), sticky="w")
        self.proc_progress_bar = ctk.CTkProgressBar(self.proc_progress_card, height=8, progress_color=COLORS["cyan_primary"])
        self.proc_progress_bar.grid(row=1, column=0, padx=20, pady=(0, 8), sticky="ew")
        self.proc_progress_bar.set(0)
        self.proc_status = ctk.CTkLabel(self.proc_progress_card, text="Listo", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"])
        self.proc_status.grid(row=2, column=0, padx=20, pady=(0, 16), sticky="w")
        self.proc_progress_card.grid_remove()

    def _create_action_card(self, parent, icon, title, desc, variant, cmd):
        card = ModernCard(parent)
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(card, text=icon, font=ctk.CTkFont(size=32)).grid(row=0, column=0, padx=24, pady=(20, 8))
        ctk.CTkLabel(card, text=title, font=self.FONTS["card_title"], text_color=COLORS["text_primary"]).grid(row=1, column=0, padx=24, sticky="w")
        ctk.CTkLabel(card, text=desc, font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], wraplength=240, justify="left").grid(row=2, column=0, padx=24, pady=(4, 16), sticky="nw")

        btn = ModernButton(card, text=f"Ejecutar {title}", variant=variant, command=cmd)
        btn.grid(row=3, column=0, padx=24, pady=(0, 20), sticky="ew")
        # Guardar referencia al botón para poder deshabilitarlo durante operaciones
        self._proc_buttons[title] = btn
        return card

    def _create_doc_card(self, parent, doc: dict, index: int):
        """Crea una tarjeta de documento para resultados de búsqueda."""
        try:
            # Validar datos mínimos
            doc_id = doc.get("document_id", "")
            if not doc_id:
                logger.warning("Documento sin ID, omitiendo card")
                return None
            
            filename = doc.get("filename")
            if not filename:
                logger.warning(f"Documento {doc_id} sin filename")
                filename = "Sin nombre"
            rel_path = doc.get("relative_path") or ""
            # Usar matching_pages (páginas coincidentes) en lugar de page_count
            page_count = doc.get("matching_pages", doc.get("page_count", 0))
            snippet = doc.get("snippet", "")
            
            card = ModernCard(parent)
            card.grid(row=index, column=0, sticky="ew", padx=8, pady=6)
            card.grid_columnconfigure(1, weight=1)

            # Icono de documento
            ctk.CTkLabel(card, text="📄", font=ctk.CTkFont(size=28)).grid(
                row=0, column=0, rowspan=3, padx=(16, 12), pady=12
            )

            # Nombre del archivo
            ctk.CTkLabel(
                card,
                text=filename,
                font=self.FONTS["card_title"],
                text_color=COLORS["text_primary"],
                anchor="w"
            ).grid(row=0, column=1, padx=(0, 16), pady=(12, 0), sticky="ew")

            # Directorio (relative_path)
            if rel_path:
                ctk.CTkLabel(
                    card,
                    text=f"📁 {rel_path}",
                    font=self.FONTS["body_small"],
                    text_color=COLORS["text_secondary"],
                    anchor="w"
                ).grid(row=1, column=1, padx=(0, 16), sticky="ew")

            # Info: páginas coincidentes y snippet
            info_parts = [f"{page_count} página{'s' if page_count != 1 else ''} coincidente{'s' if page_count != 1 else ''}"]
            if snippet:
                info_parts.append(f"«{snippet}...»")
            
            ctk.CTkLabel(
                card,
                text=" · ".join(info_parts),
                font=self.FONTS["body_small"],
                text_color=COLORS["text_muted"],
                anchor="w",
                wraplength=400
            ).grid(row=2, column=1, padx=(0, 16), pady=(0, 12), sticky="ew")

            # Botón para ver documento
            btn = ModernButton(
                card,
                text="Ver documento",
                variant="secondary",
                width=130,
                command=lambda d=doc_id: self._on_view_document(d)
            )
            btn.grid(row=0, column=2, rowspan=3, padx=(0, 16), pady=12, sticky="ns")

            return card
        except Exception as e:
            logger.error(f"Error creando doc_card para {doc.get('document_id', 'unknown')}: {e}")
            return None

    def _on_view_document(self, document_id: str):
        """Acción al hacer clic en 'Ver documento' - abre el PDF con el visor del sistema."""
        if not self.adapter:
            logger.warning("Adapter no disponible para abrir documento")
            return
        
        try:
            # Obtener info del documento (incluye relative_path y filename)
            result = self.adapter.get_document(document_id)
            if not result.success or not result.data:
                logger.error(f"Documento no encontrado: {document_id}")
                return
            
            data = result.data
            filename = data.get("filename", "")
            relative_path = data.get("relative_path", "")
            
            if not filename:
                logger.error(f"Documento sin filename: {document_id}")
                return
            
            # Reconstruir ruta completa del PDF original
            collection_root = self.adapter.collection_root
            if not collection_root:
                logger.error("collection_root no configurado")
                return
            
            from pathlib import Path
            # relative_path ya incluye el filename (ej: "subfolder/file.pdf")
            pdf_path = Path(collection_root) / relative_path
            
            if not pdf_path.exists():
                logger.error(f"PDF no encontrado en: {pdf_path}")
                return
            
            # Abrir con visor predeterminado del sistema (Windows)
            import os
            os.startfile(str(pdf_path))
            logger.info(f"Abriendo documento: {pdf_path}")
            
        except Exception as e:
            logger.error(f"Error abriendo documento {document_id}: {e}")

    def _create_vista_mantenimiento(self):
        frame = ctk.CTkScrollableFrame(self.content_frame, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        self._view_frames["mantenimiento"] = frame

        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 24))
        header.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(header, text="Mantenimiento del Motor", font=self.FONTS["view_title"], text_color=COLORS["text_primary"]).grid(row=0, column=0, sticky="w")
        self.maint_engine_status = StatusIndicator(header, "Consultando...", "processing")
        self.maint_engine_status.grid(row=0, column=1, sticky="e", padx=(8, 0))
        self.btn_refresh_engine_status = ModernButton(
            header, text="🔄 Actualizar Estado", variant="ghost", width=160,
            command=self._on_refresh_engine_status
        )
        self.btn_refresh_engine_status.grid(row=0, column=2, padx=(8, 0), sticky="e")

        # Tarjetas de operaciones de mantenimiento
        maint_actions = [
            ("Validar Motor", "Verifica integridad SQLite, claves foráneas, coherencia FTS5 y calidad de páginas", "✅", "secondary", self._on_validate_engine),
            ("Reindexar Colección", "Reextrae lo que no tenga texto, reconstruye el índice FTS5, reprocesa OCR pendiente y valida", "🔄", "secondary", self._on_reindex_collection),
            ("Limpiar Datos Derivados", "ELIMINA textos extraídos, metadatos OCR, índice FTS5 y artefactos derivados. PDFs originales SE CONSERVAN.", "🗑️", "destructive", self._on_cleanup_requested),
        ]

        for i, (title, desc, icon, variant, cmd) in enumerate(maint_actions):
            card = self._create_maint_card(frame, icon, title, desc, variant, cmd)
            card.grid(row=i+1, column=0, sticky="ew", pady=8)

        # Área de resultados
        result_card = ModernCard(frame)
        result_card.grid(row=4, column=0, sticky="nsew", pady=(16, 0))
        result_card.grid_columnconfigure(0, weight=1)
        result_card.grid_rowconfigure(1, weight=1)

        result_header = ctk.CTkFrame(result_card, fg_color="transparent")
        result_header.grid(row=0, column=0, padx=20, pady=(16, 8), sticky="ew")
        result_header.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(result_header, text="Resultado de la Operación", font=self.FONTS["card_title"], text_color=COLORS["text_primary"]).grid(row=0, column=0, sticky="w")
        self.maint_progress = ctk.CTkProgressBar(result_header, width=200, height=6, progress_color=COLORS["cyan_primary"])
        self.maint_progress.grid(row=0, column=1, sticky="e")
        self.maint_progress.set(0)

        self.maintenance_result = ctk.CTkTextbox(result_card, font=self.FONTS["mono"], fg_color=COLORS["bg_secondary"], text_color=COLORS["text_primary"], border_width=0, wrap="word")
        self.maintenance_result.grid(row=1, column=0, padx=20, pady=(0, 16), sticky="nsew")
        self.maintenance_result.configure(state="disabled")

    def _create_maint_card(self, parent, icon, title, desc, variant, cmd):
        card = ModernCard(parent)
        card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(card, text=icon, font=ctk.CTkFont(size=28)).grid(row=0, column=0, rowspan=2, padx=(20, 12), pady=16)

        ctk.CTkLabel(card, text=title, font=self.FONTS["card_title"], text_color=COLORS["text_primary"]).grid(row=0, column=1, padx=(0, 20), pady=(16, 0), sticky="w")
        ctk.CTkLabel(card, text=desc, font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], wraplength=400, justify="left").grid(row=1, column=1, padx=(0, 20), pady=(0, 16), sticky="w")

        btn = ModernButton(card, text=title, variant=variant, command=cmd, width=180)
        btn.grid(row=0, column=2, rowspan=2, padx=(0, 20), pady=16, sticky="e")
        setattr(self, _MAINT_BUTTON_ATTRS[title], btn)
        return card

    def _create_vista_configuracion(self):
        frame = ctk.CTkScrollableFrame(self.content_frame, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        self._view_frames["configuracion"] = frame

        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 24))
        ctk.CTkLabel(header, text="Configuración", font=self.FONTS["view_title"], text_color=COLORS["text_primary"]).pack(side="left")

        # Sección: Colección
        coll_card = ModernCard(frame)
        coll_card.grid(row=1, column=0, sticky="ew", pady=8)
        coll_card.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(coll_card, text="📁", font=ctk.CTkFont(size=28)).grid(row=0, column=0, rowspan=3, padx=20, pady=16)
        ctk.CTkLabel(coll_card, text="Colección Documental", font=self.FONTS["card_title"], text_color=COLORS["text_primary"]).grid(row=0, column=1, padx=(0, 20), pady=(16, 4), sticky="w")
        self.config_collection_path = ctk.CTkLabel(coll_card, text="No configurada", font=self.FONTS["body"], text_color=COLORS["text_secondary"])
        self.config_collection_path.grid(row=1, column=1, padx=(0, 20), sticky="w")
        ModernButton(coll_card, text="Seleccionar carpeta", variant="secondary", command=self._on_select_collection, width=160).grid(row=2, column=1, padx=(0, 20), pady=(0, 16), sticky="w")

        # Sección: Proveedor IA
        ai_card = ModernCard(frame)
        ai_card.grid(row=2, column=0, sticky="ew", pady=8)
        ai_card.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(ai_card, text="🤖", font=ctk.CTkFont(size=28)).grid(row=0, column=0, rowspan=3, padx=20, pady=16)
        ctk.CTkLabel(ai_card, text="Proveedor de IA", font=self.FONTS["card_title"], text_color=COLORS["text_primary"]).grid(row=0, column=1, padx=(0, 20), pady=(16, 4), sticky="w")
        ctk.CTkLabel(ai_card, text="Modo actual: Mock (sin coste, sin red)", font=self.FONTS["body"], text_color=COLORS["text_secondary"]).grid(row=1, column=1, padx=(0, 20), sticky="w")
        ModernButton(ai_card, text="Configurar API", variant="secondary", command=self._on_configure_ai, width=160).grid(row=2, column=1, padx=(0, 20), pady=(0, 16), sticky="w")

        # Sección: Motor
        engine_card = ModernCard(frame)
        engine_card.grid(row=3, column=0, sticky="ew", pady=8)
        engine_card.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(engine_card, text="⚙️", font=ctk.CTkFont(size=28)).grid(row=0, column=0, rowspan=2, padx=20, pady=16)
        ctk.CTkLabel(engine_card, text="Motor Documental", font=self.FONTS["card_title"], text_color=COLORS["text_primary"]).grid(row=0, column=1, padx=(0, 20), pady=(16, 4), sticky="w")
        self.config_engine_info = ctk.CTkLabel(engine_card, text="Versión: — | BD: —", font=self.FONTS["body"], text_color=COLORS["text_secondary"])
        self.config_engine_info.grid(row=1, column=1, padx=(0, 20), sticky="w")
        ModernButton(engine_card, text="Ver estado completo", variant="secondary", command=lambda: self._switch_view("mantenimiento"), width=160).grid(row=2, column=1, padx=(0, 20), pady=(0, 16), sticky="w")

    def _create_vista_historial(self):
        """Crea la vista de Historial con 3 pestañas: Conversaciones, Búsquedas, Operaciones."""
        frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)
        self._view_frames["historial"] = frame

        # Tab buttons
        tab_bar = ctk.CTkFrame(frame, fg_color="transparent")
        tab_bar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        tab_bar.grid_columnconfigure((0, 1, 2), weight=1)

        self.historial_tab_buttons = {}
        self.historial_tab_frames = {}
        for i, (key, label) in enumerate([("conversaciones", "💬 Consultas"), ("busquedas", "🔍 Búsquedas"), ("operaciones", "⚙️ Operaciones")]):
            btn = ModernButton(tab_bar, text=label, variant="secondary", command=lambda k=key: self._switch_historial_tab(k))
            btn.grid(row=0, column=i, sticky="ew", padx=2)
            self.historial_tab_buttons[key] = btn
            sub = ctk.CTkFrame(frame, fg_color="transparent")
            sub.grid_columnconfigure(0, weight=1)
            sub.grid_rowconfigure(0, weight=1)
            self.historial_tab_frames[key] = sub

        self._switch_historial_tab("conversaciones")
        self._build_historial_conversaciones()
        self._build_historial_busquedas()
        self._build_historial_operaciones()

    def _switch_historial_tab(self, tab_key: str):
        """Cambia entre las pestañas del historial."""
        for key, btn in self.historial_tab_buttons.items():
            btn.configure(fg_color=COLORS["cyan_primary"] if key == tab_key else COLORS["bg_card"])
        for key, sub in self.historial_tab_frames.items():
            if key == tab_key:
                sub.grid(row=1, column=0, sticky="nsew")
            else:
                sub.grid_remove()

    def _build_historial_conversaciones(self):
        frame = self.historial_tab_frames["conversaciones"]
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)

        # Toolbar
        toolbar = ctk.CTkFrame(frame, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        toolbar.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(toolbar, text="Historial de Consultas", font=self.FONTS["view_title"], text_color=COLORS["text_primary"]).pack(side="left")
        actions = ctk.CTkFrame(toolbar, fg_color="transparent")
        actions.pack(side="right")
        ModernButton(actions, text="🗑️ Limpiar historial", variant="destructive", command=self._historial_limpiar_conversaciones, width=160).pack(side="left", padx=4)

        # Filter bar
        filter_bar = ctk.CTkFrame(frame, fg_color="transparent")
        filter_bar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        filter_bar.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(filter_bar, text="Buscar:", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"]).pack(side="left", padx=(0, 4))
        self.historial_conv_search_entry = ctk.CTkEntry(filter_bar, placeholder_text="Filtrar por término de búsqueda...", width=200, font=self.FONTS["body_small"], fg_color=COLORS["bg_card"], border_color=COLORS["border"], text_color=COLORS["text_primary"])
        self.historial_conv_search_entry.pack(side="left", padx=4)
        self.historial_conv_search_entry.bind("<Return>", lambda e: self._historial_cargar_conversaciones())
        # Provider filter
        ctk.CTkLabel(filter_bar, text="Proveedor:", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"]).pack(side="left", padx=(12, 4))
        self.historial_conv_provider_filtro = ctk.CTkComboBox(filter_bar, values=["Todos", "mock", "api"], width=100, font=self.FONTS["body_small"], command=lambda _: self._historial_cargar_conversaciones())
        self.historial_conv_provider_filtro.set("Todos")
        self.historial_conv_provider_filtro.pack(side="left", padx=4)
        ModernButton(filter_bar, text="Aplicar", variant="primary", command=self._historial_cargar_conversaciones, width=80).pack(side="left", padx=4)

        # Lista de consultas
        self.historial_conv_list_frame = ctk.CTkScrollableFrame(frame, fg_color=COLORS["bg_secondary"], border_width=1, border_color=COLORS["border"], corner_radius=10)
        self.historial_conv_list_frame.grid(row=1, column=0, sticky="nsew")
        self.historial_conv_list_frame.grid_columnconfigure(0, weight=1)

        self._historial_cargar_conversaciones()

    def _build_historial_busquedas(self):
        frame = self.historial_tab_frames["busquedas"]
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(2, weight=1)
        toolbar = ctk.CTkFrame(frame, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(toolbar, text="Historial de Búsquedas", font=self.FONTS["view_title"], text_color=COLORS["text_primary"]).pack(side="left")
        ModernButton(toolbar, text="🗑️ Limpiar historial", variant="destructive", command=self._historial_limpiar_busquedas, width=160).pack(side="right", padx=4)

        # Filter bar
        filter_bar = ctk.CTkFrame(frame, fg_color="transparent")
        filter_bar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        filter_bar.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(filter_bar, text="Buscar:", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"]).pack(side="left", padx=(0, 4))
        self.historial_busqueda_search_entry = ctk.CTkEntry(filter_bar, placeholder_text="Filtrar por término de búsqueda...", width=200, font=self.FONTS["body_small"], fg_color=COLORS["bg_card"], border_color=COLORS["border"], text_color=COLORS["text_primary"])
        self.historial_busqueda_search_entry.pack(side="left", padx=4)
        self.historial_busqueda_search_entry.bind("<Return>", lambda e: self._historial_cargar_busquedas())
        ModernButton(filter_bar, text="Aplicar", variant="primary", command=self._historial_cargar_busquedas, width=80).pack(side="left", padx=4)

        self.historial_busquedas_frame = ctk.CTkScrollableFrame(frame, fg_color=COLORS["bg_secondary"], border_width=1, border_color=COLORS["border"], corner_radius=10)
        self.historial_busquedas_frame.grid(row=2, column=0, sticky="nsew")
        self.historial_busquedas_frame.grid_columnconfigure(0, weight=1)
        self._historial_cargar_busquedas()

    def _build_historial_operaciones(self):
        frame = self.historial_tab_frames["operaciones"]
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(2, weight=1)
        
        # Título con gap superior
        ctk.CTkLabel(frame, text="Historial de Operaciones", font=self.FONTS["view_title"], text_color=COLORS["text_primary"]).grid(row=0, column=0, sticky="w", pady=(0, 20))
        
        # Toolbar con filtros y acciones
        toolbar = ctk.CTkFrame(frame, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        toolbar.grid_columnconfigure(0, weight=1)
        
        filtros = ctk.CTkFrame(toolbar, fg_color="transparent")
        filtros.grid(row=0, column=1, sticky="e")
        ctk.CTkLabel(filtros, text="Filtrar:", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"]).pack(side="left", padx=4)
        self.historial_ops_tipo_filtro = ctk.CTkComboBox(filtros, values=["Todas", "scan", "update", "ocr", "rebuild", "validate", "reindex", "clean"], width=140, font=self.FONTS["body_small"], command=lambda _: self._historial_cargar_operaciones())
        self.historial_ops_tipo_filtro.set("Todas")
        self.historial_ops_tipo_filtro.pack(side="left", padx=4)
        # Separador visual
        ctk.CTkFrame(filtros, width=16, fg_color="transparent").pack(side="left")
        ModernButton(filtros, text="📥 Exportar CSV", variant="secondary", command=self._historial_exportar_operaciones, width=140).pack(side="left", padx=4)
        # Separador visual
        ctk.CTkFrame(filtros, width=16, fg_color="transparent").pack(side="left")
        ModernButton(filtros, text="🗑️ Eliminar operaciones", variant="destructive", command=self._historial_limpiar_operaciones, width=160).pack(side="left", padx=4)
        
        self.historial_ops_frame = ctk.CTkScrollableFrame(frame, fg_color=COLORS["bg_secondary"], border_width=1, border_color=COLORS["border"], corner_radius=10)
        self.historial_ops_frame.grid(row=2, column=0, sticky="nsew")
        self.historial_ops_frame.grid_columnconfigure(0, weight=1)
        self._historial_cargar_operaciones()

    # ─── Navegación ───
    def _switch_view(self, view_name: str):
        with operation_log(logger, "navegacion", origen=getattr(self, 'current_view', 'inicio'), destino=view_name):
            # Ocultar todas
            for frame in self._view_frames.values():
                frame.grid_remove()
            # Desactivar botones
            for btn in self._nav_buttons.values():
                btn.set_active(False)
            # Activar
            self._view_frames[view_name].grid(row=0, column=0, sticky="nsew")
            if view_name in self._nav_buttons:
                self._nav_buttons[view_name].set_active(True)
            self.current_view = view_name
            # Cargar datos específicos de la vista
            self._on_view_activated(view_name)

    def _on_view_activated(self, view_name: str):
        if view_name == "inicio":
            self._refresh_engine_status()
        elif view_name == "mantenimiento":
            self._refresh_engine_status()
        elif view_name == "configuracion":
            self._refresh_config()
        elif view_name == "historial":
            self._historial_cargar_conversaciones()
            self._historial_cargar_busquedas()
            self._historial_cargar_operaciones()

    def _show_inicio(self): self._switch_view("inicio")
    def _show_busqueda(self): self._switch_view("busqueda")
    def _show_preguntar(self): self._switch_view("preguntar")
    def _show_procesamiento(self): self._switch_view("procesamiento")
    def _show_mantenimiento(self): self._switch_view("mantenimiento")
    def _show_configuracion(self): self._switch_view("configuracion")
    def _show_historial(self): self._switch_view("historial")

    # ─── Carga inicial ───
    def _load_initial_data(self):
        self._refresh_engine_status()

    # ─── Engine Status ───
    def _refresh_engine_status(self):
        if not self.adapter or self._maintenance_running:
            return
        def do_status():
            try:
                result = self.adapter.get_engine_status()
                self._job_queue.put(("engine_status", result))
            except Exception as e:
                self._job_queue.put(("error", str(e)))
        threading.Thread(target=do_status, daemon=True).start()

    def _display_engine_status(self, result: OperationResult):
        # Limpiar loading y flag independientemente del resultado
        self._engine_status_refreshing = False
        self.maint_engine_status.set_loading(False)
        self.inicio_engine_status.set_loading(False)

        if not result.success or not result.data:
            return
        data = result.data
        # Actualizar tarjetas en Inicio
        for key, label in [("docs", "documents_total"), ("pages", "pages_total"), ("indexed", "pages_with_text"), ("ocr_pending", "pending_ocr_pages")]:
            if key in self.stat_cards and label in data:
                self.stat_cards[key].value_label.configure(text=str(data[label]))
        # Status en sidebar e Inicio
        status_text = f"Docs: {data.get('documents_total', 0)} | Páginas: {data.get('pages_total', 0)} | FTS: {data.get('fts_index_rows', 0)}"
        self.sidebar_status.set_status(status_text, "success")
        self.inicio_engine_status.set_status(f"Motor OK · Proveedor: {data.get('provider_mode', 'mock')}", "success")
        self.maint_engine_status.set_status(f"Motor OK · Proveedor: {data.get('provider_mode', 'mock')}", "success")
        # Config
        self.config_engine_info.configure(text=f"Versión: 1.0 | BD: {data.get('documents_total', 0)} docs")
        # Collection path - usar SettingsService como fuente de verdad (A4)
        coll = self.settings_service.get_collection_root() if self.settings_service else None
        self.config_collection_path.configure(text=str(coll) if coll else "No configurada")

    # ─── Búsqueda ───
    def _on_search(self):
        query = self.search_entry.get().strip()
        if not query or not self.adapter:
            return
        
        with operation_log(logger, "busqueda", query_len=len(query)):
            # Get current index state for history
            index_state = None
            if hasattr(self.adapter, 'repo'):
                index_state = self.adapter.repo.get_index_state()
            elif hasattr(self, 'history_service') and hasattr(self.history_service, 'settings'):
                index_state = self.history_service.settings.get_index_state()
            
            def do_search():
                try:
                    # Usar búsqueda FTS5 simple para "Buscar documentos"
                    result = self.adapter.search_fts(query, limit=20)
                    self._job_queue.put(("search_results", (query, result, index_state)))
                except Exception as e:
                    self._job_queue.put(("error", str(e)))
            threading.Thread(target=do_search, daemon=True).start()
            self.search_empty.grid_remove()
        for w in self.search_results_frame.winfo_children():
            w.grid_remove()
        loading = ctk.CTkLabel(self.search_results_frame, text=f"Buscando: {query}...", font=self.FONTS["body"], text_color=COLORS["text_secondary"])
        loading.grid(row=0, column=0, padx=40, pady=60)

    def _display_search_results(self, data: tuple):
        # Support both old (query, result) and new (query, result, index_state) formats
        if len(data) == 3:
            query, result, index_state = data
        else:
            query, result = data
            index_state = None
        
        for w in self.search_results_frame.winfo_children():
            w.destroy()
        if not result.success:
            ctk.CTkLabel(self.search_results_frame, text=f"Error: {result.message}", font=self.FONTS["body"], text_color=COLORS["error"]).grid(row=0, column=0, padx=40, pady=60)
            
            # Record failed search in history
            if hasattr(self, 'history_service') and self.history_service:
                try:
                    self.history_service.add_search_history(
                        query=query,
                        results_count=0,
                        provider_mode="mock",
                        errors=[result.message],
                        search_type="quick",
                        index_state=index_state
                    )
                except Exception:
                    pass  # Don't break search UX on history errors
            return
        
        # Support both old format (documents) and new FTS format (results)
        docs = result.data.get("documents", result.data.get("results", [])) if result.data else []
        results_count = len(docs)
        doc_ids = [doc.get("document_id", "") for doc in docs] if docs else []
        
        if not docs:
            self.search_empty = EmptyState(self.search_results_frame, icon="🔍", title=f'Sin resultados para "{query}"', message="Prueba con otros términos de búsqueda.")
            self.search_empty.grid(row=0, column=0, sticky="nsew", padx=40, pady=60)
        else:
            for i, doc in enumerate(docs):
                try:
                    self._create_doc_card(self.search_results_frame, doc, i)
                except Exception as e:
                    logger.error(f"Error creando card para doc {i}: {e}")
                    continue
        
        logger.info(f"RESULTADO busqueda: success={result.success} resultados={results_count} query_len={len(query)}")

        # Record successful search in history
        if hasattr(self, 'history_service') and self.history_service:
            try:
                self.history_service.add_search_history(
                    query=query,
                    results_count=results_count,
                    provider_mode="mock",
                    clicked_doc_id=None,
                    search_type="quick",
                    index_state=index_state,
                    doc_ids=doc_ids
                )
            except Exception:
                pass  # Don't break search UX on history errors

    def _clear_search(self):
        self.search_entry.delete(0, "end")
        for w in self.search_results_frame.winfo_children():
            w.destroy()
        self.search_empty = EmptyState(self.search_results_frame, icon="🔍", title="Sin resultados", message="Ingresa un término de búsqueda para encontrar documentos.")
        self.search_empty.grid(row=0, column=0, sticky="nsew", padx=40, pady=60)

    # ─── Preguntar ───
    def _on_ask(self):
        question = self.ask_entry.get("1.0", "end").strip()
        if not question or not self.adapter:
            return
        provider = self.provider_var.get()
        
        with operation_log(logger, "preguntar", question_len=len(question), provider=provider):
            # Create conversation session and save user's question
            if self.history_service:
                try:
                    self._current_conversation_session_id = self.history_service.create_conversation_session(
                        title=question[:80] + ("..." if len(question) > 80 else ""),
                        provider_mode=provider
                    )
                    self.history_service.add_conversation_message(
                        session_id=self._current_conversation_session_id,
                        role="user",
                        content=question,
                        provider_mode=provider
                    )
                except Exception as e:
                    logging.getLogger(__name__).warning(f"Failed to save user question to history: {e}")
                    self._current_conversation_session_id = None
            
            def do_ask():
                try:
                    result = self.adapter.ask_document_question(question, provider=provider)
                    self._job_queue.put(("ask_result", result))
                except Exception as e:
                    self._job_queue.put(("ask_error", str(e)))
            threading.Thread(target=do_ask, daemon=True).start()
            self.btn_ask_submit.set_loading(True)
            self.ask_result.configure(state="normal")
            self.ask_result.delete("1.0", "end")
            self.ask_result.insert("1.0", "Procesando pregunta...")
            self.ask_result.configure(state="disabled")

    def _display_ask_result(self, result: OperationResult):
        self.btn_ask_submit.set_loading(False)
        self.ask_result.configure(state="normal")
        self.ask_result.delete("1.0", "end")
        
        # Limpiar frame de evidencias anterior
        for widget in self.ask_evidence_frame.winfo_children():
            widget.destroy()

        if not result.success:
            # Check if it's an authorization error
            if "autorizado" in result.message.lower() or "autorizado" in result.message.lower():
                self.ask_result.insert("1.0", "⚠ Proveedor API no autorizado.\n\n")
                self.ask_result.insert("end", result.message)
                self.ask_result.insert("end", "\n\n")
                # Add "Configurar API" button
                btn_frame = ctk.CTkFrame(self.ask_result, fg_color="transparent")
                self.ask_result.window_create("end", window=btn_frame)
                ModernButton(
                    btn_frame,
                    text="⚙ Configurar API",
                    variant="primary",
                    command=self._on_configure_ai,
                    width=160
                ).pack(side="left", padx=8)
            else:
                self.ask_result.insert("1.0", f"Error: {result.message}")
        else:
            data = result.data or {}
            answer = data.get("answer", "Sin respuesta")
            evidence = data.get("evidence", [])
            citations = data.get("citations", {})
            provider = data.get("provider", "mock")
            warnings = data.get("warnings", [])

            # Respuesta y avisos en el textbox
            output = [f"Modo: {provider}", "", answer]
            if citations.get("invalid"):
                output.append(""); output.append(f"⚠ Citas inválidas: {', '.join(citations['invalid'])}")
            if warnings:
                output.append(""); output.append("Avisos: " + "; ".join(warnings))
            self.ask_result.insert("1.0", "\n".join(output))
            
            # Evidencias como tarjetas clickeables en el frame scrollable
            if evidence:
                for e in evidence:
                    self._create_evidence_card(self.ask_evidence_frame, e)
        
        # Log result
        data = result.data or {}
        evidence = data.get("evidence", [])
        citations = data.get("citations", {})
        provider = data.get("provider", "mock")
        warnings = data.get("warnings", [])
        logger.info(f"RESULTADO preguntar: success={result.success} evidencia={len(evidence)} citaciones={len(citations) if isinstance(citations, dict) else 'N/A'} avisos={len(warnings)} provider={provider}")

        # Save assistant response to history
        if self.history_service and self._current_conversation_session_id:
            try:
                self.history_service.add_conversation_message(
                    session_id=self._current_conversation_session_id,
                    role="assistant",
                    content=answer if result.success else f"Error: {result.message}",
                    evidence=evidence if result.success else None,
                    citations=citations if result.success else None,
                    provider_mode=provider if result.success else None,
                    warnings=warnings if result.success else None,
                    tokens_used=None
                )
            except Exception as e:
                logging.getLogger(__name__).warning(f"Failed to save assistant response to history: {e}")
        
        self.ask_result.configure(state="disabled")

    def _create_evidence_card(self, parent, evidence: dict):
        """Crea una tarjeta clickeable para una evidencia con efecto hover."""
        eid = evidence.get("id", "?")
        text = evidence.get("text", "")
        refs = evidence.get("refs", [])
        
        # Tomar la primera referencia para la cita principal
        primary_ref = refs[0] if refs else {}
        filename = primary_ref.get("filename", "Desconocido")
        rel_path = primary_ref.get("relative_path", "")
        page_num = primary_ref.get("page_number", "?")
        document_id = primary_ref.get("document_id", "")
        
        # Construir texto de cita
        citation_parts = [filename]
        if rel_path and rel_path != filename:
            citation_parts.append(rel_path)
        citation_parts.append(f"pág. {page_num}")
        citation_text = " | ".join(citation_parts)
        
        card = ModernCard(parent)
        card.grid_columnconfigure(0, weight=1)
        card.grid_columnconfigure(1, weight=0)
        
        # Posicionar la tarjeta en el parent (necesario para que se muestre)
        row = len(parent.winfo_children())
        card.grid(row=row, column=0, sticky="ew", padx=8, pady=4)
        
        # Hacer toda la tarjeta clickeable
        card.bind("<Button-1>", lambda e, doc_id=document_id: self._on_open_evidence_document(doc_id))
        card.bind("<Enter>", lambda e: card.configure(cursor="hand2"))
        card.bind("<Leave>", lambda e: card.configure(cursor=""))
        
        # ID de evidencia
        ctk.CTkLabel(
            card,
            text=f"[{eid}]",
            font=self.FONTS["label"],
            text_color=COLORS["cyan_primary"]
        ).grid(row=0, column=0, padx=(16, 8), pady=(12, 4), sticky="w")
        
        # Cita (archivo | ruta | página)
        ctk.CTkLabel(
            card,
            text=citation_text,
            font=self.FONTS["body_small"],
            text_color=COLORS["text_secondary"],
            anchor="w"
        ).grid(row=0, column=1, padx=(8, 16), pady=(12, 4), sticky="e")
        
        # Fragmento de texto
        ctk.CTkLabel(
            card,
            text=f"«{text[:300]}{'...' if len(text) > 300 else ''}»",
            font=self.FONTS["body"],
            text_color=COLORS["text_primary"],
            anchor="w",
            wraplength=600,
            justify="left"
        ).grid(row=1, column=0, columnspan=2, padx=16, pady=(0, 12), sticky="ew")
        
        # Hacer que las etiquetas internas también sean clickeables
        for child in card.winfo_children():
            child.bind("<Button-1>", lambda e, doc_id=document_id: self._on_open_evidence_document(doc_id))
            child.bind("<Enter>", lambda e: card.configure(cursor="hand2"))
            child.bind("<Leave>", lambda e: card.configure(cursor=""))

    def _on_open_evidence_document(self, document_id: str):
        """Abre el documento PDF correspondiente a una evidencia."""
        if not document_id:
            logger.warning("document_id vacío, no se puede abrir documento")
            return
        self._on_view_document(document_id)

    def _clear_ask(self):
        self.ask_entry.delete("1.0", "end")
        self.ask_result.configure(state="normal")
        self.ask_result.delete("1.0", "end")
        self.ask_result.configure(state="disabled")
        # Limpiar frame de evidencias
        for widget in self.ask_evidence_frame.winfo_children():
            widget.destroy()
        
        historial_logger.info("Vista Preguntar limpiada (entrada, resultado, evidencias)")

    def _display_ask_error(self, error_msg: str):
        """Muestra error de pregunta con botón para configurar API si es error de autorización."""
        self.btn_ask_submit.set_loading(False)
        self.ask_result.configure(state="normal")
        self.ask_result.delete("1.0", "end")
        
        # Limpiar frame de evidencias
        for widget in self.ask_evidence_frame.winfo_children():
            widget.destroy()
        
        if "autorizado" in error_msg.lower() or "autorizado" in error_msg.lower():
            self.ask_result.insert("1.0", "⚠ Proveedor API no autorizado.\n\n")
            self.ask_result.insert("end", error_msg)
            self.ask_result.insert("end", "\n\n")
            # Add "Configurar API" button
            btn_frame = ctk.CTkFrame(self.ask_result, fg_color="transparent")
            self.ask_result.window_create("end", window=btn_frame)
            ModernButton(
                btn_frame,
                text="⚙ Configurar API",
                variant="primary",
                command=self._on_configure_ai,
                width=160
            ).pack(side="left", padx=8)
        else:
            self.ask_result.insert("1.0", f"Error: {error_msg}")
        self.ask_result.configure(state="disabled")

    # ─── Procesamiento ───
    def _on_scan_collection(self):
        self._run_processing("scan_collection", "Escanear Colección", self.adapter.scan_collection)

    def _on_update_collection(self):
        self._run_processing("update_collection", "Actualizar Colección", lambda: self.adapter.update_collection(use_ocr=True))

    def _on_process_ocr(self):
        self._run_processing("process_pending_ocr", "Procesar OCR Pendiente", lambda: self.adapter.process_pending_ocr())

    def _on_rebuild_index(self):
        self._run_processing("rebuild_search_index", "Reconstruir Índice", self.adapter.rebuild_search_index)

    def _run_processing(self, op_key: str, title: str, func):
        with operation_log(logger, "procesamiento", op_key=op_key, title=title):
            if not self.adapter:
                self._show_error("Motor no disponible")
                return
            if self._maintenance_running:
                self._show_error("Operación en curso. Espere a que finalice.")
                return

            # Registrar en historial de operaciones
            op_id = self._generate_operation_id()
            self.history_service.add_operation_history(
                operation_id=op_id,
                operation_type=op_key,
                display_name=title,
                provider_mode="local"
            )
            self.history_service.mark_operation_running(op_id)

            # Deshabilitar botones de procesamiento (el escaneo usa scan_collection)
            self._set_proc_buttons_state("disabled")
            self.proc_progress_card.grid()
            self.proc_progress_bar.set(0.1)
            self.proc_status.configure(text=f"Iniciando {title}...")

            def do_work():
                try:
                    result = func()
                    self._job_queue.put(("processing_result", (op_key, title, result, op_id)))
                except Exception as e:
                    self._job_queue.put(("processing_error", (str(e), op_id)))
            threading.Thread(target=do_work, daemon=True).start()

    def _display_processing_result(self, data: tuple):
        op_key, title, result, op_id = data
        self.proc_progress_bar.set(1.0)
        if result.success:
            self.proc_status.configure(text=f"{title} completado", text_color=COLORS["success"])
            # Añadir a historial en Inicio
            self._add_op_to_history(f"✅ {title}: {result.message}")
            # Marcar operación como completada en BD
            items = result.data.get("summary", {}).get("total_paginas", 0) if result.data else 0
            ocr = result.data.get("summary", {}).get("paginas_ocr", 0) if result.data else 0
            self.history_service.mark_operation_completed(op_id, success=True, result_summary=result.message, items_processed=items, ocr_pages=ocr)
        else:
            self.proc_status.configure(text=f"Error en {title}", text_color=COLORS["error"])
            self._add_op_to_history(f"❌ {title}: {result.message}")
            self.history_service.mark_operation_failed(op_id, "ProcessingError", result.message)
        # Restaurar botones
        self._set_proc_buttons_state("normal")

    def _set_proc_buttons_state(self, state: str):
        """Habilita/deshabilita todos los botones de procesamiento."""
        for btn in self._proc_buttons.values():
            try:
                btn.configure(state=state)
            except Exception:
                pass

    def _add_op_to_history(self, text: str):
        self.inicio_ops_list.configure(state="normal")
        self.inicio_ops_list.insert("1.0", f"[{time.strftime('%H:%M:%S')}] {text}\n")
        self.inicio_ops_list.configure(state="disabled")

    def _generate_operation_id(self) -> str:
        """Genera un ID único para operación."""
        import uuid
        return uuid.uuid4().hex

    # ─── Mantenimiento ───
    def _on_validate_engine(self):
        self._run_maintenance("validate_engine", "Validar Motor", self.adapter.validate_engine)

    def _on_reindex_collection(self):
        self._run_maintenance("reindex_collection", "Reindexar Colección", self.adapter.reindex_collection)

    def _on_cleanup_requested(self):
        with operation_log(logger, "mantenimiento_confirmacion", operacion="clean_derived_data"):
            if self._confirm_cleanup():
                logger.info("LIMPIEZA CONFIRMADA: usuario aceptó limpieza de datos derivados")
                self._run_maintenance("clean_derived_data", "Limpiar Datos Derivados", self.adapter.clean_derived_data)
            else:
                logger.info("LIMPIEZA CANCELADA: usuario rechazó limpieza de datos derivados")

    def _confirm_cleanup(self) -> bool:
        if self._cleanup_confirmation_open or self._closing:
            return False
        self._cleanup_confirmation_open = True
        confirmed = {"value": False}
        dialog = None
        dialog_destroyed = False

        def on_cancel():
            nonlocal dialog_destroyed
            confirmed["value"] = False
            dialog_destroyed = True
            dialog.destroy()

        def on_confirm():
            nonlocal dialog_destroyed
            confirmed["value"] = True
            self._cleanup_auth_token = object()
            dialog_destroyed = True
            dialog.destroy()

        try:
            dialog = ctk.CTkToplevel(self)
            dialog.title("Confirmar limpieza de datos derivados")
            dialog.geometry("520x460")
            dialog.resizable(False, False)
            dialog.transient(self)
            dialog.grab_set()
            dialog.configure(fg_color=COLORS["bg_secondary"])

            dialog.update_idletasks()
            x = self.winfo_x() + (self.winfo_width() // 2) - (dialog.winfo_width() // 2)
            y = self.winfo_y() + (self.winfo_height() // 2) - (dialog.winfo_height() // 2)
            dialog.geometry(f"+{x}+{y}")

            # Contenido con scroll
            scroll = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
            scroll.pack(fill="both", expand=True, padx=20, pady=20)
            scroll.grid_columnconfigure(0, weight=1)

            # Warning header
            warn_frame = ctk.CTkFrame(scroll, fg_color=COLORS["destructive_bg"], corner_radius=8)
            warn_frame.grid(row=0, column=0, sticky="ew", pady=(0, 16))
            warn_frame.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(warn_frame, text="⚠️ OPERACIÓN DESTRUCTIVA", font=self.FONTS["card_title"], text_color=COLORS["error"]).grid(row=0, column=0, padx=16, pady=12)
            ctk.CTkLabel(warn_frame, text="Esta acción no se puede deshacer completamente. Se creará un respaldo antes de proceder.", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], wraplength=440).grid(row=1, column=0, padx=16, pady=(0, 12))

            # Qué se elimina
            del_frame = ModernCard(scroll)
            del_frame.grid(row=1, column=0, sticky="ew", pady=(0, 12))
            del_frame.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(del_frame, text="🗑️ Se ELIMINARÁ permanentemente:", font=self.FONTS["label"], text_color=COLORS["error"]).grid(row=0, column=0, padx=16, pady=(12, 8), sticky="w")
            for item in [
                "Textos extraídos de las páginas (extracción digital + OCR)",
                "Metadatos de extracción/OCR (método, calidad, motor, idioma, versión)",
                "Índice de búsqueda FTS5 completo",
                "Artefactos marcados como 'derived'"
            ]:
                ctk.CTkLabel(del_frame, text=f"  • {item}", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], anchor="w").grid(sticky="w", padx=24, pady=2)

            # Qué se conserva
            keep_frame = ModernCard(scroll)
            keep_frame.grid(row=2, column=0, sticky="ew", pady=(0, 12))
            keep_frame.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(keep_frame, text="✅ Se CONSERVARÁ:", font=self.FONTS["label"], text_color=COLORS["success"]).grid(row=0, column=0, padx=16, pady=(12, 8), sticky="w")
            for item in [
                "Documentos originales y archivos PDF (solo lectura)",
                "Estructura de páginas, relaciones y claves foráneas",
                "Historial de procesamiento, configuración y perfiles"
            ]:
                ctk.CTkLabel(keep_frame, text=f"  • {item}", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], anchor="w").grid(sticky="w", padx=24, pady=2)

            # Seguridad
            sec_frame = ModernCard(scroll)
            sec_frame.grid(row=3, column=0, sticky="ew", pady=(0, 12))
            sec_frame.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(sec_frame, text="🔒 Mecanismo de seguridad:", font=self.FONTS["label"], text_color=COLORS["cyan_primary"]).grid(row=0, column=0, padx=16, pady=(12, 8), sticky="w")
            for item in [
                "Respaldo verificado ANTES de cualquier modificación (SQLite Backup API + integrity_check)",
                "Si hay error: restauración automática desde el respaldo verificado",
                "Respaldo solo se elimina tras confirmar éxito + verificación post-commit",
                "Operación puede tardar varios minutos según tamaño de la BD"
            ]:
                ctk.CTkLabel(sec_frame, text=f"  • {item}", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], anchor="w").grid(sticky="w", padx=24, pady=2)

            # Pregunta final
            ctk.CTkLabel(scroll, text="¿Desea continuar con la limpieza?", font=self.FONTS["body"], text_color=COLORS["text_primary"]).grid(row=4, column=0, pady=(16, 8))

            # Botones
            btn_frame = ctk.CTkFrame(scroll, fg_color="transparent")
            btn_frame.grid(row=5, column=0, pady=(0, 12))
            ModernButton(btn_frame, text="Cancelar", variant="ghost", width=140, command=on_cancel).pack(side="left", padx=8)
            ModernButton(btn_frame, text="Confirmar limpieza", variant="destructive", width=180, command=on_confirm).pack(side="left", padx=8)

            dialog.bind("<Return>", lambda e: on_confirm())
            dialog.bind("<Escape>", lambda e: on_cancel())
            dialog.protocol("WM_DELETE_WINDOW", on_cancel)

            self.wait_window(dialog)
        finally:
            self._cleanup_confirmation_open = False
            if dialog is not None and not dialog_destroyed:
                try:
                    dialog.grab_release()
                    dialog.destroy()
                except Exception as e:
                    logging.getLogger(__name__).warning("no se pudo cerrar el diálogo: %s", e)
        return confirmed["value"]

    def _on_refresh_engine_status(self):
        """Solicita actualización manual del estado del motor con feedback visual."""
        if not self.adapter or self._maintenance_running or self._engine_status_refreshing:
            return
        self._engine_status_refreshing = True
        # Activar loading en indicadores de estado
        self.maint_engine_status.set_loading(True)
        self.inicio_engine_status.set_loading(True)
        self.sidebar_status.set_status("Actualizando estado del motor...", "processing")
        # Lanzar refresh
        self._refresh_engine_status()

    def _run_maintenance(self, operation: str, display_name: str, op_func):
        with operation_log(logger, "mantenimiento", operation=operation, display_name=display_name):
            if self._closing:
                return
            if not self.adapter:
                self._show_error("Motor documental no disponible")
                return
            if self._operation_running:
                self._show_error("Operación en curso. Espere a que finalice.")
                return

            # Para clean_derived_data, exigir autorización
            if operation == "clean_derived_data":
                if self._cleanup_auth_token is None:
                    self._show_error("Limpieza no autorizada: falta confirmación del usuario.")
                    return
                self._cleanup_auth_token = None  # Consumo: no reutilizable

            # Token de operación
            self._operation_token += 1
            self._current_operation_token = self._operation_token
            self._operation_running = True
            self._maintenance_running = True  # Alias para compatibilidad con tests
            self._worker_finished_event.clear()
            self._outcome_communicated = False

            # Inyectar evento de cancelación en el adapter (RA-01)
            cancel_event = self.__dict__.get('_shutdown_cancel_event')
            if self.adapter and hasattr(self.adapter, 'set_cancel_event'):
                self.adapter.set_cancel_event(cancel_event)

            # Deshabilitar botones de mantenimiento
            for attr in _MAINT_BUTTON_NAMES:
                btn = getattr(self, attr, None)
                if btn:
                    btn.configure(state="disabled")

            op_token = self._current_operation_token
            # Registrar en historial de operaciones
            op_id = self._generate_operation_id()
            self.history_service.add_operation_history(
                operation_id=op_id,
                operation_type=operation,
                display_name=display_name,
                provider_mode="local"
            )
            self.history_service.mark_operation_running(op_id)

            self.maint_progress.set(0.1)
            self.maintenance_result.configure(state="normal")
            self.maintenance_result.delete("1.0", "end")
            self.maintenance_result.insert("1.0", f"Ejecutando {display_name}...")
            self.maintenance_result.configure(state="disabled")

            def do_maintenance():
                # Verificar cancelación antes de iniciar (Grupo 5) - usar __dict__ para evitar recursión en Tk
                cancel_event = self.__dict__.get('_shutdown_cancel_event')
                if cancel_event is not None and cancel_event.is_set():
                    self.history_service.mark_operation_failed(op_id, "Cancelled", "Operación cancelada")
                    return
                try:
                    result = op_func()
                    # Verificar cancelación después de la operación
                    cancel_event = self.__dict__.get('_shutdown_cancel_event')
                    if cancel_event is not None and cancel_event.is_set():
                        self.history_service.mark_operation_failed(op_id, "Cancelled", "Operación cancelada")
                        return
                    if not self._closing:
                        try:
                            self._job_queue.put_nowait(("maintenance_result", (operation, display_name, result, op_id)))
                            self._outcome_communicated = True
                        except queue.Full:
                            pass
                except Exception as e:
                    if not self._closing:
                        try:
                            self._job_queue.put_nowait(("error", (str(e), op_id)))
                            self._outcome_communicated = True
                        except queue.Full:
                            pass
                finally:
                    # Limpiar evento de cancelación en el adapter (RA-01)
                    if self.adapter and hasattr(self.adapter, 'set_cancel_event'):
                        self.adapter.set_cancel_event(None)
                    if self._last_completed_token is None or op_token > self._last_completed_token:
                        self._last_completed_token = op_token
                    self._worker_finished_event.set()
                    try:
                        self._job_queue.put_nowait(("worker_finished", (operation, op_token)))
                    except queue.Full:
                        pass

            try:
                self._maintenance_thread = threading.Thread(target=do_maintenance, daemon=True)
                self._maintenance_thread.start()
            except Exception as e:
                self._operation_running = False
                self._maintenance_running = False
                self._maintenance_thread = None
                self._reset_maintenance_buttons()
                self._show_error(f"Error al iniciar operacion: {e}")

    def _reset_maintenance_buttons(self):
        self._operation_running = False
        self._maintenance_running = False
        for attr in _MAINT_BUTTON_NAMES:
            btn = getattr(self, attr, None)
            if btn:
                btn.configure(state="normal")

    def _display_maintenance_result(self, data: tuple):
        operation, display_name, result, op_id = data
        try:
            self.maintenance_result.configure(state="normal")
            self.maintenance_result.delete("1.0", "end")

            if operation == "clean_derived_data":
                self._display_cleanup_result(result)
            else:
                self._display_generic_maintenance_result(display_name, result)

            # Marcar operación en historial
            if result.success:
                items = result.data.get("summary", {}).get("total_paginas", 0) if result.data else 0
                ocr = result.data.get("summary", {}).get("paginas_ocr", 0) if result.data else 0
                self.history_service.mark_operation_completed(op_id, success=True, result_summary=result.message, items_processed=items, ocr_pages=ocr)
            else:
                self.history_service.mark_operation_failed(op_id, result.error or "MaintenanceError", result.message)
        finally:
            self._reset_maintenance_buttons()
            self.maint_progress.set(1.0 if result.success else 0)

    def _display_generic_maintenance_result(self, display_name: str, result: OperationResult):
        if not result.success:
            output = [f"Operación: {display_name}", f"Estado: Error", "", f"Mensaje: {result.message}"]
            if result.error:
                output.append(f"Código: {result.error}")
            self.maintenance_result.insert("1.0", "\n".join(output))
            self.maintenance_result.configure(state="disabled")
            return

        res_data = result.data or {}
        output = [f"Operación: {display_name}", f"Estado: Éxito", ""]

        if "integrity_sqlite" in res_data:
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

        elif "fts_reindexed" in res_data:
            output.append("Reindexación completada:")
            output.append(f"  Documentos reextraídos: {res_data.get('documents_reextracted', 0)}")
            output.append(f"  FTS5 rebuild: {res_data.get('fts_reindexed', 'N/A')}")
            output.append(f"  OCR procesado: {res_data.get('ocr_pages_processed', 'N/A')}")
            output.append(f"  Validación: {res_data.get('validation', 'N/A')}")

        self.maintenance_result.insert("1.0", "\n".join(output))
        self.maintenance_result.configure(state="disabled")

    def _display_cleanup_result(self, result: OperationResult):
        """Presentación correcta de CleanupReportDTO."""
        self.maintenance_result.configure(state="normal")
        self.maintenance_result.delete("1.0", "end")

        if not result.success:
            if result.data:
                dto = result.data
                items = dto.get("items_removed", 0)
                backup_avail = dto.get("backup_available", False)
                restore_possible = dto.get("restoration_possible", False)
                errors = dto.get("errors", [])

                output = [f"Operación: clean_derived_data", f"Estado: Fallo", ""]
                output.append(f"Mensaje: {result.message}")

                if backup_avail:
                    output.append("")
                    output.append("⚠ Respaldo válido conservado para eventual recuperación.")
                    output.append(f"  Respaldo disponible: Sí")
                    output.append(f"  Restauración posible: Sí")
                else:
                    output.append("")
                    output.append("✗ No hay respaldo válido disponible.")
                    output.append(f"  Respaldo disponible: No")
                    output.append(f"  Restauración posible: No")

                if items > 0:
                    output.append(f"  Elementos eliminados (persistentes): {items}")
                else:
                    output.append(f"  Elementos eliminados: 0 (operación revertida)")

                if errors:
                    output.append("")
                    output.append("Errores registrados:")
                    for err in errors:
                        output.append(f"  - {err}")

                if result.error:
                    output.append("")
                    output.append(f"Código de error: {result.error}")

                self.maintenance_result.insert("1.0", "\n".join(output))
            else:
                output = [
                    f"Operación: clean_derived_data",
                    f"Estado: Fallo",
                    "",
                    f"Mensaje: {result.message}",
                ]
                if result.error:
                    output.append(f"Código: {result.error}")
                output.append("")
                output.append("No hay información estructurada sobre el estado del respaldo.")
                self.maintenance_result.insert("1.0", "\n".join(output))

            self.maintenance_result.configure(state="disabled")
            return

        # Éxito
        dto = result.data or {}
        items = dto.get("items_removed", 0)
        backup_avail = dto.get("backup_available", False)
        restore_possible = dto.get("restoration_possible", False)
        errors = dto.get("errors", [])
        warnings = dto.get("warnings", [])

        if items == 0 and not errors and not warnings:
            output = [
                f"Operación: clean_derived_data",
                f"Estado: Éxito",
                "",
                "La base de datos no contenía datos derivados que requirieran limpieza.",
            ]
        else:
            output = [
                f"Operación: clean_derived_data",
                f"Estado: Éxito",
                "",
                f"Limpieza completada. Elementos eliminados: {items}.",
            ]

        # Mostrar warnings si existen (ej. cancelación post-commit CP3)
        if warnings:
            output.append("")
            output.append("Avisos:")
            for w in warnings:
                output.append(f"  - {w}")

        if backup_avail:
            output.append("")
            output.append("⚠ Respaldo conservado (error al eliminar temporales o cancelación post-commit).")
            output.append(f"  Respaldo disponible: Sí")
            output.append(f"  Restauración posible: Sí")
            if errors:
                output.append("  Errores de limpieza de temporales:")
                for err in errors:
                    output.append(f"    - {err}")
        else:
            output.append("")
            output.append("Respaldo eliminado tras verificación exitosa.")
            output.append(f"  Respaldo disponible: No")
            output.append(f"  Restauración posible: No")
            if errors:
                output.append("  Errores registrados:")
                for err in errors:
                    output.append(f"    - {err}")

        self.maintenance_result.insert("1.0", "\n".join(output))
        self.maintenance_result.configure(state="disabled")

    # ─── Configuración ───
    def _refresh_config(self):
        with operation_log(logger, "config_refresh"):
            self._refresh_engine_status()
            # Leer modo de proveedor actual de la fuente de verdad (settings_service)
            if self.settings_service and self.adapter:
                provider_mode = self.adapter.provider_mode if self.adapter else "mock"
                # Actualizar label de Configuración
                if hasattr(self, 'config_engine_info'):
                    self.config_engine_info.configure(text=f"Versión: 1.0 | BD: {self.settings_service.get_collection_root() or 'No configurada'}")
            if hasattr(self, 'provider_var'):
                self.provider_var.set(provider_mode)

    def _on_select_collection(self):
        with operation_log(logger, "config_seleccion_coleccion"):
            # Usar tkinter filedialog con el root existente (evita conflictos con CustomTkinter)
            from tkinter import filedialog
            # Usar self (ventana principal CTk) como parent - funciona en modo frozen y normal
            path = filedialog.askdirectory(title="Seleccionar carpeta de colección", parent=self)
            if path and self.settings_service:
                # Guardar vía SettingsService (A3, A4)
                self.settings_service.set_collection_root(Path(path))
                self._refresh_engine_status()
                logger.info(f"Colección configurada: {path}")
                self._show_info(f"Colección configurada: {path}")

    def _on_configure_ai(self):
        """Diálogo funcional para configurar proveedor de IA (A7) con autorización explícita (A9)."""
        with operation_log(logger, "config_ai_dialog", accion="abrir"):
            if not self.settings_service or not self.credential_service:
                self._show_error("Servicios no disponibles")
                return
        
        dialog = ctk.CTkToplevel(self)
        dialog.title("Configurar Proveedor de IA")
        dialog.geometry("520x550")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()
        dialog.configure(fg_color=COLORS["bg_secondary"])
        
        # Centrar
        dialog.update_idletasks()
        x = self.winfo_x() + (self.winfo_width() // 2) - (dialog.winfo_width() // 2)
        y = self.winfo_y() + (self.winfo_height() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")
        
        scroll = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=20, pady=20)
        scroll.grid_columnconfigure(0, weight=1)
        
        # Proveedor actual
        current_provider = self.adapter.provider_mode if self.adapter else "mock"
        ctk.CTkLabel(scroll, text="Proveedor actual:", font=self.FONTS["label"], text_color=COLORS["text_secondary"]).grid(row=0, column=0, sticky="w", pady=(0, 4))
        
        provider_var = ctk.StringVar(value=current_provider)
        provider_combo = ctk.CTkComboBox(
            scroll, values=["mock", "api"], variable=provider_var,
            width=200, height=32, font=self.FONTS["body"],
            fg_color=COLORS["bg_card"], border_color=COLORS["border"],
            button_color=COLORS["cyan_primary"], button_hover_color=COLORS["cyan_secondary"],
            dropdown_fg_color=COLORS["bg_card"], dropdown_hover_color=COLORS["bg_card_hover"],
            text_color=COLORS["text_primary"]
        )
        provider_combo.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        
        # Parámetros API (solo visibles si api)
        api_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        api_frame.grid(row=2, column=0, sticky="ew", pady=(0, 16))
        api_frame.grid_columnconfigure(1, weight=1)
        
        ctk.CTkLabel(api_frame, text="Base URL:", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"]).grid(row=0, column=0, sticky="w", padx=(0, 8))
        base_url_var = ctk.StringVar(value=os.getenv("TCDA_AI_BASE_URL", "https://api.openai.com/v1"))
        base_url_entry = ctk.CTkEntry(api_frame, textvariable=base_url_var, font=self.FONTS["body"], fg_color=COLORS["bg_card"], border_color=COLORS["border"])
        base_url_entry.grid(row=0, column=1, sticky="ew", pady=4)
        
        ctk.CTkLabel(api_frame, text="Modelo:", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"]).grid(row=1, column=0, sticky="w", padx=(0, 8))
        model_var = ctk.StringVar(value=os.getenv("TCDA_AI_MODEL", "gpt-4o-mini"))
        model_entry = ctk.CTkEntry(api_frame, textvariable=model_var, font=self.FONTS["body"], fg_color=COLORS["bg_card"], border_color=COLORS["border"])
        model_entry.grid(row=1, column=1, sticky="ew", pady=4)
        
        ctk.CTkLabel(api_frame, text="API Key:", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"]).grid(row=2, column=0, sticky="w", padx=(0, 8))
        api_key_var = ctk.StringVar()
        api_key_entry = ctk.CTkEntry(api_frame, textvariable=api_key_var, font=self.FONTS["body"], fg_color=COLORS["bg_card"], border_color=COLORS["border"], show="*")
        api_key_entry.grid(row=2, column=1, sticky="ew", pady=4)
        
        # Mostrar/ocultar API frame según proveedor
        def on_provider_change(*_):
            with operation_log(logger, "config_ai_dialog", accion="cambiar_proveedor", proveedor=provider_var.get()):
                if provider_var.get() == "api":
                    api_frame.grid()
                else:
                    api_frame.grid_remove()
        provider_var.trace_add("write", on_provider_change)
        on_provider_change()
        
        # Guardar API key existente si hay
        existing_key = self.credential_service.get_api_key("api")
        if existing_key:
            logger.debug("config_ai_dialog: API key presente en Credential Manager")
            api_key_var.set("*" * len(existing_key))
        else:
            logger.debug("config_ai_dialog: Sin API key en Credential Manager")
        
        # --- Sección de Autorización Explícita (A9) ---
        auth_frame = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], border_width=1, border_color=COLORS["border"], corner_radius=8)
        auth_frame.grid(row=3, column=0, sticky="ew", pady=(0, 16))
        auth_frame.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(auth_frame, text="🔐 Autorización del Proveedor API", font=self.FONTS["label"], text_color=COLORS["cyan_primary"]).grid(row=0, column=0, padx=16, pady=(12, 4), sticky="w")
        ctk.CTkLabel(auth_frame, text="La autorización es independiente de la configuración de credenciales.\nSe requiere consentimiento explícito para usar el proveedor API.", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], wraplength=440, justify="left").grid(row=1, column=0, padx=16, pady=(0, 12), sticky="w")
        
        # Estado de autorización
        auth_status_var = ctk.StringVar()
        auth_status_label = ctk.CTkLabel(auth_frame, textvariable=auth_status_var, font=self.FONTS["body"], text_color=COLORS["text_secondary"])
        auth_status_label.grid(row=2, column=0, padx=16, pady=(0, 8), sticky="w")
        
        def refresh_auth_status():
            authorized = self.settings_service.is_ai_provider_authorized() if self.settings_service else False
            has_key = bool(self.credential_service.get_api_key("api")) if self.credential_service else False
            if authorized:
                auth_status_var.set(f"✅ Autorizado · Key en Credential Manager: {'Sí' if has_key else 'No'}")
                auth_status_label.configure(text_color=COLORS["success"])
            else:
                auth_status_var.set(f"❌ No autorizado · Key en Credential Manager: {'Sí' if has_key else 'No'}")
                auth_status_label.configure(text_color=COLORS["warning"])
        
        # Botones de autorización
        auth_btn_frame = ctk.CTkFrame(auth_frame, fg_color="transparent")
        auth_btn_frame.grid(row=3, column=0, padx=16, pady=(0, 12), sticky="ew")
        auth_btn_frame.grid_columnconfigure((0, 1), weight=1)
        
        def authorize_api():
            with operation_log(logger, "config_ai_dialog", accion="autorizar", proveedor="api"):
                if not self.credential_service or not self.credential_service.get_api_key("api"):
                    status_label.configure(text="Primero configure y guarde la API Key", text_color=COLORS["error"])
                    return
                if self.settings_service.set_ai_provider_authorized(True):
                    logger.info("config_ai_dialog: Proveedor API autorizado exitosamente")
                    refresh_auth_status()
                    status_label.configure(text="Proveedor API autorizado explícitamente", text_color=COLORS["success"])
                else:
                    logger.error("config_ai_dialog: Error al autorizar proveedor API")
                    status_label.configure(text="Error al autorizar", text_color=COLORS["error"])
        
        def revoke_authorization():
            with operation_log(logger, "config_ai_dialog", accion="revocar", proveedor="api"):
                if self.settings_service.revoke_ai_provider_authorization():
                    logger.info("config_ai_dialog: Autorización de proveedor API revocada")
                    refresh_auth_status()
                    status_label.configure(text="Autorización revocada", text_color=COLORS["warning"])
                else:
                    logger.error("config_ai_dialog: Error al revocar autorización")
                    status_label.configure(text="Error al revocar autorización", text_color=COLORS["error"])
        
        def on_authorize_click():
            authorize_api()
            # Actualizar adapter si está en modo api
            if self.adapter and provider_var.get() == "api":
                # La autorización se verifica en _is_api_authorized() via settings_service
                pass
        
        def on_revoke_click():
            revoke_authorization()
            if self.adapter:
                # Forzar modo mock si se revoca autorización
                pass
        
        authorize_btn = ModernButton(auth_btn_frame, text="✅ Autorizar API", variant="success", command=on_authorize_click)
        authorize_btn.grid(row=0, column=0, padx=4, sticky="ew")
        
        revoke_btn = ModernButton(auth_btn_frame, text="❌ Revocar", variant="destructive", command=on_revoke_click)
        revoke_btn.grid(row=0, column=1, padx=4, sticky="ew")
        
        def update_auth_buttons():
            authorized = self.settings_service.is_ai_provider_authorized() if self.settings_service else False
            has_key = bool(self.credential_service.get_api_key("api")) if self.credential_service else False
            if authorized:
                authorize_btn.configure(state="disabled")
                revoke_btn.configure(state="normal")
            else:
                authorize_btn.configure(state="normal" if has_key else "disabled")
                revoke_btn.configure(state="disabled")
        
        def on_provider_change(*_):
            if provider_var.get() == "api":
                api_frame.grid()
                auth_frame.grid()
            else:
                api_frame.grid_remove()
                auth_frame.grid_remove()
            update_auth_buttons()
        
        provider_var.trace_add("write", on_provider_change)
        on_provider_change()
        
        # Guardar API key existente si hay
        existing_key = self.credential_service.get_api_key("api")
        if existing_key:
            api_key_var.set("*" * len(existing_key))
        
        refresh_auth_status()
        update_auth_buttons()
        
        # Status
        status_label = ctk.CTkLabel(scroll, text="", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"])
        status_label.grid(row=4, column=0, pady=(8, 16))
        
        def save_config():
            provider = provider_var.get()
            base_url = base_url_var.get().strip()
            model = model_var.get().strip()
            api_key = api_key_var.get().strip()
            
            with operation_log(logger, "config_ai_dialog", accion="guardar", proveedor=provider, base_url=base_url, modelo=model, key_presente=bool(api_key and api_key != "*" * len(api_key))):
                if provider == "api":
                    if not base_url or not model:
                        status_label.configure(text="Base URL y modelo son requeridos para API", text_color=COLORS["error"])
                        return
                    # Guardar parámetros no secretos en env
                    os.environ["TCDA_AI_PROVIDER"] = "api"
                    os.environ["TCDA_AI_BASE_URL"] = base_url
                    os.environ["TCDA_AI_MODEL"] = model
                    # Guardar API key en Credential Manager (A8)
                    if api_key and api_key != "*" * len(api_key):
                        if not self.credential_service.set_api_key("api", api_key):
                            logger.error("config_ai_dialog: Error guardando API key en Credential Manager")
                            status_label.configure(text="Error guardando API key en Credential Manager", text_color=COLORS["error"])
                            return
                        logger.info("config_ai_dialog: API key guardada en Credential Manager")
                    # Actualizar adapter
                    if self.adapter:
                        self.adapter.provider_mode = "api"
                else:
                    os.environ["TCDA_AI_PROVIDER"] = "mock"
                    if self.adapter:
                        self.adapter.provider_mode = "mock"
                
                # Guardar proveedor en SettingsService
                providers = self.settings_service.get_all_providers()
                provider_id = "api" if provider == "api" else "mock"
                if not any(p.get("id") == provider_id for p in providers):
                    self.settings_service.save_provider(provider_id, provider.capitalize(), base_url, model)
                
                # Refrescar UI
                self._refresh_engine_status()
                logger.info("config_ai_dialog: Configuración guardada exitosamente", extra={"proveedor": provider})
                status_label.configure(text="Configuración guardada", text_color=COLORS["success"])
                dialog.after(1500, dialog.destroy)
        
        btn_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        btn_frame.grid(row=5, column=0, pady=(0, 12))
        ModernButton(btn_frame, text="Cancelar", variant="ghost", width=140, command=dialog.destroy).pack(side="left", padx=8)
        ModernButton(btn_frame, text="Guardar", variant="primary", width=140, command=save_config).pack(side="left", padx=8)
        
        dialog.bind("<Escape>", lambda e: dialog.destroy())
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        self.wait_window(dialog)

    # ─── Job Queue Processing ───
    def _process_job_queue(self):
        if self._closing:
            worker_finished_detected = False
            while True:
                try:
                    msg_type, data = self._job_queue.get_nowait()
                except queue.Empty:
                    break
                try:
                    if msg_type == "maintenance_result":
                        if not self._shutdown_started and not self._shutdown_completed:
                            self._display_maintenance_result(data)
                    elif msg_type == "error":
                        if not self._shutdown_started and not self._shutdown_completed:
                            self._show_error(data)
                    elif msg_type == "worker_finished":
                        worker_finished_detected = True
                        self._shutdown_pending = False
                        self._do_shutdown()
                except Exception as e:
                    if not self._shutdown_started and not self._shutdown_completed:
                        self._show_error(f"Error en cierre: {e}")

            if not worker_finished_detected and self._worker_finished_event.is_set():
                worker_finished_detected = True
                self._shutdown_pending = False
                self._do_shutdown()

            if not self._shutdown_completed:
                if self._shutdown_deadline is not None and time.monotonic() >= self._shutdown_deadline:
                    self._abort_shutdown_timeout()
                else:
                    try:
                        self.after(100, self._process_job_queue)
                    except Exception as e:
                        logging.getLogger(__name__).error("polling cierre falló: %s", e)
            return

        try:
            while True:
                try:
                    msg_type, data = self._job_queue.get_nowait()
                except queue.Empty:
                    break
                logger.debug(f"COLA: msg_type={msg_type}")
                try:
                    if msg_type == "search_results":
                        self._display_search_results(data)
                    elif msg_type == "ask_result":
                        self._display_ask_result(data)
                    elif msg_type == "ask_error":
                        self._display_ask_error(data)
                    elif msg_type == "ask_historical_result":
                        self._display_ask_historical_result(data)
                    elif msg_type == "ask_historical_error":
                        self._display_ask_historical_error(data)
                    elif msg_type == "maintenance_result":
                        self._display_maintenance_result(data)
                    elif msg_type == "engine_status":
                        self._display_engine_status(data)
                    elif msg_type == "processing_result":
                        self._display_processing_result(data)
                    elif msg_type == "processing_error":
                        # Error en procesamiento: restaurar botones y mostrar error
                        self._set_proc_buttons_state("normal")
                        error_msg, op_id = data if isinstance(data, tuple) else (str(data), None)
                        if op_id:
                            self.history_service.mark_operation_failed(op_id, "ProcessingError", error_msg)
                        self._show_error(error_msg)
                    elif msg_type == "error":
                        # Si estábamos refrescando estado del motor, limpiar loading
                        if self._engine_status_refreshing:
                            self._engine_status_refreshing = False
                            self.maint_engine_status.set_loading(False)
                            self.inicio_engine_status.set_loading(False)
                        error_msg, op_id = data if isinstance(data, tuple) else (str(data), None)
                        if op_id:
                            self.history_service.mark_operation_failed(op_id, "MaintenanceError", error_msg)
                        self._show_error(error_msg)
                    elif msg_type == "worker_finished":
                        if isinstance(data, tuple) and len(data) == 2:
                            _op, token = data
                            if token != self._current_operation_token:
                                pass
                            elif self._maintenance_running:
                                self._reset_maintenance_buttons()
                                if self._shutdown_pending:
                                    self._shutdown_pending = False
                                    self._do_shutdown()
                        elif self._maintenance_running:
                            self._reset_maintenance_buttons()
                            if self._shutdown_pending:
                                self._shutdown_pending = False
                                self._do_shutdown()
                    elif msg_type == "job_progress":
                        self.maint_progress.set(data.get("progress", 0))
                except Exception as e:
                    logger.error(f"Error procesando mensaje de cola: {e}", exc_info=True)
                    self._show_error(f"Error procesando mensaje: {e}")

            # Fallback por evento
            if (self._maintenance_running
                    and self._worker_finished_event.is_set()
                    and self._last_completed_token is not None
                    and self._last_completed_token == self._current_operation_token):
                self._reset_maintenance_buttons()
                if self._shutdown_pending:
                    self._shutdown_pending = False
                    self._do_shutdown()
                if not self._outcome_communicated:
                    self._show_error("No se pudo comunicar el resultado. Estado restablecido.")
        finally:
            if not self._closing:
                self.after(100, self._process_job_queue)

    def _show_error(self, message: str):
        # Evitar recursión infinita si el logging falla
        try:
            self.sidebar_status.set_status(f"Error: {message}", "error")
        except Exception:
            pass
        # Log a ERROR con operation_id del contexto
        try:
            op_id = get_operation_id() or "-"
            logger.error(f"ERROR_UI: operation_id={op_id} mensaje={message}")
        except Exception:
            pass
        # Log sin usar el logger que podría causar recursión
        try:
            import sys
            sys.stderr.write(f"ERROR: {message}\n")
        except Exception:
            pass

    def _show_info(self, message: str):
        """Muestra mensaje informativo en la barra de estado (nivel INFO)."""
        try:
            self.sidebar_status.set_status(message, "success")
        except Exception:
            pass
        try:
            op_id = get_operation_id() or "-"
            logger.info(f"INFO_UI: operation_id={op_id} mensaje={message}")
        except Exception:
            pass

    def report_callback_exception(self, exc, val, tb):
        """Manejador global de excepciones en callbacks de Tkinter.
        Evita que la aplicación se cierre por errores no controlados en callbacks.
        """
        logger.error("Excepción no controlada en un callback de Tk",
                     exc_info=(exc, val, tb))
        try:
            self._show_error(f"{exc.__name__}: {val}")
        except Exception:
            pass

    # ─── Cierre Coordinado ───
    def on_closing(self):
        with operation_log(logger, "cierre", maintenance_running=self._maintenance_running):
            self._closing = True
            # Señal de cancelación cooperativa para workers (Grupo 5)
            cancel_event = self.__dict__.get('_shutdown_cancel_event')
            if cancel_event is not None:
                cancel_event.set()
            if self._shutdown_deadline is None:
                self._shutdown_deadline = time.monotonic() + self._SHUTDOWN_TIMEOUT_S
            if self._maintenance_running:
                self._shutdown_pending = True
                self.sidebar_status.set_status("Finalizando operación...", "warning")
                return
            self._do_shutdown()

    def _do_shutdown(self):
        if self._shutdown_completed:
            return
        self._shutdown_started = True
        logger.info(f"CIERRE: iniciado shutdown_started={self._shutdown_started} maintenance_running={self._maintenance_running}")
        try:
            self._schedule_shutdown_retry_if_needed()
        except Exception:
            self._finalize_shutdown()

    def _schedule_shutdown_retry_if_needed(self):
        if self._shutdown_retry_pending:
            return
        if self._maintenance_thread is not None and self._maintenance_thread.is_alive():
            if self._shutdown_deadline is not None and time.monotonic() >= self._shutdown_deadline:
                self._abort_shutdown_timeout()
                return
            self._shutdown_retry_pending = True
            try:
                self.after(50, self._on_shutdown_retry)
            except Exception as e:
                self._shutdown_retry_pending = False
                self._shutdown_retry_error = e
                logger.error(f"retry shutdown falló: {e}")
            return
        self._finalize_shutdown()

    def _on_shutdown_retry(self):
        self._shutdown_retry_pending = False
        try:
            self._schedule_shutdown_retry_if_needed()
        except Exception:
            self._finalize_shutdown()

    def _abort_shutdown_timeout(self):
        """Grupo 5: timeout con cancelación cooperativa.
        
        Señala cancelación, espera un breve grace period y luego
        fuerza el cierre sin llamar adapter.close() si el worker
        no respondió a la señal de cancelación.
        """
        if self._shutdown_completed or self._shutdown_timed_out:
            return
        self._shutdown_timed_out = True
        self._shutdown_completed = True
        self._adapter_close_failed = True
        self._adapter_close_error = TimeoutError(
            "el worker no terminó antes del plazo de cierre")
        # Grace period: el worker puede estar limpiando
        try:
            if self._maintenance_thread is not None and self._maintenance_thread.is_alive():
                self._maintenance_thread.join(timeout=2.0)
        except Exception:
            pass
        try:
            self._show_error(
                "Cierre abortado: el worker no terminó a tiempo; recursos no liberados.")
        except Exception:
            pass
        try:
            self.destroy()
        except Exception as e:
            logging.getLogger(__name__).error("destroy() tras timeout falló: %s", e)

    def _finalize_shutdown(self):
        if self._shutdown_completed:
            return
        # Esperar a que el worker termine (con timeout para no bloquear GUI)
        if self._maintenance_thread is not None and self._maintenance_thread.is_alive():
            try:
                self._maintenance_thread.join(timeout=5.0)
            except Exception:
                pass
            # Si sigue vivo tras el join, no cerrar adapter (evitar corrupción)
            if self._maintenance_thread.is_alive():
                try:
                    self._schedule_shutdown_retry_if_needed()
                except Exception as e:
                    logging.getLogger(__name__).error("re-derivar shutdown falló: %s", e)
                return

        self._shutdown_completed = True
        close_ok = True
        if self.adapter:
            try:
                self.adapter.close()
            except Exception as e:
                close_ok = False
                self._adapter_close_failed = True
                self._adapter_close_error = e
                logging.getLogger(__name__).error("adapter.close() falló: %s", e)
        if not close_ok:
            try:
                self.sidebar_status.set_status(
                    "Error: No se pudieron liberar todos los recursos al cerrar.", "error")
            except Exception:
                pass
        self._maintenance_thread = None
        try:
            self.destroy()
        except Exception as e:
            logging.getLogger(__name__).error("destroy() falló: %s", e)

    # ============================================================
    # HISTORIAL — Event Handlers
    # ============================================================

    # --- Consultas (Historial de búsquedas/consultas) ---
    def _historial_cargar_conversaciones(self):
        """Carga el historial de sesiones de conversación en la vista Consultas."""
        with operation_log(historial_logger, "historial_cargar_conversaciones"):
            historial_logger.info("Iniciando carga de historial de conversaciones")
            for widget in self.historial_conv_list_frame.winfo_children():
                widget.destroy()
            try:
                # Cargar sesiones de conversación
                sessions = self.history_service.get_conversation_sessions(include_archived=False)
                historial_logger.debug(f"Obtenidas {len(sessions)} sesiones del historial (sin filtros)")
                
                # Client-side filtering
                query_filter = self.historial_conv_search_entry.get().strip().lower() if hasattr(self, 'historial_conv_search_entry') else ""
                provider_filtro = self.historial_conv_provider_filtro.get() if hasattr(self, 'historial_conv_provider_filtro') else "Todos"
                historial_logger.debug(f"Filtros aplicados - query: '{query_filter}', provider: '{provider_filtro}'")
                
                if query_filter:
                    sessions = [s for s in sessions if query_filter in s.get("title", "").lower()]
                if provider_filtro != "Todos":
                    sessions = [s for s in sessions if s.get("provider_mode") == provider_filtro]
                
                historial_logger.info(f"Historial filtrado: {len(sessions)} conversaciones mostradas (query_filter='{query_filter}', provider='{provider_filtro}')")
                
                if not sessions:
                    historial_logger.info("No hay conversaciones para mostrar (vacío tras filtros)")
                    empty = ctk.CTkLabel(self.historial_conv_list_frame, text="Sin consultas", font=self.FONTS["body"], text_color=COLORS["text_secondary"])
                    empty.grid(row=0, column=0, padx=20, pady=40)
                    return
                
                for i, session in enumerate(sessions):
                    session_id = session.get("session_id", "unknown")
                    title_preview = session.get("title", "")[:50]
                    historial_logger.debug(f"Creando item #{i}: session_id={session_id}, title='{title_preview}'")
                    self._crear_conversacion_item(session, i)
                    
            except Exception as e:
                historial_logger.error(f"Error cargando conversaciones: {e}", exc_info=True)
                empty = ctk.CTkLabel(self.historial_conv_list_frame, text=f"Error cargando conversaciones: {e}", font=self.FONTS["body"], text_color=COLORS["error"])
                empty.grid(row=0, column=0, padx=20, pady=40)

    def _crear_conversacion_item(self, session: dict, index: int):
        """Crea una tarjeta para una sesión de conversación con hover y click para abrir en Preguntar."""
        session_id = session.get("session_id", "")
        title = session.get("title", "Sin título")
        updated = session.get("updated_at", "")[:16].replace("T", " ")
        count = session.get("message_count", 0)
        provider = session.get("provider_mode", "mock")
        
        historial_logger.debug(f"Creando tarjeta conversación #{index}: session_id={session_id}, title='{title}', msg_count={count}")
        
        card = ModernCard(self.historial_conv_list_frame)
        card.grid(row=index, column=0, sticky="ew", padx=8, pady=4)
        card.grid_columnconfigure(1, weight=1)
        
        # Hacer la tarjeta clickeable para abrir en Preguntar
        card.bind("<Button-1>", lambda e, sid=session_id: self._historial_abrir_conversacion(sid))
        card.bind("<Enter>", lambda e: card.configure(cursor="hand2"))
        card.bind("<Leave>", lambda e: card.configure(cursor=""))
        
        # Título (clickeable)
        lbl_title = ctk.CTkLabel(card, text=title, font=self.FONTS["body"], text_color=COLORS["text_primary"], anchor="w", wraplength=400)
        lbl_title.grid(row=0, column=0, padx=12, pady=(10, 2), sticky="w")
        lbl_title.bind("<Button-1>", lambda e, sid=session_id: self._historial_abrir_conversacion(sid))
        lbl_title.bind("<Enter>", lambda e: card.configure(cursor="hand2"))
        lbl_title.bind("<Leave>", lambda e: card.configure(cursor=""))
        
        meta = f"{updated} · {count} msg · {provider}"
        lbl_meta = ctk.CTkLabel(card, text=meta, font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], anchor="w")
        lbl_meta.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="w")
        lbl_meta.bind("<Button-1>", lambda e, sid=session_id: self._historial_abrir_conversacion(sid))
        lbl_meta.bind("<Enter>", lambda e: card.configure(cursor="hand2"))
        lbl_meta.bind("<Leave>", lambda e: card.configure(cursor=""))
        
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.grid(row=0, column=1, rowspan=2, padx=8, sticky="e")
        ModernButton(btn_frame, text="Abrir", variant="ghost", width=70, command=lambda s=session: self._historial_abrir_conversacion(s)).pack(side="left", padx=2)
        ModernButton(btn_frame, text="🗑️", variant="ghost", width=30, command=lambda s=session: self._historial_confirmar_eliminar_conversacion(s)).pack(side="left", padx=2)

    def _crear_consulta_item(self, search: dict, index: int):
        """Crea una tarjeta para una consulta/búsqueda histórica con hover y click para abrir en Preguntar."""
        query = search.get("query", "")
        count = search.get("results_count", 0)
        created = search.get("created_at", "")[:16].replace("T", " ")
        provider = search.get("provider_mode", "mock")
        search_id = search.get("search_id", "")
        
        historial_logger.debug(f"Creando tarjeta consulta #{index}: search_id={search_id}, query='{query[:50]}', resultados={count}, provider={provider}")
        
        card = ModernCard(self.historial_conv_list_frame)
        card.grid(row=index, column=0, sticky="ew", padx=8, pady=4)
        card.grid_columnconfigure(1, weight=1)
        
        # Hacer la tarjeta clickeable para abrir en Preguntar
        card.bind("<Button-1>", lambda e, sid=search_id: self._historial_abrir_consulta_historica(sid))
        card.bind("<Enter>", lambda e: card.configure(cursor="hand2"))
        card.bind("<Leave>", lambda e: card.configure(cursor=""))
        
        # Query (clickeable)
        lbl_query = ctk.CTkLabel(card, text=f"{query}", font=self.FONTS["body"], text_color=COLORS["text_primary"], anchor="w", wraplength=400)
        lbl_query.grid(row=0, column=0, padx=12, pady=(10, 2), sticky="w")
        lbl_query.bind("<Button-1>", lambda e, sid=search_id: self._historial_abrir_consulta_historica(sid))
        lbl_query.bind("<Enter>", lambda e: card.configure(cursor="hand2"))
        lbl_query.bind("<Leave>", lambda e: card.configure(cursor=""))
        
        meta = f"{created} · {count} resultados · {provider}"
        lbl_meta = ctk.CTkLabel(card, text=meta, font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], anchor="w")
        lbl_meta.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="w")
        lbl_meta.bind("<Button-1>", lambda e, sid=search_id: self._historial_abrir_consulta_historica(sid))
        lbl_meta.bind("<Enter>", lambda e: card.configure(cursor="hand2"))
        lbl_meta.bind("<Leave>", lambda e: card.configure(cursor=""))
        
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.grid(row=0, column=1, rowspan=2, padx=8, sticky="e")
        ModernButton(btn_frame, text="Repetir", variant="ghost", width=70, command=lambda s=search: self._historial_repetir_busqueda(s)).pack(side="left", padx=2)
        ModernButton(btn_frame, text="Abrir en Preguntar", variant="ghost", width=100, command=lambda s=search: self._historial_abrir_consulta_historica(s.get("search_id", ""))).pack(side="left", padx=2)
        ModernButton(btn_frame, text="🗑️", variant="ghost", width=30, command=lambda s=search: self._historial_confirmar_eliminar_busqueda(s)).pack(side="left", padx=2)
        
        historial_logger.debug(f"Tarjeta consulta #{index} creada exitosamente (search_id={search_id})")

    def _historial_abrir_conversacion(self, session: dict):
        """Abre la conversación en la vista Preguntar mostrando la pregunta y respuesta guardadas."""
        with operation_log(logger, "historial_abrir_conversacion", session_id=session.get("session_id", "")):
            session_id = session["session_id"]
            self._switch_view("preguntar")
            self.ask_entry.delete("1.0", "end")
            self.ask_entry.insert("1.0", session.get("title", ""))
        
        # Load the conversation messages and show the last assistant response
        messages = self.history_service.get_conversation_messages(session_id)
        if messages:
            # Find the last assistant message
            for msg in reversed(messages):
                if msg.get("role") == "assistant":
                    self.ask_result.configure(state="normal")
                    self.ask_result.delete("1.0", "end")
                    
                    # Format the answer with evidence/citations like _display_ask_result
                    answer = msg.get("content", "")
                    evidence = msg.get("evidence_json")
                    citations = msg.get("citations_json")
                    provider = msg.get("provider_mode", "mock")
                    warnings = msg.get("warnings_json")
                    
                    if evidence:
                        try:
                            evidence_data = json.loads(evidence)
                        except Exception:
                            evidence_data = []
                    else:
                        evidence_data = []
                    
                    if citations:
                        try:
                            citations_data = json.loads(citations)
                        except Exception:
                            citations_data = {}
                    else:
                        citations_data = {}
                    
                    if warnings:
                        try:
                            warnings_data = json.loads(warnings)
                        except Exception:
                            warnings_data = []
                    else:
                        warnings_data = []
                    
                    output = [f"Modo: {provider}", "", answer]
                    if evidence_data:
                        output.append(""); output.append("Evidencia:")
                        for e in evidence_data:
                            eid = e.get("id", "?")
                            text = e.get("text", "")[:300]
                            output.append(f"  [{eid}] {text}")
                    if citations_data.get("invalid"):
                        output.append(""); output.append(f"⚠ Citas inválidas: {', '.join(citations_data['invalid'])}")
                    if warnings_data:
                        output.append(""); output.append("Avisos: " + "; ".join(warnings_data))
                    
                    # Add "Consulta guardada" header
                    created_at = msg.get("created_at", "")[:16].replace("T", " ")
                    provider_text = msg.get("provider_mode", "mock")
                    header_text = f"Consulta guardada · {created_at} · {provider_text}"
                    output.insert(0, header_text)
                    output.insert(1, "")
                    
                    self.ask_result.insert("1.0", "\n".join(output))
                    self.ask_result.configure(state="disabled")
                    break

        import json

    def _historial_cargar_mensajes(self, session_id: str):
        for widget in self.historial_chat_messages.winfo_children():
            widget.destroy()
        messages = self.history_service.get_conversation_messages(session_id)
        if not messages:
            empty = ctk.CTkLabel(self.historial_chat_messages, text="Sin mensajes aún", font=self.FONTS["body"], text_color=COLORS["text_secondary"])
            empty.grid(row=0, column=0, padx=20, pady=40)
            return
        for i, msg in enumerate(messages):
            self._crear_mensaje_burbuja(msg, i)

    def _crear_mensaje_burbuja(self, msg: dict, index: int):
        role = msg.get("role", "user")
        content = msg.get("content", "")
        created_at = msg.get("created_at", "")[:16].replace("T", " ")
        bubble_frame = ctk.CTkFrame(self.historial_chat_messages, fg_color=COLORS["cyan_primary"] if role == "assistant" else COLORS["bg_card"], corner_radius=12)
        bubble_frame.grid(row=index, column=0, sticky="ew", padx=12, pady=6)
        bubble_frame.grid_columnconfigure(0, weight=1)
        align = "e" if role == "assistant" else "w"
        bubble_frame.grid(sticky=align)
        header = ctk.CTkFrame(bubble_frame, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 2))
        header.grid_columnconfigure(0, weight=1)
        role_text = "🤖 Asistente" if role == "assistant" else "👤 Usuario"
        ctk.CTkLabel(header, text=f"{role_text} · {created_at}", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"]).pack(anchor="w")
        ctk.CTkLabel(bubble_frame, text=content, font=self.FONTS["body"], text_color=COLORS["text_primary"], wraplength=400, justify="left").grid(row=1, column=0, padx=12, pady=(0, 8), sticky="w")
        evidence = msg.get("evidence_json")
        if role == "assistant" and evidence:
            try:
                evidence_data = json.loads(evidence)
                if evidence_data:
                    ev_frame = ctk.CTkFrame(bubble_frame, fg_color=COLORS["bg_card"], corner_radius=8)
                    ev_frame.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 8))
                    ev_frame.grid_columnconfigure(0, weight=1)
                    ctk.CTkLabel(ev_frame, text="📎 Evidencia", font=self.FONTS["label"], text_color=COLORS["cyan_primary"]).grid(row=0, column=0, padx=12, pady=(8, 4), sticky="w")
                    for i, ev in enumerate(evidence_data[:3]):
                        text = ev.get("text", "")[:200]
                        refs = ev.get("refs", [])
                        ref_text = ", ".join([f"{r.get('filename', '')} p.{r.get('page', '')}" for r in refs])
                        ctk.CTkLabel(ev_frame, text=f"  [{ev.get('id', '?')}] {text}... ({ref_text})", font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], wraplength=400, justify="left").grid(row=i+1, column=0, padx=12, pady=2, sticky="w")
                    if len(evidence_data) > 3:
                        ctk.CTkLabel(ev_frame, text=f"  ... y {len(evidence_data) - 3} más", font=self.FONTS["body_small"], text_color=COLORS["text_muted"]).grid(row=4, column=0, padx=12, pady=(0, 8), sticky="w")
            except Exception:
                pass

    def _historial_nuevo_chat(self):
        with operation_log(logger, "historial_nuevo_chat"):
            provider = self.provider_var.get() if hasattr(self, "provider_var") else "mock"
            self._current_conversation_session_id = self.history_service.create_conversation_session(
                title="Nueva conversación",
                provider_mode=provider
            )
            self._historial_cargar_conversaciones()
            self._historial_abrir_conversacion({"session_id": self._current_conversation_session_id, "title": "Nueva conversación"})

    def _historial_confirmar_eliminar_conversacion(self, session: dict):
        with operation_log(logger, "historial_eliminar_conversacion", session_id=session.get("session_id", "")):
            import tkinter.messagebox as messagebox
            if messagebox.askyesno("Eliminar conversación", f"¿Eliminar '{session.get('title', 'sin título')}'?\nEsta acción no se puede deshacer."):
                try:
                    self.history_service.delete_conversation_session(session["session_id"])
                    self._historial_cargar_conversaciones()
                    if self._current_conversation_session_id == session["session_id"]:
                        self._current_conversation_session_id = None
                        if hasattr(self, 'historial_chat_title'):
                            self.historial_chat_title.configure(text="Selecciona una conversación")
                        if hasattr(self, 'historial_chat_messages'):
                            for widget in self.historial_chat_messages.winfo_children():
                                widget.destroy()
                    self._show_info("Conversación eliminada")
                except Exception as e:
                    logger.error(f"Error eliminando conversación: {e}", exc_info=True)
                    self._show_error(f"Error eliminando conversación: {e}")
                    raise  # Re-raise para que operation_log marque la operación como fallida

    def _historial_enviar_mensaje(self):
        text = self.historial_chat_input.get("1.0", "end").strip()
        if not text or not self._current_conversation_session_id:
            return
        provider = self.provider_var.get() if hasattr(self, "provider_var") else "mock"
        session_id = self._current_conversation_session_id
        self.history_service.add_conversation_message(
            session_id=session_id, role="user", content=text,
            evidence_json=None, citations_json=None,
            provider_mode=provider, warnings_json=None, tokens_used=None
        )
        self._crear_mensaje_burbuja({"role": "user", "content": text, "created_at": __import__("datetime").datetime.now().isoformat()}, len(self.historial_chat_messages.winfo_children()))
        self.historial_chat_input.delete("1.0", "end")
        def _ask():
            try:
                result = self.adapter.ask_document_question(session_id, text, provider)
                self._job_queue.put(("historial_ask_result", (session_id, text, result)))
            except Exception as e:
                self._job_queue.put(("historial_ask_error", (session_id, str(e))))
        import threading
        threading.Thread(target=_ask, daemon=True).start()
        self._crear_mensaje_burbuja({"role": "assistant", "content": "⏳ Pensando...", "created_at": __import__("datetime").datetime.now().isoformat()}, len(self.historial_chat_messages.winfo_children()))

    def _historial_enviar_mensaje_event(self, event=None):
        if event and (event.state & 0x1):
            return
        self._historial_enviar_mensaje()
        return "break"

    # --- Búsquedas ---
    def _historial_cargar_busquedas(self):
        for widget in self.historial_busquedas_frame.winfo_children():
            widget.destroy()
        searches = self.history_service.get_search_history(limit=100)
        # Client-side filtering
        query = self.historial_busqueda_search_entry.get().strip().lower() if hasattr(self, 'historial_busqueda_search_entry') else ""
        if query:
            searches = [s for s in searches if query in s.get("query", "").lower()]
        if not searches:
            empty = ctk.CTkLabel(self.historial_busquedas_frame, text="Sin búsquedas aún", font=self.FONTS["body"], text_color=COLORS["text_secondary"])
            empty.grid(row=0, column=0, padx=20, pady=40)
            return
        for i, search in enumerate(searches):
            self._crear_busqueda_item(search, i)

    def _crear_busqueda_item(self, search: dict, index: int):
        card = ModernCard(self.historial_busquedas_frame)
        card.grid(row=index, column=0, sticky="ew", padx=8, pady=4)
        card.grid_columnconfigure(1, weight=1)
        query = search.get("query", "")
        count = search.get("results_count", 0)
        created = search.get("created_at", "")[:16].replace("T", " ")
        clicked = search.get("clicked_doc_id")
        search_id = search.get("search_id", "")
        
        # Hacer la tarjeta clickeable para abrir en Preguntar
        card.bind("<Button-1>", lambda e, sid=search_id: self._historial_abrir_consulta_historica(sid))
        card.bind("<Enter>", lambda e: card.configure(cursor="hand2"))
        card.bind("<Leave>", lambda e: card.configure(cursor=""))
        
        # Etiqueta de búsqueda (clickeable)
        lbl_query = ctk.CTkLabel(card, text=f"{query}", font=self.FONTS["body"], text_color=COLORS["text_primary"], anchor="w", wraplength=400)
        lbl_query.grid(row=0, column=0, padx=12, pady=(10, 2), sticky="w")
        lbl_query.bind("<Button-1>", lambda e, sid=search_id: self._historial_abrir_consulta_historica(sid))
        lbl_query.bind("<Enter>", lambda e: card.configure(cursor="hand2"))
        lbl_query.bind("<Leave>", lambda e: card.configure(cursor=""))
        
        meta = f"{created} · {count} resultados" + (f" · Abierto: {clicked}" if clicked else "")
        lbl_meta = ctk.CTkLabel(card, text=meta, font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], anchor="w")
        lbl_meta.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="w")
        lbl_meta.bind("<Button-1>", lambda e, sid=search_id: self._historial_abrir_consulta_historica(sid))
        lbl_meta.bind("<Enter>", lambda e: card.configure(cursor="hand2"))
        lbl_meta.bind("<Leave>", lambda e: card.configure(cursor=""))
        
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.grid(row=0, column=1, rowspan=2, padx=8, sticky="e")
        ModernButton(btn_frame, text="Repetir", variant="ghost", width=70, command=lambda s=search: self._historial_repetir_busqueda(s)).pack(side="left", padx=2)
        ModernButton(btn_frame, text="Abrir en Preguntar", variant="ghost", width=100, command=lambda s=search: self._historial_abrir_consulta_historica(s.get("search_id", ""))).pack(side="left", padx=2)
        ModernButton(btn_frame, text="🗑️", variant="ghost", width=30, command=lambda s=search: self._historial_confirmar_eliminar_busqueda(s)).pack(side="left", padx=2)

    def _historial_repetir_busqueda(self, search: dict):
        self._switch_view("busqueda")
        self.search_entry.delete(0, "end")
        self.search_entry.insert(0, search.get("query", ""))
        self._on_search()

    def _historial_abrir_resultado(self, search: dict):
        query = search.get("query", "")
        if query:
            self._switch_view("busqueda")
            self.search_entry.delete(0, "end")
            self.search_entry.insert(0, query)
            self._on_search()

    def _historial_abrir_consulta_historica(self, search_id: str):
        """Abre una búsqueda histórica en la vista Preguntar con su respuesta y evidencia."""
        if not search_id:
            historial_logger.warning("Intento de abrir consulta histórica con search_id vacío")
            return
        
        historial_logger.info(f"Abriendo consulta histórica: search_id={search_id}")
        
        with operation_log(historial_logger, "historial_abrir_consulta", search_id=search_id):
            # Obtener detalle de la búsqueda
            search_detail = self.history_service.get_search_detail(search_id)
            if not search_detail:
                historial_logger.warning(f"Búsqueda histórica no encontrada: search_id={search_id}")
                self._show_error("No se encontró la búsqueda histórica")
                return
            
            query = search_detail.get("query", "")
            if not query:
                historial_logger.warning(f"Búsqueda histórica sin query: search_id={search_id}")
                return
            
            historial_logger.info(f"Consulta a re-ejecutar: '{query[:80]}' (provider={search_detail.get('provider_mode', 'mock')})")
            
            # Cambiar a vista Preguntar
            self._switch_view("preguntar")
            
            # Poner la query en el campo de entrada
            self.ask_entry.delete("1.0", "end")
            self.ask_entry.insert("1.0", query)
            
            # Ejecutar la consulta para obtener respuesta y evidencia fresca
            self._on_ask_historical(query, search_detail)

    def _on_ask_historical(self, question: str, search_detail: dict):
        """Ejecuta una pregunta histórica y muestra resultados con tarjetas de evidencia."""
        provider = search_detail.get("provider_mode", "mock")
        original_search_id = search_detail.get("search_id", "unknown")
        
        historial_logger.info(f"Ejecutando consulta histórica: question='{question[:80]}', provider={provider}, original_search_id={original_search_id}")
        
        # Crear sesión de conversación para historial
        if self.history_service:
            try:
                self._current_conversation_session_id = self.history_service.create_conversation_session(
                    title=question[:80] + ("..." if len(question) > 80 else ""),
                    provider_mode=provider
                )
                historial_logger.debug(f"Sesión de conversación creada: session_id={self._current_conversation_session_id}")
                self.history_service.add_conversation_message(
                    session_id=self._current_conversation_session_id,
                    role="user",
                    content=question,
                    provider_mode=provider
                )
            except Exception as e:
                historial_logger.warning(f"Failed to save user question to history: {e}")
                self._current_conversation_session_id = None
        
        def do_ask():
            try:
                # Usar adapter para re-ejecutar la búsqueda con evidencia
                # Obtener doc_ids del historial para filtrar
                doc_ids = search_detail.get("doc_ids", [])
                historial_logger.debug(f"Re-ejecutando pregunta histórica con adapter: doc_ids count={len(doc_ids)}")
                result = self.adapter.ask_document_question(question, provider=provider)
                self._job_queue.put(("ask_historical_result", (result, search_detail)))
            except Exception as e:
                historial_logger.error(f"Error ejecutando consulta histórica: {e}", exc_info=True)
                self._job_queue.put(("ask_historical_error", str(e)))
        
        threading.Thread(target=do_ask, daemon=True).start()
        self.btn_ask_submit.set_loading(True)
        self.ask_result.configure(state="normal")
        self.ask_result.delete("1.0", "end")
        self.ask_result.insert("1.0", "Recuperando consulta histórica...")
        self.ask_result.configure(state="disabled")
        # Limpiar frame de evidencias
        for widget in self.ask_evidence_frame.winfo_children():
            widget.destroy()

    def _display_ask_historical_result(self, data: tuple):
        """Muestra el resultado de una consulta histórica con tarjetas de evidencia."""
        result, search_detail = data
        original_search_id = search_detail.get("search_id", "unknown")
        
        historial_logger.info(f"Mostrando resultado histórico: search_id={original_search_id}, success={result.success}")
        
        self.btn_ask_submit.set_loading(False)
        self.ask_result.configure(state="normal")
        self.ask_result.delete("1.0", "end")
        
        # Limpiar frame de evidencias anterior
        for widget in self.ask_evidence_frame.winfo_children():
            widget.destroy()

        if not result.success:
            historial_logger.warning(f"Resultado histórico fallido: search_id={original_search_id}, error={result.message}")
            if "autorizado" in result.message.lower():
                self.ask_result.insert("1.0", "⚠ Proveedor API no autorizado.\n\n")
                self.ask_result.insert("end", result.message)
                self.ask_result.insert("end", "\n\n")
                btn_frame = ctk.CTkFrame(self.ask_result, fg_color="transparent")
                self.ask_result.window_create("end", window=btn_frame)
                ModernButton(
                    btn_frame,
                    text="⚙ Configurar API",
                    variant="primary",
                    command=self._on_configure_ai,
                    width=160
                ).pack(side="left", padx=8)
            else:
                self.ask_result.insert("1.0", f"Error: {result.message}")
        else:
            data = result.data or {}
            answer = data.get("answer", "Sin respuesta")
            evidence = data.get("evidence", [])
            citations = data.get("citations", {})
            provider = data.get("provider", "mock")
            warnings = data.get("warnings", [])

            # Header con info de búsqueda histórica
            created_at = search_detail.get("created_at", "")[:16].replace("T", " ")
            header = f"Consulta histórica · {created_at} · {provider}"
            
            output = [header, "", answer]
            if citations.get("invalid"):
                output.append(""); output.append(f"⚠ Citas inválidas: {', '.join(citations['invalid'])}")
            if warnings:
                output.append(""); output.append("Avisos: " + "; ".join(warnings))
            self.ask_result.insert("1.0", "\n".join(output))
            
            # Evidencias como tarjetas clickeables
            if evidence:
                historial_logger.debug(f"Creando {len(evidence)} tarjetas de evidencia para consulta histórica")
                for e in evidence:
                    self._create_evidence_card(self.ask_evidence_frame, e)
        
        # Log result
        data = result.data or {}
        evidence = data.get("evidence", [])
        citations = data.get("citations", {})
        provider = data.get("provider", "mock")
        warnings = data.get("warnings", [])
        historial_logger.info(f"RESULTADO histórico: search_id={original_search_id} success={result.success} evidencia={len(evidence)} citaciones={len(citations) if isinstance(citations, dict) else 'N/A'} avisos={len(warnings)} provider={provider}")

        # Save to history
        if self.history_service and self._current_conversation_session_id:
            try:
                self.history_service.add_conversation_message(
                    session_id=self._current_conversation_session_id,
                    role="assistant",
                    content=answer if result.success else f"Error: {result.message}",
                    evidence=evidence if result.success else None,
                    citations=citations if result.success else None,
                    provider_mode=provider if result.success else None,
                    warnings=warnings if result.success else None,
                    tokens_used=None
                )
            except Exception as e:
                logging.getLogger(__name__).warning(f"Failed to save assistant response to history: {e}")
        
        self.ask_result.configure(state="disabled")

    def _display_ask_historical_error(self, error_msg: str):
        """Muestra error de pregunta histórica."""
        historial_logger.error(f"Error en consulta histórica: {error_msg}")
        
        self.btn_ask_submit.set_loading(False)
        self.ask_result.configure(state="normal")
        self.ask_result.delete("1.0", "end")
        for widget in self.ask_evidence_frame.winfo_children():
            widget.destroy()
        
        if "autorizado" in error_msg.lower():
            self.ask_result.insert("1.0", "⚠ Proveedor API no autorizado.\n\n")
            self.ask_result.insert("end", error_msg)
            self.ask_result.insert("end", "\n\n")
            btn_frame = ctk.CTkFrame(self.ask_result, fg_color="transparent")
            self.ask_result.window_create("end", window=btn_frame)
            ModernButton(
                btn_frame,
                text="⚙ Configurar API",
                variant="primary",
                command=self._on_configure_ai,
                width=160
            ).pack(side="left", padx=8)
        else:
            self.ask_result.insert("1.0", f"Error: {error_msg}")
        self.ask_result.configure(state="disabled")

    def _historial_confirmar_eliminar_busqueda(self, search: dict):
        with operation_log(logger, "historial_eliminar_busqueda", search_id=search.get("search_id", "")):
            import tkinter.messagebox as messagebox
            if messagebox.askyesno("Eliminar búsqueda", f"¿Eliminar búsqueda '{search.get('query', '')[:50]}'?"):
                self.history_service.delete_search_history(search["search_id"])
                self._historial_cargar_busquedas()

    def _historial_limpiar_busquedas(self):
        with operation_log(logger, "historial_limpiar_busquedas"):
            import tkinter.messagebox as messagebox
            if messagebox.askyesno("Limpiar historial", "¿Eliminar todo el historial de búsquedas? Esta acción no se puede deshacer."):
                try:
                    count = self.history_service.clear_search_history()
                    self._historial_cargar_busquedas()
                    self._show_info(f"Se eliminaron {count} búsquedas")
                except Exception as e:
                    logger.error(f"Error limpiando búsquedas: {e}", exc_info=True)
                    self._show_error(f"Error limpiando historial: {e}")
                    raise  # Re-raise para que operation_log marque la operación como fallida

    def _historial_limpiar_conversaciones(self):
        with operation_log(logger, "historial_limpiar_conversaciones"):
            import tkinter.messagebox as messagebox
            if messagebox.askyesno("Limpiar historial", "¿Eliminar todo el historial de conversaciones? Esta acción no se puede deshacer."):
                try:
                    count = self.history_service.clear_conversation_sessions()
                    self._historial_cargar_conversaciones()
                    self._show_info(f"Se eliminaron {count} conversaciones")
                except Exception as e:
                    logger.error(f"Error limpiando conversaciones: {e}", exc_info=True)
                    self._show_error(f"Error limpiando historial: {e}")
                    raise  # Re-raise para que operation_log marque la operación como fallida

    # --- Operaciones ---
    def _historial_cargar_operaciones(self, append=False):
        if getattr(self, '_historial_ops_loading', False):
            return
        self._historial_ops_loading = True
        try:
            if not append:
                for widget in self.historial_ops_frame.winfo_children():
                    widget.destroy()
                self._historial_ops_offset = 0
            else:
                # Remove "Cargar más" button if exists
                for widget in self.historial_ops_frame.winfo_children():
                    if isinstance(widget, ModernButton) and widget.cget("text") == "Cargar más":
                        widget.destroy()
                        break
            tipo_filtro = self.historial_ops_tipo_filtro.get()
            tipo = None if tipo_filtro == "Todas" else tipo_filtro
            loading = None
            if not append:
                loading = ctk.CTkLabel(self.historial_ops_frame, text="Cargando...", font=self.FONTS["body"], text_color=COLORS["text_secondary"])
                loading.grid(row=0, column=0, padx=20, pady=40)
                try:
                    self.update_idletasks()
                except Exception:
                    pass
            ops = self.history_service.get_operation_history(operation_type=tipo, limit=50, offset=self._historial_ops_offset)
            # Destroy loading label if it was created
            if loading is not None:
                try:
                    loading.destroy()
                except Exception:
                    pass
            if not ops and not append:
                for widget in self.historial_ops_frame.winfo_children():
                    widget.destroy()
                empty = ctk.CTkLabel(self.historial_ops_frame, text="Sin operaciones aún", font=self.FONTS["body"], text_color=COLORS["text_secondary"])
                empty.grid(row=0, column=0, padx=20, pady=40)
                return
            start_index = self._historial_ops_offset
            for i, op in enumerate(ops):
                self._crear_operacion_item(op, start_index + i)
            self._historial_ops_offset += len(ops)
            # Add "Cargar más" button if there are more results
            if len(ops) == 50:
                ModernButton(self.historial_ops_frame, text="Cargar más", variant="secondary", command=lambda: self._historial_cargar_operaciones(append=True), width=140).grid(row=start_index + len(ops), column=0, pady=8)
        except Exception as e:
            if not append:
                for widget in self.historial_ops_frame.winfo_children():
                    widget.destroy()
            self._show_error(f"Error cargando operaciones: {e}")
        finally:
            self._historial_ops_loading = False

    def _crear_operacion_item(self, op: dict, index: int):
        card = ModernCard(self.historial_ops_frame)
        card.grid(row=index, column=0, sticky="ew", padx=8, pady=4)
        card.grid_columnconfigure(1, weight=1)
        display = op.get("display_name", "")
        op_type = op.get("operation_type", "")
        status = op.get("status", "")
        finished = op.get("finished_at", "")[:16].replace("T", " ") if op.get("finished_at") else "En curso"
        items = op.get("items_processed", 0)
        ocr = op.get("ocr_pages", 0)
        ctk.CTkLabel(card, text=f"{display}", font=self.FONTS["body"], text_color=COLORS["text_primary"], anchor="w").grid(row=0, column=0, padx=12, pady=(10, 2), sticky="w")
        meta = f"{op_type} · {status} · {finished} · Items: {items}"
        if ocr > 0:
            meta += f" · OCR: {ocr}"
        ctk.CTkLabel(card, text=meta, font=self.FONTS["body_small"], text_color=COLORS["text_secondary"], anchor="w").grid(row=1, column=0, padx=12, pady=(0, 10), sticky="w")
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.grid(row=0, column=1, rowspan=2, padx=8, sticky="e")
        ModernButton(btn_frame, text="Detalle", variant="ghost", width=70, command=lambda o=op: self._historial_mostrar_detalle_operacion(o)).pack(side="left", padx=2)
        ModernButton(btn_frame, text="🗑️", variant="ghost", width=30, command=lambda o=op: self._historial_confirmar_eliminar_operacion(o)).pack(side="left", padx=2)

    def _historial_mostrar_detalle_operacion(self, op: dict):
        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Detalle: {op.get('display_name', 'Operación')}")
        dialog.geometry("600x500")
        dialog.transient(self)
        dialog.grab_set()
        text = ctk.CTkTextbox(dialog, font=self.FONTS["body_small"], fg_color=COLORS["bg_primary"])
        text.pack(fill="both", expand=True, padx=16, pady=16)
        detail_lines = [
            f"ID: {op.get('operation_id', '')}",
            f"Tipo: {op.get('operation_type', '')}",
            f"Nombre: {op.get('display_name', '')}",
            f"Estado: {op.get('status', '')}",
            f"Iniciado: {op.get('started_at', '')}",
            f"Finalizado: {op.get('finished_at', 'En curso')}",
            f"Duración: {op.get('duration_seconds', 0):.1f}s" if op.get('duration_seconds') else "Duración: N/A",
            f"Items procesados: {op.get('items_processed', 0)}",
            f"Páginas OCR: {op.get('ocr_pages', 0)}",
            f"Resumen: {op.get('result_summary', '')}",
            f"Código error: {op.get('error_code', 'N/A')}",
        ]
        warnings = op.get("warnings_json")
        if warnings:
            import json
            w = json.loads(warnings)
            if w:
                detail_lines.append("Avisos:")
                for warning in w:
                    detail_lines.append(f"  - {warning}")
        errors = op.get("errors_json")
        if errors:
            import json
            e = json.loads(errors)
            if e:
                detail_lines.append("Errores:")
                for error in e:
                    detail_lines.append(f"  - {error}")
        text.insert("1.0", "\n".join(detail_lines))
        text.configure(state="disabled")

    def _historial_confirmar_eliminar_operacion(self, op: dict):
        import tkinter.messagebox as messagebox
        if not messagebox.askyesno("Eliminar operación", f"¿Eliminar registro de '{op.get('display_name', '')}'?"):
            return
        op_id = op.get("operation_id")
        try:
            deleted = bool(op_id and self.history_service.delete_operation(op_id))
        except Exception as e:
            logger.error(f"Error eliminando operación {op_id}: {e}", exc_info=True)
            self._show_error(f"Error eliminando operación: {e}")
            self._historial_cargar_operaciones()
            return
        self._historial_cargar_operaciones()   # la lista siempre se refresca
        if deleted:
            self._show_info("Operación eliminada")
        else:
            logger.warning(f"delete_operation devolvió False para operation_id={op_id}; la fila ya no existía")
            self._show_info("La operación ya no existía; se actualizó la lista")

    def _historial_exportar_operaciones(self):
        ops = self.history_service.get_operation_history(limit=1000)
        if not ops:
            self._show_error("No hay operaciones para exportar")
            return
        import csv
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            title="Exportar historial de operaciones"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["ID", "Tipo", "Nombre", "Inicio", "Fin", "Duración(s)", "Estado", "Items", "OCR", "Avisos", "Errores", "Código Error"])
                for op in ops:
                    import json
                    warnings = json.loads(op.get("warnings_json", "[]")) if op.get("warnings_json") else []
                    errors = json.loads(op.get("errors_json", "[]")) if op.get("errors_json") else []
                    writer.writerow([
                        op.get("operation_id", ""), op.get("operation_type", ""), op.get("display_name", ""),
                        op.get("started_at", ""), op.get("finished_at", ""), op.get("duration_seconds", ""),
                        op.get("status", ""), op.get("items_processed", 0), op.get("ocr_pages", 0),
                        "; ".join(warnings), "; ".join(errors), op.get("error_code", "")
                    ])
            self._show_info(f"Exportado a {path}")
        except Exception as e:
            self._show_error(f"Error exportando: {e}")

    def _historial_limpiar_operaciones(self):
        """Elimina todo el historial de operaciones."""
        import tkinter.messagebox as messagebox
        if messagebox.askyesno("Eliminar operaciones", "¿Eliminar TODO el historial de operaciones? Esta acción no se puede deshacer."):
            try:
                deleted = self.history_service.clear_operation_history()
                self._historial_cargar_operaciones()
                self._show_info(f"Se eliminaron {deleted} registros de operaciones")
            except Exception as e:
                logger.error(f"Error eliminando operaciones: {e}", exc_info=True)
                self._show_error(f"Error eliminando operaciones: {e}")


def main():
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    app = MainWindow()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()


if __name__ == "__main__":
    main()