"""The Body & shape studio: build a character's whole body, shape by shape.

The window the user asked for: opened from **My Persona Manager** or the
**Character Manager**, it shows the character's own body in the middle of the
window -- a woman's figure for a woman, a man's for a man, following the
character's own recorded gender -- with every measurement of the body editable
from the left, and ready-made body templates to start from and then adjust.

The engine is :mod:`core.romance.body` (itself a thin layer over the project's own
:mod:`core.scene3d_figures` / :mod:`core.scene3d` / :mod:`core.scene3d_render`),
so the window collects clicks and shows the render; it never re-implements a
figure or a renderer. A render runs on a worker thread whose result the UI thread
drains, because Tk is not thread-safe, and the picture is stored through the
Studio's own avatar manager, so **Use as picture** lands exactly where an upload
would.

Built the way every other window is built: the shared :class:`~gui.themes.Theme`
tokens, :class:`gui.components.DialogHeader`/``button``, the shared
:class:`gui.sidebar.SidebarColumn`, and :class:`gui.dialog_base.ThemedDialog` so a
theme or font change restyles it in place.
"""

from __future__ import annotations

import base64
import queue
import threading
import tkinter as tk
from collections.abc import Callable
from typing import Any

from gui.dialog_base import ThemedDialog
from gui.romance import RomanceStudioService
from gui.sidebar import SidebarColumn
from gui.typography import resolve
from gui.window_controls import apply_window_geometry

TITLE = "Body & shape"

_SUBTITLE = (
    "Build the character's body: pick a template, then shape every measurement. "
    "The picture is drawn by the project's own renderer and can become the "
    "character's picture."
)

#: The two camera framings, as (key, button label).
_VIEW_BUTTONS: tuple[tuple[str, str], ...] = (("full", "Full body"), ("face", "Face and head"))

#: The preview size the window renders at (a real PNG it shows).
_PREVIEW_WIDTH = 420
_PREVIEW_HEIGHT = 600

#: The window's own Arabic labels. The dial, template, pose, breast and gallery
#: titles already come from the service in either language, so this table is only
#: the window's own furniture -- section titles, buttons, and the short notes. A
#: string with no entry is shown in English, so a new control is never blank.
_ARABIC: dict[str, str] = {
    # header and notes
    "Body & shape": "الجسم والقوام",
    "Build the character's body: pick a template, then shape every measurement. "
    "The picture is drawn by the project's own renderer and can become the "
    "character's picture.": (
        "ابنِ جسم الشخصية: اختر قالبًا ثم عدّل كل قياس. الرسم من مُصيّر المشروع "
        "نفسه ويمكن أن يصبح صورة الشخصية."
    ),
    "Companion": "رفيق",
    "Body studio": "استوديو الجسم",
    "A parametric figure drawn locally by the project's own CPU rasteriser: "
    "a subdivided, smooth-shaded mesh with per-part colour — not a licensed "
    "likeness, a photograph, or a commercial render.": (
        "مجسم بارامتري يُرسم محليًا بمُصيّر المشروع: شبكة ناعمة مظللة بألوان لكل "
        "جزء — ليس صورة مرخّصة أو فوتوغرافية أو تصييرًا تجاريًا."
    ),
    # sections
    "Figure gallery (every age)": "معرض المجسمات (كل الأعمار)",
    "Figure library": "مكتبة المجسمات",
    "Character templates": "قوالب الشخصيات",
    "Model (import & edit)": "النموذج (استيراد وتعديل)",
    "Camera (orbit)": "الكاميرا (دوران)",
    "Lighting": "الإضاءة",
    "Ready-made bodies": "أجسام جاهزة",
    "Body type": "نوع البنية",
    "Parameters": "القياسات",
    "Pose": "الوضعية",
    # gallery
    "Browse a complete body at every stage of life — a girl, a teen, a young "
    "woman, an adult, a mature woman and a senior, and the same for men. Pick one "
    "to start from; every measurement stays editable below.": (
        "تصفّح جسمًا كاملًا في كل مرحلة عمرية — بنت، مراهقة، شابة، بالغة، ناضجة، "
        "ومسنّة، وكذلك للرجال. اختر نقطة بداية، وكل القياسات تبقى قابلة للتعديل."
    ),
    "All": "الكل",
    "Women": "نساء",
    "Men": "رجال",
    "Show every age group": "اعرض كل الفئات العمرية",
    "Current figure": "المجسم الحالي",
    # figures / templates
    "Start from one of four complete bodies — a woman, a girl, a man, or a "
    "boy. The one matching the character is chosen for you. You can also import "
    "a ready-made model (OBJ/STL/PLY) into any of the four.": (
        "ابدأ من أحد أربعة أجسام كاملة — امرأة أو بنت أو رجل أو ولد. يُختار "
        "المناسب للشخصية تلقائيًا. ويمكنك استيراد نموذج جاهز (OBJ/STL/PLY) في أي منها."
    ),
    "Import a model into this figure…": "استورد نموذجًا إلى هذا المجسم…",
    "Edit this figure (resize, add parts)": "عدّل هذا المجسم (تحجيم وإضافة أجزاء)",
    "Remove the imported model": "أزل النموذج المستورد",
    "The native character engine's four base templates. Choosing one rebuilds "
    "the body from that template; Save writes a preset you can return to.": (
        "قوالب المحرك الأربعة. اختيار قالب يعيد بناء الجسم منه؛ و«حفظ» يكتب إعدادًا "
        "يمكنك العودة إليه."
    ),
    "Regenerate from template": "أعد التوليد من القالب",
    "Save custom preset…": "احفظ إعدادًا مخصصًا…",
    "Load custom preset…": "حمّل إعدادًا مخصصًا…",
    "Save this character's body": "احفظ جسم هذه الشخصية",
    "Restore the saved body": "استعد الجسم المحفوظ",
    # build / parameters / pose
    "The build family the figure is drawn from.": "عائلة البنية التي يُرسم منها المجسم.",
    "Search the measurements…": "ابحث في القياسات…",
    "Undo": "تراجع",
    "Redo": "إعادة",
    "Reset every measurement": "صفّر كل القياسات",
    "Type a pose (e.g. wave, sit, lying)…": "اكتب وضعية (مثلًا: تلويح، جلوس، استلقاء)…",
    "Apply": "طبّق",
    # camera
    "Turn the camera around the body. The figure and its pose stay as they are. "
    "Pick an angle, drag the sliders, or click and drag directly on the picture.": (
        "أدِر الكاميرا حول الجسم. يبقى المجسم ووضعيته كما هما. اختر زاوية، أو اسحب "
        "المؤشرات، أو اسحب الصورة مباشرة."
    ),
    "Turn (left / right)": "الدوران (يمين / يسار)",
    "Height (up / down)": "الارتفاع (أعلى / أسفل)",
    "Zoom (near / far)": "التقريب (قريب / بعيد)",
    "Reset the camera": "أعد ضبط الكاميرا",
    "Full body": "الجسم كاملًا",
    "Face and head": "الوجه والرأس",
    # lighting
    "Light the body. This scales the studio's own three-point lighting.": (
        "أضِئ الجسم. يضبط هذا شدة إضاءة الاستوديو ثلاثية النقاط."
    ),
    "Light intensity": "شدة الإضاءة",
    "Reset the lighting": "أعد ضبط الإضاءة",
    # actions
    "Render": "ارسم",
    "Use as the picture": "استخدمها كصورة",
    "Reset the shape": "صفّر الشكل",
    "Close": "إغلاق",
    # model section
    "Open a ready-made human model (OBJ, STL, or PLY), see it in the window, "
    "change the size or shape of any part, and add a missing part.": (
        "افتح نموذجًا بشريًا جاهزًا (OBJ أو STL أو PLY)، واعرضه، وغيّر حجم أو شكل أي "
        "جزء، وأضف جزءًا ناقصًا."
    ),
    "Open a model…": "افتح نموذجًا…",
    "Use the built body as a model": "استخدم الجسم المبني كنموذج",
    "Save the model…": "احفظ النموذج…",
    "Size": "الحجم",
    "Move": "التحريك",
    "Rotate": "التدوير",
    "Reset the sliders": "صفّر المؤشرات",
    "Apply the part edit": "طبّق تعديل الجزء",
    "Shape to add": "الشكل المراد إضافته",
    "Add the part": "أضف الجزء",
    # parameters
    "Breast shape": "شكل الصدر",
    "Start from a ready-made body, then adjust any measurement below.": (
        "ابدأ من جسم جاهز ثم عدّل أي قياس أدناه."
    ),
    # model section
    "Open a ready-made model (OBJ, STL, or PLY) to see and edit it here, or turn "
    "the built body into an editable model. Then pick a part and resize, move, or "
    "rotate it — or add a missing part.": (
        "افتح نموذجًا جاهزًا (OBJ أو STL أو PLY) لتراه وتعدّله هنا، أو حوّل الجسم "
        "المبني إلى نموذج قابل للتعديل. ثم اختر جزءًا وغيّر حجمه أو حرّكه أو دوّره — "
        "أو أضف جزءًا ناقصًا."
    ),
    "Import a model…": "استورد نموذجًا…",
    "Use the built body as the model": "استخدم الجسم المبني كنموذج",
    "Back to the built figure": "عودة إلى المجسم المبني",
    "Part to edit": "الجزء المراد تعديله",
    "Part width": "عرض الجزء",
    "Part height": "ارتفاع الجزء",
    "Part depth": "عمق الجزء",
    "Move left / right": "تحريك يمينًا / يسارًا",
    "Move up / down": "تحريك أعلى / أسفل",
    "Move forward / back": "تحريك أمامًا / خلفًا",
    "Rotate the part": "تدوير الجزء",
    "Add size": "حجم الإضافة",
    "Place it where the chosen part is and it fuses into the body as one skin. "
    "Widen 'Add size' for a larger piece.": (
        "ضعه حيث الجزء المختار ليندمج في الجسم كجلد واحد. وسّع «حجم الإضافة» لقطعة أكبر."
    ),
    # pose
    "Choose a ready-made position, or describe one in words.": (
        "اختر وضعية جاهزة، أو صِف وضعية بالكلمات."
    ),
    "Apply the described pose": "طبّق الوضعية الموصوفة",
    # the language switch itself
    "English": "English",
    "العربية": "العربية",
}


