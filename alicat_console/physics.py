"""Derived physical quantities from the seven readings a meter exposes.

Alicat reports absolute pressure, temperature, volumetric and mass flow.  With
the gas identity those four are enough to state the actual gas density, the
ratio between actual and standard volumetric flow, and - given the bore - the
velocity and Reynolds number.  Everything here is arithmetic on readings; none
of it writes to a device.
"""
from __future__ import annotations


# Molar mass in g/mol and dynamic viscosity in Pa*s at ~20 C.
GAS_PROPERTIES: dict[str, tuple[float, float]] = {
    "AIR": (28.9647, 1.825e-5),
    "N2": (28.0134, 1.760e-5),
    "O2": (31.998, 2.020e-5),
    "CH4": (16.043, 1.100e-5),
    "C2H4": (28.054, 1.030e-5),
    "C2H6": (30.070, 9.50e-6),
    "C3H8": (44.097, 8.30e-6),
    "CO2": (44.010, 1.470e-5),
    "CO": (28.010, 1.780e-5),
    "H2": (2.016, 8.80e-6),
    "HE": (4.0026, 1.960e-5),
    "AR": (39.948, 2.230e-5),
}

R_UNIVERSAL = 8.314462618  # J/(mol*K)
STANDARD_PRESSURE_PA = 101325.0
# Reference temperature behind "SCCM/SLPM".  Alicat's GP-series handbooks state
# 0 C, which is what this constant encodes, but the same reading converts to
# about 1.031 instead of 0.945 if a unit is referenced to 25 C.  That is not a
# rounding detail - it is a 9 % difference - and it has NOT been confirmed on
# the 100.97.69.64 meters yet.  The way to settle it is empirical: run a real
# flow and compare the meter's own CCM against SCCM (see STANDARD_CHECK_S).
STANDARD_TEMPERATURE_C = 0.0
STANDARD_TEMPERATURE_K = STANDARD_TEMPERATURE_C + 273.15
# What the same P/T would give under a 25 C reference, for the comparison above.
STANDARD_TEMPERATURE_25C_K = 298.15
PSI_TO_PA = 6894.757


def gas_key(gas: str) -> str:
    """Normalise a device gas label to a GAS_PROPERTIES key."""
    return (gas or "").strip().upper()


def molar_mass(gas: str) -> float | None:
    entry = GAS_PROPERTIES.get(gas_key(gas))
    return entry[0] if entry else None


def dynamic_viscosity(gas: str) -> float | None:
    entry = GAS_PROPERTIES.get(gas_key(gas))
    return entry[1] if entry else None


def actual_density(gas: str, pressure_psia: float | None,
                   temperature_c: float | None) -> float | None:
    """Ideal-gas density at the meter, kg/m3."""
    mass = molar_mass(gas)
    if mass is None or pressure_psia is None or temperature_c is None:
        return None
    pressure_pa = pressure_psia * PSI_TO_PA
    temperature_k = temperature_c + 273.15
    if pressure_pa <= 0 or temperature_k <= 0:
        return None
    return pressure_pa * (mass / 1000.0) / (R_UNIVERSAL * temperature_k)


def standard_ratio(pressure_psia: float | None,
                   temperature_c: float | None) -> float | None:
    """Actual/standard volumetric ratio, i.e. the CCM-per-SCCM factor.

    For an ideal gas the ratio of volumetric flow to standard volumetric flow
    equals rho_actual / rho_standard, which depends only on P and T.
    """
    if pressure_psia is None or temperature_c is None:
        return None
    pressure_pa = pressure_psia * PSI_TO_PA
    temperature_k = temperature_c + 273.15
    if pressure_pa <= 0 or temperature_k <= 0:
        return None
    return ((pressure_pa / STANDARD_PRESSURE_PA)
            * (STANDARD_TEMPERATURE_K / temperature_k))


def standard_ratio_25c(pressure_psia: float | None,
                       temperature_c: float | None) -> float | None:
    """The same ratio under a 25 C reference, to show how much it matters."""
    if pressure_psia is None or temperature_c is None:
        return None
    pressure_pa = pressure_psia * PSI_TO_PA
    temperature_k = temperature_c + 273.15
    if pressure_pa <= 0 or temperature_k <= 0:
        return None
    return ((pressure_pa / STANDARD_PRESSURE_PA)
            * (STANDARD_TEMPERATURE_25C_K / temperature_k))


def reynolds(gas: str, velocity: float | None, diameter_mm: float,
             density: float | None) -> float | None:
    """Re = rho*v*D/mu for the given bore."""
    viscosity = dynamic_viscosity(gas)
    if velocity is None or density is None or viscosity is None or diameter_mm <= 0:
        return None
    diameter_m = diameter_mm / 1000.0
    return density * abs(velocity) * diameter_m / viscosity


def flow_regime(re_number: float | None) -> str:
    if re_number is None:
        return ""
    if re_number < 2300:
        return "层流"
    if re_number > 4000:
        return "湍流"
    return "过渡"


