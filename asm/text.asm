; English text engine. tools/build.py assembles this over the cart placed at $100000 of a blank LoROM image, so the
; cart's own CPU addresses ($A0-$BF) are the org addresses. Data (font, strings, cells, maps, tables) is written by
; build.py at the !addresses it passes in. Hook list and layout: docs/re/english-engine.md.
lorom

!CODE      = $11D9      ; $11D9+ = the game's text variables, see docs/re/text-engine.md
!FONTMODE  = $11DA
!INVERT    = $11DB
!VRAM0     = $11E2      ; first glyph VRAM word address
!VRAM      = $11E4      ; next free
!TILE      = $11E6      ; next free tile (starts at $0C)
!ATTR      = $11E8
!COL       = $11F2      ; low byte = column; the high byte was always 0. Now: bit 7 = open column, bits 0-2 = pixel.
                        ; Every reset in the game (start, newline, clear) stores 16 bits, so the pen resets by itself.
!ROW       = $11F4
!DMABUF    = $11FD      ; 3 columns x 2 tiles x 16 bytes
!CARRY     = $125D      ; the open column's pixels (32 bytes); $11FD-$127C is cleared by $A0:A354
!GLYPHSIZE = 96

; ---------------------------------------------------------------- hooks in the game's code
org $A0A449
    jsr TextChar                ; was jsr $A45E

org $A0AFB6
    jml CellBlit                ; php / rep #$30 / pha

org $A096DB
    jml Remap                   ; php / rep #$30 / phb

; Text speed: English has about twice the letters of the Japanese, so letters come twice as fast.
org $A0A367
    db $02
org $A0A3D1
    db $02
org $A0A5D0
    db $02
org $A0A5DB
    db $04

org $A0F300                     ; free tail of bank $A0
TextChar:                       ; A = code; 16-bit A/X from the caller
    php
    rep #$30
    cmp #$0020
    bcc .original
    cmp #$007F
    bcs .original
    pha
    lda !FONTMODE
    and #$00FF
    beq .originalpop
    pla
    jsl VwfChar
    plp
    rts
.originalpop:
    pla
.original:                      ; Japanese glyphs and the 16 px blank ($0000) keep the game's own path
    pha
    lda !COL
    bpl +
    and #$00FF                  ; close the half-filled column
    inc a
    sta !COL
+   pla
    plp
    jmp $A45E
assert pc() <= $A0F400

; ---- digits: the English digit fills the left half of its cell, so the next digit moves 8 px left
macro cmpl(addr)                ; keep the length and A, drop the store of a blank right half
    org <addr>
    db $CF
endmacro

%cmpl($A19010)                  ; character select "1P": right half
%cmpl($A1901A)
org $A1900B : sta.l $7E38DC     ; character select "1P": column 6 (centred)
org $A19015 : sta.l $7E391C
%cmpl($A1D590)                  ; Donjara turn box "1P"
%cmpl($A1D59A)
%cmpl($A1D7F7)                  ; Donjara pay box "1P"
%cmpl($A1D801)
%cmpl($A2E9B9)                  ; Pata-Pata "1P"
%cmpl($A2E9C3)
org $A2E9B4 : sta.l $7E426A     ; Pata-Pata "1P": column 13 (centred)
org $A2E9BE : sta.l $7E42AA

org $A1D5DF : sta.l $7E417A     ; tiles left, units
org $A1D5E4 : sta.l $7E417C
org $A1D5E9 : sta.l $7E41BA
org $A1D5EE : sta.l $7E41BC
org $A1D63E : sta.l $7E41FA     ; chips, units
org $A1D643 : sta.l $7E41FC
org $A1D648 : sta.l $7E423A
org $A1D64D : sta.l $7E423C
org $A1D714 : sta.l $7E4332     ; points, tens: column 17
org $A1D719 : sta.l $7E4334
org $A1D71E : sta.l $7E4372
org $A1D723 : sta.l $7E4374
org $A1D732 : sta.l $7E4334     ; points, units: column 18
org $A1D737 : sta.l $7E4336
org $A1D73C : sta.l $7E4374
org $A1D741 : sta.l $7E4376
org $A1D7C1 : sta.l $7E43F8     ; chips, units
org $A1D7C6 : sta.l $7E43FA
org $A1D7CB : sta.l $7E4438
org $A1D7D0 : sta.l $7E443A

org $A2E9F0 : sta.l $7E43F6     ; Pata-Pata turns left, tens: column 19 ("Turns left 10", centred)
org $A2E9F5 : sta.l $7E43F8
org $A2E9FA : sta.l $7E4436
org $A2E9FF : sta.l $7E4438
org $A2EA0F : sta.l $7E43F8     ; units: column 20
org $A2EA14 : sta.l $7E43FA
org $A2EA19 : sta.l $7E4438
org $A2EA1E : sta.l $7E443A

