"""Neutral stand-ins for the core services that extracted engine functions call.

The cheats, arcade machine, credit and screenshot options of the core are not
part of the original-build contracts these probes check. With every option at
its default the services leave the game as the original runs it, so each
stand-in below does exactly that. A name is supplied only when the probe uses it
and does not define it itself.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import re

# name -> (kind, declaration prototype or variable definition, function definition)
VARIABLES = ('obor_system_type', 'obor_screenshot_suppressed', 'obor_arcade_reselect', 'obor_allow_credits',
             'obor_lives_option', 'obor_credits_option', 'obor_health_option', 'obor_unlock_all_modes',
             'obor_start_script')
FUNCTIONS = {
    'obor_bonus': ('int obor_bonus(void);', 'int obor_bonus(void) { return @BONUS@; }'),
    'ob_gettrans': ('char *ob_gettrans(char *id);', 'char *ob_gettrans(char *id) { return id; }'),
    'obor_cheat_hidden': ('int obor_cheat_hidden(int cheat);',
                          'int obor_cheat_hidden(int cheat) { (void)cheat; return 0; }'),
    'obor_cheat_hidden_before': ('int obor_cheat_hidden_before(int cheat);',
                                 'int obor_cheat_hidden_before(int cheat) { (void)cheat; return 0; }'),
    'obor_cheat_slot': ('int obor_cheat_slot(int cheat, int first);',
                        'int obor_cheat_slot(int cheat, int first) { return first + cheat; }'),
    'obor_cheat_action': ('int obor_cheat_action(int selector, int first);',
                          'int obor_cheat_action(int selector, int first)'
                          ' { return selector < first ? selector : selector < first + 3 ? selector : first + 3; }'),
    'obor_arcade_free': ('int obor_arcade_free(void);', 'int obor_arcade_free(void) { return 0; }'),
    'obor_arcade_insert': ('const char *obor_arcade_insert(int pool);',
                           'const char *obor_arcade_insert(int pool) { (void)pool; return "INSERT COIN"; }'),
    'capture_scan_pad': ('void capture_scan_pad(void);', 'void capture_scan_pad(void) {}'),
    'obor_textobj_truncated': ('void obor_textobj_truncated(long received, int limit);',
                               'void obor_textobj_truncated(long received, int limit) { (void)received; (void)limit; @COUNT@ }'),
    'ScriptVariant_Init': ('void ScriptVariant_Init();',
                           'void ScriptVariant_Init(ScriptVariant *var) { var->ptrVal = NULL; var->vt = VT_EMPTY; }'),
    'obor_cheat_apply': ('void obor_cheat_apply(void);', 'void obor_cheat_apply(void) {}'),
    'obor_cheat_game_write': ('void obor_cheat_game_write(unsigned int changed);',
                              'void obor_cheat_game_write(unsigned int changed) { (void)changed; }'),
    'obor_lives_limit': ('void obor_lives_limit(void);', 'void obor_lives_limit(void) {}'),
    'obor_credit_insert': ('void obor_credit_insert(void);', 'void obor_credit_insert(void) {}'),
    'obor_arcade_first_credits': ('int obor_arcade_first_credits(int p);',
                                  'int obor_arcade_first_credits(int p) { (void)p; return @CONTINUES@; }'),
    'obor_arcade_waiting_credits': ('int obor_arcade_waiting_credits(int p);',
                                   'int obor_arcade_waiting_credits(int p) { (void)p; return @CONTINUES@; }'),
    'obor_arcade_can_join': ('int obor_arcade_can_join(int p);',
                             'int obor_arcade_can_join(int p) { (void)p; return 1; }'),
    'obor_arcade_set': ('int obor_arcade_set(void);', 'int obor_arcade_set(void) { return -1; }'),
    'obor_report_set': ('#include <stdint.h>\nvoid obor_report_set(int32_t index);',
                        'void obor_report_set(int32_t index) { (void)index; }'),
    'obor_start_reset': ('void obor_start_reset(void);', 'void obor_start_reset(void) {}'),
    'obor_start_end': ('void obor_start_end(void);', 'void obor_start_end(void) {}'),
    'obor_start_note': ('void obor_start_note(int kind, int p, int value);',
                        'void obor_start_note(int kind, int p, int value) { (void)kind; (void)p; (void)value; }'),
    'obor_arcade_select': ('void obor_arcade_select(void);', 'void obor_arcade_select(void) {}'),
    'obor_arcade_finish': ('void obor_arcade_finish(void);', 'void obor_arcade_finish(void) {}'),
    'obor_arcade_keep': ('void obor_arcade_keep(int save);', 'void obor_arcade_keep(int save) { (void)save; }'),
}
MACROS = {
    'obor_model_attack_animation': '#define obor_model_attack_animation(table, number) ((table)[(number) + @ATK@ - 1])',
    'obor_model_attack_type': '#define obor_model_attack_type(number) ((number) + @ATK@ - 1)',
    'OBOR_CREDIT_TEXT': '#define OBOR_CREDIT_TEXT "Credit %i"',
    'OBOR_LIVES_SHOWN': '#define OBOR_LIVES_SHOWN(n) (n)',
    # The settings record as the engine lays it out, without the translation of
    # <game>.cfg: written as it is, and read by the engine's own former path.
    'anybor_cfg_reset': '#define anybor_cfg_reset() ((void)0)',
    'anybor_cfg_redefined': '#define anybor_cfg_redefined(player, action) ((void)(player), (void)(action))',
    'anybor_cfg_forget': '#define anybor_cfg_forget(player) ((void)(player))',
    'anybor_cfg_write': '#define anybor_cfg_write(stream, record, size, build, flags) ((void)fwrite((record), 1, (size), (stream)))',
    'anybor_cfg_read': '#define anybor_cfg_read(stream, record, size, build, flags) ((void)(record), (void)(size), 0)',
    'obor_cfg_save': '#define obor_cfg_save(stream) ((void)fwrite(&savedata, 1, sizeof(savedata), (stream)))',
    'obor_cfg_load': '#define obor_cfg_load(stream) __extension__ ({ size_t obor_read = fread(&savedata, 1, sizeof(savedata), (stream)); (int)obor_read; })',
}


def _defined(code, name):
    """True when a declaration or definition of name starts a line (column 0)."""
    return re.search(r'(?m)^(?!return\b)[A-Za-z_][\w \t\*]*\b' + name + r'\b\s*(\(|=|;|,|\[)', code) is not None


def _has_body(code, name):
    return re.search(r'(?m)^(?!return\b)[A-Za-z_][\w \t\*]*\b' + name + r'\s*\([^;{)]*\)\s*\{', code) is not None


def _is_static(code, name):
    return re.search(r'(?m)^static\b[\w \t\*]*\b' + name + r'\s*\(', code) is not None


def stub_core_services(code):
    used = lambda name: re.search(r'\b' + name + r'\b', code) is not None
    top, bottom = [], []
    for name, text in MACROS.items():
        if used(name) and not _has_body(code, name) and not _defined(code, name) and \
                not re.search(r'#\s*define\s+' + name + r'\b', code):
            if name == 'obor_model_attack_animation' and not re.search(
                    r'(?m)^(?:static\s+)?(?:int|animation_id_t)\b[^\n(;]*\banimpains\b\s*(?:\[|=|;|,)', code):
                # No animation tables are declared: the lookup itself is not under test.
                text = '#define obor_model_attack_animation(table, number) ((number) + @ATK@ - 1)'
            top.append(text.replace('@ATK@', 'OBOR_ATTACK_SPECIAL' if 'OBOR_ATTACK_SPECIAL' in code else 'STA_ATKS'))
    if (used('sprite_map_max_items') or _defined(code, 'sprite_map')) and not _defined(code, 'sprite_map_max_items') and \
            not re.search(r'(?m)^(?!\s*extern\b)[A-Za-z_][^\n(]*[ ,\*]sprite_map_max_items\b\s*(?:=|;|,)', code):
        top.append('int sprite_map_max_items = 0x7fffffff;')
    for name in VARIABLES:
        if used(name) and not _defined(code, name):
            top.append('int ' + name + ';')
    # Loaded platform tables, counted by the loader. A probe builds its platforms
    # by hand, so a count other than zero keeps every extracted scan running.
    if used('platform_animation_count') and not _defined(code, 'platform_animation_count'):
        top.append('static int platform_animation_count = 1;')
    for name, (prototype, definition) in FUNCTIONS.items():
        if not (used(name) or (name == 'ob_gettrans' and used('Tr'))) or _has_body(code, name) or \
                re.search(r'(?m)^\s*#\s*define\s+' + name + r'\b', code):
            continue
        static = _is_static(code, name)
        if not _defined(code, name):
            # An unprototyped declaration stays compatible with the engine header; silence the compilers
            # that warn about it.
            top.append('#ifdef __clang__\n#pragma clang diagnostic push\n#pragma clang diagnostic ignored "-Wstrict-prototypes"\n#endif\n'
                       + prototype + '\n#ifdef __clang__\n#pragma clang diagnostic pop\n#endif' if prototype.count('()') else prototype)
        bottom.append(('static ' if static else '') + definition
                      .replace('@BONUS@', 'bonus' if re.search(r'(?m)^(?:static\s+|extern\s+)?(?:int|unsigned)\b[^\n(]*\bbonus\b\s*[;,=]', code) else '0')
                      .replace('@COUNT@', '++diagnostics;' if re.search(r'(?m)^static\s+unsigned\b[^\n;]*\bdiagnostics\b', code) else '')
                      .replace('@CONTINUES@', 'CONTINUES' if re.search(r'\bCONTINUES\b', code) else '3'))
    if not top and not bottom:
        return code
    return '\n'.join(top) + '\n' + code + '\n' + '\n'.join(bottom) + '\n'


def screen_fast_paths(source, name, types_header=None):
    """The static fast paths that precede a screen routine and that it may call.

    They sit in their own preprocessor blocks between the previous routine and
    the one extracted, so an extracted routine is compiled together with them.
    """
    end = re.search(r'(?m)^void ' + name + r'\(', source)
    first = re.search(r'(?m)^static\b[^\n]*\b' + name + r'_\w+\(', source)
    if not end or not first or first.start() > end.start():
        return ''
    begin = source.rfind('\n#if', 0, first.start()) + 1
    text = source[begin:end.start()]
    dimension = re.search(r'extern\s+unsigned\s+char\s*\*\s*blendtables\[(\w+)\]', types_header or '')
    if dimension and 'blendtables' in source[begin:]:
        # The multiply path of a plain copy probe never runs: it only needs the symbols.
        text = ('unsigned char *blendtables[' + dimension.group(1) + '];\nunsigned blend_multiply32(unsigned a, unsigned b) { (void)a; (void)b; return 0; }\n' + text)
    return text
