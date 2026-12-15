/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> */
#ifndef ANYBOR_MASTER_REVISION_H
#define ANYBOR_MASTER_REVISION_H

#include <stdint.h>
#include "anybor_abi.h"

extern uint32_t obor_profile_build;
extern uint32_t obor_profile_features;

/* Selects the behavior of a master revision before `revision`. The controller
 * branch descends from master 8020 and carries none of the later master
 * changes. An unset profile runs the physical engine as built. */
static inline int obor_master_revision_below(uint32_t revision)
{
    return (obor_profile_features & OBOR_PROFILE_NCC_8023) != 0 ||
           (obor_profile_build != 0 && obor_profile_build < revision);
}

/* The controller-branch profile runs the code added by its profile patches. */
static inline int obor_profile_is_ncc(void)
{
    return (obor_profile_features & OBOR_PROFILE_NCC_8023) != 0;
}

/* The 8028-fab profile runs the file-cache change added for it: a blocked
 * reader is served first. */
static inline int obor_profile_is_fab(void)
{
    return (obor_profile_features & OBOR_PROFILE_FAB_8028) != 0;
}

/* The file-cache change also runs in master 8028 (v4.0 8028-dev): without it a
 * read blocked on the cache can wait for ever while streams play, which hangs
 * the game. The earlier profiles of the engine keep the original behavior. */
static inline int obor_filecache_serves_blocked_reader(void)
{
    return obor_profile_is_fab() || !obor_master_revision_below(8028);
}

#endif
