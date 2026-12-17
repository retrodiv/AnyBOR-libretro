/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 Vanni Brutto (zanac)
 * How the machine takes credits, as the scripts of a game read it. */
#ifndef OBOR_CREDIT_MODE_H
#define OBOR_CREDIT_MODE_H

/* The values of the script variable credit_mode. */
enum {
    OBOR_CREDIT_MODE_CONSOLE = 0,    /* Game-Defined (Game Console) System Type */
    OBOR_CREDIT_MODE_FREE_PLAY = 1,  /* Arcade Machine, Coins Per Credit 0 (Free Play) */
    OBOR_CREDIT_MODE_COINS = 2       /* Arcade Machine, credits bought with coins */
};

/* Any System Type other than Game-Defined is an Arcade Machine, the stored
 * "Arcade Machine <mode>" values included. Coins Per Credit 0 is Free Play. The
 * Credits and Allow Inserting Coins options do not change the result. */
static inline int obor_credit_mode_of(int system_type, int coins_per_credit)
{
    if (!system_type)
        return OBOR_CREDIT_MODE_CONSOLE;
    return coins_per_credit == 0 ? OBOR_CREDIT_MODE_FREE_PLAY : OBOR_CREDIT_MODE_COINS;
}

#endif
