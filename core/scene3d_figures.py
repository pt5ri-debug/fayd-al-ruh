"""Built-in, procedurally generated figures -- so the studio works with no assets.

A DAZ-style studio is only useful if there is something to pose. Licensing real
figure content is not possible here, so this module **builds** the figures.

The body is a **single, connected skin**, not a bundle of separate parts. It is
built the way a sculptor builds: every limb, the torso, the head, and the face
features are smooth volumetric parts, they are **fused** where they meet by a
smooth-union (so a shoulder blends into the arm with no seam and no gap), and the
resulting surface is polygonized once, in :mod:`core.scene3d_sculpt`, into one
closed mesh. A viewer looking at the figure therefore sees one human body rather
than a set of disjoint pieces -- which is the whole point of a body.

The figure is parametric: a **build** family (feminine / masculine / neutral), a
**proportion** style (average / athletic / slim / curvy / child), named body
measurements, and a set of **shape** dials (bust, waist, hips, belly, muscle,
shoulder slope, neck, arm and leg thickness, hand and foot size, head and face
features) shape the body the way a DAZ figure's morph dials do. Every dial reaches
the geometry: it moves the volumetric parts the skin is sculpted from.

The generator is deterministic: the same parameters always produce the same figure,
so a saved scene reloads identically. The hair is built as a **separate object**
(see :func:`build_hair_object`) so it can carry its own material -- a figure's hair
colour is then real rather than the skin colour. :func:`build_figure` returns the
body alone, exactly as before, and :func:`build_figure_scene` adds the hair for you.

Nothing here is a claim about a commercial product: it is an original, parametric
humanoid, and every figure it makes says so.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from core.human_anatomy import (
    BreastDetail,
    BreastShape,
    GenitalDetail,
    merge_anatomy,
    shape_breasts,
)
from core.human_body import (
    build_body as build_human_body,
)
from core.human_body import (
    build_skeleton as build_human_skeleton,
)
from core.human_body import (
    chain_skeleton,
    dials_from_parameters,
)
from core.human_pack import pack_available as human_pack_available
from core.scene3d import (
    Material,
    Mesh,
    Scene,
    SceneObject,
    Skeleton,
    Transform,
    Vec3,
    make_default_scene,
)
from core.scene3d_sculpt import (
    DEFAULT_CELL,
    _Blob,
    capsule,
    ellipsoid,
    sculpt,
)

#: Kept for callers that import it; the sculptor no longer uses a fixed radial count.
RADIAL_SEGMENTS = 16

#: The build families a figure can belong to.
BUILD_FEMININE = "feminine"
BUILD_MASCULINE = "masculine"
BUILD_NEUTRAL = "neutral"
BUILDS: tuple[str, ...] = (BUILD_FEMININE, BUILD_MASCULINE, BUILD_NEUTRAL)


@dataclass(frozen=True)
class FigureParameters:
    """The "morph dials": named measurements that shape one figure.

    All lengths are in metres, with the figure standing on ``y = 0`` and facing
    ``+Z``. The defaults describe an adult of average build.

    The first group (``height`` .. ``skin``) is the original torso/limb set. The
    second group (``build`` .. ``hair_color``) is the fuller **body-shape** set: a
    build family, a proportion style, the bust/waist/hip/belly/muscle shaping, the
    shoulder slope, neck and limb thicknesses, hand and foot size, the head and
    face features, and the hair colour. Every new field has a default that leaves
    the original figure's geometry unchanged, so existing callers and saved scenes
    keep working.
    """

    name: str = "Figure"
    height: float = 1.75
    shoulder_width: float = 0.42
    hip_width: float = 0.30
    chest_depth: float = 0.22
    waist: float = 0.26
    limb_thickness: float = 1.0
    head_scale: float = 1.0
    skin: tuple[float, float, float] = (0.82, 0.66, 0.56)

    # -- body shape ------------------------------------------------------
    build: str = BUILD_NEUTRAL
    proportion: str = "average"
    bust: float = 0.0
    # -- breast shape (the whole chest, not just its size) -----------------
    #: The breast's overall size (a multiplier; ``1.0`` is the reference).
    breast_size: float = 1.0
    #: Each breast's own size, so the two can be shaped independently.
    breast_size_left: float = 1.0
    breast_size_right: float = 1.0
    #: The whole ribcage's size -- the chest the breasts sit on, independent of
    #: the breast volume itself.
    chest_size: float = 1.0
    #: How far the breast projects forward.
    breast_projection: float = 1.0
    #: How round and full the breast is.
    breast_fullness: float = 1.0
    #: How far apart the two are.
    breast_separation: float = 1.0
    #: The breast's height on the chest.
    breast_height: float = 1.0
    #: How much the lower half hangs (``0`` is perky, ``1`` is a full droop).
    breast_sag: float = 0.0
    #: The breast's own horizontal radius on the chest (a multiplier).
    breast_width: float = 1.0
    #: The breast's own vertical radius on the chest (a multiplier).
    breast_length: float = 1.0
    #: How full the upper pole is (the part above the nipple).
    breast_upper_fullness: float = 1.0
    #: How full the lower pole is (the part below the nipple).
    breast_lower_fullness: float = 1.0
    #: The breast's direction in the vertical plane (degrees, ``+`` is up).
    breast_tilt: float = 0.0
    #: The breast's direction outward from the body (degrees, ``+`` is out).
    breast_outward: float = 0.0
    waist_shape: float = 0.0
    hip_shape: float = 0.0
    belly: float = 0.0
    muscle: float = 0.0
    shoulder_slope: float = 0.0
    neck_thickness: float = 1.0
    arm_thickness: float = 1.0
    leg_thickness: float = 1.0
    hand_size: float = 1.0
    foot_size: float = 1.0
    # -- fine measurements (FR-CCE): each is a multiplier whose 1.0 default
    #    leaves the original geometry bit-for-bit unchanged, so an existing
    #    caller and a saved scene are unaffected. They give the character engine
    #    an independent, per-part control for every length and thickness the task
    #    requires, on top of the coarse dials above.
    overall_scale: float = 1.0
    head_depth: float = 1.0
    neck_length: float = 1.0
    arm_length: float = 1.0
    forearm_length: float = 1.0
    hand_length: float = 1.0
    hand_width: float = 1.0
    thigh_thickness: float = 1.0
    thigh_length: float = 1.0
    calf_thickness: float = 1.0
    lower_leg_length: float = 1.0
    foot_length: float = 1.0
    foot_width: float = 1.0
    # -- head, face and hair --------------------------------------------
    face_length: float = 1.0
    face_width: float = 1.0
    jaw_width: float = 1.0
    chin_shape: float = 0.0
    brow_ridge: float = 0.0
    nose_size: float = 1.0
    eye_size: float = 1.0
    eye_spacing: float = 1.0
    lips: float = 1.0
    cheek: float = 0.0
    ear_size: float = 1.0
    hair: float = 1.0
    #: How far the hair falls down the back (``0`` is a close cap, ``1`` is long).
    hair_length: float = 0.55
    #: Where the hairline sits: ``0`` is low on the brow, ``1`` is high.
    hairline: float = 0.5
    hair_color: tuple[float, float, float] = (0.20, 0.14, 0.10)
    # -- per-part shape and colour --------------------------------------
    #: The chest's areola size (a dial), and the colour of the lips, the irises,
    #: the areolae, the fingernails/toenails, and the genitalia. Each is a real
    #: per-vertex colour on the one skinned mesh, so it follows a pose.
    areola: float = 1.0
    lip_color: tuple[float, float, float] = (0.62, 0.30, 0.30)
    eye_color: tuple[float, float, float] = (0.22, 0.34, 0.42)
    nipple_color: tuple[float, float, float] = (0.60, 0.34, 0.32)
    #: The nipple's own colour, kept apart from the areola's so the two can be
    #: tinted independently (a nipple is usually a shade deeper than its areola).
    nipple_tip_color: tuple[float, float, float] = (0.66, 0.38, 0.35)
    nail_color: tuple[float, float, float] = (0.90, 0.82, 0.80)
    genitalia: float = 1.0
    genital_size: float = 1.0
    genital_color: tuple[float, float, float] = (0.60, 0.40, 0.38)
    #: Which genital set the body carries: ``auto`` (from its build), ``female``,
    #: ``male``, or ``none``. It is explicit because a build family is a *shape*,
    #: not a sex -- without this, a masculine-shaped body could be given the female
    #: set (or the other way round) by changing the build buttons.
    genital_sex: str = "auto"
    # -- anatomical detail (FR-CCE): the areola, nipple and genital geometry is
    #    *generated* and appended to the body as its own closed shells, so each
    #    one can be sized, tilted, coloured, and (for the genitalia) shown or
    #    hidden. The defaults describe the reference detail, so a figure that was
    #    never edited carries the reference anatomy for its own build.
    #: How far the areola stands proud of the breast (``0`` lies flat on the skin).
    areola_raise: float = 0.35
    #: The nipple's own radius, as a fraction of the areola's.
    nipple_size: float = 0.30
    #: The nipple's protrusion, as a multiplier of its reference length.
    nipple_length: float = 1.0
    #: The protrusion's tilt in the vertical plane (degrees, ``+`` is up).
    nipple_direction: float = 0.0
    #: The two areolae's separation, as a multiplier of their natural spacing.
    nipple_spacing: float = 1.0
    #: The areola's horizontal radius as a multiplier of its base radius (``1`` is
    #: round, below 1 is narrow, above 1 is wide).
    areola_width: float = 1.0
    #: The areola's vertical radius as a multiplier of its base radius.
    areola_height: float = 1.0
    #: The nipple's direction outward from the body (degrees, ``+`` is out).
    nipple_outward: float = 0.0
    #: The genital set's tilt in the vertical plane (degrees, ``+`` is up).
    genital_direction: float = 0.0
    #: The genital set's forward extent, as a multiplier of its reference length.
    genital_length: float = 1.0
    #: The genital set's fullness (labia for a feminine body, shaft and scrotum
    #: for a masculine one), as a multiplier.
    genital_fullness: float = 1.0
    #: How erect the male organ is: ``0`` is fully flaccid, ``1`` fully erect. It
    #: moves the length, the girth, and the angle together.
    genital_erection: float = 0.0
    #: The glans's own size, relative to the shaft.
    genital_glans: float = 1.0
    #: How much the shaft curves along its length (``0`` straight).
    genital_curve: float = 0.0
    #: Extra Catmull-Clark smoothing passes over the body: 0 is the base human
    #: mesh exactly as the modeller authored it (already 27k triangles, and the
    #: default), 1 doubles the density, 2 quadruples it. It is a real detail dial
    #: for a close-up; a whole-figure preview is drawn at 0 because the authored
    #: mesh is already smooth.
    subdivisions: int = 0
    #: Extra Laplacian relaxation passes applied after the surface is polygonized
    #: (a cheap polish that removes the last facets). ``0`` is the raw sculpt.
    smoothing: int = 0
    #: The figure's pose, kept with the body so a saved body remembers how it stood.
    pose: str = "rest"
    #: Whether this figure is a **minor**. It is an explicit, auditable flag
    #: rather than something inferred from height (a short adult is not a child),
    #: and the two child templates set it. Adult anatomy -- the areola, the
    #: nipple, the genital set -- is never generated for a minor's body.
    minor: bool = False

    @property
    def is_minor(self) -> bool:
        """Whether this figure is a minor (see :attr:`minor`)."""
        return self.minor

    def __post_init__(self) -> None:
        if not 0.8 <= self.height <= 2.6:
            raise ValueError("Figure height must be between 0.8 and 2.6 metres.")
        for field_name in (
            "shoulder_width",
            "hip_width",
            "chest_depth",
            "waist",
            "limb_thickness",
            "head_scale",
        ):
            value = getattr(self, field_name)
            if value <= 0.0:
                raise ValueError(f"Figure {field_name} must be positive.")
        if self.build not in BUILDS:
            raise ValueError(f"Unknown build {self.build!r}; choose from {', '.join(BUILDS)}.")
        for field_name in (
            "neck_thickness",
            "arm_thickness",
            "leg_thickness",
            "hand_size",
            "foot_size",
            "face_length",
            "face_width",
            "jaw_width",
            "nose_size",
            "eye_size",
            "eye_spacing",
            "lips",
            "ear_size",
            "areola",
            "genital_size",
            "overall_scale",
            "head_depth",
            "neck_length",
            "arm_length",
            "forearm_length",
            "hand_length",
            "hand_width",
            "thigh_thickness",
            "thigh_length",
            "calf_thickness",
            "lower_leg_length",
            "foot_length",
            "foot_width",
            "breast_size",
            "breast_size_left",
            "breast_size_right",
            "chest_size",
            "breast_projection",
            "breast_fullness",
            "breast_separation",
            "breast_height",
            "breast_width",
            "breast_length",
            "breast_upper_fullness",
            "breast_lower_fullness",
            "areola_width",
            "areola_height",
        ):
            value = getattr(self, field_name)
            if value <= 0.0:
                raise ValueError(f"Figure {field_name} must be positive.")
        if not 0.0 <= self.breast_sag <= 1.0:
            raise ValueError("The breast sag dial must be in [0, 1].")
        for field_name in ("genital_erection", "genital_curve"):
            if not 0.0 <= getattr(self, field_name) <= 1.0:
                raise ValueError(f"Figure {field_name} must be in [0, 1].")
        if self.genital_glans <= 0.0:
            raise ValueError("Figure genital_glans must be positive.")
        if self.genital_sex not in ("auto", "female", "male", "none"):
            raise ValueError(
                "The genital sex must be auto, female, male, or none."
            )
        if not 0.0 <= self.genitalia <= 1.0:
            raise ValueError("The genitalia dial must be in [0, 1].")
        for field_name in (
            "areola_raise",
            "nipple_size",
            "nipple_length",
            "genital_length",
            "genital_fullness",
        ):
            if getattr(self, field_name) < 0.0:
                raise ValueError(f"Figure {field_name} must not be negative.")
        for field_name in ("nipple_spacing",):
            if getattr(self, field_name) <= 0.0:
                raise ValueError(f"Figure {field_name} must be positive.")
        for field_name in (
            "nipple_direction",
            "nipple_outward",
            "genital_direction",
            "breast_tilt",
            "breast_outward",
        ):
            if not -90.0 <= getattr(self, field_name) <= 90.0:
                raise ValueError(f"Figure {field_name} must be between -90 and 90 degrees.")
        if not 0 <= self.subdivisions <= 2:
            raise ValueError("Subdivisions must be 0, 1, or 2.")
        if not 0 <= self.smoothing <= 4:
            raise ValueError("Smoothing passes must be between 0 and 4.")
        if not 0.0 <= self.hair <= 1.5:
            raise ValueError("The hair dial must be between 0 and 1.5.")
        if not 0.0 <= self.hair_length <= 1.0:
            raise ValueError("The hair length dial must be in [0, 1].")
        if not 0.0 <= self.hairline <= 1.0:
            raise ValueError("The hairline dial must be in [0, 1].")

    # -- convenience -----------------------------------------------------

    def with_changes(self, **changes: object) -> FigureParameters:
        """A copy with the named dials changed (used by the body studio)."""
        return replace(self, **changes)  # type: ignore[arg-type]

    def describe(self) -> str:
        """A one-line summary of the shape."""
        return f"{self.build} build, {self.proportion} proportions, {self.height:.2f} m"


#: The grid spacing (metres) each subdivision level sculpts at. Level 1 is the
#: studio's smooth default; level 0 is a fast, coarser body and level 2 is very fine.
_DETAIL_SPACING: dict[int, float] = {0: 0.018, 1: DEFAULT_CELL, 2: 0.007}


def _proportion_scale(params: FigureParameters) -> dict[str, float]:
    """Per-proportion tweaks the shape dials multiply into the base measurements.

    A proportion is a *style*, so it nudges several measurements at once rather than
    one: ``athletic`` broadens the shoulders and thins the waist, ``slim`` narrows
    everything, ``curvy`` widens the hips, and ``child`` shortens the limbs.
    """
    style = params.proportion
    if style == "athletic":
        return {"shoulder": 1.10, "waist": 0.92, "hip": 0.96, "limb": 1.05}
    if style == "slim":
        return {"shoulder": 0.94, "waist": 0.90, "hip": 0.92, "limb": 0.90}
    if style == "curvy":
        return {"shoulder": 0.98, "waist": 0.94, "hip": 1.14, "limb": 1.02}
    if style == "child":
        return {"shoulder": 0.86, "waist": 1.02, "hip": 0.92, "limb": 0.96}
    return {"shoulder": 1.0, "waist": 1.0, "hip": 1.0, "limb": 1.0}


def _body_parts(params: FigureParameters) -> list[_Blob]:
    """Every volumetric part of the body, ready to be fused into one skin.

    The list is the body, read top to bottom -- pelvis, waist, chest, shoulders,
    neck, head, face, ears, arms, hands, legs, feet, and the coloured details --
    each a smooth field. The sculptor's smooth union fuses them into one body
    rather than a pile of shapes, so a viewer sees a single skin with no gap and
    no seam.

    The proportions are the ones a figure is judged by, and every length here is a
    **fraction of the total height** (so a tall figure is the same shape, only
    bigger): a head-to-height ratio of about eight, the shoulder line at 0.82 of
    the height, the hip line at 0.48, and arms and legs of natural length. The
    shoulders and the hips are wide, flattened masses and the arms and legs are
    kept **clear of the torso**, so the armpit and the inner thigh stay open the
    way they do on a real body. That is what makes the result read as a person
    rather than a blob.
    """
    skin = params.skin
    H = params.height
    s = H / 1.75  # scales the metre dials (shoulder width, etc.) to this height
    style = _proportion_scale(params)
    limb = params.limb_thickness * style["limb"]
    # ``overall_scale`` is the general-body-shape dial: a single multiplier on every
    # girth, so a user can make a whole figure heavier or lighter without touching a
    # length. Its 1.0 default leaves every figure exactly as it was.
    girth = params.overall_scale

    shoulder = params.shoulder_width * style["shoulder"] * s * girth
    hips = params.hip_width * style["hip"] * (1.0 + 0.35 * params.hip_shape) * s * girth
    waist = params.waist * style["waist"] * (1.0 - 0.28 * params.waist_shape) * s * girth
    chest_depth = params.chest_depth * (0.9 + 0.25 * params.muscle) * s * girth
    belly = params.belly

    parts: list[_Blob] = []

    # -- torso: a chain of blended masses from the pelvis up to the shoulders ---
    hip_y = 0.480 * H
    waist_y = 0.600 * H
    chest_y = 0.720 * H
    shoulder_y = 0.820 * H
    pelvis_half = hips * 0.5
    waist_half = waist * 0.5
    # The chest is *narrower* than the shoulder line, so the arms hang clear of it
    # and the armpit stays open rather than fusing into the torso.
    chest_half = shoulder * 0.5 * 0.72

    parts.append(
        capsule((0.0, hip_y, 0.0), (0.0, waist_y, 0.0),
                pelvis_half * 0.95, waist_half, skin, blend=0.05)
    )
    parts.append(
        capsule((0.0, waist_y, belly * 0.015 * H), (0.0, chest_y, 0.004 * s),
                waist_half, chest_half, skin, blend=0.05)
    )
    parts.append(
        capsule((0.0, chest_y, 0.004 * s), (0.0, shoulder_y, 0.0),
                chest_half, chest_half * 1.05, skin, blend=0.05)
    )
    # The chest is only a little deeper than it is wide, so the body is not a tube.
    parts.append(
        ellipsoid((0.0, chest_y - 0.005 * H, chest_depth * 0.14),
                  (chest_half * 1.02, 0.032 * H, chest_depth * 0.40), skin, blend=0.05)
    )
    if belly > 0.02:
        parts.append(
            ellipsoid((0.0, waist_y - 0.005 * H, chest_depth * 0.10),
                      (waist_half * 1.02, 0.030 * H, chest_depth * (0.36 + 0.30 * belly)),
                      skin, blend=0.05)
        )
    # Hip masses: two flattened, wide masses on the sides of the pelvis.
    for side in (-1.0, 1.0):
        parts.append(
            ellipsoid((side * pelvis_half * 0.55, hip_y + 0.010 * H, -chest_depth * 0.04),
                      (pelvis_half * 0.42, 0.032 * H, chest_depth * 0.40), skin, blend=0.05)
        )

    # -- shoulders: a wide flattened mass each side, so the shoulder line reads --
    shoulder_x = shoulder * 0.5
    for side in (-1.0, 1.0):
        drop = params.shoulder_slope * 0.02 * H
        parts.append(
            ellipsoid((side * shoulder_x * 0.80, shoulder_y - drop, 0.0),
                      (shoulder * 0.22, 0.040 * H, chest_depth * 0.40), skin, blend=0.05)
        )

    # -- bust ------------------------------------------------------------
    if params.bust > 0.02:
        radius = (0.012 + 0.024 * params.bust) * H
        forward = chest_depth * 0.32 + 0.02 * params.bust
        for side in (-1.0, 1.0):
            centre = (side * shoulder * 0.150, chest_y - 0.015 * H, forward)
            parts.append(
                ellipsoid(centre, (radius * 1.05, radius * 0.92, radius * 0.95), skin, blend=0.03)
            )
            parts.append(
                ellipsoid((centre[0], centre[1] + radius * 0.05, centre[2] + radius * 0.80),
                          (radius * 0.30 * params.areola, radius * 0.30 * params.areola,
                           radius * 0.16),
                          params.nipple_color, blend=0.010)
            )

    # -- neck and head ---------------------------------------------------
    neck_radius = 0.034 * H * params.neck_thickness
    # A longer neck lifts the head with it, so the measurement is visible: the
    # head's base shifts by however much the neck grew, rather than the neck
    # stretching up inside a fixed head.
    neck_lift = (params.neck_length - 1.0) * 0.025 * H
    neck_y = shoulder_y + 0.025 * H * params.neck_length
    head_base = 0.875 * H + neck_lift
    parts.append(
        capsule((0.0, shoulder_y + 0.005 * H, -0.004 * s), (0.0, neck_y, -0.008 * s),
                neck_radius * 1.15, neck_radius, skin, blend=0.04)
    )
    # A head is about 0.125 of the total height tall and about 0.72 as wide as it
    # is tall: the classic proportions, so the head reads as a head.
    head_length = 0.125 * H * params.head_scale * params.face_length
    head_width = head_length * 0.36 * params.face_width
    head_depth = head_length * 0.42 * params.face_length * params.head_depth
    head_centre = head_base + head_length * 0.5
    parts.append(
        ellipsoid((0.0, head_centre, 0.006 * s),
                  (head_width, head_length * 0.50, head_depth), skin, blend=0.030)
    )
    jaw_width = head_width * params.jaw_width
    chin_drop = (1.0 - 0.30 * params.chin_shape) * head_length * 0.12
    parts.append(
        ellipsoid((0.0, head_base + head_length * 0.17 - chin_drop, 0.012 * s),
                  (jaw_width * 0.82, head_length * 0.18, head_depth * 0.78), skin, blend=0.025)
    )
    if params.cheek > 0.0:
        for side in (-1.0, 1.0):
            parts.append(
                ellipsoid((side * head_width * 0.58, head_base + head_length * 0.44, 0.026 * s),
                          (head_width * 0.24 * params.cheek, head_length * 0.13,
                           head_depth * 0.36 * params.cheek),
                          skin, blend=0.018)
            )

    # -- ears ------------------------------------------------------------
    ear = 0.012 * H * params.head_scale * params.ear_size
    for side in (-1.0, 1.0):
        parts.append(
            ellipsoid((side * head_width * 0.98, head_base + head_length * 0.52, -0.006 * s),
                      (ear * 0.34, ear * 0.78, ear * 0.62), skin, blend=0.018)
        )

    # -- face ------------------------------------------------------------
    # The face features sit **on the head's own front surface**, computed from the
    # head ellipsoid rather than guessed, so the eyes, the nose, and the lips really
    # stand proud of the skin instead of being buried inside it.
    head_z = 0.006 * s

    def _surface_z(y: float) -> float:
        dy = (y - head_centre) / (head_length * 0.50)
        return head_z + head_depth * math.sqrt(max(0.0, 1.0 - dy * dy))

    eye_y = head_base + head_length * 0.58
    eye_x = head_width * 0.36 * params.eye_spacing
    eye_r = 0.006 * H * params.head_scale * params.eye_size
    eye_z = _surface_z(eye_y)
    for side in (-1.0, 1.0):
        parts.append(
            ellipsoid((side * eye_x, eye_y, eye_z - eye_r * 0.35),
                      (eye_r, eye_r * 0.92, eye_r * 0.75), (0.94, 0.94, 0.95), blend=0.006)
        )
        parts.append(
            ellipsoid((side * eye_x, eye_y, eye_z + eye_r * 0.12),
                      (eye_r * 0.55, eye_r * 0.55, eye_r * 0.45), params.eye_color, blend=0.005)
        )
        thickness = 0.002 * H * (0.5 + 0.7 * params.brow_ridge)
        brow_y = eye_y + eye_r * 2.2
        parts.append(
            ellipsoid((side * eye_x, brow_y, _surface_z(brow_y) - thickness * 0.2),
                      (head_width * 0.38, thickness, head_depth * 0.12),
                      params.hair_color, blend=0.006)
        )
    nose_y = head_base + head_length * 0.44
    nose = 0.006 * H * params.head_scale * params.nose_size
    parts.append(
        ellipsoid((0.0, nose_y, _surface_z(nose_y) + nose * 0.25),
                  (nose, nose * 1.5, nose * 1.25), skin, blend=0.010)
    )
    lips_y = head_base + head_length * 0.30
    parts.append(
        ellipsoid((0.0, lips_y, _surface_z(lips_y) - 0.002 * H),
                  (0.010 * H * params.head_scale * params.lips,
                   0.0045 * H * params.head_scale * params.lips,
                   head_depth * 0.12),
                  params.lip_color, blend=0.008)
    )

    # -- arms: kept clear of the torso so the armpit stays open --------------
    upper_arm_len = 0.170 * H * params.arm_length
    fore_arm_len = 0.145 * H * params.forearm_length
    arm_radius = 0.026 * H * limb * params.arm_thickness * girth
    arm_centre = shoulder * 0.5 * 0.96
    for side in (-1.0, 1.0):
        top = Vec3(side * arm_centre, shoulder_y - 0.010 * H, 0.0)
        elbow = Vec3(top.x, top.y - upper_arm_len, 0.006 * s)
        wrist = Vec3(top.x, elbow.y - fore_arm_len, 0.012 * s)
        parts.append(capsule(top, elbow, arm_radius * 1.10, arm_radius * 0.78, skin, blend=0.04))
        parts.append(capsule(elbow, wrist, arm_radius * 0.78, arm_radius * 0.58, skin, blend=0.035))
        _add_hand(parts, params, skin, wrist, arm_radius, side, s)

    # -- legs: the feet sit on the ground and the legs stay clear of each other --
    # Hip joint at the hip line, knee and ankle a natural distance below it, so the
    # ankle lands about 0.04 of the height above the ground and the feet rest on it.
    thigh_len = 0.240 * H * params.thigh_length
    shin_len = 0.200 * H * params.lower_leg_length
    leg_radius = 0.040 * H * limb * params.leg_thickness * girth
    for side in (-1.0, 1.0):
        hip_x = side * hips * 0.5 * 0.62
        hip_top = Vec3(hip_x, hip_y, 0.0)
        knee = Vec3(hip_x, hip_top.y - thigh_len, 0.006 * s)
        ankle = Vec3(hip_x, knee.y - shin_len, 0.0)
        parts.append(capsule(hip_top, knee, leg_radius * 1.10 * params.thigh_thickness,
                             leg_radius * 0.56 * params.thigh_thickness, skin, blend=0.055))
        parts.append(capsule(knee, ankle, leg_radius * 0.56 * params.calf_thickness,
                             leg_radius * 0.38 * params.calf_thickness, skin, blend=0.035))
        _add_foot(parts, params, skin, ankle, leg_radius, side, s)

    _add_genitalia(parts, params, skin, hip_y, hips, s)
    return parts


def _add_hand(
    parts: list[_Blob],
    params: FigureParameters,
    skin: tuple[float, float, float],
    wrist: Vec3,
    arm_radius: float,
    side: float,
    s: float,
) -> None:
    """A palm, four fingers, and a thumb, each tipped with a nail."""
    size = params.hand_size * s
    hand_r = arm_radius * 0.85 * size
    hand_r *= params.hand_width
    palm = Vec3(wrist.x, wrist.y - hand_r * 1.15, wrist.z + 0.004 * s)
    parts.append(
        ellipsoid((palm.x, palm.y, palm.z), (hand_r * 0.85, hand_r * 1.05, hand_r * 0.40),
                  skin, blend=0.018)
    )
    finger_len = hand_r * 1.0 * params.hand_length
    finger_r = hand_r * 0.17
    for index in range(4):
        offset = (index - 1.5) * hand_r * 0.44
        base = Vec3(palm.x + offset, palm.y - hand_r * 0.95, palm.z)
        tip = Vec3(base.x, base.y - finger_len, base.z)
        parts.append(capsule(base, tip, finger_r, finger_r * 0.9, skin, blend=0.006))
        # The nail is a flattened disc *on* the fingertip, its centre well inside
        # the finger's rounded end so the smooth union always fuses the two.
        parts.append(
            ellipsoid((tip.x, tip.y - finger_r * 0.15, tip.z + finger_r * 0.5),
                      (finger_r * 0.9, finger_r * 0.6, finger_r * 0.9),
                      params.nail_color, blend=0.009)
        )
    thumb_base = Vec3(palm.x - side * hand_r * 0.85, palm.y + hand_r * 0.1,
                      palm.z + hand_r * 0.2)
    thumb_tip = Vec3(palm.x - side * hand_r * 1.25, palm.y - hand_r * 0.5,
                     palm.z + hand_r * 0.35)
    parts.append(capsule(thumb_base, thumb_tip, finger_r * 1.1, finger_r * 0.95, skin, blend=0.006))


def _add_foot(
    parts: list[_Blob],
    params: FigureParameters,
    skin: tuple[float, float, float],
    ankle: Vec3,
    leg_radius: float,
    side: float,
    s: float,
) -> None:
    """An ankle, a foot, and five toes, each tipped with a nail.

    The foot lies flat on the ground (``y = 0``): its sole is a flattened capsule
    from the heel to the ball, the toes fan out in front, and the ankle rises into
    the shin, so the leg really stands on the ground. Its length is a natural
    fraction of the height (about ``0.15``), so it reads as a foot rather than a stub.
    """
    size = params.foot_size * s
    width = leg_radius * 0.95 * size * params.foot_width
    length = 0.105 * params.height * size * params.foot_length
    sole_r = width * 0.58
    parts.append(
        capsule((ankle.x, ankle.y, ankle.z),
                (ankle.x, ankle.y - 0.020 * s, ankle.z + 0.012 * s),
                leg_radius * 0.46, width * 0.52, skin, blend=0.025)
    )
    # The sole is a flattened capsule from the heel to the ball, raised by its own
    # radius so its underside rests on the ground (``y = 0``); the ball is wide
    # enough that every toe overlaps it, so the toes fuse into the foot rather than
    # detaching as separate specks.
    heel = Vec3(ankle.x, sole_r, -length * 0.34)
    ball = Vec3(ankle.x, sole_r, length * 0.58)
    parts.append(capsule(heel, ball, sole_r * 0.86, sole_r, skin, blend=0.030))
    for index in range(5):
        offset = (index - 2.0) * width * 0.44
        toe_r = width * (0.30 if index == 0 else 0.24)
        # Each toe starts *inside* the ball and runs forward, resting on the ground
        # (raised by its own radius), so its base is buried in the sole and the two
        # are always one surface.
        base = Vec3(ankle.x + offset * 0.75, toe_r, ball.z - length * 0.20)
        tip = Vec3(ankle.x + offset, toe_r, ball.z + length * 0.22)
        parts.append(capsule(base, tip, toe_r * 1.05, toe_r, skin, blend=0.020))
        # The nail sits *on* the toe (its centre inside the toe's surface) so the
        # smooth union fuses it; a nail floating past the tip would detach.
        parts.append(
            ellipsoid((tip.x, tip.y + toe_r * 0.5, tip.z + toe_r * 0.35),
                      (toe_r * 0.8, toe_r * 0.6, toe_r * 0.8), params.nail_color, blend=0.009)
        )


def _add_genitalia(
    parts: list[_Blob],
    params: FigureParameters,
    skin: tuple[float, float, float],
    hip_y: float,
    hips: float,
    s: float,
) -> None:
    """The genital region, drawn from the build and shaped by its own dials.

    Kept simple and honest -- a smooth shape whose *size* and *colour* are the
    user's own dials -- so the body reads as anatomically complete without the
    geometry pretending to be a photograph. It sits on the **pelvis's own front
    surface** (the pelvis is a capsule of radius ``hips/2``), so it really protrudes
    and the dial changes the silhouette, and it is fused into the body like every
    other part, so it is not a separate piece.
    """
    if params.genitalia <= 0.0:
        return
    scale = params.genitalia * params.genital_size * s
    colour = params.genital_color
    centre_y = hip_y - 0.020 * s
    front = hips * 0.5 * 0.92
    if params.build == BUILD_FEMININE:
        parts.append(
            ellipsoid((0.0, centre_y, front),
                      (0.022 * scale, 0.016 * scale, 0.020 * scale), colour, blend=0.02)
        )
        parts.append(
            ellipsoid((0.0, centre_y - 0.008 * scale, front * 1.01),
                      (0.010 * scale, 0.011 * scale, 0.014 * scale), colour, blend=0.015)
        )
    else:
        shaft = 0.034 * scale
        parts.append(
            ellipsoid((0.0, centre_y - shaft * 0.5, front * 1.01),
                      (0.011 * scale, shaft * 0.6, 0.012 * scale), colour, blend=0.02)
        )
        parts.append(
            ellipsoid((0.0, centre_y - shaft * 1.05, front * 1.02),
                      (0.014 * scale, 0.014 * scale, 0.014 * scale), colour, blend=0.015)
        )
        for side in (-1.0, 1.0):
            parts.append(
                ellipsoid((side * 0.014 * scale, centre_y - 0.005 * s, front * 0.98),
                          (0.012 * scale, 0.013 * scale, 0.012 * scale), colour, blend=0.015)
            )


def build_figure_mesh(params: FigureParameters) -> Mesh:
    """The body: a real, artist-authored human mesh morphed by this figure's dials.

    The geometry is MakeHuman's **CC0** base mesh -- 13,660 vertices with modelled
    hands, feet, a face, eyes and teeth -- and every dial applies a real,
    artist-authored morph target (``incr``/``decr``), so a slider moves vertices
    the way a modeller intended. The figure stands on ``y = 0``, centred on the
    origin, facing ``+Z``, and is one skinned skin carrying the skin, lip, iris
    and tooth colours. The hair is a separate object (:func:`build_hair_object`).

    A build without the pack (a partial install) falls back to the sculpted body,
    so the studio still works and says so rather than failing.
    """
    if human_pack_available():
        body = build_human_body(
            dials_from_parameters(params),
            height=params.height,
            name=params.name,
        )
        mesh = body.mesh
        # The base body is already a fine, smooth mesh, so the detail dial only
        # adds density when a caller asks for it (a close-up render).
        if params.subdivisions > 0:
            mesh = mesh.subdivide(params.subdivisions)
        if params.smoothing > 0:
            mesh = mesh.smoothed(iterations=params.smoothing, factor=0.30)
        # The breast dials deform the chest *before* the detail is generated, so an
        # areola is placed on the breast the dials really produced.
        mesh = shape_breasts(mesh, _breast_shape(params))
        # The anatomy is *generated* and appended as its own closed shells, after
        # the body has its final shape, so an areola sits on the breast a bust dial
        # really moved and a genital set sits on the pelvis it really widened.
        return merge_anatomy(
            mesh,
            breast=_breast_detail(params),
            genital=_genital_detail(params),
        )
    return _sculpted_figure_mesh(params)


def _breast_shape(params: FigureParameters) -> BreastShape:
    """The chest deformation a figure carries (a neutral shape for an untouched body)."""
    return BreastShape(
        bust=params.bust,
        size=params.breast_size,
        size_left=params.breast_size_left,
        size_right=params.breast_size_right,
        chest_size=params.chest_size,
        projection=params.breast_projection,
        fullness=params.breast_fullness,
        separation=params.breast_separation,
        height=params.breast_height,
        sag=params.breast_sag,
        width=params.breast_width,
        length=params.breast_length,
        upper_fullness=params.breast_upper_fullness,
        lower_fullness=params.breast_lower_fullness,
        tilt=params.breast_tilt,
        outward=params.breast_outward,
    )


def _breast_detail(params: FigureParameters) -> BreastDetail | None:
    """The areola and nipple settings a figure carries, or ``None`` for a child.

    Every adult body carries areolae and nipples -- they are not a sex-specific
    feature -- so the detail is built for any non-minor figure whatever its build.
    A child's body is never given it.
    """
    if params.is_minor:
        return None
    return BreastDetail(
        areola_size=params.areola,
        areola_raise=params.areola_raise,
        nipple_size=params.nipple_size,
        nipple_length=params.nipple_length,
        nipple_direction=params.nipple_direction,
        nipple_spacing=params.nipple_spacing,
        areola_width=params.areola_width,
        areola_height=params.areola_height,
        nipple_outward=params.nipple_outward,
        areola_color=params.nipple_color,
        nipple_color=params.nipple_tip_color,
    )


def _genital_detail(params: FigureParameters) -> GenitalDetail | None:
    """The genital settings a figure carries, or ``None`` when it carries none.

    The set's *sex* is ``params.genital_sex``: ``auto`` reads it from the body's
    build (a feminine body gets the female set, a masculine one the male set),
    ``female``/``male`` name it explicitly, and ``none`` builds nothing. A build
    family is a **shape**, not a sex -- the explicit dial is what stops a masculine
    body from being given the female set (or the other way round) just because a
    build button was pressed. It is never built for a child, and a neutral body
    with ``auto`` carries no set at all because the project does not presume one.
    The ``genitalia`` dial hides the set at ``0``.
    """
    if params.is_minor:
        return None
    if params.genital_sex == "none":
        return None
    if params.genital_sex in ("female", "male"):
        sex = params.genital_sex
    elif params.build == BUILD_FEMININE:
        sex = "female"
    elif params.build == BUILD_MASCULINE:
        sex = "male"
    else:
        return None
    return GenitalDetail(
        sex=sex,
        show=params.genitalia,
        size=params.genital_size,
        length=params.genital_length,
        direction=params.genital_direction,
        fullness=params.genital_fullness,
        erection=params.genital_erection,
        glans_size=params.genital_glans,
        curve=params.genital_curve,
        color=params.genital_color,
        skin_color=params.skin,
    )


def _sculpted_figure_mesh(params: FigureParameters) -> Mesh:
    """The original sculpted body, kept as the fallback when the pack is absent."""
    parts = _body_parts(params)
    cell = _DETAIL_SPACING.get(params.subdivisions, DEFAULT_CELL)
    mesh = sculpt(parts, cell=cell, name=f"{params.name} body")
    # Keep the one connected shell: a tiny feature (a nail) can polygonize as a few
    # stray triangles, and those specks are dropped so the body is a single skin.
    mesh = mesh.largest_shell()
    if params.smoothing > 0:
        mesh = mesh.smoothed(iterations=params.smoothing, factor=0.30)
    return mesh


def build_figure_skeleton(params: FigureParameters) -> Skeleton:
    """The humanoid rig, placed on the body's own joint markers.

    Bones are named for what they are (``hips``, ``spine``, ``chest``, ``neck``,
    ``head``, ``upper_arm.L``, ``thigh.R``, ...) and ordered parents-first, so
    forward kinematics is a single pass. When the human pack is present each bone
    is placed from MakeHuman's own joint markers, so it sits where the anatomy
    puts it and moves with the body; without the pack the bones are derived from
    the same measurement dials the sculpted mesh uses.
    """
    if human_pack_available():
        body = build_human_body(
            dials_from_parameters(params),
            height=params.height,
            name=params.name,
        )
        return build_human_skeleton(body)
    return _sculpted_figure_skeleton(params)


def _sculpted_figure_skeleton(params: FigureParameters) -> Skeleton:
    """The original dial-driven rig, kept as the fallback when the pack is absent.

    The joints are placed where :func:`_body_parts` puts the matching limb, and
    the bones are built through the shared :func:`core.human_body.chain_skeleton`
    so each bone's axis really runs down the limb. A rig whose bones all point
    ``+Y`` binds the wrong vertices and tears the body when posed; this is the
    same fix the MakeHuman rig uses.
    """
    height = params.height
    s = height / 1.75
    style = _proportion_scale(params)
    shoulder = params.shoulder_width * style["shoulder"] * s * params.overall_scale
    hips = params.hip_width * style["hip"] * s * params.overall_scale
    arm_len = 0.170 * height * params.arm_length
    fore_len = 0.145 * height * params.forearm_length
    thigh_len = 0.240 * height * params.thigh_length
    shin_len = 0.200 * height * params.lower_leg_length
    neck_lift = (params.neck_length - 1.0) * 0.025 * height
    shoulder_y = 0.820 * height
    hip_y = 0.480 * height
    arm_x = shoulder * 0.5 * 0.96
    hip_x = hips * 0.5 * 0.62

    specs: list[tuple[str, str | None, Vec3, Vec3]] = [
        ("hips", None, Vec3(0, hip_y, 0), Vec3(0, 0.600 * height, 0)),
        ("spine", "hips", Vec3(0, 0.600 * height, 0), Vec3(0, 0.720 * height, 0)),
        ("chest", "spine", Vec3(0, 0.720 * height, 0), Vec3(0, 0.820 * height, 0)),
        ("neck", "chest", Vec3(0, 0.820 * height, 0), Vec3(0, 0.875 * height + neck_lift, 0)),
        ("head", "neck", Vec3(0, 0.875 * height + neck_lift, 0), Vec3(0, height, 0)),
    ]
    for side, suffix in ((1.0, "L"), (-1.0, "R")):
        shoulder_joint = Vec3(side * arm_x, shoulder_y, 0)
        elbow = Vec3(side * arm_x, shoulder_y - arm_len, 0.006 * s)
        wrist = Vec3(side * arm_x, elbow.y - fore_len, 0.012 * s)
        hand_end = Vec3(wrist.x, wrist.y - 0.055 * height * params.hand_length, wrist.z)
        hip_joint = Vec3(side * hip_x, hip_y, 0)
        knee = Vec3(side * hip_x, hip_y - thigh_len, 0.006 * s)
        ankle = Vec3(side * hip_x, knee.y - shin_len, 0)
        ball = Vec3(side * hip_x, max(0.01 * height, ankle.y - 0.020 * s), ankle.z + 0.06 * height)
        toe = Vec3(side * hip_x, max(0.008 * height, ankle.y - 0.020 * s), ankle.z + 0.14 * height)
        specs.extend(
            [
                (f"shoulder.{suffix}", "chest", Vec3(side * shoulder * 0.10, shoulder_y, 0), shoulder_joint),
                (f"upper_arm.{suffix}", f"shoulder.{suffix}", shoulder_joint, elbow),
                (f"forearm.{suffix}", f"upper_arm.{suffix}", elbow, wrist),
                (f"hand.{suffix}", f"forearm.{suffix}", wrist, hand_end),
                (f"thigh.{suffix}", "hips", hip_joint, knee),
                (f"shin.{suffix}", f"thigh.{suffix}", knee, ankle),
                (f"foot.{suffix}", f"shin.{suffix}", ankle, ball),
                (f"toe.{suffix}", f"foot.{suffix}", ball, toe),
            ]
        )
    return chain_skeleton(specs)


def _merge_meshes(first: Mesh, second: Mesh, *, name: str) -> Mesh:
    """Combine two meshes into one, rebasing the second's face indices."""
    if not second.faces:
        return first
    if not first.faces:
        return second
    offset = len(first.vertices)
    colors = list(first.vertex_colors) or [(0.86, 0.71, 0.62)] * len(first.vertices)
    colors.extend(
        list(second.vertex_colors) or [(0.86, 0.71, 0.62)] * len(second.vertices)
    )
    return Mesh(
        name=name,
        vertices=tuple(first.vertices) + tuple(second.vertices),
        faces=tuple(first.faces)
        + tuple(tuple(index + offset for index in face) for face in second.faces),
        normals=(),
        vertex_colors=tuple(colors),
    )


