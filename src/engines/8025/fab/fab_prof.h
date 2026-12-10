/*
 * FAB_EXT - native script extensions of the AnyBOR 8023 engine.
 * Script profiler hooks, called by the interpreter around every CALL.
 *
 * Compiled only with -DFAB_EXT (engine 8023); without it the hooks vanish.
 */
#ifndef FAB_PROF_H
#define FAB_PROF_H

#ifdef FAB_EXT
extern int fab_prof_on;
struct Interpreter;
struct Instruction;
void fab_prof_enter_call(void *interpreter, void *call);
void fab_prof_leave(void);
/* the script call stack, at a runtime error (profiler on) */
void fab_prof_print_stack(void);
/* call: the CALL instruction (script target or native function) */
#define FAB_PROF_ENTER(interp, call) do { if(fab_prof_on) fab_prof_enter_call(interp, call); } while(0)
#define FAB_PROF_LEAVE()     do { if(fab_prof_on) fab_prof_leave(); } while(0)
#define FAB_PROF_STACK_PRINT() fab_prof_print_stack()
#else
#define FAB_PROF_ENTER(interp, call) do { } while(0)
#define FAB_PROF_LEAVE()     do { } while(0)
#define FAB_PROF_STACK_PRINT() do { } while(0)
#endif

#endif
