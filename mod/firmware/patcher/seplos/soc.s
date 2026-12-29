/* EXT05 / 64 09 snapshot. Full also owns 0A (read) and 0B (write).
 * Preserve the native INFO stride of two bytes. Values on wire are big endian. */
.p2align 2
.Lsoc_service:
    push {r4, r5, r6, r7, lr}
    sub sp, #36
    mov r4, r0
    mov r5, r1
    mov r6, r2
    mov r7, r3
    ldrb r0, [r4, #13]
    cmp r0, #48
    bne .Lsoc_skip
    ldrb r0, [r4, #14]
    cmp r0, #57
    beq .Lsoc_check
.if SOC_FULL
    cmp r0, #65
    beq .Lsoc_check
    cmp r0, #66
    beq .Lsoc_check
.endif
.Lsoc_skip:
    movs r0, #0
    mvns r0, r0
    b .Lsoc_return
.Lsoc_check:
    mov r0, r4
    mov r1, r5
    bl .Lrem_raw
    cmp r0, #1
    bne .Lsoc_bad
    ldrb r0, [r4, #14]
    ldrb r1, [r4, #9]
.if SOC_FULL
    cmp r0, #66
    beq .Lsoc_write
.endif
    cmp r5, #20
    bne .Lsoc_bad
    cmp r1, #69
    bne .Lsoc_bad
    cmp r0, #57
    beq .Lsoc_diag
.if SOC_FULL
    b .Lsoc_settings
.Lsoc_write:
    cmp r5, #26
    bne .Lsoc_bad
    cmp r1, #56
    bne .Lsoc_bad
    cmp r7, #0
    beq .Lsoc_decode
    ldr r0, =GROUP0
    ldrb r0, [r0]
    lsls r0, #31
    bpl .Lsoc_denied
.Lsoc_decode:
    movs r5, #0xd8
    movs r7, #8
    adds r4, #15
.Lsoc_next:
    ldrb r0, [r4]
    bl .Lext_nibble
    lsls r0, r7
    lsls r0, #4
    orrs r5, r0
    ldrb r0, [r4, #1]
    bl .Lext_nibble
    lsls r0, r7
    orrs r5, r0
    adds r4, #2
    adds r7, #8
    cmp r7, #32
    blo .Lsoc_next
    mov r0, r5
    bl .Lsoc_validate
    cmp r0, #0
    beq .Lsoc_bad
    cmp r5, #0xd8
    beq .Lsoc_save
    mov r0, r5
    bl .Lsoc_limits
    subs r0, #1
    cmp r0, #1
    bhi .Lsoc_bad
.Lsoc_save:
    ldr r4, =SOC_RAM
    ldr r7, [r4]
    str r5, [r4]
    bl .Lcut_serializer
    cmp r0, #1
    beq .Lsoc_saved
    str r7, [r4]
    movs r1, #8
    b .Lsoc_error
.Lsoc_saved:
    cmp r5, r7
    beq .Lsoc_settings
    movs r0, #0
    str r0, [r4, #4]
    str r0, [r4, #8]
.Lsoc_settings:
    ldr r4, =SOC_RAM
    ldr r0, [r4]
    bl .Lsoc_validate
    str r0, [sp]
    mov r5, sp
    movs r1, #1
    strb r1, [r5]
    bl .Lsoc_limits
    strb r0, [r5, #4]
    movs r7, #5
    b .Lsoc_send
.Lsoc_denied:
    movs r1, #4
    b .Lsoc_error
.endif
.Lsoc_bad:
    movs r1, #5
.Lsoc_error:
    movs r0, #18
    b .Lsoc_return
.Lsoc_diag:
    mov r5, sp
    bl .Lsoc_snapshot
    movs r7, #32
.Lsoc_send:
    lsls r0, r7, #1
    adds r0, #18
.Lsoc_emit:
    ldrb r1, [r5]
    strb r1, [r6]
    adds r6, #2
    adds r5, #1
    subs r7, #1
    bne .Lsoc_emit
    movs r1, #0
.Lsoc_return:
    add sp, #36
    pop {r4, r5, r6, r7, pc}
.ltorg

.macro soc_half base, src, dest
    ldrh r0, [\base, #\src]
    rev16 r0, r0
    strh r0, [r5, #\dest]
.endm
.Lsoc_snapshot:
    movs r0, #1
    strb r0, [r5]
    ldr r1, =0x200000ac
    ldrb r0, [r1]
    strb r0, [r5, #1]
    ldr r1, =0x200000f5
    ldrb r0, [r1]
    strb r0, [r5, #2]
    ldr r1, =0x20000030
    ldrb r0, [r1, #5]
    strb r0, [r5, #3]
    ldrb r0, [r1]
    strb r0, [r5, #4]
    ldrb r0, [r1, #1]
    strb r0, [r5, #5]
    ldr r1, =0x20000cc8
    soc_half r1,16,6
    soc_half r1,8,8
    soc_half r1,10,10
    soc_half r1,0,12
    soc_half r1,2,14
    adds r1, #64
    soc_half r1,8,16
    ldrh r0, [r1, #22]
    strb r0, [r5, #18]
    ldr r1, =0x20001602
    ldrb r0, [r1]
    strb r0, [r5, #19]
    soc_half r1,2,20
    soc_half r1,6,22
.if SOC_FULL
    ldr r1, =SOC_RAM
    soc_half r1,4,24
    soc_half r1,6,26
    ldr r0, [r1, #8]
.else
    movs r0, #0
    str r0, [r5, #24]
.endif
    str r0, [r5, #28]
    bx lr
.ltorg

.if SOC_FULL
/* Stored little-endian word D8 mode code spread, followed by its inverse.
 * Zeroed cache and any invalid record select the native path. */
.Lsoc_validate:
    uxtb r1, r0
    cmp r1, #0xd8
    bne .Lsoc_invalid
    cmp r0, #0xd8
    beq .Lsoc_valid
    lsrs r1, r0, #8
    uxtb r1, r1
    subs r1, #1
    cmp r1, #1
    bhi .Lsoc_invalid
    lsrs r1, r0, #16
    uxtb r1, r1
    subs r1, #51
    cmp r1, #8
    bhi .Lsoc_invalid
    lsrs r1, r0, #24
    cmp r1, #100
    bhi .Lsoc_invalid
.Lsoc_valid:
    bx lr
.Lsoc_invalid:
    movs r0, #0
    bx lr
.Lsoc_load:
    push {r0, r1, r2, r3, r4, lr}
    movs r4, #0
    cmp r0, r1
    bne .Lsoc_loaded
    subs r0, #1
    cmp r0, #1
    bhi .Lsoc_loaded
    ldr r0, =IAP_BUFFER
    ldr r1, =CUT_NV_SCRATCH
    movs r2, #0
.Lsoc_compare:
    ldr r3, [r0, r2]
    ldr r4, [r1, r2]
    cmp r3, r4
    bne .Lsoc_mismatch
    adds r2, #4
    cmp r2, #184
    blo .Lsoc_compare
    mvns r4, r4
    ldr r0, =IAP_BUFFER+176
    ldr r0, [r0]
    cmp r0, r4
    bne .Lsoc_mismatch
    bl .Lsoc_validate
    mov r4, r0
    b .Lsoc_loaded
.Lsoc_mismatch:
    movs r4, #0
.Lsoc_loaded:
    ldr r0, =SOC_RAM
    str r4, [r0]
    movs r1, #0
    str r1, [r0, #4]
    str r1, [r0, #8]
    pop {r0, r1, r2, r3, r4, pc}
.Lsoc_store:
    push {r0, r1, r2, lr}
    ldr r0, =SOC_RAM
    ldr r0, [r0]
    bl .Lsoc_validate
    ldr r1, =IAP_BUFFER+176
    str r0, [r1]
    mvns r0, r0
    str r0, [r1, #4]
    pop {r0, r1, r2, pc}
.ltorg

/* Return effective mode and target in cV (r2). Require headroom under
 * both raw P14 and the bus ceiling rounded to the closest decivolt. */
.Lsoc_limits:
    push {r4, r5, r6, lr}
    bl .Lsoc_validate
    cmp r0, #0xd8
    bls .Lsoc_off
    lsrs r4, r0, #8
    uxtb r4, r4
    lsrs r2, r0, #16
    uxtb r2, r2
    ldr r1, =300
    adds r2, r1
    ldr r1, =0x20001300
    ldr r5, =0x200013f5
    ldrb r0, [r5, #15]
    subs r0, #70
    cmp r0, #29
    bhi .Lsoc_disabled
    ldrb r5, [r5]
    cmp r5, #7
    blo .Lsoc_disabled
    cmp r5, #16
    bhi .Lsoc_disabled
    movs r6, #10
    muls r6, r2, r6
    ldrh r0, [r1, #8]
    cmp r6, r0
    bhs .Lsoc_disabled
    ldrh r0, [r1, #6]
    cmp r6, r0
    bls .Lsoc_disabled
    ldrh r0, [r1, #4]
    cmp r6, r0
    bls .Lsoc_disabled
    muls r2, r5, r2
    ldrh r0, [r1, #28]
    cmp r2, r0
    bhs .Lsoc_disabled
    adds r0, #5
    uxth r0, r0
    movs r1, #10
    push {r2, r4}
    ldr r3, =0xc9dd
    blx r3
    pop {r2, r4}
    movs r1, #10
    muls r0, r1, r0
    cmp r2, r0
    bhs .Lsoc_disabled
    mov r0, r4
    pop {r4, r5, r6, pc}
.Lsoc_disabled:
    cmp r4, #2
    bne .Lsoc_off
    movs r0, #3
    pop {r4, r5, r6, pc}
.Lsoc_off:
    movs r0, #0
    pop {r4, r5, r6, pc}
.ltorg
/* RAM +0 config, +4 high, +6 low, +8 extra, +9 decision, +10 blocker,
 * +11 mode at evaluation, +12..27 comparison key, +28 previous anchor.
 * Only the path at 8D86 may report eligibility. */
.global hook_soc_voltage
.thumb_func
hook_soc_voltage:
    push {r4, r5, r6, r7, lr}
    sub sp, #4
    ldr r4, =SOC_RAM
    movs r0, #0
    strb r0, [r4, #9]
    ldr r0, [r4]
    bl .Lsoc_limits
    strb r0, [r4, #11]
    cmp r0, #3
    bne .Lsoc_ready
    movs r0, #0
    str r0, [r4, #4]
    str r0, [r4, #28]
    strb r0, [r4, #8]
    movs r0, #1
    strb r0, [r4, #10]
    b .Lsoc_call
.Lsoc_ready:
    cmp r0, #0
    bne .Lsoc_key
    str r0, [r4, #4]
    str r0, [r4, #8]
    str r0, [r4, #28]
    b .Lsoc_call
.Lsoc_key:
    ldr r5, =0x20001300
    ldr r6, =0x200013f5
    ldr r7, =0x2000002d
    ldr r0, [r5, #4]
    ldr r1, [r4, #12]
    str r0, [r4, #12]
    eors r1, r0
    ldrh r0, [r5, #8]
    ldrh r3, [r5, #28]
    lsls r3, #16
    orrs r0, r3
    ldr r3, [r4, #16]
    str r0, [r4, #16]
    eors r3, r0
    orrs r1, r3
    ldrb r0, [r6]
    ldrb r3, [r6, #15]
    lsls r3, #8
    orrs r0, r3
    ldrb r3, [r7]
    lsls r3, #16
    orrs r0, r3
    ldr r3, [r4, #20]
    str r0, [r4, #20]
    eors r3, r0
    orrs r1, r3
    ldr r0, [r5]
    ldr r3, [r4, #24]
    str r0, [r4, #24]
    eors r3, r0
    orrs r1, r3
    beq .Lsoc_inputs
    movs r0, #0
    str r0, [r4, #4]
    str r0, [r4, #28]
.Lsoc_inputs:
    movs r3, #1
    ldr r0, =0x20000005
    ldrb r0, [r0]
    lsls r0, #27
    bmi .Lsoc_reset
    ldrb r0, [r7, #3]
    movs r1, #0xf7
    tst r0, r1
    bne .Lsoc_reset
    ldrb r0, [r7, #4]
    movs r1, #0xaa
    tst r0, r1
    bne .Lsoc_reset
    /* Charge-temperature hysteresis can be masked in the visible byte. */
    ldr r0, =0x200000bb
    ldrb r0, [r0]
    ldrb r1, [r7, #5]
    orrs r0, r1
    lsls r0, #28
    bne .Lsoc_reset
    ldrb r0, [r7, #6]
    ldrb r1, [r7, #7]
    orrs r0, r1
    bne .Lsoc_reset
    ldrb r0, [r7, #8]
    movs r1, #0xf1
    tst r0, r1
    bne .Lsoc_reset
    ldr r0, =0x20001602
    ldrh r0, [r0]
    cmp r0, #30
    blo .Lsoc_reset
    ldr r7, =0x20000cc8
    ldrh r0, [r7, #2]
    ldrh r1, [r5, #4]
    cmp r0, r1
    bls .Lsoc_reset
    ldr r1, =3350
    cmp r0, r1
    blo .Lsoc_reset
    ldrh r1, [r7]
    ldrh r3, [r5, #8]
    cmp r1, r3
    bhs .Lsoc_implausible
    ldrh r3, [r5, #28]
    ldrh r5, [r7, #10]
    cmp r5, r3
    bhs .Lsoc_implausible
    movs r3, #1
    ldr r5, =4300
    cmp r1, r5
    bhi .Lsoc_reset
    cmp r1, r0
    blo .Lsoc_reset
    movs r5, #10
    ldrh r3, [r7, #10]
    muls r5, r3, r5
    ldrb r6, [r6]
    mov r3, r0
    muls r3, r6, r3
    adds r5, #10
    cmp r5, r3
    blo .Lsoc_implausible
    mov r3, r1
    muls r3, r6, r3
    subs r5, #20
    cmp r5, r3
    bhi .Lsoc_implausible
    subs r1, r0
    ldrb r0, [r4, #3]
    cmp r0, #0
    beq .Lsoc_current
    movs r3, #2
    cmp r1, r0
    bhi .Lsoc_reset
.Lsoc_current:
    movs r3, #3
    ldr r6, =0x200000ac
    ldrb r6, [r6]
    lsls r0, r6, #31
    bne .Lsoc_reset
    ldrh r5, [r7, #8]
    sxth r5, r5
    cmp r5, #0
    blt .Lsoc_reset
    movs r3, #4
    ldr r0, =0x20000035
    ldrb r0, [r0]
    lsls r0, #30
    bmi .Lsoc_reset
    ldrb r0, [r4, #8]
    cmp r0, #0
    bne .Lsoc_reset
    b .Lsoc_timers
.Lsoc_implausible:
    movs r3, #1
.Lsoc_reset:
    movs r0, #0
    str r0, [r4, #4]
    str r0, [r4, #28]
    b .Lsoc_reason
.Lsoc_timers:
    ldrh r0, [r7, #10]
    cmp r0, r2
    bhs .Lsoc_high
    movs r0, #0
    strh r0, [r4, #4]
    b .Lsoc_low
.Lsoc_high:
    ldrh r0, [r4, #4]
    ldr r1, =1801
    cmp r0, r1
    bhs .Lsoc_low
    adds r0, #1
    strh r0, [r4, #4]
.Lsoc_low:
    ldr r0, =300
    cmp r6, #128
    blo .Lsoc_hysteresis
    subs r0, #20
.Lsoc_hysteresis:
    cmp r5, r0
    blo .Lsoc_increment
    movs r0, #0
    strh r0, [r4, #6]
    b .Lsoc_check_hold
.Lsoc_increment:
    ldrh r0, [r4, #6]
    cmp r0, #31
    bhs .Lsoc_check_hold
    adds r0, #1
    strh r0, [r4, #6]
.Lsoc_check_hold:
    movs r3, #5
    ldrh r0, [r4, #4]
    ldr r1, =1801
    cmp r0, r1
    bne .Lsoc_reason
    movs r3, #6
    ldrh r0, [r4, #6]
    cmp r0, #31
    bne .Lsoc_reason
    movs r3, #7
.Lsoc_reason:
    strb r3, [r4, #10]
.Lsoc_call:
    ldr r3, =0x8e0d
    blx r3
    add sp, #4
    pop {r4, r5, r6, r7, pc}
.ltorg

/* Replace only LDRH r0,[r7,#40] and MOVS r1,#225.
 * 1800 still reaches the independent >30 correction at 8DA2. */
.global hook_soc_top
.thumb_func
hook_soc_top:
    push {r2, r3, r4, lr}
    ldrh r0, [r7, #40]
    ldr r2, =SOC_RAM
    ldrb r3, [r2, #11]
    cmp r3, #0
    beq .Lsoc_resume
    ldr r4, =1800
    cmp r0, r4
    bls .Lsoc_resume
    ldrb r1, [r2, #10]
    cmp r1, #7
    bne .Lsoc_cap
    ldr r1, =950
    cmp r5, r1
    blo .Lsoc_cap
    adds r1, #40
    cmp r5, r1
    bhs .Lsoc_wait_candidate
    ldrb r1, [r2, #28]
    cmp r1, #0
    bne .Lsoc_cap
    movs r1, #1
    b .Lsoc_admit
.Lsoc_wait_candidate:
    movs r1, #2
.Lsoc_admit:
    strb r1, [r2, #9]
    movs r1, #0
    strb r1, [r2, #10]
    b .Lsoc_resume
.Lsoc_cap:
    cmp r3, #2
    blo .Lsoc_resume
    mov r0, r4
.Lsoc_resume:
    movs r1, #225
    pop {r2, r3, r4, pc}
.ltorg

.global hook_soc_event
.thumb_func
hook_soc_event:
    push {r4, r5, r6, lr}
    ldr r3, =0x9191
    blx r3
    ldr r4, =SOC_RAM
    ldrb r0, [r4, #11]
    cmp r0, #2
    bne .Lsoc_done
    ldr r5, =0x20000035
    ldrb r6, [r5]
    lsls r0, r6, #30
    bmi .Lsoc_native_wait
    ldrb r0, [r4, #9]
    cmp r0, #1
    beq .Lsoc_anchored
    ldrb r1, [r4, #28]
    cmp r1, #0
    beq .Lsoc_consider
    movs r1, #0
    str r1, [r4, #4]
    str r1, [r4, #28]
.Lsoc_consider:
    cmp r0, #2
    beq .Lsoc_allowed
    ldrb r0, [r4, #8]
    cmp r0, #0
    beq .Lsoc_done
.Lsoc_allowed:
    ldr r0, =0x2000002d
    ldrb r0, [r0]
    lsls r0, #30
    bpl .Lsoc_release
    ldr r0, =0x20000d1e
    ldrh r0, [r0]
    ldr r1, =0x20001404
    ldrb r1, [r1]
    cmp r0, r1
    bls .Lsoc_release
    ldr r0, =0x20000cc8
    ldrh r0, [r0]
    ldr r1, =0x20001306
    ldrh r1, [r1]
    cmp r0, r1
    bls .Lsoc_release
    movs r0, #2
    orrs r6, r0
    strb r6, [r5]
    movs r0, #1
    strb r0, [r4, #8]
    b .Lsoc_done
.Lsoc_anchored:
    strb r0, [r4, #28]
    b .Lsoc_done
.Lsoc_native_wait:
    movs r0, #0
    str r0, [r4, #4]
.Lsoc_release:
    movs r0, #0
    strb r0, [r4, #8]
    str r0, [r4, #28]
.Lsoc_done:
    pop {r4, r5, r6, pc}
.ltorg
.endif