def _head_measurements(body: SceneObject) -> tuple[Vec3, Vec3, Vec3, Vec3] | None:
    """The skull's own bounds and the head bone's two ends, from the built body.

    Reading the *body* rather than guessing from a formula is what makes the hair
    fit: the head of a MakeHuman body sits at a different height and depth from the
    old sculpted one, and a hair blob placed from a constant offset ended up over
    the face.
    """
    if body.skeleton is None or "head" not in body.skeleton.names():
        return None
    world = body.skeleton.world_matrices()
    head_bone = body.skeleton.bone("head")
    head_head = world["head"].translation_part()
    head_tail = head_head + world["head"].transform_direction(Vec3(0.0, head_bone.length, 0.0))
    # The skull's own vertices: everything above the jaw line, near the centre line.
    height = max(1e-3, body.mesh.bounds()[1].y - body.mesh.bounds()[0].y)
    lowest = head_head.y - 0.045 * height
    skull = [
        vertex
        for vertex in body.mesh.vertices
        if vertex.y >= lowest
        and abs(vertex.x) <= height * 0.14
        and abs(vertex.z) <= height * 0.18
    ]
    if not skull:
        return None
    xs = [v.x for v in skull]
    ys = [v.y for v in skull]
    zs = [v.z for v in skull]
    low = Vec3(min(xs), min(ys), min(zs))
    high = Vec3(max(xs), max(ys), max(zs))
    return head_head, head_tail, low, high


