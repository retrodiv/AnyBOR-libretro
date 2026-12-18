/* AnyBOR modification record: 2026-10-21.
 * Port maintained by retrodiv <retrodiv@proton.me>.
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> (original contributions).
 * These contributions are licensed under BSD-3-Clause; see LICENSE at the root.
 * Upstream code retains its original license and notices.
 * Enable libretro platform and PNG helper declarations, the POSIX directory
 * and mkdir forms macOS also uses, and the standard allocation declarations
 * instead of the glibc-only <malloc.h>. Derive output names from the content
 * basename with explicit destination capacities, and reject overflowing
 * output path joins. Bound adjacent string-table reads while preserving the
 * original search order and duplicate preference.
 * Existing changes recorded here; this is not their implementation date.
 * See MODIFICATIONS.md and docs/modifications/3400.md
 * at the source repository root. Original notices follow below.
 */

/*
 * OpenBOR - http://www.LavaLit.com
 * -----------------------------------------------------------------------
 * All rights reserved, see LICENSE in OpenBOR root for details.
 *
 * Copyright (c) 2004 - 2011 OpenBOR Team
 */

#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <stdarg.h>
#include <stdlib.h>
#ifndef DARWIN
#include <malloc.h>
#endif
#include <locale.h>
#include <math.h>

#include "stringptr.h"
#include "utils.h"
#include "stristr.h"
#include "openbor.h"
#include "packfile.h"

extern uint32_t obor_profile_build;

#if PSP || WIN || LINUX || GP2X || DINGOO || SYMBIAN || defined(DARWIN)
#include <dirent.h>
#endif

#if GP2X || LINUX || DINGOO || defined(DARWIN)
#include <sys/stat.h>
#endif

#ifdef DOS
#include <direct.h>
#include "dosport.h"
#include "savepng.h"
#endif

#ifdef SDL
#include <unistd.h>
#include "sdlport.h"
#include "savepng.h"
#endif

#ifdef LIBRETRO
#include "libretroport.h"
#include "savepng.h"
#endif

#ifdef DC
#include "dcport.h"
#endif

#ifdef XBOX
#include "xboxport.h"
#include "savepng.h"
#endif

#ifdef PSP
#include "image.h"
#endif


#if WII && !SDL
#include "wiiport.h"
#include "savepng.h"
#endif

#if PSP || GP2X || LINUX || DINGOO || WII || SYMBIAN || defined(DARWIN)
#define MKDIR(x) mkdir(x, 0777)
#else
#define MKDIR(x) mkdir(x)
#endif

