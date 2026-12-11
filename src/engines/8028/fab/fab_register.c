/*
 * fab/fab_register.c - Registration of the script functions.
 * Part of fab.c: #included by it, not compiled on its own.
 */

/* ============================================================ registration */

void fab_register_functions(List *list)
{
    List_InsertAfter(list, (void *)fab_profiler_enable, "fab_profiler_enable");
    List_InsertAfter(list, (void *)fab_profiler_report, "fab_profiler_report");
    List_InsertAfter(list, (void *)fab_nav_load, "fab_nav_load");
    List_InsertAfter(list, (void *)fab_nav_unload, "fab_nav_unload");
    List_InsertAfter(list, (void *)fab_nav_nearest_point, "fab_nav_nearest_point");
    List_InsertAfter(list, (void *)fab_nav_floor_height, "fab_nav_floor_height");
    List_InsertAfter(list, (void *)fab_nav_trace_line, "fab_nav_trace_line");
    List_InsertAfter(list, (void *)fab_nav_set_patch, "fab_nav_set_patch");
    List_InsertAfter(list, (void *)fab_nav_find_path, "fab_nav_find_path");
    List_InsertAfter(list, (void *)fab_camera_override, "fab_camera_override");
    List_InsertAfter(list, (void *)fab_grade_load, "fab_grade_load");
    List_InsertAfter(list, (void *)fab_grade_enable, "fab_grade_enable");
    List_InsertAfter(list, (void *)fab_bloom_set, "fab_bloom_set");
    List_InsertAfter(list, (void *)fab_flare_set, "fab_flare_set");
    List_InsertAfter(list, (void *)fab_pad_rumble, "fab_pad_rumble");
    List_InsertAfter(list, (void *)fab_quit_game, "fab_quit_game");
    List_InsertAfter(list, (void *)fab_grade_set_split_z, "fab_grade_set_split_z");
    List_InsertAfter(list, (void *)fab_cinematic_set, "fab_cinematic_set");
    List_InsertAfter(list, (void *)fab_cinematic_load_palette, "fab_cinematic_load_palette");
    List_InsertAfter(list, (void *)fab_dissolve_set, "fab_dissolve_set");
    List_InsertAfter(list, (void *)fab_grayscale_set, "fab_grayscale_set");
    List_InsertAfter(list, (void *)fab_scroll_load, "fab_scroll_load");
    List_InsertAfter(list, (void *)fab_scroll_set_recycler_active, "fab_scroll_set_recycler_active");
    List_InsertAfter(list, (void *)fab_scroll_set_visible, "fab_scroll_set_visible");
    List_InsertAfter(list, (void *)fab_scroll_update, "fab_scroll_update");
    List_InsertAfter(list, (void *)fab_scroll_set_offset, "fab_scroll_set_offset");
    List_InsertAfter(list, (void *)fab_scroll_set_clip_time, "fab_scroll_set_clip_time");
    List_InsertAfter(list, (void *)fab_scroll_set_alpha, "fab_scroll_set_alpha");
    List_InsertAfter(list, (void *)fab_scroll_set_texture_shift, "fab_scroll_set_texture_shift");
    List_InsertAfter(list, (void *)fab_scroll_set_effect_param, "fab_scroll_set_effect_param");
    List_InsertAfter(list, (void *)fab_grade_load_final, "fab_grade_load_final");
    List_InsertAfter(list, (void *)fab_vignette_set, "fab_vignette_set");
}