def _hair_cap(body: SceneObject, params: FigureParameters) -> Mesh | None:
    """A hair cap that hugs the skull and leaves the face clear.

    The cap is built from the **body's own head faces**, offset outward along their
    normals: the vertices above a *slanted hairline* (higher at the brow than at the
    nape) are selected, so the hair starts on the forehead and runs down the back of
    the head -- the face, the ears, and the neck below the hairline are never
    covered. Offsetting the real surface is what makes the cap fit any head the
    morph produced, rather than being a guessed ellipsoid.
    """
    measurements = _head_measurements(body)
    if measurements is None:
        return None
    head_head, _head_tail, low, high = measurements
    mesh = body.mesh
    # The hairline: a brow line that runs level around the front half of the
    # head (so the temples are covered but the face is not), then drops to the
    # nape behind the ears.
    # The line is measured on the *face* (jaw to crown), not on the head bone: a
    # child's head is scaled, so a fraction of the bone sat at the eyes and the
    # fringe covered them. On the face the eyes are at 0.41..0.53 for every body,
    # so 0.62 is a real forehead above them.
    face_height = max(1e-3, high.y - low.y)
    brow = low.y + face_height * (0.63 + 0.05 * params.hairline)
    nape = low.y + face_height * (0.08 + 0.05 * params.hairline)
    z_front = high.z
    z_back = low.z
    span = max(1e-3, z_front - z_back)
    half_width = max(1e-3, (high.x - low.x) * 0.5)

    def _line(z: float, x: float = 0.0) -> float:
        """The hairline's height at a point: a brow that runs level around the
        front, drops to the nape behind the ears, rises at the temples, and dips
        very slightly at the centre -- a straight cut across the brow is what read
        as a helmet."""
        behind = min(1.0, max(0.0, (z_front - z) / span - 0.5))
        t = behind * 2.0
        line = brow + (nape - brow) * (t * t)
        edge = min(1.0, abs(x) / half_width)
        # The hairline drops at the temples, to just above the ear, so the sides
        # of the head are covered instead of ending in a straight bowl cut; it
        # dips a little at the centre (a soft widow's peak).
        line -= face_height * 0.115 * edge * edge
        line -= face_height * 0.034 * math.exp(-((x / (0.34 * half_width)) ** 2))
        return line

    # A face belongs to the cap when its own centre is above the hairline. Testing
    # the centre (rather than every vertex) lets the cap reach *down* to the line
    # instead of stopping one ring above it, which is what left a bald forehead.
    kept_faces: list[tuple[int, ...]] = []
    for face in mesh.faces:
        cx = sum(mesh.vertices[i].x for i in face) / len(face)
        cy = sum(mesh.vertices[i].y for i in face) / len(face)
        cz = sum(mesh.vertices[i].z for i in face) / len(face)
        if not (low.y - 0.01 <= cy <= high.y + 0.01):
            continue
        if not (low.x - 0.01 <= cx <= high.x + 0.01):
            continue
        if not (low.z - 0.01 <= cz <= high.z + 0.01):
            continue
        if cy >= _line(cz, cx):
            kept_faces.append(face)
    selected = {index for face in kept_faces for index in face}
    if not selected:
        return None
    faces = tuple(kept_faces)
    if not faces:
        return None
    # The rim: a kept vertex that a dropped face also touches. Snapping those
    # vertices onto the hairline turns the stair-step a face-centre test leaves
    # into one smooth edge across the brow, which is what a fringe should be.
    kept = set(faces)
    rim: set[int] = set()
    for face in mesh.faces:
        if face in kept:
            continue
        for index in face:
            if index in selected:
                rim.add(index)
    normals = mesh.vertex_normals()
    # Hair is a thin shell over the skull, not a helmet: a thick cap offset along
    # the surface normal pushed its rim down over the eyes (the reported "the hair
    # covers the face"). The dial adds volume, bounded so it never reaches the brow.
    thickness = 0.005 + 0.014 * min(max(0.0, params.hair), 1.6)
    crown = max(1e-3, high.y - head_head.y)
    # Keep only the selected vertices, so the hair mesh is small (a few hundred
    # vertices) and binding it costs almost nothing.
    order = sorted(selected)
    remap = {old: new for new, old in enumerate(order)}
    points: list[Vec3] = []
    for index in order:
        vertex = mesh.vertices[index]
        if index in rim:
            # The rim is the hairline itself: sit it on the skin (a hair's
            # breadth inside) rather than in front of it, so the cap blends into
            # the forehead instead of overhanging it like a visor.
            vertex = Vec3(vertex.x, _line(vertex.z, vertex.x) - 0.001, vertex.z)
        rise = min(1.0, max(0.0, (vertex.y - head_head.y) / crown))
        # Thicker at the crown, flush at the hairline, so the cap has volume
        # without a hard rim.
        # No thickness at the rim, full thickness at the crown: the hair grows
        # out of the scalp, so its edge is flush.
        offset = thickness * (rise ** 1.4)
        points.append(vertex + normals[index] * offset)
    rebased = tuple(tuple(remap[index] for index in face) for face in faces)
    return Mesh(
        name=f"{body.name} hair cap",
        vertices=tuple(points),
        faces=rebased,
        normals=(),
        vertex_colors=(params.hair_color,) * len(points),
    )