#ifdef XBOX
#define CHECK_LOGFILE(type)  type ? fileExists("d:\\Logs\\OpenBorLog.txt") : fileExists("d:\\Logs\\ScriptLog.txt")
#define OPEN_LOGFILE(type)   type ? fopen("d:\\Logs\\OpenBorLog.txt", "wt") : fopen("d:\\Logs\\ScriptLog.txt", "wt")
#define APPEND_LOGFILE(type) type ? fopen("d:\\Logs\\OpenBorLog.txt", "at") : fopen("d:\\Logs\\ScriptLog.txt", "at")
#define READ_LOGFILE(type)   type ? fopen("d:\\Logs\\OpenBorLog.txt", "rt") : fopen("d:\\Logs\\ScriptLog.txt", "rt")
#define COPY_ROOT_PATH(buf, name) strncpy(buf, "d:\\", 3); strncat(buf, name, strlen(name)); strncat(buf, "\\", 1)
#define COPY_PAKS_PATH(buf, name) strncpy(buf, "d:\\Paks\\", 8); strncat(buf, name, strlen(name))
#elif WII && !SDL
#define CHECK_LOGFILE(type)  type ? fileExists(getFullPath("Logs/OpenBorLog.txt")) : fileExists(getFullPath("Logs/ScriptLog.txt"))
#define OPEN_LOGFILE(type)   type ? fopen(getFullPath("Logs/OpenBorLog.txt"), "wt") : fopen(getFullPath("Logs/ScriptLog.txt"), "wt")
#define APPEND_LOGFILE(type) type ? fopen(getFullPath("Logs/OpenBorLog.txt"), "at") : fopen(getFullPath("Logs/ScriptLog.txt"), "at")
#define READ_LOGFILE(type)   type ? fopen(getFullPath("Logs/OpenBorLog.txt"), "rt") : fopen(getFullPath("Logs/ScriptLog.txt"), "rt")
#define COPY_ROOT_PATH(buf, name) strcpy(buf, rootDir); strncat(buf, name, strlen(name)); strncat(buf, "/", 1);
#define COPY_PAKS_PATH(buf, name) strncpy(buf, paksDir, strlen(paksDir)); strncat(buf, "/", 1); strncat(buf, name, strlen(name));
#elif WII && SDL
#define CHECK_LOGFILE(type)  type ? fileExists("sd:/apps/OpenBOR/Logs/OpenBorLog.txt") : fileExists("sd:/apps/OpenBOR/Logs/ScriptLog.txt")
#define OPEN_LOGFILE(type)   type ? fopen("sd:/apps/OpenBOR/Logs/OpenBorLog.txt", "wt") : fopen("sd:/apps/OpenBOR/Logs/ScriptLog.txt", "wt")
#define APPEND_LOGFILE(type) type ? fopen("sd:/apps/OpenBOR/Logs/OpenBorLog.txt", "at") : fopen("sd:/apps/OpenBOR/Logs/ScriptLog.txt", "at")
#define READ_LOGFILE(type)   type ? fopen("sd:/apps/OpenBOR/Logs/OpenBorLog.txt", "rt") : fopen("sd:/apps/OpenBOR/Logs/ScriptLog.txt", "rt")
#define COPY_ROOT_PATH(buf, name) strncpy(buf, "sd:/apps/OpenBOR/", 17); strncat(buf, name, strlen(name)); strncat(buf, "/", 1);
#define COPY_PAKS_PATH(buf, name) strncpy(buf, "sd:/apps/OpenBOR/Paks/", 22); strncat(buf, name, strlen(name));
#else
#define CHECK_LOGFILE(type)  type ? fileExists("./Logs/OpenBorLog.txt") : fileExists("./Logs/ScriptLog.txt")
#define OPEN_LOGFILE(type)   type ? fopen("./Logs/OpenBorLog.txt", "wt") : fopen("./Logs/ScriptLog.txt", "wt")
#define APPEND_LOGFILE(type) type ? fopen("./Logs/OpenBorLog.txt", "at") : fopen("./Logs/ScriptLog.txt", "at")
#define READ_LOGFILE(type)   type ? fopen("./Logs/OpenBorLog.txt", "rt") : fopen("./Logs/ScriptLog.txt", "rt")
#define COPY_ROOT_PATH(buf, name) strncpy(buf, "./", 2); strncat(buf, name, strlen(name)); strncat(buf, "/", 1);
#define COPY_PAKS_PATH(buf, name) strncpy(buf, "./Paks/", 7); strncat(buf, name, strlen(name));
#endif

void debugBuf(unsigned char* buf, size_t size, int columns) {
	size_t pos = 0;
	int i;
	while(pos<size) {
		for(i=0;i<columns;i++) {
			if(pos >= size) break;
			printf("%02x", buf[pos]);
			pos++;
		}
		printf("\n");
	}
}

//lowercases a buffer inplace
void lc(char* buf, size_t size) {
	ptrdiff_t i;
	for(i=0;i<size;i++)
		buf[i] = tolower((unsigned char)buf[i]);
}

// returns position after next newline in buf
size_t getNewLineStart(char* buf) {
	size_t res = 0;
	while(buf[res] && buf[res]!='\n' && buf[res]!='\r') ++res;
	while(buf[res] && (buf[res]=='\n' || buf[res]=='\r')) ++res;
	return res;
}

FILE* openborLog = NULL;
FILE* scriptLog = NULL;
char debug_msg[2048];
unsigned long debug_time = 0xFFFFFFFF;

void getBasePath(char *newName, char *name, int type)
{
#ifndef DC
	char buf[128] = {""};
	switch(type)
	{
		case 0:
			COPY_ROOT_PATH(buf, name);
			break;
		case 1:
			COPY_PAKS_PATH(buf, name);
			break;
	}
	memcpy(newName, buf, sizeof(buf));
#else
	memcpy(newName, name, 128);
#endif
}



#ifndef DC
int dirExists(char *dname, int create)
{
	char realName[128] = {""};
#ifdef XBOX
	getBasePath(realName, dname, 0);
	return CreateDirectory(realName, NULL);
#else
	DIR	*fd1 = NULL;
	int  fd2 = -1;
	strncpy(realName, dname, 128);
	fd1 = opendir(realName);
	if(fd1 != NULL)
	{
		closedir(fd1);
		return 1;
	}
	if(create)
	{
		fd2 = MKDIR(realName);
		if(fd2 < 0) return 0;
#ifdef DARWIN
		chmod(realName, 0777);
#endif
		return 1;
	}
#endif
	return 0;
}

