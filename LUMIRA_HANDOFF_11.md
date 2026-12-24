# LUMIRA HANDOFF 11 — NL-CAD, Revisions, Driven AC, Collision, SPICE

Date: 2026-02-21 | Branch: `codex/w02-mediator-next`
Checkpoint: **`477c5e8`** (local, not pushed). Prior: `4747167`, `a251a49`.

## Implemented features

### CAD
- **`nl_cad(instruction)`** — constrained natural-language grammar → verified
  parts: `<shape> W x D x H [at X,Y,Z]` clauses separated by `;`/`and`,
  auto-cascade for unpositioned parts, 1–8 parts, full validation.
  Route: `POST /v9-creation/nl-cad`.
- **`CadRevisionStore`** — persistent revision history (atomic JSON store,
  200-entry cap) for `assembly`/`import`/`design`/`nl_cad` kinds.
  Routes: `POST|GET /v9-creation/cad-revisions` (chose `/cad-revisions` to
  avoid colliding with existing geometry `/revisions`).
- **`collision(parts)`** — exact triangle-level interference via SAT
  (11-axis separating axis test on fan-triangulated faces), AABB pruning,
  20k-check bound with honest `truncated` flag. Verified: overlapping
  cuboids → 10 face-pair hits; separated → 0; nested (contained) → 0
  (containment ≠ surface contact, documented).
  Route: `POST /v9-creation/collision`.

### Simulation
- **`ac_circuit`** — driven series-RLC AC analysis: current phasor magnitude/
  phase, impedance, real/reactive/apparent power, power factor. Verified at
  resonance (10 Vrms / 100 Ω → 0.1 A, PF = 1.0).

### Electronics
- **`spice_service.netlist()`** — SPICE DC deck generation (V/DC sources,
  resistors, ground normalization, reactive elements honestly rejected).
  Route: `POST /electronics/spice-netlist` (Brain-gated
  `electronics.circuit.plan`).

## Tests

| Suite | Result |
|---|---|
| tests/test_v9_simulation.py | **20 passed** (+3: nl_cad/revisions, collision/ac_circuit, spice) |
| Regression (cad/geometry/electronics/local_completion) | **41 passed** |
| `py_compile` all touched, `git diff --check` | clean |

Bugs fixed during testing: AtomicJsonStore API (`read`/`write` not
`load`/`save`), quad faces needed fan triangulation before SAT, boundary
`<=` AABB rejection hid touching faces, SPICE element numbering.

## Files modified

- `app/services/creator/v9_cad_service.py` (nl_cad, CadRevisionStore,
  collision/SAT helpers)
- `app/services/creator/v9_simulation_service.py` (ac_circuit)
- `app/services/inventor/spice_service.py` (**new**)
- `app/routes/v9_creation.py` (4 new endpoints + models)
- `app/routes/electronics_assistant.py` (/spice-netlist)
- `tests/test_v9_simulation.py` (+3 tests)

## Remaining software gaps (honest)

- STEP export still absent (needs CAD kernel — not fabricated).
- PCB/KiCad `.kicad_pcb`/schematic files not generated (SPICE netlist only).
- Firmware: skeletons + validation, **no build/flash pipeline** (no
  toolchain on host; safe flashing interfaces not implemented).
- Video generation adapter, camera capture, component identification,
  gesture input, voice-gesture fusion: **not implemented** — providers for
  image/vision exist but no camera pipeline or video adapter was added.
- Game engine: still template-level (`v11_game`); multi-genre/procedural/
  export breadth not verified as complete.
- FEA, multi-body dynamics, SPICE reactive elements: not implemented.
- Import revision *content* versioning exists via CadRevisionStore but no
  diff/restore UI.

## External dependencies

None added — all stdlib. KiCad/FreeCAD remain owner-decision installs.

## Git

`477c5e8` local checkpoint (6 files, +375). Working tree retains runtime
JSON modifications (uncommitted, correct) + this handoff file.
**Not pushed.**

## Honest completion assessment

Engineering/CAD/simulation core is now substantially real: NL-CAD grammar,
revisions, exact collision, driven AC, SPICE export. Still missing entire
subsystems (video gen, camera vision, gesture, game breadth, firmware build,
STEP/KiCad). Estimate ~80–85% of approved software scope implemented+tested;
remainder is concentrated in multimodal/game/firmware-build areas plus all
live/hardware acceptance. **Not 100%.**
