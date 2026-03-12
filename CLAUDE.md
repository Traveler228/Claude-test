# CLAUDE.md — AI Assistant Guide

This file provides context and conventions for AI assistants (Claude and others) working in this repository.

## Project Overview

This is a **short-circuit current calculator** for electrical power networks, implemented in pure Python. It computes fault currents using the **symmetric component method** (per GOST R 52735 — the Russian national standard for short-circuit current calculations).

The project has no external dependencies and targets Python 3.10+.

## Repository Structure

```
Claude-test/
├── short_circuit.py   # Core library: data classes, calculator, factory functions
├── main.py            # Entry point: CLI, demo mode, interactive mode
├── README.md          # Russian-language user documentation
├── .gitignore         # Excludes __pycache__, *.pyc, *.pyo
└── CLAUDE.md          # This file
```

There are no subdirectories, no tests, no build scripts, and no external package files (no `requirements.txt`, `setup.py`, or `pyproject.toml`).

## Architecture

### `short_circuit.py` — Core Library

All electrical calculation logic lives here. The design uses **dataclasses** and the **factory pattern**.

#### Data Classes

| Class | Purpose |
|---|---|
| `Impedance` | Complex resistance (R + jX). Has computed properties `z` (magnitude) and `angle_deg`. Supports `+` operator for series addition. |
| `NetworkElement` | A circuit element (system, transformer, or line) carrying Z1, Z2, Z0 sequence impedances. If Z2/Z0 are not provided, they default to Z1. |
| `ShortCircuitResult` | Immutable result of a fault calculation. Holds fault type, impedances, currents, and power. Has a formatted `__str__` for display. |

#### `ShortCircuitCalculator`

The main calculation engine. Takes `u_nom` (kV), a list of `NetworkElement` objects (series-connected from source to fault point), and `ku` (shock factor, default 1.8).

- `z1`, `z2`, `z0` — properties returning summed sequence impedances across all elements
- `three_phase()` → K³ fault
- `two_phase()` → K² fault
- `one_phase()` → K¹ fault
- `two_phase_to_ground()` → K¹¹ fault
- `all_faults()` → list of all four results

Constant `STANDARD_VOLTAGES` lists GOST standard medium-minimum voltages in kV.

#### Factory Functions

These create `NetworkElement` instances from engineering parameters:

| Function | Parameters | Notes |
|---|---|---|
| `make_system(name, u_nom, s_kz, x_r_ratio)` | Voltage (kV), fault power (MVA), X/R ratio | Z2=Z0=Z1 by default |
| `make_transformer(name, s_nom, u_nom, u_kz_pct, p_kz_kw, z0_ratio)` | Rated power (MVA), voltage (kV), short-circuit voltage (%), losses (kW), Z0/Z1 ratio | Z2=Z1 always |
| `make_line(name, length_km, r0, x0, r0_zero, x0_zero)` | Length (km), specific resistances (Ω/km) | Zero-sequence defaults to 3× positive sequence if not given |

### `main.py` — Entry Point

Provides two modes:

- **Demo mode** (`python main.py`): Hardcoded example — 110 kV system → 40 MVA transformer → 2.5 km cable → 10 kV fault point. All four fault types are printed.
- **Interactive mode** (`python main.py --interactive`): Prompts the user to enter network elements one by one, then select the fault type.

Helper functions `_input_float()` and `_input_int()` handle validated console input with defaults.

## Running the Program

```bash
# Demo (no dependencies needed)
python main.py

# Interactive element entry
python main.py --interactive
# or
python main.py -i
```

Requires **Python 3.10+** only. No installation step is needed.

## Key Formulas

| Fault type | Current formula |
|---|---|
| Three-phase (K³) | `Ik = Un / (√3 · Z1)` |
| Two-phase (K²) | `Ik = √3·Un / (Z1 + Z2)` |
| One-phase (K¹) | `Ik = √3·Un / (Z1 + Z2 + Z0)` |
| Two-phase-to-ground (K¹¹) | Approximated as `√3 · I0` (conservative estimate) |
| Shock current | `iy = √2 · ku · Ik` |
| Fault power | `Sk = √3 · Un · Ik` |

## Conventions and Code Style

- **Language**: All user-facing strings, docstrings, and comments are written in **Russian**. Preserve this convention. Variable names and class names use English or transliterated names.
- **Type hints**: All function signatures use type hints. Maintain this.
- **Dataclasses**: Data containers use `@dataclass`. Do not switch to plain classes or dicts.
- **No external libraries**: The project deliberately uses only the Python standard library (`math`, `dataclasses`, `typing`, `argparse`). Do not add third-party dependencies without explicit discussion.
- **No tests**: There is currently no test suite. If adding tests, use `unittest` (stdlib) or `pytest` — note that `pytest` would be the first external dependency.
- **Formatting**: No formatter config exists. Follow PEP 8. Keep the existing separator comment style (`# ---...---`).
- **Error handling**: Raise `ValueError` for physically invalid inputs (zero impedance denominators). Interactive mode catches `KeyboardInterrupt`/`EOFError` at the top level only.

## Domain Knowledge Notes

- **Sequence impedances**: Z1 = positive sequence, Z2 = negative sequence, Z0 = zero sequence. For symmetric elements (lines, some transformers), Z2 = Z1. Z0 differs significantly for transformers depending on winding configuration.
- **Units**: All impedances in **Ohms**, voltages in **kV**, currents in **kA**, powers in **MVA**, losses in **kW**.
- **`u_nom`**: Should be the GOST standard medium-minimum voltage at the fault point (e.g. 10.5 kV for a 10 kV network, not 10.0).
- **`ku` (shock factor)**: Typical value is 1.8 for 6–35 kV networks. For high-voltage networks it may be higher (up to 1.92).
- **Zero-sequence for lines**: Defaults to 3× positive sequence values, which is a common approximation for overhead lines. Cable lines require explicit `r0_zero`/`x0_zero` values.

## Git Workflow

- Default branch: `master`
- Claude assistant branches follow the pattern: `claude/<task-slug>`
- Commit messages have been written in **Russian** in this repository. Maintain that convention.
- There is no CI/CD pipeline. No pre-commit hooks or linters are configured.