def _hair_fall(body: SceneObject, params: FigureParameters) -> Mesh | None:
    """A fall of hair down the back, its length set by the hair dials."""
    if params.hair_length <= 0.02:
        return None
    measurements = _head_measurements(body)
    if measurements is None:
        return None
    head_head, head_tail, low, high = measurements
    skull_height = max(1e-3, head_tail.y - head_head.y)
    width = max(1e-3, high.x - low.x)
    depth = max(1e-3, high.z - low.z)
    # The fall starts at the nape and hangs behind the back -- never in front of
    # the face, and never across the chest.
    length = (0.12 + 0.55 * params.hair_length) * max(1.0, params.height / 1.75)
    top = head_head.y + skull_height * 0.52
    back = low.z - depth * 0.22
    # A chain of ellipsoids down the back, each a little narrower and thinner than
    # the one above, so the fall tapers to a soft end instead of hanging as one
    # rectangular slab behind the head.
    blobs = []
    for index, (share, wide, deep) in enumerate(
        ((0.30, 0.88, 0.32), (0.40, 0.74, 0.20), (0.30, 0.58, 0.12))
    ):
        centre_y = top - length * (0.15 + 0.70 * index / 2)
        blobs.append(
            ellipsoid(
                (0.0, centre_y, back - depth * 0.06 * index),
                (width * wide, length * share * 0.62, depth * deep),
                params.hair_color,
                blend=0.035,
            )
        )
    mesh = sculpt(blobs, cell=DEFAULT_CELL, name=f"{body.name} hair fall")
    return mesh if mesh.faces else None


