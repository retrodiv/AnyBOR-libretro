#!/usr/bin/env python3
"""Build the local OpenBOR libretro sources without network access.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from state_layout import write_bss_script, audit_runtime_storage
from state_build_identity import stamp as stamp_state_identity
from native_io_bindings import audit_engine, verify_darwin_names, symbol_sets

HERE = Path(__file__).resolve().parent.parent
SRC = HERE / "src"
CORE = "anybor_libretro"
MANAGED_BUILD = "OBOR_BUILD_ROOT" in os.environ
BUILD_ROOT = Path(os.path.abspath(os.path.expanduser(
    os.environ.get("OBOR_BUILD_ROOT", str(HERE / ".build")))))
JOBS = max(1, int(os.environ.get("NUMPROC", os.environ.get("JOBS", min(4, os.cpu_count() or 4)))))
FIXED_ELF_IMAGE_BASE = "0x600000000000"
FIXED_RISCV64_IMAGE_BASE = "0x3000000000"
FIXED_PE_IMAGE_BASE = "0x240f10000"
# Switches a dependency's own build script may inject but current Apple linkers
# refuse: the bundled Xiph releases predate Xcode 15 and still carry the
# PowerPC-era -force_cpusubtype_ALL in their *-*-darwin* default CFLAGS.
DARWIN_LINKER_SWITCHES = ("-force_cpusubtype_ALL",)


def uses_fixed_elf_image(spec):
    """Return whether this target can preserve module pointers verbatim."""
    return spec["plat"] == "linux" and not spec.get("android")


def fixed_elf_image_base(spec):
    """Keep both module and arena inside the Sv39 userspace window.

    Many arm64 kernels run a 39-bit user VA too (512 GiB), where the x86
    base is out of reach and the module would load at a random address."""
    if spec.get("arch") in ("riscv64", "aarch64"):
        return FIXED_RISCV64_IMAGE_BASE
    return FIXED_ELF_IMAGE_BASE


def uses_fixed_pe_image(spec):
    """Return whether this target uses a stable Windows DLL image address."""
    return spec["plat"] == "windows"


def uses_macho(spec):
    """Return whether this target produces a Mach-O image."""
    return spec["plat"] == "darwin"


def native_io_flags(spec):
    """Keep native declarations compatible with the engine interposers."""
    if spec["plat"] == "windows":
        # GNU --wrap sees function relocations, not a dllimport IAT pointer.
        # Keep data imports intact and let the final CRT import stubs handle
        # native function calls after the engine's partial-link wrappers.
        return ["-mnop-fun-dllimport"]
    if uses_macho(spec):
        # Dependencies and engine translation units must choose the same
        # stdio/dirent ABI; the glue's calls remain outside engine namespaces.
        return ["-D_DARWIN_C_SOURCE=1"]
    return []


EXTERNAL_FLAG_POLICY = 1


def external_flag_args(name, spec, *, isolated=False):
    """Interpret inherited arguments; keep native 64-bit Linux stdio names.

    Every supported Linux ABI is 64 bit. The real compiler probe below verifies
    that assumption before a long build. Windows and Darwin keep their macros.
    Isolated objects and dependencies require machine code before partial-link
    wrapping and objcopy; the final override follows all inherited arguments.
    """
    values = shlex.split(os.environ.get(name, ""))
    result, at = [], 0
    while at < len(values):
        value = values[at]
        if spec["plat"] == "linux" and value in ("-D", "-U") and at+1 < len(values):
            if values[at+1].split("=", 1)[0] == "_FILE_OFFSET_BITS":
                at += 2
                continue
        if (spec["plat"] == "linux" and value.startswith(("-D", "-U")) and
                value[2:].split("=", 1)[0] == "_FILE_OFFSET_BITS"):
            at += 1
            continue
        result.append(value)
        at += 1
    if spec["plat"] == "linux": result.append("-U_FILE_OFFSET_BITS")
    if isolated: result.append("-fno-lto")
    return result


def verify_external_file_abi(spec, outdir):
    """Compile actual declarations before dependencies and engine isolation."""
    if spec["plat"] != "linux": return
    outdir = Path(outdir) / "native-file-abi"
    outdir.mkdir(parents=True, exist_ok=True)
    source, obj = outdir / "probe.c", outdir / "probe.o"
    source.write_text("#include <stdio.h>\n#include <sys/types.h>\n#include <sys/stat.h>\n"
        "_Static_assert(sizeof(void*)==8 && sizeof(off_t)>=8, \"AnyBOR requires a native 64-bit file ABI\");\n"
        "int probe(const char *p,struct stat *s){FILE *f=fopen(p,\"rb\");int r=stat(p,s);if(f)fclose(f);return r;}\n")
    flags = ["-O2", "-fPIC", *arch_flags(spec), *native_io_flags(spec),
             *external_flag_args("CFLAGS",spec,isolated=True),
             *external_flag_args("CPPFLAGS",spec,isolated=True)]
    run([spec["cc"], *flags, "-c", source, "-o", obj])
    _, undefined = symbol_sets(obj, spec.get("nm", "nm"))
    if not {"fopen", "stat"} <= undefined or {"fopen64", "open64", "stat64"} & undefined:
        raise RuntimeError("Compiler-selected file ABI bypasses native engine wrappers; check forced headers and external flags")
    (outdir / "receipt.json").write_text(json.dumps(dict(policy=EXTERNAL_FLAG_POLICY,
        compiler=spec["cc"], flags=flags, imports=sorted(undefined)),indent=2)+"\n")


def arch_flags(spec):
    """Per-architecture flags a Darwin build must pass to clang and to ld.

    Darwin has no -march-style target selection: the architecture and the
    deployment floor travel as separate flags and both the compiler and the
    linker driver must see them.  libretro's macOS runners drive cross builds
    through LIBRETRO_APPLE_PLATFORM / LIBRETRO_APPLE_ISYSROOT (see the
    osx-arm64.yml CI template) and export MACOSX_DEPLOYMENT_TARGET, so those
    take precedence over the target defaults recorded here.
    """
    if not uses_macho(spec):
        return []
    apple_target = os.environ.get('LIBRETRO_APPLE_PLATFORM')
    flags = []
    if apple_target:
        flags += ['-target', apple_target]
        sysroot = os.environ.get('LIBRETRO_APPLE_ISYSROOT')
        if sysroot:
            flags += ['-isysroot', sysroot]
    else:
        flags += ['-arch', spec['arch']]
    floor = os.environ.get('MACOSX_DEPLOYMENT_TARGET') or spec.get('min_version', '11.0')
    flags.append('-mmacosx-version-min=' + floor)
    return flags


def darwin_linker_rejects(spec, switch):
    """Return whether this toolchain's linker refuses one switch.

    The answer comes from linking a trivial program, not from a version table,
    so a toolchain that still accepts the switch keeps the dependency's own
    build flags.
    """
    command = shlex.split(spec["cc"]) + arch_flags(spec) + [switch, "-x", "c", "-o", os.devnull, "-"]
    probe = subprocess.run(command, input="int main(void) { return 0; }\n",
                           universal_newlines=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return probe.returncode != 0


def rejected_darwin_switches(spec):
    """Return the switches this toolchain's linker refuses."""
    return tuple(switch for switch in DARWIN_LINKER_SWITCHES if darwin_linker_rejects(spec, switch))


