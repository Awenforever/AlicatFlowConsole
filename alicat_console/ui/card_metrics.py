"""Every fixed pixel size inside a device card, in one place.

The card is designed at 300 px (the grid cell it was drawn for).  When the
cell grows, the whole interior has to grow with it, otherwise the same small
type floats in more and more white space.  Keep the base numbers here, scale
them together, and no widget can be forgotten.
"""
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class CardMetrics:
    # design width the base numbers were chosen for
    design_width: float = 300.0

    # list layout: root margins and spacing
    list_margin_left: int = 11
    list_margin_top: int = 16
    list_margin_right: int = 11
    list_margin_bottom: int = 4

    # grid layout: root margins
    grid_margin_left: int = 9
    grid_margin_top: int = 6
    grid_margin_right: int = 9
    grid_margin_bottom: int = 5

    # header
    header_spacing: int = 6
    brand_spacing: int = 2
    role_mark_w: int = 23
    role_mark_h: int = 25
    gas_font: float = 17.0
    unit_font: float = 11.0
    action_btn: int = 20
    action_icon: int = 15
    action_spacing: int = 2
    badge_font: float = 9.5
    badge_height: int = 18
    badge_pad_v: int = 2
    badge_pad_h: int = 8

    # setpoint row
    setpoint_caption_font: float = 9.5
    setpoint_row_spacing: int = 4
    setpoint_box_h: int = 24
    setpoint_font: float = 15.5
    setpoint_width: int = 48
    grid_setpoint_font: float = 9.0
    grid_setpoint_w: int = 26
    grid_setpoint_h: int = 16
    # the editable setpoint: the inner line edit had its own fixed height, so
    # the digits were clipped at the bottom once the card grew
    setpoint_input_h: int = 22
    # the unit pill beside the setpoint (both views) and the drag grip
    unit_btn_font: float = 9.5
    unit_btn_h: int = 15
    drag_handle: int = 18
    grid_scale_frame_h: int = 26
    grid_range_font: float = 9.5

    # reading
    actual_font: float = 22.0
    unit_caption_font: float = 11.2
    sign_font: float = 12.0
    sign_h: int = 10
    actual_spacing: int = 4

    # metadata row
    meta_font: float = 11.8
    meta_icon: int = 13
    meta_spacing: int = 3
    body_spacing: int = 12

    # grid right column
    right_slot_w: int = 60
    mini_w: int = 44
    mini_h: int = 54
    gauge_row_spacing: int = 4

    # alert strip
    alert_font: float = 9.5
    alert_reserve: int = 18

    # telemetry / misc
    telemetry_font: float = 9.5

    @classmethod
    def base(cls) -> "CardMetrics":
        return cls()

    TYPE_TOKENS = (
        "gas_font", "unit_font", "badge_font", "setpoint_caption_font",
        "setpoint_font", "grid_setpoint_font", "grid_range_font",
        "actual_font", "unit_caption_font", "meta_font", "alert_font",
        "telemetry_font", "sign_font", "unit_btn_font",
    )
    WEIGHT_TOKENS = ("action_btn", "action_icon", "role_mark_w",
                     "role_mark_h", "badge_height", "setpoint_input_h",
                     "unit_btn_h", "drag_handle", "meta_icon")

    def scaled(self, s: float) -> "CardMetrics":
        s = max(0.85, min(2.6, float(s)))
        # Linear scaling alone makes a big tile look thin: above ~1.5 the type
        # and the small controls grow a little faster than the box, which
        # keeps the density of the 300 px design instead of fading out.
        boost = 1.0 + 0.18 * max(0.0, s - 1.35)
        ints: dict[str, int] = {}
        floats: dict[str, float] = {}
        for key, value in self.__dict__.items():
            if key == "design_width":
                continue
            factor = s * (boost if key in self.TYPE_TOKENS
                          or key in self.WEIGHT_TOKENS else 1.0)
            if isinstance(value, int):
                ints[key] = max(1, int(round(value * factor)))
            else:
                floats[key] = float(value) * factor
        return replace(self, **ints, **floats)

    @property
    def scale(self) -> float:
        return self.gas_font / 17.0

    def font(self, base: float, s: float) -> int:
        """Pixel size with the same rounding rule everywhere."""
        return max(7, int(round(base * s)))