def build_hair_object(
    params: FigureParameters,
    parent_name: str,
    *,
    body: SceneObject | None = None,
) -> SceneObject | None:
    """The hair as its own object (its own material), or ``None`` when there is none.

    It is a *separate* object on purpose, so it keeps its own material and a hair
    colour is real rather than the skin colour. When ``body`` is given the hair is
    built from that body's own skull (:func:`_hair_cap`) and is **bound to the same
    skeleton**, so it follows the head when the figure is posed; without a body it
    falls back to a sculpted cap placed from the figure's measurements.
    """
    if params.hair <= 0.0:
        return None
    mesh: Mesh | None = None
    if body is not None:
        cap = _hair_cap(body, params)
        fall = _hair_fall(body, params)
        if cap is not None and fall is not None:
            mesh = _merge_meshes(cap, fall, name=f"{parent_name} hair")
        else:
            mesh = cap or fall
    if mesh is None or not mesh.faces:
        parts = _hair_parts(params, params.hair_color)
        if not parts:
            return None
        mesh = sculpt(parts, cell=DEFAULT_CELL, name=f"{parent_name} hair")
    if not mesh.faces:
        return None
    material = Material(
        name=f"{parent_name} hair", base_color=params.hair_color, specular=0.4, shininess=56.0
    )
    skeleton = body.skeleton if body is not None else None
    hair = SceneObject(f"{parent_name} hair", mesh, material, skeleton=skeleton)
    if skeleton is not None:
        hair.bind()
    if body is not None:
        # The hair is its own object, so it carries its own pose and transform:
        # without this copy it stayed at rest while the head turned or the whole
        # body lay down, which is the "hair floats off the head" defect.
        hair.pose = dict(body.pose)
        hair.transform = body.transform
    return hair


