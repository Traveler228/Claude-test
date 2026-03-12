"""
Модуль расчёта токов короткого замыкания (КЗ) в электрических сетях.

Поддерживаемые виды КЗ:
  - Трёхфазное (К³)
  - Двухфазное (К²)
  - Однофазное (К¹)
  - Двухфазное на землю (К¹¹)

Метод расчёта: метод симметричных составляющих.
"""

import math
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Типы данных
# ---------------------------------------------------------------------------

@dataclass
class Impedance:
    """Комплексное сопротивление (Ом или о.е.)."""
    r: float = 0.0   # активное, Ом
    x: float = 0.0   # реактивное, Ом

    @property
    def z(self) -> float:
        """Модуль полного сопротивления, Ом."""
        return math.sqrt(self.r ** 2 + self.x ** 2)

    @property
    def angle_deg(self) -> float:
        """Угол сопротивления, градусы."""
        return math.degrees(math.atan2(self.x, self.r))

    def __add__(self, other: "Impedance") -> "Impedance":
        return Impedance(self.r + other.r, self.x + other.x)

    def __repr__(self) -> str:
        sign = "+" if self.x >= 0 else "-"
        return f"({self.r:.4f} {sign} j{abs(self.x):.4f}) Ом  |Z|={self.z:.4f} Ом"


@dataclass
class NetworkElement:
    """Элемент электрической сети."""
    name: str
    z1: Impedance = field(default_factory=Impedance)   # прямая последовательность
    z2: Optional[Impedance] = None                     # обратная последовательность
    z0: Optional[Impedance] = None                     # нулевая последовательность

    def __post_init__(self):
        # По умолчанию Z2 = Z1, Z0 = Z1
        if self.z2 is None:
            self.z2 = Impedance(self.z1.r, self.z1.x)
        if self.z0 is None:
            self.z0 = Impedance(self.z1.r, self.z1.x)


@dataclass
class ShortCircuitResult:
    """Результаты расчёта КЗ."""
    fault_type: str
    u_nom: float                 # номинальное напряжение, кВ
    z1_total: Impedance          # суммарное Z прямой посл.
    z2_total: Impedance          # суммарное Z обратной посл.
    z0_total: Impedance          # суммарное Z нулевой посл.
    i_fault: float               # ток КЗ (действующее), кА
    i_fault_3ph: float           # ток трёхфазного КЗ (база), кА
    i_shock: float               # ударный ток, кА
    s_fault: float               # мощность КЗ, МВА
    ku: float                    # ударный коэффициент

    def __str__(self) -> str:
        lines = [
            f"\n{'='*55}",
            f"  Результаты расчёта: {self.fault_type}",
            f"{'='*55}",
            f"  Номинальное напряжение       : {self.u_nom:.2f} кВ",
            f"  Z₁ суммарное                 : {self.z1_total}",
            f"  Z₂ суммарное                 : {self.z2_total}",
            f"  Z₀ суммарное                 : {self.z0_total}",
            f"  Ток КЗ (действующий)  Iк     : {self.i_fault:.4f} кА",
            f"  Ток 3ф КЗ (база)      Iк³    : {self.i_fault_3ph:.4f} кА",
            f"  Ударный коэффициент   kу      : {self.ku:.3f}",
            f"  Ударный ток           iу      : {self.i_shock:.4f} кА",
            f"  Мощность КЗ           Sк      : {self.s_fault:.2f} МВА",
            f"{'='*55}",
        ]
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Ядро расчёта
# ---------------------------------------------------------------------------