int fileExists(char *fnam)
{
	FILE *handle = NULL;
	if((handle=fopen(fnam,"rb")) == NULL) return 0;
	fclose(handle);
	return 1;
}

stringptr* readFromLogFile(int which)
{
	long  size;
	int disCcWarns;
	FILE* handle = NULL;
	stringptr* buffer = NULL;
	handle = READ_LOGFILE((which ? OPENBOR_LOG : SCRIPT_LOG));
	if(handle == NULL) return NULL;
	fseek(handle, 0, SEEK_END);
	size = ftell(handle);
	rewind(handle);
	if (size == 0) goto CLOSE_AND_QUIT;
	// allocate memory to contain the whole file:
	//buffer = (char*)malloc(sizeof(char)*(size+1)); // alloc one additional byte for the
	buffer = new_string(size);
	if(buffer == NULL) goto CLOSE_AND_QUIT;
	disCcWarns = fread(buffer->ptr, 1, size, handle);
	CLOSE_AND_QUIT:
	fclose(handle);
	return buffer;
}
#endif

#ifndef DC
/* Own early log lifetime; bounded formatting retains the defined byte prefix. */
static FILE *obor_profile_open_log(int which, int *first)
{
    if((CHECK_LOGFILE(which)) && !*first) return APPEND_LOGFILE(which);
    *first = 0;
    return OPEN_LOGFILE(which);
}
#endif

/* Keep source-owned release allocation feedback without debug heap records.
 * Byte counts remain size_t in every profile. */
void *obor_profile_malloc_named(const char *name, size_t bytes)
{
    void *pointer = malloc(bytes);
    if(!pointer && obor_profile_build < 3056)
        writeToLogFile("name: %s Requested: %zu Bytes, Remaining, %llu Bytes\n",
                       name ? name : "", bytes, (unsigned long long)getFreeRam(BYTES));
    return pointer;
}

void *obor_profile_calloc_named(const char *name, size_t bytes)
{
    void *pointer;
    if(obor_profile_build >= 3056) return calloc(1, bytes);
    pointer = obor_profile_malloc_named(name, bytes);
    if(pointer) memset(pointer, 0, bytes);
    return pointer;
}

void *obor_profile_realloc_named(void *pointer, size_t bytes)
{
    if(obor_profile_build >= 3056) return realloc(pointer, bytes);
    if(!pointer) return obor_profile_malloc_named("tracerealloc", bytes);
    if(!bytes)
    {
        free(pointer);
        return NULL;
    }
    return realloc(pointer, bytes);
}

void writeToLogFile(const char * msg, ...)
{
	extern void obor_log_memory_v(const char *format, va_list arguments);
	extern int obor_log_files_suppressed; /* core option "File Logging": Off */
	{
		va_list obor_log_arguments;
		va_start(obor_log_arguments, msg);
		obor_log_memory_v(msg, obor_log_arguments);
		va_end(obor_log_arguments);
	}
	if(obor_log_files_suppressed) return;
#ifndef DC
    if(obor_profile_build < 3072)
    {
        static int first = 1;
        FILE *handle;
        char buffer[1024] = "";
        va_list args;
        if(!savedata.uselog) return;
        va_start(args, msg);
        if(vsnprintf(buffer, sizeof(buffer), msg, args) < 0) buffer[0] = 0;
        va_end(args);
        handle = obor_profile_open_log(OPENBOR_LOG, &first);
        if(handle == NULL) return;
        (void)fwrite(buffer, 1, strlen(buffer), handle);
        fclose(handle);
        return;
    }
#endif
	va_list arglist;

#ifdef DC
	va_start(arglist, msg);
	vfprintf(stdout, msg, arglist);
	va_end(arglist);
	fflush(stdout);
#else
	if(openborLog == NULL)
	{
		openborLog = OPEN_LOGFILE(OPENBOR_LOG);
		if(openborLog == NULL) return;
	}
	va_start(arglist, msg);
	vfprintf(openborLog, msg, arglist);
	va_end(arglist);
	fflush(openborLog);
#endif
}

