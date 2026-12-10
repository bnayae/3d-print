# Designing for the AD5X

Our printing rules for anything we design (in SolidCraft, through `print-design`) or check in a downloaded model. SolidCraft's own guides cover how to model; this file covers what prints well. Check every rule before export, and say in one line which one changed the design.

## The machine

- FlashForge AD5X: build volume 220 × 220 × 220 mm, 0.4 mm nozzle, four filaments in the IFS (one colour per slot).
- Every part lies on a flat print face at Z = 0 (`body.print_face`). Pick the face that needs the least support and puts the strength along the layers.

## Massive parts: hollow by design

The slicer can lower the fill (prep-print offers fill options), but it always prints the full skin: walls, top and bottom layers. On a big solid body that skin is most of the filament. When you design the part, make it hollow where nothing needs to be solid:

- A thick base or block: shell it from below (open underside, walls 1.6–2.4 mm), when the part stands on its edges and the underside is not seen.
- Under a wide top: ribs or posts every 15–20 mm, so the top has something to print on (the printer bridges only about 10–20 mm in mid-air).
- Keep it solid only where screws, pegs, hooks or loads go, and around them (a boss of at least 2 walls).
- Say the saving in one line when you show the design ("hollow underside with ribs: about 40% less filament").

## Walls and small details

- Minimum wall 1.2 mm (3 lines of the 0.4 mm nozzle). Thin features at least 0.8 mm.
- Embossed or engraved text at least 0.6 mm deep and 5 mm tall, so it reads after printing.

## Fits

- Clearance between parts: 0.2–0.3 mm per side for a sliding fit, 0.4–0.5 mm for a loose one.
- Holes print slightly small: add 0.1–0.2 mm to their diameter.

## Overhangs and the first layer

- Keep overhangs at 45° or less; steeper needs support, which leaves marks.
- Chamfer the edges that touch the bed instead of rounding them (a rounded bottom edge is an overhang).
- A 0.3–0.5 mm chamfer on the bottom edge keeps the first layer from spreading out ("elephant's foot") on a part that must fit.
- Keep bridges short; a long span sags.

## Colours

When we design the model, give each colour its own part where the design allows (a lid, an insert, a badge that glues or snaps on), so each colour prints on its own plate with no colour changes. Keep colour that must sit inside one part to a few layers (top or bottom face, a band) rather than up the whole height. See `prep-print`'s `references/colour-plan.md`. In SolidCraft each colour is its own body with a slot material (`print-design` Step 2).

## Grips between parts

Grips between parts (snap fit, clip, latch, any place two or more parts hold each other): the grip must be **firm and one-way**, so the parts don't come apart. Design it so, and check it in a downloaded model:

- **One-way by default:** a hook whose catch face is square (90°) to the pull-out direction, so it locks and can't be pulled off; a ramp (about 30°) on the push-in side so it goes together by hand. Make it releasable (angled catch, release tab, screw, friction pin) only when the user asks. Record the choice in `SPEC.md` **Decisions**.
- **Strong on both sides, filament only where the load is.** A grip fails at the hook, at the root where it grows from the part, or at the ledge it grabs; all three must be strong. Put the material there, not into the whole part:
  - The hook arm 1.6–2.5 mm thick: the walls (about 1.3 mm from each side) fill it completely, so it prints solid whatever the infill. A hook that catches by 1–1.5 mm (more than the gap between the parts, 0.2–0.3 mm per side). The arm at least about 5 times as long as it is thick, so it bends once without breaking (PLA is stiff).
  - The root: a local pad or rib about twice the arm's thickness where the arm meets the part, with a rounded root (0.5–1 mm fillet), where it would otherwise crack. Thicken that spot, not the whole part.
  - The ledge or surface the hook grabs: at least as thick as the arm and joined to a wall or rib, never a free thin lip.
- **Print it strong:** lay the flexing arm along the layers (it bends within a layer, never across layer lines, where a printed hook snaps off).
- A downloaded model whose grip is thinner or releasable: say so in one line and propose the fix (thicker arm, square catch) before printing.