def drop_switches(directory, switches):
    """Delete rejected switches from the throw-away copy of a dependency.

    A build script that sets a switch the linker refuses fails every compile or
    link test that follows it, which reads as a missing dependency.  Only the
    copy under the build root is edited - the bundled release sources stay
    byte-identical - and binary files or files without the switch are left
    alone.  The number of removed occurrences is returned for reporting.
    """
    removed = 0
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        if b"\x00" in data:
            # Build archives are binary and must stay byte-identical.
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        for switch in switches:
            occurrences = text.count(" " + switch)
            if occurrences:
                text = text.replace(" " + switch, "")
                removed += occurrences
                path.write_text(text, encoding="utf-8")
    return removed


def android_ndk_root():
    for var in ("ANDROID_NDK", "ANDROID_NDK_HOME", "ANDROID_NDK_ROOT", "NDK_ROOT"):
        if os.environ.get(var):
            return os.environ[var]
    return ""


NDK_BIN = android_ndk_root() + "/toolchains/llvm/prebuilt/linux-x86_64/bin/"

TARGETS = {
    "linux-x86_64": {
        "cc": "gcc",
        "cxx": "g++",
        "strip": "strip",
        "plat": "linux",
        "ext": ".so",
        "glue_link": ["-shared", "-fPIC"],
        "static_pngz": True,
        "dep_builds": ["zlib", "libpng", "libogg", "libvorbis", "libvpx"],
        "configure_host": None,
    },
    "windows-x86_64": {
        "cc": "x86_64-w64-mingw32-gcc",
        "cxx": "x86_64-w64-mingw32-g++",
        "strip": "x86_64-w64-mingw32-strip",
        "plat": "windows",
        "ext": ".dll",
        "glue_link": ["-shared", "-static", "-Wl,--no-insert-timestamp"],
        "static_pngz": True,
        "dep_builds": ["zlib", "libpng", "libogg", "libvorbis", "libvpx"],
        "configure_host": "x86_64-w64-mingw32",
    },
    "linux-aarch64": {
        "cc": "aarch64-linux-gnu-gcc",
        "cxx": "aarch64-linux-gnu-g++",
        "strip": "aarch64-linux-gnu-strip",
        "plat": "linux",
        "ext": ".so",
        "glue_link": ["-shared", "-fPIC"],
        "static_pngz": True,
        "dep_builds": ["zlib", "libpng", "libogg", "libvorbis", "libvpx"],
        "configure_host": "aarch64-linux-gnu",
    },
    "linux-riscv64": {
        "cc": "riscv64-linux-gnu-gcc",
        "cxx": "riscv64-linux-gnu-g++",
        "strip": "riscv64-linux-gnu-strip",
        "plat": "linux",
        "arch": "riscv64",
        "ext": ".so",
        "glue_link": ["-shared", "-fPIC"],
        "static_pngz": True,
        "dep_builds": ["zlib", "libpng", "libogg", "libvorbis", "libvpx"],
        "configure_host": "riscv64-linux-gnu",
    },
    "android-arm64": {
        "cc": NDK_BIN + "aarch64-linux-android24-clang",
        "cxx": NDK_BIN + "aarch64-linux-android24-clang++",
        "strip": NDK_BIN + "llvm-strip",
        "plat": "linux",
        "ext": ".so",
        "glue_link": ["-shared", "-fPIC"],
        "static_pngz": True,
        "android": True,
        "dep_builds": ["zlib", "libpng", "libogg", "libvorbis", "libvpx"],
        "configure_host": "aarch64-linux-android",
    },
    # Mach-O targets.  Apple's linker is the only one that implements the
    # relocatable-link step the engine build depends on, so these build on
    # macOS (macos-15-intel / macos-15 runners) or through an equally
    # complete cross toolchain such as OSXCross with a licensed SDK.
    "macos-x86_64": {
        "cc": "clang",
        "cxx": "clang++",
        "strip": "strip",
        "plat": "darwin",
        "ext": ".dylib",
        "arch": "x86_64",
        "min_version": "10.13",
        "glue_link": ["-dynamiclib"],
        "static_pngz": True,
        "dep_builds": ["zlib", "libpng", "libogg", "libvorbis", "libvpx"],
        "configure_host": None,
    },
    "macos-arm64": {
        "cc": "clang",
        "cxx": "clang++",
        "strip": "strip",
        "plat": "darwin",
        "ext": ".dylib",
        "arch": "arm64",
        "min_version": "11.0",
        "glue_link": ["-dynamiclib"],
        "static_pngz": True,
        "dep_builds": ["zlib", "libpng", "libogg", "libvorbis", "libvpx"],
        "configure_host": None,
    },
}


