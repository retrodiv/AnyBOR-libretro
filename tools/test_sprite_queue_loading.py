"""Check profile-specific enqueue results and safe drawing of queued items.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
from contract_fixtures import load_contract_fixture, contract_profiles, contract_group
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest

from historical_sprite_queue_loading import render_sprite_queue_loading
from native_sanitizers import sanitizer_environment
from test_color_blends import compile_checked
from test_historical_player import function
from core_service_stubs import stub_core_services

SOURCE=Path(os.environ.get('OBOR_TEST_SOURCE',Path(__file__).resolve().parents[1]))
FIXTURE=Path(__file__).parent/'fixtures/sprite-queue-loading-contracts.json'


def program(engine,context):
    source = SOURCE / 'src/engines' / engine / 'source/gamelib/spriteq.c'
    capacity_query = re.search(r'(?m)^int[ \t]+spriteq_get_sprite_max\(', source.read_text(encoding='latin1'))
    code=render_sprite_queue_loading(queue_source=str(source),
        revision=int(engine),node_cache=context['node_cache'],
        profile_sprite=context.get('profile_sprite',False),
        load_on_miss=context.get('load_on_miss'), capacity_query=bool(capacity_query))
    marker='int main(void){'
    if code.count(marker)!=1:raise ValueError('One native queue-loading entry point required')
    return code.replace(marker,'''int main(int argc,char **argv){
 assert(argc==2);char *end=NULL;unsigned long revision=strtoul(argv[1],&end,10);
 assert(end && !*end && revision>0 && revision<=UINT32_MAX);obor_profile_build=(uint32_t)revision;
''')


class SpriteQueueLoadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture=load_contract_fixture(FIXTURE);cls.pin=json.loads((SOURCE/'src/pin.json').read_text())
        compiler=shlex.split(os.environ.get('HOST_CC','cc'))
        version=subprocess.check_output(compiler+['--version'],text=True,timeout=10)
        warnings=['-Wno-error=pragma-pack']if'clang'in version.lower()else[]
        links=['-Wl,-dead_strip']if sys.platform=='darwin'else['-no-pie','-Wl,--gc-sections']
        host=[]if sys.platform=='darwin'else['-DLINUX=1']
        temporary=tempfile.TemporaryDirectory(prefix='anybor-queue-loading-');cls.addClassCleanup(temporary.cleanup)
        work=Path(temporary.name);cls.executables={}
        for group,context in cls.fixture['engines'].items():
            engine=context.get('engine',group)
            root=SOURCE/'src/engines'/engine
            includes=[root/'source/gamelib',root/'source',root,SOURCE/'src/glue',SOURCE/'src/port/libretro']
            flags=['-I'+str(path)for path in includes]+['-std=gnu11','-Wall','-Wextra','-Werror',
                '-Wno-error=deprecated-declarations','-Wno-error=misleading-indentation','-Wno-error=sign-compare',
                '-Wno-bitfield-constant-conversion','-Wno-unused-variable','-Wno-unused-function','-Wno-unused-parameter',*warnings,
                '-O0','-g','-DLIBRETRO=1','-DOBOR_ENGINE_BUILD='+engine,*host,'-fsigned-char','-fcommon',
                '-ffunction-sections','-fdata-sections','-fsanitize=address,undefined,pointer-overflow','-fno-sanitize-recover=all']
            source=work/(group+'.c');source.write_text(stub_core_services(program(engine,context)));binary=source.with_suffix('')
            compile_checked(compiler+flags+[str(source),*links,'-o',str(binary)])
            cls.executables[group]=binary

    def check_context(self,engine,revision):
        group=contract_group(self.fixture,engine,revision)
        context=self.fixture['engines'][group]
        node=int(context.get('load_on_miss',context['node_cache']))
        # The originals do not all behave the same here: the later builds queue an unavailable
        # image and pay the capacity cost for it, while earlier ones refuse it outright. The
        # expectation therefore belongs to the fixture, sourced per engine group from that
        # build's own source, and is never assumed.
        if 'unavailable_queued' not in context:
            self.fail(f'engine group {group!r} declares no unavailable_queued expectation; '
                      'source it from that build before this suite can judge it')
        expected_unavailable=int(context['unavailable_queued'])
        observed=json.loads(subprocess.check_output([str(self.executables[group]),str(revision)],
            text=True,timeout=15,env=sanitizer_environment()))
        self.assertEqual(observed,dict(status='PASS',unavailable_queued=expected_unavailable,
            missing_requests=node,cold_ready=node,cold_requests=node,full_missing_requests=node))

    def test_every_registered_profile_has_an_explicit_queue_layout(self):
        contexts={(row['engine'],row['revision'])for row in self.fixture['contexts']}
        for profile in contract_profiles(self.fixture, self.pin['profiles']):
            self.assertIn(profile['engine'],self.fixture['engines'])
            revision=int(profile.get('revision',profile['build']))
            contract_group(self.fixture,profile['engine'],revision)
            if profile['engine']in self.fixture.get('source_profile_engines',[]):
                self.assertIn((profile['engine'],revision),contexts)
        for row in self.fixture['contexts']:
            self.assertIn(row['engine'],self.fixture['engines'])
            self.assertRegex(row['source_commit'],r'^[0-9a-f]{40}$')

    def test_each_registered_profile_handles_available_and_unavailable_images(self):
        for profile in contract_profiles(self.fixture, self.pin['profiles']):
            with self.subTest(profile=profile['build']):
                self.check_context(profile['engine'],int(profile.get('revision',profile['build'])))

    def test_each_declared_context_handles_available_and_unavailable_images(self):
        for row in self.fixture['contexts']:
            with self.subTest(engine=row['engine'],revision=row['revision']):
                self.check_context(row['engine'],row['revision'])

    def test_only_queued_sprites_require_an_image(self):
        for engine in self.pin['engines']:
            build = engine['build']
            with self.subTest(engine=build):
                path = SOURCE / 'src/engines' / build / 'source/gamelib/spriteq.c'
                draw = function(path.read_text(encoding='latin1'), 'spriteq_draw')
                null_check = r'if\(order\[i\]->frame == NULL\)'
                self.assertEqual(len(re.findall(null_check, draw)), 1)
                # Primitive records deliberately have a null frame. Reject a
                # missing sprite before touching it, not around the switch.
                self.assertRegex(draw, r'case SQT_SPRITE:[^\n]*\n\s*' + null_check
                                 + r'\s*\{\s*continue;\s*\}')


if __name__=='__main__':unittest.main()