def _hair_parts(params: FigureParameters, colour: tuple[float, float, float]) -> list[_Blob]:
    """A fallback hair cap for a caller that has no body to fit it to.

    It is placed from the figure's own measurements and shifted back, so it does
    not cover the face; the body-aware builder above is the path the studio uses.
    """
    if params.hair <= 0.0:
        return []
    s = params.height / 1.75
    head_length = 0.235 * params.head_scale * params.face_length * s
    head_width = 0.088 * params.head_scale * params.face_width * s
    head_depth = 0.100 * params.head_scale * params.face_length * s
    crown = 1.68 * s
    volume = 1.04 + 0.14 * params.hair
    parts: list[_Blob] = [
        ellipsoid((0.0, crown, -head_depth * 0.55),
                  (head_width * 1.10 * volume, head_length * 0.46 * volume,
                   head_depth * 0.90 * volume),
                  colour, blend=0.03)
    ]
    if params.hair_length > 0.05:
        fall = (0.10 + 0.40 * params.hair_length) * s
        parts.append(
            ellipsoid((0.0, crown - head_length * 0.5 - fall * 0.45, -head_depth * 1.05),
                      (head_width * 1.00 * volume, fall * 0.7, head_depth * 0.55),
                      colour, blend=0.05)
        )
    return parts


def build_figure(
    params: FigureParameters | None = None,
    *,
    name: str | None = None,
    material: Material | None = None,
) -> SceneObject:
    """Build a complete, bound, poseable figure as a scene object.

    The mesh is bound to the skeleton with real skin weights at construction, so
    ``obj.set_pose("forearm.L", Vec3(0, 0, -90))`` immediately bends the arm. The
    hair is a separate object -- see :func:`build_hair_object`.
    """
    settings = params or FigureParameters()
    object_name = name or settings.name
    mesh = build_figure_mesh(settings)
    skeleton = build_figure_skeleton(settings)
    skin = material or Material(
        name=f"{object_name} skin",
        base_color=settings.skin,
        specular=0.18,
        shininess=16.0,
        wrap=0.35,
    )
    obj = SceneObject(object_name, mesh, skin, skeleton=skeleton)
    obj.bind()
    if settings.pose and settings.pose != "rest":
        obj.pose = pose_rotations(settings.pose)
        rotation, drop = POSE_ROOT.get(settings.pose, (Vec3(), 0.0))
        if rotation.length() > 1e-9 or abs(drop) > 1e-9:
            obj.transform = Transform(
                translation=Vec3(0.0, drop * settings.height, 0.0),
                rotation=rotation,
            )
    return obj


