"""Exercise replacement ownership in every retained native text setter.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
from contract_fixtures import load_contract_fixture, contract_profiles
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from test_historical_player import function
from native_sanitizers import sanitizer_environment
import test_historical_tolerance as _text_contracts
from core_service_stubs import stub_core_services

ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))


class NativeTextOwnershipTests(_text_contracts.NativeTextReturnTests):
    fixture_name='text-object-ownership-contracts.json'
    scope_marker='native text ownership'


class TextObjectOwnershipTests(unittest.TestCase):
    def test_repeated_replacement_keeps_one_owned_allocation(self):
        pin = json.loads((ROOT / 'src/pin.json').read_text())
        fixture=load_contract_fixture(Path(__file__).with_name('fixtures').joinpath('text-object-ownership-contracts.json'))
        native_engines={row['engine']for row in fixture['models']}
        with tempfile.TemporaryDirectory(prefix='text-object-ownership-') as folder:
            work = Path(folder)
            for engine in pin['engines']:
                build = engine['build']
                # Complete callbacks and matching variants are exercised above.
                if build in native_engines:continue
                with self.subTest(engine=build):
                    source = (ROOT / 'src/engines' / build / 'openborscript.c').read_text()
                    setter = function(source, 'openbor_changetextobjproperty')
                    match = re.search(r'case\s+_(?:c)?top_text\s*:', setter)
                    self.assertIsNotNone(match)
                    end = re.search(r'\n\s*case\s+', setter[match.end():])
                    self.assertIsNotNone(end)
                    # Execute the native text branch, including its conversion
                    # and allocation path, rather than a copied implementation.
                    branch = setter[match.end():match.end() + end.start()]
                    helper = (function(source, 'openbor_textobj_set_text')
                              if 'openbor_textobj_set_text(' in branch else '')
                    if 'obor_textobj_format(' in branch:
                        helper += function(source, 'obor_textobj_store')
                        helper += function(source, 'obor_textobj_format')
                    if 'obor_script_text_limit(' in helper:
                        depends = ROOT / 'src/engines' / build / 'source/scriptlib/depends.h'
                        helper = function(depends.read_text(), 'obor_script_text_limit') + helper
                    profiles = [int(p.get('revision', p['build'])) for p in contract_profiles(fixture, pin['profiles'])
                                if p['engine'] == build]
                    program = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef int HRESULT,LONG;
typedef uint32_t DWORD;
#define S_OK 0
#define E_FAIL (-1)
#define FAILED(x) ((x)<0)
#define MAX_STR_VAR_LEN 255
#define SCRIPT_VARIANT_CONVERSION_BUFFER_LENGTH 255
enum {VT_EMPTY=0,VT_STR=1,VT_INTEGER=2,VT_DECIMAL=3,VT_PTR=4};
typedef struct {int vt; const char *strVal; long lVal; double dblVal; void *ptrVal;} ScriptVariant;
typedef struct {const char *string;size_t length;} ScriptVariantStringView;
typedef struct {char *text;} s_textobj;
static struct {s_textobj textobjs[1];} storage,*level=&storage;
static uint32_t obor_profile_build;
static size_t live_allocations;
static void *observed_owner;
static size_t observed_bytes;
static void *counted_malloc(size_t n) {void *p=malloc(n);assert(p);++live_allocations;observed_owner=p;observed_bytes=n;return p;}
static void counted_free(void *p) {if(p){assert(live_allocations);--live_allocations;if(p==observed_owner){observed_owner=NULL;observed_bytes=0;}free(p);}}
int obor_allocation_query(const void *p,const void **base,size_t *remaining) {
    uintptr_t address=(uintptr_t)p,origin=(uintptr_t)observed_owner;
    if(base)*base=NULL;
    if(remaining)*remaining=0;
    if(!observed_owner||address<origin||address-origin>=observed_bytes)return 0;
    if(base)*base=observed_owner;
    if(remaining)*remaining=observed_bytes-(address-origin);
    return 1;
}
#define malloc counted_malloc
#define free counted_free
#define StrCache_Get(x) (x)
#define StrCache_GetIfPresent(x) (x)
static void ScriptVariant_ToString(const ScriptVariant *v,char *b) {strcpy(b,v->strVal);}
static HRESULT ScriptVariant_GetStringView(const ScriptVariant *v,char *b,size_t n,ScriptVariantStringView *out) {
    (void)b;(void)n;if(v->vt!=VT_STR)return E_FAIL;
    out->string=v->strVal;out->length=strlen(v->strVal);return S_OK;
}
HELPER
static HRESULT replace(ScriptVariant **varlist) {
    int ind=0,legacy_result=obor_profile_build<3821;char buf[MAX_STR_VAR_LEN+1];
    struct {int lVal;} result,*result_ptr=&result,**pretvar=&result_ptr;
    (void)ind;(void)buf;(void)pretvar;(void)legacy_result;
    switch(0) {case 0: BRANCH }
    return S_OK;
changetextobjproperty_error:
    return E_FAIL;
}
int main(void) {
    static const uint32_t profiles[]={PROFILES};
    for(size_t profile=0;profile<sizeof(profiles)/sizeof(*profiles);++profile) {
        obor_profile_build=profiles[profile];
        ScriptVariant value={VT_STR,"first"},*args[]={NULL,NULL,&value};
        for(unsigned i=0;i<1000;++i) {
            value.strVal=(i%2)?"second replacement":"first";
            assert(replace(args)==S_OK);
            assert(live_allocations==1);
            assert(!strcmp(storage.textobjs[0].text,value.strVal));
        }
        free(storage.textobjs[0].text);storage.textobjs[0].text=NULL;
        assert(live_allocations==0);
    }
}
'''.replace('HELPER', helper).replace('BRANCH', branch).replace(
                        'PROFILES', ','.join(map(str, profiles)))
                    src = work / (build + '.c')
                    exe = work / build
                    src.write_text(stub_core_services(program))
                    cc = shlex.split(os.environ.get('HOST_CC', os.environ.get('CC', 'cc')))
                    compile_run = subprocess.run(cc + ['-std=gnu99', '-O1', '-g',
                        '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                        '-DOBOR_ENGINE_BUILD=' + build,
                        str(src), '-o', str(exe)], capture_output=True, text=True, timeout=30)
                    self.assertEqual(compile_run.returncode, 0,
                                     compile_run.stdout + compile_run.stderr)
                    run = subprocess.run([str(exe)], capture_output=True, text=True,
                        timeout=10, env=sanitizer_environment())
                    self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