org $A2D3D4 : ldx.w #$03A6      ; options: music, sound effects, turns, units
org $A2D40C : ldx.w #$0466
org $A2D48F : ldx.w #$02E6

; Triathlon event digit: from column 13 to 18 ("Event 1")
org $A2CF93 : sta.l $7E3134
org $A2CF98 : sta.l $7E3136
org $A2CF9D : sta.l $7E3174
org $A2CFA2 : sta.l $7E3176

; Pair Match
org $A2E012 : ldx.w #$031A      ; turn "1P": column 13 (centred)
org $A2E015 : jsr PlayerDigit
org $A2E06B : ldx.w #$0316      ; score "2P": column 11 (centred with "+10 points")
org $A2E06E : jsr PlayerDigit
org $A2E07D : ldy.w #$3B2C      ; "+10 points" destination: column 14
org $A2E0B3 : ldx.w #$0312      ; double "3P": column 9 (centred)
org $A2E0B6 : jsr PlayerDigit
org $A2E105 : ldx.w #$0312      ; half "3P": column 9 (centred)
org $A2E108 : jsr PlayerDigit
org $A2E080 : lda.w #$0A02      ; "+10 points" strip: 10 columns x 2 rows, was 6
org $A2E23D                     ; its place for characters 4-6 ("+5"): column 10
    dw $4824,$4824,$4824
org $A2E243                     ; and 7-9 ("+1"): column 20
    dw $4838,$4838,$4838
org $A2E03F : ldx.w #$03E4      ; tiles left, tens (col 18)
org $A2E051 : ldx.w #$03E6      ; tiles left, units (col 19)
org $A2E15E : ldx.w #$03D8      ; score, hundreds (col 12)
org $A2E17A : ldx.w #$03DA      ; score, tens (col 13)
org $A2E18C : ldx.w #$03DC      ; score, units (col 14)
org $A2E18F : jsr PlayerDigit   ; units digit: left half only so col 15 ("points") is untouched
org $A2E0D9
    jsl SignPos
    db $80, $0C                 ; bra $E0EB: lda #plus / jsr stamp
org $A2E12D
    jsl SignPos
    db $80, $0C                 ; bra $E13F: lda #minus / jsr stamp

org $A2E0EE : jsr PlayerDigit   ; the sign, left half only
org $A2E142 : jsr PlayerDigit

; Results: "No." stands left of the rank number, so the number goes 4 columns to the right (docs/re/graphics.md)
org $A29692 : ldy.w #$31B2
org $A2969E : ldy.w #$32F2
org $A296AA : ldy.w #$3432
org $A296B6 : ldy.w #$3572

; Donjara: the Reach badge is two sprites wide
org $A1DB17 : jsl ReachBadge

org $A2FE00                     ; free tail of bank $A2
PlayerDigit:                    ; $E193 without the blank right half
    rep #$30
    sta.l $7E3810,x
    inc a
    inc a
    sta.l $7E3850,x
    rts
assert pc() <= $A2FE40

; ---------------------------------------------------------------- new code
org $B08000
VwfChar:                        ; A = $20-$7E, 16-bit A/X, DBR = $A0. Draws one letter and moves the pen.
    phb
    sta $2E                     ; the caller's "a glyph was drawn" flag
    lda !COL
    bmi .open
    ldx #$001E                  ; new line or page: empty column
-   stz !CARRY,x
    dex
    dex
    bpl -
.open:
    lda !COL
    xba
    and #$0007
    sta $24                     ; pen pixel
    asl a
    tax
    lda.l ShiftOffset,x
    sta $2C
    lda $2E
    sec
    sbc #$0020
    asl a
    asl a
    tax
    lda.l !glyph_table+2,x      ; bank, advance
    pha
    xba
    and #$00FF
    clc
    adc $24
    sta $26                     ; pen after the letter
    lda.l !glyph_table,x
    clc
    adc $2C
    tax
    sep #$20
    plb                         ; DBR = font bank; $0000-$1FFF is still WRAM
    pla                         ; (advance)
    rep #$20

    ldy #$0000                  ; first column: letter over the open column, letters win over outlines
-   lda $0000,x
    ora !CARRY,y
    sta $2C
    and #$00FF
    xba
    eor #$FFFF
    and $2C
    sta !DMABUF,y
    inx
    inx
    iny
    iny
    cpy #$0020
    bcc -
-   lda $0000,x                 ; the other two are the letter alone
    sta !DMABUF,y
    inx
    inx
    iny
    iny
    cpy.w #!GLYPHSIZE
    bcc -

    lda $26                     ; keep the column the pen is in now
    and #$0018
    asl a
    asl a
    tax
    ldy #$0000