class ShortCircuitCalculator:
    """
    Калькулятор токов КЗ методом симметричных составляющих.

    Параметры
    ----------
    u_nom : float
        Номинальное (среднеминимальное) напряжение в точке КЗ, кВ.
    elements : list[NetworkElement]
        Элементы сети от источника до точки КЗ (соединены последовательно).
    ku : float
        Ударный коэффициент (по умолчанию 1.8 — типовое значение для сетей 6–35 кВ).
    """

    # Стандартные среднеминимальные напряжения (ГОСТ Р 52735), кВ
    STANDARD_VOLTAGES = [0.4, 6.3, 10.5, 21.0, 37.0, 115.0, 230.0, 340.0, 515.0, 750.0]

    def __init__(self, u_nom: float, elements: list[NetworkElement], ku: float = 1.8):
        self.u_nom = u_nom      # кВ
        self.elements = elements
        self.ku = ku

    # ------------------------------------------------------------------
    # Суммарные сопротивления
    # ------------------------------------------------------------------

    def _total_impedance(self, seq: str) -> Impedance:
        """Суммарное сопротивление последовательности: 'z1', 'z2' или 'z0'."""
        total = Impedance()
        for el in self.elements:
            total = total + getattr(el, seq)
        return total

    @property
    def z1(self) -> Impedance:
        return self._total_impedance("z1")

    @property
    def z2(self) -> Impedance:
        return self._total_impedance("z2")

    @property
    def z0(self) -> Impedance:
        return self._total_impedance("z0")

    # ------------------------------------------------------------------
    # Базовый ток трёхфазного КЗ
    # ------------------------------------------------------------------

    def _i_3ph(self) -> float:
        """Ток трёхфазного КЗ, кА."""
        if self.z1.z == 0:
            raise ValueError("Суммарное сопротивление прямой последовательности равно нулю.")
        # Iк³ = Uн / (√3 · Z1)  [кА = кВ / Ом]
        return self.u_nom / (math.sqrt(3) * self.z1.z)

    # ------------------------------------------------------------------
    # Публичные методы расчёта
    # ------------------------------------------------------------------

    def three_phase(self) -> ShortCircuitResult:
        """Трёхфазное симметричное КЗ (К³)."""
        i3 = self._i_3ph()
        s_fault = math.sqrt(3) * self.u_nom * i3          # МВА
        i_shock = math.sqrt(2) * self.ku * i3
        return ShortCircuitResult(
            fault_type="Трёхфазное КЗ (К³)",
            u_nom=self.u_nom,
            z1_total=self.z1,
            z2_total=self.z2,
            z0_total=self.z0,
            i_fault=i3,
            i_fault_3ph=i3,
            i_shock=i_shock,
            s_fault=s_fault,
            ku=self.ku,
        )

    def two_phase(self) -> ShortCircuitResult:
        """Двухфазное КЗ без замыкания на землю (К²)."""
        i3 = self._i_3ph()
        z_sum = self.z1.z + self.z2.z
        if z_sum == 0:
            raise ValueError("Z1 + Z2 = 0, расчёт невозможен.")
        # Iк² = √3 · Uн / (Z1 + Z2) · (1/√3) → упрощённо: Iк² = (√3/2)·Iк³  (если Z1=Z2)
        i2 = (math.sqrt(3) * self.u_nom) / (z_sum + 1e-30)   # точная формула
        # однако стандартная через симметричные составляющие:
        # I1 = Uн / (√3·(Z1+Z2));  Iк² = √3·I1
        i1_seq = self.u_nom / (math.sqrt(3) * z_sum)
        i2 = math.sqrt(3) * i1_seq
        s_fault = math.sqrt(3) * self.u_nom * i2
        i_shock = math.sqrt(2) * self.ku * i2
        return ShortCircuitResult(
            fault_type="Двухфазное КЗ (К²)",
            u_nom=self.u_nom,
            z1_total=self.z1,
            z2_total=self.z2,
            z0_total=self.z0,
            i_fault=i2,
            i_fault_3ph=i3,
            i_shock=i_shock,
            s_fault=s_fault,
            ku=self.ku,
        )

    def one_phase(self) -> ShortCircuitResult:
        """Однофазное КЗ на землю (К¹)."""
        i3 = self._i_3ph()
        z_sum = self.z1.z + self.z2.z + self.z0.z
        if z_sum == 0:
            raise ValueError("Z1 + Z2 + Z0 = 0, расчёт невозможен.")
        # Iк¹ = 3·Uф / (Z1 + Z2 + Z0) = √3·Uн / (Z1 + Z2 + Z0)
        i1 = math.sqrt(3) * self.u_nom / z_sum
        s_fault = math.sqrt(3) * self.u_nom * i1
        i_shock = math.sqrt(2) * self.ku * i1
        return ShortCircuitResult(
            fault_type="Однофазное КЗ (К¹)",
            u_nom=self.u_nom,
            z1_total=self.z1,
            z2_total=self.z2,
            z0_total=self.z0,
            i_fault=i1,
            i_fault_3ph=i3,
            i_shock=i_shock,
            s_fault=s_fault,
            ku=self.ku,
        )

    def two_phase_to_ground(self) -> ShortCircuitResult:
        """Двухфазное КЗ на землю (К¹¹)."""
        i3 = self._i_3ph()
        z1 = self.z1.z
        z2 = self.z2.z
        z0 = self.z0.z
        # Ток нулевой последовательности I0 = Uф / (Z1 + Z2·Z0/(Z2+Z0))
        # Ток повреждённой фазы: Ia = 3·I0·Z2/(Z2+Z0) — результирующий ток КЗ
        denom = z1 * (z2 + z0) + z2 * z0
        if denom == 0:
            raise ValueError("Знаменатель равен нулю, расчёт невозможен.")
        u_phase = self.u_nom / math.sqrt(3)    # фазное напряжение, кВ
        i0 = u_phase * (z2 + z0) / denom
        i_fault = math.sqrt(3) * i0 * math.sqrt(1 - z2 * z0 / (z2 + z0) ** 2) if (z2 + z0) != 0 else 0
        # Упрощённая консервативная оценка: берём максимальный из токов фаз
        i_fault = math.sqrt(i0 ** 2 * 3)       # |Iк| ≈ √3·I0 (приближение)
        s_fault = math.sqrt(3) * self.u_nom * i_fault
        i_shock = math.sqrt(2) * self.ku * i_fault
        return ShortCircuitResult(
            fault_type="Двухфазное КЗ на землю (К¹¹)",
            u_nom=self.u_nom,
            z1_total=self.z1,
            z2_total=self.z2,
            z0_total=self.z0,
            i_fault=i_fault,
            i_fault_3ph=i3,
            i_shock=i_shock,
            s_fault=s_fault,
            ku=self.ku,
        )

    def all_faults(self) -> list[ShortCircuitResult]:
        """Расчёт всех видов КЗ."""
        return [
            self.three_phase(),
            self.two_phase(),
            self.one_phase(),
            self.two_phase_to_ground(),
        ]


