/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> */
#ifndef OBOR_PREPARE_PROGRESS_H
#define OBOR_PREPARE_PROGRESS_H
#include <stdint.h>

/* Content helpers also run in standalone tools. A frontend may install a
 * cooperative checkpoint; false requests normal cleanup and cancellation. */
static int (*obor_prepare_progress)(void);

/* Preparation has optional passes whose costs cannot be predicted (ZIP,
 * external programs, repairs, cached results). Allocate explicit phase ranges
 * and measure bytes within each pass, never elapsed time or repaint count.
 * This is a monotonic estimate of total preparation work, not a time estimate.
 * Helpers remain usable without a frontend and add no reads or allocations. */
typedef struct { unsigned first, last; } obor_prepare_range;

/* Stage widths, in thousandths of the enclosing range. Work measured in bytes
 * takes the share its cost occupies; a stage that only finishes bookkeeping
 * (directory scan, sampled fingerprints, markers) takes the remainder. A range
 * reserved for work that no longer happens makes the bar stop early and jump,
 * so every width here must follow the work the stage really performs. */
#define OBOR_PREPARE_SCAN_END 50u      /* archive header, imohash and listing */
#define OBOR_PREPARE_BULK_END 950u     /* last thousandth of byte-proportional work */
#define OBOR_PREPARE_WRITE_END 920u    /* repaired or transformed copy, before the flush */
#define OBOR_PREPARE_READ_END 450u     /* input bytes the transform program reads */
#define OBOR_PREPARE_EXEC_END 500u     /* program running time, which is not measured */
static obor_prepare_range obor_prepare_phase;
static uint64_t obor_prepare_done, obor_prepare_total;
static unsigned obor_prepare_position; /* thousandths; 1000 only on success */

static inline unsigned obor_prepare_value(void)
{
    if (obor_prepare_total) {
        unsigned value = obor_prepare_phase.first + (unsigned)(
            (double)obor_prepare_done / (double)obor_prepare_total *
            (obor_prepare_phase.last - obor_prepare_phase.first));
        if (value > obor_prepare_position) obor_prepare_position = value;
    }
    return obor_prepare_position;
}

static inline void obor_prepare_reset(void)
{
    obor_prepare_phase.first = obor_prepare_phase.last = 0;
    obor_prepare_done = obor_prepare_total = 0;
    obor_prepare_position = 0;
}

static inline void obor_prepare_stage(obor_prepare_range parent,
                                      unsigned first, unsigned last, uint64_t total)
{
    if (!obor_prepare_progress) return;
    obor_prepare_value();
    unsigned span = parent.last - parent.first;
    obor_prepare_phase.first = parent.first + span * first / 1000;
    obor_prepare_phase.last = parent.first + span * last / 1000;
    obor_prepare_done = 0;
    obor_prepare_total = total;
    if (obor_prepare_phase.first > obor_prepare_position)
        obor_prepare_position = obor_prepare_phase.first;
}

/* The whole-load plan. An archive hosts its own extraction, verification and
 * packed-content preparation inside one range; a plain PACK is prepared in the
 * range that ends where engine selection begins. */
static inline void obor_prepare_plan_archive(obor_prepare_range total)
{
    obor_prepare_stage(total, 0, OBOR_PREPARE_BULK_END, 0);
}

static inline void obor_prepare_plan_packed(obor_prepare_range total, unsigned first)
{
    obor_prepare_stage(total, first, OBOR_PREPARE_BULK_END, 0);
}

static inline void obor_prepare_advance(uint64_t bytes)
{
    if (!obor_prepare_progress) return;
    uint64_t remaining = obor_prepare_total - obor_prepare_done;
    obor_prepare_done += bytes < remaining ? bytes : remaining;
}

static inline int obor_prepare_checkpoint(void)
{
    return !obor_prepare_progress || obor_prepare_progress();
}
#endif
