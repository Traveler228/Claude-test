#!/usr/bin/env python3
"""
Программа расчёта токов короткого замыкания.

Запуск:
    python main.py                  — демонстрационный пример
    python main.py --interactive    — интерактивный ввод параметров
"""

import argparse
import sys

from short_circuit import (
    Impedance,
    NetworkElement,
    ShortCircuitCalculator,
    make_line,
    make_system,
    make_transformer,
)


# ---------------------------------------------------------------------------
# Демонстрационный пример
# ---------------------------------------------------------------------------

def demo_example():
    """
    Пример: расчёт КЗ на шинах 10 кВ подстанции.

    Схема: Энергосистема → Трансформатор 110/10 кВ → Кабельная линия → Точка КЗ
    """
    print("\n" + "=" * 55)
    print("  ДЕМОНСТРАЦИОННЫЙ ПРИМЕР")
    print("  КЗ на шинах 10 кВ (конец кабельной линии)")
    print("=" * 55)

    # 1. Энергосистема 110 кВ, Sкз = 2500 МВА
    system = make_system("Энергосистема 110 кВ", u_nom=115.0, s_kz=2500.0, x_r_ratio=10.0)

    # 2. Трансформатор 110/10 кВ, 40 МВА, uкз=10.5%, Pкз=170 кВт
    trafo = make_transformer(
        "ТДН-40000/110",
        s_nom=40.0,
        u_nom=10.5,
        u_kz_pct=10.5,
        p_kz_kw=170.0,
        z0_ratio=0.85,
    )

    # 3. Кабельная линия 10 кВ, 2.5 км, ААШв-3×185
    line = make_line(
        "КЛ-10кВ 3×185, 2.5 км",
        length_km=2.5,
        r0=0.164,    # Ом/км (прямая посл.)
        x0=0.099,    # Ом/км
        r0_zero=0.74,
        x0_zero=0.30,
    )

    print("\nЭлементы расчётной схемы:")
    for el in [system, trafo, line]:
        print(f"  {el.name:30s}  Z1={el.z1.z:.4f} Ом  Z0={el.z0.z:.4f} Ом")

    # Расчёт
    calc = ShortCircuitCalculator(u_nom=10.5, elements=[system, trafo, line], ku=1.8)

    for result in calc.all_faults():
        print(result)


# ---------------------------------------------------------------------------
# Интерактивный режим
# ---------------------------------------------------------------------------

def _input_float(prompt: str, default: float = None) -> float:
    while True:
        suffix = f" [{default}]" if default is not None else ""
        raw = input(f"  {prompt}{suffix}: ").strip()
        if raw == "" and default is not None:
            return default
        try:
            return float(raw)
        except ValueError:
            print("  ! Введите числовое значение.")


def _input_int(prompt: str, choices: list[int]) -> int:
    while True:
        raw = input(f"  {prompt} ({'/'.join(map(str, choices))}): ").strip()
        try:
            val = int(raw)
            if val in choices:
                return val
        except ValueError:
            pass
        print(f"  ! Введите одно из значений: {choices}")


def interactive_mode():
    print("\n" + "=" * 55)
    print("  РАСЧЁТ ТОКОВ КОРОТКОГО ЗАМЫКАНИЯ")
    print("  Интерактивный режим")
    print("=" * 55)

    u_nom = _input_float("Номинальное напряжение в точке КЗ, кВ", default=10.5)
    ku = _input_float("Ударный коэффициент kу", default=1.8)

    elements: list[NetworkElement] = []

    while True:
        print("\nДобавить элемент схемы:")
        print("  1 — Энергосистема")
        print("  2 — Трансформатор")
        print("  3 — Линия (ввод R, X)")
        print("  0 — Завершить ввод")
        choice = _input_int("Выбор", [0, 1, 2, 3])

        if choice == 0:
            break

        elif choice == 1:
            name = input("  Название [Энергосистема]: ").strip() or "Энергосистема"
            u_sys = _input_float("Номинальное напряжение системы, кВ", default=u_nom)
            s_kz = _input_float("Мощность КЗ системы, МВА", default=1000.0)
            xr = _input_float("Соотношение X/R", default=10.0)
            elements.append(make_system(name, u_nom=u_sys, s_kz=s_kz, x_r_ratio=xr))
            print(f"  + Добавлено: {elements[-1].name}, Z1={elements[-1].z1.z:.4f} Ом")

        elif choice == 2:
            name = input("  Название [Трансформатор]: ").strip() or "Трансформатор"
            s_nom = _input_float("Номинальная мощность, МВА", default=10.0)
            u_t = _input_float("Напряжение КЗ-обмотки (напр. 10.5), кВ", default=u_nom)
            ukz = _input_float("uкз, %", default=5.5)
            pkz = _input_float("Pкз, кВт", default=60.0)
            z0r = _input_float("Коэффициент Z0/Z1 для трансформатора", default=1.0)
            elements.append(make_transformer(name, s_nom=s_nom, u_nom=u_t,
                                             u_kz_pct=ukz, p_kz_kw=pkz, z0_ratio=z0r))
            print(f"  + Добавлено: {elements[-1].name}, Z1={elements[-1].z1.z:.4f} Ом")

        elif choice == 3:
            name = input("  Название [Линия]: ").strip() or "Линия"
            length = _input_float("Длина линии, км", default=1.0)
            r1 = _input_float("r₀ (прямая посл.), Ом/км", default=0.306)
            x1 = _input_float("x₀ (прямая посл.), Ом/км", default=0.099)
            r0 = _input_float("r₀ (нулевая посл.), Ом/км", default=3 * r1)
            x0 = _input_float("x₀ (нулевая посл.), Ом/км", default=3 * x1)
            elements.append(make_line(name, length_km=length,
                                      r0=r1, x0=x1, r0_zero=r0, x0_zero=x0))
            print(f"  + Добавлено: {elements[-1].name}, Z1={elements[-1].z1.z:.4f} Ом")

    if not elements:
        print("\n! Не добавлено ни одного элемента. Выход.")
        sys.exit(0)

    calc = ShortCircuitCalculator(u_nom=u_nom, elements=elements, ku=ku)

    print("\nВыберите вид КЗ для расчёта:")
    print("  1 — Все виды КЗ")
    print("  2 — Трёхфазное (К³)")
    print("  3 — Двухфазное (К²)")
    print("  4 — Однофазное (К¹)")
    print("  5 — Двухфазное на землю (К¹¹)")
    fault_choice = _input_int("Выбор", [1, 2, 3, 4, 5])

    if fault_choice == 1:
        results = calc.all_faults()
    elif fault_choice == 2:
        results = [calc.three_phase()]
    elif fault_choice == 3:
        results = [calc.two_phase()]
    elif fault_choice == 4:
        results = [calc.one_phase()]
    else:
        results = [calc.two_phase_to_ground()]

    for r in results:
        print(r)


# ---------------------------------------------------------------------------
# Точка входа
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Расчёт токов короткого замыкания в электрических сетях",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="Запустить интерактивный режим ввода параметров",
    )
    args = parser.parse_args()

    if args.interactive:
        try:
            interactive_mode()
        except (KeyboardInterrupt, EOFError):
            print("\nВыход.")
    else:
        demo_example()


if __name__ == "__main__":
    main()