def flow_unit_pair(mass_unit: str, volumetric_unit: str) -> str:
    """Return "CCM/SCCM" (or LPM/SLPM) for the actual-over-standard ratio."""
    actual = (volumetric_unit or "").strip().upper()
    standard = (mass_unit or "").strip().upper()
    if actual and standard and actual != standard:
        return f"{actual}/{standard}"
    if actual:
        return actual
    return ""


def measured_ratio(volumetric: float | None,
                   mass_flow: float | None) -> float | None:
    """The meter's own volumetric-to-mass ratio, from two readings.

    This is the left-hand side of the comparison everyone wants to make: no
    assumption about ideal gas or reference temperature goes into it, only the
    two numbers the instrument reports in the same frame.  Both must be
    non-trivial, otherwise the division says nothing.
    """
    if volumetric is None or mass_flow is None:
        return None
    if abs(mass_flow) < 1e-9 or abs(volumetric) < 1e-9:
        return None
    return abs(volumetric) / abs(mass_flow)


def standard_gap(measured: float | None,
                 derived: float | None) -> float | None:
    """Relative gap between the meter's ratio and the ideal-gas one."""
    if measured is None or derived is None or derived <= 0:
        return None
    return abs(measured - derived) / derived


STND_CONSISTENT = "一致"
STND_MISMATCH = "不一致"




# Below this share of full scale the meter is at rest: the reading is sensor
# noise, not a flow.  Cards, rebind guards and the physics strip all need
# the same threshold, so it lives here once.
FLOWING_FLOOR_PCT = 0.5


def is_flowing(value: float | None, full_scale: float) -> bool:
    """True when ``value`` is a real flow rather than zero-point noise."""
    if value is None:
        return False
    floor = max(0.0, full_scale) * FLOWING_FLOOR_PCT / 100.0
    return abs(float(value)) > max(floor, 1e-9)


def physics_hint(gas: str, mass_flow: float | None, volumetric: float | None,
                 pressure_psia: float | None, temperature_c: float | None,
                 pipe_diameter_mm: float, full_scale: float,
                 velocity: float | None, unit_pair: str = "") -> tuple[str, bool]:
    """One compact line for the card's reserved strip.

    Returns "" when the device is not actually flowing: a hint that reads
    "0.000 m/s" is noise, not information.
    """
    if not any(is_flowing(value, full_scale)
               for value in (mass_flow, volumetric)):
        return "", False

    # Velocity already has its own label on the card; repeating it here would
    # waste the one line the strip has.
    parts: list[str] = []
    density = actual_density(gas, pressure_psia, temperature_c)
    re_number = reynolds(gas, velocity, pipe_diameter_mm, density)
    derived = standard_ratio(pressure_psia, temperature_c)
    actual = measured_ratio(volumetric, mass_flow)
    label = unit_pair or "实际/标况"
    gap = standard_gap(actual, derived)
    mismatch = gap is not None and gap > 0.03
    if gap is not None:
        # A bare number on either side is unreadable.  What the operator needs
        # is the comparison and its verdict; the two figures follow only when
        # they disagree, because that is when the detail helps.
        head = f"标况{STND_MISMATCH if mismatch else STND_CONSISTENT} 偏差 {gap * 100:.1f}%"
        if mismatch:
            head += f" · {label} 实测 {actual:.3f} ≠ 推算 {derived:.3f}"
        parts.append(head)
    elif derived is not None:
        # Flowing, but one of the two readings is unusable: say so instead of
        # presenting half an equation.
        parts.append(f"{label} 推算 {derived:.3f}（缺体积流量，无法对比）")
    if not parts:
        # Nothing measurable: an empty strip beats "管径未配置" on its own.
        return "", False
    if not mismatch and re_number is not None:
        # Only when the strip has room: an inconsistency is the headline.
        parts.append(f"Re {re_number:.3g} {flow_regime(re_number)}")
    # A missing bore is reported by the caller as a warning; repeating it here
    # would show the same fact twice in one line.
    return " · ".join(parts), mismatch


def workpoint_pct(mass_flow: float | None, full_scale: float) -> float | None:
    """Where the reading sits in the sensor range, in percent of full scale.

    Thermal meters are least trustworthy at the extremes: below ~5 % FS the
    zero drift dominates, above ~95 % FS the curve flattens out.
    """
    if mass_flow is None or full_scale <= 0:
        return None
    return abs(mass_flow) / full_scale * 100.0


def noise_pct(values: list[float] | tuple[float, ...],
              full_scale: float) -> float | None:
    """Standard deviation of a reading series as a percentage of full scale."""
    clean = [float(v) for v in values if v is not None]
    if len(clean) < 5 or full_scale <= 0:
        return None
    mean = sum(clean) / len(clean)
    var = sum((v - mean) ** 2 for v in clean) / (len(clean) - 1)
    return (var ** 0.5) / full_scale * 100.0