#: Ready-made parameter presets, so the menu can offer named figures.
FIGURE_PRESETS: dict[str, FigureParameters] = {
    "adult": FigureParameters("Adult"),
    "athletic": FigureParameters(
        "Athletic",
        shoulder_width=0.48,
        hip_width=0.30,
        waist=0.24,
        chest_depth=0.24,
        limb_thickness=1.12,
        proportion="athletic",
        muscle=0.5,
        arm_thickness=1.08,
        leg_thickness=1.10,
    ),
    "slim": FigureParameters(
        "Slim",
        shoulder_width=0.38,
        hip_width=0.27,
        waist=0.22,
        chest_depth=0.19,
        limb_thickness=0.86,
        proportion="slim",
        arm_thickness=0.92,
        leg_thickness=0.92,
    ),
    "child": FigureParameters(
        "Child",
        minor=True,
        height=1.25,
        shoulder_width=0.32,
        hip_width=0.24,
        chest_depth=0.18,
        waist=0.22,
        limb_thickness=0.9,
        head_scale=1.18,
        proportion="child",
        hand_size=0.82,
        foot_size=0.82,
    ),
    "feminine": FigureParameters(
        "Feminine",
        build=BUILD_FEMININE,
        genital_sex="female",
        proportion="curvy",
        shoulder_width=0.36,
        hip_width=0.35,
        waist=0.22,
        chest_depth=0.21,
        bust=0.5,
        breast_size=1.20,
        breast_projection=1.10,
        breast_fullness=1.05,
        breast_upper_fullness=0.95,
        breast_lower_fullness=1.10,
        breast_sag=0.18,
        waist_shape=0.6,
        hip_shape=0.5,
        arm_thickness=0.92,
        leg_thickness=1.02,
        lips=1.15,
        hair_length=0.75,
    ),
    "masculine": FigureParameters(
        "Masculine",
        build=BUILD_MASCULINE,
        genital_sex="male",
        proportion="athletic",
        shoulder_width=0.50,
        hip_width=0.28,
        waist=0.26,
        chest_depth=0.25,
        muscle=0.6,
        shoulder_slope=0.2,
        jaw_width=1.12,
        brow_ridge=0.6,
        arm_thickness=1.14,
        leg_thickness=1.10,
        hair=0.55,
        hair_length=0.0,
        hairline=0.45,
        hair_color=(0.14, 0.10, 0.07),
        areola=0.70,
        areola_raise=0.20,
        nipple_size=0.55,
        nipple_length=0.35,
    ),
    "curvy": FigureParameters(
        "Curvy",
        build=BUILD_FEMININE,
        genital_sex="female",
        proportion="curvy",
        hip_width=0.37,
        waist=0.30,
        bust=0.62,
        breast_size=1.35,
        breast_projection=1.18,
        breast_fullness=1.10,
        breast_lower_fullness=1.18,
        breast_sag=0.24,
        waist_shape=0.7,
        hip_shape=0.7,
        belly=0.25,
        leg_thickness=1.08,
    ),
    # -- the four age-and-gender figures the Body & shape studio shows by default.
    # Each is a *real* body at that age and sex, on the proportions a figure is
    # judged by (the head-to-height ratio and the limb lengths are what make a
    # child read as a child), and every one fuses into a single connected skin.
    "woman": FigureParameters(
        "Woman",
        build=BUILD_FEMININE,
        genital_sex="female",
        proportion="curvy",
        shoulder_width=0.36,
        hip_width=0.35,
        waist=0.22,
        chest_depth=0.21,
        bust=0.5,
        # A complete adult breast: a full rounded volume with a fuller lower pole,
        # a gentle rise, and a natural resting drop -- not the shallow bust morph
        # alone. Every one of these stays an individually editable dial.
        breast_size=1.20,
        breast_projection=1.10,
        breast_fullness=1.05,
        breast_width=1.00,
        breast_length=1.02,
        breast_upper_fullness=0.95,
        breast_lower_fullness=1.10,
        breast_sag=0.18,
        waist_shape=0.6,
        hip_shape=0.5,
        arm_thickness=0.92,
        leg_thickness=1.02,
        lips=1.15,
        hair_length=0.75,
    ),
    "man": FigureParameters(
        "Man",
        build=BUILD_MASCULINE,
        genital_sex="male",
        proportion="athletic",
        shoulder_width=0.50,
        hip_width=0.28,
        waist=0.26,
        chest_depth=0.25,
        muscle=0.6,
        shoulder_slope=0.2,
        jaw_width=1.12,
        brow_ridge=0.6,
        arm_thickness=1.14,
        leg_thickness=1.10,
        hair=0.55,
        hair_length=0.0,
        hairline=0.45,
        hair_color=(0.14, 0.10, 0.07),
        areola=0.70,
        areola_raise=0.20,
        nipple_size=0.55,
        nipple_length=0.35,
    ),
    "girl": FigureParameters(
        "Girl",
        build=BUILD_FEMININE,
        genital_sex="female",
        minor=True,
        height=1.32,
        proportion="child",
        shoulder_width=0.30,
        hip_width=0.25,
        chest_depth=0.17,
        waist=0.21,
        head_scale=1.12,
        hand_size=0.84,
        foot_size=0.86,
        arm_thickness=0.90,
        leg_thickness=0.94,
        bust=0.0,
        waist_shape=0.15,
        hip_shape=0.15,
        lips=1.05,
        hair=1.35,
        hair_length=0.85,
        hair_color=(0.22, 0.15, 0.09),
    ),
    "boy": FigureParameters(
        "Boy",
        build=BUILD_MASCULINE,
        genital_sex="male",
        minor=True,
        height=1.38,
        proportion="child",
        shoulder_width=0.33,
        hip_width=0.26,
        chest_depth=0.18,
        waist=0.23,
        head_scale=1.08,
        hand_size=0.88,
        foot_size=0.90,
        arm_thickness=0.94,
        leg_thickness=0.96,
        muscle=0.1,
        jaw_width=1.02,
        brow_ridge=0.15,
        hair=0.75,
        hair_length=0.0,
        hair_color=(0.20, 0.14, 0.09),
    ),
    # -- the age gallery: a real body at every stage of life, for both sexes.
    # Each is built on the proportions that make an age read at a glance -- a
    # child's larger head and shorter limbs, a teenager's lengthening frame, a
    # mature body's softer middle, and a senior's stooped shoulder line, thinner
    # limbs and grey hair. Every one fuses into a single connected skin, and every
    # measurement stays an editable dial afterwards.
    "teen_girl": FigureParameters(
        "Teen girl",
        build=BUILD_FEMININE,
        genital_sex="female",
        minor=True,
        height=1.60,
        head_scale=1.06,
        proportion="slim",
        shoulder_width=0.33,
        hip_width=0.30,
        chest_depth=0.18,
        waist=0.20,
        bust=0.25,
        breast_size=0.55,
        breast_projection=0.70,
        breast_fullness=0.70,
        breast_upper_fullness=0.80,
        breast_lower_fullness=0.80,
        breast_sag=0.05,
        areola=0.85,
        nipple_size=0.25,
        waist_shape=0.25,
        hip_shape=0.25,
        arm_thickness=0.88,
        leg_thickness=0.95,
        jaw_width=0.92,
        cheek=0.15,
        lips=1.08,
        hair=1.25,
        hair_length=0.80,
        hairline=0.55,
        hair_color=(0.24, 0.16, 0.10),
    ),
    "teen_boy": FigureParameters(
        "Teen boy",
        build=BUILD_MASCULINE,
        genital_sex="male",
        minor=True,
        height=1.68,
        head_scale=1.04,
        proportion="athletic",
        shoulder_width=0.40,
        hip_width=0.26,
        chest_depth=0.20,
        waist=0.22,
        muscle=0.2,
        jaw_width=1.02,
        brow_ridge=0.20,
        arm_thickness=0.98,
        leg_thickness=1.00,
        hair=0.85,
        hair_length=0.0,
        hairline=0.50,
        hair_color=(0.18, 0.13, 0.09),
    ),
    "young_woman": FigureParameters(
        "Young woman",
        build=BUILD_FEMININE,
        genital_sex="female",
        proportion="curvy",
        height=1.68,
        shoulder_width=0.35,
        hip_width=0.34,
        chest_depth=0.20,
        waist=0.21,
        bust=0.48,
        breast_size=1.10,
        breast_projection=1.08,
        breast_fullness=1.00,
        breast_upper_fullness=1.00,
        breast_lower_fullness=1.05,
        breast_sag=0.08,
        waist_shape=0.55,
        hip_shape=0.45,
        arm_thickness=0.90,
        leg_thickness=1.00,
        lips=1.12,
        hair_length=0.80,
        hair_color=(0.28, 0.18, 0.10),
    ),
    "young_man": FigureParameters(
        "Young man",
        build=BUILD_MASCULINE,
        genital_sex="male",
        proportion="athletic",
        height=1.78,
        shoulder_width=0.48,
        hip_width=0.27,
        chest_depth=0.24,
        waist=0.24,
        muscle=0.5,
        shoulder_slope=0.10,
        jaw_width=1.10,
        brow_ridge=0.50,
        arm_thickness=1.10,
        leg_thickness=1.08,
        hair=0.70,
        hair_length=0.0,
        hairline=0.48,
        hair_color=(0.16, 0.11, 0.07),
    ),
    "mature_woman": FigureParameters(
        "Mature woman",
        build=BUILD_FEMININE,
        genital_sex="female",
        proportion="curvy",
        height=1.64,
        shoulder_width=0.37,
        hip_width=0.36,
        chest_depth=0.22,
        waist=0.25,
        bust=0.50,
        breast_size=1.15,
        breast_projection=1.05,
        breast_fullness=1.10,
        breast_upper_fullness=0.90,
        breast_lower_fullness=1.15,
        breast_sag=0.30,
        waist_shape=0.50,
        hip_shape=0.50,
        belly=0.15,
        arm_thickness=0.95,
        leg_thickness=1.00,
        lips=1.08,
        cheek=0.05,
        hair_length=0.60,
        hairline=0.50,
        hair_color=(0.34, 0.26, 0.20),
    ),
    "mature_man": FigureParameters(
        "Mature man",
        build=BUILD_MASCULINE,
        genital_sex="male",
        proportion="average",
        height=1.76,
        shoulder_width=0.50,
        hip_width=0.29,
        chest_depth=0.25,
        waist=0.29,
        muscle=0.35,
        belly=0.20,
        shoulder_slope=0.20,
        jaw_width=1.10,
        brow_ridge=0.55,
        arm_thickness=1.10,
        leg_thickness=1.06,
        hair=0.50,
        hair_length=0.0,
        hairline=0.60,
        hair_color=(0.30, 0.25, 0.21),
    ),
    "senior_woman": FigureParameters(
        "Senior woman",
        build=BUILD_FEMININE,
        genital_sex="female",
        proportion="average",
        height=1.57,
        head_scale=1.02,
        shoulder_width=0.36,
        hip_width=0.35,
        chest_depth=0.22,
        waist=0.27,
        bust=0.45,
        breast_size=1.05,
        breast_projection=0.95,
        breast_fullness=1.15,
        breast_upper_fullness=0.80,
        breast_lower_fullness=1.20,
        breast_sag=0.55,
        waist_shape=0.40,
        hip_shape=0.45,
        belly=0.30,
        shoulder_slope=0.35,
        neck_thickness=0.90,
        arm_thickness=0.86,
        leg_thickness=0.92,
        hand_size=0.95,
        foot_size=0.95,
        lips=1.00,
        hair=0.90,
        hair_length=0.45,
        hairline=0.42,
        hair_color=(0.78, 0.78, 0.78),
    ),
    "senior_man": FigureParameters(
        "Senior man",
        build=BUILD_MASCULINE,
        genital_sex="male",
        proportion="average",
        height=1.69,
        shoulder_width=0.47,
        hip_width=0.30,
        chest_depth=0.24,
        waist=0.31,
        muscle=0.20,
        belly=0.32,
        shoulder_slope=0.40,
        neck_thickness=0.90,
        jaw_width=1.05,
        brow_ridge=0.50,
        arm_thickness=1.00,
        leg_thickness=1.00,
        thigh_thickness=0.92,
        calf_thickness=0.90,
        hair=0.35,
        hair_length=0.0,
        hairline=0.65,
        hair_color=(0.82, 0.82, 0.82),
    ),
}


