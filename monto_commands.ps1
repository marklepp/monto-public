# requires python alias py
function monto {py ($PSScriptRoot + "/monto.py") @Args}
function watch-monto {py ($PSScriptRoot + "/monto_watcher.py") @Args}
function preprocess-monto {py ($PSScriptRoot + "/monto_preprocessor.py") @Args}
