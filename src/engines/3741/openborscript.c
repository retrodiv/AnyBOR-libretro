/* AnyBOR modification record: 2026-10-24.
 * Port maintained by retrodiv <retrodiv@proton.me>.
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> (original contributions).
 * These contributions are licensed under BSD-3-Clause; see LICENSE at the root.
 * Upstream code retains its original license and notices.
 * Keep the dormant constant-lowering diagnostic compatible with the single-
 * value instruction layout. Derive output names from the content basename
 * with explicit destination capacities, and reject overflowing output path
 * joins. Compact compiler-only instruction records after resolving value
 * ownership, preserving branch and export anchors, all mutable values and
 * exactly-once pool cleanup. Preserve source-defined separate or shared
 * system read/write domains and compiler mappers, package/screen query
 * availability, canvas query storage, self and maximum-query availability,
 * and waiting getter fallthrough. Validate coordinate query arguments and
 * animation/frame indices; retain each profile's native coordinate extent
 * and defined empty results outside it. Preserve source-defined argument
 * counts, line capacities and script constants for each historical profile.
 * Retain shared interpreters through the last script reference while
 * preserving independent variables, replacement and native callbacks. Track
 * diagnostic comments independently so interpreter replacement can retain
 * them. Resolve text-property names within the actual table bounds while
 * preserving native numeric selectors. Preserve separate historical player
 * getter/setter numeric domains and compiler mappers, the table before
 * colourmap, and early empty-player success while retaining native setter
 * returns. Preserve profile-defined script selection and clear-entry
 * variable ownership while retaining shared storage guards. Preserve fixed-
 * slot, dynamic-table and helper colourtable getter results with bounded
 * allocation extents and unsigned selector arithmetic. Keep separate or
 * shared logical entity read/write names and numeric domains in compiler and
 * runtime mapping, including historical escape-counter aliases and optional
 * properties. Translate main and AI-flag callback selectors once and
 * preserve getter/setter case availability. Preserve the historical
 * colourmap target, pointer and map-index mutations, including empty fixed-
 * table slots, with bounded accesses. Preserve historical shared-model and
 * entity-private defense/offense reader and setter targets, bounding reader
 * indices and missing buffers. Preserve each profile's unknown-string and
 * empty action acceptance. Preserve early entity setter result values and
 * conversion-dependent partial updates, with bounded scalar-name, input-
 * array and effect-array accesses. Own replacement sprite filenames and
 * reject missing sprite arguments, invalid frames, absent current animations
 * and uninitialized optional weapon values. Preserve native sprite and icon
 * getter centers and model/entity statistics values while bounding read
 * arguments, animation frames, sprite slots and filename results. Preserve
 * historical statistics setter targets and returns, including fractional
 * index conversion, while rejecting missing or out-of-range arguments.
 * Validate coordinate query arguments and animation/frame indices; retain
 * each profile's native coordinate extent and defined empty results outside
 * it. Use the declared staydown name-table length for lookup. Preserve each
 * profile's fresh-script validity marker and native empty variable state.
 * Preserve source-defined function registration and reverse names, legacy
 * zoom parameters and pixel queries; validate arguments and owned pixel
 * extents. Preserve native graphics property names and numeric selectors,
 * palette availability and compiler mapping by profile. Preserve each
 * profile's declared texture kind. Preserve alpha-only primitive calls
 * before draw-method inheritance and the historical blend-selector domain.
 * Preserve each profile's draw-method property names and numeric selectors.
 * Preserve native script stream capacity, slot reuse and buffer lifetime.
 * Validate callback arguments, owned extents and allocation results.
 * Preserve each profile's entity type-mask marker, constant availability and
 * property-specific conversion diagnostics. Preserve the script-visible
 * forward and backward constant values for each profile. Transfer loaded
 * stream buffers through aligned local outputs while preserving native
 * record layout and results. Terminate fixed-cache stream line and argument
 * results and preserve appended bytes with checked conversion and output
 * allocation. Preserve native conversion, type/count-error returns, result
 * clearing and diagnostics before admitting stream storage. Report a
 * rewritten sprite file name to the sprite name index so that it starts
 * again from the names the entries hold. Index script heap allocations by
 * pointer so free() finds a node without scanning the heap list, and store
 * arrays unnamed so removal does not scan one shared name bucket; ownership,
 * allocation order and the shutdown dump are unchanged. Contributed by zanac
 * (AnyBOR-libretro pull request 14). Hand freed script sprites and screens
 * to the drawing queue's deferred release.
 * Existing changes recorded here; this is not their implementation date.
 * See MODIFICATIONS.md and docs/modifications/3741.md
 * at the source repository root. Original notices follow below.
 */

/*
 * OpenBOR - http://www.LavaLit.com
 * -----------------------------------------------------------------------
 * All rights reserved, see LICENSE in OpenBOR root for details.
 *
 * Copyright (c) 2004 - 2011 OpenBOR Team
 */

/* This file include all script methods used by openbor engine

 Notice: Make sure to null *pretvar when you about to return E_FAIL,
		 Or the engine might crash.

 Notice: Every new ScriptVariant must be initialized when you first alloc it by
		 ScriptVariant_Init immediately, memset it all to zero should also work by now,
		 unless VT_EMPTY is changed.

		 If you want to reset a ScriptVariant to empty, you must use ScriptVariant_Clear instead.
		 ScriptVariant_Init or memset must be called only ONCE, later you should use ScriptVariant_Clear.

		 Besure to call ScriptVariant_Clear if you want to use free to delete those variants.

		 If you want to copy a ScriptVariant from another, use ScriptVariant_Copy instead of assignment,
		 not because it is faster, but this method is neccessary for string types.

		 If you want to change types of an ScriptVariant, use ScriptVariant_ChangeType, don't change vt directly.

*/

#include "openborscript.h"
#include "libretroport.h"
#include "openbor.h"
#include "soundmix.h"
#include "globals.h"
#include "ImportCache.h"
#include "models.h"
#include <limits.h>
#include <stddef.h>
#include "anybor_resources.h"

// Define macro for string mapping
#define MAPSTRINGS(VAR, LIST, MAXINDEX, FAILMSG) \
if(VAR->vt == VT_STR) { \
	propname = (char*)StrCache_Get(VAR->strVal); \
	prop = searchList(LIST, propname, MAXINDEX); \
	if(prop >= 0) { \
		ScriptVariant_ChangeType(VAR, VT_INTEGER); \
		VAR->lVal = prop; \
	} else { printf(FAILMSG, propname); } \
}

extern int			  PLAYER_MIN_Z;
extern int			  PLAYER_MAX_Z;
extern int			  BGHEIGHT;
extern int            MAX_WALL_HEIGHT;
extern int            max_attack_types;
extern int			  SAMPLE_GO;
extern int			  SAMPLE_BEAT;
extern int			  SAMPLE_BLOCK;
extern int			  SAMPLE_INDIRECT;
extern int			  SAMPLE_GET;
extern int			  SAMPLE_GET2;
extern int			  SAMPLE_FALL;
extern int			  SAMPLE_JUMP;
extern int			  SAMPLE_PUNCH;
extern int			  SAMPLE_1UP;
extern int			  SAMPLE_TIMEOVER;
extern int			  SAMPLE_BEEP;
extern int			  SAMPLE_BEEP2;
extern int			  SAMPLE_BIKE;
extern int            current_palette;
extern s_player       player[4];
extern s_level        *level;
extern s_filestream*  filestreams;
extern int			  numfilestreams;
extern entity         *self;
extern int            *animspecials;
extern int            *animattacks;
extern int            *animfollows;
extern int            *animpains;
extern int            *animfalls;
extern int            *animrises;
extern int            *animriseattacks;
extern int            *animdies;
extern int            *animidles;
extern int            *animwalks;
extern int            *animbackwalks;
extern int            *animups;
extern int            *animdowns;
extern int            noshare;
extern int            credits;
extern char           musicname[128];
extern float          musicfade[2];
extern int            musicloop;
extern u32            musicoffset;
extern int            models_cached;


extern s_sprite_list *sprite_list;
extern s_sprite_map *sprite_map;

extern unsigned char* blendings[OBOR_BLEND_STORAGE];
extern int            current_palette;
s_variantnode** global_var_list = NULL;
Script* pcurrentscript = NULL;//used by local script functions
List theFunctionList;
static List   scriptheap;

/*
 * Script heap index: allocation pointer -> its node of scriptheap, so that
 * free() finds the node without scanning the list (List_Includes is linear
 * in the live allocations). Arrays are stored unnamed: with a shared name
 * every array sits in one string-hash bucket of the list, and removing a
 * node scans that bucket. An unnamed node of the heap is an array.
 * Open addressing, linear probing; rebuilt (tombstones dropped) when half
 * full. Allocation order and the shutdown dump are unchanged.
 *
 * Index design contributed by zanac (AnyBOR-libretro pull request 14).
 */
typedef struct
{
    void *key;              /* NULL: empty, OBOR_HEAP_INDEX_DELETED: tombstone */
    Node *node;
} obor_heap_index_slot;

#define OBOR_HEAP_INDEX_DELETED ((void *)1)

static obor_heap_index_slot *obor_heap_index = NULL;
static size_t obor_heap_index_cap = 0, obor_heap_index_used = 0, obor_heap_index_fill = 0;

static size_t obor_heap_index_hash(const void *p)
{
    uint64_t x = (uint64_t)(uintptr_t)p;

    x ^= x >> 33;
    x *= 0xff51afd7ed558ccdULL;
    x ^= x >> 33;
    return (size_t)x;
}

static void obor_heap_index_put(void *key, Node *node)
{
    size_t i = obor_heap_index_hash(key) & (obor_heap_index_cap - 1);

    while(obor_heap_index[i].key && obor_heap_index[i].key != OBOR_HEAP_INDEX_DELETED)
    {
        i = (i + 1) & (obor_heap_index_cap - 1);
    }
    if(!obor_heap_index[i].key)
    {
        obor_heap_index_fill++;
    }
    obor_heap_index[i].key = key;
    obor_heap_index[i].node = node;
    obor_heap_index_used++;
}

static int obor_heap_index_grow(void)
{
    obor_heap_index_slot *old = obor_heap_index, *table;
    size_t n = obor_heap_index_cap, cap = 4096, i;

    while(obor_heap_index_used * 4 >= cap)
    {
        cap *= 2;
    }
    table = calloc(cap, sizeof(*table));
    if(!table)
    {
        return 0;
    }
    obor_heap_index = table;
    obor_heap_index_cap = cap;
    obor_heap_index_used = obor_heap_index_fill = 0;
    for(i = 0; i < n; i++)
    {
        if(old[i].key && old[i].key != OBOR_HEAP_INDEX_DELETED)
        {
            obor_heap_index_put(old[i].key, old[i].node);
        }
    }
    free(old);
    return 1;
}

/* Records the node just inserted for an allocation. */
static size_t obor_heap_index_slot_of(const void *key);

static void obor_heap_index_add(void *key, Node *node)
{
    size_t old;

    if(!key || !node)
    {
        return;
    }
    old = obor_heap_index_slot_of(key);
    if(old != (size_t)-1)
    {
        /* an address freed while its node stays in the list (shutdown
           dump) and allocated again: the new node replaces the old one */
        obor_heap_index[old].node = node;
        return;
    }
    if((obor_heap_index_fill + 1) * 2 >= obor_heap_index_cap && !obor_heap_index_grow())
    {
        return;     /* not indexed: free() falls back to the list scan */
    }
    obor_heap_index_put(key, node);
}

static size_t obor_heap_index_slot_of(const void *key)
{
    size_t i;

    if(!obor_heap_index_cap || !key)
    {
        return (size_t)-1;
    }
    i = obor_heap_index_hash(key) & (obor_heap_index_cap - 1);
    while(obor_heap_index[i].key)
    {
        if(obor_heap_index[i].key == key)
        {
            return i;
        }
        i = (i + 1) & (obor_heap_index_cap - 1);
    }
    return (size_t)-1;
}

/* Takes the allocation out of the index; its node, or NULL. */
static Node *obor_heap_index_take(const void *key)
{
    size_t i = obor_heap_index_slot_of(key);
    Node *node;

    if(i == (size_t)-1)
    {
        return NULL;
    }
    node = obor_heap_index[i].node;
    obor_heap_index[i].key = OBOR_HEAP_INDEX_DELETED;
    obor_heap_index[i].node = NULL;
    obor_heap_index_used--;
    return node;
}

static void obor_heap_index_clear(void)
{
    free(obor_heap_index);
    obor_heap_index = NULL;
    obor_heap_index_cap = obor_heap_index_used = obor_heap_index_fill = 0;
}

/* Makes the heap node of an allocation current, as List_Includes does; an
   allocation the index could not record (out of memory) is found by the
   list scan. 0 when the allocation is not in the heap. */
static int obor_heap_index_goto(const void *key)
{
    Node *node = obor_heap_index_take(key);

    if(node && node->value == key)
    {
        List_SetCurrent(&scriptheap, node);
        return 1;
    }
    return List_Includes(&scriptheap, (void *)key);
}

/* The node of an allocation without moving the current node, as
   List_GetNodeByValue finds it; the list scan answers when the index has no
   usable entry. */
static Node *obor_heap_index_find(void *key)
{
    size_t i = obor_heap_index_slot_of(key);

    if(i != (size_t)-1 && obor_heap_index[i].node && obor_heap_index[i].node->value == key)
    {
        return obor_heap_index[i].node;
    }
    return List_GetNodeByValue(&scriptheap, key);
}
static s_spawn_entry spawnentry;
extern const s_drawmethod plainmethod;
static s_drawmethod drawmethod;
//fake 3d draw
static gfx_entry	texture;
#define	vert_buf_size	256
static  vert2d		verts[vert_buf_size];


int max_global_var_index = -1;

ScriptVariant* indexed_var_list = NULL;
int            max_global_vars = MAX_GLOBAL_VAR;
int            max_indexed_vars = 0;
int            max_entity_vars = 0;
int            max_script_vars = 0;


//this function should be called before all script methods, for once
void Script_Global_Init()
{
	ptrdiff_t i;
	size_t csize, psize;
	if(max_global_vars>0)
	{
		psize = (sizeof(s_variantnode*) * max_global_vars);
		csize = psize + (sizeof(s_variantnode) * max_global_vars);
		global_var_list = calloc(1, csize);
		if(!global_var_list)
		{
			fprintf(stderr, "Unable to allocate script global storage\n");
			borExit(1);
			return;
		}
		assert(global_var_list != NULL);
		for (i=0; i < max_global_vars; i++) {
			global_var_list[i] = (s_variantnode*) (((char*) global_var_list) + psize + (i * sizeof(s_variantnode)));
		}
	}
	/*
	for(i=0; i<max_global_vars; i++)
	{
		global_var_list[i] = malloc(sizeof(s_variantnode));
		assert(global_var_list[i] != NULL);
		memset(global_var_list[i], 0, sizeof(s_variantnode));
	} */
	max_global_var_index = -1;
	memset(&spawnentry, 0, sizeof(s_spawn_entry));//clear up the spawn entry
	drawmethod = plainmethod;

	if(max_indexed_vars>0)
	{
		csize = sizeof(ScriptVariant)*((size_t)max_indexed_vars + 1);
		indexed_var_list = (ScriptVariant*)calloc(1, csize);
		if(!indexed_var_list)
		{
			fprintf(stderr, "Unable to allocate script global storage\n");
			borExit(1);
			return;
		}
		assert(indexed_var_list != NULL);
	}
	List_Init(&theFunctionList);
	Script_LoadSystemFunctions();
	*obor_script_cleanup_chain() = NULL;
	List_Init(&scriptheap);
	obor_heap_index_clear();    /* the heap list starts empty */
	ImportCache_Init();
}

void _freeheapnode(void* ptr){
    Node *entry = List_GetCurrentNode(&scriptheap);
    const char *owner;
    if(!ptr || !entry || entry->value != ptr || obor_script_cleanup_active(ptr))
    {
        return;
    }
    owner = List_GetName(&scriptheap);
    /* Heap-entry ownership identifies Script values without reading other data. */
    if(obor_profile_build >= 3629 && owner &&
       strcmp(owner, "openbor_allocscript") == 0) {
        Script_Clear((Script*)ptr, 2);
    }
    /* Shutdown can revisit this node after the callback moves the cursor. */
    entry->value = NULL;
    /* AnyBOR: a sprite or screen the sprite queue still refers to is
       released after its drawing. */
    if(owner && (strcmp(owner, "openbor_loadsprite") == 0 ||
                 strcmp(owner, "openbor_allocscreen") == 0))
    {
        spriteq_release_after_draw(ptr, NULL);
        return;
    }
    free(ptr);
}

/* Each active or retired slot owns its complete name until reuse or exit. */
static void obor_script_variable_names_clear(void)
{
    int i;
    if(!global_var_list) return;
    for(i = 0; i < max_global_vars; ++i)
        if(global_var_list[i])
        {
            free(global_var_list[i]->key);
            global_var_list[i]->key = NULL;
        }
}

//this function should only be called when the engine is shutting down
void Script_Global_Clear()
{
	int i, size;
	List_Clear(&theFunctionList);
	// dump all un-freed variants
	size = List_GetSize(&scriptheap);
	if(size>0) printf("\nWarning: %d script variants are not freed, dumping...\n", size);
	for(i=0, List_Reset(&scriptheap); i<size; List_GotoNext(&scriptheap), i++)
	{
		printf("%s\n", List_GetName(&scriptheap) ? List_GetName(&scriptheap) : "openbor_array");
		_freeheapnode(List_Retrieve(&scriptheap));
	}
	List_Clear(&scriptheap);
	spriteq_release_pending(1);    // AnyBOR: the engine stops drawing
	obor_heap_index_clear();
	// clear the global list
	if(global_var_list)
	{
		for(i=0; i<max_global_vars; i++)
		{
			if(global_var_list[i] != NULL) {
				ScriptVariant_Clear(&(global_var_list[i]->value));
				//free(global_var_list[i]);
			}
			//global_var_list[i] = NULL;
		}
        obor_script_variable_names_clear();
		free(global_var_list);
		global_var_list = NULL;
	}
	if(indexed_var_list)
	{
		for(i=0; i<max_indexed_vars; i++) ScriptVariant_Clear(indexed_var_list+i);
		free(indexed_var_list);
	}
	indexed_var_list = NULL;
	max_global_var_index = -1;
	memset(&spawnentry, 0, sizeof(s_spawn_entry));//clear up the spawn entry
	for(i=0; i<numfilestreams; i++)
	{
		if(filestreams[i].buf)
		{
			free(filestreams[i].buf);
			filestreams[i].buf = NULL;
		}
	}
	if(filestreams) free(filestreams);
	filestreams = NULL;
	numfilestreams = 0;
	StrCache_Clear();
	ImportCache_Clear();
}


ScriptVariant* Script_Get_Global_Variant(char* theName)
{
	int i;

	if(!theName || !theName[0]) return NULL;

	for(i=0; i<=max_global_var_index; i++){
		if(!global_var_list[i]->owner && global_var_list[i]->key &&
		   strcmp(theName, global_var_list[i]->key)==0)
			return &(global_var_list[i]->value);
	}

	return NULL;
}

// local function
int _set_var(char* theName, ScriptVariant* var, Script* owner)
{
	int i;
	s_variantnode* tempnode;
	if(!theName || !theName[0] || (owner && !owner->initialized)) return 0;
	// search the name
	for(i=0; i<=max_global_var_index; i++)
	{
		if(global_var_list[i]->owner == owner &&
		   !strcmp(theName, global_var_list[i]->key))
		{
			if(var->vt != VT_EMPTY)
				ScriptVariant_Copy(&(global_var_list[i]->value), var);
			else // set to null, so remove this value
			{
				/// re-adjust bounds, swap with last node
				if(i!=max_global_var_index)
				{
					tempnode = global_var_list[i];
					global_var_list[i] = global_var_list[max_global_var_index];
					global_var_list[max_global_var_index] = tempnode;
				}
				max_global_var_index--;
			}
			return 1;
		}
	}
	if(var->vt == VT_EMPTY) return 1;
	// all slots are taken
	if(max_global_var_index >= max_global_vars-1)
		return 0;
	// so out of bounds, find another slot
	else
	{
        size_t name_bytes = strlen(theName) + 1;
        char *name = malloc(name_bytes);
        if(!name) return 0;
        memcpy(name, theName, name_bytes);
		++max_global_var_index;
		ScriptVariant_Copy(&(global_var_list[max_global_var_index]->value), var);
		global_var_list[max_global_var_index]->owner = owner;
        free(global_var_list[max_global_var_index]->key);
        global_var_list[max_global_var_index]->key = name;
		return 1;
	}
}// end of _set_var

int Script_Set_Global_Variant(char* theName, ScriptVariant* var)
{
	return _set_var(theName, var, NULL);
}

void Script_Local_Clear(Script* cs)
{
	int i;
	//s_variantnode* tempnode;
	if(!cs) return;
	for(i=0; i<=max_global_var_index; i++)
	{
		if(global_var_list[i]->owner == cs)
		{
			/*
			printf("local var %s cleared\n", global_var_list[i]->key);
			if(i!=max_global_var_index)
			{
				tempnode = global_var_list[i];
				global_var_list[i] = global_var_list[max_global_var_index];
				global_var_list[max_global_var_index] = tempnode;
			}
			max_global_var_index--;*/
			ScriptVariant_Clear(&global_var_list[i]->value);
		}
	}
	if(cs->vars)
		for(i=0; i<max_script_vars; i++) ScriptVariant_Clear(cs->vars+i);
}


ScriptVariant* Script_Get_Local_Variant(Script* cs, char* theName)
{
	int i;

	if(!cs || !cs->initialized ||
	   !theName || !theName[0]) return NULL;

	for(i=0; i<=max_global_var_index; i++)
	{
		if(global_var_list[i]->owner == cs &&
		   strcmp(theName, global_var_list[i]->key)==0)
			return &(global_var_list[i]->value);
	}

	return NULL;
}

int Script_Set_Local_Variant(Script* cs, char* theName, ScriptVariant* var)
{
	if(!cs) return 0;
	return _set_var(theName, var, cs);
}

Script* alloc_script()
{
	int i;
	Script* pscript = (Script*)calloc(1, sizeof(Script));
    if(!pscript)
    {
        fprintf(stderr, "Unable to allocate script storage\n");
        borExit(1);
        return NULL;
    }
	if(obor_profile_build >= 3693) pscript->magic = script_magic;
	if(max_script_vars>0)
	{
		pscript->vars = (ScriptVariant*)calloc(max_script_vars, sizeof(ScriptVariant));
            if(!pscript->vars)
            {
                fprintf(stderr, "Unable to allocate script local variables\n");
                borExit(1);
                return NULL;
            }
		for(i=0; i<max_script_vars; i++) ScriptVariant_Init(pscript->vars+i);
	}
	return pscript;
}


static void obor_script_destroy_interpreter(void *value)
{
    Interpreter_Clear((Interpreter *)value);
    free(value);
}

static int obor_script_replace_interpreter(Script *script, char *name)
{
    Interpreter *replacement = malloc(sizeof(*replacement));
    obor_script_reference *reference;
    if(!replacement) return 0;
    Interpreter_Init(replacement, name, &theFunctionList);
    reference = obor_script_reference_new(replacement, obor_script_destroy_interpreter);
    if(!reference)
    {
        obor_script_destroy_interpreter(replacement);
        return 0;
    }
    if(!obor_script_reference_release(&script->obor_interpreter))
    {
        obor_script_reference_release(&reference);
        return 0;
    }
    script->obor_interpreter = reference;
    script->pinterpreter = replacement;
    return 1;
}

static void obor_script_destroy_comment(void *value)
{
    free(value);
}

static int obor_script_replace_comment(Script *script, const char *comment)
{
    char *replacement;
    obor_script_reference *reference;
    size_t length = strlen(comment);
    if(length == SIZE_MAX) return 0;
    replacement = malloc(length + 1);
    if(!replacement) return 0;
    memcpy(replacement, comment, length + 1);
    reference = obor_script_reference_new(replacement, obor_script_destroy_comment);
    if(!reference)
    {
        free(replacement);
        return 0;
    }
    if(!obor_script_reference_release(&script->obor_comment))
    {
        obor_script_reference_release(&reference);
        return 0;
    }
    script->obor_comment = reference;
    script->comment = replacement;
    return 1;
}

static int obor_script_share_references(Script *destination, Script *source)
{
    if(!source->obor_interpreter ||
       source->obor_interpreter->value != source->pinterpreter ||
       !obor_script_reference_retain(source->obor_interpreter)) return 0;
    if(source->obor_comment &&
       (source->obor_comment->value != source->comment ||
        !obor_script_reference_retain(source->obor_comment)))
    {
        obor_script_reference *rollback = source->obor_interpreter;
        obor_script_reference_release(&rollback);
        return 0;
    }

    destination->obor_interpreter = source->obor_interpreter;
    destination->obor_comment = source->obor_comment;
    return 1;
}

void Script_Init(Script* pscript, char* theName, char* comment, int first)
{
    if(!pscript)
    {
        fprintf(stderr, "Missing script storage\n");
        borExit(1);
        return;
    }
	int i;
	if(first)
	{
		memset(pscript, 0, sizeof(Script));
		pscript->magic = script_magic;
		if(max_script_vars>0)
		{
			pscript->vars = (ScriptVariant*)calloc(max_script_vars, sizeof(ScriptVariant));
            if(!pscript->vars)
            {
                fprintf(stderr, "Unable to allocate script local variables\n");
                borExit(1);
                return;
            }
			for(i=0; i<max_script_vars; i++) ScriptVariant_Init(pscript->vars+i);
		}
	}
	if(!theName || !theName[0])  return; // if no name specified, only alloc the variants
    if(obor_profile_build < 3536) pcurrentscript = pscript;

	if(!obor_script_replace_interpreter(pscript, theName))
    {
        shutdown(1, "Unable to allocate script interpreter.");
        return;
    }
	pscript->interpreterowner = 1; // this is the owner, important
	pscript->initialized = 1;
	if(comment && !obor_script_replace_comment(pscript, comment))
    {
        shutdown(1, "Unable to allocate script comment.");
        return;
    }
}

//safe copy method
void Script_Copy(Script* pdest, Script* psrc, int localclear)
{
    if(!pdest || !psrc || pdest == psrc) return;
	if(!psrc->initialized) return;
	if(pdest->initialized) Script_Clear(pdest, localclear);
	if(!obor_script_share_references(pdest, psrc))
    {
        shutdown(1, "Unable to retain script interpreter.");
        return;
    }
    pdest->pinterpreter = psrc->pinterpreter;
	pdest->comment = psrc->comment;
	pdest->interpreterowner = 0; // dont own it
	pdest->initialized = psrc->initialized; //just copy, it should be 1
}

void Script_Clear(Script* pscript, int localclear)
{
	Script* temp;
    Script *caller_script;
	int i;
	ScriptVariant* pvars;

	ScriptVariant tempvar;
    if(!pscript || obor_script_cleanup_active(pscript)) return;
	//Execute clear method
	if(pscript->initialized && pscript->pinterpreter && pscript->pinterpreter->pClearEntry){
		obor_script_cleanup **chain = obor_script_cleanup_chain();
		obor_script_cleanup scope = {pscript, *chain};
		*chain = &scope;
		temp = pcurrentscript;
		pcurrentscript = pscript;

		ScriptVariant_Init(&tempvar);
		ScriptVariant_ChangeType(&tempvar, VT_INTEGER);
		tempvar.lVal = (LONG)localclear;
		Script_Set_Local_Variant(pscript, "localclear", &tempvar);
		if(obor_profile_build >= 3587) Interpreter_Reset(pscript->pinterpreter);
		pscript->pinterpreter->pCurrentInstruction = pscript->pinterpreter->pClearEntry;
		if(FAILED( Interpreter_EvaluateCall(pscript->pinterpreter))){
			shutdown(1, "Fatal: failed to execute 'clear' in script %s %s", pscript->pinterpreter->theSymbolTable.name, pscript->comment?pscript->comment:"");
		}
		if(obor_profile_build >= 3587) pscript->pinterpreter->bReset = FALSE; // not needed, perhaps
		ScriptVariant_Clear(&tempvar);
		Script_Set_Local_Variant(obor_profile_build < 3536 ? pcurrentscript : pscript, "localclear", &tempvar);
		pcurrentscript = temp;
		*chain = scope.previous;
	}

	if(localclear==2 && pscript->vars)
	{
		for(i=0; i<max_script_vars; i++)
		{
			ScriptVariant_Clear(pscript->vars+i);
		}
		free(pscript->vars);
		pscript->vars = NULL;
	}
	if(!pscript->initialized) return;
    caller_script = pcurrentscript;
    if(obor_profile_build < 3536) pcurrentscript = pscript;

	/* Shared values survive until their final script reference ends. */
	obor_script_reference_release(&pscript->obor_interpreter);
    pscript->pinterpreter = NULL;
    obor_script_reference_release(&pscript->obor_comment);
    pscript->comment = NULL;
	if(localclear) Script_Local_Clear(pscript);
	pvars = pscript->vars; // in game clear(localclear!=2) just keep this value
	memset(pscript, 0, sizeof(Script));
	pscript->vars = pvars; // copy it back
    if(obor_profile_build < 3536) pcurrentscript = caller_script;
}

//append part of the script
//Because the script might not be initialized in 1 time.
int Script_AppendText(Script* pscript, char* text, char* path)
{
	int success;

    if(obor_profile_build < 3536) pcurrentscript = pscript;
	//printf(text);
	Interpreter_Reset(pscript->pinterpreter);

	success = SUCCEEDED(Interpreter_ParseText(pscript->pinterpreter, text, 1, path));

	return success;
}

//return name of function from pointer to function
static int obor_script_function_available(void *functionRef)
{
    if(functionRef == (void*)openbor_aicheckwarp ||
       functionRef == (void*)openbor_aichecklie ||
       functionRef == (void*)openbor_aicheckgrabbed ||
       functionRef == (void*)openbor_aicheckgrab ||
       functionRef == (void*)openbor_aicheckescape ||
       functionRef == (void*)openbor_aicheckbusy ||
       functionRef == (void*)openbor_aicheckattack ||
       functionRef == (void*)openbor_aicheckmove) return obor_profile_build >= 3501;
    if(functionRef == (void*)openbor_strwidth) return obor_profile_build >= 3678;
    if(functionRef == (void*)openbor_shutdown) return obor_profile_build >= 3700;
    if(functionRef == (void*)openbor_options) return obor_profile_build >= 3704;
    if(functionRef == (void*)openbor_adjustwalkanimation) return obor_profile_build >= 3502;
    if(functionRef == (void*)openbor_finditem) return obor_profile_build >= 3503;
    if(functionRef == (void*)openbor_pickup) return obor_profile_build >= 3503;
    if(functionRef == (void*)openbor_aicheckjump) return obor_profile_build >= 3505;
    if(functionRef == (void*)openbor_aicheckpathblocked) return obor_profile_build >= 3506;
    if(functionRef == (void*)openbor_waypoints) return obor_profile_build >= 3522;
    if(functionRef == (void*)openbor_changedrawmethod) return obor_profile_build >= 3551;
    if(functionRef == (void*)openbor_drawspriteq) return obor_profile_build >= 3552;
    if(functionRef == (void*)openbor_clearspriteq) return obor_profile_build >= 3552;
    if(functionRef == (void*)openbor_getgfxproperty) return obor_profile_build >= 3627;
    if(functionRef == (void*)openbor_allocscript) return obor_profile_build >= 3629;
    if(functionRef == (void*)openbor_loadscript) return obor_profile_build >= 3629;
    if(functionRef == (void*)openbor_compilescript) return obor_profile_build >= 3629;
    if(functionRef == (void*)openbor_executescript) return obor_profile_build >= 3629;
    if(functionRef == (void*)openbor_zoom) return obor_profile_build < 3552;
    if(functionRef == (void*)openbor_getpixel) return obor_profile_build >= 3565 && obor_profile_build < 3627;
    return 1;
}

const char* Script_GetFunctionName(void* functionRef)
{
    if(!obor_script_function_available(functionRef)) return "<unknown function>";
	if (functionRef==((void*)system_isempty)) return "isempty";
	else if (functionRef==((void*)system_NULL)) return "NULL";
	else if (functionRef==((void*)system_rand)) return "rand";
	else if (functionRef==((void*)system_maxglobalvarindex)) return "maxglobalvarindex";
	else if (functionRef==((void*)system_getglobalvar)) return "getglobalvar";
	else if (functionRef==((void*)system_setglobalvar)) return "setglobalvar";
	else if (functionRef==((void*)system_getlocalvar)) return "getlocalvar";
	else if (functionRef==((void*)system_setlocalvar)) return "setlocalvar";
	else if (functionRef==((void*)system_clearglobalvar)) return "clearglobalvar";
	else if (functionRef==((void*)system_clearindexedvar)) return "clearindexedvar";
	else if (functionRef==((void*)system_clearlocalvar)) return "clearlocalvar";
	else if (functionRef==((void*)system_free)) return "free";
	else if (functionRef==((void*)openbor_systemvariant)) return "openborvariant";
	else if (functionRef==((void*)openbor_changesystemvariant)) return "changeopenborvariant";
	else if (functionRef==((void*)openbor_drawstring)) return "drawstring";
	else if (functionRef==((void*)openbor_drawstringtoscreen)) return "drawstringtoscreen";
	else if (functionRef==((void*)openbor_log)) return "log";
	else if (functionRef==((void*)openbor_drawbox)) return "drawbox";
	else if (functionRef==((void*)openbor_drawboxtoscreen)) return "drawboxtoscreen";
	else if (functionRef==((void*)openbor_drawline)) return "drawline";
	else if (functionRef==((void*)openbor_drawlinetoscreen)) return "drawlinetoscreen";
	else if (functionRef==((void*)openbor_drawsprite)) return "drawsprite";
	else if (functionRef==((void*)openbor_drawspritetoscreen)) return "drawspritetoscreen";
	else if (functionRef==((void*)openbor_drawdot)) return "drawdot";
	else if (functionRef==((void*)openbor_drawdottoscreen)) return "drawdottoscreen";
	else if (functionRef==((void*)openbor_drawscreen)) return "drawscreen";
	else if (functionRef==((void*)openbor_changeplayerproperty)) return "changeplayerproperty";
	else if (functionRef==((void*)openbor_changeentityproperty)) return "changeentityproperty";
	else if (functionRef==((void*)openbor_getplayerproperty)) return "getplayerproperty";
	else if (functionRef==((void*)openbor_getentityproperty)) return "getentityproperty";
	else if (functionRef==((void*)openbor_tossentity)) return "tossentity";
	else if (functionRef==((void*)openbor_clearspawnentry)) return "clearspawnentry";
	else if (functionRef==((void*)openbor_setspawnentry)) return "setspawnentry";
	else if (functionRef==((void*)openbor_spawn)) return "spawn";
	else if (functionRef==((void*)openbor_projectile)) return "projectile";
	else if (functionRef==((void*)openbor_transconst)) return "openborconstant";
	else if (functionRef==((void*)openbor_playmusic)) return "playmusic";
	else if (functionRef==((void*)openbor_fademusic)) return "fademusic";
	else if (functionRef==((void*)openbor_setmusicvolume)) return "setmusicvolume";
	else if (functionRef==((void*)openbor_setmusictempo)) return "setmusictempo";
	else if (functionRef==((void*)openbor_pausemusic)) return "pausemusic";
	else if (functionRef==((void*)openbor_playsample)) return "playsample";
	else if (functionRef==((void*)openbor_loadsample)) return "loadsample";
	else if (functionRef==((void*)openbor_unloadsample)) return "unloadsample";
	else if (functionRef==((void*)openbor_fadeout)) return "fadeout";
	else if (functionRef==((void*)openbor_playerkeys)) return "playerkeys";
	else if (functionRef==((void*)openbor_changepalette)) return "changepalette";
	else if (functionRef==((void*)openbor_damageentity)) return "damageentity";
	else if (functionRef==((void*)openbor_killentity)) return "killentity";
	else if (functionRef==((void*)openbor_findtarget)) return "findtarget";
	else if (functionRef==((void*)openbor_checkrange)) return "checkrange";
	else if (functionRef==((void*)openbor_gettextobjproperty)) return "gettextobjproperty";
	else if (functionRef==((void*)openbor_changetextobjproperty)) return "changetextobjproperty";
	else if (functionRef==((void*)openbor_settextobj)) return "settextobj";
	else if (functionRef==((void*)openbor_cleartextobj)) return "cleartextobj";
	else if (functionRef==((void*)openbor_getlayerproperty)) return "getlayerproperty";
	else if (functionRef==((void*)openbor_changelayerproperty)) return "changelayerproperty";
	else if (functionRef==((void*)openbor_getlevelproperty)) return "getlevelproperty";
	else if (functionRef==((void*)openbor_changelevelproperty)) return "changelevelproperty";
	else if (functionRef==((void*)openbor_checkhole)) return "checkhole";
	else if (functionRef==((void*)openbor_checkwall)) return "checkwall";
	else if (functionRef==((void*)openbor_checkplatformbelow)) return "checkplatformbelow";
	else if (functionRef==((void*)openbor_openfilestream)) return "openfilestream";
	else if (functionRef==((void*)openbor_getfilestreamline)) return "getfilestreamline";
	else if (functionRef==((void*)openbor_getfilestreamargument)) return "getfilestreamargument";
	else if (functionRef==((void*)openbor_filestreamnextline)) return "filestreamnextline";
	else if (functionRef==((void*)openbor_getfilestreamposition)) return "getfilestreamposition";
	else if (functionRef==((void*)openbor_setfilestreamposition)) return "setfilestreamposition";
	else if (functionRef==((void*)openbor_filestreamappend)) return "filestreamappend";
	else if (functionRef==((void*)openbor_createfilestream)) return "createfilestream";
	else if (functionRef==((void*)openbor_closefilestream)) return "closefilestream";
	else if (functionRef==((void*)openbor_savefilestream)) return "savefilestream";
	else if (functionRef==((void*)openbor_getindexedvar)) return "getindexedvar";
	else if (functionRef==((void*)openbor_setindexedvar)) return "setindexedvar";
	else if (functionRef==((void*)openbor_getscriptvar)) return "getscriptvar";
	else if (functionRef==((void*)openbor_setscriptvar)) return "setscriptvar";
	else if (functionRef==((void*)openbor_getentityvar)) return "getentityvar";
	else if (functionRef==((void*)openbor_setentityvar)) return "setentityvar";
	else if (functionRef==((void*)openbor_shutdown)) return "shutdown";
	else if (functionRef==((void*)openbor_jumptobranch)) return "jumptobranch";
	else if (functionRef==((void*)openbor_changelight)) return "changelight";
	else if (functionRef==((void*)openbor_changeshadowcolor)) return "changeshadowcolor";
	else if (functionRef==((void*)openbor_bindentity)) return "bindentity";
	else if (functionRef==((void*)openbor_array)) return "array";
	else if (functionRef==((void*)openbor_size)) return "size";
	else if (functionRef==((void*)openbor_get)) return "get";
	else if (functionRef==((void*)openbor_set)) return "set";
	else if (functionRef==((void*)openbor_allocscreen)) return "allocscreen";
	else if (functionRef==((void*)openbor_clearscreen)) return "clearscreen";
	else if (functionRef==((void*)openbor_setdrawmethod)) return "setdrawmethod";
	else if (functionRef==((void*)openbor_changedrawmethod)) return "changedrawmethod";
	else if (functionRef==((void*)openbor_updateframe)) return "updateframe";
	else if (functionRef==((void*)openbor_performattack)) return "performattack";
	else if (functionRef==((void*)openbor_setidle)) return "setidle";
	else if (functionRef==((void*)openbor_getentity)) return "getentity";
	else if (functionRef==((void*)openbor_loadmodel)) return "loadmodel";
	else if (functionRef==((void*)openbor_loadsprite)) return "loadsprite";
	else if (functionRef==((void*)openbor_options)) return "options";
	else if (functionRef==((void*)openbor_playgif)) return "playgif";
	else if (functionRef==((void*)openbor_strinfirst)) return "strinfirst";
	else if (functionRef==((void*)openbor_strinlast)) return "strinlast";
	else if (functionRef==((void*)openbor_strleft)) return "strleft";
	else if (functionRef==((void*)openbor_strlength)) return "strlength";
	else if (functionRef==((void*)openbor_strwidth)) return "strwidth";
	else if (functionRef==((void*)openbor_strright)) return "strright";
	else if (functionRef==((void*)openbor_getmodelproperty)) return "getmodelproperty";
	else if (functionRef==((void*)openbor_changemodelproperty)) return "changemodelproperty";
	else if (functionRef==((void*)openbor_rgbcolor)) return "rgbcolor";
	else if (functionRef==((void*)openbor_zoom)) return "zoom";
	else if (functionRef==((void*)openbor_settexture)) return "settexture";
	else if (functionRef==((void*)openbor_setvertex)) return "setvertex";
	else if (functionRef==((void*)openbor_trianglelist)) return "trianglelist";
	else if (functionRef==((void*)openbor_aicheckwarp)) return "aicheckwarp";
	else if (functionRef==((void*)openbor_aichecklie)) return "aichecklie";
	else if (functionRef==((void*)openbor_aicheckgrabbed)) return "aicheckgrabbed";
	else if (functionRef==((void*)openbor_aicheckgrab)) return "aicheckgrab";
	else if (functionRef==((void*)openbor_aicheckescape)) return "aicheckescape";
	else if (functionRef==((void*)openbor_aicheckbusy)) return "aicheckbusy";
	else if (functionRef==((void*)openbor_aicheckattack)) return "aicheckattack";
	else if (functionRef==((void*)openbor_aicheckmove)) return "aicheckmove";
	else if (functionRef==((void*)openbor_aicheckjump)) return "aicheckjump";
	else if (functionRef==((void*)openbor_aicheckpathblocked)) return "aicheckpathblocked";
	else if (functionRef==((void*)openbor_adjustwalkanimation)) return "adjustwalkanimation";
	else if (functionRef==((void*)openbor_finditem)) return "finditem";
	else if (functionRef==((void*)openbor_pickup)) return "pickup";
	else if (functionRef==((void*)openbor_waypoints)) return "waypoints";
	else if (functionRef==((void*)openbor_drawspriteq)) return "drawspriteq";
	else if (functionRef==((void*)openbor_clearspriteq)) return "clearspriteq";
	else if (functionRef==((void*)openbor_getpixel)) return "getpixel";
	else if (functionRef==((void*)openbor_getgfxproperty)) return "getgfxproperty";
	else if (functionRef==((void*)openbor_allocscript)) return "allocscript";
	else if (functionRef==((void*)openbor_loadscript)) return "loadscript";
	else if (functionRef==((void*)openbor_compilescript)) return "compilescript";
	else if (functionRef==((void*)openbor_executescript)) return "executescript";
	else return "<unknown function>";
}

//return string mapping function corresponding to a given function
void* Script_GetStringMapFunction(void* functionRef)
{
	if (functionRef==((void*)openbor_systemvariant)) return (void*)mapstrings_systemvariant;
	else if (functionRef==((void*)openbor_changesystemvariant))
        return obor_profile_build < 3632 ? (void*)mapstrings_changesystemvariant :
                                           (void*)mapstrings_systemvariant;
	else if (functionRef==((void*)openbor_getentityproperty)) return (void*)mapstrings_getentityproperty;
	else if (functionRef==((void*)openbor_changeentityproperty)) return (void*)mapstrings_changeentityproperty;
	else if (functionRef==((void*)openbor_getplayerproperty)) return (void*)mapstrings_getplayerproperty;
	else if (functionRef==((void*)openbor_changeplayerproperty)) return (void*)mapstrings_changeplayerproperty;
	else if (functionRef==((void*)openbor_setspawnentry)) return (void*)mapstrings_setspawnentry;
	else if (functionRef==((void*)openbor_transconst)) return (void*)mapstrings_transconst;
	else if (functionRef==((void*)openbor_playerkeys)) return (void*)mapstrings_playerkeys;
	else if (functionRef==((void*)openbor_gettextobjproperty)) return (void*)mapstrings_gettextobjproperty;
	else if (functionRef==((void*)openbor_changetextobjproperty)) return (void*)mapstrings_changetextobjproperty;
	else if (functionRef==((void*)openbor_getlayerproperty)) return (void*)mapstrings_layerproperty;
	else if (functionRef==((void*)openbor_changelayerproperty)) return (void*)mapstrings_layerproperty;
	else if (functionRef==((void*)openbor_changedrawmethod))
        return obor_profile_build >= 3551 ? (void*)mapstrings_drawmethodproperty : NULL;
	else if (functionRef==((void*)openbor_getgfxproperty))
        return obor_profile_build >= 3627 ? (void*)mapstrings_gfxproperty : NULL;
	else if (obor_profile_build >= 3674 && functionRef==((void*)openbor_getlevelproperty)) return (void*)mapstrings_levelproperty;
	else if (obor_profile_build >= 3674 && functionRef==((void*)openbor_changelevelproperty)) return (void*)mapstrings_levelproperty;
	else return NULL;
}

/* Replace string constants with enum constants at compile time to speed up
   script execution. */
int Script_MapStringConstants(Script* pscript)
{
	Interpreter* pinterpreter = pscript->pinterpreter;
	Instruction* pInstruction, *pInstruction2;
	ScriptVariant** params;
	//ScriptVariant* var;
	void (*pMapstrings)(ScriptVariant**, int);
	int i, j, k, size, paramCount;

	size = List_GetSize(&(pinterpreter->theInstructionList));
	for(i=0; i<size; i++)
	{
		pInstruction = &(pinterpreter->instructionStorage[i]);
		if(pInstruction->jumpTargetType == INSTRUCTION_TARGET_FUNCTION && pInstruction->functionRef)
		{
			params = Instruction_CallReferenceValues(pInstruction);
			paramCount = Instruction_CallReferenceCount(pInstruction);

			// Get the pointer to the correct mapstrings function, if one exists.
			pMapstrings = Script_GetStringMapFunction(pInstruction->functionRef);
			if(pMapstrings)
			{
				// Call the mapstrings function.
				pMapstrings(params, paramCount);

				// Find the instruction containing each constant and update its value.
				for(j=0; j<paramCount; j++)
				{
					for(k=i; k>0; k--)
					{
						pInstruction2 = &(pinterpreter->instructionStorage[k]);
						if(pInstruction2->theVal2 == params[j])
						{
							ScriptVariant_Copy(pInstruction2->theVal, pInstruction2->theVal2);
							break;
						}
					}
					if(k<0) return 0;
				}
			}
		}
	}

	return 1;
}

// replaces the entire instruction list with a new instruction list after optimization
int Script_ReplaceInstructionList(Interpreter* pInterpreter, List* newList)
{
	int i, j, newSize = List_GetSize(newList);
	Instruction* pInstruction, *pTarget;
	Instruction** oldList = (Instruction**)pInterpreter->theInstructionList.solidlist;
	List_Solidify(newList);

	char buf[256];

	for(i=0; i<newSize; i++)
	{
		pInstruction = (Instruction*)newList->solidlist[i];
		if(pInstruction->jumpTargetType == INSTRUCTION_TARGET_INDEX && pInstruction->theJumpTargetIndex >= 0)
		{
			pTarget = (Instruction*)oldList[pInstruction->theJumpTargetIndex];
			for(j=0; j<newSize; j++)
			{
				if(newList->solidlist[j] == pTarget)
				{
					pInstruction->theJumpTargetIndex = j;
					break;
				}
			}
			// if the jump target isn't found, it must have been removed in an optimization - whoops!
			if(j == newSize)
			{
				Instruction_ToString(pTarget, buf);
				printf("Error: jump target %i (%s) not found - overzealous optimization!\n", pInstruction->theJumpTargetIndex, buf);
				return 0;
			}
		}
	}

	// replace new list with old list
	List_Clear(&(pInterpreter->theInstructionList));
	memcpy(&(pInterpreter->theInstructionList), newList, sizeof(List));

	return 1;
}

// prints lots of debugging stuff about optimizations that can be made
void Script_LowerConstants(Script* pscript)
{
	Interpreter* pinterpreter = pscript->pinterpreter;
	Instruction* pInstruction, *pInstruction2;
	List* newInstructionList = malloc(sizeof(List));
	int i, j, size;

	List_Init(newInstructionList);

	size = List_GetSize(&(pinterpreter->theInstructionList));

	for(i=0; i<size; i++)
	{
		pInstruction = (Instruction*)(pinterpreter->theInstructionList.solidlist[i]);
		if(pInstruction->OpCode == DATA)
		{
			int numRefs = 0;
			for(j=0; j<size; j++)
			{
				pInstruction2 = (Instruction*)(pinterpreter->theInstructionList.solidlist[j]);
				if(pInstruction2->OpCode == LOAD && pInstruction2->theRef == pInstruction->theVal)
					numRefs++;
			}
			//printf("Variable declared, %i references\n", numRefs, pInstruction->theToken->theSource);
			//printf("DATA (theVal=0x%08X, theRef=0x%08X)\n", pInstruction->theVal, pInstruction->theRef);
			if(numRefs > 0) List_InsertAfter(newInstructionList, pInstruction, NULL);
			else
			{
				printf("Unused variable\n");
				free(pInstruction);
			}
		}
		else List_InsertAfter(newInstructionList, pInstruction, NULL);
#define ISCONST(x) ((x) && ((x->OpCode==CONSTINT)||(x->OpCode==CONSTSTR)||(x->OpCode==CONSTDBL)))
		// Look for constant binary ops
		if(pInstruction->OpCode == ADD)
		{
			Instruction *pSrc1 = NULL, *pSrc2 = NULL;
			char buf[1024], buf2[1024], buf3[1024];
			for(j=0; j<size; j++)
			{
				Instruction* tmp = (Instruction*)(pinterpreter->theInstructionList.solidlist[j]);
				if(tmp->theVal == pInstruction->theRef || tmp->theVal2 == pInstruction->theRef)   pSrc1 = tmp;
				if(tmp->theVal == pInstruction->theRef2 || tmp->theVal2 == pInstruction->theRef2) pSrc2 = tmp;
			}

			if(ISCONST(pSrc1) && ISCONST(pSrc2))
			{
				ScriptVariant* sum = ScriptVariant_Add(pSrc1->theVal2, pSrc2->theVal2);
				ScriptVariant_ToString(pSrc1->theVal2, buf);
		    	ScriptVariant_ToString(pSrc2->theVal2, buf2);
		    	ScriptVariant_ToString(sum, buf3);
		    	//printf("ADD 0x%08X: %s + %s = %s\n", pInstruction, buf, buf2, buf3);
			}
#if 0
			else if(pSrc1 && pSrc2)
			{
		    	Instruction_ToString(pSrc1, buf);
		    	Instruction_ToString(pSrc2, buf2);
		    	printf("ADD 0x%08X: %s + %s\n", pInstruction, buf, buf2);
		    }
		    else printf("ADD 0x%08X: Non-constant addition?\n");
#endif
		}
#undef ISCONST
	}

	// replace old instruction list with optimized one (TODO: enable when this function actually does optimizations)
	//Script_ReplaceInstructionList(pinterpreter, &newInstructionList);
}

// detect unused functions in scripts (to save memory)
int Script_DetectUnusedFunctions(Script* pScript)
{
	Interpreter* pInterpreter = pScript->pinterpreter;
	Instruction* pInstruction, *pInstruction2, **instructionList = (Instruction**)pInterpreter->theInstructionList.solidlist;
	List newInstructionList;
	int i, size = List_GetSize(&(pInterpreter->theInstructionList));

	List_Init(&newInstructionList);

	for(i=0; i<size; i++)
	{
		pInstruction = instructionList[i];
		// detect function declarations (FIXME: should have an opcode for function declarations other than NOOP)
		if(pInstruction->OpCode == NOOP && pInstruction->theToken && strlen(pInstruction->theToken->theSource) > 0)
		{
			int j, numCalls = 0;

			// find all calls to this function
			for(j=0; j<size; j++)
			{
				pInstruction2 = instructionList[j];
				if(pInstruction2->OpCode == CALL && pInstruction2->theJumpTargetIndex == i) numCalls++;
			}

			if(numCalls == 0 && strcmp(pInstruction->theToken->theSource, "main") != 0)
			{
				printf("Unused function %s()\n", pInstruction->theToken->theSource);
				while(instructionList[i]->OpCode != RET) // skip function without adding to new instruction list
				{
					free(instructionList[i++]);
					if(i >= size) {List_Clear(&newInstructionList); return 0;} // this shouldn't happen!
				}
				free(instructionList[i]); // free the final RET instruction too
			}
			else List_InsertAfter(&newInstructionList, pInstruction, NULL);
		}
		else List_InsertAfter(&newInstructionList, pInstruction, NULL);

		List_InsertAfter(&newInstructionList, pInstruction, NULL);

		//if(pInstruction->theToken) {free(pInstruction->theToken); pInstruction->theToken=NULL;} // TODO: move somewhere else
	}

	return Script_ReplaceInstructionList(pInterpreter, &newInstructionList);
}

//should be called only once after parsing text
int Script_Compile(Script* pscript)
{
	int result;
	if(!pscript || !pscript->pinterpreter) return 1;
	//Interpreter_OutputPCode(pscript->pinterpreter, "code");
	result = SUCCEEDED(Interpreter_CompileInstructions(pscript->pinterpreter, NULL));
	if(!result) {Script_Clear(pscript, 1);shutdown(1, "Can't compile script!\n");}
	result = Script_MapStringConstants(pscript);
	if(!result) {Script_Clear(pscript, 1);shutdown(1, "Can't compile script!\n");}

	//result = Script_DetectUnusedFunctions(pscript);
	//if(!result) {Script_Clear(pscript, 1);shutdown(1, "Script optimization failed!\n");}
	//Script_LowerConstants(pscript);

	return result;
}

int Script_IsInitialized(Script* pscript)
{
    if(!pscript) return 0;
    if(obor_profile_build < 3536 && pscript && pscript->initialized) pcurrentscript = pscript;
	return pscript->initialized;
}

//execute the script
int Script_Execute(Script* pscript)
{
	int result=S_OK;
	Script* temp = pcurrentscript;
	pcurrentscript = pscript; //used by local script functions
	Interpreter_Reset(pscript->pinterpreter);
	result = (int)SUCCEEDED(Interpreter_EvaluateImmediate(pscript->pinterpreter));
	pcurrentscript = temp;
	if(!result) shutdown(1, "There's an exception while executing script '%s' %s", pscript->pinterpreter->theSymbolTable.name, pscript->comment?pscript->comment:"");
	return result;
}

#ifndef COMPILED_SCRIPT
//this method is for debug purpose
int Script_Call(Script* pscript, char* method, ScriptVariant* pretvar)
{
	int result;
	Script* temp = pcurrentscript;
	pcurrentscript = pscript; //used by local script functions
	Interpreter_Reset(pscript->pinterpreter);
	result = (int)SUCCEEDED(Interpreter_Call(pscript->pinterpreter, method, pretvar));
	pcurrentscript = temp;
	return result;
}
#endif

//used by Script_Global_Init
void Script_LoadSystemFunctions()
{
	//printf("Loading system script functions....");
	//load system functions if we need
	List_Reset(&theFunctionList);

	List_InsertAfter(&theFunctionList,
					  (void*)system_isempty, "isempty");
	List_InsertAfter(&theFunctionList,
					  (void*)system_NULL, "NULL");
	List_InsertAfter(&theFunctionList,
					  (void*)system_rand, "rand");
	List_InsertAfter(&theFunctionList,
					  (void*)system_maxglobalvarindex, "maxglobalvarindex");
	List_InsertAfter(&theFunctionList,
					  (void*)system_getglobalvar, "getglobalvar");
	List_InsertAfter(&theFunctionList,
					  (void*)system_setglobalvar, "setglobalvar");
	List_InsertAfter(&theFunctionList,
					  (void*)system_getlocalvar, "getlocalvar");
	List_InsertAfter(&theFunctionList,
					  (void*)system_setlocalvar, "setlocalvar");
	List_InsertAfter(&theFunctionList,
					  (void*)system_clearglobalvar, "clearglobalvar");
	List_InsertAfter(&theFunctionList,
					  (void*)system_clearindexedvar, "clearindexedvar");
	List_InsertAfter(&theFunctionList,
					  (void*)system_clearlocalvar, "clearlocalvar");
	List_InsertAfter(&theFunctionList,
					  (void*)system_free, "free");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_systemvariant, "openborvariant");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_changesystemvariant, "changeopenborvariant");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawstring, "drawstring");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawstringtoscreen, "drawstringtoscreen");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_log, "log");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawbox, "drawbox");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawboxtoscreen, "drawboxtoscreen");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawline, "drawline");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawlinetoscreen, "drawlinetoscreen");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawsprite, "drawsprite");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawspritetoscreen, "drawspritetoscreen");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawdot, "drawdot");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawdottoscreen, "drawdottoscreen");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawscreen, "drawscreen");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_changeplayerproperty, "changeplayerproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_changeentityproperty, "changeentityproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getplayerproperty, "getplayerproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getentityproperty, "getentityproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_tossentity, "tossentity");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_clearspawnentry, "clearspawnentry");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_setspawnentry, "setspawnentry");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_spawn, "spawn");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_projectile, "projectile");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_transconst, "openborconstant");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_playmusic, "playmusic");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_fademusic, "fademusic");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_setmusicvolume, "setmusicvolume");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_setmusictempo, "setmusictempo");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_pausemusic, "pausemusic");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_playsample, "playsample");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_loadsample, "loadsample");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_unloadsample, "unloadsample");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_fadeout, "fadeout");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_playerkeys, "playerkeys");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_changepalette, "changepalette");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_damageentity, "damageentity");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_killentity, "killentity");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_findtarget, "findtarget");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_checkrange, "checkrange");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_gettextobjproperty, "gettextobjproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_changetextobjproperty, "changetextobjproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_settextobj, "settextobj");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_cleartextobj, "cleartextobj");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getlayerproperty, "getlayerproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_changelayerproperty, "changelayerproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getlevelproperty, "getlevelproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_changelevelproperty, "changelevelproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_checkhole, "checkhole");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_checkwall, "checkwall");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_checkplatformbelow, "checkplatformbelow");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_openfilestream, "openfilestream");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getfilestreamline, "getfilestreamline");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getfilestreamargument, "getfilestreamargument");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_filestreamnextline, "filestreamnextline");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getfilestreamposition, "getfilestreamposition");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_setfilestreamposition, "setfilestreamposition");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_filestreamappend, "filestreamappend");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_createfilestream, "createfilestream");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_closefilestream, "closefilestream");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_savefilestream, "savefilestream");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getindexedvar, "getindexedvar");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_setindexedvar, "setindexedvar");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getscriptvar, "getscriptvar");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_setscriptvar, "setscriptvar");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getentityvar, "getentityvar");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_setentityvar, "setentityvar");
	if(obor_script_function_available((void*)openbor_shutdown))
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_shutdown, "shutdown");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_jumptobranch, "jumptobranch");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_changelight, "changelight");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_changeshadowcolor, "changeshadowcolor");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_bindentity, "bindentity");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_array, "array");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_size, "size");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_get, "get");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_set, "set");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_allocscreen, "allocscreen");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_clearscreen, "clearscreen");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_setdrawmethod, "setdrawmethod");
	if(obor_script_function_available((void*)openbor_changedrawmethod))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_changedrawmethod, "changedrawmethod");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_updateframe, "updateframe");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_performattack, "performattack");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_setidle, "setidle");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getentity, "getentity");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_loadmodel, "loadmodel");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_loadsprite, "loadsprite");
	if(obor_script_function_available((void*)openbor_options))
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_options, "options");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_playgif, "playgif");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_strinfirst, "strinfirst");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_strinlast, "strinlast");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_strleft, "strleft");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_strlength, "strlength");
	if(obor_script_function_available((void*)openbor_strwidth))
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_strwidth, "strwidth");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_strright, "strright");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_getmodelproperty, "getmodelproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_changemodelproperty, "changemodelproperty");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_rgbcolor, "rgbcolor");
	if(obor_script_function_available((void*)openbor_zoom))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_zoom, "zoom");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_settexture, "settexture");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_setvertex, "setvertex");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_trianglelist, "trianglelist");

	if(obor_script_function_available((void*)openbor_aicheckwarp))
	{
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_aicheckwarp, "aicheckwarp");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_aichecklie, "aichecklie");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_aicheckgrabbed, "aicheckgrabbed");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_aicheckgrab, "aicheckgrab");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_aicheckescape, "aicheckescape");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_aicheckbusy, "aicheckbusy");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_aicheckattack, "aicheckattack");
	List_InsertAfter(&theFunctionList,
					  (void*)openbor_aicheckmove, "aicheckmove");
	}
	if(obor_script_function_available((void*)openbor_aicheckjump))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_aicheckjump, "aicheckjump");
	if(obor_script_function_available((void*)openbor_aicheckpathblocked))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_aicheckpathblocked, "aicheckpathblocked");

	if(obor_script_function_available((void*)openbor_adjustwalkanimation))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_adjustwalkanimation, "adjustwalkanimation");
	if(obor_script_function_available((void*)openbor_finditem))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_finditem, "finditem");
	if(obor_script_function_available((void*)openbor_pickup))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_pickup, "pickup");
	if(obor_script_function_available((void*)openbor_waypoints))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_waypoints, "waypoints");
	if(obor_script_function_available((void*)openbor_drawspriteq))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_drawspriteq, "drawspriteq");
	if(obor_script_function_available((void*)openbor_clearspriteq))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_clearspriteq, "clearspriteq");
	if(obor_script_function_available((void*)openbor_getpixel))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_getpixel, "getpixel");
	if(obor_script_function_available((void*)openbor_getgfxproperty))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_getgfxproperty, "getgfxproperty");
	if(obor_script_function_available((void*)openbor_allocscript))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_allocscript, "allocscript");
	if(obor_script_function_available((void*)openbor_loadscript))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_loadscript, "loadscript");
	if(obor_script_function_available((void*)openbor_compilescript))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_compilescript, "compilescript");
	if(obor_script_function_available((void*)openbor_executescript))
		List_InsertAfter(&theFunctionList,
					  (void*)openbor_executescript, "executescript");

	//printf("Done!\n");

}

//////////////////////////////////////////////////////////
////////////   system functions
//////////////////////////////////////////////////////////
//isempty(var);
HRESULT system_isempty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	*pretvar = NULL;
	if(paramCount != 1) return E_FAIL;

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)((varlist[0])->vt == VT_EMPTY );

	return S_OK;
}
//NULL();
HRESULT system_NULL(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	ScriptVariant_Clear(*pretvar);

	return S_OK;
}
HRESULT system_rand(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)rand32();
	return S_OK;
}
//getglobalvar(varname);
HRESULT system_getglobalvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	ScriptVariant * ptmpvar;
	if(paramCount != 1)
	{
		*pretvar = NULL;
		return E_FAIL;
	}
	if(varlist[0]->vt != VT_STR)
	{
		printf("Function getglobalvar must have a string parameter.\n");
		*pretvar = NULL;
		return E_FAIL;
	}
	ptmpvar = Script_Get_Global_Variant(StrCache_Get(varlist[0]->strVal));
	if(ptmpvar) ScriptVariant_Copy(*pretvar, ptmpvar);
	else ScriptVariant_ChangeType(*pretvar, VT_EMPTY);
	return S_OK;
}
//maxglobalvarindex();
HRESULT system_maxglobalvarindex(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)max_global_var_index;
	return S_OK;
}
//setglobalvar(varname, value);
HRESULT system_setglobalvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	if(paramCount != 2) {
		*pretvar = NULL;
		return E_FAIL;
	}
	if(varlist[0]->vt != VT_STR)
	{
		printf("Function setglobalvar's first parameter must be a string value.\n");
		*pretvar = NULL;
		return E_FAIL;
	}
	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

	(*pretvar)->lVal = (LONG)Script_Set_Global_Variant(StrCache_Get(varlist[0]->strVal), (varlist[1]));

	return S_OK;
}
//getlocalvar(varname);
HRESULT system_getlocalvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	ScriptVariant *ptmpvar;

	if(paramCount != 1) {
		*pretvar = NULL;
		return E_FAIL;
	}
	if(varlist[0]->vt != VT_STR)
	{
		printf("Function getlocalvar must have a string parameter.\n");
		*pretvar = NULL;
		return E_FAIL;
	}
	ptmpvar = Script_Get_Local_Variant(pcurrentscript, StrCache_Get(varlist[0]->strVal));
	if(ptmpvar) ScriptVariant_Copy(*pretvar,  ptmpvar);
	else        ScriptVariant_ChangeType(*pretvar, VT_EMPTY);
	return S_OK;
}
//setlocalvar(varname, value);
HRESULT system_setlocalvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	if(paramCount < 2) {
		*pretvar = NULL;
		return E_FAIL;
	}
	if(varlist[0]->vt != VT_STR)
	{
		printf("Function setlocalvar's first parameter must be a string value.\n");
		*pretvar = NULL;
		return E_FAIL;
	}
	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

	(*pretvar)->lVal = (LONG)Script_Set_Local_Variant(pcurrentscript, StrCache_Get(varlist[0]->strVal), varlist[1]);

	return S_OK;;
}
//clearlocalvar();
HRESULT system_clearlocalvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	*pretvar = NULL;
	Script_Local_Clear(pcurrentscript);
	return S_OK;
}
//clearglobalvar();
HRESULT system_clearglobalvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	*pretvar = NULL;
	max_global_var_index = -1;
	return S_OK;
}

//clearindexedvar();
HRESULT system_clearindexedvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	*pretvar = NULL;
	for(i=0; i<max_indexed_vars; i++) ScriptVariant_Clear(indexed_var_list+i);
	return S_OK;
}

//free();
HRESULT system_free(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	if(!pretvar) return E_FAIL;
	*pretvar = NULL;
	if(paramCount<1 || !varlist || !varlist[0] || !varlist[0]->ptrVal) return E_FAIL;
	if(obor_script_cleanup_active(varlist[0]->ptrVal)) return E_FAIL;
	if(obor_heap_index_goto(varlist[0]->ptrVal))
	{
		Node *entry = List_GetCurrentNode(&scriptheap);
		_freeheapnode(List_Retrieve(&scriptheap));
		/* Nested cleanup can move the cursor while this node is still live. */
		List_SetCurrent(&scriptheap, entry);
		List_Remove(&scriptheap);
		return S_OK;
	}
	return E_FAIL;
}
//////////////////////////////////////////////////////////
////////////   openbor functions
//////////////////////////////////////////////////////////

//check openborscript.h for systemvariant_enum

// arranged list, for searching
static const char* svlist[] = {
"background",
"blockade",
"branchname",
"canvas",
"count_enemies",
"count_entities",
"count_npcs",
"count_players",
"current_branch",
"current_level",
"current_palette",
"current_scene",
"current_set",
"current_stage",
"effectvol",
"elapsed_time",
"ent_max",
"freeram",
"game_paused",
"game_speed",
"gfx_x_offset",
"gfx_y_offset",
"gfx_y_offset_adj",
"hResolution",
"in_gameoverscreen",
"in_halloffamescreen",
"in_level",
"in_menuscreen",
"in_selectscreen",
"in_showcomplete",
"in_titlescreen",
"lasthita",
"lasthitc",
"lasthitt",
"lasthitx",
"lasthitz",
"levelheight",
"levelpos",
"levelwidth",
"lightx",
"lightz",
"maxanimations",
"maxattacktypes",
"maxentityvars",
"maxglobalvars",
"maxindexedvars",
"maxplayers",
"maxscriptvars",
"models_cached",
"models_loaded",
"musicvol",
"nofadeout",
"nopause",
"nosave",
"noscreenshot",
"numpalettes",
"pakname",
"pause",
"pixelformat",
"player",
"player1",
"player2",
"player3",
"player4",
"player_max_z",
"player_min_z",
"scrollmaxz",
"scrollminz",
"self",
"shadowalpha",
"shadowcolor",
"skiptoset",
"slowmotion",
"slowmotion_duration",
"smartbomber",
"soundvol",
"textbox",
"ticks",
"totalram",
"usedram",
"usesave",
"vResolution",
"viewporth",
"viewportw",
"viewportx",
"viewporty",
"vscreen",
"waiting",
"xpos",
"ypos",
 };


// ===== openborvariant =====
static int obor_systemvariant_legacy_native(int property, int changing)
{
    static const int reading[] = {
        _sv_background, _sv_branchname, _sv_canvas, _sv_count_enemies, _sv_count_entities,
        _sv_count_npcs, _sv_count_players, _sv_current_level, _sv_current_palette, _sv_current_scene,
        _sv_current_set, _sv_current_stage, _sv_effectvol, _sv_elapsed_time, _sv_ent_max,
        _sv_game_paused, _sv_game_speed, _sv_gfx_x_offset, _sv_gfx_y_offset, _sv_gfx_y_offset_adj,
        _sv_hResolution, _sv_in_gameoverscreen, _sv_in_halloffamescreen, _sv_in_level, _sv_in_menuscreen,
        _sv_in_selectscreen, _sv_in_showcomplete, _sv_in_titlescreen, _sv_lasthita, _sv_lasthitc,
        _sv_lasthitt, _sv_lasthitx, _sv_lasthitz, _sv_levelheight, _sv_levelwidth,
        _sv_lightx, _sv_lightz, _sv_maxentityvars, _sv_maxglobalvars, _sv_maxindexedvars,
        _sv_maxplayers, _sv_maxscriptvars, _sv_models_cached, _sv_models_loaded, _sv_musicvol,
        _sv_numpalettes, _sv_pakname, _sv_pause, _sv_pixelformat, _sv_player,
        _sv_player1, _sv_player2, _sv_player3, _sv_player4, _sv_player_max_z,
        _sv_player_min_z, _sv_shadowalpha, _sv_shadowcolor, _sv_slowmotion, _sv_slowmotion_duration,
        _sv_soundvol, _sv_totalram, _sv_freeram, _sv_usedram, _sv_vResolution,
        _sv_viewporth, _sv_viewportw, _sv_viewportx, _sv_viewporty, _sv_vscreen,
        _sv_xpos, _sv_ypos
    };
    static const int writing[] = {
        _sv_blockade, _sv_canvas, _sv_elapsed_time, _sv_gfx_x_offset, _sv_gfx_y_offset,
        _sv_gfx_y_offset_adj, _sv_lasthita, _sv_lasthitc, _sv_lasthitt, _sv_lasthitx,
        _sv_lasthitz, _sv_levelpos, _sv_scrollmaxz, _sv_scrollminz, _sv_slowmotion,
        _sv_slowmotion_duration, _sv_smartbomber, _sv_textbox, _sv_viewporth, _sv_viewportw,
        _sv_viewportx, _sv_viewporty, _sv_xpos, _sv_ypos
    };
    const int *table = changing ? writing : reading;
    int count = changing ? (int)(sizeof(writing) / sizeof(*writing)) :
                           (int)(sizeof(reading) / sizeof(*reading));
    int i, logical = 0;
    if(property < 0) return _sv_the_end;
    for(i = 0; i < count; ++i)
    {
        int native = table[i];
        if(native == _sv_canvas && (obor_profile_build < 3552 || obor_profile_build >= 3556)) continue;
        if(native == _sv_pakname && obor_profile_build < 3550) continue;
        if(obor_profile_build < 3552 &&
           (native == _sv_background || native == _sv_vscreen ||
            native == _sv_viewporth || native == _sv_viewportw ||
            native == _sv_viewportx || native == _sv_viewporty)) continue;
        if(logical++ == property) return native;
    }
    return _sv_the_end;
}

static int obor_systemvariant_available(int property)
{
    if(obor_profile_build < 3632)
    {
        int logical, native;
        for(logical = 0; (native = obor_systemvariant_legacy_native(logical, 0)) != _sv_the_end; ++logical)
            if(native == property) return 1;
        return 0;
    }
    if(property == _sv_canvas) return 0;
    if(obor_profile_build < 3642 && property == _sv_self) return 0;
    if(obor_profile_build < 3647 &&
       (property == _sv_maxanimations || property == _sv_maxattacktypes)) return 0;
    if(obor_profile_build < 3673 && property == _sv_current_branch) return 0;
    if(obor_profile_build < 3700 &&
       (property == _sv_skiptoset || property == _sv_usesave)) return 0;
    if(obor_profile_build < 3701 &&
       (property == _sv_nopause || property == _sv_nosave || property == _sv_noscreenshot)) return 0;
    if(obor_profile_build < 3702 && property == _sv_nofadeout) return 0;
    if(obor_profile_build < 3709 && property == _sv_ticks) return 0;
    return property >= 0 && property < _sv_the_end;
}

static int obor_systemvariant_native(int property)
{
    int physical, logical = 0;
    if(obor_profile_build < 3632) return obor_systemvariant_legacy_native(property, 0);
    if(property < 0) return _sv_the_end;
    for(physical = 0; physical < _sv_the_end; ++physical)
        if(obor_systemvariant_available(physical) && logical++ == property)
            return physical;
    return _sv_the_end;
}

static int obor_changesystemvariant_native(int property)
{
    return obor_profile_build < 3632 ? obor_systemvariant_legacy_native(property, 1) :
                                       obor_systemvariant_native(property);
}

void mapstrings_systemvariant(ScriptVariant** varlist, int paramCount)
{
	char* propname;
	int prop;


	const char *names[_sv_the_end];
    int i, count = 0;
    if(paramCount < 1 || varlist[0]->vt != VT_STR) return;
    if(obor_profile_build < 3632)
    {
        for(i = 0; (prop = obor_systemvariant_legacy_native(i, 0)) != _sv_the_end; ++i)
            names[count++] = svlist[prop];
    }
    else for(i = 0; i < _sv_the_end; ++i)
        if(obor_systemvariant_available(i)) names[count++] = svlist[i];
    MAPSTRINGS(varlist[0], names, count,
		"openborvariant: System variable name not found: '%s'\n");
}


void mapstrings_changesystemvariant(ScriptVariant** varlist, int paramCount)
{
    const char *names[_sv_the_end];
    char *propname;
    int prop, i, count = 0;
    if(obor_profile_build >= 3632)
    {
        mapstrings_systemvariant(varlist, paramCount);
        return;
    }
    if(paramCount < 1 || varlist[0]->vt != VT_STR) return;
    for(i = 0; (prop = obor_systemvariant_legacy_native(i, 1)) != _sv_the_end; ++i)
        names[count++] = svlist[prop];
    MAPSTRINGS(varlist[0], names, count,
        "changeopenborvariant: System variable name not found: '%s'\n");
}
//sample function, used for getting a system variant
//openborvariant(varname);
HRESULT openbor_systemvariant(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	//used for getting the index from the enum of properties
	int variantindex = -1;
	//the paramCount used for checking.
	//check it first so the engine wont crash if the list is empty
	if(paramCount != 1)  goto systemvariant_error;
	//call this function's mapstrings function to map string constants to enum values
	mapstrings_systemvariant(varlist, paramCount);
	//the variant name should be here
	//you can check the argument type if you like
	if(varlist[0]->vt == VT_INTEGER)
		variantindex = obor_systemvariant_native(varlist[0]->lVal);
	else  goto systemvariant_error;
	///////these should be your get method, ///////
	ScriptVariant_Clear(*pretvar);
	if(getsyspropertybyindex(*pretvar, variantindex))
	{
		return S_OK;
	}
	//else if
	//////////////////////////////////////////////
systemvariant_error:
	*pretvar = NULL;
	// we have finshed, so return
	return E_FAIL;
}


//used for changing a system variant
//changeopenborvariant(varname, value);
HRESULT openbor_changesystemvariant(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	//used for getting the enum constant corresponding to the desired variable
	int variantindex = 0;
	//reference to the arguments
	ScriptVariant* arg = NULL;
	//the paramCount used for checking.
	//check it first so the engine wont crash if the list is empty
	if(paramCount != 2)   goto changesystemvariant_error;
	// map string constants to enum constants for speed
	mapstrings_changesystemvariant(varlist, paramCount);
	//get the 1st argument
	arg = varlist[0];
	//the variant name should be here
	//you can check the argument type if you like
	if(arg->vt == VT_INTEGER)
		variantindex = obor_changesystemvariant_native(arg->lVal);
	else goto changesystemvariant_error;

	if(changesyspropertybyindex(variantindex, varlist[1]))
	{
		return S_OK;
	}
changesystemvariant_error:
	*pretvar = NULL;
	// we have finshed, so return
	return E_FAIL;

}

// use font_printf to draw string
//drawstring(x, y, font, string, z);
HRESULT openbor_drawstring(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	char buf[256];
	LONG value[4];
	*pretvar = NULL;

	if(paramCount < 4) goto drawstring_error;

	for(i=0; i<3; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i)))
			goto drawstring_error;
	}
	if(paramCount>4)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[4], value+3)))
			goto drawstring_error;
	}
	else value[3] = 0;
	ScriptVariant_ToString(varlist[3], buf);
	font_printf((int)value[0], (int)value[1], (int)value[2], (int)value[3], "%s", buf);
	return S_OK;

drawstring_error:
	printf("First 3 values must be integer values and 4th value a string: drawstring(int x, int y, int font, value)\n");
	return E_FAIL;
}

//use screen_printf
//drawstringtoscreen(screen, x, y, font, string);
HRESULT openbor_drawstringtoscreen(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	s_screen* scr;
	char buf[256];
	LONG value[3];
	*pretvar = NULL;

	if(paramCount != 5) goto drawstring_error;

	if(varlist[0]->vt!=VT_PTR) goto drawstring_error;
	scr = (s_screen*)varlist[0]->ptrVal;
	if(!scr)  goto drawstring_error;

	for(i=0; i<3; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i+1], value+i)))
			goto drawstring_error;
	}

	ScriptVariant_ToString(varlist[4], buf);
	screen_printf(scr, (int)value[0], (int)value[1], (int)value[2], "%s", buf);
	return S_OK;

drawstring_error:
	printf("Function needs a valid screen handle, 3 integers and a string value: drawstringtoscreen(screen, int font, value)\n");
	return E_FAIL;
}

// debug purpose
//log(string);
HRESULT openbor_log(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	char buf[256];
	*pretvar = NULL;

	if(paramCount != 1) goto drawstring_error;

	ScriptVariant_ToString(varlist[0], buf);
	printf("%s", buf);
	return S_OK;

drawstring_error:
	printf("Function needs 1 parameter: log(value)\n");
	return E_FAIL;
}

//drawbox(x, y, width, height, z, color, lut);
HRESULT openbor_drawbox(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	LONG value[6], l;
	*pretvar = NULL;
	s_drawmethod dm;

	if(paramCount < 6) goto drawbox_error;

	for(i=0; i<6; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i)))
			goto drawbox_error;
	}

	if(paramCount > 6)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[6], &l)))
			goto drawbox_error;
	}
	else l = -1;

	if(l >= 0)
	{
		l %= (obor_profile_build == 3730 ? 7 : MAX_BLENDINGS) + 1;
	}
	if(obor_profile_build >= 3730 && drawmethod.flag)
		dm = drawmethod;
	else dm = plainmethod;
	dm.alpha = l;
	if(obor_profile_build < 3730) dm.flag = (l > 0);
	spriteq_add_box((int)value[0], (int)value[1], (int)value[2], (int)value[3], (int)value[4], (int)value[5], &dm);

	return S_OK;

drawbox_error:
	printf("Function requires 6 integer values: drawbox(int x, int y, int width, int height, int z, int color, int lut)\n");
	return E_FAIL;
}

//drawboxtoscreen(screen, x, y, width, height, color, lut);
HRESULT openbor_drawboxtoscreen(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	s_screen* s;
	LONG value[5], l;
	*pretvar = NULL;
	s_drawmethod dm;

	if(paramCount < 6) goto drawbox_error;

	s = (s_screen*)varlist[0]->ptrVal;

	if(!s) goto drawbox_error;

	for(i=1; i<6; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i-1)))
			goto drawbox_error;
	}

	if(paramCount > 6)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[6], &l)))
			goto drawbox_error;
	}
	else l = -1;

	if(l >= 0)
	{
		l %= (obor_profile_build == 3730 ? 7 : MAX_BLENDINGS) + 1;
	}
	if(obor_profile_build >= 3730 && drawmethod.flag)
		dm = drawmethod;
	else dm = plainmethod;
	dm.alpha = l;
	if(obor_profile_build < 3730) dm.flag = (l > 0);
	
	putbox((int)value[0], (int)value[1], (int)value[2], (int)value[3], (int)value[4], s, &dm);

	return S_OK;

drawbox_error:
	printf("Function requires a screen handle and 5 integer values, 7th integer value is optional: drawboxtoscreen(screen, int x, int y, int width, int height, int color, int lut)\n");
	return E_FAIL;
}

//drawline(x1, y1, x2, y2, z, color, lut);
HRESULT openbor_drawline(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	LONG value[6], l;
	*pretvar = NULL;
	s_drawmethod dm;

	if(paramCount < 6) goto drawline_error;

	for(i=0; i<6; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i)))
			goto drawline_error;
	}

	if(paramCount > 6)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[6], &l)))
			goto drawline_error;
	}
	else l = -1;

	if(l >=0 )
	{
		l %= (obor_profile_build == 3730 ? 7 : MAX_BLENDINGS) + 1;
	}
	if(obor_profile_build >= 3730 && drawmethod.flag)
		dm = drawmethod;
	else dm = plainmethod;
	dm.alpha = l;
	if(obor_profile_build < 3730) dm.flag = (l > 0);
	spriteq_add_line((int)value[0], (int)value[1], (int)value[2], (int)value[3], (int)value[4], (int)value[5], &dm);

	return S_OK;

drawline_error:
	printf("Function requires 6 integer values, 7th integer value is optional: drawline(int x1, int y1, int x2, int y2, int z, int color, int lut)\n");
	return E_FAIL;
}

//drawlinetoscreen(screen, x1, y1, x2, y2, color, lut);
HRESULT openbor_drawlinetoscreen(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	LONG value[5], l;
	s_screen *s;
	*pretvar = NULL;
	s_drawmethod dm;

	if(paramCount < 6) goto drawline_error;

	s = (s_screen*)varlist[0]->ptrVal;

	if(!s) goto drawline_error;

	for(i=1; i<6; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i-1)))
			goto drawline_error;
	}

	if(paramCount > 6)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[6], &l)))
			goto drawline_error;
	}
	else l = -1;

	if(l >=0 )
	{
		l %= (obor_profile_build == 3730 ? 7 : MAX_BLENDINGS) + 1;
	}
	if(obor_profile_build >= 3730 && drawmethod.flag)
		dm = drawmethod;
	else dm = plainmethod;
	dm.alpha = l;
	if(obor_profile_build < 3730) dm.flag = (l > 0);
	putline((int)value[0], (int)value[1], (int)value[2], (int)value[3], (int)value[4], s, &dm);

	return S_OK;
drawline_error:
	printf("Function requires a screen handle and 5 integer values, 7th integer value is optional: drawlinetoscreen(screen, int x1, int y1, int x2, int y2, int color, int lut)\n");
	return E_FAIL;
}

//drawsprite(sprite, x, y, z, sortid);
HRESULT openbor_drawsprite(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	LONG value[4];
	s_sprite* spr;
	*pretvar = NULL;

	if(paramCount < 4) goto drawsprite_error;
	if(varlist[0]->vt!=VT_PTR) goto drawsprite_error;

	spr = varlist[0]->ptrVal;
	if(!spr) goto drawsprite_error;

	value[3] = (LONG)0;
	for(i=1; i<paramCount && i<5; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i-1)))
			goto drawsprite_error;
	}

	spriteq_add_frame((int)value[0], (int)value[1], (int)value[2], spr, &drawmethod, (int)value[3]);

	return S_OK;

drawsprite_error:
	printf("Function requires a valid sprite handle 3 integer values, 5th integer value is optional: drawsprite(sprite, int x, int y, int z, int sortid)\n");
	return E_FAIL;
}

//drawspritetoscreen(sprite, screen, x, y);
HRESULT openbor_drawspritetoscreen(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	LONG value[2];
	s_sprite* spr;
	s_screen* scr;
	*pretvar = NULL;

	if(paramCount < 4) goto drawsprite_error;
	if(varlist[0]->vt!=VT_PTR) goto drawsprite_error;
	spr = varlist[0]->ptrVal;
	if(!spr) goto drawsprite_error;

	if(varlist[1]->vt!=VT_PTR) goto drawsprite_error;
	scr = varlist[1]->ptrVal;
	if(!scr) goto drawsprite_error;

	for(i=2; i<paramCount && i<4; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value + (i - 2))))
			goto drawsprite_error;
	}

	putsprite((int)value[0], (int)value[1], spr, scr, &drawmethod);

	return S_OK;

drawsprite_error:
	printf("Function requires a valid sprite handle, a valid screen handle and 2 integer values: drawspritetoscreen(sprite, screen, int x, int y)\n");
	return E_FAIL;
}

//setvertex(index, x, y, tx, ty)
HRESULT openbor_setvertex(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG value[5], i;
	*pretvar = NULL;

	if(paramCount<5) goto vertex_error;

	for(i=0; i<5; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i)))
			goto vertex_error;
	}

	if(value[0]<0 || value[0]>=vert_buf_size) goto vertex_error2;

	verts[value[0]].x = value[1];
	verts[value[0]].y = value[2];
	verts[value[0]].tx = value[3];
	verts[value[0]].ty = value[4];

	return S_OK;

vertex_error:
	printf("Function requires 5 integer values: setvertex(index, x, y, tx, ty)\n");
	return E_FAIL;

vertex_error2:
	printf("Index out of range in function setvertext: range from 0 to %d, %ld is given.\n", vert_buf_size-1, (long)value[0]);
	return E_FAIL;
}

//settexture(handle, type)
HRESULT openbor_settexture(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG	type;
	*pretvar = NULL;

	if(paramCount<2) goto texture_error;

	if(varlist[0]->vt!=VT_PTR) goto texture_error;

	if(FAILED(ScriptVariant_IntegerValue(varlist[1], &type)))
		goto texture_error;

	switch(type){
	case 0:
		texture.type = gfx_screen;
		texture.screen = (s_screen*)varlist[0]->ptrVal;
		break;
	case 1:
		texture.type = gfx_bitmap;
		texture.bitmap = (s_bitmap*)varlist[0]->ptrVal;
		break;
	case 2:	
		texture.type = gfx_sprite;
		texture.sprite = (s_sprite*)varlist[0]->ptrVal;
		break;
	default:
		goto texture_error2;
		break;
	}

	return S_OK;

texture_error:
	printf("Function requires a valid texture handle and a integer values: settexture(handle, type)\n");
	return E_FAIL;

texture_error2:
	printf("Invalid texture type for function settexture: %ld\n", (long)type);
	return E_FAIL;
}

// TODO: add a new entry type to the sprite queue (may not happen since you can always use a buffer screen)
//trianglelist(screen, start, count);  //screen could be NULL
HRESULT openbor_trianglelist(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	s_screen* scr = NULL;
	extern s_screen* vscreen;
	LONG triangle_start = 0;
	LONG triangle_count = 2;
	*pretvar = NULL;

	if(paramCount<3) goto trianglelist_error;

	if(varlist[0]->vt!=VT_PTR && varlist[0]->vt!=VT_EMPTY) goto trianglelist_error;
	scr = (s_screen*)varlist[0]->ptrVal;

	if(!scr) scr = vscreen;

	if(FAILED(ScriptVariant_IntegerValue(varlist[1], &triangle_start)))
		goto trianglelist_error;

	if(FAILED(ScriptVariant_IntegerValue(varlist[2], &triangle_count)))
		goto trianglelist_error;

	if(triangle_count<=0) return S_OK; // though we does nothing

	 //check for overflow
	if(triangle_start<0) triangle_start = 0;
	else if(triangle_start>vert_buf_size-3) triangle_start = vert_buf_size-3;
	//check for overflow
	if(triangle_count>vert_buf_size-triangle_start-2) triangle_count = vert_buf_size-triangle_start-2;

	//go ahead and draw
	draw_triangle_list(verts + triangle_start, scr, &texture, &drawmethod, triangle_count);

	return S_OK;

trianglelist_error:
	printf("Function requires a valid screen handle(can be NULL) and two integer values: trianglelist(screen, start, count)\n");
	return E_FAIL;
}


//drawdot(x, y, z, color, lut);
HRESULT openbor_drawdot(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	LONG value[4], l;
	*pretvar = NULL;
	s_drawmethod dm;

	if(paramCount < 4) goto drawdot_error;

	for(i=0; i<4; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i)))
			goto drawdot_error;
	}

	if(paramCount > 4)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[4], &l)))
			goto drawdot_error;
	}
	else l = -1;

	if(l >=0 )
	{
		l %= (obor_profile_build == 3730 ? 7 : MAX_BLENDINGS) + 1;
	}
	if(obor_profile_build >= 3730 && drawmethod.flag)
		dm = drawmethod;
	else dm = plainmethod;
	dm.alpha = l;
	if(obor_profile_build < 3730) dm.flag = (l > 0);
	spriteq_add_dot((int)value[0], (int)value[1], (int)value[2], (int)value[3], &dm);

	return S_OK;

drawdot_error:
	printf("Function requires 4 integer values, 5th integer value is optional: drawdot(int x, int y, int z, int color, int lut)\n");
	return E_FAIL;
}

//drawdottoscreen(screen, x, y, color, lut);
HRESULT openbor_drawdottoscreen(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	LONG value[3], l;
	s_screen* s;
	*pretvar = NULL;
	s_drawmethod dm;

	if(paramCount < 4) goto drawdot_error;

	s = (s_screen*)varlist[0]->ptrVal;

	if(!s) goto drawdot_error;

	for(i=1; i<4; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i-1)))
			goto drawdot_error;
	}

	if(paramCount > 4)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[4], &l)))
			goto drawdot_error;
	}
	else l = -1;

	if(l >=0 )
	{
		l %= (obor_profile_build == 3730 ? 7 : MAX_BLENDINGS) + 1;
	}
	if(obor_profile_build >= 3730 && drawmethod.flag)
		dm = drawmethod;
	else dm = plainmethod;
	dm.alpha = l;
	if(obor_profile_build < 3730) dm.flag = (l > 0);
	
	putpixel((int)value[0], (int)value[1], (int)value[2], s, &dm);

	return S_OK;

drawdot_error:
	printf("Function requires a screen handle and 3 integer values, 5th integer value is optional: dottoscreen(screen, int x, int y, int color, int lut)\n");
	return E_FAIL;
}


//drawscreen(screen, x, y, z, lut);
HRESULT openbor_drawscreen(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	LONG value[3], l;
	s_screen* s;
	s_drawmethod screenmethod;
	*pretvar = NULL;

	if(paramCount < 4) goto drawscreen_error;

	s = (s_screen*)varlist[0]->ptrVal;

	if(!s) goto drawscreen_error;

	for(i=1; i<4; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i-1)))
			goto drawscreen_error;
	}

	if(paramCount > 4)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[4], &l)))
			goto drawscreen_error;
	}
	else l = -1;

	if(l >=0 )
	{
		l %= (obor_profile_build == 3730 ? 7 : MAX_BLENDINGS) + 1;
	}
	if(paramCount<=4) screenmethod = drawmethod;
	else
	{
		screenmethod = plainmethod;
		screenmethod.alpha = l;
		screenmethod.transbg = 1;
	}

	spriteq_add_screen((int)value[0], (int)value[1], (int)value[2], s, &screenmethod, 0);

	return S_OK;

drawscreen_error:
	printf("Function requires a screen handle and 3 integer values, 5th integer value is optional: drawscreen(screen, int x, int y, int z, int lut)\n");
	return E_FAIL;
}

//getindexedvar(int index);
HRESULT openbor_getindexedvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ind;

	if(paramCount < 1 || max_indexed_vars<=0)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_Clear(*pretvar);

	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &ind)))
	{
		printf("Function requires 1 numberic value: getindexedvar(int index)\n");
		*pretvar = NULL;
		return E_FAIL;
	}

	if(ind<0 || ind>=max_indexed_vars) return S_OK;

	ScriptVariant_Copy(*pretvar, indexed_var_list+ind);

	return S_OK;
}

//setindexedvar(int index, var);
HRESULT openbor_setindexedvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ind;

	if(paramCount < 2 || max_indexed_vars<=0)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &ind)))
	{
		printf("Function's 1st argument must be a numberic value: setindexedvar(int index, var)\n");
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

	if(ind<0 || ind>=max_indexed_vars)
	{
		(*pretvar)->lVal = 0;
		return S_OK;
	}

	ScriptVariant_Copy(indexed_var_list+ind, varlist[1]);
	(*pretvar)->lVal = 1;

	return S_OK;
}

//getscriptvar(int index);
HRESULT openbor_getscriptvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ind;

	if(paramCount < 1 || max_script_vars<=0 || !pcurrentscript || !pcurrentscript->vars)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &ind)))
	{
		printf("Function requires 1 numberic value: getscriptvar(int index)\n");
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_Clear(*pretvar);

	if(ind<0 || ind>=max_script_vars) return S_OK;

	ScriptVariant_Copy(*pretvar, pcurrentscript->vars+ind);

	return S_OK;
}

//setscriptvar(int index, var);
HRESULT openbor_setscriptvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ind;

	if(paramCount < 2 || max_script_vars<=0 || !pcurrentscript || !pcurrentscript->vars)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &ind)))
	{
		printf("Function's 1st argument must be a numberic value: setscriptvar(int index, var)\n");
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

	if(ind<0 || ind>=max_script_vars)
	{
		(*pretvar)->lVal = 0;
		return S_OK;
	}

	ScriptVariant_Copy(pcurrentscript->vars+ind, varlist[1]);
	(*pretvar)->lVal = 1;

	return S_OK;
}

//getentityvar(entity, int index);
HRESULT openbor_getentityvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	ScriptVariant* arg = NULL;
	LONG ind;
	entity* ent;

	if(paramCount < 2 || max_entity_vars<=0 )
	{
		*pretvar = NULL;
		return E_FAIL;
	}


	arg = varlist[0];

	ScriptVariant_Clear(*pretvar);
	if(arg->vt == VT_EMPTY) ent= NULL;
	else if(arg->vt == VT_PTR) ent = (entity*)arg->ptrVal;
	else
	{
		printf("Function's 1st argument must be a valid entity handle value or empty value: getentityvar(entity, int index)\n");
		*pretvar = NULL;
		return E_FAIL;
	}
	if(!ent || !ent->entvars) return S_OK;

	if(FAILED(ScriptVariant_IntegerValue(varlist[1], &ind)))
	{
		printf("Function's 2nd argument must be a numberic value: getentityvar(entity, int index)\n");
		*pretvar = NULL;
		return E_FAIL;
	}

	if(ind<0 || ind>=max_entity_vars) return S_OK;

	ScriptVariant_Copy(*pretvar, ent->entvars+ind);

	return S_OK;
}

//setentityvar(int index, var);
HRESULT openbor_setentityvar(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	ScriptVariant* arg = NULL;
	LONG ind;
	entity* ent;

	if(paramCount < 3 || max_entity_vars<=0)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	arg = varlist[0];

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = 0;

	if(arg->vt == VT_EMPTY) ent = NULL;
	else if(arg->vt == VT_PTR)
		ent = (entity*)arg->ptrVal;
	else
	{
		printf("Function's 1st argument must be a valid entity handle value or empty value: setentityvar(entity, int index, var)\n");
		*pretvar = NULL;
		return E_FAIL;
	}
	if(!ent || !ent->entvars) return S_OK;

	if(FAILED(ScriptVariant_IntegerValue(varlist[1], &ind)))
	{
		printf("Function's 2nd argument must be a numberic value: setentityvar(entity, int index, var)\n");
		*pretvar = NULL;
		return E_FAIL;
	}

	if(ind<0 || ind>=max_entity_vars) return S_OK;

	ScriptVariant_Copy(ent->entvars+ind, varlist[2]);
	(*pretvar)->lVal = 1;

	return S_OK;
}

//strinfirst(char string, char search_string);
HRESULT openbor_strinfirst(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	char* tempstr = NULL;

	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_Clear(*pretvar);

	if(varlist[0]->vt!=VT_STR || varlist[1]->vt!=VT_STR)
	{
		printf("\n Error, strinfirst({string}, {search string}): Strinfirst must be passed valid {string} and {search string}. \n");
	}

	tempstr = strstr((char*)StrCache_Get(varlist[0]->strVal), (char*)StrCache_Get(varlist[1]->strVal));

	if (tempstr != NULL)
	{
		ScriptVariant_ChangeType(*pretvar, VT_STR);
		strcpy(StrCache_Get((*pretvar)->strVal), tempstr);
	}
	else
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = -1;
	}
	return S_OK;
}

//strinlast(char string, char search_string);
HRESULT openbor_strinlast(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	char* tempstr = NULL;

	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_Clear(*pretvar);

	if(varlist[0]->vt!=VT_STR || varlist[1]->vt!=VT_STR)
	{
		printf("\n Error, strinlast({string}, {search string}): Strinlast must be passed valid {string} and {search string}. \n");
	}

	tempstr = strrchr((char*)StrCache_Get(varlist[0]->strVal), varlist[1]->strVal);

	if (tempstr != NULL)
	{
		ScriptVariant_ChangeType(*pretvar, VT_STR);
		strcpy(StrCache_Get((*pretvar)->strVal), tempstr);
	}
	else
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = -1;
	}
	return S_OK;
}

//strleft(char string, int i);
HRESULT openbor_strleft(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	char tempstr[66] = {0};

	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}
	if(varlist[0]->vt!=VT_STR || varlist[1]->vt!=VT_INTEGER)
	{
		printf("\n Error, strleft({string}, {characters}): Invalid or missing parameter. Strleft must be passed valid {string} and number of {characters}.\n");
	}

	/* The originals copy and pad lVal bytes; keep the result inside the
	 * 66-byte buffer, with its terminator. */
	strncpy(tempstr, (char*)StrCache_Get(varlist[0]->strVal),
	        (size_t)varlist[1]->lVal < sizeof(tempstr) ? (size_t)varlist[1]->lVal : sizeof(tempstr) - 1);
	ScriptVariant_Clear(*pretvar);

	if (tempstr != NULL)
	{
		ScriptVariant_ChangeType(*pretvar, VT_STR);
		strcpy(StrCache_Get((*pretvar)->strVal),tempstr);
	}
	else
	{
		 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = -1;
	}

	return S_OK;
}

//strlength(char string);
HRESULT openbor_strlength(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	if(obor_profile_build < 3678 && paramCount < 1)
	{
		/* These builds fail without a message when no argument is given. */
		*pretvar = NULL;
		return E_FAIL;
	}
	if(obor_profile_build < 3678 && paramCount >= 1 && varlist[0]->vt != VT_STR)
	{
		/* These builds report the mistake and still measure whatever cache
		 * slot the argument's word names; only a live slot is read here. */
		const char *text = StrCache_GetIfPresent(varlist[0]->strVal);
		ScriptVariant_Clear(*pretvar);
		printf("Error, strlength({string}): Invalid or missing parameter. Strlength must be passed a valid {string}.\n");
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = text ? (LONG)strlen(text) : 0;
		return S_OK;
	}
	if(paramCount < 1 || varlist[0]->vt!=VT_STR) goto strlength_error;

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = strlen((char*)StrCache_Get(varlist[0]->strVal));
	return S_OK;

strlength_error:
	printf("Error, strlength({string}): Invalid or missing parameter. Strlength must be passed a valid {string}.\n");
	*pretvar = NULL;
	return E_FAIL;
}

//strwidth(char string, int font);
HRESULT openbor_strwidth(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ltemp;
	if(paramCount < 2 || varlist[0]->vt!=VT_STR || 
		FAILED(ScriptVariant_IntegerValue(varlist[1], &ltemp))) goto strwidth_error;

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = font_string_width((int)ltemp, (char*)StrCache_Get(varlist[0]->strVal));
	return S_OK;

strwidth_error:
	printf("Error, strwidth({string}, {font}): Invalid or missing parameter.\n");
	*pretvar = NULL;
	return E_FAIL;
}

//strright(char string, int i);
HRESULT openbor_strright(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	char* tempstr = NULL;

	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	if(varlist[0]->vt!=VT_STR || varlist[1]->vt!=VT_INTEGER)
	{
		printf("\n Error, strright({string}, {characters}): Invalid or missing parameter. Strright must be passed valid {string} and number of {characters}.\n");
	}

	ScriptVariant_Clear(*pretvar);
	tempstr = (char*)StrCache_Get(varlist[0]->strVal);

	if (tempstr != NULL || strlen(tempstr)>0)
	{
		ScriptVariant_ChangeType(*pretvar, VT_STR);
		strcpy(StrCache_Get((*pretvar)->strVal), &tempstr[varlist[1]->lVal]);
	}
	else
	{
		 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = -1;
	}

	return S_OK;
}

HRESULT openbor_getmodelproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int iArg;

	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	if(varlist[0]->vt!=VT_INTEGER || varlist[1]->vt!=VT_INTEGER)
	{
		printf("\n Error, getmodelproperty({model}, {property}): Invalid or missing parameter. Getmodelproperty must be passed valid {model} and {property} indexes.\n");
	}

	iArg = varlist[0]->lVal;

	switch (varlist[1]->lVal)
	{
		case 0:                                                    //Loaded?
		{
			ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			(*pretvar)->lVal = (LONG)model_cache[iArg].loadflag;
			break;
		}
		case 1:
		{
			ScriptVariant_ChangeType(*pretvar, VT_PTR);
			(*pretvar)->ptrVal = (VOID*)model_cache[iArg].model;
		}
		case 2:
		{
			ScriptVariant_ChangeType(*pretvar, VT_STR);
			strcpy(StrCache_Get((*pretvar)->strVal), model_cache[iArg].name);
			break;
		}
		case 3:
		{
			ScriptVariant_ChangeType(*pretvar, VT_STR);
			strcpy(StrCache_Get((*pretvar)->strVal), model_cache[iArg].path);
			break;
		}
		case 4:                                                    //Loaded?
		{
			ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			(*pretvar)->lVal = (LONG)model_cache[iArg].selectable;
			break;
		}
	}

	return S_OK;
}

HRESULT openbor_changemodelproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int iArg;
	LONG ltemp;

	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	if(varlist[0]->vt!=VT_INTEGER || varlist[1]->vt!=VT_INTEGER)
	{
		printf("\n Error, changemodelproperty({model}, {property}, {value}): Invalid or missing parameter. Changemodelproperty must be passed valid {model}, {property} and {value}.\n");
	}

	iArg = varlist[0]->lVal;

	switch (varlist[1]->lVal)
	{
		case 0:                                                    //Loaded?
		{
			/*
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
				model_cache[iArg].loadflag = (int)ltemp;
			else (*pretvar)->lVal = (LONG)0;
			break;
			*/
		}
		case 1:
		{
			/*
			if(varlist[2]->vt != VT_STR)
			{
				printf("You must give a string value for {value}.\n");
				goto changeentityproperty_error;
			}
			strcpy(model_cache[iArg].model, (char*)StrCache_Get(varlist[2]->strVal));
			(*pretvar)->lVal = (LONG)1;
			break;
			*/
		}
		case 2:
		{
			/*
			if(varlist[2]->vt != VT_STR)
			{
				printf("You must give a string value for {value}.\n");
				goto changeentityproperty_error;
			}
			strcpy(model_cache[iArg].name, (char*)StrCache_Get(varlist[2]->strVal));
			(*pretvar)->lVal = (LONG)1;
			break;
			*/
		}
		case 3:
		{
			/*
			if(varlist[2]->vt != VT_STR)
			{
				printf("You must give a string value for {value}.\n");
				goto changeentityproperty_error;
			}
			strcpy(model_cache[iArg].path, (char*)StrCache_Get(varlist[2]->strVal));
			(*pretvar)->lVal = (LONG)1;
			break;
			*/
		}
		case 4:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
				model_cache[iArg].selectable = (int)ltemp;
			else (*pretvar)->lVal = (LONG)0;
			break;
		}
	}

	return S_OK;
}

// ===== getentityproperty =====
enum entityproperty_enum {
_ep_a,
_ep_aggression,
_ep_aiattack,
_ep_aiflag,
_ep_aimove,
_ep_alpha,
_ep_animal,
_ep_animating,
_ep_animation,
_ep_animationid,
_ep_animheight,
_ep_animhits,
_ep_animnum,
_ep_animpos,
_ep_animvalid,
_ep_antigrab,
_ep_antigravity,
_ep_attack,
_ep_attackid,
_ep_attacking,
_ep_attackthrottle,
_ep_attackthrottletime,
_ep_autokill,
_ep_base,
_ep_bbox,
_ep_blink,
_ep_blockback,
_ep_blockodds,
_ep_blockpain,
_ep_boss,
_ep_bounce,
_ep_bound,
_ep_candamage,
_ep_chargerate,
_ep_colourmap,
_ep_colourtable,
_ep_combostep,
_ep_combotime,
_ep_damage_on_landing,
_ep_dead,
_ep_defaultmodel,
_ep_defaultname,
_ep_defense,
_ep_detect,
_ep_direction,
_ep_dot,
_ep_dropframe,
_ep_edelay,
_ep_energycost,
_ep_escapecount,
_ep_escapehits,
_ep_exists,
_ep_falldie,
_ep_flash,
_ep_freezetime,
_ep_frozen,
_ep_gfxshadow,
_ep_grabbing,
_ep_grabforce,
_ep_guardpoints,
_ep_health,
_ep_height,
_ep_hitbyid,
_ep_hmapl,
_ep_hmapu,
_ep_hostile,
_ep_icon,
_ep_iconposition,
_ep_invincible,
_ep_invinctime,
_ep_jugglepoints,
_ep_jumpheight,
_ep_knockdowncount,
_ep_komap,
_ep_landframe,
_ep_lifeposition,
_ep_lifespancountdown,
_ep_link,
_ep_map,
_ep_mapcount,
_ep_mapdefault,
_ep_maps,
_ep_maptime,
_ep_maxguardpoints,
_ep_maxhealth,
_ep_maxjugglepoints,
_ep_maxmp,
_ep_model,
_ep_mp,
_ep_mpdroprate,
_ep_mprate,
_ep_mpset,
_ep_mpstable,
_ep_mpstableval,
_ep_name,
_ep_nameposition,
_ep_nextanim,
_ep_nextthink,
_ep_no_adjust_base,
_ep_noaicontrol,
_ep_nodieblink,
_ep_nodrop,
_ep_nograb,
_ep_nolife,
_ep_nopain,
_ep_offense,
_ep_opponent,
_ep_owner,
_ep_pain_time,
_ep_parent,
_ep_path,
_ep_pathfindstep,
_ep_playerindex,
_ep_position,
_ep_projectile,
_ep_projectilehit,
_ep_range,
_ep_releasetime,
_ep_running,
_ep_rush_count,
_ep_rush_tally,
_ep_rush_time,
_ep_score,
_ep_scroll,
_ep_seal,
_ep_sealtime,
_ep_setlayer,
_ep_spawntype,
_ep_speed,
_ep_sprite,
_ep_spritea,
_ep_stalltime,
_ep_stats,
_ep_staydown,
_ep_staydownatk,
_ep_stealth,
_ep_subentity,
_ep_subject_to_gravity,
_ep_subject_to_hole,
_ep_subject_to_maxz,
_ep_subject_to_minz,
_ep_subject_to_obstacle,
_ep_subject_to_platform,
_ep_subject_to_screen,
_ep_subject_to_wall,
_ep_subtype,
_ep_takeaction,
_ep_think,
_ep_thold,
_ep_throwdamage,
_ep_throwdist,
_ep_throwframewait,
_ep_throwheight,
_ep_tosstime,
_ep_tossv,
_ep_trymove,
_ep_type,
_ep_velocity,
_ep_vulnerable,
_ep_weapent,
_ep_weapon,
_ep_x,
_ep_xdir,
_ep_z,
_ep_zdir,
_ep_the_end,
};

// arranged list, for searching
static const char* eplist[] = {
"a",
"aggression",
"aiattack",
"aiflag",
"aimove",
"alpha",
"animal",
"animating",
"animation",
"animationid",
"animheight",
"animhits",
"animnum",
"animpos",
"animvalid",
"antigrab",
"antigravity",
"attack",
"attackid",
"attacking",
"attackthrottle",
"attackthrottletime",
"autokill",
"base",
"bbox",
"blink",
"blockback",
"blockodds",
"blockpain",
"boss",
"bounce",
"bound",
"candamage",
"chargerate",
"colourmap",
"colourtable",
"combostep",
"combotime",
"damage_on_landing",
"dead",
"defaultmodel",
"defaultname",
"defense",
"detect",
"direction",
"dot",
"dropframe",
"edelay",
"energycost",
"escapecount",
"escapehits",
"exists",
"falldie",
"flash",
"freezetime",
"frozen",
"gfxshadow",
"grabbing",
"grabforce",
"guardpoints",
"health",
"height",
"hitbyid",
"hmapl",
"hmapu",
"hostile",
"icon",
"iconposition",
"invincible",
"invinctime",
"jugglepoints",
"jumpheight",
"knockdowncount",
"komap",
"landframe",
"lifeposition",
"lifespancountdown",
"link",
"map",
"mapcount",
"mapdefault",
"maps",
"maptime",
"maxguardpoints",
"maxhealth",
"maxjugglepoints",
"maxmp",
"model",
"mp",
"mpdroprate",
"mprate",
"mpset",
"mpstable",
"mpstableval",
"name",
"nameposition",
"nextanim",
"nextthink",
"no_adjust_base",
"noaicontrol",
"nodieblink",
"nodrop",
"nograb",
"nolife",
"nopain",
"offense",
"opponent",
"owner",
"pain_time",
"parent",
"path",
"pathfindstep",
"playerindex",
"position",
"projectile",
"projectilehit",
"range",
"releasetime",
"running",
"rush_count",
"rush_tally",
"rush_time",
"score",
"scroll",
"seal",
"sealtime",
"setlayer",
"spawntype",
"speed",
"sprite",
"spritea",
"stalltime",
"stats",
"staydown",
"staydownatk",
"stealth",
"subentity",
"subject_to_gravity",
"subject_to_hole",
"subject_to_maxz",
"subject_to_minz",
"subject_to_obstacle",
"subject_to_platform",
"subject_to_screen",
"subject_to_wall",
"subtype",
"takeaction",
"think",
"thold",
"throwdamage",
"throwdist",
"throwframewait",
"throwheight",
"tosstime",
"tossv",
"trymove",
"type",
"velocity",
"vulnerable",
"weapent",
"weapon",
"x",
"xdir",
"z",
"zdir",
};

enum aiflag_enum {
	_ep_aiflag_animating,
	_ep_aiflag_attacking,
	_ep_aiflag_autokill,
	_ep_aiflag_blink,
	_ep_aiflag_blocking,
	_ep_aiflag_charging,
	_ep_aiflag_dead,
	_ep_aiflag_drop,
	_ep_aiflag_falling,
	_ep_aiflag_freezetime,
	_ep_aiflag_frozen,
	_ep_aiflag_getting,
	_ep_aiflag_idling,
	_ep_aiflag_inpain,
	_ep_aiflag_invincible,
	_ep_aiflag_jumpid,
	_ep_aiflag_jumping,
	_ep_aiflag_pain_time,
	_ep_aiflag_projectile,
	_ep_aiflag_running,
	_ep_aiflag_toexplode,
	_ep_aiflag_turning,
	_ep_aiflag_walking,
	_ep_aiflag_the_end,
};


static const char* eplist_aiflag[] = {
	"animating",
	"attacking",
	"autokill",
	"blink",
	"blocking",
	"charging",
	"dead",
	"drop",
	"falling",
	"freezetime",
	"frozen",
	"getting",
	"idling",
	"inpain",
	"invincible",
	"jumpid",
	"jumping",
	"pain_time",
	"projectile",
	"running",
	"toexplode",
	"turning",
	"walking",
};

enum gep_attack_enum {
	_gep_attack_blast,
	_gep_attack_blockflash,
	_gep_attack_blocksound,
	_gep_attack_coords,
	_gep_attack_counterattack,
	_gep_attack_direction,
	_gep_attack_dol,
	_gep_attack_dot,
	_gep_attack_dotforce,
	_gep_attack_dotindex,
	_gep_attack_dotrate,
	_gep_attack_dottime,
	_gep_attack_drop,
	_gep_attack_dropv,
	_gep_attack_force,
	_gep_attack_forcemap,
	_gep_attack_freeze,
	_gep_attack_freezetime,
	_gep_attack_grab,
	_gep_attack_grabdistance,
	_gep_attack_guardcost,
	_gep_attack_hitflash,
	_gep_attack_hitsound,
	_gep_attack_jugglecost,
	_gep_attack_maptime,
	_gep_attack_noblock,
	_gep_attack_noflash,
	_gep_attack_nokill,
	_gep_attack_nopain,
	_gep_attack_otg,
	_gep_attack_pause,
	_gep_attack_seal,
	_gep_attack_sealtime,
	_gep_attack_staydown,
	_gep_attack_steal,
	_gep_attack_type,
	_gep_attack_the_end,
};

enum _gep_defense_enum {
    _gep_defense_blockpower,
    _gep_defense_blockratio,
    _gep_defense_blockthreshold,
    _gep_defense_blocktype,
    _gep_defense_factor,
    _gep_defense_knockdown,
	_gep_defense_pain,
	_gep_defense_the_end,
};

enum gep_dot_enum {
	_gep_dot_force,
	_gep_dot_mode,
	_gep_dot_owner,
	_gep_dot_rate,
	_gep_dot_time,
	_gep_dot_type,
	_gep_dot_the_end,
};

enum gep_edelay_enum {
	_gep_edelay_cap_max,
	_gep_edelay_cap_min,
	_gep_edelay_factor,
	_gep_edelay_mode,
	_gep_edelay_range_max,
	_gep_edelay_range_min,
	_gep_edelay_the_end,
};

enum gep_energycost_enum {
    _gep_energycost_cost,
    _gep_energycost_disable,
    _gep_energycost_mponly,
    _gep_energycost_the_end,
};

enum gep_flash_enum {
    _gep_flash_block,
    _gep_flash_def,
    _gep_flash_noattack,
    _gep_flash_the_end,
};

enum gep_icon_enum {
    _gep_icon_def,
    _gep_icon_die,
    _gep_icon_get,
    _gep_icon_mphigh,
    _gep_icon_mplow,
    _gep_icon_mpmed,
    _gep_icon_pain,
    _gep_icon_weapon,
    _gep_icon_x,
    _gep_icon_y,
    _gep_icon_the_end,
};

enum _gep_knockdowncount_enum {
    _gep_knockdowncount_current,
    _gep_knockdowncount_max,
    _gep_knockdowncount_time,
    _gep_knockdowncount_the_end,
};

enum gep_landframe_enum {
    _gep_landframe_ent,
    _gep_landframe_frame,
    _gep_landframe_the_end,
};

enum gep_maps_enum {
    _gep_maps_count,
    _gep_maps_current,
    _gep_maps_default,
    _gep_maps_dying,
    _gep_maps_dying_critical,
    _gep_maps_dying_low,
    _gep_maps_frozen,
    _gep_maps_hide_end,
    _gep_maps_hide_start,
    _gep_maps_ko,
    _gep_maps_kotype,
    _gep_maps_table,
    _gep_maps_time,
    _gep_maps_the_end,
};

enum gep_range_enum {
    _gep_range_amax,
    _gep_range_amin,
    _gep_range_bmax,
    _gep_range_bmin,
    _gep_range_xmax,
    _gep_range_xmin,
    _gep_range_zmax,
    _gep_range_zmin,
    _gep_range_the_end,
};

enum gep_running_enum {
	_gep_running_jumpx,
	_gep_running_jumpy,
	_gep_running_land,
	_gep_running_movez,
	_gep_running_speed,
	_gep_running_the_end,
};

enum gep_spritea_enum {
    _gep_spritea_centerx,
    _gep_spritea_centery,
    _gep_spritea_file,
    _gep_spritea_offsetx,
    _gep_spritea_offsety,
    _gep_spritea_sprite,
    _gep_spritea_the_end,
};

enum gep_staydown_enum {
    _gep_staydown_rise,
    _gep_staydown_riseattack,
    _gep_staydown_riseattack_stall,
    _gep_staydown_the_end,
};

/* Keep compiled constants and dynamic names in the logical build's domain. */
static int obor_entity_property_legacy(int property, int changing, int lookup)
{
    static const int reading[] = {
        _ep_a, _ep_aggression, _ep_aiattack, _ep_aiflag, _ep_aimove,
        _ep_alpha, _ep_animal, _ep_animating, _ep_animation, _ep_animationid,
        _ep_animheight, _ep_animhits, _ep_animnum, _ep_animpos, _ep_animvalid,
        _ep_antigrab, _ep_antigravity, _ep_attack, _ep_attacking, _ep_attackid,
        _ep_autokill, _ep_base, _ep_bbox, _ep_blink, _ep_blockback,
        _ep_blockodds, _ep_blockpain, _ep_boss, _ep_bounce, _ep_candamage,
        _ep_chargerate, _ep_colourmap, _ep_colourtable, _ep_damage_on_landing, _ep_dead,
        _ep_defaultmodel, _ep_defaultname, _ep_defense, _ep_detect, _ep_direction,
        _ep_dot, _ep_dropframe, _ep_edelay, _ep_energycost, _ep_escapecount,
        _ep_escapehits, _ep_exists, _ep_falldie, _ep_flash, _ep_freezetime,
        _ep_frozen, _ep_gfxshadow, _ep_grabbing, _ep_grabforce, _ep_guardpoints,
        _ep_health, _ep_height, _ep_hitbyid, _ep_hmapl, _ep_hmapu,
        _ep_hostile, _ep_icon, _ep_invincible, _ep_invinctime, _ep_jugglepoints,
        _ep_knockdowncount, _ep_komap, _ep_landframe, _ep_lifespancountdown, _ep_link,
        _ep_map, _ep_mapcount, _ep_mapdefault, _ep_maps, _ep_maxguardpoints,
        _ep_maxhealth, _ep_maxjugglepoints, _ep_maxmp, _ep_model, _ep_mp,
        _ep_mpdroprate, _ep_mprate, _ep_mpstable, _ep_mpstableval, _ep_name,
        _ep_nextanim, _ep_nextthink, _ep_no_adjust_base, _ep_noaicontrol, _ep_nodieblink,
        _ep_nodrop, _ep_nograb, _ep_nolife, _ep_nopain, _ep_offense,
        _ep_opponent, _ep_owner, _ep_pain_time, _ep_parent, _ep_path,
        _ep_pathfindstep, _ep_playerindex, _ep_projectile, _ep_projectilehit, _ep_range,
        _ep_running, _ep_rush_count, _ep_rush_tally, _ep_rush_time, _ep_score,
        _ep_scroll, _ep_seal, _ep_sealtime, _ep_setlayer, _ep_spawntype,
        _ep_speed, _ep_sprite, _ep_spritea, _ep_stalltime, _ep_stats,
        _ep_staydown, _ep_stealth, _ep_subentity, _ep_subject_to_gravity, _ep_subject_to_hole,
        _ep_subject_to_maxz, _ep_subject_to_minz, _ep_subject_to_obstacle, _ep_subject_to_platform, _ep_subject_to_screen,
        _ep_subject_to_wall, _ep_subtype, _ep_thold, _ep_throwdamage, _ep_throwdist,
        _ep_throwframewait, _ep_throwheight, _ep_tosstime, _ep_tossv, _ep_type,
        _ep_vulnerable, _ep_weapent, _ep_x, _ep_xdir, _ep_z,
        _ep_zdir
    };
    static const int writing[] = {
        _ep_aggression, _ep_aiattack, _ep_aiflag, _ep_aimove, _ep_alpha,
        _ep_animation, _ep_animhits, _ep_animpos, _ep_antigrab, _ep_antigravity,
        _ep_attacking, _ep_attackid, _ep_autokill, _ep_base, _ep_blink,
        _ep_blockback, _ep_blockodds, _ep_blockpain, _ep_boss, _ep_bounce,
        _ep_candamage, _ep_combostep, _ep_colourmap, _ep_damage_on_landing, _ep_dead,
        _ep_defaultname, _ep_defense, _ep_detect, _ep_direction, _ep_dot,
        _ep_edelay, _ep_energycost, _ep_escapecount, _ep_escapehits, _ep_falldie,
        _ep_freezetime, _ep_frozen, _ep_gfxshadow, _ep_grabforce, _ep_guardpoints,
        _ep_health, _ep_hitbyid, _ep_hmapl, _ep_hmapu, _ep_hostile,
        _ep_iconposition, _ep_invincible, _ep_invinctime, _ep_jugglepoints, _ep_knockdowncount,
        _ep_komap, _ep_lifeposition, _ep_lifespancountdown, _ep_map, _ep_maptime,
        _ep_maxguardpoints, _ep_maxhealth, _ep_maxjugglepoints, _ep_maxmp, _ep_model,
        _ep_mp, _ep_mpset, _ep_name, _ep_nameposition, _ep_nextanim,
        _ep_nextthink, _ep_no_adjust_base, _ep_noaicontrol, _ep_nodieblink, _ep_nodrop,
        _ep_nograb, _ep_nolife, _ep_nopain, _ep_offense, _ep_opponent,
        _ep_owner, _ep_pain_time, _ep_parent, _ep_pathfindstep, _ep_position,
        _ep_projectile, _ep_projectilehit, _ep_running, _ep_rush_count, _ep_rush_tally,
        _ep_rush_time, _ep_score, _ep_scroll, _ep_seal, _ep_sealtime,
        _ep_setlayer, _ep_speed, _ep_spritea, _ep_stalltime, _ep_stats,
        _ep_staydown, _ep_staydownatk, _ep_stealth, _ep_subentity, _ep_subject_to_gravity,
        _ep_subject_to_hole, _ep_subject_to_maxz, _ep_subject_to_minz, _ep_subject_to_obstacle, _ep_subject_to_platform,
        _ep_subject_to_screen, _ep_subject_to_wall, _ep_takeaction, _ep_think, _ep_thold,
        _ep_throwdamage, _ep_throwdist, _ep_throwframewait, _ep_throwheight, _ep_tosstime,
        _ep_trymove, _ep_type, _ep_velocity, _ep_weapon
    };
    const int *table = changing ? writing : reading;
    int count = changing ? (int)(sizeof(writing) / sizeof(*writing)) :
                           (int)(sizeof(reading) / sizeof(*reading));
    int i, logical = 0;
    if(property < 0) return _ep_the_end;
    for(i = 0; i < count; ++i)
    {
        int native = table[i];
        if(obor_profile_build < 3502 && native == _ep_boss) continue;
        if(obor_profile_build < 3522 && native == _ep_pathfindstep) continue;
        if(obor_profile_build < 3588 && native == _ep_vulnerable) continue;
        if(!changing && obor_profile_build < 3596 &&
           (native == _ep_candamage || native == _ep_hostile || native == _ep_projectilehit)) continue;
        if(logical++ == property)
        {
            if(changing && lookup && obor_profile_build < 3599)
            {
                if(native == _ep_escapecount) return _ep_escapehits;
                if(native == _ep_escapehits) return _ep_escapecount;
            }
            return native;
        }
    }
    return _ep_the_end;
}

static uint32_t obor_entity_type_reserved(void)
{
    return obor_profile_build < 3608 ? UINT32_C(0x80000000) : (uint32_t)TYPE_RESERVED;
}

static int obor_entity_aiflag_native(int property)
{
    if((unsigned)property >= (unsigned)_ep_aiflag_the_end) return _ep_aiflag_the_end;
    if(obor_profile_build < 3632)
    {
        if(property >= _ep_aiflag_freezetime) ++property;
        if(property >= _ep_aiflag_pain_time) ++property;
    }
    return property < _ep_aiflag_the_end ? property : _ep_aiflag_the_end;
}

static int obor_entity_property_native(int property)
{
    if((unsigned)property >= (unsigned)_ep_the_end) return _ep_the_end;
    if(obor_profile_build < 3685 && property >= _ep_attackthrottle) property += 2;
    if(obor_profile_build < 3638 && property >= _ep_bound) ++property;
    if(obor_profile_build < 3677 && property >= _ep_combotime) ++property;
    if(obor_profile_build < 3727 && property >= _ep_jumpheight) ++property;
    if(obor_profile_build < 3728 && property >= _ep_releasetime) ++property;
    return property < _ep_the_end ? property : _ep_the_end;
}

static int obor_entity_property_logical(int property)
{
    int logical = property;
    if((unsigned)property >= (unsigned)_ep_the_end) return -1;
    if(obor_profile_build < 3685)
    {
        if(property == _ep_attackthrottle || property == _ep_attackthrottletime) return -1;
        if(property > _ep_attackthrottletime) logical -= 2;
    }
    if(obor_profile_build < 3638)
    {
        if(property == _ep_bound) return -1;
        if(property > _ep_bound) --logical;
    }
    if(obor_profile_build < 3677)
    {
        if(property == _ep_combotime) return -1;
        if(property > _ep_combotime) --logical;
    }
    if(obor_profile_build < 3727)
    {
        if(property == _ep_jumpheight) return -1;
        if(property > _ep_jumpheight) --logical;
    }
    if(obor_profile_build < 3728)
    {
        if(property == _ep_releasetime) return -1;
        if(property > _ep_releasetime) --logical;
    }
    return logical;
}

static int obor_entity_get_property_native(int property)
{
    if(obor_profile_build < 3632) return obor_entity_property_legacy(property, 0, 0);
    property = obor_entity_property_native(property);
    if(obor_profile_build < 3677 && property == _ep_combostep) return _ep_the_end;
    return property;
}

static int obor_entity_set_property_native(int property)
{
    if(obor_profile_build < 3632) return obor_entity_property_legacy(property, 1, 0);
    property = obor_entity_property_native(property);
    if(obor_profile_build < 3704 && property == _ep_playerindex) return _ep_the_end;
    return property;
}

static int obor_map_entity_property(ScriptVariant *property, int changing)
{
    int native, logical;
    if(property->vt != VT_STR) return 1;
    if(obor_profile_build < 3632)
    {
        const char *names[_ep_the_end];
        int i, count = 0;
        for(i = 0; (native = obor_entity_property_legacy(i, changing, 1)) != _ep_the_end; ++i)
            names[count++] = eplist[native];
        logical = searchList(names, (char*)StrCache_Get(property->strVal), count);
    }
    else
    {
        native = searchList(eplist, (char*)StrCache_Get(property->strVal), _ep_the_end);
        logical = obor_entity_property_logical(native);
    }
    if(logical < 0) return 0;
    ScriptVariant_ChangeType(property, VT_INTEGER);
    property->lVal = logical;
    return 1;
}

void mapstrings_getentityproperty(ScriptVariant** varlist, int paramCount)
{
	char* propname;
	int prop;
    int native_property;

    static const char* proplist_attack[] = {
		"blast",
		"blockflash",
		"blocksound",
		"coords",
		"counterattack",
		"direction",
		"dol",
		"dot",
		"dotforce",
		"dotindex",
		"dotrate",
		"dottime",
		"drop",
		"dropv",
		"force",
		"forcemap",
		"freeze",
		"freezetime",
		"grab",
		"grabdistance",
		"guardcost",
		"hitflash",
		"hitsound",
		"jugglecost",
		"maptime",
		"noblock",
		"noflash",
		"nokill",
		"nopain",
		"otg",
		"pause",
		"seal",
		"sealtime",
		"staydown",
		"steal",
		"type",
	};

	static const char* proplist_defense[] = {
		"blockpower",
		"blockratio",
		"blockthreshold",
		"blocktype",
		"factor",
		"knockdown",
		"pain",
	};

    static const char* proplist_dot[] = {
		"force",
		"mode",
		"owner",
		"rate",
		"time",
		"type",
	};

    static const char* proplist_edelay[] = {
		"cap_max",
		"cap_min",
		"factor",
		"mode",
		"range_max",
		"range_min",
	};

    static const char* proplist_energycost[] = {
		"cost",
		"disable",
		"mponly",
	};

    static const char* proplist_flash[] = {
        "block",
        "default",
        "noattack",
    };

    static const char* proplist_icon[] = {
        "default",
        "die",
        "get",
        "mphigh",
        "mplow",
        "mpmed",
        "pain",
        "weapon",
        "x",
        "y",
    };

    static const char* proplist_knockdowncount[] = {
        "current",
        "max",
        "time",
    };

    static const char* proplist_landframe[] = {
        "ent",
        "frame",
	};

    static const char* proplist_maps[] = {
        "count",
        "current",
        "default",
        "dying",
        "dying_critical",
        "dying_low",
        "frozen",
        "hide_end",
        "hide_start",
        "ko",
        "kotype",
        "table",
        "time",
    };

	static const char* proplist_range[] = {
		"amax",
		"amin",
		"bmax",
		"bmin",
		"xmax",
		"xmin",
		"zmax",
		"zmin",
	};

	static const char* proplist_running[] = {
		"jumpx",
		"jumpy",
		"land",
		"movez",
		"speed",
	};

    static const char* proplist_spritea[] = {
        "centerx",
        "centery",
        "file",
        "offsetx",
        "offsety",
        "sprite",
	};

    static const char* proplist_staydown[] = {
        "rise",
        "riseattack",
        "riseattack_stall",
    };

	if(paramCount < 2) return;

	// map entity properties
	if(!obor_map_entity_property(varlist[1], 0))
        printf("Property name '%s' is not supported by function getentityproperty.\n", (char*)StrCache_Get(varlist[1]->strVal));
    native_property = varlist[1]->vt == VT_INTEGER ?
        obor_entity_get_property_native(varlist[1]->lVal) : _ep_the_end;

	if(paramCount < 3) return;

	// map subproperties of aiflag property
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_aiflag))
	{
		MAPSTRINGS(varlist[2], eplist_aiflag, _ep_aiflag_the_end,
			"'%s' is not a known subproperty of 'aiflag'.\n");
	}

	// map subproperties of Attack
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_attack))
	{
		MAPSTRINGS(varlist[2], proplist_attack, _gep_attack_the_end,
			"Property name '%s' is not a known subproperty of 'attack'.\n");
	}

	// map subproperties of defense property
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_defense))
	{
		if(paramCount >= 4 && varlist[3])
		{
			MAPSTRINGS(varlist[3], proplist_defense, _gep_defense_the_end,
				"'%s' is not a known subproperty of 'defense'.\n");
		}
	}

    // map subproperties of DOT
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_dot))
	{
		MAPSTRINGS(varlist[2], proplist_dot, _gep_dot_the_end,
			"Property name '%s' is not a known subproperty of 'dot'.\n");
	}

    // map subproperties of Edelay property
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_edelay))
	{
		MAPSTRINGS(varlist[2], proplist_edelay, _gep_edelay_the_end,
			"'%s' is not a known subproperty of 'edelay'.\n");
	}

	// map subproperties of Energycost
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_energycost))
	{
		MAPSTRINGS(varlist[2], proplist_energycost, _gep_energycost_the_end,
			"Property name '%s' is not a known subproperty of 'energycost'.\n");
	}

	// map subproperties of Flash
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_flash))
	{
		MAPSTRINGS(varlist[2], proplist_flash, _gep_flash_the_end,
			"Property name '%s' is not a known subproperty of 'flash'.\n");
	}

    // map subproperties of Icon
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_icon))
	{
		MAPSTRINGS(varlist[2], proplist_icon, _gep_icon_the_end,
			"Property name '%s' is not a known subproperty of 'icon'.\n");
	}

	// map subproperties of Knockdowncount
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_knockdowncount))
	{
		MAPSTRINGS(varlist[2], proplist_knockdowncount, _gep_knockdowncount_the_end,
			"Property name '%s' is not a known subproperty of 'knockdowncount'.\n");
	}

	// map subproperties of Landframe
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_landframe))
	{
		MAPSTRINGS(varlist[2], proplist_landframe, _gep_landframe_the_end,
			"Property name '%s' is not a known subproperty of 'landframe'.\n");
	}

	// map subproperties of Maps
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_maps))
	{
		MAPSTRINGS(varlist[2], proplist_maps, _gep_maps_the_end,
			"Property name '%s' is not a known subproperty of 'maps'.\n");
	}

	// map subproperties of Range
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_range))
	{
		MAPSTRINGS(varlist[2], proplist_range, _gep_range_the_end,
			"Property name '%s' is not a known subproperty of 'range'.\n");
	}

	// map subproperties of Running
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_running))
	{
		MAPSTRINGS(varlist[2], proplist_running, _gep_running_the_end,
			"Property name '%s' is not a known subproperty of 'running'.\n");
	}

	// map subproperties of Spritea
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_spritea))
	{
		MAPSTRINGS(varlist[2], proplist_spritea, _gep_spritea_the_end,
			"Property name '%s' is not a known subproperty of 'spritea'.\n");
	}

	// map subproperties of Staydown
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_staydown))
	{
		MAPSTRINGS(varlist[2], proplist_staydown, sizeof(proplist_staydown) / sizeof(*proplist_staydown),
			"Property name '%s' is not a known subproperty of 'staydown'.\n");
	}
}

extern int sprite_map_max_items;
extern unsigned int sprites_loaded;

//getentityproperty(pentity, propname);
#include "anybor_resources.h"

static int obor_script_sprite_name_readable(const char *name, size_t limit)
{
    size_t capacity;
    if(!name || !obor_allocation_query(name, NULL, &capacity)) return 0;
    if(capacity > limit + 1) capacity = limit + 1;
    return memchr(name, 0, capacity) != NULL;
}

static int obor_script_sprite_name_store(char *destination, int key)
{
    const char *source = StrCache_GetIfPresent(key);
    size_t capacity, length;
    if(!source || !destination ||
       !obor_allocation_query(destination, NULL, &capacity)) return 0;
    length = strlen(source);
    if(length >= capacity) return 0;
    memmove(destination, source, length + 1);
    return 1;
}

HRESULT openbor_getentityproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar) return E_FAIL;
    if(paramCount >= 2 && (!*pretvar || !varlist || !varlist[0] || !varlist[1] ||
        (paramCount >= 3 && !varlist[2] &&
         !((varlist[1]->vt == VT_INTEGER && varlist[1]->lVal >= 0 &&
            varlist[1]->lVal < _ep_the_end && obor_entity_get_property_native(varlist[1]->lVal) == _ep_defense) ||
           (varlist[1]->vt == VT_STR && StrCache_GetIfPresent(varlist[1]->strVal) &&
            !stricmp(StrCache_GetIfPresent(varlist[1]->strVal), "defense"))))))
        { *pretvar = NULL; return E_FAIL; }

	entity* ent			= NULL;
	char* tempstr		= NULL;
	ScriptVariant* arg	= NULL;
	ScriptVariant* arg1	= NULL;
	s_sprite* spr;
	s_attack* attack;
	LONG ltemp, ltemp2;
	int i				= 0;
	int propind ;
	int tempint			= 0;
	short *coords;

	if(paramCount < 2)  {
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_Clear(*pretvar);
	mapstrings_getentityproperty(varlist, paramCount);

	arg = varlist[0];
	if(arg->vt != VT_PTR && arg->vt != VT_EMPTY)
	{
		printf("Function getentityproperty must have a valid entity handle.\n");
		*pretvar = NULL;
		return E_FAIL;
	}
	ent = (entity*)arg->ptrVal; //retrieve the entity
	if(!ent) return S_OK;

	arg = varlist[1];
	if(arg->vt!=VT_INTEGER)
	{
		printf("Function getentityproperty must have a string property name.\n");
	}

	propind = obor_entity_get_property_native(arg->lVal);

	switch(propind)
	{
    case _ep_a:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->a;
		break;
	}
	case _ep_aggression:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.aggression;
		break;
	}
	case _ep_aiattack:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.aiattack;
		break;
	}
	case _ep_aiflag:
	{
		if(paramCount<3) break;
		arg = varlist[2];
		if(arg->vt != VT_INTEGER)
		{
			printf("You must give a string name for aiflag.\n");
			return E_FAIL;
		}
		ltemp = arg->lVal;
		switch(ltemp)
		{
		case _ep_aiflag_dead:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->dead;
			 break;
		}
		case _ep_aiflag_jumpid:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->jumpid;
			 break;
		}
		case _ep_aiflag_jumping:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->jumping;
			 break;
		}
		case _ep_aiflag_idling:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->idling;
			 break;
		}
		case _ep_aiflag_drop:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->drop;
			 break;
		}
		case _ep_aiflag_attacking:
		{
			ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			(*pretvar)->lVal = (LONG)ent->attacking;
			break;
		}
		case _ep_aiflag_getting:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->getting;
			 break;
		}
		case _ep_aiflag_turning:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->turning;
			 break;
		}
		case _ep_aiflag_charging:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->charging;
			 break;
		}
		case _ep_aiflag_blocking:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->blocking;
			 break;
		}
		case _ep_aiflag_falling:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->falling;
			 break;
		}
		case _ep_aiflag_running:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->running;
			 break;
		}
		case _ep_aiflag_inpain:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->inpain;
			 break;
		} 
		case _ep_aiflag_pain_time:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->pain_time;
			 break;
		}
		case _ep_aiflag_projectile:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->projectile;
			 break;
		}
		case _ep_aiflag_frozen:
		{
			ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			(*pretvar)->lVal = (LONG)ent->frozen;
			break;
		}
		case _ep_aiflag_freezetime:
		{
			ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			(*pretvar)->lVal = (LONG)ent->freezetime;
			break;
		}
		case _ep_aiflag_toexplode:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->toexplode;
			 break;
		}
		case _ep_aiflag_animating:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->animating;
			 break;
		}
		case _ep_aiflag_blink:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->blink;
			 break;
		}
		case _ep_aiflag_invincible:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->invincible;
			 break;
		}
		case _ep_aiflag_autokill:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->autokill;
			 break;
		}
		case _ep_aiflag_walking:
		{
			 ScriptVariant_Clear(*pretvar); // depracated, just don't let it crash
			 break;
		}
		default:
			ScriptVariant_Clear(*pretvar);
			return E_FAIL;
		}
		break;
	}
	case _ep_aimove:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.aimove;
		break;
	}
    case _ep_alpha:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.alpha;
		break;
	}
    case _ep_animal:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.animal;
		break;
	}
	case _ep_animating:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->animating;
		break;
	}
	case _ep_animation:
	{
		ScriptVariant_ChangeType(*pretvar, VT_PTR);
		(*pretvar)->ptrVal = (VOID*)ent->animation;
		break;
	}

	/*
	case _gep_animationid: See animnum.
	*/

	case _ep_animheight:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->animation->height;
		break;
	}
	case _ep_animhits:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->animation->animhits;
		break;
	}
	case _ep_animnum:
	case _ep_animationid:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->animnum;
		break;
	}
	case _ep_animpos:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->animpos;
		break;
	}
	case _ep_animvalid:
	{
		ltemp = 0;
		if(paramCount == 3)
		{
			arg = varlist[2];
			if(FAILED(ScriptVariant_IntegerValue(arg, &ltemp)))
			ltemp = (LONG)0;
		}
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)validanim(ent, ltemp);
		break;
	}
	case _ep_antigrab:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->modeldata.antigrab;
		break;
	}
	case _ep_antigravity:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->antigravity;
		break;
	}
	case _ep_attack:
	{
		if(paramCount<6) break;
		if(!varlist[2] || !varlist[3] || !varlist[4] || !varlist[5])
        { *pretvar = NULL; return E_FAIL; }
        arg = varlist[2];
		if(arg->vt != VT_INTEGER)
		{
			printf("Error, getentityproperty({ent}, 'attack', {sub property}, {index}, {animation}, {frame}): You must give a string name for {sub property}.\n");
			return E_FAIL;
		}
		ltemp = arg->lVal;

		if(varlist[3]->vt != VT_INTEGER
			|| varlist[4]->vt != VT_INTEGER
			|| varlist[5]->vt != VT_INTEGER)
		{
			printf("\n Error, getentityproperty({ent}, 'attack', {sub property}, {index}, {animation}, {frame}): {Animation} or {frame} parameter is missing or invalid. \n");
			return E_FAIL;
		}

		//varlist[3]->lval														//Attack box index (multiple attack boxes).
		i		= varlist[4]->lVal;												//Animation parameter.
		tempint	= varlist[5]->lVal;												//Frame parameter.

		if(!ent->modeldata.animation || !validanim(ent,i) || tempint < 0 ||
           tempint >= ent->modeldata.animation[i]->numframes ||
           !ent->modeldata.animation[i]->attacks || !ent->modeldata.animation[i]->attacks[tempint])	//Verify animation and active attack on frame.
		{
			break;
		}

		attack = ent->modeldata.animation[i]->attacks[tempint];					//Get attack struct.

		switch(ltemp)
		{
			case _gep_attack_blockflash:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->blockflash;
				 break;
			case _gep_attack_blocksound:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->blocksound;
				 break;
			case _gep_attack_coords:
                 if(paramCount < 7 || !varlist[6] || (varlist[6]->vt != VT_INTEGER && varlist[6]->vt != VT_DECIMAL) || varlist[6]->lVal < 0 ||
                    (size_t)varlist[6]->lVal >= (obor_profile_build < 3729 ? 5u :
                       sizeof(attack->attack_coords) / sizeof(attack->attack_coords[0]))) break;
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->attack_coords[varlist[6]->lVal];
				 break;
			case _gep_attack_counterattack:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->counterattack;
				 break;
			case _gep_attack_direction:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->force_direction;
				 break;
			case _gep_attack_dol:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->damage_on_landing;
				 break;
			case _gep_attack_dot:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->dot;
				 break;
			case _gep_attack_dotforce:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->dot_force;
				 break;
			case _gep_attack_dotindex:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->dot_index;
				 break;
			case _gep_attack_dotrate:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->dot_rate;
				 break;
			case _gep_attack_dottime:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->dot_time;
				 break;
			case _gep_attack_drop:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->attack_drop;
				 break;
			case _gep_attack_dropv:
            if(paramCount < 7 || !varlist[6] || varlist[6]->vt != VT_INTEGER ||
               varlist[6]->lVal < 0 || (size_t)varlist[6]->lVal >=
               sizeof(attack->dropv)/sizeof(attack->dropv[0])) break;
				 ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
				 (*pretvar)->dblVal = (DOUBLE)attack->dropv[varlist[6]->lVal];
				 break;
			case _gep_attack_force:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->attack_force;
				 break;
			case _gep_attack_forcemap:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->forcemap;
				 break;
			case _gep_attack_freeze:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->freeze;
				 break;
			case _gep_attack_freezetime:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->freezetime;
				 break;
			case _gep_attack_grab:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->grab;
				 break;
			case _gep_attack_grabdistance:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->grab_distance;
				 break;
			case _gep_attack_guardcost:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->guardcost;
				 break;
			case _gep_attack_hitflash:
				ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				(*pretvar)->lVal = (LONG)attack->hitflash;
				break;
			case _gep_attack_hitsound:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->hitsound;
				 break;
			case _gep_attack_jugglecost:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->jugglecost;
				 break;
			case _gep_attack_maptime:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->maptime;
				 break;
			case _gep_attack_noblock:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->no_block;
				 break;
			case _gep_attack_noflash:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->no_flash;
				 break;
			case _gep_attack_nokill:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->no_kill;
				 break;
			case _gep_attack_nopain:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->no_pain;
				 break;
			case _gep_attack_otg:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->otg;
				 break;
			case _gep_attack_pause:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->pause_add;
				 break;
			case _gep_attack_seal:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->seal;
				 break;
			case _gep_attack_sealtime:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->sealtime;
				 break;
			case _gep_attack_staydown:
				 ScriptVariant_ChangeType(*pretvar, VT_PTR);
				 (*pretvar)->ptrVal = (VOID*)attack->staydown;
				 break;
			case _gep_attack_steal:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->steal;
				 break;
			case _gep_attack_type:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)attack->attack_type;
				 break;
			default:
				ScriptVariant_Clear(*pretvar);
				return E_FAIL;
		}
		break;
	}
	case _ep_attacking:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->attacking;
		break;
	}
	case _ep_attackid:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->attack_id;
		break;
	}
	case _ep_autokill:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->autokill;
		break;
	}
	case _ep_base:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->base;
		break;
	}
	case _ep_vulnerable:
	{
		if(paramCount==2){
			i		= ent->animnum;
			tempint	= ent->animpos;
		}
		else if(paramCount<4
                || !varlist[2] || !varlist[3]
			|| varlist[2]->vt != VT_INTEGER
			|| varlist[3]->vt != VT_INTEGER)
		{
			printf("\n Error, getentityproperty({ent}, \"vulnerable\", {animation}, {frame}): parameters missing or invalid. \n");
			return E_FAIL;
		}else{
			i		= varlist[2]->lVal;												//Animation parameter.
			tempint	= varlist[3]->lVal;												//Frame parameter.
		}
		/* AnyBOR: use only declared frames backed by native owned storage. */
        s_anim *selected_animation;
        if(i < 0 || tempint < 0 || !ent->modeldata.animation ||
           i >= ent->modeldata.animation_capacity ||
           (size_t)i >= obor_allocation_size(ent->modeldata.animation) /
                        sizeof(*ent->modeldata.animation)) break;
        selected_animation = ent->modeldata.animation[i];
        if(!selected_animation ||
           obor_allocation_size(selected_animation) < sizeof(*selected_animation) ||
           tempint >= selected_animation->numframes ||
           !selected_animation->vulnerable ||
           (size_t)tempint >= obor_allocation_size(selected_animation->vulnerable) /
                              sizeof(*selected_animation->vulnerable)) break;
        ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)selected_animation->vulnerable[tempint];
		break;
	}
	case _ep_bbox:
	{
        if(obor_profile_build < 3588 && paramCount < 6) break;

		if(paramCount<6
			|| varlist[2]->vt != VT_INTEGER
			|| varlist[3]->vt != VT_INTEGER
			|| varlist[4]->vt != VT_INTEGER
			|| varlist[5]->vt != VT_INTEGER)
		{
			printf(obor_profile_build < 3588 ? "\n Error, getentityproperty({ent}, 'bbox', {index}, {animation}, {frame}, {arg}): {index}, {Animation}, {frame}, or {arg} parameter is missing or invalid. \n" :
                   "\n Error, getentityproperty({ent}, \"bbox\", {index}, {animation}, {frame}, {arg}): parameters  missing or invalid. \n");
			return E_FAIL;
		}

		//varlist[2]->lval;														//bbox index (multiple bbox support).
		i		= varlist[3]->lVal;												//Animation parameter.
		tempint	= varlist[4]->lVal;												//Frame parameter.

		if(!ent->modeldata.animation || !validanim(ent,i) || tempint < 0 ||
           tempint >= ent->modeldata.animation[i]->numframes ||
           (obor_profile_build >= 3588 && !ent->modeldata.animation[i]->vulnerable) ||
           !ent->modeldata.animation[i]->bbox_coords) break;

		if(obor_profile_build >= 3588 && !ent->modeldata.animation[i]->vulnerable[tempint])
		{
			
			ScriptVariant_Clear(*pretvar);
			break;
		}

		if(varlist[5]->lVal < 0 || (size_t)varlist[5]->lVal >=
           (obor_profile_build < 3729 ? 5u :
            sizeof(*ent->modeldata.animation[i]->bbox_coords) / sizeof(coords[0]))) break;

		coords = ent->modeldata.animation[i]->bbox_coords[tempint];

		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)coords[varlist[5]->lVal];
		break;
	}
	case _ep_blink:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->blink;
		break;
	}
	case _ep_blockback:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.blockback = (int)ltemp;
		break;
	}
	case _ep_blockodds:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.blockodds;
		break;
	}
	case _ep_blockpain:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.blockpain = (int)ltemp;
		break;
	}
	case _ep_boss:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->boss;
		break;
	}
	case _ep_bounce:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.bounce;
		break;
	}
	case _ep_bound:
	{
		ScriptVariant_ChangeType(*pretvar, VT_PTR);
		(*pretvar)->ptrVal = (VOID*)ent->bound;
		break;
	}
	case _ep_candamage:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.candamage;
		break;
	}
	case _ep_combostep:
	{
		if(paramCount >= 3){
			if(FAILED(ScriptVariant_IntegerValue(varlist[3], &ltemp2))){
				*pretvar = NULL;
				return E_FAIL;
			}
		}else ltemp2=0;
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->combostep[(int)ltemp2];
		break;
	}
	case _ep_combotime:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->combotime;
		break;
	}
	case _ep_hostile:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.hostile;
		 break;
	}
    case _ep_projectilehit:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.projectilehit;
		break;
	}
	case _ep_chargerate:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.chargerate;
		break;
	}
	case _ep_colourmap:
	{
		ScriptVariant_ChangeType(*pretvar, VT_PTR);
		(*pretvar)->ptrVal = (VOID*)(ent->colourmap);
		break;
	}
	case _ep_colourtable:
    {
        if(paramCount < 3) break;
        ltemp = varlist[2]->lVal;
        ScriptVariant_ChangeType(*pretvar, VT_PTR);
        (*pretvar)->ptrVal = NULL;
        if(obor_profile_build < 3741)
        {
            if(ltemp < 0 || !ent->modeldata.colourmap) break;
            if(obor_profile_build < 3739 && ltemp >= MAX_COLOUR_MAPS) break;
            if((unsigned)ltemp < ent->modeldata.colourmap_capacity)
                (*pretvar)->ptrVal = ent->modeldata.colourmap[ltemp];
        }
        else
            (*pretvar)->ptrVal = model_get_colourmap(&ent->modeldata,
                (unsigned)ltemp + 1u);
        break;
    }
    case _ep_damage_on_landing:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->damage_on_landing;
		break;
	}
	case _ep_dead:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->dead;
		break;
	}
	case _ep_defaultmodel:
	case _ep_defaultname:
	{
		ScriptVariant_ChangeType(*pretvar, VT_STR);
		strcpy(StrCache_Get((*pretvar)->strVal), ent->defaultmodel->name);
		break;
	}
	case _ep_defense:
	{
        s_defense *factors = obor_profile_build < 3715 ?
            ent->modeldata.defense : ent->defense;
        if(paramCount < 3) break; /* No defined original subselector. */
		ltemp = 0;
		if(paramCount >= 3)
		{
			if(FAILED(ScriptVariant_IntegerValue(varlist[2], &ltemp))){
				printf("You must specify an attack type for your defense property.\n");
				return E_FAIL;
			}
			ltemp2 = _gep_defense_factor;
		}

		if(paramCount >= 4){
			if(FAILED(ScriptVariant_IntegerValue(varlist[3], &ltemp2)))
				return E_FAIL;
		}
        if(ltemp < 0 || (obor_profile_build < 3715 ? ltemp > max_attack_types : ltemp >= max_attack_types) || !factors) break;
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);

		switch(ltemp2)
		{
		case _gep_defense_factor:
		{
			(*pretvar)->dblVal = (DOUBLE)factors[(int)ltemp].factor;
			break;
		}
		case _gep_defense_blockpower:
		{
			(*pretvar)->dblVal = (DOUBLE)factors[(int)ltemp].blockpower;
			break;
		}
		case _gep_defense_blockratio:
		{
			(*pretvar)->dblVal = (DOUBLE)factors[(int)ltemp].blockratio;
			break;
		}
		case _gep_defense_blockthreshold:
		{
			(*pretvar)->dblVal = (DOUBLE)factors[(int)ltemp].blockthreshold;
			break;
		}
		case _gep_defense_blocktype:
		{
			(*pretvar)->dblVal = (DOUBLE)factors[(int)ltemp].blocktype;
			break;
		}
		case _gep_defense_knockdown:
		{
			(*pretvar)->dblVal = (DOUBLE)factors[(int)ltemp].knockdown;
			break;
		}
		case _gep_defense_pain:
		{
			(*pretvar)->dblVal = (DOUBLE)factors[(int)ltemp].pain;
			break;
		}
		default:
			return E_FAIL;
		}
		break;
	}
	case _ep_detect:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.stealth.detect;
		break;
	}
	case _ep_direction:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->direction;
		break;
	}
	case _ep_dot:
	{
		if(paramCount<4) break;

		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			i = (int)ltemp;

		arg = varlist[3];
		if(arg->vt != VT_INTEGER)
		{
			if(arg->vt != VT_STR)
				printf("You must provide a string name for dot subproperty.\n\
                        ~'time'\n\
                        ~'mode'\n\
                        ~'force'\n\
                        ~'rate'\n\
                        ~'type'\n\
                        ~'owner'\n");
			return E_FAIL;
		}
		switch(arg->lVal)
		{
		case _gep_dot_time:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->dot_time[i];
			 break;
		}
		case _gep_dot_mode:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->dot[i];
			 break;
		}
		case _gep_dot_force:

		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->dot_force[i];
			 break;
		}
		case _gep_dot_rate:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->dot_rate[i];
			 break;
		}
		case _gep_dot_type:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->dot_atk[i];
			 break;
		}
		case _gep_dot_owner:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_PTR);
			 (*pretvar)->ptrVal = (VOID*)ent->dot_owner[i];
			 break;
		}
		break;
		}
	}
	case _ep_dropframe:
	{
		ltemp = 0;
		if(paramCount == 3)
		{
			arg = varlist[2];
			if(FAILED(ScriptVariant_IntegerValue(arg, &ltemp)))
			ltemp = (LONG)0;
		}
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.animation[ltemp]->dropframe;
		break;
	}
	case _ep_edelay:
	{
		arg = varlist[2];
		if(arg->vt != VT_INTEGER)
		{
			if(arg->vt != VT_STR)
				printf("You must provide a string name for edelay subproperty.\n\
                        ~'cap_max'\n\
                        ~'cap_min'\n\
                        ~'factor'\n\
                        ~'mode'\n\
                        ~'range_max'\n\
                        ~'range_min'\n");
			return E_FAIL;
		}
		ltemp = arg->lVal;
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

		switch(ltemp)
		{
		case _gep_edelay_mode:
		{
			(*pretvar)->lVal = (LONG)ent->modeldata.edelay.mode;
			break;
		}
		case _gep_edelay_factor:
		{
			(*pretvar)->dblVal = (float)ent->modeldata.edelay.factor;
			break;
		}
		case _gep_edelay_cap_min:
		{
			(*pretvar)->lVal = (LONG)ent->modeldata.edelay.cap_min;
			break;
		}
		case _gep_edelay_cap_max:
		{
			(*pretvar)->lVal = (LONG)ent->modeldata.edelay.cap_max;
			break;
		}
		case _gep_edelay_range_min:
		{
			(*pretvar)->lVal = (LONG)ent->modeldata.edelay.range_min;
			break;
		}
		case _gep_edelay_range_max:
		{
			(*pretvar)->lVal = (LONG)ent->modeldata.edelay.range_max;
			break;
		}
		default:
			ScriptVariant_Clear(*pretvar);
			return E_FAIL;
		}
		break;
	}
	case _ep_energycost:
	{
		if(paramCount<4) break;

		if(varlist[2]->vt != VT_INTEGER)
		{
			if(varlist[2]->vt != VT_STR)
            {
                if(obor_profile_build < 3649)
                    printf("You must provide a string name for edelay energycost.\n\
                        ~'cost'\n\
                        ~'disable'\n\
                        ~'mponly'\n");
                else
                    printf("You must provide a string name for energycost.\n\
                        ~'cost'\n\
                        ~'disable'\n\
                        ~'mponly'\n");
            }
			return E_FAIL;
		}
		ltemp	= varlist[2]->lVal;												//Subproperty.
		i		= varlist[3]->lVal;												//Animation.

		if(!validanim(ent,i))													//Verify animation.
		{
			break;
		}

		switch(ltemp)
		{
			case _gep_energycost_cost:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->energycost.cost;
				 break;
			case _gep_energycost_disable:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->energycost.disable;
				 break;
			case _gep_energycost_mponly:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->energycost.mponly;
				 break;
			default:
				ScriptVariant_Clear(*pretvar);
				return E_FAIL;
		}
		break;
	}
	case _ep_escapecount:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->escapecount;
		break;
	}
	case _ep_escapehits:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.escapehits;
		break;
	}
	case _ep_exists:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->exists;
		break;
	}
	case _ep_falldie:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.falldie;
		break;
	}
	case _ep_flash:
	{
		arg = varlist[2];
		if(arg->vt != VT_INTEGER)
		{
			if(arg->vt != VT_STR)
				printf("You must give a string name for flash property.\n");
			return E_FAIL;
		}
		ltemp = arg->lVal;
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

		switch(ltemp)
		{
            case _gep_flash_block:
            {
                i = ent->modeldata.bflash;
                break;
            }
            case _gep_flash_def:
            {
                i = ent->modeldata.flash;
                break;
            }
            case _gep_flash_noattack:
            {
                i = ent->modeldata.noatflash;
                break;
            }
            default:
			{
                ScriptVariant_Clear(*pretvar);
                return E_FAIL;
            }
		}
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)i;
		break;
	}
	case _ep_pain_time:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->pain_time;
		break;
	}
	case _ep_freezetime:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->freezetime;
		break;
	}
	case _ep_frozen:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->frozen;
		break;
	}
	case _ep_gfxshadow:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.gfxshadow;
		break;
	}
	case _ep_grabbing:
	{
		if(ent->grabbing) // always return an empty var if it is NULL
		{
			ScriptVariant_ChangeType(*pretvar, VT_PTR);
			(*pretvar)->ptrVal = (VOID*)ent->grabbing;
		}
		break;
	}
	case _ep_grabforce:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.grabforce;
		break;
	}
	case _ep_guardpoints:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.guardpoints.current;
		break;
	}
	case _ep_health:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->health;
		break;
	}
	case _ep_height:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.height;
		break;
	}
	case _ep_hitbyid:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->hit_by_attack_id;
		break;
	}
	case _ep_hmapl:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.maps.hide_start;
		 break;
	}
	case _ep_hmapu:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.maps.hide_end;
		 break;
	}
	case _ep_icon:
	{
	    if(paramCount < 3) break;
        arg = varlist[2];
		if(arg->vt != VT_INTEGER)
		{
			if(arg->vt != VT_STR)
				printf("You must provide a string name for icon subproperty:\n\
                        getentityproperty({ent}, 'icon', {subproperty});\n\
                        ~'default'\n\
                        ~'die'\n\
                        ~'get'\n\
                        ~'mphigh'\n\
                        ~'mplow'\n\
                        ~'mpmed'\n\
                        ~'pain'\n\
                        ~'weapon'\n\
                        ~'x'\n\
                        ~'y'\n");
			return E_FAIL;
		}
		ltemp = arg->lVal;
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

		switch(ltemp)
		{
            case _gep_icon_def:
            {
                i = ent->modeldata.icon.def;
                break;
            }
            case _gep_icon_die:
            {
                i = ent->modeldata.icon.die;
                break;
            }
            case _gep_icon_get:
            {
                i = ent->modeldata.icon.get;
                break;
            }
            case _gep_icon_mphigh:
            {
                i = ent->modeldata.icon.mphigh;
                break;
            }
            case _gep_icon_mplow:
            {
                i = ent->modeldata.icon.mplow;
                break;
            }
            case _gep_icon_mpmed:
            {
                i = ent->modeldata.icon.mpmed;
                break;
            }
            case _gep_icon_pain:
            {
                i = ent->modeldata.icon.pain;
                break;
            }
            case _gep_icon_weapon:
            {
                i = ent->modeldata.icon.weapon;
                break;
            }
            case _gep_icon_x:
            {
                i = ent->modeldata.icon.x;
                break;
            }
            case _gep_icon_y:
            {
                i = ent->modeldata.icon.y;
                break;
            }
            default:
            {
                ScriptVariant_Clear(*pretvar);
                return E_FAIL;
            }
		}

		if (i >= 0)
		{
			if(!sprite_map || i >= sprite_map_max_items || (unsigned int)i >= sprites_loaded ||
               !obor_profile_map_sprite(&sprite_map[i]))
            {
                ScriptVariant_Clear(*pretvar);
                break;
            }
            ScriptVariant_ChangeType(*pretvar, VT_PTR);
			spr = obor_profile_map_sprite(&sprite_map[i]);
			spr->centerx = sprite_map[i].centerx;
			spr->centery = sprite_map[i].centery;
			(*pretvar)->ptrVal = (VOID*)(spr);
		}
		else
		{
			ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			(*pretvar)->lVal = -1;
		}
		break;
	}
	case _ep_invincible:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->invincible;
		break;
	}
	case _ep_invinctime:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->invinctime;
		break;
	}
	case _ep_jugglepoints:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.jugglepoints.current;
		break;
	}
	case _ep_jumpheight:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->modeldata.jumpheight;
		break;
	}
	case _ep_knockdowncount:
	{
	    /*
	    2011_04_14, DC: Backward compatability; default to current if subproperty not provided.
	    */
	    if(paramCount<3)
	    {
            ltemp = _gep_knockdowncount_current;
	    }
	    else
	    {
            arg = varlist[2];

            if(arg->vt != VT_INTEGER)
            {
                if(arg->vt != VT_STR)
                {
                    printf("You must provide a string name for knockdowncount subproperty:\n\
                            getentityproperty({ent}, 'knockdowncount', {subproperty})\n\
                            ~'current'\n\
                            ~'max'\n\
                            ~'time'\n");
                    return E_FAIL;
                }
            }

            ltemp = arg->lVal;
	    }

		switch(ltemp)
		{
			case _gep_knockdowncount_current:
                ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
                (*pretvar)->dblVal = (DOUBLE)ent->knockdowncount;
				break;
			case _gep_knockdowncount_max:
                ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
                (*pretvar)->dblVal = (DOUBLE)ent->modeldata.knockdowncount;
				 break;
            case _gep_knockdowncount_time:
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)ent->knockdowncount;
				break;
			default:
				ScriptVariant_Clear(*pretvar);
				return E_FAIL;
		}
		break;
	}
	case _ep_komap:
	{
		if(paramCount<2) break;

		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.maps.ko;
		break;
	}
	case _ep_landframe:
	{
	    if(paramCount<4) break;

		if(varlist[2]->vt != VT_INTEGER
			|| varlist[3]->vt != VT_INTEGER)
		{
			printf("\n Error, getentityproperty({ent}, 'landframe', {sub property}, {animation}): {Sub property} or {Animation} parameter is missing or invalid. \n");
			return E_FAIL;
		}
		ltemp	= varlist[2]->lVal;												//Subproperty.
		i		= varlist[3]->lVal;												//Animation.

		if(!validanim(ent,i))													//Verify animation.
		{
			break;
		}

		switch(ltemp)
		{
			case _gep_landframe_ent:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->landframe.ent;
				 break;
			case _gep_landframe_frame:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->landframe.frame;
				 break;
			default:
				ScriptVariant_Clear(*pretvar);
				return E_FAIL;
		}
		break;
	}
	case _ep_lifespancountdown:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->lifespancountdown;
		break;
	}
	case _ep_attackthrottle:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->modeldata.attackthrottle;
		break;
	}
	case _ep_attackthrottletime:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->modeldata.attackthrottletime;
		break;
	}
	case _ep_link:
	{
		if(ent->link) // always return an empty var if it is NULL
		{
			ScriptVariant_ChangeType(*pretvar, VT_PTR);
			(*pretvar)->ptrVal = (VOID*)ent->link;
		}
		break;
	}
	case _ep_map:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)0;
		for(i=0;i<ent->modeldata.maps_loaded;i++)
		{
			if(ent->colourmap == ent->modeldata.colourmap[i])
			{
				(*pretvar)->lVal = (LONG)(i+1);
				break;
			}
		}
		break;
	}
	case _ep_mapcount:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)(ent->modeldata.maps_loaded+1);
		 break;
	}
	case _ep_mapdefault:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)(ent->map);
		 break;
	}
	case _ep_maps:
	{
	    arg = varlist[2];
		if(arg->vt != VT_INTEGER)
		{
			if(arg->vt != VT_STR)
				printf("You must give a string name for maps property.\n");
			return E_FAIL;
		}
		ltemp = arg->lVal;
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

		switch(ltemp)
		{
		    case _gep_maps_count:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)(ent->modeldata.maps_loaded+1);
                break;
            }

            case _gep_maps_current:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)0;
                for(i=0;i<ent->modeldata.maps_loaded;i++)
                {
                    if(ent->colourmap == ent->modeldata.colourmap[i])
                    {
                        (*pretvar)->lVal = (LONG)(i+1);
                        break;
                    }
                }
                break;
            }
            case _gep_maps_dying:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)(ent->dying);
                break;
            }
            case _gep_maps_dying_critical:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)(ent->per2);
                break;
            }
            case _gep_maps_dying_low:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)(ent->per1);
                break;
            }
            case _gep_maps_frozen:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)(ent->modeldata.maps.frozen);
                break;
            }
            case _gep_maps_hide_end:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)(ent->modeldata.maps.hide_end);
                break;
            }
            case _gep_maps_hide_start:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)(ent->modeldata.maps.hide_start);
                break;
            }
            case _gep_maps_ko:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)(ent->modeldata.maps.ko);
                break;
            }
            case _gep_maps_kotype:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)(ent->modeldata.maps.kotype);
                break;
            }
            case _gep_maps_table:
            {
                ScriptVariant_ChangeType(*pretvar, VT_PTR);
                (*pretvar)->ptrVal = (VOID*)(ent->colourmap);
                break;
            }
            case _gep_maps_time:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)(ent->maptime);
                break;
            }
            default:
            {
                ScriptVariant_Clear(*pretvar);
                return E_FAIL;
            }
		}
		break;
	}
	case _ep_maxguardpoints:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.guardpoints.maximum;
		break;
	}
	case _ep_maxhealth:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.health;
		break;
	}
	case _ep_maxjugglepoints:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.jugglepoints.maximum;
		break;
	}
	case _ep_maxmp:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.mp;
		break;
	}
	case _ep_model:
	{
		ScriptVariant_ChangeType(*pretvar, VT_STR);
		strcpy(StrCache_Get((*pretvar)->strVal), ent->model->name);
		break;
	}
	case _ep_mp:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->mp;
		break;
	}
	case _ep_mpdroprate:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.mpdroprate;
		break;
	}
	case _ep_mprate:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.mprate;
		break;
	}
	case _ep_mpstable:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.mpstable;
		break;
	}
	case _ep_mpstableval:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.mpstableval;
		break;
	}
	case _ep_name:
	{
		ScriptVariant_ChangeType(*pretvar, VT_STR);
		strcpy(StrCache_Get((*pretvar)->strVal), ent->name);
		break;
	}
	case _ep_nextanim:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->nextanim;
		break;
	}
	case _ep_nextthink:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->nextthink;
		break;
	}
	case _ep_no_adjust_base:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.no_adjust_base;
		break;
	}
	case _ep_noaicontrol:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->noaicontrol;
		break;
	}
	case _ep_nodieblink:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.nodieblink;
		break;
	}
	case _ep_nodrop:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.nodrop;
		break;
	}
	case _ep_nograb:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->nograb;
		break;
	}
	case _ep_nolife:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.nolife;
		break;
	}
	case _ep_nopain:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.nopain;
		break;
	}
	case _ep_offense:
	{
        float *factors = obor_profile_build < 3710 ?
            ent->modeldata.offense_factors : ent->offense_factors;
		ltemp = 0;
		if(paramCount >= 3)
		{
			arg = varlist[2];
			if(FAILED(ScriptVariant_IntegerValue(arg, &ltemp)))
				ltemp = (LONG)0;
		}
        if(ltemp < 0 || ltemp >= (LONG)MAX_ATKS || !factors) break;
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)factors[(int)ltemp];
		break;
	}
	case _ep_opponent:
	{
		if(ent->opponent) // always return an empty var if it is NULL
		{
			ScriptVariant_ChangeType(*pretvar, VT_PTR);
			(*pretvar)->ptrVal = (VOID*)ent->opponent;
		}
		break;
	}
	case _ep_owner:
	{
		if(ent->owner) // always return an empty var if it is NULL
		{
			ScriptVariant_ChangeType(*pretvar, VT_PTR);
			(*pretvar)->ptrVal = (VOID*)ent->owner;
		}
		break;
	}
	case _ep_parent:
	{
		if(ent->parent) // always return an empty var if it is NULL
		{
			ScriptVariant_ChangeType(*pretvar, VT_PTR);
			(*pretvar)->ptrVal = (VOID*)ent->parent;
		}
		break;
	}
	case _ep_path:
	{
		ScriptVariant_ChangeType(*pretvar, VT_STR);
		tempstr = ent->modeldata.path;

		strcpy(StrCache_Get((*pretvar)->strVal), tempstr);
		break;
	}
	case _ep_pathfindstep:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->modeldata.pathfindstep;
		//printf("%d %s %d\n", ent->sortid, ent->name, ent->playerindex);
		break;
	}
	case _ep_playerindex:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->playerindex;
		//printf("%d %s %d\n", ent->sortid, ent->name, ent->playerindex);
		break;
	}
    case _ep_projectile:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->projectile;
		break;
	}
	case _ep_range:
	{
		if(paramCount<4) break;

		if(varlist[2]->vt != VT_INTEGER
			|| varlist[3]->vt != VT_INTEGER)
		{
			printf("\n Error, getentityproperty({ent}, 'range', {sub property}, {animation}): {Sub property} or {Animation} parameter is missing or invalid. \n");
			return E_FAIL;
		}
		ltemp	= varlist[2]->lVal;												//Subproperty.
		i		= varlist[3]->lVal;												//Animation.

		if(!validanim(ent,i))													//Verify animation.
		{
			break;
		}

		switch(ltemp)
		{
			case _gep_range_amax:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->range.amax;
				 break;
			case _gep_range_amin:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->range.amin;
				 break;
			case _gep_range_bmax:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->range.bmax;
				 break;
			case _gep_range_bmin:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->range.bmin;
				 break;
			case _gep_range_xmax:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->range.xmax;
				 break;
			case _gep_range_xmin:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->range.xmin;
				 break;
			case _gep_range_zmax:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->range.zmax;
				 break;
			case _gep_range_zmin:
				 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
				 (*pretvar)->lVal = (LONG)ent->modeldata.animation[i]->range.zmin;
				 break;
			default:
				ScriptVariant_Clear(*pretvar);
				return E_FAIL;
		}
		break;

		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)coords[varlist[4]->lVal];
		break;
	}
	case _ep_running:
	{
		if(paramCount<3) break;
		arg = varlist[2];
		if(arg->vt != VT_INTEGER)
		{
			if(arg->vt != VT_STR)
				printf("You must give a string name for running property.\n");
			return E_FAIL;
		}
		ltemp = arg->lVal;
		switch(ltemp)
		{
		case _gep_running_speed:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
			(*pretvar)->dblVal = (DOUBLE)ent->modeldata.runspeed;
			break;
		}
		case _gep_running_jumpy:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
			(*pretvar)->dblVal = (DOUBLE)ent->modeldata.runjumpheight;
			break;
		}
		case _gep_running_jumpx:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
			(*pretvar)->dblVal = (DOUBLE)ent->modeldata.runjumpdist;
			break;
		}
		case _gep_running_land:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			(*pretvar)->lVal = (LONG)ent->modeldata.runhold;
			break;
		}
		case _gep_running_movez:
		{
			 ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
			 (*pretvar)->lVal = (LONG)ent->modeldata.runupdown;
			 break;
		}
		}
		break;
	}
	case _ep_rush_count:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->rush[0];
		break;
	}
	case _ep_rush_tally:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->rush[1];
		break;
	}
	case _ep_rush_time:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->rushtime;
		break;
	}
	case _ep_score:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.score;
		break;
	}
	case _ep_scroll:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->modeldata.scroll;
		break;
	}
	case _ep_seal:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->seal;
		break;
	}
	case _ep_sealtime:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->sealtime;
		break;
	}
	case _ep_setlayer:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.setlayer;
		break;
	}
	case _ep_spawntype:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->spawntype;
		break;
	}
	case _ep_speed:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->modeldata.speed;
		break;
	}
	case _ep_sprite:
	{
		if(!ent->animation || !ent->animation->sprite || ent->animpos < 0 ||
           ent->animpos >= ent->animation->numframes) break;
        i = ent->animation->sprite[ent->animpos];
        if(!sprite_map || i < 0 || i >= sprite_map_max_items || (unsigned int)i >= sprites_loaded ||
           !obor_profile_map_sprite(&sprite_map[i])) break;
        ScriptVariant_ChangeType(*pretvar, VT_PTR);
		i = ent->animation->sprite[ent->animpos];
		spr = obor_profile_map_sprite(&sprite_map[i]);
		spr->centerx = sprite_map[i].centerx;
		spr->centery = sprite_map[i].centery;
		(*pretvar)->ptrVal = (VOID*)(spr);
		break;
	}
	case _ep_spritea:
	{
        if(paramCount < 5 || !varlist[2] || !varlist[3] || !varlist[4] ||
           varlist[2]->vt != VT_INTEGER || varlist[3]->vt != VT_INTEGER || varlist[4]->vt != VT_INTEGER ||
           varlist[3]->lVal < 0 || (uint64_t)varlist[3]->lVal > INT_MAX ||
           varlist[4]->lVal < 0 || (uint64_t)varlist[4]->lVal > INT_MAX ||
           !ent->modeldata.animation) break;

		/*
	    2011_04_17, DC: Modder can now specify animation and frame to return sprite from.
	    To retain backward compatibility, sprite from current animation/frame is returned
	    when animation and/or frame parameters are not provided.
	    */

        if(paramCount < 5 || varlist[2]->vt != VT_INTEGER ||
           varlist[3]->vt != VT_INTEGER || varlist[4]->vt != VT_INTEGER ||
           !ent->modeldata.animation) break;
        ltemp   = varlist[2]->lVal;
        arg     = varlist[3];
        arg1    = varlist[4];

        /*
        Request from animation or frame that doesn't exist = shutdown.
        Let's be more user friendly then that; return empty so modder can evaluate
        and take action accordingly.*/
        if(!validanim(ent, arg->lVal) || arg1->lVal < 0 ||
           arg1->lVal >= ent->modeldata.animation[arg->lVal]->numframes ||
           !ent->modeldata.animation[arg->lVal]->sprite)
        {
            break;
        }

        if(!ent->modeldata.animation[arg->lVal]->sprite) break;
        i = ent->modeldata.animation[arg->lVal]->sprite[arg1->lVal];
        if(!sprite_map || i < 0 || i >= sprite_map_max_items || (uint64_t)i >= sprites_loaded) break;
        if(!sprite_map || i < 0 || i >= sprite_map_max_items || (unsigned int)i >= sprites_loaded) break;

		switch(ltemp)
		{
           case _gep_spritea_centerx:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)sprite_map[i].centerx;
                break;
            }
            case _gep_spritea_centery:
            {
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = (LONG)sprite_map[i].centery;
                break;
            }
            case _gep_spritea_file:
            {
                if(!sprite_map[i].node ||
                   !obor_script_sprite_name_readable(sprite_map[i].node->filename, MAX_STR_VAR_LEN)) break;
                ScriptVariant_ChangeType(*pretvar, VT_STR);
                strcpy(StrCache_Get((*pretvar)->strVal), sprite_map[i].node->filename);
                break;
            }
            case _gep_spritea_offsetx:
            case _gep_spritea_offsety:
            {
                if(obor_profile_build >= 3609)
                {
                    ScriptVariant_Clear(*pretvar);
                    return E_FAIL;
                }
                ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
                (*pretvar)->lVal = ltemp == _gep_spritea_offsetx ?
                    sprite_map[i].ofsx : sprite_map[i].ofsy;
                break;
            }
            case _gep_spritea_sprite:
            {
                if(!obor_profile_map_sprite(&sprite_map[i])) break;
                ScriptVariant_ChangeType(*pretvar, VT_PTR);
                spr = obor_profile_map_sprite(&sprite_map[i]);
                spr->centerx = sprite_map[i].centery;
                spr->centery = sprite_map[i].centery;
                (*pretvar)->ptrVal = (VOID*)(spr);
                break;
            }
            default:
			{
                ScriptVariant_Clear(*pretvar);
                return E_FAIL;
            }
		}

		break;

	}
	case _ep_stalltime:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->stalltime;
		break;
	}
	case _ep_releasetime:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->releasetime;
		break;
	}
	case _ep_stats:
	{
		if(paramCount<4) break;
		arg = varlist[2];
		arg1 = varlist[3];

		if(arg->vt != VT_INTEGER || arg1->vt != VT_INTEGER)
		{
			printf("Incorrect parameters: getentityproperty({ent}, 'stats', {type}, {index}) \n {type}: \n 0 = Model. \n 1 = Entity. \n");
			return E_FAIL;
		}

		if(arg1->lVal < 0 || (size_t)arg1->lVal >=
           sizeof(ent->stats) / sizeof(ent->stats[0])) break;

		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);

		switch(arg->lVal)
		{
			default:
				if (ent->modeldata.stats[arg1->lVal])
					(*pretvar)->dblVal = (DOUBLE)ent->modeldata.stats[arg1->lVal];
				break;
			case 1:
				if (ent->stats[arg1->lVal])
					(*pretvar)->dblVal = (DOUBLE)ent->stats[arg1->lVal];
				break;
		}
		break;
	}
	case _ep_staydown:
	{
		arg = varlist[2];
		if(arg->vt != VT_INTEGER)
		{
			if(arg->vt != VT_STR)
				printf("You must provide a string name for staydown property:\n\
                        getentityproperty({ent}, 'staydown', {subproperty})\n\
                        ~'rise'\n\
                        ~'riseattack'\n\
                        ~'riseattack_stall' \n");
			return E_FAIL;
		}
		ltemp = arg->lVal;
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

		switch(ltemp)
		{
            case _gep_staydown_rise:
            {
                i = ent->staydown.rise;
                break;
            }
            case _gep_staydown_riseattack:
            {
                i = ent->staydown.riseattack;
                break;
            }
            case _gep_staydown_riseattack_stall:
            {
                i = ent->staydown.riseattack_stall;
                break;
            }
            default:
			{
                ScriptVariant_Clear(*pretvar);
                return E_FAIL;
            }
		}
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)i;
		break;
	}
	case _ep_stealth:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.stealth.hide;
		break;
	}
	case _ep_subentity:
	{
		if(ent->subentity) // always return an empty var if it is NULL
		{
			ScriptVariant_ChangeType(*pretvar, VT_PTR);
			(*pretvar)->ptrVal = (VOID*)ent->subentity;
		}
		break;
	}
	case _ep_subject_to_gravity:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.subject_to_gravity;
		break;
	}
	case _ep_subject_to_hole:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.subject_to_hole;
		break;
	}
	case _ep_subject_to_maxz:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.subject_to_maxz;
		break;
	}
	case _ep_subject_to_minz:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.subject_to_minz;
		break;
	}
	case _ep_subject_to_obstacle:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.subject_to_obstacle;
		break;
	}
	case _ep_subject_to_platform:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.subject_to_platform;
		break;
	}
	case _ep_subject_to_screen:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.subject_to_screen;
		break;
	}
	case _ep_subject_to_wall:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.subject_to_wall;
		break;
	}
	case _ep_subtype:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.subtype;
		break;
	}
	case _ep_thold:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.thold;
		break;
	}
	case _ep_throwdamage:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.throwdamage;
		break;
	}
	case _ep_throwdist:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->modeldata.throwdist;
		break;
	}
	case _ep_throwframewait:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.throwframewait;
		break;
	}
	case _ep_throwheight:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->modeldata.throwheight;
		break;
	}
	case _ep_tosstime:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->toss_time;
		break;
	}
	case _ep_tossv:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->tossv;
		break;
	}
	case _ep_type:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)ent->modeldata.type;
		break;
	}
	case _ep_weapent:
	{
        ScriptVariant_ChangeType(*pretvar, VT_PTR);
        (*pretvar)->ptrVal = (VOID*)ent->weapent;
        break;
	}
	case _ep_x:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->x;
		break;
	}
	case _ep_xdir:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->xdir;
		break;
	}
	case _ep_z:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->z;
		break;
	}
	case _ep_zdir:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)ent->zdir;
		break;
	}
	default:
		//printf("Property name '%s' is not supported by function getentityproperty.\n", propname);
		*pretvar = NULL;
		return E_FAIL;
		break;
	}

	return S_OK;
}


enum cep_energycost_enum {
    _cep_energycost_cost,
    _cep_energycost_disable,
    _cep_energycost_mponly,
    _cep_energycost_the_end,
};

enum cep_hostile_candamage_enum {
	_cep_hcd_ground,
	_cep_hcd_type_enemy,
	_cep_hcd_type_npc,
	_cep_hcd_type_obstacle,
	_cep_hcd_type_player,
	_cep_hcd_type_shot,
	_cep_hcd_the_end,
};

enum cep_knockdowncount_enum {
    _cep_knockdowncount_current,
    _cep_knockdowncount_max,
    _cep_knockdowncount_time,
    _cep_knockdowncount_the_end,
};

enum cep_spritea_enum {
    _cep_spritea_centerx,
    _cep_spritea_centery,
    _cep_spritea_file,
    _cep_spritea_offsetx,
    _cep_spritea_offsety,
    _cep_spritea_sprite,
    _cep_spritea_the_end,
};

enum cep_staydown_enum {
    _cep_staydown_rise,
    _cep_staydown_riseattack,
    _cep_staydown_riseattack_stall,
    _cep_staydown_the_end,
};

enum cep_takeaction_enum {
	_cep_ta_bomb_explode,
	_cep_ta_common_attack_proc,
	_cep_ta_common_block,
	_cep_ta_common_drop,
	_cep_ta_common_fall,
	_cep_ta_common_get,
	_cep_ta_common_grab,
	_cep_ta_common_grabattack,
	_cep_ta_common_grabbed,
	_cep_ta_common_jump,
	_cep_ta_common_land,
	_cep_ta_common_lie,
	_cep_ta_common_pain,
	_cep_ta_common_prejump,
	_cep_ta_common_rise,
	_cep_ta_common_spawn,
	_cep_ta_common_turn,
	_cep_ta_common_vault,
	_cep_ta_normal_prepare,
	_cep_ta_npc_warp,
	_cep_ta_player_blink,
	_cep_ta_suicide,
	_cep_ta_the_end,
};

enum cep_think_enum { // 2011_03_03, DC: Think types.
    _cep_th_common_think,
    _cep_th_player_think,
    _cep_th_steam_think,
    _cep_th_steamer_think,
    _cep_th_text_think,
    _cep_th_trap_think,
    _cep_th_the_end,
};

void mapstrings_changeentityproperty(ScriptVariant** varlist, int paramCount)
{
	char* propname;
	int prop, i;
    int native_property;

    static const char* proplist_energycost[] = {
        "cost",
        "disable",
        "mponly",
    };

    static const char* proplist_hostile_candamage[] = {
        "ground",
        "type_enemy",
        "type_npc",
        "type_obstacle",
        "type_player",
        "type_shot",
    };

    static const char* proplist_knockdowncount[] = { //2011_04_14, DC: Knockdowncount colleciton.
	    "current",
	    "max",
	    "time",
	};

    static const char* proplist_spritea[] = {       //2011_05_15, DC: Sprite array.
        "centerx",
        "centery",
        "file",
        "offsetx",
        "offsety",
        "sprite",
	};

    static const char* proplist_staydown[] = { //2011_04_08, DC: Staydown colleciton.
	    "rise",
	    "riseattack",
	    "riseattack_stall",
	};

	static const char* proplist_takeaction[] = {
		"bomb_explode",
		"common_attack_proc",
		"common_block",
		"common_drop",
		"common_fall",
		"common_get",
		"common_grab",
		"common_grabattack",
		"common_grabbed",
		"common_jump",
		"common_land",
		"common_lie",
		"common_pain",
		"common_prejump",
		"common_rise",
		"common_spawn",
		"common_turn",
		"common_vault",
		"normal_prepare",
		"npc_warp",
		"player_blink",
		"suicide",
	};

	static const char* proplist_think[] = { // 2011_03_03, DC: Think types.
		"common_think",
		"player_think",
		"steam_think",
		"steamer_think",
		"text_think",
		"trap_think",
	};

	// property name
	if(!obor_map_entity_property(varlist[1], 1))
        printf("Property name '%s' is not supported by function changeentityproperty.\n", (char*)StrCache_Get(varlist[1]->strVal));
    native_property = varlist[1]->vt == VT_INTEGER ?
        obor_entity_set_property_native(varlist[1]->lVal) : _ep_the_end;

    // AI flag name for aiflag
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_aiflag))
	{
        if(obor_profile_build < 3632)
        {
            const char *names[_ep_aiflag_the_end];
            int i, count = 0;
            for(i = 0; i < _ep_aiflag_the_end; ++i)
                if(i != _ep_aiflag_freezetime && i != _ep_aiflag_pain_time)
                    names[count++] = eplist_aiflag[i];
            MAPSTRINGS(varlist[2], names, count,
                "Flag '%s' is not supported by 'aiflag'.\n");
        }
        else
        {
		MAPSTRINGS(varlist[2], eplist_aiflag, _ep_aiflag_the_end,
			"Flag '%s' is not supported by 'aiflag'.\n");
        }
	}

	//2011_03_31, DC: Energycost
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_energycost))
	{
		MAPSTRINGS(varlist[2], proplist_energycost, _cep_energycost_the_end,
			"Flag '%s' is not supported by 'energycost'.\n");
	}

    // entity type(s) for hostile, candamage, and projectilehit.
	if((varlist[1]->vt == VT_INTEGER) &&
		((native_property == _ep_hostile) || (native_property == _ep_candamage) || (native_property == _ep_projectilehit)))
	{
		for(i=2; i<paramCount; i++)
		{
			if(!varlist[i]) continue;
			MAPSTRINGS(varlist[i], proplist_hostile_candamage, _cep_hcd_the_end,
				"Entity type '%s' is not supported by 'hostile', 'candamage', or 'projectilehit'\n");
		}
	}

	// 2011_04_14, DC: Knockdowncount
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_knockdowncount))
	{
		MAPSTRINGS(varlist[2], proplist_knockdowncount, _cep_knockdowncount_the_end,
			"Subproperty '%s' is not supported by 'knockdowncount'.\n");
	}

	// 2011_05_15, DC: Sprite array
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_spritea))
	{
		MAPSTRINGS(varlist[2], proplist_spritea, _cep_spritea_the_end,
			"Property name '%s' is not a known subproperty of 'spritea'.\n");
	}

    // 2011_04_08, DC: Staydown
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_staydown))
	{
		MAPSTRINGS(varlist[2], proplist_staydown, _cep_staydown_the_end,
			"Subproperty '%s' is not supported by 'staydown'.\n");
	}

	// action for takeaction
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_takeaction))
	{
		MAPSTRINGS(varlist[2], proplist_takeaction, _cep_ta_the_end,
			"Action '%s' is not supported by 'takeaction'.\n");
	}

    // 2011_03_13, DC: Think sets for think.
	if((varlist[1]->vt == VT_INTEGER) && (native_property == _ep_think))
	{
		MAPSTRINGS(varlist[2], proplist_think, _cep_th_the_end,
			"Set '%s' is not supported by 'think'.\n");
	}
}

//changeentityproperty(pentity, propname, value1[ ,value2, value3, ...]);
/* Sprite names own their storage; a replacement can exceed the old name. */
extern int sprite_map_max_items;
extern unsigned int sprites_loaded;
static int obor_script_sprite_filename(s_sprite_list *node, const char *filename)
{
    size_t size;
    char *replacement;
    if(!node || !filename) return 0;
    size = strlen(filename) + 1;
    replacement = malloc(size);
    if(!replacement) return 0;
    memcpy(replacement, filename, size);
    free(node->filename);
    node->filename = replacement;
    obor_spr_invalidate();   /* the sprite name index follows the new name */
    return 1;
}

HRESULT openbor_changeentityproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar) return E_FAIL;
    if(paramCount >= 3 && (!varlist || !varlist[0] || !varlist[1] || !varlist[2]))
    { *pretvar = NULL; return E_FAIL; }

	entity* ent = NULL;
	s_model* tempmodel ;
	char* tempstr = NULL;
	LONG ltemp, ltemp2;
	DOUBLE dbltemp;
	int propind;
	int i = 0;

	static const void* actions[] = { // for takeaction
		bomb_explode,
		common_attack_proc,
		common_block,
		common_drop,
		common_fall,
		common_get,
		common_grab,
		common_grabattack,
		common_grabbed,
		common_jump,
		common_land,
		common_lie,
		common_pain,
		common_prejump,
		common_rise,
		common_spawn,
		common_turn,
		common_vault,
		normal_prepare,
		npc_warp,
		player_blink,
		suicide,
	};

	static const int entitytypes[] = {
        0, // "ground"; not a real entity type
        TYPE_ENEMY,
        TYPE_NPC,
        TYPE_OBSTACLE,
        TYPE_PLAYER,
        TYPE_SHOT,

    };

	static const void* think[] = { // 2011_03_03, DC: Think types.
		common_think,
		player_think,
		steam_think,
		steamer_think,
		text_think,
		trap_think,
	};

	if(obor_profile_build >= 3710) *pretvar = NULL;

	if(paramCount < 3)
	{
		printf("Function changeentityproperty must have have at least 3 parameters.");
		goto changeentityproperty_error;
	}

    if(obor_profile_build < 3710)
    {
        if(!*pretvar) return E_FAIL;
        ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
        (*pretvar)->lVal = (LONG)0;
    }

	mapstrings_changeentityproperty(varlist, paramCount);

	if(varlist[0]->vt != VT_PTR && varlist[0]->vt != VT_EMPTY)
	{
		printf("Function changeentityproperty must have a valid entity handle.");
		goto changeentityproperty_error;
	}
	ent = (entity*)varlist[0]->ptrVal; //retrieve the entity
	if(!ent)
	{
		return S_OK;
	}

	if(varlist[1]->vt != VT_INTEGER)
	{
		if(varlist[1]->vt != VT_STR)
			printf("Function changeentityproperty must have a string property name.\n");
		goto changeentityproperty_error;
	}

	propind = obor_entity_set_property_native(varlist[1]->lVal);

	switch(propind)
	{
    case _ep_aggression:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.aggression = (int)ltemp;
		break;
	}
	case _ep_aiattack:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.aiattack = (int)ltemp;
		break;
	}
	case _ep_aiflag:
	{
		if(varlist[2]->vt != VT_INTEGER)
		{
			if(varlist[2]->vt != VT_STR)
				printf("You must give a string value for AI flag name.\n");
			goto changeentityproperty_error;
		}
		if(paramCount<4) break;

		switch(obor_entity_aiflag_native(varlist[2]->lVal))
		{
		case _ep_aiflag_dead:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				ent->dead = (int)ltemp;
			break;
		}
		case _ep_aiflag_jumpid:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				ent->jumpid = (int)ltemp;
			break;
		}
		case _ep_aiflag_jumping:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				ent->jumping = (int)ltemp;
			break;
		}
		case _ep_aiflag_idling:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				ent->idling = (int)ltemp;
			break;
		}
		case _ep_aiflag_drop:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				ent->drop = (int)ltemp;
			break;
		}
		case _ep_aiflag_attacking:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				ent->attacking = (int)ltemp;
			break;
		}
		case _ep_aiflag_getting:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				ent->getting = (int)ltemp;
			break;
		}
		case _ep_aiflag_turning:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				 ent->turning = (int)ltemp;
			 break;
		}
		case _ep_aiflag_charging:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				 ent->charging = (int)ltemp;
			 break;
		}
		case _ep_aiflag_blocking:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				 ent->blocking = (int)ltemp;
			 break;
		}
		case _ep_aiflag_falling:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				 ent->falling = (int)ltemp;
			 break;
		}
		case _ep_aiflag_running:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				  ent->running = (int)ltemp;
			 break;
		}
		case _ep_aiflag_inpain:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				  ent->inpain = (int)ltemp;
			 break;
		}
		case _ep_aiflag_projectile:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				  ent->projectile = (int)ltemp;
			 break;
		}
		case _ep_aiflag_frozen:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				  ent->frozen = (int)ltemp;
			 break;
		}
		case _ep_aiflag_toexplode:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				  ent->toexplode = (int)ltemp;
			 break;
		}
		case _ep_aiflag_animating:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				  ent->animating = (int)ltemp;
			 break;
		}
		case _ep_aiflag_blink:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				  ent->blink = (int)ltemp;
			 break;
		}
		case _ep_aiflag_invincible:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				  ent->invincible = (int)ltemp;
			 break;
		}
		case _ep_aiflag_autokill:
		{
			 if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				  ent->autokill = (int)ltemp;
			 break;
		}
		case _ep_aiflag_walking:
		{
			 // do nothing, deprecated property
			 break;
		}
		default:
			printf("Unknown AI flag.\n");
			goto changeentityproperty_error;
		}
		break;
	}
	case _ep_aimove:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.aimove = (int)ltemp;
		break;
	}
	case _ep_alpha:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.alpha = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.alpha = (int)ltemp;
		break;
	}
	case _ep_animation:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			(*pretvar)->lVal = (LONG)1;
		if(paramCount >= 4)
		{
			if(FAILED(ScriptVariant_IntegerValue(varlist[3], &ltemp2)))
				(*pretvar)->lVal = (LONG)0;
		}
		else ltemp2 = (LONG)1;
		if((*pretvar)->lVal == (LONG)1)
		{
			ent_set_anim(ent, (int)ltemp, (int)ltemp2);
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ltemp2 = (LONG)1;
			if(paramCount < 4 || SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp2)))
				ent_set_anim(ent, (int)ltemp, (int)ltemp2);
		}
		break;
	}
	case _ep_animhits:
    if(obor_profile_build < 3710)
    {
		if(ent->animation && SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->animation->animhits = (int)ltemp;
		}
		break;
	}
    else
    {
		if(ent->animation && SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->animation->animhits = (int)ltemp;
		break;
	}
	case _ep_animpos:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->animpos = (int)ltemp;
		break;
	}
	case _ep_antigrab:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.antigrab = (int)ltemp;
		break;
	}
    case _ep_antigravity:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.antigravity = (float)dbltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->modeldata.antigravity = (float)dbltemp;
		break;
	}
	case _ep_attacking:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
		   ent->attacking = (int)ltemp;
		   (*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		   ent->attacking = (int)ltemp;
		break;
	}
	case _ep_attackid:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->attack_id = (int)ltemp;
		break;
	}
    case _ep_autokill:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->autokill = (int)ltemp;
		   (*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->autokill = (int)ltemp;
		break;
	}
	case _ep_base:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
		{
			ent->base = (float)dbltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->base = (float)dbltemp;
		break;
	}
	case _ep_blink:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->blink = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->blink = (int)ltemp;
		break;
	}
	case _ep_blockback:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.blockback = (int)ltemp;
		break;
	}
    case _ep_blockodds:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.blockodds = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.blockodds = (int)ltemp;
		break;
	}
	case _ep_blockpain:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.blockpain = (int)ltemp;
		break;
	}
	case _ep_boss:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->boss = (int)ltemp;
		break;
	}
	case _ep_bounce:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.bounce = (int)ltemp;
		break;
	}
	case _ep_candamage:
	{
		if(varlist[2]->vt == VT_INTEGER && paramCount==3 && ((uint32_t)varlist[2]->lVal&obor_entity_type_reserved())){ //trick for those who don't use string map
			ent->modeldata.candamage = varlist[2]->lVal;
			break;
		}

		ent->modeldata.candamage = 0;

		for(i=2; i<paramCount; i++)
		{
			if(varlist[i] && varlist[i]->vt == VT_INTEGER) // known entity type
			{
				ltemp = varlist[i]->lVal;
				/* AnyBOR: validate collision selector extent. */
				if((unsigned int)(int)ltemp >= sizeof(entitytypes) / sizeof(*entitytypes))
				{
					printf(obor_profile_build < 3607 ? "You must pass one or more string constants for entity type.\n" :
						"You must pass one or more string constants for candamage entity type.\n");
					goto changeentityproperty_error;
				}
				/* AnyBOR: native collision value follows. */

				if(ltemp==_cep_hcd_ground) // "ground" - not needed?
					ent->modeldata.ground = 1;
				else
					ent->modeldata.candamage |= entitytypes[(int)ltemp];
			}
			else
			{
				printf(obor_profile_build < 3607 ? "You must pass one or more string constants for entity type.\n" :
                   "You must pass one or more string constants for candamage entity type.\n");
				goto changeentityproperty_error;
			}
		}
		break;
	}
	case _ep_combostep:
    if(obor_profile_build < 3710)
    {
		if(paramCount >= 4 &&
		   SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
		}
		if((*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp2)))
				{
                if((unsigned long)ltemp < sizeof(ent->combostep)/sizeof(*ent->combostep))
                    ent->combostep[(int)ltemp]=(int)ltemp2;
                else (*pretvar)->lVal = (LONG)0;
            }
			else (*pretvar)->lVal = (LONG)0;
		}
		break;
	}
    else
    {
		if(paramCount >= 4 &&
		  SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)) &&
		  SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp2)) &&
          (unsigned long)ltemp < sizeof(ent->combostep)/sizeof(*ent->combostep))
			ent->combostep[(int)ltemp]=(int)ltemp2;
		break;
	}
	case _ep_combotime:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->combotime = (int)ltemp;
		break;
	}
	case _ep_colourmap:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
            (*pretvar)->lVal = (LONG)1;
            entity *subject = obor_profile_build < 3742 ? self : ent;
            if(subject)
            {
                if(obor_profile_build < 3739)
                {
                    /* The original fixed table had empty, valid slots after
                     * the loaded maps. Reject undefined out-of-table reads. */
                    if(ltemp > 0 && ltemp <= MAX_COLOUR_MAPS)
                        subject->colourmap = subject->modeldata.colourmap &&
                            (unsigned)ltemp <= subject->modeldata.colourmap_capacity ?
                            subject->modeldata.colourmap[ltemp - 1] : NULL;
                    else if(ltemp == 0)
                        /* colourmap[-1] is the model's own palette. */
                        subject->colourmap = subject->modeldata.palette;
                }
                else if(obor_profile_build < 3742)
                    ent_set_colourmap(subject, ltemp);
                else
                    subject->colourmap = model_get_colourmap(&subject->modeldata, ltemp);
            }
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
            entity *subject = obor_profile_build < 3742 ? self : ent;
            if(subject)
            {
                if(obor_profile_build < 3739)
                {
                    /* The original fixed table had empty, valid slots after
                     * the loaded maps. Reject undefined out-of-table reads. */
                    if(ltemp > 0 && ltemp <= MAX_COLOUR_MAPS)
                        subject->colourmap = subject->modeldata.colourmap &&
                            (unsigned)ltemp <= subject->modeldata.colourmap_capacity ?
                            subject->modeldata.colourmap[ltemp - 1] : NULL;
                    else if(ltemp == 0)
                        /* colourmap[-1] is the model's own palette. */
                        subject->colourmap = subject->modeldata.palette;
                }
                else if(obor_profile_build < 3742)
                    ent_set_colourmap(subject, ltemp);
                else
                    subject->colourmap = model_get_colourmap(&subject->modeldata, ltemp);
            }
		}
		break;
	}
	case _ep_damage_on_landing:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->damage_on_landing = (int)ltemp;
		break;
	}
    case _ep_dead:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->dead = (int)ltemp;
		break;
	}
    case _ep_defaultname:
    if(obor_profile_build < 3710)
    {
		if(varlist[2]->vt != VT_STR)
		{
			printf("You must give a string value for entity name.\n");
			goto changeentityproperty_error;
		}
		tempmodel = findmodel((char*)StrCache_Get(varlist[2]->strVal));
		if(!tempmodel)
		{
			printf("Use must give an existing model's name for entity's default model name.\n");
			goto changeentityproperty_error;
		}
		ent->defaultmodel = tempmodel;
		(*pretvar)->lVal = (LONG)1;
		break;
	}
    else
    {
		if(varlist[2]->vt != VT_STR)
		{
			printf("You must give a string value for entity name.\n");
			goto changeentityproperty_error;
		}
		tempmodel = findmodel((char*)StrCache_Get(varlist[2]->strVal));
		if(!tempmodel)
		{
			printf("Use must give an existing model's name for entity's default model name.\n");
			goto changeentityproperty_error;
		}
		ent->defaultmodel = tempmodel;
		break;
	}
	case _ep_defense:
    if(obor_profile_build < 3710)
    {
        if(!ent->modeldata.defense) break;
		if(paramCount >= 4 &&
		   SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)) &&
		   ltemp < (LONG)MAX_ATKS && ltemp >= (LONG)0)
		{
			(*pretvar)->lVal = (LONG)1;
		}
		if((*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
				ent->modeldata.defense[(int)ltemp].factor = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 5 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
				ent->modeldata.defense[(int)ltemp].pain = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 6 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[5], &dbltemp)))
				ent->modeldata.defense[(int)ltemp].knockdown = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 7 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[6], &dbltemp)))
				ent->modeldata.defense[(int)ltemp].blockpower = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 8 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[7], &dbltemp)))
				ent->modeldata.defense[(int)ltemp].blockthreshold = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 9 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[8], &dbltemp)))
				ent->modeldata.defense[(int)ltemp].blockratio = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 10 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[9], &dbltemp)))
				ent->modeldata.defense[(int)ltemp].blocktype = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		break;
	}
    else
    {
        s_defense *factors = obor_profile_build < 3715 ?
            ent->modeldata.defense : ent->defense;
        if(!factors) break;
		if((ltemp2 = 
		  (paramCount >= 4 &&
		   SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)) &&
		   ltemp < (LONG)MAX_ATKS && ltemp >= (LONG)0 &&
			SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
		))
			factors[(int)ltemp].factor = (float)dbltemp;

		if(paramCount >= 5 && ltemp2 && (ltemp2 = SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp))))
			factors[(int)ltemp].pain = (float)dbltemp;
		if(paramCount >= 6 && ltemp2 && (ltemp2 = SUCCEEDED(ScriptVariant_DecimalValue(varlist[5], &dbltemp))))
			factors[(int)ltemp].knockdown = (float)dbltemp;
		if(paramCount >= 7 && ltemp2 && (ltemp2 = SUCCEEDED(ScriptVariant_DecimalValue(varlist[6], &dbltemp))))
			factors[(int)ltemp].blockpower = (float)dbltemp;
		if(paramCount >= 8 && ltemp2 && (ltemp2 = SUCCEEDED(ScriptVariant_DecimalValue(varlist[7], &dbltemp))))
			factors[(int)ltemp].blockthreshold = (float)dbltemp;
		if(paramCount >= 9 && ltemp2 && (ltemp2 = SUCCEEDED(ScriptVariant_DecimalValue(varlist[8], &dbltemp))))
			factors[(int)ltemp].blockratio = (float)dbltemp;
		if(paramCount >= 10 && ltemp2 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[9], &dbltemp)))
			factors[(int)ltemp].blocktype = (float)dbltemp;

		break;
	}
	case _ep_detect:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.stealth.detect = (int)ltemp;
		break;
	}
	case _ep_direction:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
		{
			ent->direction = (int)dbltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->direction = (int)dbltemp;
		break;
	}
	case _ep_dot:
    if(obor_profile_build < 3710)
    {
        if(paramCount < 4) break;
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			i = (int)ltemp;
            if(i < 0 || i >= MAX_DOTS) break;
		}
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->dot_time[i] = (int)dbltemp;
		}
		if(paramCount >= 5 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
				ent->dot[i] = (int)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 6 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[5], &dbltemp)))
				ent->dot_force[i] = (int)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 7 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[6], &dbltemp)))
				ent->dot_rate[i] = (int)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 8 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[7], &dbltemp)))
				ent->dot_atk[i] = (int)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 9)
		{
			ent->dot_owner[i] = (entity*)varlist[8]->ptrVal;
		}
		break;
	}
    else
    {
		if((SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp))))
		{
			i = (int)ltemp;
            if(i < 0 || i >= MAX_DOTS) break;
			if(paramCount >= 4 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
				ent->dot_time[i] = (int)dbltemp;
			if(paramCount >= 5 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
				ent->dot[i] = (int)dbltemp;
			if(paramCount >= 6 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[5], &dbltemp)))
				ent->dot_force[i] = (int)dbltemp;
			if(paramCount >= 7 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[6], &dbltemp)))
				ent->dot_rate[i] = (int)dbltemp;
			if(paramCount >= 8 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[7], &dbltemp)))
				ent->dot_atk[i] = (int)dbltemp;
			if(paramCount >= 9)
				ent->dot_owner[i] = (entity*)varlist[8]->ptrVal;
		}
		break;
	}
	case _ep_edelay:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.edelay.mode = (int)ltemp;
		}
		if(paramCount >= (obor_profile_build < 3595 ? 5 : 4) && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[obor_profile_build < 3595 ? 4 : 3], &dbltemp)))
				ent->modeldata.edelay.factor = (float)dbltemp;
		}
		if(paramCount >= 5 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[4], &ltemp)))
				ent->modeldata.edelay.cap_min = (int)ltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 6 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[5], &ltemp)))
				ent->modeldata.edelay.cap_max = (int)ltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 7 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[6], &ltemp)))
				ent->modeldata.edelay.range_min = (int)ltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 8 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[7], &ltemp)))
				ent->modeldata.edelay.range_max = (int)ltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.edelay.mode = (int)ltemp;
		if(paramCount >= 4 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
			ent->modeldata.edelay.factor = (float)dbltemp;
		if(paramCount >= 5 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[4], &ltemp)))
			ent->modeldata.edelay.cap_min = (int)ltemp;
		if(paramCount >= 6 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[5], &ltemp)))
			ent->modeldata.edelay.cap_max = (int)ltemp;
		if(paramCount >= 7 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[6], &ltemp)))
			ent->modeldata.edelay.range_min = (int)ltemp;
		if(paramCount >= 8 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[7], &ltemp)))
			ent->modeldata.edelay.range_max = (int)ltemp;

		break;
	}
	case _ep_energycost:
    if(obor_profile_build < 3710)
    {
		if(paramCount != 5)
		{
			printf("\n Error, changeentityproperty({ent}, 'energycost', {subproperty}, {animation}, {value}): Invalid or missing parameter. \n");
			goto changeentityproperty_error;
		}

		(*pretvar)->lVal = (LONG)1;

		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
		{
			i = (int)ltemp;
		}

		if(!validanim(ent,i))
		{
			printf("\n Error, changeentityproperty({ent}, 'energycost', {subproperty}, {animation}, {value}): {animation} parameter invalid. Make sure the animation exists. \n");
			goto changeentityproperty_error;
		}

		if(varlist[2]->vt != VT_INTEGER)
		{
			if(varlist[2]->vt != VT_STR)
				printf("You must give a string value for energycost flag name.\n");
			goto changeentityproperty_error;
		}

		switch(varlist[2]->lVal)
		{
		case _cep_energycost_cost:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[4], &ltemp)))
				ent->modeldata.animation[i]->energycost.cost = (int)ltemp;
			break;
		}
		case _cep_energycost_disable:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[4], &ltemp)))
				ent->modeldata.animation[i]->energycost.disable = obor_profile_energy_disable_value((int)ltemp, obor_profile_build);
			break;
		}
		case _cep_energycost_mponly:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[4], &ltemp)))
				ent->modeldata.animation[i]->energycost.mponly = (int)ltemp;
			break;
		}
		default:
			printf("Unknown Energycost flag.\n");
			goto changeentityproperty_error;
		}
		break;
	}
    else
    {
		if(paramCount != 5)
		{
			printf("\n Error, changeentityproperty({ent}, 'energycost', {subproperty}, {animation}, {value}): Invalid or missing parameter. \n");
			goto changeentityproperty_error;
		}

		if(FAILED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
		{
			printf("\n Error, changeentityproperty has invalid animation id.\n");
			goto changeentityproperty_error;
		}

		i = (int)ltemp;

		if(!validanim(ent,i))
		{
			printf("\n Error, changeentityproperty({ent}, 'energycost', {subproperty}, {animation}, {value}): {animation} parameter invalid. Make sure the animation exists. \n");
			goto changeentityproperty_error;
		}

		if(varlist[2]->vt != VT_INTEGER)
		{
			printf("You must give a string value for energycost flag name.\n");
			goto changeentityproperty_error;
		}

		switch(varlist[2]->lVal)
		{
		case _cep_energycost_cost:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[4], &ltemp)))
				ent->modeldata.animation[i]->energycost.cost = (int)ltemp;
			break;
		}
		case _cep_energycost_disable:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[4], &ltemp)))
				ent->modeldata.animation[i]->energycost.disable = obor_profile_energy_disable_value((int)ltemp, obor_profile_build);
			break;
		}
		case _cep_energycost_mponly:
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[4], &ltemp)))
				ent->modeldata.animation[i]->energycost.mponly = (int)ltemp;
			break;
		}
		default:
			printf("Unknown Energycost flag.\n");
			goto changeentityproperty_error;
		}
		break;
	}
	case _ep_escapecount:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->escapecount = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->escapecount = (int)ltemp;
		break;
	}
	case _ep_escapehits:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.escapehits = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.escapehits = (int)ltemp;
		break;
	}
	case _ep_falldie:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.falldie = (int)ltemp;
		break;
	}
	case _ep_playerindex:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->playerindex = (int)ltemp;
		break;
	}
	case _ep_pain_time:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->pain_time = (int)ltemp;
		break;
	}
	case _ep_freezetime:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->freezetime = (int)ltemp;
		break;
	}
	case _ep_frozen:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->frozen = (int)ltemp;
		break;
	}
    case _ep_gfxshadow:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.gfxshadow = (int)ltemp;
		break;
	}
    case _ep_grabforce:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.grabforce = (int)ltemp;
		break;
	}
	case _ep_guardpoints:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.guardpoints.current = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.guardpoints.current = (int)ltemp;
		break;
	}
	case _ep_health:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->health = (int)ltemp;
			if(ent->health > ent->modeldata.health) ent->health = ent->modeldata.health;
			else if(ent->health < 0) ent->health = 0;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->health = (int)ltemp;
			if(ent->health > ent->modeldata.health) ent->health = ent->modeldata.health;
			else if(ent->health < 0) ent->health = 0;
		}
		break;
	}
	case _ep_hitbyid:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->hit_by_attack_id = (int)ltemp;
		break;
	}
    case _ep_hmapl:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
        {
            (*pretvar)->lVal = (LONG)1;
            entity *subject = obor_profile_build < 3742 ? self : ent;
            if(subject) subject->modeldata.maps.hide_start = ltemp;
        }
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
        {
            entity *subject = obor_profile_build < 3742 ? self : ent;
            if(subject) subject->modeldata.maps.hide_start = ltemp;
        }
		break;
	}
	case _ep_hmapu:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
        {
            (*pretvar)->lVal = (LONG)1;
            entity *subject = obor_profile_build < 3742 ? self : ent;
            if(subject) subject->modeldata.maps.hide_end = ltemp;
        }
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
        {
            entity *subject = obor_profile_build < 3742 ? self : ent;
            if(subject) subject->modeldata.maps.hide_end = ltemp;
        }
		break;
	}
	case _ep_hostile:
	{

		if(varlist[2]->vt == VT_INTEGER && paramCount==3 && ((uint32_t)varlist[2]->lVal&obor_entity_type_reserved())){ //trick for those who don't use string map
			ent->modeldata.hostile = varlist[2]->lVal;
			break;
		}

		ent->modeldata.hostile = 0;
		for(i=2; i<paramCount; i++)
		{
			if(varlist[i] && varlist[i]->vt == VT_INTEGER) // known entity type
			{
				ltemp = varlist[i]->lVal;
				/* AnyBOR: validate collision selector extent. */
				if((unsigned int)(int)ltemp >= sizeof(entitytypes) / sizeof(*entitytypes))
				{
					printf(obor_profile_build < 3607 ? "You must pass one or more string constants for entity type.\n" :
						"You must pass one or more string constants for hostile entity type.\n");
					goto changeentityproperty_error;
				}
				/* AnyBOR: native collision value follows. */

				ent->modeldata.hostile |= entitytypes[(int)ltemp];
			}
			else
			{
				printf(obor_profile_build < 3607 ? "You must pass one or more string constants for entity type.\n" :
                   "You must pass one or more string constants for hostile entity type.\n");
				goto changeentityproperty_error;
			}
		}

		break;
	}
	case _ep_iconposition:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.icon.x = (int)ltemp;
		if(paramCount>3 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
			ent->modeldata.icon.y = (int)ltemp;
		break;
	}
	case _ep_invincible:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->invincible = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->invincible = (int)ltemp;
		break;
	}
	case _ep_invinctime:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->invinctime = (int)ltemp;
		break;
	}
	case _ep_jugglepoints:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.jugglepoints.current = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.jugglepoints.current = (int)ltemp;
		break;
	}
	case _ep_jumpheight:
	{
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->modeldata.jumpheight = (float)dbltemp;
		break;
	}
	case _ep_knockdowncount:
    if(obor_profile_build < 3710)
    {
		if(varlist[2]->vt != VT_INTEGER)
		{
			if(varlist[2]->vt != VT_STR)
				printf("You must provide a string value for Knockdowncount subproperty:\n\
                        changeentityproperty({ent}, 'knockdowncount', {subproperty}, {value})\n\
                        ~'current'\n\
                        ~'max'\n\
                        ~'time'\n");
			goto changeentityproperty_error;
		}

		switch(varlist[2]->lVal)
		{
            case _cep_knockdowncount_current:
            {
                if(paramCount < 4) break;
                if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
                {
                    (*pretvar)->lVal = (LONG)1;
                    ent->knockdowncount = (float)dbltemp;
                }
				break;
            }
            case _cep_knockdowncount_max:
            {
                if(paramCount < 4) break;
                if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
                {
                    (*pretvar)->lVal = (LONG)1;
                    ent->modeldata.knockdowncount = (float)dbltemp;
                }
				break;
            case _cep_knockdowncount_time:
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
                {
                    (*pretvar)->lVal = (LONG)1;
                    ent->knockdowntime = (int)ltemp;
                }
				break;
            }
            default:
                printf("Unknown knockdowncount subproperty.\n");
                goto changeentityproperty_error;
		}
		break;
	}
    else
    {
		if(varlist[2]->vt != VT_INTEGER)
		{
			if(varlist[2]->vt != VT_STR)
				printf("You must provide a string value for Knockdowncount subproperty:\n\
                        changeentityproperty({ent}, 'knockdowncount', {subproperty}, {value})\n\
                        ~'current'\n\
                        ~'max'\n\
                        ~'time'\n");
			goto changeentityproperty_error;
		}

		switch(varlist[2]->lVal)
		{
            case _cep_knockdowncount_current:
            {
                if(paramCount < 4) break;
                if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
                    ent->knockdowncount = (float)dbltemp;
				break;
            }
            case _cep_knockdowncount_max:
            {
                if(paramCount < 4) break;
                if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
                    ent->modeldata.knockdowncount = (float)dbltemp;
				break;
            case _cep_knockdowncount_time:
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
                    ent->knockdowntime = (int)ltemp;
				break;
            }
            default:
                printf("Unknown knockdowncount subproperty.\n");
                goto changeentityproperty_error;
		}
		break;
	}
	case _ep_komap:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.maps.ko = (int)ltemp;
		}
		if(paramCount >= 4 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				ent->modeldata.maps.kotype = (int)ltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.maps.ko = (int)ltemp;
		if(paramCount >= 4 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
			ent->modeldata.maps.kotype = (int)ltemp;
		break;
	}
	case _ep_lifeposition:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.hpx = (int)ltemp;
		if(paramCount>3 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
			ent->modeldata.hpy = (int)ltemp;
		break;
	}
    case _ep_lifespancountdown:
	{
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->lifespancountdown = (float)dbltemp;
		break;
	}
    case _ep_attackthrottle:
	{
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->modeldata.attackthrottle = (float)dbltemp;
		break;
	}
    case _ep_attackthrottletime:
	{
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->modeldata.attackthrottletime = (float)dbltemp;
		break;
	}
    case _ep_map:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent_set_colourmap(ent, (int)ltemp);
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent_set_colourmap(ent, (int)ltemp);
		break;
	}
	case _ep_maptime:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->maptime = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->maptime = (int)ltemp;
		break;
	}
	case _ep_maxguardpoints:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.guardpoints.maximum = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.guardpoints.maximum = (int)ltemp;
		break;
	}
	case _ep_maxhealth:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.health = (int)ltemp;
			if(ent->modeldata.health < 0) ent->modeldata.health = 0; //OK, no need to have ot below 0
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.health = (int)ltemp;
			if(ent->modeldata.health < 0) ent->modeldata.health = 0; //OK, no need to have ot below 0
		}
		break;
	}
	case _ep_maxjugglepoints:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.jugglepoints.maximum = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.jugglepoints.maximum = (int)ltemp;
		break;
	}
	case _ep_maxmp:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.mp = (int)ltemp;
			if(ent->modeldata.mp < 0) ent->modeldata.mp = 0; //OK, no need to have ot below 0
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.mp = (int)ltemp;
			if(ent->modeldata.mp < 0) ent->modeldata.mp = 0; //OK, no need to have ot below 0
		}
		break;
	}
	case _ep_model:
    if(obor_profile_build < 3710)
    {
		if(varlist[2]->vt != VT_STR)
		{
			printf("You must give a string value for model name.\n");
			goto changeentityproperty_error;
		}
		tempstr = (char*)StrCache_Get(varlist[2]->strVal);
		if(paramCount > 3)
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				(*pretvar)->lVal = (LONG)1;
		}
		else
		{
			ltemp = (LONG)0;
			(*pretvar)->lVal = (LONG)1;
		}
		if((*pretvar)->lVal == (LONG)1) set_model_ex(ent, tempstr, -1, NULL, (int)ltemp);
		if(!ent->weapent) ent->weapent = ent;
		break;
	}
    else
    {
		if(varlist[2]->vt != VT_STR)
		{
			printf("You must give a string value for model name.\n");
			goto changeentityproperty_error;
		}
		tempstr = (char*)StrCache_Get(varlist[2]->strVal);
		if(paramCount > 3 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
		{
			set_model_ex(ent, tempstr, -1, NULL, (int)ltemp);
			if(!ent->weapent) ent->weapent = ent;
		}
		break;
	}
	case _ep_mp:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->mp = (int)ltemp;
			if(ent->mp > ent->modeldata.mp) ent->mp = ent->modeldata.mp;
			else if(ent->mp < 0) ent->mp = 0;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->mp = (int)ltemp;
			if(ent->mp > ent->modeldata.mp) ent->mp = ent->modeldata.mp;
			else if(ent->mp < 0) ent->mp = 0;
		}
		break;
	}
	case _ep_mpset:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.mp = (int)dbltemp;
		}
		if(paramCount >= 4 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
				ent->modeldata.mpstable = (int)dbltemp;
		}
		if(paramCount >= 5 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
				ent->modeldata.mpstableval = (int)dbltemp;
		}
		if(paramCount >= 6 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[5], &dbltemp)))
				ent->modeldata.mprate = (int)dbltemp;
		}
		if(paramCount >= 7 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[6], &dbltemp)))
				ent->modeldata.mpdroprate = (int)dbltemp;
		}
		if(paramCount >= 8 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[7], &dbltemp)))
				ent->modeldata.chargerate = (int)dbltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->modeldata.mp = (int)dbltemp;
		if(paramCount >= 4 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
			ent->modeldata.mpstable = (int)dbltemp;
		if(paramCount >= 5 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
			ent->modeldata.mpstableval = (int)dbltemp;
		if(paramCount >= 6 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[5], &dbltemp)))
			ent->modeldata.mprate = (int)dbltemp;
		if(paramCount >= 7 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[6], &dbltemp)))
			ent->modeldata.mpdroprate = (int)dbltemp;
		if(paramCount >= 8 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[7], &dbltemp)))
			ent->modeldata.chargerate = (int)dbltemp;
		break;
	}
	case _ep_name:
    if(obor_profile_build < 3710)
    {
		if(varlist[2]->vt != VT_STR)
		{
			printf("You must give a string value for entity name.\n");
			goto changeentityproperty_error;
		}
		snprintf(ent->name, sizeof(ent->name), "%s", (char*)StrCache_Get(varlist[2]->strVal));
		(*pretvar)->lVal = (LONG)1;
		break;
	}
    else
    {
		if(varlist[2]->vt != VT_STR)
		{
			printf("You must give a string value for entity name.\n");
			goto changeentityproperty_error;
		}
		snprintf(ent->name, sizeof(ent->name), "%s", (char*)StrCache_Get(varlist[2]->strVal));
		break;
	}
	case _ep_nameposition:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.namex = (int)ltemp;
		if(paramCount>3 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
			ent->modeldata.namey = (int)ltemp;
		break;
	}
    case _ep_nextanim:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->nextanim = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->nextanim = (int)ltemp;
		break;
	}
	case _ep_nextthink:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->nextthink = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->nextthink = (int)ltemp;
		break;
	}
	case _ep_no_adjust_base:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.no_adjust_base = (int)ltemp;
		break;
	}
	case _ep_noaicontrol:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->noaicontrol = (int)ltemp;
		break;
	}
	case _ep_nodieblink:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.nodieblink = (int)ltemp;
		break;
	}
    case _ep_nodrop:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.nodrop = (int)ltemp;
		break;
	}
	case _ep_nograb:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->nograb = (int)ltemp;
		break;
	}
	case _ep_nolife:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.nolife = (int)ltemp;
		break;
	}
	case _ep_nopain:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.nopain = (int)ltemp;
		break;
	}
    case _ep_offense:
    if(obor_profile_build < 3710)
    {
        if(!ent->modeldata.offense_factors) break;
		if(paramCount >= 4 &&
		   SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)) &&
		   ltemp < (LONG)MAX_ATKS && ltemp >= (LONG)0)
		{
			(*pretvar)->lVal = (LONG)1;
		}
		if((*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
				ent->modeldata.offense_factors[(int)ltemp] = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		break;
	}
    else
    {
        float *factors = obor_profile_build < 3710 ?
            ent->modeldata.offense_factors : ent->offense_factors;
        if(!factors) break;
		if(paramCount >= 4 &&
		   SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)) &&
		   ltemp < (LONG)MAX_ATKS && ltemp >= (LONG)0 &&
			SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
				factors[(int)ltemp] = (float)dbltemp;
		break;
	}
	case _ep_opponent:
	{
		ent->opponent = (entity*)varlist[2]->ptrVal;
		break;
	}
    case _ep_owner:
	{
		ent->owner = (entity*)varlist[2]->ptrVal;
		break;
	}
	case _ep_parent:
	{
		ent->parent = (entity*)varlist[2]->ptrVal;
		break;
	}
	case _ep_pathfindstep:
	{
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->modeldata.pathfindstep = (float)dbltemp;
		break;
	}
    case _ep_position:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->x = (float)dbltemp;
		}
		if(paramCount >= 4 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
				ent->z = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 5 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
				ent->a = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->x = (float)dbltemp;
		if(paramCount >= 4 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
			ent->z = (float)dbltemp;
		if(paramCount >= 5 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
			ent->a = (float)dbltemp;
		break;
	}
	case _ep_projectile:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->projectile = (int)ltemp;
		break;
	}
    case _ep_projectilehit:
	{
		if(varlist[2]->vt == VT_INTEGER && paramCount==3 && ((uint32_t)varlist[2]->lVal&obor_entity_type_reserved())){ //trick for those who don't use string map
			ent->modeldata.projectilehit = varlist[2]->lVal;
			break;
		}

		ent->modeldata.projectilehit = 0;

		for(i=2; i<paramCount; i++)
		{
			if(varlist[i] && varlist[i]->vt == VT_INTEGER) // known entity type
			{
				ltemp = varlist[i]->lVal;
				/* AnyBOR: validate collision selector extent. */
				if((unsigned int)(int)ltemp >= sizeof(entitytypes) / sizeof(*entitytypes))
				{
					printf(obor_profile_build < 3607 ? "You must pass one or more string constants for entity type.\n" :
						"You must pass one or more string constants for projectilehit entity type.\n");
					goto changeentityproperty_error;
				}
				/* AnyBOR: native collision value follows. */

				ent->modeldata.projectilehit |= entitytypes[(int)ltemp];
			}
			else
			{
				printf(obor_profile_build < 3607 ? "You must pass one or more string constants for entity type.\n" :
                   "You must pass one or more string constants for projectilehit entity type.\n");
				goto changeentityproperty_error;
			}
		}

		break;
	}
    case _ep_running:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.runspeed = (float)dbltemp;
		}
		if(paramCount >= 4 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
				ent->modeldata.runjumpheight = (float)dbltemp;
		}
		if(paramCount >= 5 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
				ent->modeldata.runjumpdist = (float)dbltemp;
		}
		if(paramCount >= 6 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[5], &dbltemp)))
				ent->modeldata.runhold = (int)dbltemp;
		}
		if(paramCount >= 7 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[6], &dbltemp)))
				ent->modeldata.runupdown = (int)dbltemp;
		}

		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->modeldata.runspeed = (float)dbltemp;
		if(paramCount >= 4 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
			ent->modeldata.runjumpheight = (float)dbltemp;
		if(paramCount >= 5 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
			ent->modeldata.runjumpdist = (float)dbltemp;
		if(paramCount >= 6 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[5], &dbltemp)))
			ent->modeldata.runhold = (int)dbltemp;
		if(paramCount >= 7 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[6], &dbltemp)))
			ent->modeldata.runupdown = (int)dbltemp;

		break;
	}
	case _ep_rush_count:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->rush[0] = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->rush[0] = (int)ltemp;
		break;
	}
	case _ep_rush_tally:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->rush[1] = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->rush[1] = (int)ltemp;
		break;
	}
	case _ep_rush_time:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->rushtime = (int)ltemp;
		break;
	}
	case _ep_score:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.score = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.score = (int)ltemp;
		break;
	}
	case _ep_scroll:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.scroll = (float)dbltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->modeldata.scroll = (float)dbltemp;
		break;
	}
	case _ep_seal:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->seal = (int)ltemp;
		break;
	}
	case _ep_sealtime:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->sealtime = (int)ltemp;
		break;
	}
    case _ep_setlayer:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.setlayer = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.setlayer = (int)ltemp;
		break;
	}
	case _ep_speed:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.speed = (float)dbltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->modeldata.speed = (float)dbltemp;
		break;
	}
	case _ep_spritea:
    if(obor_profile_build < 3710)
    {
	    if(varlist[2]->vt != VT_INTEGER)
		{
			if(varlist[2]->vt != VT_STR)
				printf("You must provide a string value for Sprite Array subproperty:\n\
                        changeentityproperty({ent}, 'spritea', {subproperty}, {animation ID}, {frame}, {value})\n\
                        ~'centerx'\n\
                        ~'centery'\n\
                        ~'file'\n\
                        ~'offsetx'\n\
                        ~'sprite'\n");
			goto changeentityproperty_error;
		}

        ltemp   = varlist[2]->lVal;
        if(paramCount < 5 || !varlist[3] || !varlist[4] ||
           varlist[3]->vt != VT_INTEGER || varlist[4]->vt != VT_INTEGER ||
           varlist[3]->lVal < 0 || (uint64_t)varlist[3]->lVal > INT_MAX ||
           varlist[4]->lVal < 0 || (uint64_t)varlist[4]->lVal > INT_MAX ||
           !ent->modeldata.animation) break;


        /*
        Failsafe checks. Any attempt to access a sprite property on invalid frame would cause instant shutdown.
        */
        if(paramCount < 5 || !validanim(ent, varlist[3]->lVal) ||
           varlist[4]->lVal < 0 ||
           varlist[4]->lVal >= ent->modeldata.animation[varlist[3]->lVal]->numframes ||
           !ent->modeldata.animation[varlist[3]->lVal]->sprite)
        {
            break;
        }

        if(!ent->modeldata.animation[varlist[3]->lVal]->sprite) break;
        i = ent->modeldata.animation[varlist[3]->lVal]->sprite[varlist[4]->lVal];
        if(!sprite_map || i < 0 || i >= sprite_map_max_items || (uint64_t)i >= sprites_loaded) break;   //Get sprite index.
        if(!sprite_map || i < 0 || i >= sprite_map_max_items || (unsigned int)i >= sprites_loaded) break;

		switch(ltemp)
		{
            case _cep_spritea_centerx:
            {
                if(paramCount < 6 || !varlist[5]) break;
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[5], &ltemp)))
                {
                    sprite_map[i].centerx = (int)ltemp;
                    (*pretvar)->lVal = (LONG)1;
                }
                break;
            }
            case _cep_spritea_centery:
            {
                if(paramCount < 6 || !varlist[5]) break;
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[5], &ltemp)))
                {
                    sprite_map[i].centery = (int)ltemp;
                    (*pretvar)->lVal = (LONG)1;
                }
                break;
            }
            case _cep_spritea_file:
            {
                if(paramCount < 6 || !varlist[5]) break;
                if(varlist[5]->vt != VT_STR)
                {
                    printf("You must provide a string value for file name.\n");
                    goto changeentityproperty_error;
                }
                if(!obor_script_sprite_filename(sprite_map[i].node,
                    StrCache_GetIfPresent(varlist[5]->strVal))) break;
                (*pretvar)->lVal = (LONG)1;
                break;
            }
			
            case _cep_spritea_offsetx:
            {
                if(obor_profile_build >= 3609)
                {
                    printf("Unknown Sprite Array subproperty.\n");
                    goto changeentityproperty_error;
                }
                if(paramCount < 6 || !varlist[5]) break;
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[5], &ltemp)))
                {
                    sprite_map[i].ofsx = (int)ltemp;
                    (*pretvar)->lVal = (LONG)1;
                }
                break;
            }
            case _cep_spritea_offsety:
            {
                if(obor_profile_build >= 3609)
                {
                    printf("Unknown Sprite Array subproperty.\n");
                    goto changeentityproperty_error;
                }
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
                {
                    sprite_map[i].ofsy = (int)ltemp;
                    (*pretvar)->lVal = (LONG)1;
                }
                break;
            }
            case _cep_spritea_sprite:
            {
                if(paramCount < 6 || !varlist[5]) break;
                if(varlist[5]->vt != VT_PTR && varlist[5]->vt != VT_EMPTY) break;
                if(!sprite_map[i].node) break;
                if(obor_profile_build < 3609)
                    sprite_map[i].profile_sprite = (VOID*)varlist[5]->ptrVal;
                else
                    sprite_map[i].node->sprite = (VOID*)varlist[5]->ptrVal;
                (*pretvar)->lVal = (LONG)1;
                break;
            }
            default:
                printf("Unknown Sprite Array subproperty.\n");
                goto changeentityproperty_error;
		}
		break;
	}
    else
    {
	    if(varlist[2]->vt != VT_INTEGER)
		{
			if(varlist[2]->vt != VT_STR)
				printf("You must provide a string value for Sprite Array subproperty:\n\
                        changeentityproperty({ent}, 'spritea', {subproperty}, {animation ID}, {frame}, {value})\n\
                        ~'centerx'\n\
                        ~'centery'\n\
                        ~'file'\n\
                        ~'offsetx'\n\
                        ~'sprite'\n");
			goto changeentityproperty_error;
		}

        ltemp   = varlist[2]->lVal;
        if(paramCount < 5 || !varlist[3] || !varlist[4] ||
           varlist[3]->vt != VT_INTEGER || varlist[4]->vt != VT_INTEGER ||
           varlist[3]->lVal < 0 || (uint64_t)varlist[3]->lVal > INT_MAX ||
           varlist[4]->lVal < 0 || (uint64_t)varlist[4]->lVal > INT_MAX ||
           !ent->modeldata.animation) break;

        /*
        Failsafe checks. Any attempt to access a sprite property on invalid frame would cause instant shutdown.
        */
        if(paramCount < 5 || !validanim(ent, varlist[3]->lVal) ||
           varlist[4]->lVal < 0 ||
           varlist[4]->lVal >= ent->modeldata.animation[varlist[3]->lVal]->numframes ||
           !ent->modeldata.animation[varlist[3]->lVal]->sprite)
        {
            break;
        }

        i = ent->modeldata.animation[varlist[3]->lVal]->sprite[varlist[4]->lVal];   //Get sprite index.
        if(!sprite_map || i < 0 || i >= sprite_map_max_items || (unsigned int)i >= sprites_loaded) break;

		switch(ltemp)
		{
            case _cep_spritea_centerx:
            {
                if(paramCount < 6 || !varlist[5]) break;
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[5], &ltemp)))
                    sprite_map[i].centerx = (int)ltemp;
                break;
            }
            case _cep_spritea_centery:
            {
                if(paramCount < 6 || !varlist[5]) break;
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[5], &ltemp)))
                    sprite_map[i].centery = (int)ltemp;
                break;
            }
            case _cep_spritea_file:
            {
                if(paramCount < 6 || !varlist[5]) break;
                if(varlist[5]->vt != VT_STR)
                {
                    printf("You must provide a string value for file name.\n");
                    goto changeentityproperty_error;
                }
                if(!obor_script_sprite_filename(sprite_map[i].node,
                    StrCache_GetIfPresent(varlist[5]->strVal))) break;
                break;
            }
			/*
            case _cep_spritea_offsetx:
            {
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[5], &ltemp)))
                {
                    sprite_map[i].ofsx = (int)ltemp;
                    (*pretvar)->lVal = (LONG)1;
                }
                break;
            }
            case _cep_spritea_offsety:
            {
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
                {
                    sprite_map[i].ofsy = (int)ltemp;
                    (*pretvar)->lVal = (LONG)1;
                }
                break;
            }*/
            case _cep_spritea_sprite:
            {
                if(paramCount < 6 || !varlist[5]) break;
                if(varlist[5]->vt != VT_PTR && varlist[5]->vt != VT_EMPTY) break;
                if(!sprite_map[i].node) break;
                sprite_map[i].node->sprite = (VOID*)varlist[5]->ptrVal;
                break;
            }
            default:
                printf("Unknown Sprite Array subproperty.\n");
                goto changeentityproperty_error;
		}
		break;
	}
	case _ep_stalltime:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->stalltime = (int)ltemp;
		break;
	}
    case _ep_releasetime:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->releasetime = (int)ltemp;
		break;
	}
	case _ep_stats:
	{
		if(paramCount<5) break;
        if(varlist[3]->vt == VT_DECIMAL &&
           !(varlist[3]->dblVal > -1.0 && varlist[3]->dblVal <
             (DOUBLE)(sizeof(ent->stats) / sizeof(ent->stats[0])))) break;

		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)) &&
           ltemp >= 0 && (size_t)ltemp < sizeof(ent->stats) / sizeof(ent->stats[0]))
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
			{
				switch(varlist[2]->lVal)
				{
					default:
						ent->modeldata.stats[(int)ltemp] = (float)dbltemp;
						break;
					case 1:
						ent->stats[(int)ltemp] = (float)dbltemp;
						break;
				}
			}
		}
		break;
	}
	case _ep_staydown:
	{
		if(varlist[2]->vt != VT_INTEGER)
		{
			if(varlist[2]->vt != VT_STR)
				printf("You must provide a string value for Staydown subproperty:\n\
                        changeentityproperty({ent}, 'staydown', {subproperty}, {value})\n\
                        ~'rise'\n\
                        ~'riseattack'\n\
                        ~'riseattack_stall'\n");
			goto changeentityproperty_error;
		}
		if(paramCount<4) break;

		switch(varlist[2]->lVal)
		{
            case _cep_staydown_rise:
            {
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
                    ent->staydown.rise = (int)ltemp;
                break;
            }
            case _cep_staydown_riseattack:
            {
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
                    ent->staydown.riseattack = (int)ltemp;
                break;
            }
            case _cep_staydown_riseattack_stall:
            {
                if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
                    ent->staydown.riseattack_stall = (int)ltemp;
                break;
            }
            default:
                printf("Unknown Staydown subproperty.\n");
                goto changeentityproperty_error;
		}
		break;
	}
    case _ep_stealth:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.stealth.hide = (int)ltemp;
		break;
	}
    case _ep_subentity:
	{
		if(ent->subentity) ent->subentity->parent = NULL;
		ent->subentity = (entity*)varlist[2]->ptrVal;
		if(ent->subentity) ent->subentity->parent = ent;
		break;
	}
    case _ep_subject_to_gravity:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.subject_to_gravity = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.subject_to_gravity = (int)ltemp;
		break;
	}
	case _ep_subject_to_hole:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.subject_to_hole = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.subject_to_hole = (int)ltemp;
		break;
	}
	case _ep_subject_to_maxz:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.subject_to_maxz = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.subject_to_maxz = (int)ltemp;
		break;
	}
	case _ep_subject_to_minz:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.subject_to_minz = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.subject_to_minz = (int)ltemp;
		break;
	}
	case _ep_subject_to_obstacle:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.subject_to_obstacle = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.subject_to_obstacle = (int)ltemp;
		break;
	}
	case _ep_subject_to_platform:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.subject_to_platform = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.subject_to_platform = (int)ltemp;
		break;
	}
	case _ep_subject_to_screen:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.subject_to_screen = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.subject_to_screen = (int)ltemp;
		break;
	}
	case _ep_subject_to_wall:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.subject_to_wall = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.subject_to_wall = (int)ltemp;
		break;
	}
	case _ep_takeaction:
    if(obor_profile_build < 3727)
    {
		if(varlist[2]->vt == VT_STR)
		{ // not a known action; if it were it would been mapped by mapstrings
			ent->takeaction = NULL;
			break;
		}
		else if(varlist[2]->vt != VT_INTEGER)
		{
			printf("You must give a string value for action type.\n");
			goto changeentityproperty_error;
		}

		// otherwise, the parameter is a known action
		ltemp = varlist[2]->lVal;
		if((ltemp >= 0) && (ltemp < _cep_ta_the_end))
		{
			ent->takeaction = actions[(int)ltemp];
		}

		break;
	}
    else
    {
		//if(varlist[2]->vt == VT_STRING)
		if(varlist[2]->vt == VT_EMPTY)
		{// UT: changed this to only accept NULL(), otherwise the log file is filled with warnings
			ent->takeaction = NULL;
			break;
		}
		else if(varlist[2]->vt != VT_INTEGER)
		{
			printf("You must give a string value for action type.\n");
			goto changeentityproperty_error;
		}

		// otherwise, the parameter is a known action
		ltemp = varlist[2]->lVal;
		if((ltemp >= 0) && (ltemp < _cep_ta_the_end))
		{
			ent->takeaction = actions[(int)ltemp];
		}

		break;
	}
	case _ep_think:
    if(obor_profile_build < 3727)
    {
		if(varlist[2]->vt == VT_STR)
		{ // not a known action; if it were it would been mapped by mapstrings
			//ent->think = NULL;
			break;
		}
		else if(varlist[2]->vt != VT_INTEGER)
		{
			printf("You must give a string value for think type.\n");
			goto changeentityproperty_error;
		}

		// otherwise, the parameter is a known action
		ltemp = varlist[2]->lVal;
		if((ltemp >= 0) && (ltemp < _cep_th_the_end))
		{
			ent->think = think[(int)ltemp];
		}

		break;
	}
    else
    {
		//if(varlist[2]->vt == VT_STRING)
		if(varlist[2]->vt == VT_EMPTY)
		{ // UT: changed this to only accept NULL(), otherwise the log file is filled with warnings
			break;
		}
		else if(varlist[2]->vt != VT_INTEGER)
		{
			printf("You must give a string value for think type.\n");
			goto changeentityproperty_error;
		}

		// otherwise, the parameter is a known action
		ltemp = varlist[2]->lVal;
		if((ltemp >= 0) && (ltemp < _cep_th_the_end))
		{
			ent->think = think[(int)ltemp];
		}

		break;
	}
	case _ep_thold:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.thold = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.thold = (int)ltemp;
		break;
	}
	case _ep_throwdamage:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.throwdamage = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.throwdamage = (int)ltemp;
		break;
	}
	case _ep_throwdist:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.throwdist = (float)dbltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->modeldata.throwdist = (float)dbltemp;
		break;
	}
	case _ep_throwframewait:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ent->modeldata.throwframewait = (int)ltemp;
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->modeldata.throwframewait = (int)ltemp;
		break;
	}
	case _ep_throwheight:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->modeldata.throwheight = (float)dbltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->modeldata.throwheight = (float)dbltemp;
		break;
	}
	case _ep_tosstime:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->toss_time = (int)ltemp;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
			ent->toss_time = (int)ltemp;
		break;
	}
	case _ep_trymove:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			if(ltemp == 1)
				 ent->trymove = common_trymove;
			else if(ltemp == 2)
				 ent->trymove = player_trymove;
			else
				 ent->trymove = NULL;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			if(ltemp == 1)
				 ent->trymove = common_trymove;
			else if(ltemp == 2)
				 ent->trymove = player_trymove;
			else
				 ent->trymove = NULL;
		}
		break;
	}
	case _ep_type:
	{
		if(varlist[2]->vt != VT_INTEGER)
		{
			printf("You must provide a type constant for type.\n");
			goto changeentityproperty_error;
		}

		ltemp = varlist[2]->lVal;
        ent->modeldata.type = (int)ltemp;

		break;
	}
    case _ep_velocity:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			ent->xdir = (float)dbltemp;
		}
		if(paramCount >= 4 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
				ent->zdir = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		if(paramCount >= 5 && (*pretvar)->lVal == (LONG)1)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
				ent->tossv = (float)dbltemp;
			else (*pretvar)->lVal = (LONG)0;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp)))
			ent->xdir = (float)dbltemp;
		if(paramCount >= 4 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)))
			ent->zdir = (float)dbltemp;
		if(paramCount >= 5 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[4], &dbltemp)))
			ent->tossv = (float)dbltemp;
		break;
	}
	case _ep_weapon:
    if(obor_profile_build < 3710)
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			if(paramCount > 3)
			{
				if(FAILED(ScriptVariant_IntegerValue(varlist[3], &ltemp2))) break;
				(*pretvar)->lVal = (LONG)1;
			}
			else
			{
				ltemp2 = (LONG)0;
				(*pretvar)->lVal = (LONG)1;
			}
			set_weapon(ent, (int)ltemp, (int)ltemp2);
			(*pretvar)->lVal = (LONG)1;
		}
		break;
	}
    else
    {
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			ltemp2 = (LONG)0;
			if(paramCount < 4 ||  SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp2)))
				set_weapon(ent, (int)ltemp, (int)ltemp2);
		}
		break;
	}
	default:
		//printf("Property name '%s' is not supported by function changeentityproperty.\n", propname);
		goto changeentityproperty_error;
		break;
	}

	return S_OK;
changeentityproperty_error:
    *pretvar = NULL;
	return E_FAIL;
}

//tossentity(entity, height, speedx, speedz)
HRESULT openbor_tossentity(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	entity* ent = NULL;
	DOUBLE height=0, speedx=0, speedz=0;

    if(!pretvar) return E_FAIL;
	if(paramCount < 1) goto toss_error;

	ent = varlist && varlist[0] && varlist[0]->vt == VT_PTR
        ? (entity *)varlist[0]->ptrVal : NULL; //retrieve the entity
    if(!ent)
    {
        if(obor_profile_build >= 3641) goto toss_error;
        if(!*pretvar) return E_FAIL;
        ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
        (*pretvar)->lVal = (LONG)0;
        return S_OK;
    }

	if(!*pretvar) return E_FAIL;
	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)1;

    if(paramCount >= 2 && FAILED(ScriptVariant_DecimalValue(varlist[1], &height)) &&
       obor_profile_build < 3641)
    {
        (*pretvar)->lVal = (LONG)0;
        return S_OK;
    } 
    if(paramCount >= 3 && FAILED(ScriptVariant_DecimalValue(varlist[2], &speedx)) &&
       obor_profile_build < 3641)
    {
        (*pretvar)->lVal = (LONG)0;
        return S_OK;
    }
    if(paramCount >= 4 && FAILED(ScriptVariant_DecimalValue(varlist[3], &speedz)) &&
       obor_profile_build < 3641)
    {
        (*pretvar)->lVal = (LONG)0;
        return S_OK;
    }

	ent->xdir = (float)speedx;
	ent->zdir = (float)speedz;
	toss(ent, (float)height);
	return S_OK;

toss_error:
    if(obor_profile_build >= 3641)
    {
        printf("Function tossentity(entity,height, speedx, speedz) requires at least a valid entity handle.\n");
    }
	*pretvar = NULL;
	return E_FAIL;
}

// ===== getplayerproperty =====
enum playerproperty_enum {
	_pp_colourmap,
	_pp_credits,
	_pp_ent,
	_pp_entity,
	_pp_keys,
	_pp_lives,
	_pp_name,
	_pp_playkeys,
	_pp_score,
	_pp_weapon,
	_pp_weaponum,
	_pp_the_end,
};

/* Logical numeric domains stay distinct from the native colourmap table. */
static int obor_player_property_native(int property)
{
    if(obor_profile_build < 3683)
    {
        if((unsigned)property >= 10u) return _pp_the_end;
        ++property;
    }
    return property;
}

static int obor_player_get_property_native(int property)
{
    static const int before_merge[] = {
        _pp_credits, _pp_ent, _pp_entity, _pp_keys, _pp_lives,
        _pp_name, _pp_playkeys, _pp_score, _pp_weaponum,
    };
    if(obor_profile_build < 3682)
        return (unsigned)property < sizeof(before_merge)/sizeof(*before_merge) ?
            before_merge[property] : _pp_the_end;
    return obor_player_property_native(property);
}

static int obor_player_set_property_native(int property)
{
    static const int before_merge[] = {
        _pp_credits, _pp_lives, _pp_name, _pp_playkeys, _pp_score, _pp_weapon,
    };
    if(obor_profile_build < 3682)
        return (unsigned)property < sizeof(before_merge)/sizeof(*before_merge) ?
            before_merge[property] : _pp_the_end;
    return obor_player_property_native(property);
}

void mapstrings_playerproperty(ScriptVariant** varlist, int paramCount)
{
	char* propname;
	int prop;

	static const char* proplist[] = {
		"colourmap",
		"credits",
		"ent",
		"entity",
		"keys",
		"lives",
		"name",
		"playkeys",
		"score",
		"weapon",
		"weaponum",
	};

    static const char* before_colourmap[] = {
        "credits", "ent", "entity", "keys", "lives", "name",
        "playkeys", "score", "weapon", "weaponum",
    };
    const char **names = proplist;
    int count = _pp_the_end;
    if(obor_profile_build < 3683)
    {
        names = before_colourmap;
        count = sizeof(before_colourmap) / sizeof(*before_colourmap);
    }

	if(paramCount < 2) return;

	// property name
	MAPSTRINGS(varlist[1], names, count,
		"Player property name '%s' is not supported yet.\n");
}

void mapstrings_getplayerproperty(ScriptVariant** varlist, int paramCount)
{
    char* propname;
    int prop;
    static const char* names[] = {
        "credits", "ent", "entity", "keys", "lives", "name",
        "playkeys", "score", "weaponum",
    };
    if(obor_profile_build >= 3682)
    {
        mapstrings_playerproperty(varlist, paramCount);
        return;
    }
    if(paramCount < 2) return;
    MAPSTRINGS(varlist[1], names, sizeof(names)/sizeof(*names),
        "Property name '%s' is not supported by function getplayerproperty.\n");
}

void mapstrings_changeplayerproperty(ScriptVariant** varlist, int paramCount)
{
    char* propname;
    int prop;
    static const char* names[] = {
        "credits", "lives", "name", "playkeys", "score", "weapon",
    };
    if(obor_profile_build >= 3682)
    {
        mapstrings_playerproperty(varlist, paramCount);
        return;
    }
    if(paramCount < 3) return;
    MAPSTRINGS(varlist[1], names, sizeof(names)/sizeof(*names),
        "Property name '%s' is not supported by function changeplayerproperty.\n");
}

//getplayerproperty(index, propname);
HRESULT openbor_getplayerproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ltemp;
	int index;
	entity* ent = NULL;
	int prop = -1;
	ScriptVariant* arg = NULL;

    if(!pretvar) return E_FAIL;
	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

    if(!varlist || !varlist[0] || !varlist[1] || !*pretvar ||
       (varlist[1]->vt == VT_STR && !StrCache_GetIfPresent(varlist[1]->strVal)))
    {
        *pretvar = NULL;
        return E_FAIL;
    }
	mapstrings_getplayerproperty(varlist, paramCount);
	ScriptVariant_Clear(*pretvar);

	arg = varlist[0];
	if(FAILED(ScriptVariant_IntegerValue(arg, &ltemp)))
	{
		index = 0;
	} else index = (int)ltemp;


    if(index < 0 || index >= MAX_PLAYERS)
    {
        *pretvar = NULL;
        return E_FAIL;
    }
	ent = player[index].ent;
    if(obor_profile_build < 3682 && !ent) return S_OK;

	arg = varlist[1];
	if(arg->vt!=VT_INTEGER)
	{
		if(arg->vt!=VT_STR)
			printf("Function call getplayerproperty has invalid propery name parameter, it must be a string value.\n");
		*pretvar = NULL;
		return E_FAIL;
	}
	prop = obor_player_get_property_native(arg->lVal);

	switch(prop)
	{
	case _pp_ent:
	case _pp_entity:
	{
		if(!ent) ScriptVariant_Clear(*pretvar); // player not spawned
		else {
			ScriptVariant_ChangeType(*pretvar, VT_PTR);
			(*pretvar)->ptrVal = (VOID*)ent;
		}
		break;
	}
	case _pp_name:
	{
        if(!memchr(player[index].name, 0, sizeof(player[index].name)))
        {
            *pretvar = NULL;
            return E_FAIL;
        }
		ScriptVariant_ChangeType(*pretvar, VT_STR);
        if(!StrCache_GetIfPresent((*pretvar)->strVal))
        {
            *pretvar = NULL;
            return E_FAIL;
        }
		strncpy(StrCache_Get((*pretvar)->strVal), (char*)player[index].name, MAX_STR_VAR_LEN);
		break;
	}
	case _pp_colourmap:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)player[index].colourmap;
		break;
	}
	case _pp_score:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)player[index].score;
		break;
	}
	case _pp_lives:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)player[index].lives;
		break;
	}
	case _pp_playkeys:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)player[index].playkeys;
		break;
	}
	case _pp_keys:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)player[index].keys;
		break;
	}
	case _pp_credits:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		if(noshare) (*pretvar)->lVal = (LONG)obor_arcade_held_credits(index);
		else        (*pretvar)->lVal = credits;
		break;
	}
	case _pp_weaponum:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)player[index].weapnum;
		break;
	}
	//this property is not known
	//default:{
	//  .....
	//}
	}
	return S_OK;
}


//changeplayerproperty(index, propname, value[, value2, value3,...]);
HRESULT openbor_changeplayerproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ltemp, ltemp2;
	int index;
	entity* ent = NULL;
	int prop = -1;
	char* tempstr = NULL;
	ScriptVariant* arg = NULL;

    if(!pretvar) return E_FAIL;
	if(paramCount < 3)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

    if(!varlist || !varlist[0] || !varlist[1] || !*pretvar ||
       (varlist[1]->vt == VT_STR && !StrCache_GetIfPresent(varlist[1]->strVal)))
    {
        *pretvar = NULL;
        return E_FAIL;
    }
	mapstrings_changeplayerproperty(varlist, paramCount);
	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)1;
	arg = varlist[0];
	if(FAILED(ScriptVariant_IntegerValue(arg, &ltemp)))
	{
		index = 0;
	} else index = (int)ltemp;

    if(index < 0 || index >= MAX_PLAYERS)
    {
        *pretvar = NULL;
        return E_FAIL;
    }
	ent = player[index].ent;
    if(obor_profile_build < 3682 && !ent) return S_OK;

	if(varlist[1]->vt != VT_INTEGER)
	{
		if(varlist[1]->vt != VT_STR)
			printf("You must give a string value for player property name.\n");
		return E_FAIL;
	}
	prop = obor_player_set_property_native(varlist[1]->lVal);

	arg = varlist[2];
    if(!arg)
    {
        *pretvar = NULL;
        return E_FAIL;
    }

	//change the model
	switch(prop)
	{
	case _pp_ent:
	case _pp_entity:
	{
		if(arg->vt==VT_PTR)
		{
			player[index].ent = (entity*)arg->ptrVal;
			(*pretvar)->lVal = (LONG)1;
		}
		else (*pretvar)->lVal = (LONG)0;
		break;
	}
	case _pp_weapon:
	{
		if(!ent) {
			(*pretvar)->lVal = (LONG)0;
		}
		else if(SUCCEEDED(ScriptVariant_IntegerValue(arg,&ltemp))){
			if(paramCount > 3)
			{
				arg = varlist[3];
				if(!arg || FAILED(ScriptVariant_IntegerValue(arg, &ltemp2)))
                {
                    (*pretvar)->lVal = (LONG)0;
                    break;
                }
                (*pretvar)->lVal = (LONG)1;
			}
			else
			{
				ltemp2 = (LONG)0;
				(*pretvar)->lVal = (LONG)1;
			}
			set_weapon(player[index].ent, (int)ltemp, (int)ltemp2);
			(*pretvar)->lVal = (LONG)1;
		}
		else (*pretvar)->lVal = (LONG)0;
		break;
	}
	case _pp_name:
	{
		if(arg->vt != VT_STR)
		{
			//printf();
			return E_FAIL;
		}
		tempstr = (char *)StrCache_GetIfPresent(arg->strVal);
        if(!tempstr || strlen(tempstr) >= sizeof(player[index].name))
        {
            *pretvar = NULL;
            return E_FAIL;
        }
		strcpy(player[index].name, tempstr);
		(*pretvar)->lVal = (LONG)1;
		break;
	}
	case _pp_colourmap:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg,&ltemp)))
			player[index].colourmap = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	}
	case _pp_score:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg,&ltemp)))
		{
			if(ltemp < 0) ltemp = 0;
			else if(ltemp > 999999999) ltemp = 999999999;
			player[index].score = (unsigned int)ltemp;
		}
		else (*pretvar)->lVal = (LONG)0;
		break;
	}
	case _pp_lives:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg,&ltemp)))
			player[index].lives = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	}
	case _pp_playkeys:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg,&ltemp)))
			player[index].playkeys = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	}
	case _pp_credits:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg,&ltemp)))
		{
			/* Arcade credits belong to the machine. */
			if(obor_system_type)
				break;
		   	if(noshare) player[index].credits = (int)ltemp;
			else        credits = (int)ltemp;
		}
		else (*pretvar)->lVal = (LONG)0;
		break;
	}
	//this property is not known, so return 0
	//default:
	//    (*pretvar)->lVal = (LONG)0;
	}

	return S_OK;
}

//checkhole(x,z), return 1 if there's hole here
HRESULT openbor_checkhole(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	ScriptVariant* arg = NULL;
	DOUBLE x, z;

	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)0;

	arg = varlist[0];
	if(FAILED(ScriptVariant_DecimalValue(arg, &x)))
		return S_OK;

	arg = varlist[1];
	if(FAILED(ScriptVariant_DecimalValue(arg, &z)))
		return S_OK;

	(*pretvar)->lVal = (LONG)(checkhole((float)x, (float)z) && checkwall((float)x, (float)z)<0);
	return S_OK;
}

//checkwall(x,z), return wall height, or 0
HRESULT openbor_checkwall(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	ScriptVariant* arg = NULL;
	DOUBLE x, z;
	int wall;

	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
	(*pretvar)->dblVal = (DOUBLE)0;

	arg = varlist[0];
	if(FAILED(ScriptVariant_DecimalValue(arg, &x)))
		return S_OK;

	arg = varlist[1];
	if(FAILED(ScriptVariant_DecimalValue(arg, &z)))
		return S_OK;

	if((wall=checkwall_below((float)x, (float)z, 100000))>=0)
	{
		(*pretvar)->dblVal = (DOUBLE)level->walls[wall][7];
	}
	return S_OK;
}

//checkplatformbelow(x,z,a), return the highest platfrom entity below
HRESULT openbor_checkplatformbelow(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	ScriptVariant* arg = NULL;
	DOUBLE x, z, a;

	if(paramCount < 3)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
	(*pretvar)->dblVal = (DOUBLE)0;

	arg = varlist[0];
	if(FAILED(ScriptVariant_DecimalValue(arg, &x)))
		return S_OK;

	arg = varlist[1];
	if(FAILED(ScriptVariant_DecimalValue(arg, &z)))
		return S_OK;

	arg = varlist[2];
	if(FAILED(ScriptVariant_DecimalValue(arg, &a)))
		return S_OK;

	ScriptVariant_ChangeType(*pretvar, VT_PTR);
	(*pretvar)->ptrVal = (VOID*)check_platform_below((float)x,(float)z,(float)a, NULL);
	return S_OK;
}

static s_filestream *obor_filestream_table(void)
{
    return obor_profile_build < 3537 ? obor_filestream_level_table() : filestreams;
}

static int obor_filestream_reserve(int count)
{
    s_filestream *grown;
    if(count < 0 || numfilestreams < 0 ||
        (numfilestreams && !filestreams)) return 0;
    if(count <= numfilestreams) return 1;
    if((size_t)count > (size_t)-1 / sizeof(*filestreams)) return 0;
    grown = realloc(filestreams, (size_t)count * sizeof(*filestreams));
    if(!grown) return 0;
    memset(grown + numfilestreams, 0,
        (size_t)(count - numfilestreams) * sizeof(*grown));
    filestreams = grown;
    numfilestreams = count;
    return 1;
}

static int obor_filestream_prepare(void)
{
    if(obor_profile_build < 3537) return obor_filestream_level_table() != NULL;
    if(obor_profile_build < 3739)
        return obor_filestream_reserve(LEVEL_MAX_FILESTREAMS);
    return numfilestreams >= 0 && (!numfilestreams || filestreams);
}

static int obor_filestream_next_slot(void)
{
    int i, count;
    s_filestream *table;
    if(!obor_filestream_prepare()) return -1;
    count = obor_profile_build < 3537 ? LEVEL_MAX_FILESTREAMS : numfilestreams;
    table = obor_filestream_table();
    for(i = 0; i < count; ++i)
        if(!table[i].buf) return i;
    if(obor_profile_build < 3739 || numfilestreams == INT_MAX ||
        !obor_filestream_reserve(numfilestreams + 1)) return -1;
    return numfilestreams - 1;
}

static int obor_filestream_index(int index)
{
    return index >= 0 && obor_filestream_prepare() && index < (obor_profile_build < 3537 ? LEVEL_MAX_FILESTREAMS : numfilestreams);
}

static int obor_filestream_buffer(int index, int at_position)
{
    size_t start;
    s_filestream *stream;
    if(!obor_filestream_index(index)) return 0;
    stream = &obor_filestream_table()[index];
    if(!stream->buf || !stream->obor_capacity ||
        (at_position && stream->pos < 0)) return 0;
    start = at_position ? (size_t)stream->pos : 0;
    return start < stream->obor_capacity &&
        memchr(stream->buf + start, 0, stream->obor_capacity - start) != NULL;
}

void obor_filestream_level_clear(void)
{
    int i;
    if(obor_profile_build >= 3739) return;
    for(i = 0; filestreams && i < numfilestreams; ++i)
    {
        free(filestreams[i].buf);
        filestreams[i].buf = NULL;
        filestreams[i].obor_capacity = 0;
    }
}

HRESULT openbor_openfilestream(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || !*pretvar) { if(pretvar) *pretvar = NULL; return E_FAIL; }
    if(obor_profile_build >= 3538) ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
    if(paramCount < 1 || !varlist || !varlist[0])
    {
        *pretvar = NULL;
        return E_FAIL;
    }
    if(paramCount > 1 && !varlist[1]) { *pretvar = NULL; return E_FAIL; }

	char* filename = NULL;
	ScriptVariant* arg = NULL;
	LONG location = 0;
	int fsindex;

	FILE *handle = NULL;
	char path[256] = {""};
	char tmpname[256] = {""};
	long size;



	if(paramCount < 1)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

    if(obor_profile_build >= 3560) ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
    else ScriptVariant_Clear(*pretvar);

	arg = varlist[0];
	if(arg->vt!=VT_STR)
	{
		printf("Filename for openfilestream must be a string.\n");
		*pretvar = NULL;
		return E_FAIL;
	}

	filename = (char*)StrCache_Get(arg->strVal);

	if(paramCount > 1)
	{
		arg = varlist[1];
        if(FAILED(ScriptVariant_IntegerValue(arg, &location)))
        {
            if(obor_profile_build < 3538) return S_OK;
            *pretvar = NULL;
            return E_FAIL;
        }
	}

    fsindex = obor_filestream_next_slot();
    if(fsindex < 0)
    {
        printf("Maximum file streams exceeded.\n");
        *pretvar = NULL;
        return E_FAIL;
    }
    s_filestream *filestreams = obor_filestream_table();

	// Load file from saves directory if specified
	if(location)
	{
		getBasePath(path, "Saves", 0);
        if(obor_profile_build >= 3538)
        {
            getPakName(tmpname, sizeof(tmpname), -1);
            if(!obor_pak_path_append(path, sizeof(path), tmpname)) return E_FAIL;
        }
		if(!obor_pak_path_append(path, sizeof(path), "/")) return E_FAIL;
		if(!obor_pak_path_append(path, sizeof(path), filename)) return E_FAIL;
		//printf("open path: %s", path);
#ifndef DC
		if(!(fileExists(path)))
		{
		    /*
		    2011_03_27, DC: Let's be a little more friendly about missing files; this will let a function evaluate if file exists and decide what to do.

			printf("Openfilestream - file specified does not exist.\n"); //Keep this for possible debug mode in the future.
			*/
            if(obor_profile_build < 3538) ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
            (*pretvar)->lVal = -1;

			return S_OK;
		}
#endif
		handle = fopen(path, "rb");
		if(handle == NULL) {
            if(obor_profile_build < 3538) return E_FAIL;
            (*pretvar)->lVal = -1;
			return S_OK;
		}
		//printf("\nfile opened\n");
		if(fseek(handle, 0, SEEK_END)) { fclose(handle); (*pretvar)->lVal = -1; return S_OK; }
		size = ftell(handle);
    if(size < 0 || (unsigned long long)size >= (size_t)-1) { fclose(handle); (*pretvar)->lVal = -1; return S_OK; }
		//printf("\n file size %d fsindex %d\n", size, fsindex);
		rewind(handle);
		filestreams[fsindex].buf = (char*)malloc((size_t)size+1);
		if(filestreams[fsindex].buf == NULL) {
            fclose(handle);
            if(obor_profile_build < 3538) return E_FAIL;
            (*pretvar)->lVal = -1;
			return S_OK;
		}
        if(fread(filestreams[fsindex].buf, 1, (size_t)size, handle) != (size_t)size)
        {
            free(filestreams[fsindex].buf); filestreams[fsindex].buf = NULL;
            fclose(handle); (*pretvar)->lVal = -1; return S_OK;
        }
        fclose(handle);
        filestreams[fsindex].obor_capacity = (size_t)size + 1;
		filestreams[fsindex].buf[size] = 0;
	}
	else
    {
        s_filestream *obor_stream_slot = &(filestreams[fsindex]);
        char *obor_stream_buffer = obor_stream_slot->buf;
        size_t obor_stream_size = obor_stream_slot->size;
        int obor_stream_loaded = buffer_pakfile(filename,
            &obor_stream_buffer, &obor_stream_size);
        obor_stream_slot->buf = obor_stream_buffer;
        obor_stream_slot->size = obor_stream_size;
        if(obor_stream_loaded != 1)
        {
        printf("Invalid filename used in openfilestream.\n");
        if(obor_profile_build < 3541)
        {
            *pretvar = NULL;
            return obor_profile_build < 3538 ? E_FAIL : S_OK;
        }
        (*pretvar)->lVal = -1;
    		return S_OK;
        }
    }

    if(!location) filestreams[fsindex].obor_capacity = filestreams[fsindex].size + 1;

    if(obor_profile_build < 3560) ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)fsindex;

	filestreams[fsindex].pos = 0;
	return S_OK;
}

HRESULT openbor_getfilestreamline(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || !*pretvar || paramCount < 1 || !varlist || !varlist[0])
    {
        if(pretvar) *pretvar = NULL;
        return E_FAIL;
    }

	char line[MAX_STR_VAR_LEN];
	size_t length;
	ScriptVariant* arg = NULL;
	LONG filestreamindex;

	if(paramCount < 1)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	arg = varlist[0];
	if(FAILED(ScriptVariant_IntegerValue(arg, &filestreamindex)))
		return S_OK;
    if(!obor_filestream_buffer(filestreamindex, 1)) { *pretvar = NULL; return E_FAIL; }
    s_filestream *filestreams = obor_filestream_table();

	ScriptVariant_Clear(*pretvar);
	ScriptVariant_ChangeType(*pretvar, VT_STR);

	length = 0;
	strncpy(line, "it's initialized now", MAX_STR_VAR_LEN);

	while(filestreams[filestreamindex].buf[filestreams[filestreamindex].pos+length] && filestreams[filestreamindex].buf[filestreams[filestreamindex].pos+length]!='\n' && filestreams[filestreamindex].buf[filestreams[filestreamindex].pos+length]!='\r') ++length;
	if(length >= MAX_STR_VAR_LEN)
		strncpy(StrCache_Get((*pretvar)->strVal), (char*)(filestreams[filestreamindex].buf+filestreams[filestreamindex].pos), MAX_STR_VAR_LEN);
	else
	{
		strncpy(line, (char*)(filestreams[filestreamindex].buf+filestreams[filestreamindex].pos), length);
		line[length] = '\0';
		strncpy(StrCache_Get((*pretvar)->strVal), line, MAX_STR_VAR_LEN);
	}
    /* Fixed caches reserve one extra byte for a defined string terminator. */
    StrCache_Get((*pretvar)->strVal)[MAX_STR_VAR_LEN] = '\0';
	return S_OK;
}

HRESULT openbor_getfilestreamargument(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || !*pretvar || paramCount < 3 || !varlist || !varlist[0] || !varlist[1] || !varlist[2])
    {
        if(pretvar) *pretvar = NULL;
        return E_FAIL;
    }

	ScriptVariant* arg = NULL;
	LONG filestreamindex, argument;
	char* argtype = NULL;

	if(paramCount < 3)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	arg = varlist[0];
	if(FAILED(ScriptVariant_IntegerValue(arg, &filestreamindex)))
		return S_OK;

	arg = varlist[1];
	if(FAILED(ScriptVariant_IntegerValue(arg, &argument)))
		return S_OK;
	ScriptVariant_Clear(*pretvar);

	if(varlist[2]->vt != VT_STR)
	{
		printf("You must give a string value specifying what kind of value you want the argument converted to.\n");
		return E_FAIL;
	}
	argtype = (char*)StrCache_Get(varlist[2]->strVal);

	if(stricmp(argtype, "string")==0)
	{
        if(!obor_filestream_buffer(filestreamindex, 1)) { *pretvar = NULL; return E_FAIL; }
    s_filestream *filestreams = obor_filestream_table();
		ScriptVariant_ChangeType(*pretvar, VT_STR);
		strncpy(StrCache_Get((*pretvar)->strVal), (char*)findarg(filestreams[filestreamindex].buf+filestreams[filestreamindex].pos, argument), MAX_STR_VAR_LEN);
        StrCache_Get((*pretvar)->strVal)[MAX_STR_VAR_LEN] = '\0';
	}
	else if(stricmp(argtype, "int")==0)
	{
        if(!obor_filestream_buffer(filestreamindex, 1)) { *pretvar = NULL; return E_FAIL; }
    s_filestream *filestreams = obor_filestream_table();
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)atoi(findarg(filestreams[filestreamindex].buf+filestreams[filestreamindex].pos, argument));
	}
	else if(stricmp(argtype, "float")==0)
	{
        if(!obor_filestream_buffer(filestreamindex, 1)) { *pretvar = NULL; return E_FAIL; }
    s_filestream *filestreams = obor_filestream_table();
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)atof(findarg(filestreams[filestreamindex].buf+filestreams[filestreamindex].pos, argument));
	}
	else
	{
		printf("Invalid type for argument converted to (getfilestreamargument).\n");
		return E_FAIL;
	}

	return S_OK;
}

HRESULT openbor_filestreamnextline(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || paramCount < 1 || !varlist || !varlist[0])
    {
        if(pretvar) *pretvar = NULL;
        return E_FAIL;
    }

	ScriptVariant* arg = NULL;
	LONG filestreamindex;

	if(paramCount < 1)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	arg = varlist[0];
	if(FAILED(ScriptVariant_IntegerValue(arg, &filestreamindex)))
		return S_OK;
    if(!obor_filestream_buffer(filestreamindex, 1)) { *pretvar = NULL; return E_FAIL; }
    s_filestream *filestreams = obor_filestream_table();
	while(filestreams[filestreamindex].buf[filestreams[filestreamindex].pos] && filestreams[filestreamindex].buf[filestreams[filestreamindex].pos]!='\n' && filestreams[filestreamindex].buf[filestreams[filestreamindex].pos]!='\r')
    {
        if(filestreams[filestreamindex].pos == INT_MAX) { *pretvar = NULL; return E_FAIL; }
        ++filestreams[filestreamindex].pos;
    }
	while(filestreams[filestreamindex].buf[filestreams[filestreamindex].pos]=='\n' || filestreams[filestreamindex].buf[filestreams[filestreamindex].pos]=='\r')
    {
        if(filestreams[filestreamindex].pos == INT_MAX) { *pretvar = NULL; return E_FAIL; }
        ++filestreams[filestreamindex].pos;
    }

	return S_OK;
}

HRESULT openbor_getfilestreamposition(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || !*pretvar || paramCount < 1 || !varlist || !varlist[0])
    {
        if(pretvar) *pretvar = NULL;
        return E_FAIL;
    }

	ScriptVariant* arg = NULL;
	LONG filestreamindex;

	if(paramCount < 1)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	arg = varlist[0];
	if(FAILED(ScriptVariant_IntegerValue(arg, &filestreamindex)))
		return S_OK;
    if(!obor_filestream_index(filestreamindex)) { *pretvar = NULL; return E_FAIL; }
    s_filestream *filestreams = obor_filestream_table();

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)filestreams[filestreamindex].pos;
	return S_OK;
}

HRESULT openbor_setfilestreamposition(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || paramCount < 2 || !varlist || !varlist[0] || !varlist[1])
    {
        if(pretvar) *pretvar = NULL;
        return E_FAIL;
    }

	ScriptVariant* arg = NULL;
	LONG filestreamindex, position;


	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	arg = varlist[0];
	if(FAILED(ScriptVariant_IntegerValue(arg, &filestreamindex)))
		return S_OK;

	arg = varlist[1];
	if(FAILED(ScriptVariant_IntegerValue(arg, &position)))
		return S_OK;

    if(!obor_filestream_index(filestreamindex)) { *pretvar = NULL; return E_FAIL; }
    s_filestream *filestreams = obor_filestream_table();
	filestreams[filestreamindex].pos = position;
	return S_OK;
}

HRESULT openbor_filestreamappend(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || !*pretvar || paramCount < 3 || !varlist || !varlist[0] || !varlist[1] || !varlist[2])
    {
        if(pretvar) *pretvar = NULL;
        return E_FAIL;
    }

	LONG filestreamindex;
	ScriptVariant* arg = NULL;
	LONG appendtype;
	LONG ltemp;
	DOUBLE dbltemp;
	char* temp;
	char conversion[512];
    const char *append;
    int conversion_length;
    size_t old_bytes, added_bytes;


	if(paramCount < 3)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_Clear(*pretvar);

	arg = varlist[0];
	if(FAILED(ScriptVariant_IntegerValue(arg, &filestreamindex)))
		return S_OK;

	arg = varlist[1];
	if(arg->vt==VT_STR)
	{
		append = StrCache_Get(arg->strVal);
	}
	else if(arg->vt==VT_INTEGER)
	{
		if(FAILED(ScriptVariant_IntegerValue(arg, &ltemp)))
			return S_OK;
		conversion_length = snprintf(conversion, sizeof(conversion), "%d", (int)ltemp);
        if(conversion_length < 0 || (size_t)conversion_length >= sizeof(conversion)) { *pretvar = NULL; return E_FAIL; }
        append = conversion;
	}
	else if(arg->vt==VT_DECIMAL)
	{
		if(FAILED(ScriptVariant_DecimalValue(arg, &dbltemp)))
			return S_OK;
		conversion_length = snprintf(conversion, sizeof(conversion), "%f", dbltemp);
        if(conversion_length < 0 || (size_t)conversion_length >= sizeof(conversion)) { *pretvar = NULL; return E_FAIL; }
        append = conversion;
	}
	else
	{
		printf("Filename for filestreamappend must be a string.\n");
		*pretvar = NULL;
		return E_FAIL;
	}



	arg = varlist[2];
	if(FAILED(ScriptVariant_IntegerValue(arg, &appendtype)))
		return S_OK;

    if(!obor_filestream_buffer(filestreamindex, 0)) { *pretvar = NULL; return E_FAIL; }
    s_filestream *filestreams = obor_filestream_table();
    old_bytes = strlen(filestreams[filestreamindex].buf);
    added_bytes = strlen(append);
    if(added_bytes > (size_t)-1 - 4 || old_bytes > (size_t)-1 - added_bytes - 4) { *pretvar = NULL; return E_FAIL; }
    temp = calloc(1,old_bytes + added_bytes + 4);
    if(!temp) { *pretvar = NULL; return E_FAIL; }
	strcpy(temp, filestreams[filestreamindex].buf);

	if(appendtype == 0)
	{
		strcat(temp, "\r\n");
		strcat(temp, append);
		temp[strlen(filestreams[filestreamindex].buf) + strlen(append) + 2] = ' ';
		temp[strlen(filestreams[filestreamindex].buf) + strlen(append) + 3] = '\0';
	}
	else if(appendtype == 1)
	{
		strcat(temp, append);
		temp[strlen(filestreams[filestreamindex].buf) + strlen(append)] = ' ';
		temp[strlen(filestreams[filestreamindex].buf) + strlen(append) + 1] = '\0';
	}
	free(filestreams[filestreamindex].buf);
	filestreams[filestreamindex].buf = temp;
    filestreams[filestreamindex].obor_capacity = old_bytes + added_bytes + 4;

	return S_OK;
}

HRESULT openbor_createfilestream(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || !*pretvar) return E_FAIL;
	int fsindex;
	ScriptVariant_Clear(*pretvar);

    fsindex = obor_filestream_next_slot();
    if(fsindex < 0)
    {
        printf("Maximum file streams exceeded.\n");
        *pretvar = NULL;
        return E_FAIL;
    }
    s_filestream *filestreams = obor_filestream_table();

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)fsindex;

	// Initialize the new filestream
	filestreams[fsindex].pos = 0;
	filestreams[fsindex].buf = calloc(1,128);
    if(!filestreams[fsindex].buf) { *pretvar = NULL; return E_FAIL; }
    filestreams[fsindex].obor_capacity = 128;
	filestreams[fsindex].buf[0] = '\0';
	return S_OK;
}

HRESULT openbor_savefilestream(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || paramCount < 1 || !varlist || !varlist[0])
    {
        if(pretvar) *pretvar = NULL;
        return E_FAIL;
    }

	int i;
	LONG filestreamindex;
	ScriptVariant* arg = NULL;
	FILE *handle = NULL;
	char path[256] = {""};
	char tmpname[256] = {""};

    if(obor_profile_build >= 3538) *pretvar = NULL;
    else
    {
        if(!*pretvar) return E_FAIL;
        ScriptVariant_Clear(*pretvar);
    }

	if(paramCount < 1)
	{
		return E_FAIL;
	}

	arg = varlist[0];
	if(FAILED(ScriptVariant_IntegerValue(arg, &filestreamindex))){
        if(obor_profile_build < 3538) return S_OK;
		printf("You must give a valid filestrema handle for savefilestream!\n");
		return E_FAIL;
	}


    if(paramCount < 2 || !varlist[1]) return E_FAIL;
	arg = varlist[1];
	if(arg->vt!=VT_STR)
	{
		printf("Filename for savefilestream must be a string.\n");
        *pretvar = NULL;
		return E_FAIL;
	}

    if(!obor_filestream_buffer(filestreamindex, 0)) return E_FAIL;
    s_filestream *filestreams = obor_filestream_table();

	// Get the saves directory
    if(obor_profile_build < 3538)
    {
        size_t length = 0, slash = 0, first, count;
        while(length < sizeof(packfile) && packfile[length]) ++length;
        if(length < 4 || length == sizeof(packfile)) return E_FAIL;
        length -= 4;
        for(size_t cursor = 0; cursor < length; ++cursor)
            if(packfile[cursor] == '/' || packfile[cursor] == '\\') slash = cursor;
        first = slash ? slash + 1 : 0;
        count = length - first;
        if(count >= sizeof(tmpname)) return E_FAIL;
        memcpy(tmpname, packfile + first, count);
        tmpname[count] = 0;
        getBasePath(path, "Saves/", 0);
    }
    else
    {
        getBasePath(path, "Saves", 0);
        getPakName(tmpname, sizeof(tmpname), -1);
    }
    if(!obor_pak_path_append(path, sizeof(path), tmpname)) return E_FAIL;
#ifndef DC
    if(obor_profile_build < 3550) dirExists(path, 1);
#endif

	// Add user's filename to path and write the filestream to it
	if(!obor_pak_path_append(path, sizeof(path), "/")) return E_FAIL;
	if(!obor_pak_path_append(path, sizeof(path), (char*)StrCache_Get(arg->strVal))) return E_FAIL;

	for(i=obor_profile_build >= 3550 ? (int)strlen(path)-1 : -1; i>=0; i--){

		if(path[i]=='/' || path[i]=='\\'){
			path[i] = 0;
			// Make folder if it doesn't exist
#ifndef DC
			dirExists(path, 1);
#endif
			path[i] = '/';
			break;
		}
	}

	//printf("save path: %s", path);
	handle = fopen(path, "wb");
	if(handle==NULL) return E_FAIL;
	fwrite(filestreams[filestreamindex].buf, 1, strlen(filestreams[filestreamindex].buf), handle);

	// add blank line so it can be read successfully
	fwrite("\r\n", 1, 2, handle);
	fclose(handle);

	return S_OK;
}

HRESULT openbor_closefilestream(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || paramCount < 1 || !varlist || !varlist[0])
    {
        if(pretvar) *pretvar = NULL;
        return E_FAIL;
    }

	LONG filestreamindex;
	ScriptVariant* arg = NULL;

	*pretvar = NULL;

	if(paramCount < 1)
		return E_FAIL;

	arg = varlist[0];
	if(FAILED(ScriptVariant_IntegerValue(arg, &filestreamindex)))
		return E_FAIL;

    if(!obor_filestream_index(filestreamindex)) return E_FAIL;
    s_filestream *filestreams = obor_filestream_table();

	if(filestreams[filestreamindex].buf){
		free(filestreams[filestreamindex].buf);
		filestreams[filestreamindex].buf = NULL;
	}
    filestreams[filestreamindex].obor_capacity = 0;
	return S_OK;
}

//damageentity(entity, other, force, drop, type)
HRESULT openbor_damageentity(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	entity* ent = NULL;
	entity* other = NULL;
	entity* temp = NULL;
	LONG force, drop, type;
	s_attack attack;
	extern s_attack emptyattack;

	if(paramCount < 1)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)0;

	ent = (entity*)(varlist[0])->ptrVal; //retrieve the entity
	if(!ent)  return S_OK;

	other = ent;
	force = (LONG)1;
	drop = (LONG)0;
	type = (LONG)ATK_NORMAL;

	if(paramCount >= 2)
	{
		other = (entity*)(varlist[1])->ptrVal;
		if(!other)
			return S_OK;
	}
	if(paramCount >= 3)
	{
		if(FAILED(ScriptVariant_IntegerValue((varlist[2]), &force)))
			return S_OK;
	}

	if(!ent->takedamage)
	{
		{
		    int64_t remaining = (int64_t)ent->health - (int64_t)force;
		    ent->health = remaining < INT_MIN ? INT_MIN : remaining > INT_MAX ? INT_MAX : (int)remaining;
		}
		if(ent->health <= 0) kill(ent);
		(*pretvar)->lVal = (LONG)1;
		return S_OK;
	}

	if(paramCount >= 4)
	{
		if(FAILED(ScriptVariant_IntegerValue((varlist[3]), &drop)))
			return S_OK;
	}
	if(paramCount >= 5)
	{
		if(FAILED(ScriptVariant_IntegerValue((varlist[4]), &type)))
			return S_OK;
	}

	temp = self; self = ent;
	attack = emptyattack;
	attack.attack_force = obor_profile_attack_short_value(force, obor_profile_build);
	attack.attack_drop = obor_profile_attack_byte_value(drop, obor_profile_build);
	if(drop) {attack.dropv[0] = (float)3; attack.dropv[1] = (float)1.2; attack.dropv[2] = (float)0;}
	attack.attack_type = type;
	self->takedamage(other, &attack);
	self = temp;
	return S_OK;
}

//killentity(entity)
HRESULT openbor_killentity(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	entity* ent = NULL;

	if(paramCount < 1)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

	ent = (entity*)(varlist[0])->ptrVal; //retrieve the entity
	if(!ent)
	{
		(*pretvar)->lVal = (LONG)0;
		return S_OK;
	}
	kill(ent);
	(*pretvar)->lVal = (LONG)1;
	return S_OK;
}

//findtarget(entity, int animation);
HRESULT openbor_findtarget(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i = 0;
	entity* ent = NULL;
	entity* tempself, *target;
	LONG anim = -1;

    if(paramCount>2) ScriptVariant_IntegerValue(varlist[2], &i);

	if(paramCount < 1)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType(*pretvar, VT_PTR);

	ent = (entity*)(varlist[0])->ptrVal; //retrieve the entity
	if(!ent)
	{
		ScriptVariant_Clear(*pretvar);
		return S_OK;
	}
	if(paramCount>1 && FAILED(ScriptVariant_IntegerValue(varlist[1], &anim))) return E_FAIL;
	tempself = self;
	self = ent;
	target = normal_find_target((int)anim, i);
	if(!target) ScriptVariant_Clear(*pretvar);
	else (*pretvar)->ptrVal = (VOID*)target;
	self = tempself;
	return S_OK;
}

//checkrange(entity, target, int ani);
HRESULT openbor_checkrange(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	entity* ent = NULL, *target = NULL;
	LONG ani = 0;
	extern int max_animations;

	if(paramCount < 2) goto checkrange_error;

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

	if(varlist[0]->vt !=VT_PTR || varlist[1]->vt!=VT_PTR) goto checkrange_error;

	ent = (entity*)(varlist[0])->ptrVal; //retrieve the entity
	target = (entity*)(varlist[1])->ptrVal; //retrieve the target

	if(!ent || !target) goto checkrange_error;

	if(paramCount >2 && FAILED(ScriptVariant_IntegerValue(varlist[2], &ani))) goto checkrange_error;
	else if(paramCount<=2) ani = ent->animnum;

	if(ani<0 || ani>=max_animations)
	{
		printf("Animation id out of range: %d / %d.\n", (int)ani, max_animations);
		goto checkrange_error;
	}

	(*pretvar)->lVal = check_range(ent, target, ani);

	return S_OK;

checkrange_error:
	printf("Function needs at least 2 valid entity handles, the third parameter is optional: checkrange(entity, target, int animnum)\n");
	*pretvar = NULL;
	return E_FAIL;
}

//clearspawnentry();
HRESULT openbor_clearspawnentry(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	*pretvar = NULL;
	memset(&spawnentry, 0, sizeof(s_spawn_entry));
	spawnentry.index = spawnentry.itemindex = spawnentry.weaponindex = -1;
	return S_OK;
}

// ===== setspawnentry =====
enum setspawnentry_enum
{
	_sse_2phealth,
	_sse_2pitem,
	_sse_3phealth,
	_sse_3pitem,
	_sse_4phealth,
	_sse_4pitem,
	_sse_aggression,
	_sse_alias,
	_sse_alpha,
	_sse_boss,
	_sse_coords,
	_sse_credit,
	_sse_dying,
	_sse_flip,
	_sse_health,
	_sse_item,
	_sse_itemalias,
	_sse_itemhealth,
	_sse_itemmap,
	_sse_map,
	_sse_mp,
	_sse_multiple,
	_sse_name,
	_sse_nolife,
	_sse_weapon,
	_sse_the_end,
};

void mapstrings_setspawnentry(ScriptVariant** varlist, int paramCount)
{
	char* propname;
	int prop;
	static const char* proplist[] =
	{
		"2phealth",
		"2pitem",
		"3phealth",
		"3pitem",
		"4phealth",
		"4pitem",
		"aggression",
		"alias",
		"alpha",
		"boss",
		"coords",
		"credit",
		"dying",
		"flip",
		"health",
		"item",
		"itemalias",
		"itemhealth",
		"itemmap",
		"map",
		"mp",
		"multiple",
		"name",
		"nolife",
		"weapon",
	};

	MAPSTRINGS(varlist[0], proplist, _sse_the_end,
		"Property name '%s' is not supported by setspawnentry.\n");
}

//setspawnentry(propname, value1[, value2, value3, ...]);
HRESULT openbor_setspawnentry(ScriptVariant** varlist, ScriptVariant** pretvar, int paramCount)
{
	LONG ltemp;
	s_model* tempmodel;
	DOUBLE dbltemp;
	int temp, prop;
	ScriptVariant* arg = NULL;

	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)1;

	mapstrings_setspawnentry(varlist, paramCount);
	if(varlist[0]->vt != VT_INTEGER)
	{
		if(varlist[0]->vt != VT_STR)
			printf("You must give a string value for spawn entry property name.\n");
		*pretvar = NULL;
		return E_FAIL;
	}

	prop = varlist[0]->lVal;

	arg = varlist[1];

	switch(prop)
	{
	case _sse_name:
		if(arg->vt != VT_STR)
		{
			printf("You must use a string value for spawn entry's name property: function setspawnentry.\n");
			goto setspawnentry_error;
		}
		spawnentry.model = findmodel((char*)StrCache_Get(arg->strVal));
		break;
	case _sse_alias:
		if(arg->vt != VT_STR) goto setspawnentry_error;
		strcpy(spawnentry.alias, (char*)StrCache_Get(arg->strVal));
		break;
	case _sse_item:
		if(arg->vt != VT_STR) goto setspawnentry_error;
		spawnentry.itemmodel = findmodel((char*)StrCache_Get(arg->strVal));
		spawnentry.item = spawnentry.itemmodel->name;
		spawnentry.itemindex = get_cached_model_index(spawnentry.item);
		spawnentry.itemplayer_count = 0;
		break;
	case _sse_2pitem:
		if(arg->vt != VT_STR) goto setspawnentry_error;
		tempmodel = findmodel((char*)StrCache_Get(arg->strVal));
		if(!tempmodel) spawnentry.item = NULL;
		else spawnentry.item = tempmodel->name;
		spawnentry.itemplayer_count = 1;
		break;
	case _sse_3pitem:
		if(arg->vt != VT_STR) goto setspawnentry_error;
		spawnentry.itemmodel = findmodel((char*)StrCache_Get(arg->strVal));
		spawnentry.itemplayer_count = 2;
		break;
	case _sse_4pitem:
		if(arg->vt != VT_STR) goto setspawnentry_error;
		spawnentry.itemmodel = findmodel((char*)StrCache_Get(arg->strVal));
		spawnentry.itemplayer_count = 3;
		break;
	case _sse_health:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.health[0] = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_itemhealth:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.itemhealth = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_itemalias:
		if(arg->vt != VT_STR) return E_FAIL;
		strcpy(spawnentry.itemalias, (char*)StrCache_Get(arg->strVal));
		break;
	case _sse_2phealth:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.health[1] = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_3phealth:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.health[2] = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_4phealth:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.health[3] = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_coords:
		temp = 1;
		if(SUCCEEDED(ScriptVariant_DecimalValue(arg, &dbltemp))) spawnentry.x = (float)dbltemp;
		else temp = 0;
		if(paramCount >= 3 && temp)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &dbltemp))) spawnentry.z = (float)dbltemp;
			else temp = 0;
		}
		if(paramCount >= 4 && temp)
		{
			if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp))) spawnentry.a = (float)dbltemp;
			else temp = 0;
		}
		(*pretvar)->lVal = (LONG)temp;
		break;
	case _sse_mp:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.mp = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_map:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.colourmap = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_itemmap:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.itemmap = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_alpha:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.alpha = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_multiple:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.multiple = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_dying:
		temp = 1;
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.dying = (int)ltemp;
		else temp = 0;
		if(paramCount >= 3 && temp)
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
				spawnentry.per1 = (int)ltemp;
			else temp = 0;
		}
		if(paramCount >= 4 && temp)
		{
			if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
				spawnentry.per2 = (int)ltemp;
			else temp = 0;
		}
		(*pretvar)->lVal = (LONG)temp;
		break;
	case _sse_nolife:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.nolife = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_boss:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.boss = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_flip:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.flip = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_credit:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.credit = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_aggression:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			spawnentry.aggression = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _sse_weapon:
		if(arg->vt != VT_STR) goto setspawnentry_error;
		spawnentry.weaponmodel = findmodel((char*)StrCache_Get(arg->strVal));
		break;
	default:
		//printf("Property name '%s' is not supported by setspawnentry.\n", propname);
		goto setspawnentry_error;
	}

	return S_OK;
setspawnentry_error:
	*pretvar = NULL;
	return E_FAIL;
}

//spawn();
HRESULT openbor_spawn(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	entity* ent;

	if(obor_profile_build >= 3633 && spawnentry.boss && level) level->bosses++;

	ent = smartspawn(&spawnentry);

	if(ent)
	{
		ScriptVariant_ChangeType(*pretvar, VT_PTR);
		(*pretvar)->ptrVal = (VOID*) ent;
	}
	else     ScriptVariant_Clear(*pretvar);

	return S_OK;
}

//entity * projectile([0/1], char *name, float x, float z, float a, int direction, int pytype, int type, int map);
HRESULT openbor_projectile(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	DOUBLE temp = 0;
	LONG ltemp=0;
	entity* ent;
	char *name = NULL;
	float x=0,z=0,a=0;
	int direction = 0;
	int type = 0;
	int ptype = 0;
	int map = 0;

	int relative;

    if(obor_profile_build < 3636)
    {
	int i;
	LONG value[7];
	entity* ent;
	char legacy_name[MAX_STR_VAR_LEN + 1] = {0};

	if(paramCount != 8) goto legacy_projectile_error;
	if(varlist[0]->vt != VT_STR) goto legacy_projectile_error;

	ScriptVariant_Clear(*pretvar);

	strncpy(legacy_name, StrCache_Get(varlist[0]->strVal), MAX_STR_VAR_LEN);

	for(i=1; i<=7; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], &value[i-1])))
		    goto legacy_projectile_error;
	}

	switch((int)value[5])
	{
		default:
		case 0:
			ent = knife_spawn(legacy_name, -1, (float)value[0], (float)value[1], (float)value[2], (int)value[3], (int)value[4], (int)value[6]);
			break;
		case 1:
			ent = bomb_spawn(legacy_name, -1, (float)value[0], (float)value[1], (float)value[2], (int)value[3], (int)value[6]);
			break;
	}

	ScriptVariant_ChangeType(*pretvar, VT_PTR);
	(*pretvar)->ptrVal = (VOID*) ent;

	return S_OK;

legacy_projectile_error:
	printf("Function requires 8 values: entity * projectile(char *name, float x, float z, float a, int direction, int type, int ptype, int map)\n");
    if(obor_profile_build >= 3634) *pretvar = NULL;
	return E_FAIL;
    }

	if(paramCount>=1 && varlist[0]->vt==VT_INTEGER && varlist[0]->lVal){
		relative = 1;
		paramCount--;
		varlist++;
	}else relative = 0;

	if(paramCount>=1 && varlist[0]->vt == VT_STR) name = StrCache_Get(varlist[0]->strVal);

	if(paramCount>=2 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[1], &temp))) x = (float)temp;
	else if(relative && obor_profile_build >= 3639) x = 0;
	else x = self->x;
	if(paramCount>=3 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[2], &temp))) z = (float)temp;
	else if(relative && obor_profile_build >= 3639) z = 0;
	else z = self->z;
	if(paramCount>=4 && SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &temp))) a = (float)temp;
	else if(relative && obor_profile_build >= 3639) a  = self->animation->throwa;
	else a = self->a + self->animation->throwa;
	if(paramCount>=5 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[4], &ltemp))) direction = (int)ltemp;
	else if(relative && obor_profile_build >= 3639) direction  =1;
	else direction = self->direction;
	if(paramCount>=6 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[5], &ltemp))) ptype = (int)ltemp;
	if(paramCount>=7 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[6], &ltemp))) type = (int)ltemp;
	if(paramCount>=8 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[7], &ltemp))) map = (int)ltemp;

	if(relative) {
		if(self->direction) x += self->x;
		else {
			x = self->x-x;
			if(obor_profile_build >= 3639) direction = !direction;
		}
		z += self->z;
		a += self->a;
	}

	switch(type)
	{
		default:
		case 0:
			ent = knife_spawn(name, -1, x, z, a, direction, ptype, map);
			break;
		case 1:
			ent = bomb_spawn(name, -1, x, z, a, direction, map);
			break;
	}

	ScriptVariant_ChangeType(*pretvar, VT_PTR);
	(*pretvar)->ptrVal = (VOID*) ent;

	return S_OK;
}


// ===== openborconstant =====
#define ICMPCONST(x) \
if(stricmp(#x, constname)==0) {\
	ScriptVariant_ChangeType(varlist[0], VT_INTEGER);\
	varlist[0]->lVal = (LONG)x;\
	return;\
}
void mapstrings_transconst(ScriptVariant** varlist, int paramCount)
{
	char* constname = NULL;

	if(paramCount < 1) return;

	if(varlist[0]->vt == VT_STR)
	{
		constname = (char*)StrCache_Get(varlist[0]->strVal);

		ICMPCONST(COMPATIBLEVERSION)
		if(obor_profile_build >= 3552)
		{
			ICMPCONST(MIN_INT)
			ICMPCONST(MAX_INT)
		}
		ICMPCONST(PIXEL_8)
		ICMPCONST(PIXEL_x8)
		ICMPCONST(PIXEL_16)
		ICMPCONST(PIXEL_32)
		ICMPCONST(CV_SAVED_GAME)
		ICMPCONST(CV_HIGH_SCORE)
		ICMPCONST(THINK_SPEED)
		ICMPCONST(COUNTER_SPEED)
		ICMPCONST(MAX_ENTS)
		ICMPCONST(MAX_PANELS)
		ICMPCONST(MAX_WEAPONS)
		ICMPCONST(MAX_COLOUR_MAPS)
		ICMPCONST(MAX_NAME_LEN)
		ICMPCONST(LEVEL_MAX_SPAWNS)
		ICMPCONST(LEVEL_MAX_PANELS)
		ICMPCONST(LEVEL_MAX_HOLES)
		ICMPCONST(LEVEL_MAX_WALLS)
		ICMPCONST(MAX_LEVELS)
		ICMPCONST(MAX_DIFFICULTIES)
		ICMPCONST(MAX_SPECIALS)
		ICMPCONST(MAX_ATCHAIN)
		ICMPCONST(MAX_ATTACKS)
		ICMPCONST(MAX_FOLLOWS)
		ICMPCONST(MAX_PLAYERS)
		ICMPCONST(MAX_ARG_LEN)
		ICMPCONST(FLAG_ESC)
		ICMPCONST(FLAG_START)
		ICMPCONST(FLAG_MOVELEFT)
		ICMPCONST(FLAG_MOVERIGHT)
		ICMPCONST(FLAG_MOVEUP)
		ICMPCONST(FLAG_MOVEDOWN)
		ICMPCONST(FLAG_ATTACK)
		ICMPCONST(FLAG_ATTACK2)
		ICMPCONST(FLAG_ATTACK3)
		ICMPCONST(FLAG_ATTACK4)
		ICMPCONST(FLAG_JUMP)
		ICMPCONST(FLAG_SPECIAL)
		ICMPCONST(FLAG_SCREENSHOT)
		ICMPCONST(FLAG_ANYBUTTON)
		if(obor_profile_build < 3650 &&
		   (!stricmp("FLAG_FORWARD", constname) || !stricmp("FLAG_BACKWARD", constname)))
		{
			LONG value = !stricmp("FLAG_BACKWARD", constname);
			ScriptVariant_ChangeType(varlist[0], VT_INTEGER);
			varlist[0]->lVal = value;
			return;
		}
		ICMPCONST(FLAG_FORWARD)
		ICMPCONST(FLAG_BACKWARD)
		ICMPCONST(SDID_MOVEUP)
		ICMPCONST(SDID_MOVEDOWN)
		ICMPCONST(SDID_MOVELEFT)
		ICMPCONST(SDID_MOVERIGHT)
		ICMPCONST(SDID_SPECIAL)
		ICMPCONST(SDID_ATTACK)
		ICMPCONST(SDID_ATTACK2)
		ICMPCONST(SDID_ATTACK3)
		ICMPCONST(SDID_ATTACK4)
		ICMPCONST(SDID_JUMP)
		ICMPCONST(SDID_START)
		ICMPCONST(SDID_SCREENSHOT)
		ICMPCONST(TYPE_NONE)
		ICMPCONST(TYPE_PLAYER)
		ICMPCONST(TYPE_ENEMY)
		ICMPCONST(TYPE_ITEM)
		ICMPCONST(TYPE_OBSTACLE)
		ICMPCONST(TYPE_STEAMER)
		ICMPCONST(TYPE_SHOT)
		ICMPCONST(TYPE_TRAP)
		ICMPCONST(TYPE_TEXTBOX)
		ICMPCONST(TYPE_ENDLEVEL)
		ICMPCONST(TYPE_NPC)
		ICMPCONST(TYPE_PANEL)
        if(obor_profile_build >= 3597 && stricmp("TYPE_RESERVED", constname) == 0)
        {
            ScriptVariant_ChangeType(varlist[0], VT_INTEGER);
            varlist[0]->lVal = (LONG)obor_entity_type_reserved();
            return;
        }
		ICMPCONST(SUBTYPE_NONE)
		ICMPCONST(SUBTYPE_BIKER)
		ICMPCONST(SUBTYPE_NOTGRAB)
		ICMPCONST(SUBTYPE_ARROW)
		ICMPCONST(SUBTYPE_TOUCH)
		ICMPCONST(SUBTYPE_WEAPON)
		ICMPCONST(SUBTYPE_NOSKIP)
		ICMPCONST(SUBTYPE_FLYDIE)
		ICMPCONST(SUBTYPE_BOTH)
		ICMPCONST(SUBTYPE_PROJECTILE)
		ICMPCONST(SUBTYPE_FOLLOW)
		ICMPCONST(SUBTYPE_CHASE)
		ICMPCONST(AIMOVE1_NORMAL)
		ICMPCONST(AIMOVE1_CHASE)
		ICMPCONST(AIMOVE1_CHASEZ)
		ICMPCONST(AIMOVE1_CHASEX)
		ICMPCONST(AIMOVE1_AVOID)
		ICMPCONST(AIMOVE1_AVOIDZ)
		ICMPCONST(AIMOVE1_AVOIDX)
		ICMPCONST(AIMOVE1_WANDER)
		ICMPCONST(AIMOVE1_NOMOVE)
		ICMPCONST(AIMOVE1_BIKER)
		ICMPCONST(AIMOVE1_STAR)
		ICMPCONST(AIMOVE1_ARROW)
		ICMPCONST(AIMOVE1_BOMB)
		ICMPCONST(AIMOVE2_NORMAL)
		ICMPCONST(AIMOVE2_IGNOREHOLES)
		ICMPCONST(AIATTACK1_NORMAL)
		ICMPCONST(AIATTACK1_LONG)
		ICMPCONST(AIATTACK1_MELEE)
		ICMPCONST(AIATTACK1_NOATTACK)
        if(obor_profile_build >= 3676) {
		ICMPCONST(AIATTACK1_ALWAYS)
        }
		ICMPCONST(AIATTACK2_NORMAL)
		ICMPCONST(AIATTACK2_DODGE)
		ICMPCONST(AIATTACK2_DODGEMOVE)
		ICMPCONST(FRONTPANEL_Z)
		ICMPCONST(HOLE_Z)
		ICMPCONST(NEONPANEL_Z)
		ICMPCONST(SHADOW_Z)
		ICMPCONST(SCREENPANEL_Z)
		ICMPCONST(PANEL_Z)
		ICMPCONST(MIRROR_Z)
		ICMPCONST(PIT_DEPTH)
		ICMPCONST(P2_STATS_DIST)
		ICMPCONST(CONTACT_DIST_H)
		ICMPCONST(CONTACT_DIST_V)
		ICMPCONST(GRAB_DIST)
		ICMPCONST(GRAB_STALL)
		ICMPCONST(ATK_NORMAL)
		ICMPCONST(ATK_NORMAL2)
		ICMPCONST(ATK_NORMAL3)
		ICMPCONST(ATK_NORMAL4)
		ICMPCONST(ATK_BLAST)
		ICMPCONST(ATK_BURN)
		ICMPCONST(ATK_FREEZE)
		ICMPCONST(ATK_SHOCK)
		ICMPCONST(ATK_STEAL)
		ICMPCONST(ATK_NORMAL5)
		ICMPCONST(ATK_NORMAL6)
		ICMPCONST(ATK_NORMAL7)
		ICMPCONST(ATK_NORMAL8)
		ICMPCONST(ATK_NORMAL9)
		ICMPCONST(ATK_NORMAL10)
		ICMPCONST(ATK_ITEM)
		ICMPCONST(SCROLL_RIGHT)
		ICMPCONST(SCROLL_DOWN)
		ICMPCONST(SCROLL_LEFT)
		ICMPCONST(SCROLL_UP)
		ICMPCONST(SCROLL_BOTH)
		ICMPCONST(SCROLL_LEFTRIGHT)
		ICMPCONST(SCROLL_RIGHTLEFT)
		ICMPCONST(SCROLL_INWARD)
		ICMPCONST(SCROLL_OUTWARD)
		ICMPCONST(SCROLL_INOUT)
		ICMPCONST(SCROLL_OUTIN)
		ICMPCONST(SCROLL_UPWARD)
		ICMPCONST(SCROLL_DOWNWARD)
		ICMPCONST(ANI_IDLE)
		ICMPCONST(ANI_WALK)
		ICMPCONST(ANI_JUMP)
		ICMPCONST(ANI_LAND)
		ICMPCONST(ANI_PAIN)
		ICMPCONST(ANI_FALL)
		ICMPCONST(ANI_RISE)
		//ICMPCONST(ANI_ATTACK1)// move these below because we have some dynamic animation ids
		//ICMPCONST(ANI_ATTACK2)
		//ICMPCONST(ANI_ATTACK3)
		//ICMPCONST(ANI_ATTACK4)
		ICMPCONST(ANI_UPPER)
		ICMPCONST(ANI_BLOCK)
		ICMPCONST(ANI_JUMPATTACK)
		ICMPCONST(ANI_JUMPATTACK2)
		ICMPCONST(ANI_GET)
		ICMPCONST(ANI_GRAB)
		ICMPCONST(ANI_GRABATTACK)
		ICMPCONST(ANI_GRABATTACK2)
		ICMPCONST(ANI_THROW)
		ICMPCONST(ANI_SPECIAL)
		//ICMPCONST(ANI_FREESPECIAL)// move these below because we have some dynamic animation ids
		ICMPCONST(ANI_SPAWN)
		ICMPCONST(ANI_DIE)
		ICMPCONST(ANI_PICK)
		//ICMPCONST(ANI_FREESPECIAL2)
		ICMPCONST(ANI_JUMPATTACK3)
		//ICMPCONST(ANI_FREESPECIAL3)
		ICMPCONST(ANI_UP)
		ICMPCONST(ANI_DOWN)
		ICMPCONST(ANI_SHOCK)
		ICMPCONST(ANI_BURN)

		ICMPCONST(ANI_SHOCKPAIN)
		ICMPCONST(ANI_BURNPAIN)
		ICMPCONST(ANI_GRABBED)
		ICMPCONST(ANI_SPECIAL2)
		ICMPCONST(ANI_RUN)
		ICMPCONST(ANI_RUNATTACK)
		ICMPCONST(ANI_RUNJUMPATTACK)
		ICMPCONST(ANI_ATTACKUP)
		ICMPCONST(ANI_ATTACKDOWN)
		ICMPCONST(ANI_ATTACKFORWARD)
		ICMPCONST(ANI_ATTACKBACKWARD)
		//ICMPCONST(ANI_FREESPECIAL4)
		//ICMPCONST(ANI_FREESPECIAL5)
		//ICMPCONST(ANI_FREESPECIAL6)
		//ICMPCONST(ANI_FREESPECIAL7)
		//ICMPCONST(ANI_FREESPECIAL8)
		ICMPCONST(ANI_RISEATTACK)
		ICMPCONST(ANI_DODGE)
		ICMPCONST(ANI_ATTACKBOTH)
		ICMPCONST(ANI_GRABFORWARD)
		ICMPCONST(ANI_GRABFORWARD2)
		ICMPCONST(ANI_JUMPFORWARD)
		ICMPCONST(ANI_GRABDOWN)
		ICMPCONST(ANI_GRABDOWN2)
		ICMPCONST(ANI_GRABUP)
		ICMPCONST(ANI_GRABUP2)
		ICMPCONST(ANI_SELECT)
		ICMPCONST(ANI_DUCK)
		ICMPCONST(ANI_FAINT)
		ICMPCONST(ANI_CANT)
		ICMPCONST(ANI_THROWATTACK)
		ICMPCONST(ANI_CHARGEATTACK)
		ICMPCONST(ANI_VAULT)
		ICMPCONST(ANI_JUMPCANT)
		ICMPCONST(ANI_JUMPSPECIAL)
		ICMPCONST(ANI_BURNDIE)
		ICMPCONST(ANI_SHOCKDIE)
		ICMPCONST(ANI_PAIN2)
		ICMPCONST(ANI_PAIN3)
		ICMPCONST(ANI_PAIN4)
		ICMPCONST(ANI_FALL2)
		ICMPCONST(ANI_FALL3)
		ICMPCONST(ANI_FALL4)
		ICMPCONST(ANI_DIE2)
		ICMPCONST(ANI_DIE3)
		ICMPCONST(ANI_DIE4)
		ICMPCONST(ANI_CHARGE)
		ICMPCONST(ANI_BACKWALK)
		ICMPCONST(ANI_SLEEP)
		//ICMPCONST(ANI_FOLLOW1) // move these below because we have some dynamic animation ids
		//ICMPCONST(ANI_FOLLOW2)
		//ICMPCONST(ANI_FOLLOW3)
		//ICMPCONST(ANI_FOLLOW4)
		ICMPCONST(ANI_PAIN5)
		ICMPCONST(ANI_PAIN6)
		ICMPCONST(ANI_PAIN7)
		ICMPCONST(ANI_PAIN8)
		ICMPCONST(ANI_PAIN9)
		ICMPCONST(ANI_PAIN10)
		ICMPCONST(ANI_FALL5)
		ICMPCONST(ANI_FALL6)
		ICMPCONST(ANI_FALL7)
		ICMPCONST(ANI_FALL8)
		ICMPCONST(ANI_FALL9)
		ICMPCONST(ANI_FALL10)
		ICMPCONST(ANI_DIE5)
		ICMPCONST(ANI_DIE6)
		ICMPCONST(ANI_DIE7)
		ICMPCONST(ANI_DIE8)
		ICMPCONST(ANI_DIE9)
		ICMPCONST(ANI_DIE10)
		ICMPCONST(ANI_TURN)
		ICMPCONST(ANI_RESPAWN)
		ICMPCONST(ANI_FORWARDJUMP)
		ICMPCONST(ANI_RUNJUMP)
		ICMPCONST(ANI_JUMPLAND)
		ICMPCONST(ANI_JUMPDELAY)
		ICMPCONST(ANI_HITWALL)
		ICMPCONST(ANI_GRABBACKWARD)
		ICMPCONST(ANI_GRABBACKWARD2)
		ICMPCONST(ANI_GRABWALK)
		ICMPCONST(ANI_GRABBEDWALK)
		ICMPCONST(ANI_GRABWALKUP)
		ICMPCONST(ANI_GRABBEDWALKUP)
		ICMPCONST(ANI_GRABWALKDOWN)
		ICMPCONST(ANI_GRABBEDWALKDOWN)
		ICMPCONST(ANI_GRABTURN)
		ICMPCONST(ANI_GRABBEDTURN)
		ICMPCONST(ANI_GRABBACKWALK)
		ICMPCONST(ANI_GRABBEDBACKWALK)

		ICMPCONST(ANI_SLIDE)
		ICMPCONST(ANI_RUNSLIDE)
		ICMPCONST(ANI_BLOCKPAIN)
		ICMPCONST(ANI_DUCKATTACK)
		ICMPCONST(MAX_ANIS)
		ICMPCONST(PLAYER_MIN_Z)
		ICMPCONST(PLAYER_MAX_Z)
		ICMPCONST(BGHEIGHT)
		ICMPCONST(MAX_WALL_HEIGHT)
		ICMPCONST(SAMPLE_GO);
		ICMPCONST(SAMPLE_BEAT);
		ICMPCONST(SAMPLE_BLOCK);
		ICMPCONST(SAMPLE_INDIRECT);
		ICMPCONST(SAMPLE_GET);
		ICMPCONST(SAMPLE_GET2);
		ICMPCONST(SAMPLE_FALL);
		ICMPCONST(SAMPLE_JUMP);
		ICMPCONST(SAMPLE_PUNCH);
		ICMPCONST(SAMPLE_1UP);
		ICMPCONST(SAMPLE_TIMEOVER);
		ICMPCONST(SAMPLE_BEEP);
		ICMPCONST(SAMPLE_BEEP2);
		ICMPCONST(SAMPLE_BIKE);
		ICMPCONST(ANI_RISE2);
		ICMPCONST(ANI_RISE3);
		ICMPCONST(ANI_RISE4);
		ICMPCONST(ANI_RISE5);
		ICMPCONST(ANI_RISE6);
		ICMPCONST(ANI_RISE7);
		ICMPCONST(ANI_RISE8);
		ICMPCONST(ANI_RISE9);
		ICMPCONST(ANI_RISE10);
		ICMPCONST(ANI_RISEB);
		ICMPCONST(ANI_RISES);
		ICMPCONST(ANI_BLOCKPAIN2);
		ICMPCONST(ANI_BLOCKPAIN3);
		ICMPCONST(ANI_BLOCKPAIN4);
		ICMPCONST(ANI_BLOCKPAIN5);
		ICMPCONST(ANI_BLOCKPAIN6);
		ICMPCONST(ANI_BLOCKPAIN7);
		ICMPCONST(ANI_BLOCKPAIN8);
		ICMPCONST(ANI_BLOCKPAIN9);
		ICMPCONST(ANI_BLOCKPAIN10);
		ICMPCONST(ANI_BLOCKPAINB);
		ICMPCONST(ANI_BLOCKPAINS);
		ICMPCONST(ANI_CHIPDEATH);
		ICMPCONST(ANI_GUARDBREAK);
		ICMPCONST(ANI_RISEATTACK2);
		ICMPCONST(ANI_RISEATTACK3);
		ICMPCONST(ANI_RISEATTACK4);
		ICMPCONST(ANI_RISEATTACK5);
		ICMPCONST(ANI_RISEATTACK6);
		ICMPCONST(ANI_RISEATTACK7);
		ICMPCONST(ANI_RISEATTACK8);
		ICMPCONST(ANI_RISEATTACK9);
		ICMPCONST(ANI_RISEATTACK10);
		ICMPCONST(ANI_RISEATTACKB);
		ICMPCONST(ANI_RISEATTACKS);
		ICMPCONST(ANI_SLIDE);
		ICMPCONST(ANI_RUNSLIDE);
		ICMPCONST(ANI_DUCKATTACK);
		ICMPCONST(ANI_WALKOFF);
	}
}
//openborconstant(constname);
//translate a constant by string, used to retrieve a constant or macro of openbor
HRESULT openbor_transconst(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	char* constname = NULL;
	int temp;

	if(paramCount < 1)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	mapstrings_transconst(varlist, paramCount);
	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

	if(varlist[0]->vt == VT_INTEGER) // return value already determined by mapstrings
	{
		(*pretvar)->lVal = varlist[0]->lVal;
		return S_OK;
	}
	else if(varlist[0]->vt != VT_STR)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	// if we get to this point, it's a dynamic animation id
	constname = StrCache_Get(varlist[0]->strVal);

	// for the extra animation ids
	// for the extra animation ids
	if(strnicmp(constname, "ANI_DOWN", 8)==0 && constname[8] >= '1') // new down walk?
	{
		temp = atoi(constname+8);
		(*pretvar)->lVal = (LONG)(animdowns[temp-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_UP", 8)==0 && constname[8] >= '1') // new up walk?
	{
		temp = atoi(constname+8);
		(*pretvar)->lVal = (LONG)(animups[temp-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_BACKWALK", 8)==0 && constname[8] >= '1') // new backwalk?
	{
		temp = atoi(constname+8);
		(*pretvar)->lVal = (LONG)(animbackwalks[temp-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_WALK", 8)==0 && constname[8] >= '1') // new Walk?
	{
		temp = atoi(constname+8);
		(*pretvar)->lVal = (LONG)(animwalks[temp-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_IDLE", 8)==0 && constname[8] >= '1') // new idle?
	{
		temp = atoi(constname+8);
		(*pretvar)->lVal = (LONG)(animidles[temp-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_FALL", 8)==0 && constname[8] >= '1' && constname[8]<='9') // new fall?
	{
		temp = atoi(constname+8); // so must be greater than 10
		if(temp<MAX_ATKS-STA_ATKS+1) temp = MAX_ATKS-STA_ATKS+1; // just in case
		(*pretvar)->lVal = (LONG)(animfalls[temp+STA_ATKS-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_RISE", 8)==0 && constname[8] >= '1' && constname[8]<='9') // new fall?
	{
		temp = atoi(constname+8);
		if(temp<MAX_ATKS-STA_ATKS+1) temp = MAX_ATKS-STA_ATKS+1; // just in case
		(*pretvar)->lVal = (LONG)(animrises[temp+STA_ATKS-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_RISEATTACK", 14)==0 && constname[14] >= '1' && constname[14]<='9') // new fall?
	{
		temp = atoi(constname+14);
		if(temp<MAX_ATKS-STA_ATKS+1) temp = MAX_ATKS-STA_ATKS+1; // just in case
		(*pretvar)->lVal = (LONG)(animriseattacks[temp+STA_ATKS-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_PAIN", 8)==0 && constname[8] >= '1' && constname[8]<='9') // new fall?
	{
		temp = atoi(constname+8); // so must be greater than 10
		if(temp<MAX_ATKS-STA_ATKS+1) temp = MAX_ATKS-STA_ATKS+1; // just in case
		(*pretvar)->lVal = (LONG)(animpains[temp+STA_ATKS-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_DIE", 7)==0 && constname[7] >= '1' && constname[7]<='9') // new fall?
	{
		temp = atoi(constname+7); // so must be greater than 10
		if(temp<MAX_ATKS-STA_ATKS+1) temp = MAX_ATKS-STA_ATKS+1; // just in case
		(*pretvar)->lVal = (LONG)(animdies[temp+STA_ATKS-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_ATTACK", 10)==0 && constname[10] >= '1' && constname[10]<='9')
	{
		temp = atoi(constname+10);
		(*pretvar)->lVal = (LONG)(animattacks[temp-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_FOLLOW", 10)==0 && constname[10] >= '1' && constname[10]<='9')
	{
		temp = atoi(constname+10);
		(*pretvar)->lVal = (LONG)(animfollows[temp-1]);
		return S_OK;
	}
	if(strnicmp(constname, "ANI_FREESPECIAL", 15)==0 && (!constname[15] ||(constname[15] >= '1' && constname[15]<='9')))
	{
		temp = atoi(constname+15);
		if(temp<1) temp = 1;
		(*pretvar)->lVal = (LONG)(animspecials[temp-1]);
		return S_OK;
	}
	ScriptVariant_Clear(*pretvar);
	return S_OK;
}

//int rgbcolor(int r, int g, int b);
HRESULT openbor_rgbcolor(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG r, g, b;

	if(paramCount != 3) goto rgbcolor_error;
	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &r))) goto rgbcolor_error; // decimal/integer value for red?
	if(FAILED(ScriptVariant_IntegerValue(varlist[1], &g))) goto rgbcolor_error; // decimal/integer value for green?
	if(FAILED(ScriptVariant_IntegerValue(varlist[2], &b))) goto rgbcolor_error; // decimal/integer value for blue?

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = _makecolour(r, g, b);
	return S_OK;

rgbcolor_error:
	*pretvar = NULL;
	return E_FAIL;
}

// ===== playerkeys =====
enum playerkeys_enum
{
	_pk_anybutton,
	_pk_attack,
	_pk_attack2,
	_pk_attack3,
	_pk_attack4,
	_pk_esc,
	_pk_jump,
	_pk_movedown,
	_pk_moveleft,
	_pk_moveright,
	_pk_moveup,
	_pk_screenshot,
	_pk_special,
	_pk_start,
	_pk_the_end,
};

void mapstrings_playerkeys(ScriptVariant** varlist, int paramCount)
{
	char* propname = NULL;
	int i, prop;

	static const char* proplist[] = // for args 2+
	{
		"anybutton",
		"attack",
		"attack2",
		"attack3",
		"attack4",
		"esc",
		"jump",
		"movedown",
		"moveleft",
		"moveright",
		"moveup",
		"screenshot",
		"special",
		"start",
	};

	for(i=2; i<paramCount; i++)
	{
		MAPSTRINGS(varlist[i], proplist, _pk_the_end,
			"Button name '%s' is not supported by playerkeys.");
	}
}

//playerkeys(playerindex, newkey?, key1, key2, ...);
HRESULT openbor_playerkeys(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ltemp;
	int index, newkey;
	int i;
	u32 keys;
	ScriptVariant* arg = NULL;

	if(paramCount < 3)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)1;

	mapstrings_playerkeys(varlist, paramCount);

	if(FAILED(ScriptVariant_IntegerValue((varlist[0]), &ltemp)))
	{
		index = 0;
	} else index = (int)ltemp;

	if(SUCCEEDED(ScriptVariant_IntegerValue((varlist[1]), &ltemp)))
		newkey = (int)ltemp;
	else newkey = 0;

	if(newkey == 1) keys = player[index].newkeys;
	else if(newkey == 2) keys = player[index].releasekeys;
	else keys = player[index].keys;

	for(i=2; i<paramCount; i++)
	{
		arg = varlist[i];
		if(arg->vt == VT_INTEGER)
		{
			switch(arg->lVal)
			{
		    case _pk_jump:
				(*pretvar)->lVal = (LONG)(keys & FLAG_JUMP);
				break;
			case _pk_attack:
				(*pretvar)->lVal = (LONG)(keys & FLAG_ATTACK);
				break;
			case _pk_attack2:
				(*pretvar)->lVal = (LONG)(keys & FLAG_ATTACK2);
				break;
			case _pk_attack3:
				(*pretvar)->lVal = (LONG)(keys & FLAG_ATTACK3);
				break;
			case _pk_attack4:
				(*pretvar)->lVal = (LONG)(keys & FLAG_ATTACK4);
				break;
			case _pk_special:
				(*pretvar)->lVal = (LONG)(keys & FLAG_SPECIAL);
				break;
			case _pk_esc:
				(*pretvar)->lVal = (LONG)(keys & FLAG_ESC);
				break;
			case _pk_start:
				(*pretvar)->lVal = (LONG)(keys & FLAG_START);
				break;
			case _pk_moveleft:
				(*pretvar)->lVal = (LONG)(keys & FLAG_MOVELEFT);
				break;
			case _pk_moveright:
				(*pretvar)->lVal = (LONG)(keys & FLAG_MOVERIGHT);
				break;
			case _pk_moveup:
				(*pretvar)->lVal = (LONG)(keys & FLAG_MOVEUP);
				break;
			case _pk_movedown:
				(*pretvar)->lVal = (LONG)(keys & FLAG_MOVEDOWN);
				break;
			case _pk_screenshot:
				(*pretvar)->lVal = (LONG)(keys & FLAG_SCREENSHOT);
				break;
			case _pk_anybutton:
				(*pretvar)->lVal = (LONG)(keys & FLAG_ANYBUTTON);
				break;
			default:
				(*pretvar)->lVal = (LONG)0;
			}
		}
		else (*pretvar)->lVal = (LONG)0;
		if(!((*pretvar)->lVal)) break;
	}

	return S_OK;
}

//playmusic(name, loop)
HRESULT openbor_playmusic(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int loop = 0;
	LONG offset = 0;
	char* thename = NULL;

	*pretvar = NULL;
	if(paramCount < 1)
	{
		sound_close_music();
		return S_OK;
	}
	if(varlist[0]->vt != VT_STR)
	{
		//printf("");
		return E_FAIL;
	}
	thename = StrCache_Get(varlist[0]->strVal);

	if(paramCount > 1)
	{
		loop = (int)ScriptVariant_IsTrue(varlist[1]);
	}

	if(paramCount > 2)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &offset)))
			return E_FAIL;
	}


	music(thename, loop, offset);
	return S_OK;
}

//fademusic(fade, name, loop, offset)
HRESULT openbor_fademusic(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	DOUBLE value = 0;
	LONG values[2] = {0,0};
	*pretvar = NULL;
	if(paramCount < 1) goto fademusic_error;
	if(FAILED(ScriptVariant_DecimalValue(varlist[0], &value))) goto fademusic_error;
	musicfade[0] = value;
	musicfade[1] = (float)savedata.musicvol;

	if(paramCount == 4)
	{
		strncpy(musicname, StrCache_Get(varlist[1]->strVal), sizeof(musicname) - 1);
		musicname[sizeof(musicname) - 1] = '\0';
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &values[0]))) goto fademusic_error;
		if(FAILED(ScriptVariant_IntegerValue(varlist[3], &values[1]))) goto fademusic_error;
		musicloop = values[0];
		musicoffset = values[1];
	}
	return S_OK;

fademusic_error:
	printf("Function requires 1 value, with an optional 3 for music triggering: fademusic_error(float fade, char name, int loop, unsigned long offset)\n");
	return E_FAIL;
}

//setmusicvolume(left, right)
HRESULT openbor_setmusicvolume(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG channels[2];

	if(paramCount < 1)
	{
		return S_OK;
	}

	if(FAILED(ScriptVariant_IntegerValue(varlist[0], channels)))
			goto setmusicvolume_error;

	if(paramCount > 1)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[1], channels+1)))
			goto setmusicvolume_error;
	}
	else
		channels[1] = channels[0];

	sound_volume_music((int)channels[0], (int)channels[1]);
	return S_OK;

setmusicvolume_error:
	printf("values must be integers: setmusicvolume(int left, (optional)int right)\n");
	return E_FAIL;
}

//setmusicvolume(left, right)
HRESULT openbor_setmusictempo(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG new_tempo;

	if(paramCount < 1)
	{
		return S_OK;
	}

	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &new_tempo)))
		return E_FAIL;

	sound_music_tempo(new_tempo);
	return S_OK;
}

//pausemusic(value)
HRESULT openbor_pausemusic(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int pause = 0;
	if(paramCount < 1)
	{
		return S_OK;
	}

	pause = (int)ScriptVariant_IsTrue(varlist[0]);

	sound_pause_music(pause);
	return S_OK;
}

//playsample(id, priority, lvolume, rvolume, speed, loop)
HRESULT openbor_playsample(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int i;
	LONG value[6] = {-1, 0, savedata.effectvol, savedata.effectvol, 100, 0};

    if(obor_profile_build < 3706 && paramCount != 6) goto playsample_error;

	*pretvar = NULL;
	for(i=0; i<6 && i<paramCount; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i)))
			goto playsample_error;
	}
	if((int)value[0] < 0)
	{
		printf("Invalid Id for playsample(id=%d, priority=%d, lvolume=%d, rvolume=%d, speed=%d, loop=%d)\n", (int)value[0], (unsigned int)value[1], (int)value[2], (int)value[3], (unsigned int)value[4], (int)value[5]);
		return E_FAIL;
	}
	if((int)value[5]) sound_loop_sample((int)value[0], (unsigned int)value[1], (int)value[2], (int)value[3], (unsigned int)value[4]);
	else sound_play_sample((int)value[0], (unsigned int)value[1], (int)value[2], (int)value[3], (unsigned int)value[4]);
	return S_OK;

playsample_error:

	printf("Function requires 6 integer values: playsample(int id, unsigned int priority, int lvolume, int rvolume, unsigned int speed, int loop)\n");
	return E_FAIL;
}

// int loadsample(filename, log)
HRESULT openbor_loadsample(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	int arg = 0;

	if(paramCount < 1)
	{
		goto loadsample_error;
	}
	if(varlist[0]->vt != VT_STR) goto loadsample_error;

	if(paramCount > 1)
	{
		if(varlist[1]->vt == VT_INTEGER)
		{
			arg = varlist[1]->lVal;
		}
		else
		{
			goto loadsample_error;
		}
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)sound_load_sample(StrCache_Get(varlist[0]->strVal), packfile, arg);
	return S_OK;

loadsample_error:
	printf("Function requires 1 string value and optional log value: loadsample(string {filename} integer {log})\n");
	*pretvar = NULL;
	return E_FAIL;
}

// void unloadsample(id)
HRESULT openbor_unloadsample(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG id;
	*pretvar = NULL;
	if(paramCount != 1 ) goto unloadsample_error;

	if(FAILED(ScriptVariant_IntegerValue((varlist[0]), &id)))
		goto unloadsample_error;

	sound_unload_sample((int)id);
	return S_OK;

unloadsample_error:
	printf("Function requires 1 integer value: unloadsample(int id)\n");
	return E_FAIL;
}

//fadeout(type, speed);
HRESULT openbor_fadeout(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG type;
	LONG speed;
	*pretvar = NULL;
	if(paramCount < 1 ) goto fade_out_error;

	if(FAILED(ScriptVariant_IntegerValue((varlist[0]), &type)))
		goto fade_out_error;
	if(FAILED(ScriptVariant_IntegerValue((varlist[1]), &speed)))

	fade_out((int)type, (int)speed);
	return S_OK;

fade_out_error:
	printf("Function requires 2 integer values: fade_out(int type, int speed)\n");
	return E_FAIL;
}

//changepalette(index);
HRESULT openbor_changepalette(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG index;

	*pretvar = NULL;

	if(paramCount < 1) goto changepalette_error;

	if(FAILED(ScriptVariant_IntegerValue((varlist[0]), &index)))
		goto changepalette_error;

	change_system_palette((int)index);

	return S_OK;

changepalette_error:
	printf("Function requires 1 integer value: changepalette(int index)\n");
	return E_FAIL;
}

//changelight(x, z);
HRESULT openbor_changelight(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG x, z;
	extern int            light[2];
	ScriptVariant* arg = NULL;

	*pretvar = NULL;
	if(paramCount < 2) goto changelight_error;

	arg = varlist[0];
	if(arg->vt!=VT_EMPTY)
	{
		if(FAILED(ScriptVariant_IntegerValue(arg, &x)))
			goto changelight_error;
		light[0] = (int)x;
	}

	arg = varlist[1];
	if(arg->vt!=VT_EMPTY)
	{
		if(FAILED(ScriptVariant_IntegerValue(arg, &z)))
			goto changelight_error;
		light[1] = (int)z;
	}

	return S_OK;
changelight_error:
	printf("Function requires 2 integer values: changepalette(int x, int z)\n");
	return E_FAIL;
}

//changeshadowcolor(color, alpha);
// color = 0 means no gfxshadow, -1 means don't fill the shadow with colour
// alpha default to 2, <=0 means no alpha effect
HRESULT openbor_changeshadowcolor(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG c, a;
	extern int            shadowcolor;
	extern int            shadowalpha;

	*pretvar = NULL;
	if(paramCount < 1) goto changeshadowcolor_error;

	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &c)))
		goto changeshadowcolor_error;

	shadowcolor = (int)c;

	if(paramCount>1)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[1], &a)))
			goto changeshadowcolor_error;
		shadowalpha = (int)a;
	}

	return S_OK;
changeshadowcolor_error:
	printf("Function requires at least 1 integer value, the 2nd integer parameter is optional: changepalette(int colorindex, int alpha)\n");
	return E_FAIL;
}

// ===== gettextobjproperty(name, value) =====
enum gtop_enum
{
	_gtop_font,
	_gtop_text,
	_gtop_time,
	_gtop_x,
	_gtop_y,
	_gtop_z,
	_gtop_the_end,
};

void mapstrings_gettextobjproperty(ScriptVariant** varlist, int paramCount)
{
	char* propname = NULL;
	int prop;

	static const char* proplist[] = {
		"font",
		"text",
		"timex",
		"y",
		"z",
	};

	if(paramCount < 2 || !varlist || !varlist[1]) return;

	if(varlist[1]->vt == VT_STR)
    {
        propname = (char *)StrCache_GetIfPresent(varlist[1]->strVal);
        if(!propname) return;
        for(prop = 0; prop < (int)(sizeof(proplist) / sizeof(*proplist)); ++prop)
        {
            if(!stricmp(proplist[prop], propname))
            {
                ScriptVariant_ChangeType(varlist[1], VT_INTEGER);
                varlist[1]->lVal = prop;
                break;
            }
        }
        if(prop == (int)(sizeof(proplist) / sizeof(*proplist)))
            printf("Property name '%s' is not supported by function gettextobjproperty.\n", propname);
    }
}

static int obor_textobj_index(int index, int grow)
{
    s_textobj *grown;
    int count;
    if(index < 0 || (obor_profile_build < 3739 &&
        index >= LEVEL_MAX_TEXTOBJS)) return 0;
    if(!level || level->numtextobjs < 0 ||
        (level->numtextobjs && !level->textobjs)) return -1;
    count = level->numtextobjs;
    if(obor_profile_build < 3739 &&
        (count != LEVEL_MAX_TEXTOBJS || !level->textobjs)) return -1;
    if(index < count) return 1;
    if(!grow) return 0;
    if(index == INT_MAX ||
        (size_t)(index + 1) > (size_t)-1 / sizeof(*grown)) return -1;
    grown = realloc(level->textobjs, (size_t)(index + 1) * sizeof(*grown));
    if(!grown) return -1;
    memset(grown + count, 0, (size_t)(index + 1 - count) * sizeof(*grown));
    level->textobjs = grown;
    level->numtextobjs = index + 1;
    return 1;
}

/* Text past the storage limit is cut; the cut is reported like other engine warnings. */
static void obor_textobj_truncated(long received, int limit)
{
    if(received > 0)
        printf("Warning: settextobj text of %ld characters truncated to %d characters.\n", received, limit);
    else
        printf("Warning: settextobj text of more than %d characters truncated to %d characters.\n", limit, limit);
}

static int obor_textobj_store(s_textobj *object, const char *text)
{
    char *stored;
    size_t length;
    if(!object || !text) return 0;
    /* Text of 64 or more characters is cut at the storage limit. */
    for(length = 0; length < (size_t)63 && text[length]; ++length)
    {
    }
    if(length == (size_t)63 && text[length]) obor_textobj_truncated(0, 63);
    stored = object->text;
    if(!stored)
    {
        stored = malloc(MAX_STR_VAR_LEN + 1);
        if(!stored) return 0;
    }
    memmove(stored, text, length);
    memset(stored + length, 0, MAX_STR_VAR_LEN + 1 - length);
    object->text = stored;
    return 1;
}

HRESULT openbor_gettextobjproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || !*pretvar) return E_FAIL;

	LONG ind;
	int obor_index;
	int propind;

	if(paramCount < 2)
		goto gettextobjproperty_error;


	if(!varlist) { *pretvar = NULL; return E_FAIL; }
	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &ind)))
	{
		printf("Function's 1st argument must be a numeric value: gettextproperty(int index, \"property\")\n");
		goto gettextobjproperty_error;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	mapstrings_gettextobjproperty(varlist, paramCount);

	obor_index = obor_textobj_index(ind, 0);
	if(obor_index < 0) goto gettextobjproperty_error;
	if(!obor_index)
	{
		(*pretvar)->lVal = 0;
		return S_OK;
	}

	if(!varlist[1]) { *pretvar = NULL; return E_FAIL; }
	if(varlist[1]->vt != VT_INTEGER)
	{
		if(varlist[1]->vt != VT_STR)
			printf("Function gettextobjproperty must have a string property name.\n");
		goto gettextobjproperty_error;
	}

	propind = varlist[1]->lVal;

	switch(propind)
	{
	case _gtop_font:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->textobjs[ind].font;
		break;
	}
	case _gtop_text:
	{
		if(!level->textobjs[ind].text ||
		    !memchr(level->textobjs[ind].text, 0, MAX_STR_VAR_LEN + 1))
		    goto gettextobjproperty_error;
		ScriptVariant_ChangeType(*pretvar, VT_STR);
		strcpy(StrCache_Get((*pretvar)->strVal), level->textobjs[ind].text);
		break;
	}
	case _gtop_time:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->textobjs[ind].t;
		break;
	}
	case _gtop_x:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->textobjs[ind].x;
		break;
	}
	case _gtop_y:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->textobjs[ind].y;
		break;
	}
	case _gtop_z:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->textobjs[ind].z;
		break;
	}
	default:
		//printf("Property name '%s' is not supported by function gettextobjproperty.\n", propname);
		goto gettextobjproperty_error;
		break;
	}

	return S_OK;

gettextobjproperty_error:
	*pretvar = NULL;
	return E_FAIL;
}

// ===== changetextobjproperty(name, value) =====
enum ctop_enum
{
	_ctop_font,
	_ctop_text,
	_ctop_time,
	_ctop_x,
	_ctop_y,
	_ctop_z,
	_ctop_the_end,
};

void mapstrings_changetextobjproperty(ScriptVariant** varlist, int paramCount)
{
	char* propname = NULL;
	int prop;

	static const char* proplist[] = {
		"font",
		"text",
		"time",
		"x",
		"y",
		"z",
	};

	if(paramCount < 2 || !varlist || !varlist[1]) return;
	if(varlist[1]->vt == VT_STR)
    {
        propname = (char *)StrCache_GetIfPresent(varlist[1]->strVal);
        if(!propname) return;
        for(prop = 0; prop < (int)(sizeof(proplist) / sizeof(*proplist)); ++prop)
        {
            if(!stricmp(proplist[prop], propname))
            {
                ScriptVariant_ChangeType(varlist[1], VT_INTEGER);
                varlist[1]->lVal = prop;
                break;
            }
        }
        if(prop == (int)(sizeof(proplist) / sizeof(*proplist)))
            printf("Property name '%s' is not supported by function changetextobjproperty.\n", propname);
    }
}

HRESULT openbor_changetextobjproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || !*pretvar) return E_FAIL;

	LONG ind;
	int obor_index;
	int propind;
	LONG ltemp;

	if(paramCount < 3)
		goto changetextobjproperty_error;


	if(!varlist) { *pretvar = NULL; return E_FAIL; }
	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &ind)))
	{
		printf("Function's 1st argument must be a numeric value: changetextobjproperty(int index, \"property\", value)\n");
		goto changetextobjproperty_error;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	mapstrings_changetextobjproperty(varlist, paramCount);

	obor_index = obor_textobj_index(ind, 1);
	if(obor_index < 0) goto changetextobjproperty_error;
	if(!obor_index)
	{
		(*pretvar)->lVal = 0;
		return S_OK;
	}

	if(!varlist[1]) { *pretvar = NULL; return E_FAIL; }
	if(varlist[1]->vt != VT_INTEGER)
	{
		if(varlist[1]->vt != VT_STR)
			printf("Function changetextobjproperty must have a string property name.\n");
		goto changetextobjproperty_error;
	}

	propind = varlist[1]->lVal;

	switch(propind)
	{
	case _ctop_font:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			level->textobjs[ind].font = (int)ltemp;
		}
		break;
	}
	case _ctop_text:
	{
		if(!varlist[2]) { *pretvar = NULL; return E_FAIL; }
	if(varlist[2]->vt != VT_STR)
		{
			printf("You must give a string value for textobj text.\n");
			goto changetextobjproperty_error;
		}
		if(!obor_textobj_store(&level->textobjs[ind], StrCache_GetIfPresent(varlist[2]->strVal)))
			goto changetextobjproperty_error;
		//level->textobjs[ind].text = (char*)StrCache_Get(varlist[2]->strVal);
		(*pretvar)->lVal = (LONG)1;
		break;
	}
	case _ctop_time:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			level->textobjs[ind].t = (int)ltemp;
		}
		break;
	}
	case _ctop_x:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			level->textobjs[ind].x = (int)ltemp;
		}
		break;
	}
	case _ctop_y:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			level->textobjs[ind].y = (int)ltemp;
		}
		break;
	}
	case _ctop_z:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			level->textobjs[ind].z = (int)ltemp;
		}
		break;
	}
	default:
		//printf("Property name '%s' is not supported by function changetextobjproperty.\n", propname);
		goto changetextobjproperty_error;
		break;
	}

	return S_OK;

changetextobjproperty_error:
	*pretvar = NULL;
	return E_FAIL;
}

// settextobj(int index, int x, int y, int font, int z, char text, int time {optional})
HRESULT openbor_settextobj(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || !*pretvar) return E_FAIL;

	LONG ind;
	int obor_index;
	LONG ltemp;

	if(paramCount < 6)
		goto settextobj_error;

	if(!varlist) { *pretvar = NULL; return E_FAIL; }
	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &ind)))
	{
		printf("Function's 1st argument must be a numeric value: settextobj(int index, int x, int y, int font, int z, char text, int time {optional})\n");
		goto settextobj_error;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

	obor_index = obor_textobj_index(ind, 1);
	if(obor_index < 0) goto settextobj_error;
	if(!obor_index)
	{
		(*pretvar)->lVal = 0;
		return S_OK;
	}

	if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[1], &ltemp)))
	{
		(*pretvar)->lVal = (LONG)1;
		level->textobjs[ind].x = (int)ltemp;
	}

	if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp)))
	{
		(*pretvar)->lVal = (LONG)1;
		level->textobjs[ind].y = (int)ltemp;
	}

	if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[3], &ltemp)))
	{
		(*pretvar)->lVal = (LONG)1;
		level->textobjs[ind].font = (int)ltemp;
	}

	if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[4], &ltemp)))
	{
		(*pretvar)->lVal = (LONG)1;
		level->textobjs[ind].z = (int)ltemp;
	}

	if(!varlist[5]) { *pretvar = NULL; return E_FAIL; }
	if(varlist[5]->vt != VT_STR)
	{
		printf("You must give a string value for textobj text.\n");
		goto settextobj_error;
	}

	if(paramCount >= 7)
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[6], &ltemp)))
		{
			(*pretvar)->lVal = (LONG)1;
			level->textobjs[ind].t = (int)ltemp;
		}
	}

	if(!obor_textobj_store(&level->textobjs[ind], StrCache_GetIfPresent(varlist[5]->strVal)))
		goto settextobj_error;
	(*pretvar)->lVal = (LONG)1;

	return S_OK;

settextobj_error:
	*pretvar = NULL;
	return E_FAIL;
}

HRESULT openbor_cleartextobj(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(!pretvar || !*pretvar) return E_FAIL;

	LONG ind;
	int obor_index;

	if(paramCount < 1)
		goto cleartextobj_error;


	if(!varlist) { *pretvar = NULL; return E_FAIL; }
	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &ind)))
	{
		printf("Function's 1st argument must be a numeric value: cleartextobj(int index)\n");
		goto cleartextobj_error;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

	obor_index = obor_textobj_index(ind, 0);
	if(obor_index < 0) goto cleartextobj_error;
	if(!obor_index)
	{
		(*pretvar)->lVal = 0;
		return S_OK;
	}

	level->textobjs[ind].t = 0;
	level->textobjs[ind].x = 0;
	level->textobjs[ind].y = 0;
	level->textobjs[ind].font = 0;
	level->textobjs[ind].z = 0;
	if(level->textobjs[ind].text)
		 free(level->textobjs[ind].text);
	level->textobjs[ind].text = NULL;
	return S_OK;

cleartextobj_error:
	*pretvar = NULL;
	return E_FAIL;
}

// ===== get layer type ======
enum getlt_enum
{
	_glt_background,
	_glt_bglayer,
	_glt_fglayer,
	_glt_frontpanel,
	_glt_generic,
	_glt_neon,
	_glt_panel,
	_glt_screen,
	_glt_water,
	_glt_the_end,
};


// ===== getbglayerproperty ======
enum getbglp_enum
{
	_glp_alpha,
	_glp_amplitude,
	_glp_bgspeedratio,
	_glp_enabled,
	_glp_neon,
	_glp_quake,
	_glp_transparency,
	_glp_watermode,
	_glp_wavelength,
	_glp_wavespeed,
	_glp_xoffset,
	_glp_xratio,
	_glp_xrepeat,
	_glp_xspacing,
	_glp_z,
	_glp_zoffset,
	_glp_zratio,
	_glp_zrepeat,
	_glp_zspacing,
	_glp_the_end,
};

void mapstrings_layerproperty(ScriptVariant** varlist, int paramCount)
{
	char *propname = NULL;
	int prop;

	static const char* proplist[] = {
		"alpha",
		"amplitude",
		"bgspeedratio",
		"enabled",
		"neon",
		"quake",
		"transparency",
		"watermode",
		"wavelength",
		"wavespeed",
		"xoffset",
		"xratio",
		"xrepeat",
		"xspacing",
		"z",
		"zoffset",
		"zratio",
		"zrepeat",
		"zspacing",
	};

	static const char* typelist[] = {
		"background",
		"bglayer",
		"fglayer",
		"frontpanel",
		"generic",
		"neon",
		"panel",
		"water",
	};

	if(paramCount < 3) return;
	MAPSTRINGS(varlist[0], typelist, _glt_the_end,
		"Type name '%s' is not supported by function getlayerproperty.\n");
	MAPSTRINGS(varlist[2], proplist, _glp_the_end,
		"Property name '%s' is not supported by function getlayerproperty.\n");
}

HRESULT _getlayerproperty(s_layer* layer, int propind, ScriptVariant** pretvar)
{

	switch(propind)
	{
	case _glp_alpha:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->drawmethod.alpha;
		break;
	}
	case _glp_amplitude:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->drawmethod.water.amplitude;
		break;
	}
	case _glp_bgspeedratio:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)layer->bgspeedratio;
		break;
	}
	case _glp_enabled:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->enabled;
		break;
	}
	case _glp_neon:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->neon;
		break;
	}
	case _glp_quake:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->quake;
		break;
	}
	case _glp_transparency:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->drawmethod.transbg;
		break;
	}
	case _glp_watermode:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->drawmethod.water.watermode;
		break;
	}

	case _glp_wavelength:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->drawmethod.water.wavelength;
		break;
	}
	case _glp_wavespeed:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)layer->drawmethod.water.wavespeed;
		break;
	}
	case _glp_xoffset:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->xoffset;
		break;
	}
	case _glp_xratio:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)layer->xratio;
		break;
	}
	case _glp_xrepeat:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->drawmethod.xrepeat;
		break;
	}
	case _glp_xspacing:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->xspacing;
		break;
	}
	case _glp_z:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->z;
		break;
	}
	case _glp_zoffset:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->zoffset;
		break;
	}
	case _glp_zratio:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)layer->zratio;
		break;
	}
	case _glp_zrepeat:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->drawmethod.yrepeat;
		break;
	}
	case _glp_zspacing:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)layer->zspacing;
		break;
	}
	default:
		*pretvar = NULL;
		return E_FAIL;
	}
	return S_OK;
}

HRESULT _changelayerproperty(s_layer* layer, int propind, ScriptVariant* var)
{
	LONG temp;
	DOUBLE temp2;
	switch(propind)
	{
	case _glp_alpha:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->drawmethod.alpha = temp;
		break;
	}
	case _glp_amplitude:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->drawmethod.water.amplitude = temp;
		break;
	}
	case _glp_bgspeedratio:
	{
		if(FAILED(ScriptVariant_DecimalValue(var, &temp2))) return E_FAIL;
		layer->bgspeedratio = temp2;
		break;
	}
	case _glp_enabled:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->enabled = temp;
		break;
	}
	case _glp_neon:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->neon = temp;
		break;
	}
	case _glp_quake:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->quake = temp;
		break;
	}
	case _glp_transparency:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->drawmethod.transbg = temp;
		break;
	}
	case _glp_watermode:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->drawmethod.water.watermode = temp;
		break;
	}

	case _glp_wavelength:
	{
		if(FAILED(ScriptVariant_DecimalValue(var, &temp2))) return E_FAIL;
		layer->drawmethod.water.wavelength = temp2;
		break;
	}
	case _glp_wavespeed:
	{
		if(FAILED(ScriptVariant_DecimalValue(var, &temp2))) return E_FAIL;
		layer->drawmethod.water.wavespeed = temp2;
		break;
	}
	case _glp_xoffset:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->xoffset = temp;
		break;
	}
	case _glp_xratio:
	{
		if(FAILED(ScriptVariant_DecimalValue(var, &temp2))) return E_FAIL;
		layer->xratio = temp2;
		break;
	}
	case _glp_xrepeat:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->drawmethod.xrepeat = temp;
		break;
	}
	case _glp_xspacing:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->xspacing = temp;
		break;
	}
	case _glp_z:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->z = temp;
		break;
	}
	case _glp_zoffset:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->zoffset = temp;
		break;
	}
	case _glp_zratio:
	{
		if(FAILED(ScriptVariant_DecimalValue(var, &temp2))) return E_FAIL;
		layer->zratio = temp2;
		break;
	}
	case _glp_zrepeat:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->drawmethod.yrepeat = temp;
		break;
	}
	case _glp_zspacing:
	{
		if(FAILED(ScriptVariant_IntegerValue(var, &temp))) return E_FAIL;
		layer->zspacing = temp;
		break;
	}
	default:
		return E_FAIL;
	}
	return S_OK;
}

s_layer* _getlayer(int type, int ind){
	switch(type){
	case _glt_background:
		return level->background;
	case _glt_bglayer:
		if(ind<0 || ind>=level->numbglayers) return NULL;
		return level->bglayers[ind];
	case _glt_fglayer:
		if(ind<0 || ind>=level->numfglayers) return NULL;
		return level->fglayers[ind];
	case _glt_frontpanel:
		if(ind<0 || ind>=level->numfrontpanels) return NULL;
		return level->frontpanels[ind];
	case _glt_generic:
		if(ind<0 || ind>=level->numgenericlayers) return NULL;
		return level->genericlayers[ind];
	case _glt_neon:
		if(ind<0 || ind>=level->numpanels) return NULL;
		return level->panels[ind][1];
	case _glt_panel:
		if(ind<0 || ind>=level->numpanels) return NULL;
		return level->panels[ind][0];
	case _glt_screen:
		if(ind<0 || ind>=level->numpanels) return NULL;
		return level->panels[ind][2];
	case _glt_water:
		if(ind<0 || ind>=level->numwaters) return NULL;
		return level->waters[ind];
	default:
		return NULL;
	}
}

// getlayerproperty(type, index, propertyname);
HRESULT openbor_getlayerproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ind;
	int propind, type;
	s_layer* layer = NULL;

	if(paramCount < 3)
		goto getlayerproperty_error;

	mapstrings_layerproperty(varlist, paramCount);

	type = varlist[0]->lVal;
	propind = varlist[2]->lVal;

	if(FAILED(ScriptVariant_IntegerValue(varlist[1], &ind)))
		goto getlayerproperty_error2;

	layer = _getlayer(type, (int)ind);

	if(layer==NULL) goto getlayerproperty_error2;

	if(FAILED(_getlayerproperty(layer, propind, pretvar)))
		goto getlayerproperty_error3;

	return S_OK;

getlayerproperty_error:
	*pretvar = NULL;
	printf("Function getlayerproperty must have 3 parameters: layertype, index and propertyname\n");
	return E_FAIL;
getlayerproperty_error2:
    if(obor_profile_build < 3514) goto getlayerproperty_error;
	*pretvar = NULL;
	printf("Layer not found!\n");
	return E_FAIL;
getlayerproperty_error3:
    if(obor_profile_build < 3514) goto getlayerproperty_error;
	*pretvar = NULL;
	printf("Bad property name or value.\n");
	return E_FAIL;
}

// changelayerproperty(type, index, propertyname);
HRESULT openbor_changelayerproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ind;
	int propind, type;
	s_layer* layer = NULL;
	*pretvar = NULL;

	if(paramCount < 4)
		goto chglayerproperty_error;

	mapstrings_layerproperty(varlist, paramCount);

	type = varlist[0]->lVal;
	propind = varlist[2]->lVal;

	if(FAILED(ScriptVariant_IntegerValue(varlist[1], &ind)))
		goto chglayerproperty_error2;

	layer = _getlayer(type, (int)ind);

	if(layer==NULL) goto chglayerproperty_error2;

	if(FAILED(_changelayerproperty(layer, propind, varlist[3])))
		goto chglayerproperty_error3;

	return S_OK;

chglayerproperty_error:
	printf("Function changelayerproperty must have 4 parameters: layertype, index, propertyname and value\n");
	return E_FAIL;
chglayerproperty_error2:
    if(obor_profile_build < 3514) goto chglayerproperty_error;
	printf("Layer not found!\n");
	return E_FAIL;
chglayerproperty_error3:
    if(obor_profile_build < 3514) goto chglayerproperty_error;
	printf("Layer property not understood or bad value.\n");
	return E_FAIL;
}


// ===== level properties ======
enum levelproperty_enum
{
	_lp_bgspeed,
	_lp_cameraxoffset,
	_lp_camerazoffset,
	_lp_gravity,
	_lp_hole,
	_lp_maxfallspeed,
	_lp_maxtossspeed,
	_lp_quake,
	_lp_rocking,
	_lp_scrollspeed,
	_lp_wall,
	_lp_the_end,
};


static int obor_level_property_native(int property)
{
    static const int before_quake[] = {
        _lp_bgspeed, _lp_cameraxoffset, _lp_camerazoffset, _lp_gravity,
        _lp_maxfallspeed, _lp_maxtossspeed, _lp_rocking, _lp_scrollspeed
    };
    static const int before_dynamic[] = {
        _lp_bgspeed, _lp_cameraxoffset, _lp_camerazoffset, _lp_gravity,
        _lp_maxfallspeed, _lp_maxtossspeed, _lp_quake, _lp_rocking, _lp_scrollspeed
    };
    if(obor_profile_build < 3739)
    {
        const int *properties = obor_profile_build < 3732 ? before_quake : before_dynamic;
        unsigned count = obor_profile_build < 3732 ?
            sizeof(before_quake) / sizeof(*before_quake) :
            sizeof(before_dynamic) / sizeof(*before_dynamic);
        return (unsigned)property < count ? properties[property] : _lp_the_end;
    }
    return property;
}

static HRESULT obor_getlevelproperty_before_mapper(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	char* propname = NULL;
	int propind;

	static const char* proplist[] = {
		"bgspeed",
		"cameraxoffset",
		"camerazoffset",
		"scrollspeed",
	};

	typedef enum
	{
		_lp_bgspeed,
		_lp_cameraxoffset,
		_lp_camerazoffset,
		_lp_scrollspeed,
		_lp_the_end, // lol
	} prop_enum;



	if(varlist[0]->vt != VT_STR)
	{
		printf("Function getlevelproperty must have a string property name.\n");
		goto getlevelproperty_error;
	}


	propname = (char*)StrCache_Get(varlist[0]->strVal);//see what property it is

	propind = searchList(proplist, propname, _lp_the_end);

	switch(propind)
	{
	case _lp_bgspeed:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->bgspeed;
		break;
	}
	case _lp_cameraxoffset:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->cameraxoffset;
		break;
	}
	case _lp_camerazoffset:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->camerazoffset;
		break;
	}
	case _lp_scrollspeed:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)level->scrollspeed;
		break;
	}
	default:
		printf("Property name '%s' is not supported by function getlevelproperty.\n", propname);
		goto getlevelproperty_error;
		break;
	}

	return S_OK;

getlevelproperty_error:
	*pretvar = NULL;
	return E_FAIL;
}

static HRESULT obor_changelevelproperty_before_mapper(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	char* propname = NULL;
	LONG ltemp;
	ScriptVariant* arg = NULL;

	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	if(varlist[0]->vt != VT_STR)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG)1;

	propname = (char*)StrCache_Get(varlist[0]->strVal);

	arg = varlist[1];

	if(strcmp(propname, "rock")==0)
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			level->rocking = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
	}
	else if(strcmp(propname, "bgspeed")==0)
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			level->bgspeed = (float)ltemp;
		else (*pretvar)->lVal = (LONG)0;
	}
	else if(strcmp(propname, "scrollspeed")==0)
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			level->scrollspeed = (float)ltemp;
		else (*pretvar)->lVal = (LONG)0;
	}
	else if(strcmp(propname, "cameraxoffset")==0)
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			level->cameraxoffset = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
	}
	else if(strcmp(propname, "camerazoffset")==0)
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			level->camerazoffset = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
	}

	return S_OK;
}

void mapstrings_levelproperty(ScriptVariant** varlist, int paramCount)
{
	char *propname = NULL;
	int prop;

	static const char* proplist[] = {
		"bgspeed",
		"cameraxoffset",
		"camerazoffset",
		"gravity",
		"hole",
		"maxfallspeed",
		"maxtossspeed",
		"quake",
		"rocking",
		"scrollspeed",
		"wall",
	};


	if(paramCount < 1 || obor_profile_build < 3674) return;
    static const char *before_quake[] = {
        "bgspeed", "cameraxoffset", "camerazoffset", "gravity",
        "maxfallspeed", "maxtossspeed", "rocking", "scrollspeed"
    };
    static const char *before_dynamic[] = {
        "bgspeed", "cameraxoffset", "camerazoffset", "gravity",
        "maxfallspeed", "maxtossspeed", "quake", "rocking", "scrollspeed"
    };
    const char **names = proplist;
    int count = _lp_the_end;
    if(obor_profile_build < 3732) { names = before_quake; count = sizeof(before_quake) / sizeof(*before_quake); }
    else if(obor_profile_build < 3739) { names = before_dynamic; count = sizeof(before_dynamic) / sizeof(*before_dynamic); }
	MAPSTRINGS(varlist[0], names, count,
		"Level property '%s' is not supported.\n");
}

HRESULT openbor_getlevelproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(paramCount < 1) goto getlevelproperty_error;
    if(obor_profile_build < 3674)
        return obor_getlevelproperty_before_mapper(varlist, pretvar, paramCount);
	LONG ltemp, ltemp2;
	mapstrings_drawmethodproperty(varlist, paramCount);

	switch(obor_level_property_native(varlist[0]->lVal))
	{
	case _lp_bgspeed:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->bgspeed;
		break;
	}
	case _lp_cameraxoffset:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->cameraxoffset;
		break;
	}
	case _lp_camerazoffset:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->camerazoffset;
		break;
	}
	case _lp_gravity:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)level->gravity;
		break;
	}
	case _lp_maxfallspeed:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)level->maxfallspeed;
		break;
	}
	case _lp_maxtossspeed:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)level->maxtossspeed;
		break;
	}
	case _lp_quake:
	{
		ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
		(*pretvar)->lVal = (LONG)level->quake;
		break;
	}
	case _lp_scrollspeed:
	{
		ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
		(*pretvar)->dblVal = (DOUBLE)level->scrollspeed;
		break;
	}
	case _lp_hole:
	{
		if(paramCount>2 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[1], &ltemp))
			&& SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp2))
			&& ltemp>=0 && ltemp<level->numholes && ltemp2>=0 && ltemp2<7)
		{
			ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
			(*pretvar)->dblVal = level->holes[ltemp][ltemp2];
		}
		else goto getlevelproperty_error;
	}
	case _lp_wall:
	{
		if(paramCount>2 && SUCCEEDED(ScriptVariant_IntegerValue(varlist[1], &ltemp))
			&& SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp2))
			&& ltemp>=0 && ltemp<level->numwalls && ltemp2>=0 && ltemp2<8)
		{
			ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
			(*pretvar)->dblVal = level->walls[ltemp][ltemp2];
		}
		else goto getlevelproperty_error;
	}
	default:
		printf("Property is not supported by function getlevelproperty yet.\n");
		goto getlevelproperty_error;
		break;
	}

	return S_OK;

getlevelproperty_error:
	*pretvar = NULL;
	return E_FAIL;
}

//changelevelproperty(name, value)
HRESULT openbor_changelevelproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
    if(obor_profile_build < 3674)
        return obor_changelevelproperty_before_mapper(varlist, pretvar, paramCount);
	LONG ltemp, ltemp2;
	DOUBLE dbltemp;
	int i;
	ScriptVariant* arg = NULL;

	if(paramCount < 2)
	{
		*pretvar = NULL;
		return E_FAIL;
	}

	mapstrings_drawmethodproperty(varlist, paramCount);

	arg = varlist[1];

	switch(obor_level_property_native(varlist[0]->lVal))
	{
	case _lp_rocking:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			level->rocking = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _lp_bgspeed:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			level->bgspeed = (float)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _lp_scrollspeed:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			level->scrollspeed = (float)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _lp_cameraxoffset:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			level->cameraxoffset = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _lp_camerazoffset:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			level->camerazoffset = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _lp_gravity:
		if(SUCCEEDED(ScriptVariant_DecimalValue(arg, &dbltemp)))
			level->gravity = (float)dbltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _lp_maxfallspeed:
		if(SUCCEEDED(ScriptVariant_DecimalValue(arg, &dbltemp)))
			level->maxfallspeed = (float)dbltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _lp_maxtossspeed:
		if(SUCCEEDED(ScriptVariant_DecimalValue(arg, &dbltemp)))
			level->maxtossspeed = (float)dbltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _lp_quake:
		if(SUCCEEDED(ScriptVariant_IntegerValue(arg, &ltemp)))
			level->quake = (int)ltemp;
		else (*pretvar)->lVal = (LONG)0;
		break;
	case _lp_hole:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[1], &ltemp)) && ltemp>=0)
		{
			if(ltemp>=level->numholes) {
				__reallocto(level->holes, level->numholes, ltemp+1);
				level->numholes = ltemp+1;
			}
			if (paramCount==4 )
			{
				if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp2))	&& ltemp2>=0 && ltemp2<7
					&& SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)) )
					level->holes[ltemp][ltemp2] = (float)dbltemp;
				else (*pretvar)->lVal = (LONG)0;
			}
			else if (paramCount==9)
			{
				for (i=0; i<7; i++)
				{
					if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp))) {
						level->holes[ltemp][i] = (float)dbltemp;
					} else {
						(*pretvar)->lVal = (LONG)0;
						break;
					}
				}
			}
			else (*pretvar)->lVal = (LONG)0;
			
		}
		else (*pretvar)->lVal = (LONG)0;
		break;
	}
	case _lp_wall:
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[1], &ltemp)) && ltemp>=0)
		{
			if(ltemp>=level->numwalls) {
				__reallocto(level->walls, level->numwalls, ltemp+1);
				level->numwalls = ltemp+1;
			}
			if (paramCount==4 )
			{
				if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[2], &ltemp2))	&& ltemp2>=0 && ltemp2<8
					&& SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp)) )
					level->walls[ltemp][ltemp2] = (float)dbltemp;
				else (*pretvar)->lVal = (LONG)0;
			}
			else if (paramCount==10)
			{
				for (i=0; i<8; i++)
				{
					if(SUCCEEDED(ScriptVariant_DecimalValue(varlist[3], &dbltemp))) {
						level->walls[ltemp][i] = (float)dbltemp;
					} else {
						(*pretvar)->lVal = (LONG)0;
						break;
					}
				}
			}
			else (*pretvar)->lVal = (LONG)0;
			
		}
		else (*pretvar)->lVal = (LONG)0;
		break;
	}
	default:
		printf("The level property is read-only.\n");
		*pretvar = NULL;
		return E_FAIL;
		break;
	}

	return S_OK;
}


//shutdown(status, message)
HRESULT openbor_shutdown(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ltemp = 0;

	*pretvar = NULL;

	if(paramCount > 0 && FAILED(ScriptVariant_IntegerValue(varlist[0], &ltemp))) goto shutdown_error;
	if(paramCount > 1 && varlist[1]->vt != VT_STR) goto shutdown_error;

	shutdown((int)ltemp,  paramCount > 1?StrCache_Get(varlist[0]->strVal):(DEFAULT_SHUTDOWN_MESSAGE));

	return S_OK;
shutdown_error:
	printf("shutdown(status, message): both parameters are optional but must be valid.\n");
	return E_FAIL;
}

//jumptobranch(name, immediate)
HRESULT openbor_jumptobranch(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ltemp;
	extern char branch_name[MAX_NAME_LEN+1];
	extern int  endgame;

	*pretvar = NULL;
	if(paramCount < 1) goto jumptobranch_error;
	if(varlist[0]->vt != VT_STR) goto jumptobranch_error;

	strncpy(branch_name, StrCache_Get(varlist[0]->strVal), MIN(MAX_NAME_LEN, MAX_STR_VAR_LEN)); // copy the string value to branch name

	if(paramCount >= 2)
	{
		if(SUCCEEDED(ScriptVariant_IntegerValue(varlist[1], &ltemp)))
		{
			endgame = (int)ltemp;
			// 1 means goto that level immediately, or, wait until the level is complete
		}
		else goto jumptobranch_error;
	}

	return S_OK;
jumptobranch_error:
	printf("Function requires 1 string value, the second argument is optional(int): jumptobranch(name, immediate)\n");
	return E_FAIL;
}

//bindentity(entity, target, x, z, a, direction, bindanim);
//bindentity(entity, NULL()); // unbind
HRESULT openbor_bindentity(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	entity* ent = NULL;
	entity* other = NULL;
	ScriptVariant* arg = NULL;
	void adjust_bind(entity* e);
	LONG x=0, z=0, a=0, dir=0, anim=0;

   *pretvar = NULL;
	if(paramCount < 2)
	{
		return E_FAIL;
	}

	ent = (entity*)(varlist[0])->ptrVal; //retrieve the entity
	if(!ent)  return S_OK;

	other = (entity*)(varlist[1])->ptrVal;
	if(!other)  {ent->bound = NULL; return S_OK;}

	ent->bound = other;

	if(paramCount < 3) goto BIND;
	// x
	arg = varlist[2];
	if(arg->vt != VT_EMPTY)
	{
		if(FAILED(ScriptVariant_IntegerValue(arg, &x)))  return E_FAIL;

		ent->bindoffset[0] = (int)x;
	}
	if(paramCount < 4) goto BIND;
	// z
	arg = varlist[3];
	if(arg->vt != VT_EMPTY)
	{
		if(FAILED(ScriptVariant_IntegerValue(arg, &z)))  return E_FAIL;
		ent->bindoffset[1] = (int)z;
	}
	if(paramCount < 5) goto BIND;
	// a
	arg = varlist[4];
	if(arg->vt != VT_EMPTY)
	{
		if(FAILED(ScriptVariant_IntegerValue(arg, &a)))  return E_FAIL;
		ent->bindoffset[2] = (int)a;
	}
	if(paramCount < 6) goto BIND;
	// direction
	arg = varlist[5];
	if(arg->vt != VT_EMPTY)
	{
		if(FAILED(ScriptVariant_IntegerValue(arg, &dir)))  return E_FAIL;
		ent->bindoffset[3] = (int)dir;
	}
	if(paramCount < 7) goto BIND;
	// animation
	arg = varlist[6];
	if(arg->vt != VT_EMPTY)
	{
		if(FAILED(ScriptVariant_IntegerValue(arg, &anim)))  return E_FAIL;
		ent->bindanim = (int)anim;
	}

BIND:
	adjust_bind(ent);

	return S_OK;
}

//array(size);
HRESULT openbor_array(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG size;
	void* array;

	if(!pretvar || !*pretvar) return E_FAIL;
	if(paramCount < 1 || !varlist || !varlist[0]) goto array_error;

	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &size)))
		goto array_error;

	if(size<=0 || (size_t)size > (size_t)-1 / sizeof(ScriptVariant) - 1) goto array_error;

	ScriptVariant_ChangeType(*pretvar, VT_PTR);
	array = malloc(sizeof(ScriptVariant)*((size_t)size+1));
	if(array) memset(array, 0, sizeof(ScriptVariant)*((size_t)size+1));
	(*pretvar)->ptrVal = (VOID*)array;

	if((*pretvar)->ptrVal==NULL)
	{
		printf("Not enough memory: array(%d)\n", (int)size);
		(*pretvar) = NULL;
		return E_FAIL;
	}

	ScriptVariant_ChangeType((ScriptVariant*)array, VT_INTEGER);
	((ScriptVariant*)array)->lVal = (LONG)size;

	/* unnamed: see the script heap index; inserted after the current node as before */
	List_InsertAfter(&scriptheap, (void*)((*pretvar)->ptrVal), NULL);
	obor_heap_index_add((void*)((*pretvar)->ptrVal), List_GetCurrentNode(&scriptheap));
	return S_OK;

array_error:
	printf("Function requires 1 positive int value: array(int size)\n");
	(*pretvar) = NULL;
	return E_FAIL;
}


//size(array)
/* The heap list identifies live arrays; native allocation size bounds all accesses.
 * An argument that is not a live array handle is refused: the originals index
 * whatever pointer the script passes. */
static size_t obor_array_capacity(const ScriptVariant *handle)
{
	Node *node;
	size_t bytes;
	if(!handle || handle->vt != VT_PTR || !handle->ptrVal) return 0;
	node = obor_heap_index_find(handle->ptrVal);
	if(!node || node->name) return 0;	/* the script heap stores arrays unnamed */
	bytes = obor_allocation_size(handle->ptrVal);
	if(bytes / sizeof(ScriptVariant) <= 1) return 0;
	return bytes / sizeof(ScriptVariant) - 1;
}

HRESULT openbor_size(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	if(paramCount < 1 || !varlist || !obor_array_capacity(varlist[0])) goto size_error;

	ScriptVariant_Copy(*pretvar, ((ScriptVariant*)varlist[0]->ptrVal));

	return S_OK;

size_error:
	/* The first builds that have size() report it with the message of get(). */
	if(obor_profile_build < 3707)
		printf("Function requires 1 array handle and 1 int value: get(array, int index)\n");
	else
		printf("Function requires 1 array handle: size(array)\n");
	(*pretvar) = NULL;
	return E_FAIL;
}

//get(array, index);
HRESULT openbor_get(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ind, size = 0;
	size_t capacity;

	if(paramCount < 2 ) goto get_error;

	if(!varlist || !(capacity = obor_array_capacity(varlist[0]))) goto get_error;

	if(FAILED(ScriptVariant_IntegerValue(varlist[1], &ind)))
		goto get_error;

	if(FAILED(ScriptVariant_IntegerValue(((ScriptVariant*)varlist[0]->ptrVal), &size)) ||
	   size < 0 || (size_t)size > capacity) goto get_error;
	if(ind<0 || ind>=size) goto get_error2;

	ScriptVariant_Copy(*pretvar, ((ScriptVariant*)varlist[0]->ptrVal)+ind+1);

	return S_OK;

get_error:
	printf("Function requires 1 array handle and 1 int value: get(array, int index)\n");
	(*pretvar) = NULL;
	return E_FAIL;
get_error2:
	printf("Array bound out of range: %d, max %d\n", ind, size-1);
	(*pretvar) = NULL;
	return E_FAIL;
}

//set(array, index, value);
HRESULT openbor_set(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ind, size = 0;
	size_t capacity;
	(*pretvar) = NULL;

	if(paramCount < 3 ) goto set_error;

	if(!varlist || !(capacity = obor_array_capacity(varlist[0]))) goto set_error;

	if(FAILED(ScriptVariant_IntegerValue(varlist[1], &ind)))
		goto set_error;

	if(FAILED(ScriptVariant_IntegerValue(((ScriptVariant*)varlist[0]->ptrVal), &size)) ||
	   size < 0 || (size_t)size > capacity) goto set_error;
	if(ind<0 || ind>=size) goto set_error2;

	ScriptVariant_Copy(((ScriptVariant*)varlist[0]->ptrVal)+ind+1, varlist[2]);

	return S_OK;

set_error:
	printf("Function requires 1 array handle, 1 int value and 1 value: set(array, int index, value)\n");
	return E_FAIL;
set_error2:
	printf("Array bound out of range: %d, max %d\n", ind, size-1);
	return E_FAIL;
}

//allocscreen(int w, int h);
HRESULT openbor_allocscreen(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG w, h;
	s_screen* screen;

	if(paramCount < 2) goto allocscreen_error;

	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &w)))
		goto allocscreen_error;
	if(FAILED(ScriptVariant_IntegerValue(varlist[1], &h)))
		goto allocscreen_error;


	ScriptVariant_ChangeType(*pretvar, VT_PTR);
	screen = allocscreen((int)w, (int)h, screenformat);
	if(screen) clearscreen(screen);
	(*pretvar)->ptrVal = (VOID*)screen;

	if((*pretvar)->ptrVal==NULL)
	{
		printf("Not enough memory: allocscreen(%d, %d)\n", (int)w, (int)h);
		(*pretvar) = NULL;
		return E_FAIL;
	}
	List_InsertAfter(&scriptheap, (void*)((*pretvar)->ptrVal), "openbor_allocscreen");
	obor_heap_index_add((void*)((*pretvar)->ptrVal), List_GetCurrentNode(&scriptheap));
	return S_OK;

allocscreen_error:
	printf("Function requires 2 int values: allocscreen(int width, int height)\n");
	(*pretvar) = NULL;
	return E_FAIL;
}

//clearscreen(s_screen* screen)
HRESULT openbor_clearscreen(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	s_screen* screen;

	*pretvar = NULL;
	if(paramCount != 1) goto clearscreen_error;
	if(varlist[0]->vt != VT_PTR) goto clearscreen_error;

	screen = (s_screen*)varlist[0]->ptrVal;

	if(screen == NULL)
	{
		printf("Error: NULL pointer passed to clearscreen(void screen)\n");
		*pretvar = NULL;
		return E_FAIL;
	}
	clearscreen(screen);
	return S_OK;

clearscreen_error:
	printf("Function requires a screen pointer: clearscreen(void screen)\n");
	return E_FAIL;
}

// ===== changedrawmethod ======
enum drawmethod_enum
{
	_dm_alpha,
	_dm_amplitude,
	_dm_beginsize,
	_dm_centerx,
	_dm_centery,
	_dm_channelb,
	_dm_channelg,
	_dm_channelr,
	_dm_enabled,
	_dm_endsize,
	_dm_fillcolor,
	_dm_flag,
	_dm_fliprotate,
	_dm_flipx,
	_dm_perspective,
	_dm_remap,
	_dm_reset,
	_dm_rotate,
	_dm_scalex,
	_dm_scaley,
	_dm_shiftx,
	_dm_table,
	_dm_tintcolor,
	_dm_tintmode,
	_dm_transbg,
	_dm_watermode,
	_dm_wavelength,
	_dm_wavespeed,
	_dm_wavetime,
	_dm_xrepeat,
	_dm_xspan,
	_dm_yrepeat,
	_dm_yspan,
	_dm_the_end,
};


void mapstrings_drawmethodproperty(ScriptVariant** varlist, int paramCount)
{
	char *propname = NULL;
	int prop;

	static const char* proplist[] = {
		"alpha",
		"amplitude",
		"beginsize",
		"centerx",
		"centery",
		"channelb",
		"channelg",
		"channelr",
		"enabled",
		"endsize",
		"fillcolor",
		"flag",
		"fliprotate",
		"flipx",
		"perspective",
		"remap",
		"reset",
		"rotate",
		"scalex",
		"scaley",
		"shiftx",
		"table",
		"tintcolor",
		"tintmode",
		"transbg",
		"watermode",
		"wavelength",
		"wavespeed",
		"wavetime",
		"xrepeat",
		"xspan",
		"yrepeat",
		"yspan",
	};


	if(paramCount < 2) return;
    static const char *before_channels[] = {"alpha", "amplitude", "beginsize", "centerx", "centery", "enabled", "endsize", "fillcolor", "flag", "fliprotate", "flipx", "perspective", "remap", "reset", "rotate", "scalex", "scaley", "shiftx", "table", "transbg", "watermode", "wavelength", "wavespeed", "wavetime", "xrepeat", "xspan", "yrepeat", "yspan"};
    static const char *before_tint[] = {"alpha", "amplitude", "beginsize", "centerx", "centery", "channelb", "channelg", "channelr", "enabled", "endsize", "fillcolor", "flag", "fliprotate", "flipx", "perspective", "remap", "reset", "rotate", "scalex", "scaley", "shiftx", "table", "transbg", "watermode", "wavelength", "wavespeed", "wavetime", "xrepeat", "xspan", "yrepeat", "yspan"};
    const char **native_properties = proplist;
    int native_count = _dm_the_end;
    if(obor_profile_build < 3730) {
        native_properties = before_channels;
        native_count = sizeof(before_channels) / sizeof(*before_channels);
    } else if(obor_profile_build < 3731) {
        native_properties = before_tint;
        native_count = sizeof(before_tint) / sizeof(*before_tint);
    }
    if(obor_profile_build < 3556) native_count -= 4;
    MAPSTRINGS(varlist[1], native_properties, native_count,
        "Property name '%s' is not supported by drawmethod.\n");
}

// changedrawmethod(entity, propertyname, value);
HRESULT openbor_changedrawmethod(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	entity* e;
	LONG temp = 0;
	DOUBLE ftemp = 0;
	s_drawmethod *pmethod;
	*pretvar = NULL;

	if(paramCount < 3)
		goto changedm_error;

	mapstrings_drawmethodproperty(varlist, paramCount);

	if(varlist[0]->vt==VT_EMPTY) e = NULL;
	else if(varlist[0]->vt==VT_PTR) e = (entity*)varlist[0]->ptrVal;
	else goto changedm_error;

	if(e) pmethod = &(e->drawmethod);
	else  pmethod = &(drawmethod);

    /* Both compiler-lowered strings and numeric properties use the original
       profile's numbering. Translate only for dispatch to the shared fields. */
    LONG property = varlist[1]->lVal;
    if(obor_profile_build < 3731) {
        const LONG native_count = _dm_the_end - (obor_profile_build < 3730 ? 5 : 2) -
                                  (obor_profile_build < 3556 ? 4 : 0);
        if(property < 0 || property >= native_count) property = -1;
        else {
            if(obor_profile_build < 3730 && property >= _dm_channelb) property += 3;
            if(property >= _dm_tintcolor) property += 2;
        }
    }
	switch(property){

	case _dm_alpha:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->alpha = (int)temp;
	break;
	case _dm_amplitude:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->water.amplitude = (int)temp;
	break;
	case _dm_beginsize:
		if(FAILED(ScriptVariant_DecimalValue(varlist[2], &ftemp))) return E_FAIL;
		pmethod->water.beginsize = (float)ftemp;
	break;
	case _dm_centerx:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->centerx = (int)temp;
	break;
	case _dm_centery:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->centery = (int)temp;
	break;
	case _dm_channelb:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->channelb = (int)temp;
	break;
	case _dm_channelg:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->channelg = (int)temp;
	break;
	case _dm_channelr:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->channelr = (int)temp;
	break;
	case _dm_enabled:
	case _dm_flag:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->flag = (int)temp;
	break;
	case _dm_endsize:
		if(FAILED(ScriptVariant_DecimalValue(varlist[2], &ftemp))) return E_FAIL;
		pmethod->water.endsize = (float)ftemp;
	break;
	case _dm_fillcolor:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->fillcolor = (int)temp;
	break;
	case _dm_fliprotate:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->fliprotate = (int)temp;
	break;
	case _dm_flipx:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->flipx = (int)temp;
	break;
	case _dm_perspective:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->water.perspective = (int)temp;
	break;
	case _dm_remap:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->remap = (int)temp;
	break;
	case _dm_reset:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		if(temp) *pmethod = plainmethod;
	break;
	case _dm_rotate:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->rotate = (int)temp;
	break;
	case _dm_scalex:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->scalex = (int)temp;
	break;
	case _dm_scaley:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->scaley = (int)temp;
	break;
	case _dm_shiftx:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->shiftx = (int)temp;
	break;
	case _dm_table:
		if(varlist[2]->vt != VT_PTR && varlist[2]->vt != VT_EMPTY ) return E_FAIL;
		pmethod->table = (void*)varlist[2]->ptrVal;
	break;
	case _dm_tintmode:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->tintmode = (int)temp;
	break;
	case _dm_tintcolor:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->tintcolor = (int)temp;
	break;
	case _dm_transbg:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->transbg = (int)temp;
	break;
	case _dm_watermode:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->water.watermode = (int)temp;
	break;
	case _dm_wavelength:
		if(FAILED(ScriptVariant_DecimalValue(varlist[2], &ftemp))) return E_FAIL;
		pmethod->water.wavelength = (float)ftemp;
	break;
	case _dm_wavespeed:
		if(FAILED(ScriptVariant_DecimalValue(varlist[2], &ftemp))) return E_FAIL;
		pmethod->water.wavespeed = (float)ftemp;
	break;
	case _dm_wavetime:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->water.wavetime = (int)(temp*pmethod->water.wavespeed);
	break;
	case _dm_xrepeat:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->xrepeat = (int)temp;
	break;
	case _dm_yrepeat:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->yrepeat = (int)temp;
	break;
	case _dm_xspan:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->xspan = (int)temp;
	break;
	case _dm_yspan:
		if(FAILED(ScriptVariant_IntegerValue(varlist[2], &temp))) return E_FAIL;
		pmethod->yspan = (int)temp;
	break;
	default:
	break;

	}

	return S_OK;

changedm_error:
	printf("Function changedrawmethod must have at least 3 parameters: entity, propertyname, value\n");
	return E_FAIL;
}


//deprecated
//setdrawmethod(entity, int flag, int scalex, int scaley, int flipx, int flipy, int shiftx, int alpha, int remap, int fillcolor, int rotate, int fliprotate, int transparencybg, void* colourmap, int centerx, int centery);
HRESULT openbor_setdrawmethod(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG value[14];
	entity* e;
	s_drawmethod *pmethod;
	int i;

	*pretvar = NULL;
	if(paramCount<2) goto setdrawmethod_error;

	if(varlist[0]->vt==VT_EMPTY) e = NULL;
	else if(varlist[0]->vt==VT_PTR) e = (entity*)varlist[0]->ptrVal;
	else goto setdrawmethod_error;

	if(e) pmethod = &(e->drawmethod);
	else  pmethod = &(drawmethod);

	memset(value, 0, sizeof(LONG)*14);
	for(i=1; i<paramCount && i<13; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i-1))) goto setdrawmethod_error;
	}

	if(paramCount>=14 && varlist[13]->vt!=VT_PTR && varlist[13]->vt!=VT_EMPTY) goto setdrawmethod_error;

	for(i=14; obor_profile_build >= 3551 && i<paramCount && i<16; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+(i-2)))) goto setdrawmethod_error;
	}

	pmethod->flag = (int)value[0];
	pmethod->scalex = (int)value[1];
	pmethod->scaley = (int)value[2];
	pmethod->flipx = (int)value[3];
	pmethod->flipy = (int)value[4];
	pmethod->shiftx = (int)value[5];
	pmethod->alpha = (int)value[6];
	pmethod->remap = (int)value[7];
	pmethod->fillcolor = (int)value[8];
	pmethod->rotate = ((int)value[9])%360;
	pmethod->fliprotate = (int)value[10];
	pmethod->transbg = (int)value[11];
	if(paramCount>=14) pmethod->table=(unsigned char*)varlist[13]->ptrVal;
    if(obor_profile_build >= 3551)
    {
		pmethod->centerx = (int)value[12];
		pmethod->centery = (int)value[13];
    }

	if(pmethod->rotate<0) pmethod->rotate += 360;
	return S_OK;

setdrawmethod_error:
    if(obor_profile_build < 3551)
    {
        printf("Function need a valid entity handle and at least 1 interger parameter, all other parameters should be integers: setdrawmethod(entity, int flag, int scalex, int scaley, int flipx, int flipy, int shiftx, int alpha, int remap, int fillcolor, int rotate, int fliprotate, int transparencybg, void* colourmap)\n");
    }
    else
    {
        printf("Function need a valid entity handle and at least 1 interger parameter, setdrawmethod(entity, int flag, int scalex, int scaley, int flipx, int flipy, int shiftx, int alpha, int remap, int fillcolor, int rotate, int fliprotate, int transparencybg, void* colourmap, centerx, centery)\n");
    }
	return E_FAIL;
}

//updateframe(entity, int frame);
HRESULT openbor_updateframe(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG f;
	entity* e;
	void update_frame(entity* ent, int f);

	*pretvar = NULL;
	if(paramCount<2) goto updateframe_error;

	if(varlist[0]->vt==VT_EMPTY) e = NULL;
	else if(varlist[0]->vt==VT_PTR) e = (entity*)varlist[0]->ptrVal;
	else goto updateframe_error;

	if(!e) goto updateframe_error;

	if(FAILED(ScriptVariant_IntegerValue(varlist[1], &f))) goto updateframe_error;

	update_frame(e, (int)f);

	return S_OK;

updateframe_error:
	printf("Function need a valid entity handle and at an interger parameter: updateframe(entity, int frame)\n");
	return E_FAIL;
}

//performattack(entity, int anim, int resetable);
HRESULT openbor_performattack(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG anim, resetable=0;
	entity* e;

	*pretvar = NULL;
	if(paramCount<1) goto performattack_error;

	if(varlist[0]->vt==VT_EMPTY) e = NULL;
	else if(varlist[0]->vt==VT_PTR) e = (entity*)varlist[0]->ptrVal;
	else goto performattack_error;

	if(!e) goto performattack_error;

	e->takeaction = common_attack_proc;
	e->attacking = 1;
	e->idling = 0;
	e->drop = 0;
	e->falling = 0;
	e->inpain = 0;
	e->blocking = 0;

	if(paramCount==1) return S_OK;

	if(paramCount>1 && FAILED(ScriptVariant_IntegerValue(varlist[1], &anim))) goto performattack_error;
	if(paramCount>2 && FAILED(ScriptVariant_IntegerValue(varlist[2], &resetable)))  goto performattack_error;
	ent_set_anim(e, (int)anim, (int)resetable);

	return S_OK;

performattack_error:
	printf("Function need a valid entity handle, the other 2 integer parameters are optional: performattack(entity, int anim, int resetable)\n");
	return E_FAIL;
}

//setidle(entity, int anim, int resetable, int stalladd);
HRESULT openbor_setidle(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG anim=0, resetable=0, stalladd=0;
	entity* e;
	extern unsigned int time;

	*pretvar = NULL;
	if(paramCount<1) goto setidle_error;

	if(varlist[0]->vt==VT_EMPTY) e = NULL;
	else if(varlist[0]->vt==VT_PTR) e = (entity*)varlist[0]->ptrVal;
	else goto setidle_error;

	if(!e) goto setidle_error;

	e->takeaction = NULL;
	e->attacking = 0;
	e->idling = 1;
	e->drop = 0;
	e->falling = 0;
	e->inpain = 0;
	e->blocking = 0;
	e->nograb = 0;
    if(obor_profile_build >= 3522)
    {
	e->destx = e->x;
	e->destz = e->z;
    }

	if(paramCount==1) return S_OK;

	if(paramCount>1 && FAILED(ScriptVariant_IntegerValue(varlist[1], &anim))) goto setidle_error;
	if(paramCount>2 && FAILED(ScriptVariant_IntegerValue(varlist[2], &resetable)))  goto setidle_error;
	if(paramCount>3 && FAILED(ScriptVariant_IntegerValue(varlist[3], &stalladd)))  goto setidle_error;
	ent_set_anim(e, (int)anim, (int)resetable);

	if(stalladd>0) e->stalltime = time+stalladd;

	return S_OK;

setidle_error:
	printf("Function need a valid entity handle, the other 3 integer parameters are optional: setidle(entity, int anim, int resetable, int stalladd)\n");
	return E_FAIL;
}

//getentity(int index_from_list)
HRESULT openbor_getentity(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG ind;
	extern entity** ent_list;
	extern int ent_list_size;

	if(paramCount!=1) goto getentity_error;

	if(FAILED(ScriptVariant_IntegerValue(varlist[0], &ind))) goto getentity_error;

	ScriptVariant_Clear(*pretvar);

	if((int)ind>=0 &&
       (obor_profile_build < 3661 ? (int)ind < MAX_ENTS : (int)ind < ent_list_size))
	{
		ScriptVariant_ChangeType(*pretvar, VT_PTR);
		(*pretvar)->ptrVal = ent_list && (int)ind < ent_list_size ? (VOID*)ent_list[(int)ind] : NULL;
	}
	//else, it should return an empty value
	return S_OK;

getentity_error:
	printf("Function need an integer parameter: getentity(int index_in_list)\n");
	*pretvar = NULL;
	return E_FAIL;
}


//loadmodel(name)
HRESULT openbor_loadmodel(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG unload = 0;
	s_model* model;
	if(paramCount<1) goto loadmodel_error;
	if(varlist[0]->vt!=VT_STR) goto loadmodel_error;

	 ScriptVariant_ChangeType(*pretvar, VT_PTR);
    if(obor_profile_build < 3633 ? paramCount == 2 : paramCount >= 2)
    {
        if(FAILED(ScriptVariant_IntegerValue(varlist[1], &unload))) goto loadmodel_error;
    }

	model = load_cached_model(StrCache_Get(varlist[0]->strVal), "openbor_loadmodel", (char)unload);

	if(obor_profile_build >= 3633 && paramCount>=3 && model) model_cache[model->index].selectable = (char)ScriptVariant_IsTrue(varlist[2]);

	(*pretvar)->ptrVal = (VOID*)model;

	//else, it should return an empty value
	return S_OK;

loadmodel_error:
    if(obor_profile_build < 3612)
    {
        printf("Function needs a string and boolean parameters: loadmodel(name, unload)\n");
    }
    else if(obor_profile_build < 3641)
    {
        printf("Function needs a string and integer parameters: loadmodel(name, unload)\n");
    }
    else
    {
        printf("Function needs a string and integer parameters: loadmodel(name, unload, selectable)\n");
    }
	ScriptVariant_Clear(*pretvar);
	*pretvar = NULL;
	return E_FAIL;
}

// load a sprite which doesn't belong to the sprite_cache
// loadsprite(path)
HRESULT openbor_loadsprite(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	extern s_sprite * loadsprite2(char *filename, int* width, int* height);
	if(paramCount!=1) goto loadsprite_error;

	if(varlist[0]->vt!=VT_STR) goto loadsprite_error;

	ScriptVariant_ChangeType(*pretvar, VT_PTR);
	if(((*pretvar)->ptrVal = (VOID*)loadsprite2(StrCache_Get(varlist[0]->strVal), NULL, NULL)))
	{
		List_InsertAfter(&scriptheap, (void*)((*pretvar)->ptrVal), "openbor_loadsprite");
		obor_heap_index_add((void*)((*pretvar)->ptrVal), List_GetCurrentNode(&scriptheap));
	}
	//else, it should return an empty value
	return S_OK;

loadsprite_error:
	printf("Function need a string parameter: loadsprite(path)\n");
	ScriptVariant_Clear(*pretvar);
	*pretvar = NULL;
	return E_FAIL;
}

// debug only for now
HRESULT openbor_options(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	void options();
	options();
	*pretvar = NULL;
	return S_OK;
}

//playgif(path, int x, int y, int noskip)
HRESULT openbor_playgif(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	LONG temp[3] = {0,0,0}; //x,y,noskip
	int i;
	extern unsigned char pal[1024];
	extern int playgif(char *filename, int x, int y, int noskip);
	if(paramCount<1) goto playgif_error;

	if(varlist[0]->vt!=VT_STR) goto playgif_error;

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	for(i=0; i<3 && i<paramCount-1; i++)
	{
		if(FAILED(ScriptVariant_IntegerValue(varlist[i+1], temp+i))) goto playgif_error;
	}
	(*pretvar)->lVal = (LONG)playgif(StrCache_Get(varlist[0]->strVal), (int)(temp[0]), (int)(temp[1]), (int)(temp[2]));
	palette_set_corrected(pal, savedata.gamma,savedata.gamma,savedata.gamma, savedata.brightness,savedata.brightness,savedata.brightness);
	return S_OK;

playgif_error:
	printf("Function need a string parameter, other parameters are optional: playgif(path, int x, int y, int noskip)\n");
	*pretvar = NULL;
	return E_FAIL;
}


// basic ai checkings, make it easier for modder to create their own think script
HRESULT openbor_aicheckwarp(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG) ai_check_warp();
	return S_OK;
}
HRESULT openbor_aichecklie(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG) ai_check_lie();
	return S_OK;
}
HRESULT openbor_aicheckgrabbed(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG) ai_check_grabbed();
	return S_OK;
}
HRESULT openbor_aicheckgrab(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG) ai_check_grab();
	return S_OK;
}
HRESULT openbor_aicheckescape(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG) ai_check_escape();
	return S_OK;
}
HRESULT openbor_aicheckbusy(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG) ai_check_busy();
	return S_OK;
}
HRESULT openbor_aicheckattack(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG) common_attack();
	return S_OK;
}
HRESULT openbor_aicheckmove(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG) common_move();
	return S_OK;
}
HRESULT openbor_aicheckjump(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG) common_try_jump();
	return S_OK;
}
HRESULT openbor_aicheckpathblocked(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
	(*pretvar)->lVal = (LONG) checkpathblocked();
	return S_OK;
}

// complex, so make a function for ai
// adjustwalkanimation(ent, target);
HRESULT openbor_adjustwalkanimation(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	entity* e, *t, *temp;

	*pretvar = NULL;

	if(paramCount<1) e = self;
	else if(varlist[0]->vt==VT_PTR) e = (entity*)varlist[0]->ptrVal;
	else goto adjustwalkanimation_error;

	if(paramCount<2) t = NULL;
	else if(varlist[1]->vt==VT_PTR) t = (entity*)varlist[obor_profile_build < 3504 ? 0 : 1]->ptrVal;
	else if(varlist[1]->vt==VT_EMPTY) t = NULL;
	else goto adjustwalkanimation_error;

	temp = self;

	self = e;
	adjust_walk_animation(t);
	self = temp;

	return S_OK;
adjustwalkanimation_error:
	printf("Function adjustwalkanimation(entity, target), both parameters are optional, but must be valid.");
	return E_FAIL;
}

//finditem(entity)
HRESULT openbor_finditem(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	entity* e, *t, *temp;

    if(obor_profile_build < 3507) *pretvar = NULL;

	if(paramCount<1) e = self;
	else if(varlist[0]->vt==VT_PTR) e = (entity*)varlist[0]->ptrVal;
	else goto finditem_error;

	temp = self;

	self = e;
	t = normal_find_item();
	self = temp;

    if(obor_profile_build >= 3507)
    {
	ScriptVariant_ChangeType(*pretvar, VT_PTR);
	(*pretvar)->ptrVal = (VOID*)t;
    }

	return S_OK;
finditem_error:

	*pretvar = NULL;
	printf("Function finditem(entity), entity is optional, but must be valid.");
	return E_FAIL;
}

//pickup(entity, item)
HRESULT openbor_pickup(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	entity* e, *t, *temp;

	*pretvar = NULL;

	if(paramCount<2) goto pickup_error;

	if(varlist[0]->vt==VT_PTR) e = (entity*)varlist[0]->ptrVal;
	else goto pickup_error;

	if(varlist[1]->vt==VT_PTR) t = (entity*)varlist[obor_profile_build < 3504 ? 0 : 1]->ptrVal;
	else goto pickup_error;

	if(!e || !t) goto pickup_error;

	temp = self;

	self = e;
	common_pickupitem(t);
	self = temp;

	return S_OK;
pickup_error:
	printf("Function pickup(entity, item), handles must be valid.");
	return E_FAIL;
}

//waypoints(ent, x1, z1, x2, z2, x3, z3, ...)
//zero length list means clear waypoints
HRESULT openbor_waypoints(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){
	int num, i;
	point2d* wp = NULL;
	DOUBLE x, z;

	entity* e;
	*pretvar = NULL;

	if(paramCount<1) goto wp_error;

	if(varlist[0]->vt==VT_PTR) e = (entity*)varlist[0]->ptrVal;
	else goto wp_error;

	num = (paramCount-1)/2;
	if(num>0) {
		//append
		wp = (point2d*)malloc(sizeof(point2d)*(num+e->numwaypoints));

		for(i=0; i<num ; i++){
			if(FAILED(ScriptVariant_DecimalValue(varlist[1], &x)))
				goto wp_error;

			if(FAILED(ScriptVariant_DecimalValue(varlist[2], &z)))
				goto wp_error;

			wp[num-i-1].x = (float)x;
			wp[num-i-1].z = (float)z;
		}
		if(e->numwaypoints){
			for(i=0; i<e->numwaypoints; i++){
				wp[i+num] = e->waypoints[i];
			}
		}

		if(e->waypoints) free(e->waypoints);
		e->waypoints = wp;
		e->numwaypoints = num;
	} else {
		e->numwaypoints = 0;
		if(e->waypoints) free(e->waypoints);
		e->waypoints = NULL;
	}
	return S_OK;

wp_error:
	if(wp) free(wp);
	wp = NULL;
	printf("Function waypoints requires a valid entity handle and a list of x, z value pairs.");
	return E_FAIL;
}

//testmove(entity, x, z)
HRESULT openbor_testmove(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	entity* e;
	DOUBLE x, z;

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);

	if(paramCount<3) goto testmove_error;

	if(varlist[0]->vt==VT_PTR) e = (entity*)varlist[0]->ptrVal;
	else goto testmove_error;

	if(FAILED(ScriptVariant_DecimalValue(varlist[1], &x)))
		goto testmove_error;

	if(FAILED(ScriptVariant_DecimalValue(varlist[2], &z)))
		goto testmove_error;

	if(!e) goto testmove_error;

	(*pretvar)->lVal = (LONG) testmove(e, e->x, e->z, x, z);

	return S_OK;
testmove_error:
	*pretvar = NULL;
	printf("Function testmove(entity, x, z)");
	return E_FAIL;
}

//spriteq_draw(vscreen, 0, MIN_INT, MAX_INT, dx, dy)
HRESULT openbor_drawspriteq(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){

	LONG value[5] = {0, MIN_INT, MAX_INT, 0, 0};
	int i;
	s_screen* screen;
	extern s_screen* vscreen;

	*pretvar = NULL;

	if(paramCount<1) goto drawsq_error;

	if(varlist[0]->vt!=VT_PTR && varlist[0]->vt!=VT_EMPTY) goto drawsq_error;

	if(varlist[0]->ptrVal) screen = (s_screen*)varlist[0]->ptrVal;
	else screen = vscreen;

	for(i=1; i<paramCount && i<=5; i++){
		if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+i-1)))
			goto drawsq_error;
	}

	spriteq_draw(screen, (int)value[0], (int)value[1], (int)value[2], (int)value[3], (int)value[4]);

	return S_OK;

drawsq_error:
	printf("Function drawspriteq needs a valid screen handle and all other paramaters must be integers.");
	return E_FAIL;

}

HRESULT openbor_clearspriteq(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount){
	*pretvar = NULL;
	spriteq_clear();
	return S_OK;

}

// ===== gfxproperty ======
enum gfxproperty_enum
{
	_gfx_centerx,
	_gfx_centery,
	_gfx_height,
	_gfx_palette,
	_gfx_pixel,
	_gfx_pixelformat,
	_gfx_srcheight,
	_gfx_srcwidth,
	_gfx_width,
	_gfx_the_end,
};

void mapstrings_gfxproperty(ScriptVariant** varlist, int paramCount)
{
	char *propname = NULL;
	int prop;

	static const char* proplist[] = {
		"centerx",
		"centery",
		"height",
		"palette",
		"pixel",
		"pixelformat",
		"srcheight",
		"srcwidth",
		"width",
	};


	if(paramCount < 2) return;
    if(obor_profile_build < 3658)
    {
        static const char *legacy[] = {
            "centerx", "centery", "height", "pixel", "pixelformat",
            "srcheight", "srcwidth", "width"
        };
        MAPSTRINGS(varlist[1], legacy, (int)(sizeof(legacy)/sizeof(*legacy)),
            "Property name '%s' is not supported by gfxproperty.\n");
        return;
    }
	MAPSTRINGS(varlist[1], proplist, _gfx_the_end,
		"Property name '%s' is not supported by gfxproperty.\n");
}


// getgfxproperty(handle, propertyname, ...);
HRESULT openbor_getgfxproperty(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	s_screen* screen;
	s_sprite* sprite;
	s_bitmap* bitmap;
	LONG value[2] = {0,0}, v, property;
	void* handle;
	int i, x, y;

	if(paramCount < 2)
		goto ggp_error;

	mapstrings_gfxproperty(varlist, paramCount);

	if(varlist[0]->vt!=VT_PTR) goto ggp_error;
	
	handle = varlist[0]->ptrVal;

	if(!handle)  goto ggp_error;

	screen = (s_screen*)handle;
	sprite = (s_sprite*)handle;
	bitmap = (s_bitmap*)handle;

	ScriptVariant_ChangeType(*pretvar, VT_INTEGER);


	property = varlist[1]->lVal;
    /* Keep the caller's historical selector; translate only for dispatch. */
    if(obor_profile_build < 3658 && property >= _gfx_palette && property <= _gfx_width)
        ++property;
    switch(property){
	case _gfx_width:
		switch(screen->magic){
		case screen_magic:
			(*pretvar)->lVal = screen->width;
			break;
		case sprite_magic:
			(*pretvar)->lVal = sprite->width;
			break;
		case bitmap_magic:
			(*pretvar)->lVal = bitmap->width;
			break;
		default:
			goto ggp_error2;
		}
	break;
	case _gfx_height:
		switch(screen->magic){
		case screen_magic:
			(*pretvar)->lVal = screen->height;
			break;
		case sprite_magic:
			(*pretvar)->lVal = sprite->height;
			break;
		case bitmap_magic:
			(*pretvar)->lVal = bitmap->height;
			break;
		default:
			goto ggp_error2;
		}
	break;
	case _gfx_srcwidth:
		switch(screen->magic){
		case screen_magic:
			(*pretvar)->lVal = screen->width;
			break;
		case sprite_magic:
			(*pretvar)->lVal = sprite->srcwidth;
			break;
		case bitmap_magic:
			(*pretvar)->lVal = bitmap->width;
			break;
		default:
			goto ggp_error2;
		}
	break;
	case _gfx_srcheight:
		switch(screen->magic){
		case screen_magic:
			(*pretvar)->lVal = screen->height;
			break;
		case sprite_magic:
			(*pretvar)->lVal = sprite->srcheight;
			break;
		case bitmap_magic:
			(*pretvar)->lVal = bitmap->height;
			break;
		default:
			goto ggp_error2;
		}
	break;
	case _gfx_centerx:
		switch(screen->magic){
		case screen_magic:
		case bitmap_magic:
			(*pretvar)->lVal = 0;
			break;
		case sprite_magic:
			(*pretvar)->lVal = sprite->centerx;
			break;
		default:
			goto ggp_error2;
		}
	break;
	case _gfx_centery:
		switch(screen->magic){
		case screen_magic:
		case bitmap_magic:
			(*pretvar)->lVal = 0;
			break;
		case sprite_magic:
			(*pretvar)->lVal = sprite->centery;
			break;
		default:
			goto ggp_error2;
		}
	break;
	case _gfx_palette:
		ScriptVariant_ChangeType(*pretvar, VT_PTR);
		switch(screen->magic){
		case screen_magic:
			(*pretvar)->ptrVal = (VOID*)screen->palette;
			break;
		case sprite_magic:
			(*pretvar)->ptrVal = (VOID*)sprite->palette;
			break;
		case bitmap_magic:
			(*pretvar)->ptrVal = (VOID*)bitmap->palette;
			break;
		default:
			goto ggp_error2;
		}
	break;
	case _gfx_pixelformat:
		switch(screen->magic){
		case screen_magic:
			(*pretvar)->lVal = screen->pixelformat;
			break;
		case sprite_magic:
			(*pretvar)->lVal = sprite->pixelformat;
			break;
		case bitmap_magic:
			(*pretvar)->lVal = bitmap->pixelformat;
			break;
		default:
			goto ggp_error2;
		}
	break;
	case _gfx_pixel:
		if(paramCount<4) goto ggp_error3;
		for(i=2; i<4; i++){
			if(FAILED(ScriptVariant_IntegerValue(varlist[i], value+(i-2))))
				goto ggp_error4;
		}
		x = value[0]; y = value[1];
		switch(screen->magic){
		case bitmap_magic: //As long as the two structures are identical...
		case screen_magic: 
			if(x<0 || x>=screen->width || y<0 || y>=screen->height)
				v = 0;
			else 
			{
				switch(screen->pixelformat){
				case PIXEL_8:
				case PIXEL_x8:
					v = (LONG)(((unsigned char*)screen->data)[y*screen->width+x]);
					break;
				case PIXEL_16:
					v = (LONG)(((unsigned short*)screen->data)[y*screen->width+x]);
					break;
				case PIXEL_32:
					v = (LONG)(((unsigned*)screen->data)[y*screen->width+x]);
					break;
				default:
					v = 0;
				}
			}
			break;
		case sprite_magic:
			if(x<0 || x>=sprite->width || y<0 || y>=sprite->height)
				v = 0;
			else 
				v = (LONG)sprite_get_pixel(sprite,x,y);
			break;
		default: goto ggp_error2;
		}
		(*pretvar)->lVal = v;
	break;
	default:
	break;

	}

	return S_OK;

ggp_error:
	printf("Function getgfxproperty must have a valid handle and a property name.\n");
	*pretvar = NULL;
	return E_FAIL;
ggp_error2:
	printf("Function getgfxproperty encountered an invalid handle.\n");
	*pretvar = NULL;
	return E_FAIL;
ggp_error3:
	printf("You need to specify x, y value for getgfxproperty.\n");
	*pretvar = NULL;
	return E_FAIL;
ggp_error4:
	printf("Invalid x or y value for getgfxproperty.\n");
	*pretvar = NULL;
	return E_FAIL;
}

//allocscript(name, comment);
HRESULT openbor_allocscript(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	Script* ns;
	char* name = NULL, *comment = NULL;

	ns = malloc(sizeof(Script));

	if(ns==NULL) goto as_error;

	if(paramCount>=1 && varlist[0]->vt==VT_STR) name = (char*)StrCache_Get(varlist[0]->strVal);
	if(paramCount>=2 && varlist[1]->vt==VT_STR) {
        if(obor_profile_build == 3629) name = (char*)StrCache_Get(varlist[1]->strVal);
        else comment = (char*)StrCache_Get(varlist[1]->strVal);
    }

	Script_Init(ns, name, comment, 1);
	
	List_InsertAfter(&scriptheap, (void*)ns, "openbor_allocscript");
	obor_heap_index_add((void*)ns, List_GetCurrentNode(&scriptheap));

	if(obor_profile_build != 3629) ScriptVariant_ChangeType(*pretvar, VT_PTR);
	(*pretvar)->ptrVal = (VOID*)ns;
	return S_OK;

as_error:
	printf("Function allocscript failed to alloc enough memory.\n");
	(*pretvar) = NULL;
	return E_FAIL;
}

//loadscript(handle, path);
HRESULT openbor_loadscript(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	Script* ns = NULL;
	char* path = NULL;
	int load_script(Script* script, char* file);
	
	(*pretvar) = NULL;

	if(paramCount>=1 && varlist[0]->vt==VT_PTR) ns = (Script*)varlist[0]->ptrVal;
	if(ns==NULL || ns->magic!=script_magic) goto ls_error;
	if(paramCount>=2 && varlist[1]->vt==VT_STR) path = (char*)StrCache_Get(varlist[1]->strVal);
	if(path==NULL) goto ls_error;

	load_script(ns, path);
	//Script_Init(ns, name, comment, 1);
	//if(!load_script(ns, path)) goto ls_error2;

	return S_OK;

ls_error:
	printf("Function loadscript requires a valid script handle and a path.\n");
	return E_FAIL;
}

//compilescript(handle);
HRESULT openbor_compilescript(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	Script* ns = NULL;

	(*pretvar) = NULL;

	if(paramCount>=1 && varlist[0]->vt==VT_PTR) ns = (Script*)varlist[0]->ptrVal;
	if(ns==NULL || ns->magic!=script_magic) goto cs_error;

	Script_Compile(ns);

	return S_OK;

cs_error:
	printf("Function compilescript requires a valid script handle.\n");
	return E_FAIL;
}

//executescript(handle);
HRESULT openbor_executescript(ScriptVariant** varlist , ScriptVariant** pretvar, int paramCount)
{
	Script* ns = NULL;

	(*pretvar) = NULL;

	if(paramCount>=1 && varlist[0]->vt==VT_PTR) ns = (Script*)varlist[0]->ptrVal;
	if(ns==NULL || ns->magic!=script_magic) goto cs_error;

	Script_Execute(ns);

	return S_OK;

cs_error:
	printf("Function executescript requires a valid script handle.\n");
	return E_FAIL;
}


/* Historical graphics entry points. Object extents come from native owners. */
HRESULT openbor_zoom(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    extern int zoom_center_x, zoom_center_y, zoom_scale_x, zoom_scale_y, zoom_z;
    if(!pretvar) return E_FAIL;
    *pretvar = NULL;
    if(obor_profile_build >= 3552) return E_FAIL;
    if(!varlist || paramCount < 5) goto zoom_error;
    for(int i=0; i<5; ++i) if(!varlist[i]) goto zoom_error;
    if(FAILED(ScriptVariant_IntegerValue(varlist[0], &zoom_center_x))) goto zoom_error;
    if(FAILED(ScriptVariant_IntegerValue(varlist[1], &zoom_center_y))) goto zoom_error;
    if(FAILED(ScriptVariant_IntegerValue(varlist[2], &zoom_scale_x))) goto zoom_error;
    if(FAILED(ScriptVariant_IntegerValue(varlist[3], &zoom_scale_y))) goto zoom_error;
    if(FAILED(ScriptVariant_IntegerValue(varlist[4], &zoom_z))) goto zoom_error;
    return S_OK;
zoom_error:
    printf("Function requires 5 int values: zoom(int x, int y, int scalex, int scaley, int z)\n");
    return E_FAIL;
}

static int obor_legacy_sprite_pixel(const void *handle, size_t bytes, int x, int y, LONG *value)
{
    s_sprite header;
    const unsigned char *body = handle;
    size_t base = offsetof(s_sprite, data), entry, cursor;
    int offset;
    int64_t position = 0;
    if(bytes < base) return 0;
    memcpy(&header, handle, base);
    if(x < 0 || y < 0 || x >= header.width || y >= header.height) { *value = 0; return 1; }
    if((size_t)header.height > (bytes-base)/sizeof(int)) return 0;
    entry = base + (size_t)y*sizeof(int);
    memcpy(&offset, body+entry, sizeof(offset));
    if(offset < 0 || (size_t)offset > bytes-entry) return 0;
    cursor = entry + (size_t)offset;
    for(;;)
    {
        unsigned clear, count;
        if(cursor >= bytes) return 0;
        clear = body[cursor++];
        if(clear == 0xFF || position+clear > x) { *value = 0; return 1; }
        position += clear;
        if(cursor >= bytes) return 0;
        count = body[cursor++];
        if(!count) continue;
        if((size_t)count > bytes-cursor) return 0;
        if(position+count > x) { *value = (LONG)body[cursor+(size_t)(x-position)]; return 1; }
        position += count;
        cursor += count;
    }
}

HRESULT openbor_getpixel(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    LONG values[3] = {0,0,0}, value = 0;
    int magic, x, y;
    size_t bytes;
    const void *handle;
    if(!pretvar) return E_FAIL;
    if(obor_profile_build < 3565 || obor_profile_build >= 3627) { *pretvar = NULL; return E_FAIL; }
    if(!*pretvar) goto pixel_error;
    ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
    if(!varlist || paramCount < 3 || paramCount > 4 || !varlist[0] || varlist[0]->vt != VT_PTR) goto pixel_error;
    for(int pass=0; pass<2; ++pass)
        for(int i=1; i<paramCount; ++i)
            if(!varlist[i] || FAILED(ScriptVariant_IntegerValue(varlist[i], values+i-1))) goto pixel_error;
    handle = varlist[0]->ptrVal;
    bytes = obor_allocation_size(handle);
    if(bytes < sizeof(magic)) goto pixel_error;
    memcpy(&magic, handle, sizeof(magic));
    x = (int)values[0]; y = (int)values[1];
    if(values[2] == 0 && (magic == screen_magic || magic == bitmap_magic))
    {
        s_screen header;
        size_t start = offsetof(s_screen, data), width, height, pixel, needed;
        unsigned count;
        if(bytes < start) goto pixel_error;
        memcpy(&header, handle, start);
        if(x < 0 || y < 0 || x >= header.width || y >= header.height) value = 0;
        else
        {
            switch(header.pixelformat) {
                case PIXEL_8: case PIXEL_x8: count=1; break;
                case PIXEL_16: count=2; break;
                case PIXEL_32: count=4; break;
                default: goto pixel_error;
            }
            width=(size_t)header.width; height=(size_t)header.height;
            if(width > SIZE_MAX/count/height) goto pixel_error;
            needed=width*height*count;
            if(needed > bytes-start) goto pixel_error;
            pixel=((size_t)y*width+(size_t)x)*count;
            if(count==1) value=((const unsigned char *)handle)[start+pixel];
            else if(count==2) { uint16_t word; memcpy(&word,(const unsigned char *)handle+start+pixel,2); value=(LONG)word; }
            else { uint32_t word; memcpy(&word,(const unsigned char *)handle+start+pixel,4); value=(LONG)word; }
        }
    }
    else if(values[2] == 1 && magic == sprite_magic)
    {
        if(!obor_legacy_sprite_pixel(handle,bytes,x,y,&value)) goto pixel_error;
    }
    else goto pixel_error;
    (*pretvar)->lVal=value;
    return S_OK;
pixel_error:
    *pretvar=NULL;
    printf("Function getpixel(handle, x, y, type) requires a valid handle and at least two integer values.");
    return E_FAIL;
}
