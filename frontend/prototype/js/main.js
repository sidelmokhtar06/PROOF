/* PROOF Nocturne · Start. */
init('demo');
toMuseum('ready');
/* ?gate=0 skips the corridor and starts at chapter II (for testing) */
if (params.get('gate') === '0'){ gate.hidden = true; go('case', {inter:false}); }
else go('open', {inter:false});