def run(cmd, cwd=None, env=None):
    # Compiler variables may contain a launcher such as "ccache gcc".
    if not Path(str(cmd[0])).exists() and " " in str(cmd[0]):
        cmd = shlex.split(str(cmd[0])) + list(cmd[1:])
    print("+ " + " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], cwd=str(cwd) if cwd is not None else None, env=env, check=True)


def load_pin():
    return json.loads((SRC / "pin.json").read_text(encoding="utf-8"))


def deps_prefix(target):
    return BUILD_ROOT / "deps" / target


def sha256_file(path):
    h = hashlib.sha256()
    with open(str(path), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_pe_metadata(path):
    """Zero volatile timestamp/checksum fields inserted by GNU strip."""
    path = Path(path)
    data = bytearray(path.read_bytes())
    if len(data) < 0x40 or data[:2] != b"MZ":
        sys.exit('not a PE image: {0}'.format(path))
    pe = struct.unpack_from("<I", data, 0x3c)[0]
    if pe + 24 + 68 > len(data) or data[pe:pe + 4] != b"PE\0\0":
        sys.exit('invalid PE header: {0}'.format(path))
    struct.pack_into("<I", data, pe + 8, 0)
    struct.pack_into("<I", data, pe + 24 + 64, 0)
    path.write_bytes(data)


def tool_identity(command):
    parts = shlex.split(command)
    exe = shutil.which(parts[0])
    if not exe:
        sys.exit('required compiler not found: {0}'.format(command))
    r = subprocess.run(parts + ["--version"], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True)
    return [str(Path(exe).resolve()),
            (r.stdout or r.stderr or "unknown").splitlines()[0]]


def deps_fingerprint(target):
    spec, pin = TARGETS[target], load_pin()
    dep_names = set(spec["dep_builds"])
    payload = {
        "schema": 5,
        "external_flag_policy": EXTERNAL_FLAG_POLICY,
        "effective_flags": {name:external_flag_args(name,spec,isolated=True) for name in ("CFLAGS","CXXFLAGS","CPPFLAGS","LDFLAGS")},
        "target": target,
        "install_prefix": str(deps_prefix(target)),
        "cc": tool_identity(spec["cc"]),
        "cxx": tool_identity(spec["cxx"]),
        "builder": sha256_file(Path(__file__)),
        "environment": {k: os.environ.get(k, "") for k in
                        ("CFLAGS", "CXXFLAGS", "CPPFLAGS", "LDFLAGS", "NASM", "SOURCE_DATE_EPOCH")},
        "host": spec.get("configure_host"),
        "build": spec.get("configure_build"),
        "assembler": tool_identity(os.environ.get("NASM", "nasm")) if spec["arch"] == "x86_64" else None,
        "cflags": " ".join(["-O2", "-fPIC", "-fstack-protector-strong"] +
                           arch_flags(spec) + native_io_flags(spec)),
        "darwin_switches": list(rejected_darwin_switches(spec)) if uses_macho(spec) else [],
        "deps": {n: pin["deps"][n] for n in sorted(dep_names)},
        "sources": {str(p.relative_to(SRC)): sha256_file(p)
                    for n in sorted(dep_names) for p in sorted((SRC / "deps" / n).rglob("*"))
                    if p.is_file()},
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def build_dep(target, name, fingerprint):
    spec, pin = TARGETS[target], load_pin()
    prefix = deps_prefix(target)
    marker = prefix / (".built-" + name)
    if marker.exists() and marker.read_text(encoding="utf-8").strip() == fingerprint:
        return
    root = BUILD_ROOT / "dep-src" / (target + "-" + name)
    if root.exists():
        shutil.rmtree(str(root))
    source = SRC / "deps" / name
    if not source.is_dir():
        sys.exit("Missing bundled dependency source: " + str(source))
    root.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(str(source), str(root))
    if uses_macho(spec):
        # A dependency whose own build script injects a switch the local linker
        # refuses fails every link test that follows it: the bundled libvorbis
        # then reports "must have Ogg installed!" for a perfectly good libogg.
        # The switch is only dropped from this disposable copy.
        refused = rejected_darwin_switches(spec)
        dropped = drop_switches(root, refused) if refused else 0
        if dropped:
            print("Dropped {0} unsupported Darwin switch(es) from the {1} build script: {2}".format(
                dropped, name, ", ".join(refused)), flush=True)
    # The bundled release-generated configure/Makefile.in files are the
    # build inputs. A Git checkout gives configure.ac/Makefile.am fresh
    # mtimes, which must not trigger regeneration of the bundled scripts.
    # Normalize only the disposable copy, including all m4 dependencies.
    epoch = int(os.environ.get("SOURCE_DATE_EPOCH", "0"))
    for path in root.rglob("*"):
        if path.is_file():
            os.utime(str(path), (epoch, epoch))
            if (path.name in {"configure", "install-sh", "depcomp", "missing", "compile"}
                    or path.suffix in {".sh", ".pl"}):
                path.chmod(path.stat().st_mode | 0o700)
    src = root
    env = os.environ.copy()
    env["CC"] = spec["cc"]
    env["CXX"] = spec["cxx"]
    env["AR"] = spec["ar"]
    env["RANLIB"] = spec["ranlib"]
    # Darwin builds carry the architecture and deployment floor on every
    # compile and link: the checked-in dependency sources are shared between
    # the two Mach-O targets.
    darwin = " ".join(arch_flags(spec))
    io_flags = " ".join(native_io_flags(spec))
    env["CFLAGS"] = shlex.join(["-O2","-fPIC","-fstack-protector-strong",*arch_flags(spec),*native_io_flags(spec),*external_flag_args("CFLAGS",spec,isolated=True)])
    env["CXXFLAGS"] = shlex.join(["-O2",*arch_flags(spec),*native_io_flags(spec),*external_flag_args("CXXFLAGS",spec,isolated=True)])
    env["CPPFLAGS"] = shlex.join(external_flag_args("CPPFLAGS",spec,isolated=True))
    env["LDFLAGS"] = shlex.join([*arch_flags(spec),*external_flag_args("LDFLAGS",spec,isolated=True)])
    host = (["--host=" + spec["configure_host"]]
            if spec.get("configure_host") else [])
    if spec.get("configure_build"):
        host.append("--build=" + spec["configure_build"])
    if name == "zlib":
        if spec["plat"] == "windows":
            run(["make", "-f", "win32/Makefile.gcc",
                 "CC=" + spec["cc"], "AR=" + spec["ar"], "RC=" + os.environ.get("WINDRES", spec["cc"][:-3] + "windres"),
                 "CFLAGS=" + env["CFLAGS"] + " " + env["CPPFLAGS"],
                 "BINARY_PATH=" + str(prefix / "bin"),
                 "INCLUDE_PATH=" + str(prefix / "include"),
                 "LIBRARY_PATH=" + str(prefix / "lib"), "install"], src, env)
        else:
            run(["sh", "./configure", "--prefix=" + str(prefix), "--static"], src, env)
            run(["make", "-s", "install"], src, env)
    elif name == "libpng":
        run(["sh", "./configure", "--prefix=" + str(prefix), "--disable-shared",
             "--enable-static", "--disable-tests", "--disable-tools", "CPPFLAGS=-I" + str(prefix / "include") + " " + env["CPPFLAGS"],
             "LDFLAGS=-L" + str(prefix / "lib") + " " + env["LDFLAGS"], *host], src, env)
        run(["make", "-s", "-j" + str(JOBS), "install"], src, env)
    elif name == "libogg":
        run(["sh", "./configure", "--prefix=" + str(prefix), "--disable-shared",
             "--enable-static", *host], src, env)
        for directory in ("src", "include"):
            run(["make", "-s", "-C", directory, "-j" + str(JOBS), "install"], src, env)
    elif name == "libvorbis":
        run(["sh", "./configure", "--prefix=" + str(prefix), "--disable-shared",
             "--enable-static", "--disable-dependency-tracking", "--with-ogg=" + str(prefix),
             "CPPFLAGS=-I" + str(prefix / "include") + " " + env["CPPFLAGS"],
             "LDFLAGS=-L" + str(prefix / "lib") + " " + env["LDFLAGS"], *host], src, env)
        for directory in ("lib", "include"):
            run(["make", "-s", "-C", directory, "-j" + str(JOBS), "install"], src, env)
    elif name == "libvpx":
        # Its make rules consume CFLAGS/CXXFLAGS directly, not CPPFLAGS.
        env["CFLAGS"] += " " + env["CPPFLAGS"]
        env["CXXFLAGS"] += " " + env["CPPFLAGS"]
        if spec["plat"] == "windows": vpx_target = "x86_64-win64-gcc"
        elif spec.get("android"): vpx_target = "arm64-android-gcc"
        elif uses_macho(spec):
            # libvpx's unversioned arm64-darwin target means iOS, and its
            # x86_64 counterpart does not exist. Both architectures support
            # darwin20, which selects macOS without overriding the deployment
            # floor already supplied by arch_flags (unlike older targets).
            vpx_target = spec["arch"] + "-darwin20-gcc"
        elif spec["arch"] == "aarch64": vpx_target = "arm64-linux-gcc"
        elif spec["arch"] == "riscv64": vpx_target = "generic-gnu"
        else: vpx_target = "x86_64-linux-gcc"
        cfg = ["sh", "./configure", "--prefix=" + str(prefix),
               "--target=" + vpx_target, "--enable-static", "--disable-shared",
               "--enable-pic", "--enable-vp8-decoder", "--enable-vp9-decoder",
               "--disable-vp8-encoder", "--disable-vp9-encoder",
               "--disable-examples", "--disable-tools", "--disable-docs",
               "--disable-unit-tests", "--disable-libyuv", "--disable-webm-io"]
        if spec["arch"] == "x86_64":
            env["AS"] = os.environ.get("NASM", "nasm")
            if not shutil.which(env["AS"]):
                sys.exit("NASM is required for the x86-64 decoder (set NASM or install nasm).")
        if spec.get("android"):
            ndk = str(Path(spec["strip"]).parent)
            env.update(CXX=spec["cxx"], LD=spec["cxx"],
                       AR=ndk + "/llvm-ar", AS=spec["cc"], STRIP=spec["strip"])
        else:
            env["LD"] = spec["cc"]
            env["STRIP"] = spec["strip"]
        print("+ " + " ".join(cfg), flush=True)
        subprocess.run(cfg, cwd=str(src), env=env, check=True)
        print("+ make install", flush=True)
        subprocess.run(["make", "-s", "-j" + str(JOBS),
                        "install"], cwd=str(src), env=env, check=True)
    marker.write_text(fingerprint + "\n", encoding="utf-8")


def ensure_deps(target):
    prefix = deps_prefix(target)
    fingerprint = deps_fingerprint(target)
    stamp = prefix / ".obor-deps-fingerprint"
    if prefix.exists() and (not stamp.exists() or
                            stamp.read_text(encoding="utf-8").strip() != fingerprint):
        shutil.rmtree(str(prefix))
    prefix.mkdir(parents=True, exist_ok=True)
    stamp.write_text(fingerprint + "\n", encoding="utf-8")
    for name in TARGETS[target]["dep_builds"]:
        build_dep(target, name, fingerprint)


def system_dependencies(spec, archive_version):
    """Find target libraries while preserving the codec allocation wrappers."""
    if spec["plat"] != "linux" or spec.get("android"):
        raise ValueError("--system-deps requires a GNU/Linux target.")
    pkg_config = shlex.split(os.environ.get("PKG_CONFIG", "pkg-config"))
    if not pkg_config:
        raise ValueError("PKG_CONFIG must name the target pkg-config executable.")
    codec_packages = ("vorbisfile", "vorbis", "ogg", "vpx")
    # Keep the RAR5 decoder at least as recent as the standalone build.
    shared_packages = ("libpng", "zlib", "libarchive >= " + archive_version)

    def query(options, packages):
        env = dict(os.environ, PKG_CONFIG_ALLOW_SYSTEM_LIBS="1")
        try:
            return subprocess.check_output(pkg_config + list(options) + list(packages),
                                           env=env, universal_newlines=True, timeout=30)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Cannot query target pkg-config for {0}: {1}".format(
                ", ".join(packages), exc))

    archives = {}
    for package in codec_packages:
        # A shared decoder's private allocations would bypass ld --wrap and
        # escape the snapshot arena. Resolve the target's exact static archive
        # using the same sysroot lookup as its pkg-config libraries.
        filename = "lib" + package + ".a"
        paths = [Path(flag[2:]) / filename
                 for flag in shlex.split(query(("--libs-only-L",), (package,)))
                 if flag.startswith("-L")]
        archive = next((path for path in paths if path.is_file()), None)
        if archive is None:
            raise ValueError("Target pkg-config must supply {0} for the engine's "
                             "allocation wrappers.".format(filename))
        archives[package] = str(archive.resolve())

    cflags = shlex.split(query(("--cflags",), codec_packages + shared_packages))
    # Record the actual compiler-selected headers so a rebuilt system package
    # invalidates engine objects even if its version and flags stay the same.
    includes = ["ogg/ogg.h", "vorbis/codec.h", "vorbis/vorbisfile.h",
                "vpx/vp8dx.h", "vpx/vpx_decoder.h", "png.h", "zlib.h",
                "archive.h", "archive_entry.h"]
    command = (shlex.split(spec["cc"]) + cflags +
               external_flag_args("CFLAGS", spec, isolated=True) +
               external_flag_args("CPPFLAGS", spec, isolated=True) +
               ["-M", "-MT", "headers", "-x", "c", "-"])
    header_list = subprocess.run(command, input="".join("#include <{}>\n".format(h) for h in includes),
                                 stdout=subprocess.PIPE, universal_newlines=True, check=True,
                                 timeout=30).stdout
    headers = shlex.split(header_list.replace("\\\n", ""))[1:]
    return {
        "cflags": cflags,
        "ldflags": shlex.split(query(("--libs",), shared_packages)),
        "archives": archives,
        "archive_sha256": {name: sha256_file(path) for name, path in archives.items()},
        "headers": {path: sha256_file(path) for path in headers},
    }


def glibc_version(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError("glibc ceiling must be MAJOR.MINOR[.PATCH] or none")
    parts = tuple(int(p) for p in value.split("."))
    return parts + (0,) * (3 - len(parts))


def configure_glibc_ceiling(spec, value=None):
    if value is None:
        value = os.environ.get("GLIBC_MAX") or None
    spec.pop("max_glibc", None)
    if value is None or value == "none":
        return
    glibc_version(value)
    if spec["plat"] != "linux" or spec.get("android"):
        raise ValueError("A glibc ceiling applies only to GNU/Linux targets")
    spec["max_glibc"] = value


def enforce_glibc_ceiling(binary, ceiling):
    r = subprocess.run(["readelf", "--version-info", "--wide", str(binary)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                       env=dict(os.environ, LC_ALL="C"), check=True)
    required = set(re.findall(r"\bName:\s+GLIBC_(\S+)", r.stdout))
    unknown = sorted(v for v in required if not re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?", v))
    if unknown:
        sys.exit("Cannot establish a glibc ceiling for ABI requirements: " + ", ".join(unknown))
    newest = max((glibc_version(v) for v in required), default=(0, 0, 0))
    limit = glibc_version(ceiling)
    actual = ".".join(str(p) for p in newest)
    if newest > limit:
        sys.exit('{0}: needs GLIBC_{1}, configured maximum is GLIBC_{2}'.format(binary, actual, ceiling))
    print('GNU/Linux ABI gate: GLIBC_{0} <= GLIBC_{1}'.format(actual, ceiling))


def uniquify_refptr_sections(obj, build, spec):
    objdump = spec["objdump"]
    objcopy = spec["objcopy"]
    r = subprocess.run([objdump, "-h", str(obj)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, check=True)
    args = []
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) > 2 and parts[1].startswith(".rdata$.refptr."):
            sym = parts[1][len(".rdata$.refptr."):]
            args += ["--rename-section",
                     '{0}=.rdata$rp{1}.{2}'.format(parts[1], build, sym)]
    if args:
        run([objcopy] + args + [str(obj)])


def localize_android_engine(objdir, build, spec):
    # LLD's relocatable links retain COMMON symbols even with -d. Localizing
    # COMMON with llvm-objcopy turns those tentative definitions into absolute
    # symbols. Keep them global until the final allocation and give each engine
    # a private namespace; the final export map hides them from the frontend.
    nm = str(Path(spec["objdump"]).parent / "llvm-nm")
    whole = objdir / "whole.o"
    symbols = subprocess.check_output([nm, "--format=posix", str(whole)], universal_newlines=True)
    common = sorted(line.split()[0] for line in symbols.splitlines()
                    if len(line.split()) >= 2 and line.split()[1] == "C")
    abi = (objdir / "keep.txt").read_text(encoding="utf-8").split()
    keep = objdir / "android-keep.txt"
    keep.write_text("\n".join(abi + common) + "\n", encoding="utf-8")
    kept = objdir / "android-kept.o"
    run([spec["objcopy"], "--keep-global-symbols=" + str(keep), str(whole), str(kept)])
    renames = ["--redefine-sym=" + name + "=" + name + "_" + build for name in abi]
    renames += ["--redefine-sym=" + name + "=obor_common_" + build + "_" + name for name in common]
    run([spec["objcopy"], "--remove-section=.drectve"] + renames +
        [str(kept), str(objdir / ("obor_engine_" + build + ".o"))])


def build_engine(target, eng, spec, outdir, check_only=False):
    build = eng["build"]
    tree = SRC / "engines" / build
    if not (tree / "Makefile.libretro").exists():
        sys.exit('missing generated engine source: {0}'.format(tree))
    dep = deps_prefix(target)
    system = spec.get("system_deps")
    if not system and not dep.exists():
        sys.exit('missing prepared dependencies for {0}: {1}'.format(target, dep))
    objdir = BUILD_ROOT / "objs" / target / build
    # Make's timestamps alone cannot detect compiler/flag changes or a source
    # regenerated with an older mtime. Fingerprint the actual local inputs.
    engine_flags = shlex.join([*native_io_flags(spec), *(system["cflags"] if system else []),
                               *external_flag_args("CFLAGS",spec,isolated=True),
                               *external_flag_args("CPPFLAGS",spec,isolated=True), "-fno-stack-protector"])
    if uses_macho(spec):
        # Darwin has no fixed image address: dyld slides and rebases every
        # loaded image, so save states take the rebasing path instead of the
        # fixed-ELF/fixed-PE one. Android uses its own stable-address loader. The architecture
        # and deployment floor must reach the compiler and the partial link.
        engine_flags += " " + " ".join(arch_flags(spec))
    elif uses_fixed_elf_image(spec) or spec.get("android"):
        engine_flags += " -DOBOR_FIXED_ELF_IMAGE=1"
    elif uses_fixed_pe_image(spec):
        engine_flags += " -DOBOR_FIXED_PE_IMAGE=1"
    payload = {"external_flag_policy": EXTERNAL_FLAG_POLICY, "spec": spec,
               "deps": None if system else (dep / ".obor-deps-fingerprint").read_text(encoding="utf-8"),
               "flags": engine_flags,
               "files": {str(p.relative_to(SRC)): sha256_file(p)
                         for root in (tree, SRC / "port/libretro")
                         for p in sorted(root.rglob("*")) if p.is_file()}}
    if uses_macho(spec):
        payload["macho_rewrite"] = sha256_file(HERE / "tools/macho_rewrite.py")
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    stamp = objdir / ".inputs-sha256"
    if check_only:
        if not stamp.exists() or stamp.read_text(encoding="utf-8") != fingerprint or not (outdir / ("obor_engine_" + build + ".o")).is_file():
            sys.exit("Engine inputs changed or objects are missing; run a full make before glue.")
        binding = outdir / ('file-bindings-' + build + '.json')
        if (not binding.is_file() or json.loads(binding.read_text()).get('checker_sha256') !=
                sha256_file(HERE / 'tools/native_io_bindings.py')):
            sys.exit('Engine file binding proof is missing or stale; run a full make before glue.')
        return
    if objdir.exists() and (not stamp.exists() or stamp.read_text(encoding="utf-8") != fingerprint):
        shutil.rmtree(str(objdir))
    objdir.mkdir(parents=True, exist_ok=True)
    mk = [
        "make", "-f", "Makefile.libretro", "-j" + str(JOBS),
        "partial",
        'BUILD_NUM={0}'.format(build),
        'PLATFORM={0}'.format(spec['plat']),
        'CC={0}'.format(spec['cc']),
        'DEPS_PREFIX={0}'.format("" if system else dep),
        'OBJDIR={0}'.format(objdir),
        'PORT_ROOT={0}'.format(SRC / 'port' / 'libretro'),
        'STATIC_PNGZ={0}'.format(1 if spec.get('static_pngz') else 0),
        'EXTRA_EXCLUDE={0}'.format(' '.join(eng.get('exclude', []))),
        "LDR=" + spec["ld"] + (
            " -map " + str(outdir / ("engine-" + build + ".map")) if uses_macho(spec)
            else " -Map=" + str(outdir / ("engine-" + build + ".map"))),
        "OBJCOPY=" + spec["objcopy"],
        "PYTHON=" + sys.executable,
        "DARWIN_ARCH=" + spec.get("arch", ""),
        "DARWIN_MINVER=" + (os.environ.get("MACOSX_DEPLOYMENT_TARGET")
                            or spec.get("min_version", "11.0")),
        "USER_CFLAGS=" + engine_flags,
    ]
    codecs = ['vorbisfile', 'vorbis', 'ogg']
    if (tree / 'source/webmlib/vidplay.c').is_file() or (tree / 'source/webmlib/movie_playback.c').is_file():
        codecs.append('vpx')
    if system:
        archives = [Path(system["archives"][name]) for name in codecs]
        mk.append("DEP_ARCH=" + shlex.join(str(path) for path in archives))
    else:
        archives = [dep / 'lib' / ('lib' + name + '.a') for name in codecs]
        if spec.get('static_pngz'):
            archives += [dep / 'lib/libpng.a', dep / 'lib/libz.a']
    run(mk, cwd=tree)
    obj = objdir / 'obor_engine_{0}.o'.format(build)
    if not obj.exists():
        sys.exit('engine object not produced: {0}'.format(obj))
    if spec.get("android"):
        localize_android_engine(objdir, build, spec)
    if spec["plat"] == "windows":
        uniquify_refptr_sections(obj, build, spec)
    audit_engine(spec, objdir, archives, outdir / ('file-bindings-' + build + '.json'))
    shutil.copy2(str(obj), str(outdir / obj.name))
    stamp.write_text(fingerprint, encoding="utf-8")


def build_archive_reader(target):
    """Build the pinned standalone reader; only the registered RAR5 closure links.

    No host codecs, crypto libraries, executables or command-line tools are used.
    The reader is outside the engine symbol-rewriting/state regions.
    """
    spec = TARGETS[target]
    source = SRC / "deps/libarchive"
    root = BUILD_ROOT / "archive" / target
    flags = ["-Os", "-fPIC", "-fvisibility=hidden", "-ffunction-sections", "-fdata-sections",
             *arch_flags(spec), *native_io_flags(spec),
             *external_flag_args("CFLAGS", spec), *external_flag_args("CPPFLAGS", spec)]
    # archive.h requires this for both producer and consumer of a PE static
    # library; visibility flags do not suppress explicit dllexport directives.
    if spec["plat"] == "windows": flags.append("-DLIBARCHIVE_STATIC")
    if spec.get("android"): flags += ["-I", str(root / "contrib/android/include")]
    payload = dict(schema=1, target=spec, compiler=tool_identity(spec["cc"]), flags=flags,
                   maintainer_mode=False,
                   ldflags=external_flag_args("LDFLAGS", spec),
                   sources={p.relative_to(source).as_posix():sha256_file(p)
                            for p in sorted(source.rglob("*")) if p.is_file()})
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    marker = root / ".fingerprint"
    library = root / ".libs/libarchive.a"
    if marker.is_file() and marker.read_text() == fingerprint and library.is_file():
        return root / "libarchive", library
    if root.exists(): shutil.rmtree(root)
    shutil.copytree(source, root)
    env = os.environ.copy()
    env.update(CC=spec["cc"], CXX=spec["cxx"], AR=spec["ar"], RANLIB=spec["ranlib"],
               CFLAGS=shlex.join(flags), CPPFLAGS="", CXXFLAGS=shlex.join(flags),
               LDFLAGS=shlex.join([*arch_flags(spec), *external_flag_args("LDFLAGS",spec)]))
    # Build the supplied release scripts. Checkout/copy timestamps must not
    # require the upstream maintainer's Autoconf/Automake versions.
    options = ["--disable-maintainer-mode", "--disable-shared", "--enable-static", "--disable-bsdtar", "--disable-bsdcpio",
               "--disable-bsdcat", "--disable-bsdunzip", "--disable-acl", "--disable-xattr",
               "--disable-dependency-tracking"]
    options += ["--without-" + name for name in ("zlib", "bz2lib", "lzma", "lz4", "zstd",
                "xml2", "expat", "bsdxml", "xmllite", "openssl", "mbedtls", "nettle", "md",
                "libb2", "iconv", "cng")]
    if spec.get("configure_host"): options += ["--host="+spec["configure_host"]]
    if spec.get("configure_build"): options += ["--build="+spec["configure_build"]]
    run(["sh", "./configure", *options], root, env)
    run(["make", "-j"+str(JOBS), "libarchive.la"], root, env)
    marker.write_text(fingerprint)
    return root / "libarchive", library


def build_glue(target, spec, outdir):
    pin = load_pin()
    core = pin.get("core_basename", CORE)
    engines = [outdir / 'obor_engine_{0}.o'.format(e['build']) for e in pin["engines"]]
    for obj in engines:
        if not obj.exists():
            sys.exit('missing {0}'.format(obj))

    third = SRC / "third_party"
    # Generate the native-size artwork for this compilation from one master.
    # The checked source copy keeps unchanged builds usable without Pillow;
    # its input hashes must match before that fallback can be selected.
    run([sys.executable, HERE / "tools/embed_loading_background.py",
         "--output", outdir / "anybor_loading_background.h", "--allow-cache"])
    # engines/miniz are built one-section-per-function so the final link's
    # --gc-sections drops everything unreachable from the exported retro_*
    # API. ELF targets only: on PE the partial-link localize step breaks
    # the COMDAT association of per-function .pdata/.xdata (nothing gets
    # collected) and -fdata-sections turns .bss into file-backed .data.
    gc_cflags = (["-ffunction-sections", "-fdata-sections"]
                 if spec["plat"] == "linux" else [])
    gc_ldflags = (["-Wl,--gc-sections"] if spec["plat"] == "linux" else
                  ["-Wl,-dead_strip"] if uses_macho(spec) else [])
    system = spec.get("system_deps")
    if system:
        deps_cflags = system["cflags"]
        deps_ldflags = system["ldflags"]
    else:
        archive_include, archive_library = build_archive_reader(target)
        deps_cflags = ["-DLIBARCHIVE_STATIC", "-I", archive_include]
        deps_ldflags = [archive_library]
    miniz_o = outdir / "miniz.o"
    run([spec["cc"], "-O2", "-fPIC", "-fvisibility=hidden",
         *arch_flags(spec), *native_io_flags(spec),
         *external_flag_args("CFLAGS",spec), *external_flag_args("CPPFLAGS",spec),
         "-fstack-protector-strong", *gc_cflags,
         "-ffile-prefix-map=" + str(HERE) + "=.",
         "-c", third / "miniz.c", "-o", miniz_o])

    compat_objs = []
    for name in ("anybor_transform_vm", "anybor_transform_source", "anybor_prepare_co"):
        obj = outdir / (name + ".o")
        run([spec["cc"], "-O2", "-std=c99", "-fPIC", "-fvisibility=hidden",
             *arch_flags(spec), *native_io_flags(spec),
             *external_flag_args("CFLAGS",spec), *external_flag_args("CPPFLAGS",spec),
             "-fstack-protector-strong", *gc_cflags,
             "-ffile-prefix-map=" + str(HERE) + "=.",
             "-I", SRC / "port/libretro",
             "-c", SRC / "glue" / (name + ".c"), "-o", obj])
        compat_objs.append(obj)
    compat_flags = []
    if spec["plat"] == "linux" and not spec.get("android"):
        compat_o = outdir / "glibc_compat_math.o"
        run([spec["cc"], "-O2", "-fPIC", "-fvisibility=hidden",
             *arch_flags(spec), *native_io_flags(spec),
             *external_flag_args("CFLAGS",spec,isolated=True), *external_flag_args("CPPFLAGS",spec,isolated=True),
             "-fstack-protector-strong", *gc_cflags,
             "-ffile-prefix-map=" + str(HERE) + "=.",
             "-c",
             SRC / "compat" / "glibc_compat_math.c", "-o", compat_o])
        compat_objs.append(compat_o)
        compat_flags += ["-Wl,--wrap=acosf", "-Wl,--wrap=asinf",
                         "-Wl,--wrap=sqrtf"]

    glue_defs = ['-DOBOR_PLATFORM="{0}"'.format(target)] + native_io_flags(spec)

    out = outdir / '{0}{1}'.format(core, spec['ext'])
    bss_script = outdir / "state-bss.ld"
    if not uses_macho(spec):
        write_bss_script(bss_script, engines, pe=spec["plat"] == "windows")
    cmd = [
        spec["cxx"], "-O2", "-std=c++11", "-fvisibility=hidden",
        "-fstack-protector-strong",
        *gc_cflags,
        *glue_defs,
        "-ffile-prefix-map=" + str(HERE) + "=.",
        "-DOBOR_WITH_RAR5=1", *deps_cflags,
        "-I", outdir, "-I", SRC / "glue", "-I", third,
        SRC / "glue" / "libretro.cpp",
        miniz_o,
        *compat_objs,
        *engines, *deps_ldflags,
        "-o", out,
        *gc_ldflags,
        *spec["glue_link"],
        *compat_flags,
    ]
    if uses_macho(spec):
        # Mach-O: no linker script (the per-engine regions come from the
        # partials), no version script; the exported ABI is an explicit list
        # because Mach-O has no wildcard version scripts.  The image stays
        # position independent and dyld is free to slide it, exactly like the
        # ELF targets that reserve their own address.
        # Glue uses C++ lifetime syntax but no C++ library, RTTI or exceptions.
        # Do not introduce a libc++ dependency into the libSystem-only core.
        cmd += arch_flags(spec) + ["-fno-exceptions", "-fno-rtti", "-nostdlib++"]
        cmd += ["-Wl,-exported_symbols_list," + str(SRC / "glue" / "exports.macho"),
                "-Wl,-install_name,@rpath/" + core + ".dylib",
                "-lm"]
    else:
        cmd += ["-Wl,-T," + str(bss_script)]
    if spec["plat"] == "linux":
        cmd += ["-Wl,-z,relro", "-Wl,-z,now", "-Wl,-z,defs",
                '-Wl,--version-script={0}'.format(SRC / 'glue' / 'exports.map'),
                "-ldl", "-lm"]
        if system:
            cmd.append("-Wl,-z,text")
        if spec.get("android"):
            cmd += ["-static-libstdc++", "-Wl,-z,max-page-size=16384",
                    "-Wl,-z,common-page-size=16384"]
        else:
            # Savestates contain engine function and static-data pointers.
            # Loading this ET_DYN image at one reserved address keeps those
            # pointers valid across frontend processes and avoids guessing
            # which 64-bit words in large game buffers happen to look like
            # pointers.  The arena lives separately at 0x2a00000000.
            cmd += ["-Wl,-Ttext-segment=" + fixed_elf_image_base(spec), "-lpthread"]
        if not system and not spec.get("static_pngz"):
            cmd += ["-lpng", "-lz"]
    elif spec["plat"] == "windows":
        # PE savestates carry the same module pointers as ELF states.  Disable
        # loader randomization and request the same otherwise-unused high base;
        # retain relocations so an actual collision fails safely at state load.
        # The archive reader's Windows random provider uses the system RNG
        # independently of its optional archive-crypto backend.
        cmd += ["-lwinmm", "-lpsapi", "-lbcrypt", "-Wl,-Bstatic", "-lpthread",
                "-Wl,--image-base," + FIXED_PE_IMAGE_BASE,
                "-Wl,--disable-dynamicbase"]
    cmd += (["-Wl,-map," + str(outdir / "link.map")] if uses_macho(spec)
            else ["-Wl,-Map=" + str(outdir / "link.map")])
    cmd += external_flag_args("CXXFLAGS",spec)
    cmd += external_flag_args("CPPFLAGS",spec)
    cmd += external_flag_args("LDFLAGS",spec)
    if spec["plat"] == "windows": cmd += ["-DLIBARCHIVE_STATIC"]
    run(cmd)
    audit = audit_runtime_storage(out, outdir / "link.map")
    (outdir / "runtime-state-audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    if spec.get("max_glibc"):
        enforce_glibc_ceiling(out, spec["max_glibc"])
    if spec.get("android"):
        import re
        headers = subprocess.check_output([spec["objdump"], "-p", str(out)], universal_newlines=True)
        alignment = [int(x) for x in re.findall(r"LOAD[^\n]*align 2\*\*([0-9]+)", headers)]
        if not alignment or min(alignment) < 14:
            sys.exit("Android ELF load segments must be aligned to at least 16 KiB.")
    shutil.copy2(str(out), str(out.with_suffix(out.suffix + ".sym")))
    # Apple's strip has no --strip-unneeded; -x drops exactly the local
    # symbols the export list already hides from the frontend.
    run([spec["strip"], "-x" if uses_macho(spec) else "--strip-unneeded", out])
    if spec["plat"] == "windows":
        normalize_pe_metadata(out)
    identity = stamp_state_identity(out)
    stamp_state_identity(out.with_suffix(out.suffix + ".sym"), identity)
    if uses_macho(spec):
        # Changing a loadable section invalidates the linker's ad-hoc signature.
        # Sign after stamping; signatures are not part of saved pointer identity.
        run(["codesign", "--force", "--sign", "-", out])
        run(["codesign", "--force", "--sign", "-", out.with_suffix(out.suffix + ".sym")])
    if spec.get("android"):
        package_android_engine(spec, out, third)
    publish_build_output(target, out)


def publish_build_output(target, out):
    """Keep managed target artifacts separate; preserve ordinary make output."""
    out = Path(out)
    folder = (BUILD_ROOT / "dist" / target).resolve()
    if out.resolve().parent != folder:
        raise RuntimeError("Built artifact is outside its target directory: " + str(out))
    identity = sha256_file(out)
    if not MANAGED_BUILD:
        # Standard make/libretro buildbot expects a library in the checkout.
        # Managed multi-target builds consume dist/TARGET instead and must not
        # replace or delete another target's conventional output or symbols.
        conventional = HERE / out.name
        shutil.copy2(out, conventional)
        if sha256_file(conventional) != identity:
            raise RuntimeError("Conventional build output changed during delivery")
        sym = HERE / (out.name + ".sym")
        if sym.exists():
            sym.unlink()
    if sha256_file(out) != identity:
        raise RuntimeError("Target build output changed during delivery")
    return out


def android_engine_span(path):
    """Validate our embedded ELF and return its 16 KiB rounded mapping size."""
    path = Path(path)
    length = path.stat().st_size
    with path.open('rb') as f:
        header = f.read(64)
        if len(header) != 64 or header[:7] != b'\x7fELF\x02\x01\x01':
            raise ValueError('Android engine must be little-endian ELF64')
        kind, machine = struct.unpack_from('<HH', header, 16)
        phoff, = struct.unpack_from('<Q', header, 32)
        phsize, count = struct.unpack_from('<HH', header, 54)
        if kind != 3 or machine != 183 or phsize != 56 or not 0 < count <= 128 or phoff + count * phsize > length:
            raise ValueError('Invalid Android engine program headers')
        f.seek(phoff)
        segments = [struct.unpack('<II6Q', f.read(phsize)) for _ in range(count)]
    loads = [s for s in segments if s[0] == 1]
    if not loads or min(s[3] for s in loads) != 0:
        raise ValueError('Android engine must start at relative address zero')
    for _, flags, offset, vaddr, _, filesz, memsz, align in loads:
        if filesz > memsz or offset + filesz > length or align < 16384 or (offset - vaddr) % 16384:
            raise ValueError('Invalid Android engine load segment')
    end = max(s[3] + s[6] for s in loads)
    span = (end + 16383) & ~16383
    if not 0 < span <= 64 << 20:
        raise ValueError('Android engine exceeds its stable image reservation')
    return span


def package_android_engine(spec, out, third):
    """One installable .so: libretro loader + aligned original engine ELF."""
    span = android_engine_span(out)
    payload = out.parent / 'anybor-embedded-engine.so'
    shutil.copy2(out, payload)
    # A loadable read-only ELF section survives ordinary strip/objcopy steps.
    # Both mappings use the same file pages; Android's linker maps the inner
    # ELF at the stable address, with its own segment permissions.
    assembly = out.parent / 'android-engine.S'
    quoted_path = str(payload).replace('\\', '\\\\').replace('"', '\\"')
    assembly.write_text('.section .rodata.anybor_engine,"a",%progbits\n'
        '.balign 16384\n.global obor_android_engine_begin, obor_android_engine_end\n'
        '.hidden obor_android_engine_begin, obor_android_engine_end\n'
        'obor_android_engine_begin:\n.incbin "' + quoted_path + '"\n'
        'obor_android_engine_end:\n.section .note.GNU-stack,"",%progbits\n')
    loader = out.parent / 'android-loader.so'
    run([spec['cxx'], '-O2', '-std=c++11', '-shared', '-fPIC',
         '-fvisibility=hidden', '-fstack-protector-strong',
         '-fno-exceptions', '-fno-rtti', '-fno-threadsafe-statics', '-nostdlib++',
         '-DOBOR_ANDROID_ENGINE_SPAN=' + str(span),
         '-ffile-prefix-map=' + str(HERE) + '=.', '-I', third,
         SRC / 'glue/anybor_android_loader.cpp', assembly, '-ldl',
         '-Wl,-z,relro', '-Wl,-z,now', '-Wl,-z,max-page-size=16384',
         '-Wl,-z,common-page-size=16384',
         '-Wl,--version-script=' + str(SRC / 'glue/exports.map'), '-o', loader])
    run([spec['strip'], '--strip-unneeded', loader])
    shutil.copy2(loader, out)


def checked_triplet(value, option):
    """Accept one configure argument, never extra flags or an empty probe."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]*", value):
        raise ValueError("%s requires a non-empty system triplet: %r" % (option, value))
    return value


def probe_triplet(command, option, env=None):
    try:
        value = subprocess.check_output(command, universal_newlines=True,
                                        env=env, timeout=30).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Cannot resolve %s: %s" % (option, exc))
    return checked_triplet(value, option)


def configure_target(requested, build_platform, configure_host=None, configure_build=None,
                     max_glibc=None):
    """Honor the tools supplied by libretro runners, including native ARM64."""
    if configure_host is None:
        configure_host = os.environ.get("CONFIGURE_HOST") or None
    if configure_build is None:
        configure_build = os.environ.get("CONFIGURE_BUILD") or None
    inferred_native = False
    if requested == "auto":
        if build_platform in ("win", "win64", "windows"):
            requested = "windows-x86_64"
        elif build_platform in ("android", "android-arm64"):
            requested = "android-arm64"
        elif build_platform in ("aarch64", "linux-aarch64"):
            requested = "linux-aarch64"
        elif build_platform.startswith("riscv64") or build_platform == "linux-riscv64":
            requested = "linux-riscv64"
        else:
            inferred_native = True
            command = shlex.split(os.environ.get("CC", "gcc"))
            machine = probe_triplet(command + ["-dumpmachine"], "target")
            if "apple" in machine or "darwin" in machine:
                # Native macOS: which of the two Mach-O targets this is comes
                # from the compiler triple, not from the platform argument,
                # because libretro's runner passes platform=osx for both.
                requested = ("macos-arm64" if machine.startswith(("aarch64", "arm64"))
                             else "macos-x86_64")
            else:
                requested = ("linux-riscv64" if machine.startswith("riscv64") else
                             "linux-aarch64" if machine.startswith(("aarch64", "arm64")) else "linux-x86_64")
    spec = dict(TARGETS[requested])
    if spec.get("android") and not android_ndk_root():
        sys.exit("Set ANDROID_NDK or NDK_ROOT to an installed Android NDK.")
    if inferred_native and not uses_macho(spec):
        spec.update(cc="gcc", cxx="g++")
    spec["cc"] = os.environ.get("CC", spec["cc"])
    cxx_default = spec["cc"][:-3] + "g++" if spec["cc"].endswith("gcc") else spec["cxx"]
    spec["cxx"] = os.environ.get("CXX", cxx_default)
    cc = shlex.split(spec["cc"])[-1]
    prefix = cc[:-3] if cc.endswith("gcc") else ""
    ndk = str(Path(spec["cc"]).parent) + "/"
    for key, executable in (("ar", "ar"), ("ranlib", "ranlib"), ("strip", "strip"),
                            ("ld", "ld"), ("objcopy", "objcopy"), ("objdump", "objdump")):
        default = prefix + executable
        if spec.get("android"):
            default = ndk + ("ld.lld" if key == "ld" else "llvm-" + executable)
        spec[key] = os.environ.get(key.upper(), default)
    candidate_nm = spec['objcopy'].replace('objcopy', 'nm')
    spec['nm'] = (os.environ.get('NM') or shutil.which(candidate_nm) or
                  shutil.which(Path(candidate_nm).name) or candidate_nm)
    spec["arch"] = spec.get("arch") or (
        "aarch64" if "aarch64" in requested or spec.get("android") else "x86_64")
    if spec.get("android"):
        spec["ext"] = "_android.so"
    if configure_host is not None and configure_host != "auto":
        spec["configure_host"] = checked_triplet(configure_host, "configure-host")
    elif configure_host == "auto" or spec.get("configure_host"):
        spec["configure_host"] = probe_triplet(
            shlex.split(spec["cc"]) + ["-dumpmachine"], "configure-host")
    if configure_build is not None and configure_build != "auto":
        spec["configure_build"] = checked_triplet(configure_build, "configure-build")
    elif configure_build == "auto" or configure_host is not None:
        # config.guess must describe the build machine, even when CC is cross.
        # Its explicit CC_FOR_BUILD / HOST_CC overrides remain available.
        env = os.environ.copy()
        env.pop("CC", None)
        spec["configure_build"] = probe_triplet(
            ["sh", str(SRC / "deps/libpng/config.guess")], "configure-build", env)
    configure_glibc_ceiling(spec, max_glibc)
    TARGETS[requested] = spec
    return requested, spec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", choices=["auto"] + list(TARGETS), default="auto")
    ap.add_argument("--platform", default=os.environ.get("platform", "unix"))
    ap.add_argument("--configure-host", metavar="TRIPLET|auto",
                    help="dependency Autoconf host (default: CONFIGURE_HOST or target policy)")
    ap.add_argument("--configure-build", metavar="TRIPLET|auto",
                    help="dependency Autoconf build (default: CONFIGURE_BUILD; guessed with explicit host)")
    ap.add_argument("--glibc-max", metavar="VERSION|none",
                    help="maximum GNU/Linux glibc requirement (default: GLIBC_MAX, otherwise unchecked)")
    ap.add_argument("--system-deps", action="store_true",
                    help="use target pkg-config libraries on GNU/Linux")
    ap.add_argument("--glue-only", action="store_true")
    args = ap.parse_args()
    pin = load_pin()
    os.environ.setdefault("SOURCE_DATE_EPOCH", str(pin["source_date_epoch"]))
    try:
        args.target, spec = configure_target(args.target, args.platform,
                                             args.configure_host, args.configure_build, args.glibc_max)
        if args.system_deps:
            spec["system_deps"] = system_dependencies(spec, pin["deps"]["libarchive"]["version"])
            spec["static_pngz"] = False
            spec["dep_builds"] = ["libogg", "libvorbis", "libvpx"]
    except (ValueError, subprocess.SubprocessError) as exc:
        ap.error(str(exc))
    outdir = BUILD_ROOT / "dist" / args.target
    outdir.mkdir(parents=True, exist_ok=True)
    if uses_macho(spec):
        verify_darwin_names(spec['cc'], arch_flags(spec) + native_io_flags(spec) +
                            external_flag_args('CFLAGS',spec,isolated=True) +
                            external_flag_args('CPPFLAGS',spec,isolated=True),
                            SRC / 'port/libretro', outdir / 'native-io-sdk')
    verify_external_file_abi(spec, outdir)
    import release
    source_snapshot = release.source_files(strict=False)
    if not args.system_deps:
        ensure_deps(args.target)
    for eng in pin["engines"]:
        build_engine(args.target, eng, spec, outdir, check_only=args.glue_only)
    build_glue(args.target, spec, outdir)
    release.record_build(args.target, spec, outdir, source_snapshot)


if __name__ == "__main__":
    main()
