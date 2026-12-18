 # R.E.P.O.-Style Extraction Horror (Prototype)

## Game concept
A first-person physics horror extraction game inspired by R.E.P.O., built in Godot with custom Blender models. Players sneak through a haunted six-room mansion with two robot companions, use a gravity beam to load fragile valuables into a cart, press them into cash bags, and meet rising quotas across three runs while surviving noise- and sight-based monsters.

## Current progress
- [x] Custom Blender models for collector robots (4 colors), gravity grabber, utility cart, and 8 loot items (`models/player`, `models/loot`)
- [x] Six-room mansion-laboratory level with starting van, press extraction station, lighting, and under-furniture hiding gaps (`60-70 cm`)
- [x] First-person movement, stamina sprint, flashlight, crouch-shrink (`Ctrl`), and forward roll (`Q`)
- [x] Gravity beam physics with mass-based drag, rotation (`R`), distance scroll, and impact damage/breakage on loot
- [x] Cart towing and press extraction station converting loot into cash bags
- [x] Four custom monsters (blind watchman, hooded shadow, floating head, wind-up duck trap) with noise/sight AI and stun/orb drops
- [x] Main menu, pause menu (`Esc`), 3-run quota loop ($3,000 / $7,000 / $12,000), shop station, and 2 AI robot companions
- [ ] Full playtest polish for known AI/physics edge cases (gravity-beam jitter on heavy items, duck-trap edge behavior, and companion pathing around tight doorways)

## Prototype screenshots

<img width="1652" height="954" alt="Screenshot 2026-12-18 at 20 33 48" src="https://github.com/user-attachments/assets/2538c9c7-1ba2-4d41-9e59-636dba55f252" />

*Mansion rooms with furniture clearance, lighting, and placed valuables ready for extraction.*
<img width="841" height="479" alt="Screenshot 2026-12-18 at 20 36 55" src="https://github.com/user-attachments/assets/3abc852e-ed8b-4d77-b960-b42739ad4f82" />
<img width="692" height="395" alt="Screenshot 2026-12-18 at 20 37 12" src="https://github.com/user-attachments/assets/fd8605c7-2213-46a7-aef2-00eb6a4ed346" />
<img width="1128" height="590" alt="Screenshot 2026-12-18 at 20 30 42" src="https://github.com/user-attachments/assets/814a9d43-1180-4f50-947d-98bef9edc2e7" />
<img width="1159" height="656" alt="Screenshot 2026-12-18 at 20 36 40" src="https://github.com/user-attachments/assets/f35454c8-276c-4143-9ac7-1f63177eb3d4" />


*Extraction platform with the overhead press, cash readout, and physics-driven loot handling.*

## How one feature works
- **Feature:** Gravity beam grab, mass drag, and impact damage (`scripts/gravity_beam.gd`, `grab_beam_tick()`).
- **Trigger & flow:** Holding Left Mouse Button casts a ray up to 4 meters; if it hits a rigid loot item or cart handle, `grab_beam_tick()` applies spring-like attraction toward the target point (adjustable with the scroll wheel and rotated with `R`), scales pull resistance by item mass, and deducts dollar value when collision impulse exceeds the fragility threshold.
- **What the player sees:** A glowing cyan beam from the handheld coil, inertia/lag on heavier items like the piano, floating `-$` damage popups, sparks/glass sounds, and shattering when value reaches `$0`.
- **Predicted effect of one change:** Raising the impact-damage threshold (or clamping max impulse inside the cart bounds) will stop minor bumps during transport from shattering vases while keeping intentional throws destructive.

## Semester 2 roadmap
| Feature | Description | Priority |
| --- | --- | --- |
| Gravity beam & AI stability | Fix heavy-object jitter on the beam, refine duck-trap triggers, and prevent monsters from leaving the mansion bounds | High |
| Companion navigation & teamwork | Improve two-bot piano carrying, doorway avoidance, and hiding behavior under tables | High |
| Audio & feedback polish | Add spatialized foley, richer radio/press cues, and cleaner hit-stop/camera shake feedback | Medium |
| Level variety & procedural layout | Expand room variants, alternate loot spawns, and hazards across runs 2 and 3 | Medium |
| Save system & co-op readiness | Persist upgrades/stats cleanly across sessions and scope lightweight multiplayer sync | Low |
