.gba
; Move the VWF.bps routine from 0x08FF6F38 to 0x08F36F38 so the 16 MiB image
; keeps a large trailing 0xFF tail. The SuperCard official client (v2.71)
; trims that tail and appends its restart / real-time-save payload there;
; the payload must end below 0x01000000 (16 MiB). The hook at 0x08003946
; already loads the address at 0x08003990 and BL's the game's bx r1 trampoline
; at 0x081433B0, so only that word needs updating.
;
; Bytes match VWF.bps, including the 0x4501 width-check encoding; patches/05_vwf_cmp_lo.asm
; (rewritten to this new address by tools/pad_tail.py) re-encodes it to 0x4281.
; Width tables are placed by asm/VWF/VWF.asm at 0x08F37000 / 0x08F3A000 / 0x08F3D000.
;
; Assembled only when build.sh is passed --pad-tail.

.open "rom/output.gba",0x08000000
.thumb

.org 0x08003990
	.word 0x08F36F39

.org 0x08F36F38
VWF_Code:
	push	{r4, lr}
	add	r3,r0,0
	mov	r4,#0
	add	r0,#0x20
	ldrb	r0,[r0]
	cmp	r0,#0x84
	bne	vwf_not_84
	mov	r4,#1
	b	vwf_font_ready
vwf_not_84:
	cmp	r0,#0x8c
	bne	vwf_font_ready
	mov	r4,#2
vwf_font_ready:
	ldrh	r2,[r3,#0x14]
	ldr	r0,[r3,#0x10]
	add	r2,r2,r0
	ldrb	r0,[r2]
	mov	r1,#0x3f
	and	r1,r0
	lsl	r0,r1,#1
	add	r0,r0,r1
	lsl	r0,r0,#6
	ldrb	r1,[r2,#1]
	ldr	r2,[pc,#0x18]	; vwf_mask
	add	r1,r1,r2
	add	r0,r0,r1
	lsl	r0,r0,#0x11
	asr	r1,r0,#0x10
	mov	r2,#0x1e
	ldrsh	r0,[r3,r2]
	.halfword 0x4501		; cmp r1, r0 (VWF.bps hi-reg form; 05_vwf_cmp_lo.asm fixes this)
	bhs	vwf_width_zero
	ldr	r0,[r3,#0x20]
	add	r0,r0,r1
	ldrh	r1,[r0,#8]
	b	vwf_got_width
	.halfword 0
vwf_mask:
	.word 0x0000FFC0
vwf_width_zero:
	mov	r1,#0
vwf_got_width:
	lsl	r0,r4,#1
	add	r0,r0,r4
	lsl	r0,r0,#0xc
	add	r0,r0,r1
	ldr	r1,[pc,#0x24]	; vwf_table
	add	r0,r0,r1
	ldrb	r0,[r0]
	add	r1,r0,0
	cmp	r0,#0xff
	bne	vwf_store_w
	ldrb	r1,[r3,#0x18]
vwf_store_w:
	strb	r1,[r3,#9]
	ldrb	r0,[r3,#0x19]
	strb	r0,[r3,#0xa]
	ldr	r0,[r3,#0xc]
	cmp	r0,#0
	bne	vwf_advance_mode
	ldrh	r0,[r3,#4]
	add	r2,r1,0
	add	r0,r0,r2
	strh	r0,[r3,#4]
	b	vwf_step_src
	.halfword 0
vwf_table:
	.word 0x08F37000
vwf_advance_mode:
	cmp	r0,#1
	bne	vwf_mode_2
	ldrb	r1,[r3,#9]
	ldrh	r0,[r3,#4]
	sub	r0,r0,r1
	strh	r0,[r3,#4]
	b	vwf_step_src
vwf_mode_2:
	cmp	r0,#2
	bne	vwf_mode_3
	ldrh	r0,[r3,#6]
	ldrb	r1,[r3,#0xa]
	add	r0,r0,r1
	b	vwf_store_y
vwf_mode_3:
	cmp	r0,#3
	bne	vwf_step_src
	ldrb	r1,[r3,#0xa]
	ldrh	r0,[r3,#6]
	sub	r0,r0,r1
vwf_store_y:
	strh	r0,[r3,#6]
vwf_step_src:
	ldrh	r0,[r3,#0x14]
	add	r0,#2
	strh	r0,[r3,#0x14]
	pop	{r4, pc}

; Clear the old VWF.bps placement so the tail is 0xFF for the SuperCard client.
.org 0x08FF6F38
	.fill 0xAE, 0xFF

.close
