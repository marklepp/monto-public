---
title: Test markdown
geometry: margin=2cm
fontsize: 11pt
---
\(progn:
letq contents []
. none
)
\def header (text):
  push contents: +' "A header: " text
  +' "# " text

\def md-list (... items):
  join "`n":
    map {: +' "- " _} items

\def table-of-contents ():
  +' "Table of contents:`n": md-list ... contents

\[table-of-contents]

\: header "Here's some markdown"

\: md-list
    "A thing"
    "Another thing"
    "Something else"

\(header "Here's some more")

\defmac listify (depth contents):
  cond:
    : >=' 0 depth
      . contents
    : not: listp contents
      . contents
    : ==' 0: len contents
      . [list]
    else:
      . [list ...: map {[listify (-' depth 1) _]} contents]

\defmac matrix (contents)
  [listify 2 contents]

\(matrix::
  (+' 1 2) 3 4
  5 6 7
  8 9 10
)