void writeToScriptLog(const char *msg)
{
	extern int obor_log_files_suppressed; /* core option "File Logging": Off */
	if(obor_log_files_suppressed) return;
#ifndef DC
    if(obor_profile_build < 3072)
    {
        static int first = 1;
        FILE *handle;
        if(!savedata.uselog) return;
        handle = obor_profile_open_log(SCRIPT_LOG, &first);
        if(handle == NULL) return;
        (void)fwrite(msg, 1, strlen(msg), handle);
        fclose(handle);
        return;
    }
	int disCcWarns;

	if(scriptLog == NULL)
	{
		scriptLog = OPEN_LOGFILE(SCRIPT_LOG);
		if(scriptLog == NULL) return;
	}

	disCcWarns = fwrite(msg, 1, strlen(msg), scriptLog);
	fflush(scriptLog);
#endif
}

void debug_printf(char *format, ...){
	va_list arglist;

	va_start(arglist, format);
	vsprintf(debug_msg, format, arglist);
	va_end(arglist);

	debug_time = 0xFFFFFFFF;
}

void getPakName(char *name, size_t capacity, int type)
{
    if(!obor_pak_name(name, capacity, packfile, type))
    {
        writeToLogFile("Content filename does not fit its output buffer.\n");
        borExit(1);
    }
}

void screenshot(s_screen *vscreen, unsigned char *pal, int ingame){
	extern int obor_screenshot_suppressed; /* core option "Off": write no file */
	if (obor_screenshot_suppressed)
		return;
#ifndef DC
	int	 shotnum = 0;
	char shotname[1024] = {""};
	char modname[128]  = {""};

	getPakName(modname, sizeof(modname), 99);
#ifdef PSP
	if(dirExists("ms0:/PICTURE/", 1) && dirExists("ms0:/PICTURE/Beats Of Rage/", 1)){
#endif
		do{
#if PSP
			sprintf(shotname, "ms0:/PICTURE/Beats Of Rage/%s - ScreenShot - %02u.png", modname,shotnum);
#elif DOS
			sprintf(shotname, "./SShots/s%04u.png", shotnum);
#elif XBOX
			sprintf(shotname, "d:\\ScreenShots\\%s - %04u.png", modname,shotnum);
#elif WII && SDL
			sprintf(shotname, "sd:/apps/OpenBOR/ScreenShots/%s - %04u.png", modname,shotnum);
#elif WII
			sprintf(shotname, "%s/%s - %04u.png", screenShotsDir,modname,shotnum);
#else
			sprintf(shotname, "./ScreenShots/%s - %04u.%s", modname,shotnum, obor_profile_build < 3344 ? "pcx" : "png");
#endif
			++shotnum;
		}while(fileExists(shotname) && shotnum<(obor_profile_build >= 3422 ? 10000 : 100));

#ifdef PSP
		if(shotnum<10000) saveImage(shotname);
#else
		if(shotnum<10000) savepng(shotname, vscreen, pal);
#endif
		if(ingame) debug_printf("Saved %s", shotname);
#ifdef PSP
	}
#endif
#endif
}

#ifdef XBOX
int findmods(void)
{
	int i = 0;
	HANDLE hFind;
	WIN32_FIND_DATAA oFindData;
	hFind = FindFirstFile("d:\\Paks\\*", &oFindData);
	if(hFind == INVALID_HANDLE_VALUE) return 1;
	do
	{
		if(stristr(oFindData.cFileName, ".pak") && stricmp(oFindData.cFileName, "menu.pak") != 0)
		{
			strncpy(paklist[i].filename, oFindData.cFileName, 128-strlen(oFindData.cFileName));
			i++;
		}
	}
	while(FindNextFile(hFind, &oFindData));
	FindClose(hFind);
	return i;
}
#endif

unsigned readlsb32(const unsigned char *src)
{
	return
		((((unsigned)(src[0])) & 0xFF) <<  0) |
		((((unsigned)(src[1])) & 0xFF) <<  8) |
		((((unsigned)(src[2])) & 0xFF) << 16) |
		((((unsigned)(src[3])) & 0xFF) << 24);
}

