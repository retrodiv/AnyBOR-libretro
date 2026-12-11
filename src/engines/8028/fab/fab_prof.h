/*
 * FAB script extensions of the 8028-fab profile.
 * Script profiler hooks, called by the interpreter around every CALL. They do
 * nothing unless the script turns the profiler on (fab_profiler_enable), and
 * that function is registered in the 8028-fab profile only.
 */
#ifndef FAB_PROF_H
#define FAB_PROF_H

extern int fab_prof_on;
void fab_prof_enter_call(void *interpreter, void *call);
void fab_prof_leave(void);
/* the script call stack, at a runtime error (profiler on) */
void fab_prof_print_stack(void);
/* call: the CALL instruction (script target or native function) */
#define FAB_PROF_ENTER(interp, call) do { if(fab_prof_on) fab_prof_enter_call(interp, call); } while(0)
#define FAB_PROF_LEAVE()     do { if(fab_prof_on) fab_prof_leave(); } while(0)
#define FAB_PROF_STACK_PRINT() fab_prof_print_stack()

#endif