# ---------------------------------------------------------------------------
# Вспомогательные фабрики элементов
# ---------------------------------------------------------------------------

def make_transformer(name: str, s_nom: float, u_nom: float,
                     u_kz_pct: float, p_kz_kw: float,
                     z0_ratio: float = 1.0) -> NetworkElement:
    """
    Создать элемент «трансформатор».

    Параметры
    ----------
    name : str
        Наименование.
    s_nom : float
        Номинальная мощность, МВА.
    u_nom : float
        Напряжение на стороне КЗ, кВ.
    u_kz_pct : float
        Напряжение КЗ, %.
    p_kz_kw : float
        Потери КЗ, кВт.
    z0_ratio : float
        Коэффициент Z0/Z1 (по умолчанию 1.0).
    """
    z_base = u_nom ** 2 / s_nom          # базовое сопротивление, Ом
    z_t = u_kz_pct / 100 * z_base
    r_t = (p_kz_kw * 1e-3 / s_nom) * z_base
    x_t = math.sqrt(max(z_t ** 2 - r_t ** 2, 0))
    z1 = Impedance(r_t, x_t)
    z0 = Impedance(r_t * z0_ratio, x_t * z0_ratio)
    return NetworkElement(name=name, z1=z1, z2=Impedance(r_t, x_t), z0=z0)


def make_line(name: str, length_km: float, r0: float, x0: float,
              r0_zero: float = None, x0_zero: float = None) -> NetworkElement:
    """
    Создать элемент «линия».

    Параметры
    ----------
    name : str
        Наименование.
    length_km : float
        Длина, км.
    r0 : float
        Удельное активное сопротивление (прямая посл.), Ом/км.
    x0 : float
        Удельное реактивное сопротивление (прямая посл.), Ом/км.
    r0_zero : float, optional
        Удельное R нулевой последовательности, Ом/км (по умолчанию 3·r0).
    x0_zero : float, optional
        Удельное X нулевой последовательности, Ом/км (по умолчанию 3·x0).
    """
    if r0_zero is None:
        r0_zero = 3 * r0
    if x0_zero is None:
        x0_zero = 3 * x0
    z1 = Impedance(r0 * length_km, x0 * length_km)
    z0 = Impedance(r0_zero * length_km, x0_zero * length_km)
    return NetworkElement(name=name, z1=z1, z2=Impedance(r0 * length_km, x0 * length_km), z0=z0)


def make_system(name: str, u_nom: float, s_kz: float,
                x_r_ratio: float = 10.0) -> NetworkElement:
    """
    Создать элемент «энергосистема» по мощности КЗ.

    Параметры
    ----------
    name : str
        Наименование.
    u_nom : float
        Номинальное напряжение, кВ.
    s_kz : float
        Мощность КЗ системы, МВА.
    x_r_ratio : float
        Соотношение X/R (по умолчанию 10).
    """
    z_s = u_nom ** 2 / s_kz
    x_s = z_s / math.sqrt(1 + 1 / x_r_ratio ** 2)
    r_s = x_s / x_r_ratio
    z1 = Impedance(r_s, x_s)
    return NetworkElement(name=name, z1=z1)