// Optimized search in an arranged string table, return the index
int searchList(const char* list[], const char* value, int length)
{
	int i;
	int a = 0;
	int b;
	int c;
	int v;
	if(!list || !value || length <= 0) return -1;
	b = length / 2;
	c = length - 1;
	v = value[0];

	// We must convert uppercase values to lowercase,
	// since this is how every command is written in
	// our source.  Refer to an ASCII Chart
	if(v >= 0x41 && v <= 0x5A) v += 0x20;

	// Index value equals middle value,
	// Lets search starting from center.
	if(v == list[b][0])
	{
		if(stricmp(list[b], value) == 0) return b;

		// Search Down the List.
		if(b > 0 && v == list[b - 1][0])
		{
			for(i=b-1 ; i>=0; i--)
			{
				if(stricmp(list[i], value) == 0) return i;
				if(i == 0 || v != list[i - 1][0]) break;
			}
		}

		// Search Up the List.
		if(b + 1 < length && v == list[b + 1][0])
		{
			for(i=b+1; i<length; i++)
			{
				if(stricmp(list[i], value) == 0) return i;
				if(i + 1 == length || v != list[i + 1][0]) break;
			}
		}

		// No match, return failure.
		goto searchListFailed;
	}

	// Define the starting point.
	if(b + 1 < length && v >= list[b + 1][0]) a = b+1;
	else if(b > 0 && v <= list[b - 1][0]) c = b-1;
	else goto searchListFailed;

	// Search Up from starting point.
	for(i=a; i<=c; i++)
	{
		if(v == list[i][0])
		{
			if(stricmp(list[i], value) == 0) return i;
			if(i + 1 == length || v != list[i + 1][0]) break;
		}
	}

searchListFailed:

	// The search failed!
	// On five reasons for failure!
	// 1. Is the list in alphabetical order?
	// 2. Is the first letter lowercase in list?
	// 3. Does the value exist in the list?
	// 4. Is it a typo?
	// 5. Is it a text file error?
	return -1;
}

char *commaprint(u64 n)
{
	static int comma = '\0';
	static char retbuf[30];
	char *p = &retbuf[sizeof(retbuf)-1];
	int i = 0;

	if(comma == '\0')
	{
		struct lconv *lcp = localeconv();
		if(lcp != NULL)
		{
			if(lcp->thousands_sep != NULL &&
			   *lcp->thousands_sep != '\0')
				comma = *lcp->thousands_sep;
			else
				comma = ',';
		}
	}

	*p = '\0';

	do {
		if(i%3 == 0 && i != 0)
			*--p = comma;
		*--p = '0' + n % 10;
		n /= 10;
		i++;
	} while(n != 0);

	return p;
}

//! Increase or Decrease an array à la \e vector
/**
	\param f_caller : name of the calling function for logging purpose
	\param array : the array to consider
	\param new_size : new size needed for the array (in BYTE) :
		-# if new_size <= 0 : Deallocation of the array
		-# new_size < \a curr_size_allocated - \a grow_step => Decrease of the array
		-# new_size >= \a curr_size_allocated => Increase of the array
	\param curr_size_allocated : current allocated size to the array (in BYTE)
	\param grow_step : bloc size of expansion of the array (in BYTE)
*/
void
Array_Check_Size( const char* f_caller, char** array, int new_size, int* curr_size_allocated, int grow_step )
{
	// Deallocation
	if( new_size <= 0 )
	{
		if( *array != NULL )
		{
			free(*array);
			*array = NULL;
		}
		*curr_size_allocated = 0;
	}

	// First allocation
	else if( *array == NULL )
	{
		*curr_size_allocated = grow_step;
		*array = malloc(*curr_size_allocated );
		if( *array == NULL)
			shutdown(1, "Out Of Memory!  Failed in %s\n", f_caller);
		memset( *array, 0, *curr_size_allocated );
		return;
	}

	// No need to decrease or increase the array
	else if( new_size > (*curr_size_allocated - grow_step ) && new_size <= *curr_size_allocated )
		return;

	//-------------------------------------------
	// Must increase or decrease the array size

	int old_size = *curr_size_allocated;

	// Recompute needed size
	*curr_size_allocated = ((int)ceil((float)new_size / (float)grow_step)) * grow_step;

	// Alloc a new array
	void* copy = malloc(*curr_size_allocated );
	if(copy == NULL)
		shutdown(1, "Out Of Memory!  Failed in %s\n", f_caller);

	// Copy the previous content of the array
	memcpy(copy, *array, ( (old_size<new_size) ?old_size :new_size) );

	// Init the new allocations
	if( old_size < *curr_size_allocated )
		memset( copy + old_size, 0, *curr_size_allocated - old_size );

	// Free previous array memory
	free(*array);

	// ReAssign the new allocated array
	*array = copy;
}