def figure_preset_names() -> tuple[str, ...]:
    return tuple(FIGURE_PRESETS)


#: Ready-made poses a figure can be put into, as named bone rotations (degrees).
#: They live here, beside the rig, so the Scene Studio and the body studio share one
#: set and cannot drift apart. Each entry is ``bone -> (x, y, z)`` euler degrees.
POSE_PRESETS: dict[str, dict[str, Vec3]] = {
    "rest": {},
    "contrapposto": {
        "hips": Vec3(0.0, 0.0, 6.0),
        "spine": Vec3(0.0, 0.0, -3.0),
        "thigh.L": Vec3(-4.0, 0.0, 4.0),
        "shin.L": Vec3(6.0, 0.0, 0.0),
        "thigh.R": Vec3(2.0, 0.0, -2.0),
    },
    # The arm poses are calibrated against the *anatomical* rig. The upper arm's
    # local Z is the axis that raises it in the body's own plane (a negative Z on
    # the left arm, a positive Z on the right), so a T-pose is exactly +-90 and a
    # reach is +-160; a smaller angle (the earlier presets used +-40) only lifted
    # the arms halfway and looked like a shrug.
    "wave": {
        "shoulder.L": Vec3(-10.0, 0.0, 0.0),
        "upper_arm.L": Vec3(-8.0, 0.0, -150.0),
        "forearm.L": Vec3(0.0, 0.0, -25.0),
        "hand.L": Vec3(0.0, 0.0, -8.0),
    },
    "walk": {
        "thigh.L": Vec3(-28.0, 0.0, 0.0),
        "shin.L": Vec3(22.0, 0.0, 0.0),
        "thigh.R": Vec3(24.0, 0.0, 0.0),
        "shin.R": Vec3(8.0, 0.0, 0.0),
        "upper_arm.L": Vec3(20.0, 0.0, 0.0),
        "upper_arm.R": Vec3(-20.0, 0.0, 0.0),
    },
    "run": {
        "spine": Vec3(5.0, 0.0, 0.0),
        "thigh.L": Vec3(-45.0, 0.0, 0.0),
        "shin.L": Vec3(55.0, 0.0, 0.0),
        "thigh.R": Vec3(30.0, 0.0, 0.0),
        "shin.R": Vec3(20.0, 0.0, 0.0),
        "upper_arm.L": Vec3(42.0, 0.0, 0.0),
        "forearm.L": Vec3(-55.0, 0.0, 0.0),
        "upper_arm.R": Vec3(-42.0, 0.0, 0.0),
        "forearm.R": Vec3(-55.0, 0.0, 0.0),
    },
    "sit": {
        "thigh.L": Vec3(-85.0, 0.0, 0.0),
        "shin.L": Vec3(85.0, 0.0, 0.0),
        "thigh.R": Vec3(-85.0, 0.0, 0.0),
        "shin.R": Vec3(85.0, 0.0, 0.0),
        "spine": Vec3(-3.0, 0.0, 0.0),
    },
    "sit_ground": {
        "thigh.L": Vec3(-95.0, 10.0, 0.0),
        "shin.L": Vec3(70.0, 0.0, 0.0),
        "thigh.R": Vec3(-95.0, -10.0, 0.0),
        "shin.R": Vec3(70.0, 0.0, 0.0),
        "spine": Vec3(-4.0, 0.0, 0.0),
    },
    "tpose": {
        # The rest arm hangs about 40 degrees below horizontal, so a *horizontal*
        # T-pose is +-50 on the upper arm's local Z, not +-90 (which points the
        # arms 50 degrees above the shoulder).
        "upper_arm.L": Vec3(0.0, 0.0, -50.0),
        "upper_arm.R": Vec3(0.0, 0.0, 50.0),
    },
    "reach": {
        "upper_arm.L": Vec3(0.0, 0.0, -160.0),
        "upper_arm.R": Vec3(0.0, 0.0, 160.0),
        "chest": Vec3(-6.0, 0.0, 0.0),
    },
    "arms_crossed": {
        "upper_arm.L": Vec3(-35.0, 0.0, 22.0),
        "forearm.L": Vec3(0.0, 0.0, 78.0),
        "upper_arm.R": Vec3(-35.0, 0.0, -22.0),
        "forearm.R": Vec3(0.0, 0.0, -78.0),
    },
    "hands_hips": {
        "upper_arm.L": Vec3(0.0, 0.0, -22.0),
        "forearm.L": Vec3(0.0, 0.0, 88.0),
        "upper_arm.R": Vec3(0.0, 0.0, 22.0),
        "forearm.R": Vec3(0.0, 0.0, -88.0),
    },
    "squat": {
        "hips": Vec3(14.0, 0.0, 0.0),
        "thigh.L": Vec3(-75.0, 7.0, 0.0),
        "shin.L": Vec3(85.0, 0.0, 0.0),
        "foot.L": Vec3(-10.0, 0.0, 0.0),
        "thigh.R": Vec3(-75.0, -7.0, 0.0),
        "shin.R": Vec3(85.0, 0.0, 0.0),
        "foot.R": Vec3(-10.0, 0.0, 0.0),
        "upper_arm.L": Vec3(-55.0, 0.0, -8.0),
        "forearm.L": Vec3(-25.0, 0.0, 0.0),
        "upper_arm.R": Vec3(-55.0, 0.0, 8.0),
        "forearm.R": Vec3(-25.0, 0.0, 0.0),
    },
    "lying": {
        "thigh.L": Vec3(6.0, 0.0, 0.0),
        "thigh.R": Vec3(6.0, 0.0, 0.0),
        "upper_arm.L": Vec3(0.0, 0.0, -18.0),
        "upper_arm.R": Vec3(0.0, 0.0, 18.0),
    },
}

#: A pose's whole-body placement: a rotation (degrees) and a vertical drop as a
#: fraction of the figure's height. Bone rotations alone cannot make a sitting,
#: squatting, or lying pose -- the pelvis would stay at standing height and the
#: feet would lift off the floor -- so the object itself is placed as well. The
#: drop is measured from the feet so a bent-leg pose keeps them on the ground.
POSE_ROOT: dict[str, tuple[Vec3, float]] = {
    "sit": (Vec3(), 0.245),
    "sit_ground": (Vec3(), 0.360),
    "squat": (Vec3(), 0.185),
    "lying": (Vec3(-90.0, 0.0, 0.0), 0.0),
}


def pose_preset_names() -> tuple[str, ...]:
    return tuple(POSE_PRESETS)


def pose_rotations(preset: str) -> dict[str, Vec3]:
    """The bone rotations of a named pose, or an empty pose for ``rest``/unknown."""
    return dict(POSE_PRESETS.get(preset, {}))



def build_figure_from_preset(key: str = "adult", *, name: str | None = None) -> SceneObject:
    """Build one of the named presets (``adult`` is the default)."""
    try:
        params = FIGURE_PRESETS[key]
    except KeyError as error:
        raise KeyError(
            f"Unknown figure preset {key!r}; choose from {', '.join(FIGURE_PRESETS)}."
        ) from error
    return build_figure(params, name=name)


def build_figure_scene(key: str = "adult", *, name: str | None = None) -> Scene:
    """A complete scene holding one figure, framed and lit.

    The figure is the **body alone**, exactly as before, so a caller that hides
    ``objects[0]`` or counts the scene's objects is unaffected. The hair is a
    separate object a caller adds itself when it wants one (the body studio does,
    through :func:`build_hair_object`).
    """
    figure = build_figure_from_preset(key, name=name)
    scene = make_default_scene(f"{figure.name} scene")
    scene.add_object(figure)
    scene.frame_camera()
    return scene


def morph_figure(obj: SceneObject, params: FigureParameters) -> SceneObject:
    """Rebuild a figure's mesh from new parameters, keeping its pose.

    This is the "morph" operation: the mesh is regenerated and re-bound, while
    the pose the user has already applied is carried over.
    """
    pose = dict(obj.pose)
    rebuilt = build_figure(params, name=obj.name, material=obj.material)
    rebuilt.pose = pose
    rebuilt.transform = obj.transform
    return rebuilt


__all__ = [
    "BUILDS",
    "BUILD_FEMININE",
    "BUILD_MASCULINE",
    "BUILD_NEUTRAL",
    "FIGURE_PRESETS",
    "POSE_PRESETS",
    "RADIAL_SEGMENTS",
    "FigureParameters",
    "build_figure",
    "build_figure_from_preset",
    "build_figure_mesh",
    "build_figure_scene",
    "build_figure_skeleton",
    "build_hair_object",
    "figure_preset_names",
    "morph_figure",
    "pose_preset_names",
    "pose_rotations",
]