-   lda !DMABUF,x
    sta !CARRY,y
    inx
    inx
    iny
    iny
    cpy #$0020
    bcc -

    lda !INVERT
    and #$00FF
    beq +
    ldx.w #!GLYPHSIZE-2
-   lda !DMABUF,x
    eor #$FFFF
    sta !DMABUF,x
    dex
    dex
    bpl -
+
    lda !COL                    ; first tile: the open column's, else the next free one
    bpl +
    dec !TILE
    dec !TILE
+
    lda $26
    lsr a
    lsr a
    lsr a
    inc a
    sta $2C                     ; columns touched
    pei ($26)                   ; the DMA call uses $20-$27

    lda !TILE                   ; VRAM = first + (tile - $0C) * 8 words
    sec
    sbc #$000C
    asl a
    asl a
    asl a
    clc
    adc !VRAM0
    tay
    ldx.w #!DMABUF
    stz $20
    lda $2C
    asl a
    asl a
    asl a
    asl a
    asl a
    jsl $A087F5

    lda !ROW                    ; map offset = (row * 64 + column) * 2
    xba
    lsr a
    lsr a
    sep #$20
    clc
    adc !COL
    rep #$20
    asl a
    tay
    ldx $2C
-   lda !TILE
    ora #$2000
    ora !ATTR
    sta [$9A],y
    pha
    tya
    clc
    adc #$0040
    tay
    pla
    inc a
    sta [$9A],y
    tya
    sec
    sbc #$003E
    tay
    inc !TILE
    inc !TILE
    dex
    bne -

    lda !TILE
    sec
    sbc #$000C
    asl a
    asl a
    asl a
    clc
    adc !VRAM0
    sta !VRAM

    pla                         ; pen: column += px / 8, pixel = px & 7, column open
    pha
    lsr a
    lsr a
    lsr a
    clc
    adc !COL
    and #$00FF
    sta !COL
    pla
    and #$0007
    ora #$0080
    xba
    ora !COL
    sta !COL
    plb
    rtl

ShiftOffset:
    dw 0*!GLYPHSIZE, 1*!GLYPHSIZE, 2*!GLYPHSIZE, 3*!GLYPHSIZE
    dw 4*!GLYPHSIZE, 5*!GLYPHSIZE, 6*!GLYPHSIZE, 7*!GLYPHSIZE

CellBlit:                       ; A = charset code, X = VRAM. Codes from $0200 are 16x16 cells of ours.
    php
    rep #$30
    pha
    cmp #$0200
    bcs +
    jml $A0AFBA
+   phx
    phy
    txy
    sec
    sbc #$0200
    pha
    xba
    lsr a
    and #$007F
    clc
    adc.w #!cell_bank
    sta $20
    pla
    and #$01FF
    asl a
    asl a
    asl a
    asl a
    asl a
    asl a
    ora #$8000
    tax
    lda #$0040
    jsl $A087F5
    ply
    plx
    pla
    plp
    jml $A0B037

Remap:                          ; LZSS source A(low) bank : X address. Edited blocks live in the new banks.
    php
    rep #$30
    phb
    stx $2A
    sta $2C
    ldx #$0000
.next:
    lda.l !remap_table,x        ; address, bank, new address, new bank
    beq .done
    cmp $2A
    bne .skip
    lda.l !remap_table+2,x
    eor $2C
    and #$00FF
    bne .skip
    lda.l !remap_table+4,x
    sta $2A
    lda $2C
    and #$FF00
    ora.l !remap_table+6,x
    sta $2C
    bra .done
.skip:
    txa
    clc
    adc #$0008
    tax
    bra .next
.done:
    lda $2C
    ldx $2A
    jml $A096DF

SignPos:                        ; X = map offset of the sign: just left of the first digit
    ldx #$03DA
    lda $1464
    and #$00FF
    cmp #$000A                  ; 10 = no digit
    beq +
    ldx #$03D8
    lda $1463
    and #$00FF
    cmp #$000A
    beq +
    ldx #$03D6
+   rtl
ReachBadge:                     ; draw the badge object at $8F twice: tile $CE 8 px to the left, tile $C3 8 px to the right
    php
    rep #$30
    phx
    ldx $8F
    lda $0349,x                 ; x position
    pha
    sec
    sbc #$0008
    sta $0349,x
    jsl $A09F9F
    lda $0349,x
    clc
    adc #$0010
    sta $0349,x
    lda $036F,x                 ; tile
    pha
    sec
    sbc #$000B
    sta $036F,x
    jsl $A09F9F
    pla
    sta $036F,x
    pla
    sta $0349,x
    plx
    plp
    rtl
assert pc() <= $B08800
