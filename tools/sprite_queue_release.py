"""Give extracted engine functions the sprite queue's release of script images.

The script heap release hands a freed sprite or screen to the sprite queue,
which releases it once no queued entry refers to it. A probe that compiles
the queue functions takes that release from the real queue source; a probe
without a sprite queue releases at once, since nothing can wait for drawing.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import re

RELEASE_FUNCTIONS = ('spriteq_release_after_draw', 'spriteq_release_pending')

# Without a sprite queue no entry can refer to the object: it is released at
# once, the mask first, as the engines release an unqueued image.
IMMEDIATE_RELEASE = (
    '\nvoid spriteq_release_after_draw(void *object, void *companion)'
    ' { free(companion); free(object); }\n'
    'void spriteq_release_pending(int force) { (void)force; }\n')

# The queue grows its list of pending images with realloc(); where the engine
# routes that through its allocation check, a failed allocation stops the
# program. Weak, so a probe that links the engine's own check uses that one.
ALLOCATION_CHECK = (
    '\n#ifdef SAFEALLOC_H\n'
    '__attribute__((weak)) void *checkAlloc(void *ptr, size_t size, const char *func,'
    ' const char *file, int line)\n'
    '{ (void)func; (void)file; (void)line; if(size > 0 && !ptr) abort(); return ptr; }\n'
    '#endif\n')

_DEFINITION = re.compile(r'(?m)^void[ \t]+(?:%s)\(' % '|'.join(RELEASE_FUNCTIONS))
_QUEUE_BLOCK = re.compile(
    r'(?ms)^/\*\n \* AnyBOR: a script can free a sprite or screen handle\b.*?(?=^void[ \t]+spriteq_clear\()')


def release_stubs(*fragments):
    """The immediate release when the fragments call it without defining it."""
    text = ''.join(fragments)
    if not any(name + '(' in text for name in RELEASE_FUNCTIONS) or _DEFINITION.search(text):
        return ''
    return IMMEDIATE_RELEASE


def insert_release_stubs(text, marker):
    """Insert the immediate release before the one occurrence of marker.

    Place the marker before the first extracted function that calls the
    release, so the probe's allocation macros apply to it as to that function.
    """
    stubs = release_stubs(text)
    if not stubs:
        return text
    if text.count(marker) != 1:
        raise ValueError('One insertion point for the queued image release required')
    return text.replace(marker, stubs + marker, 1)


def queue_release_code(queue_source):
    """The queue's own release functions, which precede spriteq_clear(), with
    the allocation check they need where the engine has one."""
    found = _QUEUE_BLOCK.findall(queue_source.replace('\r\n', '\n'))
    if len(found) > 1:
        raise ValueError('One queued image release block required')
    if not found and 'spriteq_release_pending(' in queue_source:
        raise ValueError('Queued image release block not found')
    return ALLOCATION_CHECK + found[0] if found else ''
