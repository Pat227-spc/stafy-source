.gba
; 2026-11-16 (pointer audit L22): treasure/goal message table 0x082C8984, chest ids 56-59 (0x082C8A64-0x082C8A70).
; The JP game fills these 4 ids with the item-0 message (0x088EE404, same scene as entry 0 = World1_1_Goal_1), and
; nothing in script.asm wrote them, so they still pointed at the Japanese scene. Point them at the same English
; scene entry 0 uses. armips reads entry 0 from the ROM file (already written by script.asm) so no label is needed.
.open "rom/output.gba",0x08000000
.org 0x082C8A64
	.word readu32("rom/output.gba", 0x2C8984)
	.word readu32("rom/output.gba", 0x2C8984)
	.word readu32("rom/output.gba", 0x2C8984)
	.word readu32("rom/output.gba", 0x2C8984)
.close