class BodyStudioDialog(ThemedDialog):
    """The body builder for one character, with live preview and every dial."""

    def __init__(
        self,
        parent: tk.Tk | tk.Toplevel,
        service: RomanceStudioService,
        character_id: str,
        *,
        role: str = "companion",
        theme: Any,
        font: str,
        mono: str,
        overrides: object | None = None,
        list_overrides: object | None = None,
        on_close: Callable[[], None] | None = None,
        on_changed: Callable[[str], None] | None = None,
    ) -> None:
        self.service = service
        self.character_id = character_id
        self.role = role
        self.theme = theme
        self.font = font
        self.mono = mono
        self._type = resolve(parent, ui_family=font, mono_family=mono, overrides=overrides)
        self._overrides = overrides
        self._list_overrides = list_overrides
        self._on_close = on_close
        self._on_changed = on_changed
        self._closed = False
        # The window is bilingual: the whole interface switches between English
        # and Arabic without reopening, and every gallery/template title already
        # comes from the service in the chosen language.
        self._language = "en"
        self._gallery_key = service.character_gallery_figure(character_id)
        self._gallery_sex = ""
        self._figure_buttons: dict[str, tk.Button] = {}
        self._template_buttons: dict[str, tk.Button] = {}
        self._gallery_buttons: dict[str, tk.Button] = {}
        self._gallery_sex_buttons: dict[str, tk.Button] = {}

        self._params = service.character_body_parameters(character_id)
        self._figure_slot = service.character_figure_slot(character_id)
        # The FR-CCE template this body is based on (its saved one, else the one its
        # own sex and age select), so the window can show it and reset to it.
        self._template_id = service.character_body_template(character_id)
        self._light_scale = 1.0
        self._view = "full"
        self._camera_azimuth = 0.0
        self._camera_elevation = 0.0
        self._camera_zoom = 1.0
        self._mesh: Any = None
        self._edit_vars: dict[str, tk.DoubleVar] = {}
        self._edit_labels: dict[str, tk.Label] = {}
        self._edit_defaults: dict[str, float] = {}
        self._edit_scales: list[tk.Scale] = []
        self._drag_origin: tuple[int, int] | None = None
        self._drag_angles: tuple[float, float] | None = None
        self._dial_vars: dict[str, tk.DoubleVar] = {}
        self._dial_labels: dict[str, tk.Label] = {}
        self._dial_holders: dict[str, tk.Frame] = {}
        self._dial_sections: dict[str, tk.Frame] = {}
        self._choice_vars: dict[str, tk.StringVar] = {}
        self._colour_vars: dict[str, tk.StringVar] = {}
        self._swatches: dict[str, tk.Canvas] = {}
        self._history: list[Any] = []
        self._redo: list[Any] = []
        self._last_remember = 0.0
        self._last_remember_key = ""
        self._summary_label: tk.Label | None = None
        self._syncing = False
        self._pending_render: str | None = None
        self._photo: Any = None
        self._preview_png: bytes = b""
        self._busy = False
        self._jobs = 0
        self._render_dirty = False
        self._results: queue.Queue[Any] = queue.Queue()
        self._pump_ticket: str | None = None
        self._children: list[Any] = []

        name = self._character_name()
        self.window = tk.Toplevel(parent)
        self.window.title(f"{TITLE} — {name}" if name else TITLE)
        self.window.configure(bg=theme.base)
        self._window_fit = apply_window_geometry(
            self.window, 1120, 780, min_width=880, min_height=600
        )
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self._close)
        self._themed_build()

    # -- helpers ----------------------------------------------------------

    def _character_name(self) -> str:
        try:
            bundle = self.service.character(self.character_id)
        except Exception:
            return ""
        return str(getattr(bundle, "name", "") or "")

    def _plural(self) -> str:
        return "persona" if self.role == "user" else "companion"

    def _t(self, text: str) -> str:
        """The window's own label in the chosen language (English when unknown)."""
        if self._language == "ar":
            return _ARABIC.get(text, text)
        return text

    def _toggle_language(self) -> None:
        """Switch the whole interface between English and Arabic, in place."""
        self._language = "ar" if self._language == "en" else "en"
        self._rebuild_keeping_messages()

    def _set_language(self, code: str) -> None:
        """Switch to ``en`` or ``ar``; a no-op when that language is already shown."""
        if code not in ("en", "ar") or code == self._language:
            return
        self._language = code
        self._rebuild_keeping_messages()

    # -- build ------------------------------------------------------------

    def _build(self) -> None:
        from gui.components import DialogHeader

        # A rebuild (a language switch) destroys and recreates every widget, so the
        # per-widget maps are emptied first: a stale reference to a destroyed Tk
        # widget would otherwise be configured by ``_sync_controls``.
        self._dial_vars = {}
        self._dial_labels = {}
        self._dial_holders = {}
        self._dial_sections = {}
        self._choice_vars = {}
        self._colour_vars = {}
        self._swatches = {}
        self._edit_vars = {}
        self._edit_labels = {}
        self._edit_defaults = {}
        self._edit_scales = []
        self._figure_buttons.clear()
        self._template_buttons.clear()
        self._gallery_buttons.clear()
        self._gallery_sex_buttons.clear()

        name = self._character_name()
        title = self._t(TITLE)
        self.window.title(f"{title} — {name}" if name else title)

        header = DialogHeader(
            self.window,
            icon="🧍", eyebrow=self._t("Companion"),
            title=self._t(TITLE),
            subtitle=self._t(_SUBTITLE),
            theme=self.theme,
            typography=self._type,
            on_close=self._close,
        )
        self._spinner = header.spinner

        body = tk.Frame(self.window, bg=self.theme.base)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=0, minsize=380)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        sidebar_parent = tk.Frame(body, bg=self.theme.surface)
        sidebar_parent.grid(row=0, column=0, sticky="nsew")
        # Give the column the whole cell: without the weight it keeps only its
        # natural height and its lower sections are clipped off the window.
        sidebar_parent.rowconfigure(0, weight=1)
        sidebar_parent.columnconfigure(0, weight=1)
        self._column = SidebarColumn(
            sidebar_parent,
            theme=self.theme,
            typography=self._type,
            scope=f"romance-body-{self._plural()}",
            width=380,
        )
        self._build_sidebar(self._column)

        centre = tk.Frame(body, bg=self.theme.base)
        centre.grid(row=0, column=1, sticky="nsew")
        self._build_centre(centre)

        self._status = tk.Label(
            self.window,
            text="",
            bg=self.theme.base,
            fg=self.theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=1040,
        )
        self._status.pack(fill="x", padx=16, pady=(0, 8))

    def _after_build(self) -> None:
        self._sync_controls()
        if self.service.figure_slot_has_import(self._figure_slot):
            # The figure in force has an imported model: load it so the window shows
            # (and can edit) the imported body rather than the built-in one.
            self._edit_figure_slot()
        else:
            self._render_now()

    # -- sidebar ----------------------------------------------------------

    def _build_sidebar(self, column: SidebarColumn) -> None:
        theme = self.theme
        language = self._language

        # 1. The age gallery -- the professional starting point: a complete body at
        #    every stage of life, for both sexes, in one browsable place.
        gallery = column.add(
            "gallery", self._t("Figure gallery (every age)"), icon="🖼", open=True
        )
        self._build_gallery_section(gallery)

        # 2. The four importable figures (the slots a ready-made model goes into).
        figures = column.add(
            "figures", self._t("Figure library"), icon="🧑‍🤝‍🧑", open=False
        )
        self._build_figures_section(figures)

        # 3. The native engine templates and the character's own save/restore.
        templates = column.add(
            "templates", self._t("Character templates"), icon="🧬", open=False
        )
        self._build_templates_section(templates)

        # 4. A ready-made body of any build family.
        bodies = column.add(
            "templates2", self._t("Ready-made bodies"), icon="🧍", open=False
        )
        tk.Label(
            bodies,
            text=self._t("Start from a ready-made body, then adjust any measurement below."),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        ).pack(fill="x", pady=(0, 4))
        for preset_key, title in self.service.body_presets(language=language):
            # The age figures have their own gallery above; this list is the
            # build families, so a body is never offered twice under one window.
            if self.service.body_gallery_figure(preset_key) is not None:
                continue
            self._button(
                bodies, title, _binder(self._apply_preset, preset_key),
            ).pack(side="top", fill="x", pady=1)

        # 5. The build family.
        build_section = column.add(
            "build", self._t("Body type"), icon="⚧", open=False
        )
        tk.Label(
            build_section,
            text=self._t("The build family the figure is drawn from."),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        ).pack(fill="x", pady=(0, 4))
        row = tk.Frame(build_section, bg=theme.surface)
        row.pack(fill="x")
        for build_key, title in self.service.body_builds():
            self._button(row, title, _binder(self._set_build, build_key))

        # 6. The measurement search and the dials themselves.
        parameters = column.add("parameters", self._t("Parameters"), icon="🔎", open=True)
        self._build_parameters_section(parameters)

        for group_key, title, dials in self.service.body_dial_groups(language=language):
            section = column.add(
                group_key, title, icon="🎚", open=(group_key == "proportions")
            )
            self._dial_sections[group_key] = section
            if group_key == "pose":
                self._build_pose_section(section)
                continue
            for dial in dials:
                self._build_dial(section, dial)
            if group_key == "breasts":
                self._build_breast_presets(section)

        # 7. The view controls that belong with the picture.
        camera = column.add("camera", self._t("Camera (orbit)"), icon="🎥", open=False)
        self._build_camera_section(camera)

        lighting = column.add("lighting", self._t("Lighting"), icon="💡", open=False)
        self._build_lighting_section(lighting)

        # 8. Import and edit a ready-made model.
        model = column.add("model", self._t("Model (import & edit)"), icon="🗿", open=False)
        self._build_model_section(model)

    def _build_gallery_section(self, parent: tk.Frame) -> None:
        """The age gallery: every stage of life, for women and men alike.

        It is the studio's first section on purpose -- a professional body editor
        starts from a complete, age-correct figure, not from a single generic body
        a user has to reshape. The age groups are buttons, the figures are buttons,
        and a click applies that figure's measurements (every dial stays editable).
        """
        theme = self.theme
        tk.Label(
            parent,
            text=self._t(
                "Browse a complete body at every stage of life — a girl, a teen, a "
                "young woman, an adult, a mature woman and a senior, and the same "
                "for men. Pick one to start from; every measurement stays editable "
                "below."
            ),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        ).pack(fill="x", pady=(0, 4))

        sex_row = tk.Frame(parent, bg=theme.surface)
        sex_row.pack(fill="x", pady=(0, 4))
        self._gallery_sex_buttons.clear()
        for sex_key, label in (
            ("", self._t("All")),
            ("female", self._t("Women")),
            ("male", self._t("Men")),
        ):
            button = self._button(
                sex_row, label, _binder(self._set_gallery_sex, sex_key)
            )
            self._gallery_sex_buttons[sex_key] = button

        self._gallery_label = tk.Label(
            parent,
            text="",
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        )
        self._gallery_label.pack(fill="x", pady=(0, 4))

        self._gallery_holder = tk.Frame(parent, bg=theme.surface)
        self._gallery_holder.pack(fill="x")
        self._fill_gallery()

    def _fill_gallery(self) -> None:
        """Draw the gallery's age groups and figures for the current filter."""
        for child in self._gallery_holder.winfo_children():
            child.destroy()
        theme = self.theme
        self._gallery_buttons.clear()
        for _group_key, group_title, figures in self.service.body_gallery(
            language=self._language, sex=self._gallery_sex
        ):
            head = tk.Frame(self._gallery_holder, bg=theme.surface)
            head.pack(fill="x", pady=(6, 1))
            tk.Label(
                head, text=group_title, bg=theme.surface, fg=theme.foreground,
                font=self._type.font("2xs", weight="bold"), anchor="w",
            ).pack(side="left")
            row = tk.Frame(self._gallery_holder, bg=theme.surface)
            row.pack(fill="x")
            for figure in figures:
                label = f"{figure.title(self._language)} · {figure.age_range}"
                button = self._button(
                    row, label, _binder(self._apply_gallery_figure, figure.key)
                )
                button.pack(side="left", fill="x", expand=True, padx=(0, 4), pady=1)
                self._gallery_buttons[figure.key] = button
        self._refresh_gallery_controls()

    def _set_gallery_sex(self, sex: str) -> None:
        self._gallery_sex = sex
        self._fill_gallery()

    def _apply_gallery_figure(self, key: str) -> None:
        self._remember()
        try:
            self._params = self.service.apply_body_gallery(self._params, key)
        except KeyError as error:
            self._set_status(str(error))
            return
        self._gallery_key = key
        self._sync_controls()
        figure = self.service.body_gallery_figure(key)
        title = figure.title(self._language) if figure is not None else key
        self._set_status(f"{self._t('Current figure')}: {title}.")
        self._render_now()

    def _refresh_gallery_controls(self) -> None:
        """Mark the figure in force and say which one is showing."""
        if not hasattr(self, "_gallery_label"):
            return
        figure = self.service.body_gallery_figure(self._gallery_key)
        if figure is not None:
            text = (
                f"{self._t('Current figure')}: {figure.title(self._language)}"
                f" · {figure.age_range}"
            )
        else:
            text = f"{self._t('Current figure')}: —"
        try:
            self._gallery_label.configure(text=text)
        except tk.TclError:
            pass
        for key, button in getattr(self, "_gallery_buttons", {}).items():
            try:
                button.configure(relief="sunken" if key == self._gallery_key else "raised")
            except tk.TclError:
                pass
        for key, button in getattr(self, "_gallery_sex_buttons", {}).items():
            try:
                button.configure(relief="sunken" if key == self._gallery_sex else "raised")
            except tk.TclError:
                pass

    def _build_breast_presets(self, parent: tk.Frame) -> None:
        """One-click breast shapes, so a size is a word and not six dials."""
        from core.romance.body import breast_preset_titles

        theme = self.theme
        label = tk.Label(
            parent,
            text=self._t("Breast shape"),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
        )
        label.pack(fill="x", pady=(6, 2))
        titles = breast_preset_titles(self._language)
        for start in range(0, len(titles), 3):
            row = tk.Frame(parent, bg=theme.surface)
            row.pack(fill="x")
            for key, title in titles[start : start + 3]:
                self._button(
                    row, title, _binder(self._apply_breast_preset, key)
                ).pack(side="left", fill="x", expand=True, padx=1)

    def _apply_breast_preset(self, key: str) -> None:
        from core.romance.body import breast_preset_changes

        self._remember()
        try:
            self._params = self.service.set_body_dials(
                self._params, breast_preset_changes(key)
            )
        except (KeyError, ValueError) as error:
            self._set_status(str(error))
            return
        self._sync_controls()
        self._set_status(f"Breast shape: {key}.")
        self._render_now()

    def _build_parameters_section(self, parent: tk.Frame) -> None:
        """The DAZ-style parameter panel: search, undo/redo, reset, and a read-out."""
        theme = self.theme
        self._search_var = tk.StringVar(value="")
        entry = tk.Entry(
            parent,
            textvariable=self._search_var,
            relief="flat",
            borderwidth=1,
            highlightthickness=0,
            bg=theme.surface_raised,
            fg=theme.foreground,
            insertbackground=theme.foreground,
            font=self._type.font("2xs"),
        )
        entry.pack(fill="x", ipady=3, pady=(0, 4))
        entry.insert(0, "")
        self._search_var.trace_add("write", lambda *_a: self._filter_dials())
        self._search_entry = entry

        row = tk.Frame(parent, bg=theme.surface)
        row.pack(fill="x", pady=(0, 4))
        self._button(
            row, f"↶ {self._t('Undo')}", self._undo
        ).pack(side="left", fill="x", expand=True)
        self._button(
            row, f"↷ {self._t('Redo')}", self._redo_last
        ).pack(side="left", fill="x", expand=True)
        self._button(
            parent, self._t("Reset every measurement"), self._reset_all_dials
        ).pack(fill="x", pady=(0, 4))

        self._summary_label = tk.Label(
            parent,
            text=self.service.body_summary(self._params),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        )
        self._summary_label.pack(fill="x")

    def _filter_dials(self) -> None:
        """Show only the dials whose name matches the search box."""
        from core.romance.body import dial_for

        try:
            query = self._search_var.get().strip().casefold()
        except (tk.TclError, AttributeError):
            return
        groups = self.service.body_dial_groups()
        for key, holder in self._dial_holders.items():
            dial = dial_for(key)
            label = str(getattr(dial, "label", "") or key).casefold()
            match = not query or query in label or query in key.casefold()
            try:
                if match:
                    holder.pack(fill="x", pady=2)
                else:
                    holder.pack_forget()
            except tk.TclError:
                pass
        if not query:
            return
        for group_key, _title, dials in groups:
            hit = group_key.casefold().find(query) >= 0 or any(
                query in str(getattr(dial, "label", "")).casefold()
                or query in str(dial.key).casefold()
                for dial in dials
            )
            if hit:
                try:
                    self._column.set_open(group_key, True)
                except Exception:
                    pass

    def _remember(self, key: str = "") -> None:
        """Push the current parameters onto the undo stack (before a change).

        A slider fires many times per drag, so consecutive ticks on the *same*
        dial within half a second are coalesced into one undo step.
        """
        import time

        now = time.monotonic()
        if key and key == self._last_remember_key and now - self._last_remember < 0.5:
            self._last_remember = now
            return
        self._last_remember = now
        self._last_remember_key = key
        try:
            self._history.append(self._params)
        except Exception:
            return
        if len(self._history) > 100:
            del self._history[:-100]
        self._redo.clear()

    def _refresh_summary(self) -> None:
        label = self._summary_label
        if label is not None:
            try:
                label.configure(text=self.service.body_summary(self._params))
            except Exception:
                pass
        info = getattr(self, "_info_label", None)
        if info is None:
            return
        parts: list[str] = []
        figure = self.service.body_gallery_figure(self._gallery_key)
        if figure is not None:
            parts.append(f"{figure.title(self._language)} · {figure.age_range}")
        parts.append(f"{self._params.height:.2f} m")
        try:
            builds = dict(self.service.body_builds())
            parts.append(builds.get(self._params.build, self._params.build))
            poses = dict(self.service.body_poses(language=self._language))
            parts.append(poses.get(self._params.pose, self._params.pose))
        except Exception:
            pass
        try:
            info.configure(text="  ·  ".join(parts))
        except Exception:
            pass

    def _undo(self) -> None:
        if not self._history:
            self._set_status("Nothing to undo.")
            return
        try:
            self._redo.append(self._params)
            self._params = self._history.pop()
        except Exception:
            return
        self._sync_controls()
        self._set_status("Undone.")
        self._render_now()

    def _redo_last(self) -> None:
        if not self._redo:
            self._set_status("Nothing to redo.")
            return
        try:
            self._history.append(self._params)
            self._params = self._redo.pop()
        except Exception:
            return
        self._sync_controls()
        self._set_status("Redone.")
        self._render_now()

    def _reset_all_dials(self) -> None:
        self._remember()
        try:
            from core.romance.body import default_parameters

            self._params = default_parameters()
        except Exception:
            return
        self._sync_controls()
        self._set_status("Every measurement reset to the default body.")
        self._render_now()

    def _build_templates_section(self, parent: tk.Frame) -> None:
        """The four FR-CCE templates, and the save/load/regenerate controls.

        Selecting a template rebuilds the body from that template's own default
        geometry (the engine's :class:`CharacterTemplateManager`), so a woman, a
        girl, a man, and a boy are each a real body at their age and sex -- not a
        scaled copy. **Save custom preset** writes a named preset, **Load custom
        preset** returns to one, and **Regenerate template** rebuilds from the
        template's defaults; a character's saved body is never overwritten by a
        regeneration.
        """
        theme = self.theme
        tk.Label(
            parent,
            text=self._t(
                "The native character engine's four base templates. Choosing one "
                "rebuilds the body from that template; Save writes a preset you can "
                "return to."
            ),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        ).pack(fill="x", pady=(0, 4))

        self._template_label = tk.Label(
            parent,
            text="",
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        )
        self._template_label.pack(fill="x", pady=(0, 4))

        grid = tk.Frame(parent, bg=theme.surface)
        grid.pack(fill="x")
        self._template_buttons.clear()
        for key, title in self.service.character_templates():
            button = self._button(grid, title, _binder(self._select_template, key))
            button.pack(side="top", fill="x", pady=1)
            self._template_buttons[key] = button

        self._button(
            parent, self._t("Regenerate from template"), self._regenerate_template
        ).pack(fill="x", pady=(4, 1))
        self._button(
            parent, self._t("Save custom preset…"), self._save_preset
        ).pack(fill="x", pady=1)
        self._button(
            parent, self._t("Load custom preset…"), self._load_preset
        ).pack(fill="x", pady=1)
        self._button(
            parent,
            self._t("Save this character's body"),
            self._save_character_body,
            variant="primary",
        ).pack(fill="x", pady=(4, 1))
        self._button(
            parent, self._t("Restore the saved body"), self._restore_character_body
        ).pack(fill="x", pady=1)
        self._refresh_template_controls()

    def _build_lighting_section(self, parent: tk.Frame) -> None:
        """A single lighting control: the strength of the studio lights.

        The engine renders with the project's own three-point studio lighting; this
        scales every light at once, so the same body can be viewed brightly or
        moodily. It changes only the light intensity, never the figure.
        """
        theme = self.theme
        tk.Label(
            parent,
            text=self._t("Light the body. This scales the studio's own three-point lighting."),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        ).pack(fill="x", pady=(0, 4))

        self._light_var = tk.DoubleVar(value=self._light_scale)
        holder = tk.Frame(parent, bg=theme.surface)
        holder.pack(fill="x", pady=(4, 0))
        head = tk.Frame(holder, bg=theme.surface)
        head.pack(fill="x")
        tk.Label(
            head, text=self._t("Light intensity"), bg=theme.surface, fg=theme.foreground,
            font=self._type.font("2xs", weight="bold"), anchor="w",
        ).pack(side="left")
        self._light_label = tk.Label(
            head, text="", bg=theme.surface, fg=theme.text_dim,
            font=self._type.font("2xs"), anchor="e",
        )
        self._light_label.pack(side="right")
        scale = tk.Scale(
            holder, from_=0.2, to=2.5, resolution=0.05, orient="horizontal",
            variable=self._light_var, showvalue=False, highlightthickness=0, borderwidth=0,
            troughcolor=theme.surface_raised, bg=theme.surface,
            activebackground=theme.primary, length=320,
        )
        scale.pack(fill="x", pady=(1, 0))
        self._light_var.trace_add("write", _light_trace(self._on_light))
        self._button(parent, self._t("Reset the lighting"), self._reset_lighting).pack(
            fill="x", pady=(6, 0)
        )
        self._sync_light_label()

    def _on_light(self) -> None:
        if self._syncing:
            return
        try:
            self._light_scale = float(self._light_var.get())
        except (tk.TclError, ValueError):
            return
        self._sync_light_label()
        self._schedule_render()

    def _sync_light_label(self) -> None:
        try:
            self._light_label.configure(text=f"{self._light_scale:.2f}")
        except (tk.TclError, AttributeError):
            pass

    def _reset_lighting(self) -> None:
        self._syncing = True
        try:
            self._light_var.set(1.0)
        except tk.TclError:
            pass
        finally:
            self._syncing = False
        self._light_scale = 1.0
        self._sync_light_label()
        self._render_now()

    def _build_camera_section(self, parent: tk.Frame) -> None:
        """The camera tool: one-click angles, free orbit sliders, and drag-to-look.

        The user asked for a tool that moves the viewpoint around the figure in
        every direction, so this section offers both: named angles for the common
        views, and azimuth/elevation/zoom sliders for any other. The preview
        itself also accepts a click-and-drag, so the camera can be turned the way
        a 3D program turns it.
        """
        theme = self.theme
        tk.Label(
            parent,
            text=self._t(
                "Turn the camera around the body. The figure and its pose stay as "
                "they are. Pick an angle, drag the sliders, or click and drag "
                "directly on the picture."
            ),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        ).pack(fill="x", pady=(0, 4))

        grid = tk.Frame(parent, bg=theme.surface)
        grid.pack(fill="x")
        for preset_key, title in self.service.body_camera_presets():
            self._button(grid, title, _binder(self._apply_camera_preset, preset_key)).pack(
                side="top", fill="x", pady=1
            )

        self._camera_azimuth_var = tk.DoubleVar(value=self._camera_azimuth)
        self._camera_elevation_var = tk.DoubleVar(value=self._camera_elevation)
        self._camera_zoom_var = tk.DoubleVar(value=self._camera_zoom)
        self._camera_labels: dict[str, tk.Label] = {}
        self._camera_scales: list[tk.Scale] = []
        for key, label, variable, low, high, step in (
            ("azimuth", "Turn (left / right)", self._camera_azimuth_var, -180.0, 180.0, 1.0),
            ("elevation", "Height (up / down)", self._camera_elevation_var, -85.0, 85.0, 1.0),
            ("zoom", "Zoom (near / far)", self._camera_zoom_var, 0.35, 3.0, 0.01),
        ):
            holder = tk.Frame(parent, bg=theme.surface)
            holder.pack(fill="x", pady=(4, 0))
            head = tk.Frame(holder, bg=theme.surface)
            head.pack(fill="x")
            tk.Label(
                head, text=self._t(label), bg=theme.surface, fg=theme.foreground,
                font=self._type.font("2xs", weight="bold"), anchor="w",
            ).pack(side="left")
            value_label = tk.Label(
                head, text="", bg=theme.surface, fg=theme.text_dim,
                font=self._type.font("2xs"), anchor="e",
            )
            value_label.pack(side="right")
            self._camera_labels[key] = value_label
            scale = tk.Scale(
                holder, from_=low, to=high, resolution=step, orient="horizontal",
                variable=variable, showvalue=False, highlightthickness=0, borderwidth=0,
                troughcolor=theme.surface_raised, bg=theme.surface,
                activebackground=theme.primary, length=320,
            )
            scale.pack(fill="x", pady=(1, 0))
            self._camera_scales.append(scale)
            variable.trace_add("write", _camera_trace(self._on_camera, key, variable))

        self._button(
            parent, self._t("Reset the camera"), self._reset_camera, variant="primary"
        ).pack(fill="x", pady=(6, 0))
        self._sync_camera_labels()

    def _on_camera(self, key: str, variable: tk.DoubleVar) -> None:
        if self._syncing:
            return
        try:
            value = float(variable.get())
        except (tk.TclError, ValueError):
            return
        if key == "azimuth":
            self._camera_azimuth = value
        elif key == "elevation":
            self._camera_elevation = value
        else:
            self._camera_zoom = value
        self._sync_camera_labels()
        self._schedule_render()

    def _sync_camera_labels(self) -> None:
        labels = getattr(self, "_camera_labels", {})
        values = {
            "azimuth": f"{self._camera_azimuth:.0f}°",
            "elevation": f"{self._camera_elevation:.0f}°",
            "zoom": f"{self._camera_zoom:.2f}×",
        }
        for key, text in values.items():
            label = labels.get(key)
            if label is not None:
                try:
                    label.configure(text=text)
                except tk.TclError:
                    pass

    def _set_camera(
        self, *, azimuth: float | None = None, elevation: float | None = None, zoom: float | None = None
    ) -> None:
        """Move the camera and push the new values onto the sliders, then render."""
        if azimuth is not None:
            self._camera_azimuth = max(-180.0, min(180.0, azimuth))
        if elevation is not None:
            self._camera_elevation = max(-85.0, min(85.0, elevation))
        if zoom is not None:
            self._camera_zoom = max(0.35, min(3.0, zoom))
        self._syncing = True
        try:
            self._camera_azimuth_var.set(round(self._camera_azimuth, 2))
            self._camera_elevation_var.set(round(self._camera_elevation, 2))
            self._camera_zoom_var.set(round(self._camera_zoom, 2))
        except (tk.TclError, AttributeError):
            pass
        finally:
            self._syncing = False
        self._sync_camera_labels()
        self._render_now()

    def _apply_camera_preset(self, key: str) -> None:
        try:
            azimuth, elevation = self.service.body_camera_preset(key)
        except KeyError as error:
            self._set_status(str(error))
            return
        self._set_camera(azimuth=azimuth, elevation=elevation)
        self._set_status(f"Camera set to {key}.")

    def _reset_camera(self) -> None:
        self._set_camera(azimuth=0.0, elevation=0.0, zoom=1.0)
        self._set_status("Camera reset to the front view.")

    # -- drag to orbit ----------------------------------------------------

    def _on_preview_press(self, event: Any) -> None:
        self._drag_origin = (event.x, event.y)
        self._drag_angles = (self._camera_azimuth, self._camera_elevation)
        try:
            self._canvas.configure(cursor="fleur")
        except tk.TclError:
            pass

    def _on_preview_drag(self, event: Any) -> None:
        if self._drag_origin is None or self._drag_angles is None:
            return
        start_x, start_y = self._drag_origin
        base_azimuth, base_elevation = self._drag_angles
        self._camera_azimuth = max(-180.0, min(180.0, base_azimuth + (event.x - start_x) * 0.6))
        self._camera_elevation = max(
            -85.0, min(85.0, base_elevation - (event.y - start_y) * 0.6)
        )
        self._syncing = True
        try:
            self._camera_azimuth_var.set(round(self._camera_azimuth, 2))
            self._camera_elevation_var.set(round(self._camera_elevation, 2))
        except (tk.TclError, AttributeError):
            pass
        finally:
            self._syncing = False
        self._sync_camera_labels()
        self._schedule_render()

    def _on_preview_release(self, _event: Any) -> None:
        self._drag_origin = None
        self._drag_angles = None
        try:
            self._canvas.configure(cursor="")
        except tk.TclError:
            pass

    # -- the imported / edited model --------------------------------------

    def _build_figures_section(self, parent: tk.Frame) -> None:
        """The four ready-made figures: woman, girl, man, boy.

        The studio opens on one of these four -- chosen from the character's own
        gender and age -- instead of a single generic figure, so there is always a
        clear, complete body to start from. A user who has a ready-made model (a DAZ
        3D export, a MakeHuman OBJ, or any OBJ/STL/PLY mesh) imports it into one of
        the four slots, and that slot then shows the imported model.
        """
        theme = self.theme
        tk.Label(
            parent,
            text=self._t(
                "Start from one of four complete bodies — a woman, a girl, a man, or "
                "a boy. The one matching the character is chosen for you. You can "
                "also import a ready-made model (OBJ/STL/PLY) into any of the four."
            ),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        ).pack(fill="x", pady=(0, 4))

        self._figure_label = tk.Label(
            parent,
            text="",
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        )
        self._figure_label.pack(fill="x", pady=(0, 4))

        row = tk.Frame(parent, bg=theme.surface)
        row.pack(fill="x")
        self._figure_buttons.clear()
        for slot, title, _imported in self.service.figure_slots(language=self._language):
            button = self._button(row, title, _binder(self._show_figure_slot, slot))
            self._figure_buttons[slot] = button

        self._button(
            parent, self._t("Import a model into this figure…"), self._import_figure_model
        ).pack(fill="x", pady=(4, 1))
        self._button(
            parent,
            self._t("Edit this figure (resize, add parts)"),
            self._edit_figure_slot,
        ).pack(fill="x", pady=1)
        self._button(
            parent, self._t("Remove the imported model"), self._clear_figure_slot
        ).pack(fill="x", pady=1)
        self._refresh_figure_controls()

    def _build_model_section(self, parent: tk.Frame) -> None:
        """Import a ready-made human model, show it, and edit it part by part.

        The user asked for exactly this: open a mesh the project did not build,
        see it in the window, change the size or shape of any part, and add a
        missing part. The engine is :mod:`core.body_editor` (through the
        service); the window only collects the choice and shows the result.
        """
        theme = self.theme
        tk.Label(
            parent,
            text=self._t(
                "Open a ready-made model (OBJ, STL, or PLY) to see and edit it here, "
                "or turn the built body into an editable model. Then pick a part and "
                "resize, move, or rotate it — or add a missing part."
            ),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        ).pack(fill="x", pady=(0, 4))

        self._model_label = tk.Label(
            parent,
            text="Showing the built figure.",
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        )
        self._model_label.pack(fill="x", pady=(0, 4))

        self._button(
            parent, self._t("Import a model…"), self._import_model
        ).pack(fill="x", pady=1)
        self._button(
            parent, self._t("Use the built body as the model"), self._use_figure_as_model
        ).pack(fill="x", pady=1)
        self._button(
            parent, self._t("Back to the built figure"), self._clear_model
        ).pack(fill="x", pady=1)

        tk.Label(
            parent,
            text=self._t("Part to edit"),
            bg=theme.surface,
            fg=theme.foreground,
            font=self._type.font("2xs", weight="bold"),
            anchor="w",
        ).pack(fill="x", pady=(6, 0))
        self._region_var = tk.StringVar(value="")
        self._region_menu = tk.OptionMenu(parent, self._region_var, "")
        self._region_menu.configure(
            bg=theme.surface_raised,
            fg=theme.foreground,
            activebackground=theme.primary,
            activeforeground=theme.base,
            highlightthickness=0,
            borderwidth=0,
            anchor="w",
            font=self._type.font("2xs"),
        )
        self._region_menu["menu"].configure(bg=theme.surface_raised, fg=theme.foreground)
        self._region_menu.pack(fill="x", pady=(1, 4))
        self._fill_region_menu()

        for key, label, low, high, step in (
            ("scale_x", "Part width", 0.5, 2.0, 0.05),
            ("scale_y", "Part height", 0.5, 2.0, 0.05),
            ("scale_z", "Part depth", 0.5, 2.0, 0.05),
            ("move_x", "Move left / right", -0.3, 0.3, 0.005),
            ("move_y", "Move up / down", -0.3, 0.3, 0.005),
            ("move_z", "Move forward / back", -0.3, 0.3, 0.005),
            ("rotate_y", "Rotate the part", -90.0, 90.0, 1.0),
        ):
            holder = tk.Frame(parent, bg=theme.surface)
            holder.pack(fill="x", pady=(4, 0))
            head = tk.Frame(holder, bg=theme.surface)
            head.pack(fill="x")
            tk.Label(
                head, text=self._t(label), bg=theme.surface, fg=theme.foreground,
                font=self._type.font("2xs", weight="bold"), anchor="w",
            ).pack(side="left")
            value_label = tk.Label(
                head, text="", bg=theme.surface, fg=theme.text_dim,
                font=self._type.font("2xs"), anchor="e",
            )
            value_label.pack(side="right")
            self._edit_labels[key] = value_label
            variable = tk.DoubleVar(value=1.0 if key.startswith("scale") else 0.0)
            self._edit_vars[key] = variable
            self._edit_defaults[key] = variable.get()
            scale = tk.Scale(
                holder, from_=low, to=high, resolution=step, orient="horizontal",
                variable=variable, showvalue=False, highlightthickness=0, borderwidth=0,
                troughcolor=theme.surface_raised, bg=theme.surface,
                activebackground=theme.primary, length=320,
            )
            scale.pack(fill="x", pady=(1, 0))
            self._edit_scales.append(scale)
            variable.trace_add("write", _camera_trace(self._on_edit_slider, key, variable))
        self._sync_edit_labels()

        self._button(
            parent,
            self._t("Apply the part edit"),
            self._apply_part_edit,
            variant="primary",
        ).pack(fill="x", pady=(6, 0))
        self._button(
            parent, self._t("Reset the sliders"), self._reset_edit_sliders
        ).pack(fill="x", pady=1)

        tk.Label(
            parent,
            text=self._t("Shape to add"),
            bg=theme.surface,
            fg=theme.foreground,
            font=self._type.font("2xs", weight="bold"),
            anchor="w",
        ).pack(fill="x", pady=(8, 0))
        self._part_var = tk.StringVar(value="")
        self._part_menu = tk.OptionMenu(parent, self._part_var, "")
        self._part_menu.configure(
            bg=theme.surface_raised,
            fg=theme.foreground,
            activebackground=theme.primary,
            activeforeground=theme.base,
            highlightthickness=0,
            borderwidth=0,
            anchor="w",
            font=self._type.font("2xs"),
        )
        self._part_menu["menu"].configure(bg=theme.surface_raised, fg=theme.foreground)
        self._part_menu.pack(fill="x", pady=(1, 2))
        self._fill_part_menu()
        tk.Label(
            parent,
            text=self._t(
                "Place it where the chosen part is and it fuses into the body as one "
                "skin. Widen 'Add size' for a larger piece."
            ),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        ).pack(fill="x", pady=(0, 2))
        add_row = tk.Frame(parent, bg=theme.surface)
        add_row.pack(fill="x")
        tk.Label(
            add_row, text=self._t("Add size"), bg=theme.surface, fg=theme.foreground,
            font=self._type.font("2xs"), anchor="w",
        ).pack(side="left")
        self._add_size_var = tk.DoubleVar(value=1.0)
        tk.Scale(
            add_row, from_=0.3, to=3.0, resolution=0.05, orient="horizontal",
            variable=self._add_size_var, showvalue=False, highlightthickness=0, borderwidth=0,
            troughcolor=theme.surface_raised, bg=theme.surface,
            activebackground=theme.primary, length=240,
        ).pack(side="right", fill="x", expand=True)
        self._button(
            parent, self._t("Add the part"), self._add_part, variant="primary"
        ).pack(fill="x", pady=(4, 0))

    def _fill_region_menu(self) -> None:
        menu = self._region_menu["menu"]
        menu.delete(0, "end")
        options = self.service.body_model_region_titles()
        if not options:
            return
        if not self._region_var.get():
            self._region_var.set(options[0][0])
        for key, title in options:
            menu.add_command(label=title, command=_binder(self._set_region, key))

    def _fill_part_menu(self) -> None:
        menu = self._part_menu["menu"]
        menu.delete(0, "end")
        options = self.service.body_model_part_shapes()
        if not options:
            return
        if not self._part_var.get():
            self._part_var.set(options[0][0])
        for key, title in options:
            menu.add_command(label=title, command=_binder(self._set_part_shape, key))

    def _set_region(self, key: str) -> None:
        self._region_var.set(key)
        self._reset_edit_sliders()

    def _set_part_shape(self, key: str) -> None:
        self._part_var.set(key)

    def _on_edit_slider(self, key: str, _variable: tk.DoubleVar) -> None:
        self._sync_edit_labels()

    def _sync_edit_labels(self) -> None:
        for key, label in getattr(self, "_edit_labels", {}).items():
            variable = self._edit_vars.get(key)
            if variable is None:
                continue
            try:
                value = float(variable.get())
            except (tk.TclError, ValueError):
                continue
            text = f"{value:.2f}" if key.startswith("scale") else f"{value:+.2f}"
            try:
                label.configure(text=text)
            except tk.TclError:
                pass

    def _reset_edit_sliders(self) -> None:
        for key, variable in self._edit_vars.items():
            try:
                variable.set(self._edit_defaults.get(key, 0.0))
            except tk.TclError:
                pass
        self._sync_edit_labels()

    def _import_model(self) -> None:
        from tkinter import filedialog

        path = filedialog.askopenfilename(
            parent=self.window,
            title="Open a human model",
            filetypes=[
                ("Human models", "*.obj *.stl *.ply"),
                ("Wavefront OBJ", "*.obj"),
                ("STL", "*.stl"),
                ("PLY", "*.ply"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        self._busy_model("Reading the model…", lambda: self.service.load_body_model(path))

    def _use_figure_as_model(self) -> None:
        self._busy_model(
            "Turning the built body into a model…",
            lambda: self.service.body_model_from_figure(self._params),
        )

    def _busy_model(self, message: str, job: Callable[[], Any]) -> None:
        def finish(result: Any, error: Exception | None) -> None:
            if error is not None:
                self._set_status(f"Could not load the model: {error}")
                return
            self._mesh = result
            self._model_label.configure(text=self.service.body_model_summary(result))
            self._set_status("Model ready — pick a part to edit, or add a part.")
            self._render_now()

        self._run_background(message, job, finish)

    def _clear_model(self) -> None:
        self._mesh = None
        self._model_label.configure(text="Showing the built figure.")
        self._set_status("Back to the built figure.")
        self._render_now()

    # -- the four ready-made figures --------------------------------------

    def _refresh_figure_controls(self) -> None:
        """Show which of the four figures is in force and whether it was imported."""
        if not hasattr(self, "_figure_label"):
            return
        title = dict(self.service.figure_slot_titles()).get(self._figure_slot, self._figure_slot)
        self._figure_label.configure(text=f"Showing: {title}.")
        for slot, button in getattr(self, "_figure_buttons", {}).items():
            active = slot == self._figure_slot
            try:
                button.configure(
                    bg=self.theme.primary if active else self.theme.surface_raised,
                    fg=self.theme.primary_foreground if active else self.theme.foreground,
                )
            except tk.TclError:
                pass

    def _show_figure_slot(self, slot: str) -> None:
        """Switch the studio to one of the four ready-made figures.

        The slot's own built-in measurements become the body (so its dials read
        right), and its **imported** model -- if it has one -- becomes the editable
        mesh, so a figure a user imported shows the imported model immediately.
        """
        self._figure_slot = slot
        base = self.service.figure_slot_parameters(slot)
        self._params = base.with_changes(name=self._character_name() or base.name)
        self._mesh = None
        self._refresh_figure_controls()
        self._sync_controls()
        self._set_status(self.service.figure_slot_summary(slot))
        if self.service.figure_slot_has_import(slot):
            self._edit_figure_slot()
        else:
            self._model_label.configure(text="Showing the built figure.")
            self._render_now()

    def _import_figure_model(self) -> None:
        """Import a ready-made model (OBJ/STL/PLY) into the figure in force."""
        from tkinter import filedialog

        path = filedialog.askopenfilename(
            parent=self.window,
            title="Import a ready-made human model into this figure",
            filetypes=[
                ("Human models", "*.obj *.stl *.ply"),
                ("Wavefront OBJ", "*.obj"),
                ("STL", "*.stl"),
                ("PLY", "*.ply"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        slot = self._figure_slot

        def job() -> Any:
            return self.service.import_figure_model(slot, path)

        def finish(result: Any, error: Exception | None) -> None:
            if error is not None:
                self._set_status(f"Could not import the model: {error}")
                return
            self._refresh_figure_controls()
            self._set_status(
                f"Imported into the {slot} figure: {getattr(result, 'filename', '')}."
            )
            # Load the imported model as the editable mesh, so the user can reshape
            # it at once (and the preview shows the imported figure, not the built one).
            self._edit_figure_slot()

        self._run_background("Importing the model…", job, finish)

    def _clear_figure_slot(self) -> None:
        """Forget this figure's imported model (it falls back to the built-in)."""
        slot = self._figure_slot
        removed = self.service.clear_figure_slot(slot)
        self._refresh_figure_controls()
        self._set_status(
            f"Removed the imported model from the {slot} figure."
            if removed
            else f"The {slot} figure had no imported model."
        )
        self._render_now()

    def _edit_figure_slot(self) -> None:
        """Load this figure as an editable model, so its parts can be reshaped."""
        slot = self._figure_slot
        self._busy_model(
            "Loading the figure as a model…",
            lambda: self.service.figure_slot_mesh(slot),
        )

    def _apply_part_edit(self) -> None:
        if self._mesh is None:
            self._set_status("Import a model or turn the built body into one first.")
            return
        region_key = self._region_var.get()
        if not region_key:
            self._set_status("Pick the part to edit.")
            return
        scale: tuple[float, float, float] = (
            float(self._edit_vars["scale_x"].get()),
            float(self._edit_vars["scale_y"].get()),
            float(self._edit_vars["scale_z"].get()),
        )
        move: tuple[float, float, float] = (
            float(self._edit_vars["move_x"].get()),
            float(self._edit_vars["move_y"].get()),
            float(self._edit_vars["move_z"].get()),
        )
        rotate: tuple[float, float, float] = (0.0, float(self._edit_vars["rotate_y"].get()), 0.0)
        mesh = self._mesh
        params = self._params

        def job() -> Any:
            return self.service.edit_body_model_region(
                mesh, params, region_key, scale=scale, move=move, rotate=rotate
            )

        def finish(result: Any, error: Exception | None) -> None:
            if error is not None:
                self._set_status(f"Could not edit the part: {error}")
                return
            self._mesh = result
            self._model_label.configure(text=self.service.body_model_summary(result))
            self._set_status(f"Applied the edit to {region_key}.")
            self._reset_edit_sliders()
            self._render_now()

        self._run_background("Editing the part…", job, finish)

    def _add_part(self) -> None:
        if self._mesh is None:
            self._set_status("Import a model or turn the built body into one first.")
            return
        shape = self._part_var.get()
        if not shape:
            self._set_status("Pick the shape to add.")
            return
        centre = self._region_centre(self._region_var.get())
        try:
            size = 0.09 * float(self._add_size_var.get())
        except (tk.TclError, ValueError):
            size = 0.09
        mesh = self._mesh

        def job() -> Any:
            return self.service.add_body_model_part(mesh, shape=shape, centre=centre, size=size)

        def finish(result: Any, error: Exception | None) -> None:
            if error is not None:
                self._set_status(f"Could not add the part: {error}")
                return
            self._mesh = result
            self._model_label.configure(text=self.service.body_model_summary(result))
            self._set_status(f"Added a {shape} part.")
            self._render_now()

        self._run_background("Adding the part…", job, finish)

    def _region_centre(self, region_key: str) -> tuple[float, float, float]:
        """The centre of a named region, so a new part is added where it belongs."""
        for region in self.service.body_model_region_objects(self._params):
            if region.key == region_key:
                return tuple(region.centre)  # type: ignore[return-value]
        return (0.0, self._params.height * 0.5, 0.0)

    def _build_pose_section(self, parent: tk.Frame) -> None:
        theme = self.theme
        tk.Label(
            parent,
            text=self._t("Choose a ready-made position, or describe one in words."),
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=340,
        ).pack(fill="x", pady=(0, 4))
        grid = tk.Frame(parent, bg=theme.surface)
        grid.pack(fill="x")
        for pose_key, title in self.service.body_poses(language=self._language):
            self._button(grid, title, _binder(self._set_pose, pose_key)).pack(
                side="top", fill="x", pady=1
            )

        field = tk.Frame(parent, bg=theme.surface)
        field.pack(fill="x", pady=(6, 0))
        self._pose_var = tk.StringVar(value="")
        entry = tk.Entry(
            field,
            textvariable=self._pose_var,
            relief="flat",
            borderwidth=1,
            highlightthickness=0,
            bg=theme.surface_raised,
            fg=theme.foreground,
            insertbackground=theme.foreground,
            font=self._type.font("2xs"),
        )
        entry.pack(fill="x", ipady=3)
        entry.bind("<Return>", lambda _event: self._apply_pose_text())
        self._button(
            field, self._t("Apply the described pose"), self._apply_pose_text,
            variant="primary",
        ).pack(fill="x", pady=(4, 0))

    def _build_dial(self, parent: tk.Frame, dial: Any) -> None:
        theme = self.theme
        holder = tk.Frame(parent, bg=theme.surface)
        holder.pack(fill="x", pady=2)
        self._dial_holders[dial.key] = holder
        head = tk.Frame(holder, bg=theme.surface)
        head.pack(fill="x")
        tk.Label(
            head,
            text=dial.label,
            bg=theme.surface,
            fg=theme.foreground,
            font=self._type.font("2xs", weight="bold"),
            anchor="w",
        ).pack(side="left")
        value_label = tk.Label(
            head,
            text="",
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="e",
        )
        value_label.pack(side="right")
        self._dial_labels[dial.key] = value_label

        if dial.kind == "colour":
            colour_var = self._colour_vars.setdefault(dial.key, tk.StringVar(value=""))
            field = tk.Frame(holder, bg=theme.surface)
            field.pack(fill="x", pady=(2, 0))
            swatch = tk.Canvas(
                field, width=22, height=16, bg=theme.surface_raised, highlightthickness=1,
                highlightbackground=theme.border_subtle,
            )
            swatch.pack(side="left")
            self._swatches[dial.key] = swatch
            entry = tk.Entry(
                field, textvariable=colour_var, relief="flat", borderwidth=1, highlightthickness=0,
                bg=theme.surface_raised, fg=theme.foreground, insertbackground=theme.foreground,
                font=self._type.font("2xs"),
            )
            entry.pack(side="left", fill="x", expand=True, padx=(6, 0), ipady=3)
            colour_var.trace_add("write", _colour_trace(self._on_colour, dial.key, colour_var))
            return

        if dial.kind == "choice":
            current = str(getattr(self._params, dial.key, "") or "")
            var = tk.StringVar(value=current)
            value_label.configure(text="")
            choices = tuple(str(choice) for choice in getattr(dial, "choices", ()) or ())
            menu = tk.OptionMenu(holder, var, *(choices or (current,)))
            menu.configure(
                bg=theme.surface_raised,
                fg=theme.foreground,
                activebackground=theme.interactive_hover,
                activeforeground=theme.foreground,
                highlightthickness=0,
                relief="flat",
                font=self._type.font("2xs"),
            )
            menu["menu"].configure(
                bg=theme.surface_raised,
                fg=theme.foreground,
                activebackground=theme.interactive_hover,
                activeforeground=theme.foreground,
                font=self._type.font("2xs"),
            )
            menu.pack(fill="x", pady=(2, 0))

            var.trace_add("write", lambda *_a, k=dial.key: self._on_choice(k, var.get()))
            self._choice_vars[dial.key] = var
            return

        dial_var = self._dial_vars.setdefault(dial.key, tk.DoubleVar(value=0.0))
        scale = tk.Scale(
            holder,
            from_=dial.minimum,
            to=dial.maximum,
            resolution=dial.step,
            orient="horizontal",
            variable=dial_var,
            showvalue=False,
            highlightthickness=0,
            borderwidth=0,
            troughcolor=theme.surface_raised,
            bg=theme.surface,
            activebackground=theme.primary,
            length=320,
        )
        scale.pack(fill="x", pady=(1, 0))
        dial_var.trace_add("write", _dial_trace(self._on_dial, dial.key, dial_var))

    # -- centre -----------------------------------------------------------

    def _build_centre(self, parent: tk.Frame) -> None:
        theme = self.theme
        head = tk.Frame(parent, bg=theme.base)
        head.pack(fill="x", padx=16, pady=(12, 4))
        titles = tk.Frame(head, bg=theme.base)
        titles.pack(side="left", fill="x", expand=True)
        self._name_label = tk.Label(
            titles,
            text="",
            bg=theme.base,
            fg=theme.contrast,
            font=self._type.font("heading3", weight="bold"),
            anchor="w",
        )
        self._name_label.pack(anchor="w")
        self._summary_label = tk.Label(
            titles,
            text="",
            bg=theme.base,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=600,
        )
        self._summary_label.pack(anchor="w")

        # The language switch: one window, two languages, no reopening. Every
        # title the window owns is looked up in the chosen language.
        switch = tk.Frame(head, bg=theme.base)
        switch.pack(side="right", anchor="ne")
        for code, label in (("en", "English"), ("ar", "العربية")):
            button = self._button(
                switch, self._t(label), _binder(self._set_language, code)
            )
            button.pack(side="left", padx=(4, 0))
            if code == self._language:
                try:
                    button.configure(relief="sunken")
                except tk.TclError:
                    pass

        # A compact figure read-out: the age figure, its height, its build and its
        # pose, so the professional user always knows exactly what is on screen.
        self._info_label = tk.Label(
            parent,
            text="",
            bg=theme.base,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=680,
        )
        self._info_label.pack(fill="x", padx=16)

        views = tk.Frame(parent, bg=theme.base)
        views.pack(fill="x", padx=16, pady=(4, 4))
        for view_key, label in _VIEW_BUTTONS:
            self._button(views, self._t(label), _binder(self._set_view, view_key))

        # The action row and the honesty note are packed **before** the expanding
        # preview, anchored to the bottom: a widget packed after a ``fill="both",
        # expand=True`` sibling is left with no space and is never mapped, which is
        # how Render / Use as the picture / Close had become unreachable.
        actions = tk.Frame(parent, bg=theme.base)
        actions.pack(side="bottom", fill="x", padx=16, pady=(0, 8))
        self._action_row = actions
        self._button(actions, self._t("Render"), self._render_now, variant="primary")
        self._button(actions, self._t("Use as the picture"), self._use_as_avatar)
        self._button(actions, self._t("Reset the shape"), self._reset_shape)
        self._button(actions, self._t("Close"), self._close)

        note = tk.Label(
            parent,
            text=self._t(
                "A parametric figure drawn locally by the project's own CPU rasteriser: "
                "a subdivided, smooth-shaded mesh with per-part colour — not a licensed "
                "likeness, a photograph, or a commercial render."
            ),
            bg=theme.base,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=680,
        )
        note.pack(side="bottom", fill="x", padx=16, pady=(0, 8))

        stage = tk.Frame(parent, bg=theme.surface_raised)
        stage.pack(fill="both", expand=True, padx=16, pady=(4, 8))
        self._canvas = tk.Label(
            stage,
            text="Rendering the body…",
            bg=theme.surface_raised,
            fg=theme.text_dim,
            font=self._type.font("sm"),
        )
        self._canvas.pack(fill="both", expand=True)
        # Click-and-drag on the picture turns the camera, so the viewpoint can be
        # moved the way a 3D program moves it.
        self._canvas.bind("<ButtonPress-1>", self._on_preview_press)
        self._canvas.bind("<B1-Motion>", self._on_preview_drag)
        self._canvas.bind("<ButtonRelease-1>", self._on_preview_release)

    # -- control helpers --------------------------------------------------

    def _button(self, parent: tk.Misc, text: str, command: Callable[[], None], *, variant: str = "secondary") -> tk.Button:
        """A themed button, **placed** in its row.

        The control is packed here so a caller that does not chain its own
        ``.pack(...)`` still shows it: an unplaced Tk widget has no geometry
        manager, so it is never drawn and can never be clicked -- which is how the
        body window's Render / Use as the picture / templates / views controls all
        ended up invisible. A caller that packs it again only re-applies the
        geometry (``pack`` is idempotent).
        """
        from gui.components import button

        widget = button(
            parent, text=text, command=command, theme=self.theme,
            typography=self._type, variant=variant,
        )
        if not widget.winfo_manager():
            widget.pack(side="left", padx=(0, 6), pady=1)
        return widget

    def _sync_controls(self) -> None:
        """Push the current parameters onto every control (a read of the dials)."""
        self._syncing = True
        try:
            for dial in self._all_dials():
                value = getattr(self._params, dial.key)
                if dial.kind == "colour":
                    colour_var = self._colour_vars.get(dial.key)
                    if colour_var is not None:
                        colour_var.set(_colour_text(value))
                    self._paint_swatch(dial.key)
                    continue
                if dial.kind == "choice":
                    choice_var = self._choice_vars.get(dial.key)
                    if choice_var is not None:
                        try:
                            choice_var.set(str(value or ""))
                        except tk.TclError:
                            pass
                    continue
                dial_var = self._dial_vars.get(dial.key)
                if dial_var is not None:
                    try:
                        dial_var.set(round(float(value), 4))
                    except tk.TclError:
                        pass
                label = self._dial_labels.get(dial.key)
                if label is not None:
                    try:
                        label.configure(text=f"{float(value):.2f}")
                    except (tk.TclError, ValueError):
                        pass
        finally:
            self._syncing = False
        self._refresh_summary()

    def _all_dials(self) -> tuple[Any, ...]:
        dials: list[Any] = []
        for _key, _title, group in self.service.body_dial_groups():
            dials.extend(group)
        return tuple(dials)

    def _paint_swatch(self, key: str) -> None:
        swatch = self._swatches.get(key)
        if swatch is None:
            return
        value = getattr(self._params, key, None)
        if not isinstance(value, tuple):
            return
        try:
            swatch.configure(bg=_hex(value))
        except tk.TclError:
            pass

    # -- dial callbacks ---------------------------------------------------

    def _on_dial(self, key: str, var: tk.DoubleVar) -> None:
        if self._syncing:
            return
        try:
            value = float(var.get())
        except (tk.TclError, ValueError):
            return
        self._remember(key)
        try:
            self._params = self.service.set_body_dial(self._params, key, value)
        except KeyError:
            return
        label = self._dial_labels.get(key)
        if label is not None:
            try:
                label.configure(text=f"{value:.2f}")
            except tk.TclError:
                pass
        self._refresh_summary()
        self._schedule_render()

    def _on_choice(self, key: str, value: str) -> None:
        if self._syncing:
            return
        try:
            self._params = self.service.set_body_dial(self._params, key, value)
        except (KeyError, ValueError):
            return
        self._refresh_summary()
        self._render_now()

    def _on_colour(self, key: str, var: tk.StringVar) -> None:
        if self._syncing:
            return
        try:
            raw = var.get()
        except tk.TclError:
            return
        colour = _parse_colour(raw)
        if colour is None:
            return
        self._remember(key)
        try:
            self._params = self.service.set_body_dial(self._params, key, colour)
        except KeyError:
            return
        self._paint_swatch(key)
        self._schedule_render()

    def _set_build(self, key: str) -> None:
        self._remember()
        try:
            self._params = self.service.set_body_dial(self._params, "build", key)
        except KeyError:
            return
        self._sync_controls()
        self._render_now()

    def _set_pose(self, key: str) -> None:
        self._remember()
        try:
            self._params = self.service.set_body_pose(self._params, key)
        except KeyError as error:
            self._set_status(str(error))
            return
        self._set_status(f"Pose set to {key}.")
        if key == "lying":
            # A lying figure is seen from above; a front camera would look at its
            # soles. Only the *gallery* choice moves the camera -- an orbit the
            # user set is otherwise left alone.
            self._apply_camera_preset("top")
        self._render_now()

    def _apply_pose_text(self) -> None:
        try:
            text = self._pose_var.get()
        except tk.TclError:
            return
        self._remember()
        self._params, message = self.service.apply_body_pose_instruction(self._params, text)
        self._set_status(message)
        self._render_now()

    def _apply_preset(self, key: str) -> None:
        self._remember()
        try:
            self._params = self.service.apply_body_preset(self._params, key)
        except KeyError as error:
            self._set_status(str(error))
            return
        # A gallery figure becomes the current figure; a build family leaves the
        # gallery choice as it was, so the read-out never claims a wrong age.
        if self.service.body_gallery_figure(key) is not None:
            self._gallery_key = key
        self._sync_controls()
        self._refresh_gallery_controls()
        self._set_status(f"Template applied: {key}.")
        self._render_now()

    def _reset_shape(self) -> None:
        self._remember()
        self._params = self.service.body_parameters(self.character_id)
        self._gallery_key = self.service.character_gallery_figure(self.character_id)
        self._sync_controls()
        self._refresh_gallery_controls()
        self._set_status("Shape reset to the character's starting body.")
        self._render_now()

    def _set_view(self, key: str) -> None:
        self._view = key if key in ("full", "face") else "full"
        self._render_now()

    # -- FR-CCE templates and persistence ---------------------------------

    def _refresh_template_controls(self) -> None:
        """Show which of the four templates the body is on, and mark its button."""
        if not hasattr(self, "_template_label"):
            return
        try:
            titles = dict(self.service.character_templates())
        except Exception:
            titles = {}
        title = titles.get(self._template_id, self._template_id)
        config = self.service.character_body_config(self.character_id)
        saved = " · saved body" if config is not None else " · not saved yet"
        try:
            self._template_label.configure(text=f"Template: {title}{saved}")
        except tk.TclError:
            pass
        for key, button in getattr(self, "_template_buttons", {}).items():
            try:
                button.configure(relief="sunken" if key == self._template_id else "raised")
            except tk.TclError:
                pass

    def _select_template(self, key: str) -> None:
        """Open the body on one of the four templates (a fresh body from it)."""
        try:
            self._params = self.service.set_character_body_template(self.character_id, key)
        except KeyError as error:
            self._set_status(str(error))
            return
        self._template_id = key
        self._sync_controls()
        self._refresh_template_controls()
        self._set_status(f"Template: {dict(self.service.character_templates()).get(key, key)}.")
        self._render_now()

    def _regenerate_template(self) -> None:
        """Rebuild the body from its template's defaults (the saved body kept)."""
        try:
            self._params = self.service.set_character_body_template(
                self.character_id, self._template_id
            )
        except KeyError as error:
            self._set_status(str(error))
            return
        self._sync_controls()
        self._set_status("Regenerated from the template's defaults.")
        self._render_now()

    def _save_character_body(self) -> None:
        """Save this character's own body (its template and every dial)."""
        try:
            config = self.service.save_character_body(self.character_id, self._params)
        except Exception as error:
            self._set_status(f"Could not save the body: {error}")
            return
        self._refresh_template_controls()
        self._notify()
        self._set_status(
            f"Saved {getattr(config, 'character_id', self.character_id)}'s body "
            f"({getattr(config, 'template_id', self._template_id)})."
        )

    def _restore_character_body(self) -> None:
        """Restore the character's saved body (its last save), if there is one."""
        config = self.service.character_body_config(self.character_id)
        if config is None:
            self._set_status("No saved body for this character yet — press Save first.")
            return
        saved = self.service.character_body_parameters(self.character_id)
        if saved is None:
            self._set_status("The saved body could not be read.")
            return
        self._params = saved
        self._template_id = config.template_id
        self._sync_controls()
        self._refresh_template_controls()
        self._set_status("Restored the saved body.")
        self._render_now()

    def _save_preset(self) -> None:
        """Save the current body as a named preset the user can return to."""
        from tkinter import simpledialog

        name = simpledialog.askstring(
            "Save custom preset", "A name for this body preset:", parent=self.window
        )
        if not name or not name.strip():
            return
        try:
            preset = self.service.save_body_preset_for(
                name.strip(), name.strip(), self._template_id, self._params
            )
        except Exception as error:
            self._set_status(f"Could not save the preset: {error}")
            return
        self._set_status(f"Saved preset: {getattr(preset, 'title', name)}.")

    def _load_preset(self) -> None:
        """Apply a saved body preset to the current body."""
        presets = self.service.body_preset_names()
        if not presets:
            self._set_status("No saved presets yet — use Save custom preset first.")
            return
        from gui.choice_dialog import ask_choice

        labels = dict(presets)
        chosen = ask_choice(
            self.window,
            title="Load custom preset",
            prompt="Choose a saved body preset:",
            values=list(labels.values()),
            theme=self.theme,
        )
        if not chosen:
            return
        preset_id = next((pid for pid, title in labels.items() if title == chosen), "")
        if not preset_id:
            return
        loaded = self.service.apply_body_preset_instance(self._params, preset_id)
        if loaded is None:
            self._set_status("That preset could not be read.")
            return
        self._params = loaded
        self._sync_controls()
        self._set_status(f"Preset applied: {chosen}.")
        self._render_now()

    # -- rendering --------------------------------------------------------

    def _cancel_pending_render(self) -> None:
        """Cancel the debounce ticket, if one is pending (a no-op otherwise)."""
        ticket = self._pending_render
        if ticket is None:
            return
        try:
            self.window.after_cancel(ticket)
        except (tk.TclError, ValueError):
            pass
        self._pending_render = None

    def _schedule_render(self) -> None:
        """Coalesce a burst of dial changes into one render (a short debounce)."""
        self._cancel_pending_render()
        try:
            self._pending_render = self.window.after(220, self._render_now)
        except tk.TclError:
            self._pending_render = None

    def _render_now(self) -> None:
        self._cancel_pending_render()
        if self._closed:
            return
        if self._busy:
            # A render is already running (a fast drag emits many requests). Mark
            # the state dirty so the *latest* camera/pose is rendered as soon as
            # the current one finishes, instead of the last change being dropped.
            self._render_dirty = True
            return
        self._render_dirty = False
        params = self._params
        view = self._view
        width, height = _PREVIEW_WIDTH, _PREVIEW_HEIGHT
        azimuth = self._camera_azimuth
        elevation = self._camera_elevation
        zoom = self._camera_zoom
        light_scale = self._light_scale

        mesh = self._mesh

        def job() -> bytes:
            return self.service.render_body(
                params,
                view=view,
                width=width,
                height=height,
                azimuth=azimuth,
                elevation=elevation,
                zoom=zoom,
                light_scale=light_scale,
                mesh=mesh,
            )

        self._run_background("Rendering the body…", job, self._on_rendered)

    def _on_rendered(self, data: bytes, error: Exception | None) -> None:
        if error is not None:
            self._set_status(f"Could not render: {error}")
            return
        self._preview_png = data or b""
        self._show_preview()
        self._name_label.configure(text=self._character_name() or "Body")
        if self._summary_label is not None:
            self._summary_label.configure(text=self.service.body_summary(self._params))
        self._refresh_summary()
        self._refresh_template_controls()
        self._refresh_gallery_controls()
        self._set_status(
            f"Rendered {_PREVIEW_WIDTH}x{_PREVIEW_HEIGHT} ({len(self._preview_png)} bytes)."
        )

    def _show_preview(self) -> None:
        if not self._preview_png:
            self._canvas.configure(image="", text="Nothing to show yet.")
            return
        try:
            self._photo = tk.PhotoImage(data=base64.b64encode(self._preview_png))
        except tk.TclError:
            self._photo = None
            self._canvas.configure(image="", text="The render could not be shown.")
            return
        self._canvas.configure(image=self._photo, text="")

    # -- actions ----------------------------------------------------------

    def _use_as_avatar(self) -> None:
        params = self._params
        character_id = self.character_id

        def job() -> Any:
            return self.service.use_body_as_avatar(character_id, params)

        def finish(result: Any, error: Exception | None) -> None:
            if error is not None:
                self._set_status(f"Could not set the picture: {error}")
                return
            self._set_status(getattr(result, "describe", lambda: "Picture set.")())
            self._notify()

        self._run_background("Storing the picture…", job, finish)

    def _notify(self) -> None:
        if self._on_changed is not None:
            try:
                self._on_changed(self.character_id)
            except Exception:
                pass

    # -- worker thread ----------------------------------------------------

    def _run_background(
        self,
        message: str,
        job: Callable[[], Any],
        finish: Callable[[Any, Exception | None], None],
    ) -> None:
        self._busy = True
        self._jobs += 1
        self._set_status(message)
        try:
            self._spinner.pack(side="right", padx=8)
            self._spinner.start(12)
        except tk.TclError:
            pass

        def run() -> None:
            try:
                self._results.put((finish, job(), None))
            except Exception as error:  # a failed job is reported, never raised
                self._results.put((finish, None, error))

        threading.Thread(target=run, daemon=True).start()
        if self._pump_ticket is None:
            self._pump_ticket = self.window.after(60, self._pump_results)

    def _pump_results(self) -> None:
        self._pump_ticket = None
        drained = 0
        while True:
            try:
                finish, result, error = self._results.get_nowait()
            except queue.Empty:
                break
            # A render and a part edit can be queued together; every finished job is
            # applied, in the order it finished, so none is stranded by another.
            finish(result, error)
            self._jobs = max(0, self._jobs - 1)
            drained += 1
        if drained:
            if self._render_dirty and not self._closed:
                self._schedule_render()
        # Keep polling while a job is still in flight (a burst of renders), so the
        # next result is drained as soon as it arrives rather than being left queued.
        if self._jobs > 0 and not self._closed:
            if self._pump_ticket is None:
                self._pump_ticket = self.window.after(60, self._pump_results)
        else:
            self._busy = False
            try:
                self._spinner.stop()
                self._spinner.pack_forget()
            except tk.TclError:
                pass

    # -- status and close -------------------------------------------------

    def _set_status(self, text: str) -> None:
        try:
            self._status.configure(text=text)
        except (AttributeError, tk.TclError):
            pass

    def _close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._pump_ticket is not None:
            try:
                self.window.after_cancel(self._pump_ticket)
            except (tk.TclError, ValueError):
                pass
            self._pump_ticket = None
        for child in self._children:
            try:
                child._close()
            except Exception:
                pass
        try:
            self.window.destroy()
        finally:
            if self._on_close is not None:
                self._on_close()


def _edit_trace(action: Callable[[str, tk.DoubleVar], None], key: str) -> Callable[..., None]:
    """A trace callback for a model-edit slider (passes the key, ignores the rest)."""
    def handler(_name: str, _index: str, _op: str) -> None:
        variable = None
        action(key, variable)  # type: ignore[arg-type]

    return handler


def _binder(action: Callable[[str], None], key: str) -> Callable[[], None]:
    """Bind ``action`` to one key, as a zero-argument command.

    A tiny named helper rather than a ``lambda`` default argument: a default-argument
    lambda is a construct a type checker cannot infer, and this keeps the intent
    plain -- one button, one key.
    """

    def run() -> None:
        action(key)

    return run


def _dial_trace(
    handler: Callable[[str, tk.DoubleVar], None], key: str, var: tk.DoubleVar
) -> Callable[..., None]:
    """A ``trace_add`` callback for a numeric dial (the value is read from the var)."""

    def callback(*_args: object) -> None:
        handler(key, var)

    return callback


def _colour_trace(
    handler: Callable[[str, tk.StringVar], None], key: str, var: tk.StringVar
) -> Callable[..., None]:
    """A ``trace_add`` callback for a colour field (the value is read from the var)."""

    def callback(*_args: object) -> None:
        handler(key, var)

    return callback


def _light_trace(handler: Callable[[], None]) -> Callable[..., None]:
    """A ``trace_add`` callback for the lighting slider (a zero-argument handler)."""

    def callback(*_args: object) -> None:
        handler()

    return callback


def _camera_trace(
    handler: Callable[[str, tk.DoubleVar], None], key: str, var: tk.DoubleVar
) -> Callable[..., None]:
    """A ``trace_add`` callback for a camera slider (the value is read from the var)."""

    def callback(*_args: object) -> None:
        handler(key, var)

    return callback


def _colour_text(colour: tuple[float, float, float]) -> str:
    return ", ".join(f"{component:.2f}" for component in colour)


def _parse_colour(text: str) -> tuple[float, float, float] | None:
    """Read ``"r, g, b"`` (each 0..1) from a text field, or ``None`` if unusable."""
    parts = [piece for piece in text.replace(";", ",").split(",") if piece.strip()]
    if len(parts) != 3:
        return None
    values: list[float] = []
    for piece in parts:
        try:
            values.append(min(1.0, max(0.0, float(piece))))
        except ValueError:
            return None
    return (values[0], values[1], values[2])


def _hex(colour: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(min(1.0, max(0.0, c)) * 255):02x}" for c in colour)


__all__ = ["TITLE", "BodyStudioDialog"]
