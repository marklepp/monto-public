# monto-lang

Monto is a lisp-like little language for preprocessing text files.

# Origin

The language was born in need of producing text file notes with programmability.
I was tired of latex syntax and its semantics, and figured
I wanted a language that read tokens in as numbers, strings, symbols and lists instead of strings only,
with minimal delimiters in the resulting code. The result was a lisp augmented with indentation syntax.

# Preprocessor commands

You can run a preprocessor file with `py monto_preprocessor.py [filepath]`.

You can watch a folder for monto-file changes with `py monto_watcher.py [-recurse] [directory path]`

If you use powershell, these commands are available in monto_commands.ps1 as `preprocess-monto` and `watch-monto` respectively.

# Preprocessor syntax

The preprocessor uses the prefix `\` for the expressions to be run. Syntax inside the expressions 
follows the main language. In the preprocessor itself there are a couple of differences:

- `\def` defines a function and removes the source
- `\defmac` defines a macro and removes the source
- `\(+' 123 234)` runs (+' 123 234) and replaces the source with the result
- `\: +' 123 234` runs (+' 123 234) and replaces the source with the result
- `\[+' 123 234]` runs (+' 123 234) on the second cycle, and then replaces the source with the result
- `\{+' 123 234}` runs (+' 123 234) and replaces the source with the result in the source file instead of the output file

Example:

```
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

```

produces:

```

Table of contents:
- A header: Here's some markdown
- A header: Here's some more

# Here's some markdown

- A thing
- Another thing
- Something else

# Here's some more

```

# Main language syntax

The core of the syntax is lisp, but parentheses are replaced with indentation. During parsing, 
a colon '`:`' introduces a indentation block, an area where expressions on the same indentation
level as the first expression following the colon are parenthesised.
Any expressions that are more indented than the opener are expected to be inside the parentheses
of the expression. There is an implicit indentation block on the top level of the file.

  - Example script and what it's equivalent would be in lisp syntax:
    ```
    def add (a b):                          (def add (a b)
      +' a b                                  (+' a b)
                                            )
    ```

A indentation block can be interrupted for the rest of the line with a dot '`.`'. However this does not close
the block. The indentation block is continued, if the next item on the next line is on the block's indentation
level. The block ends only if the next object is on a shallower indentation than the block.

  - Example:
    ```
    print "Hello": get-name person . "!"    (print "Hello" (get-name person) "!")
    +': -' 1 2 . 3 4                        (+' (-' 1 2) 3 4
        +' 5 6 7 . 8                            (+' 5 6 7) 8
        . 9 10                                  9 10
                                            )
    ```

A list is created with a list literal `[1 2 3]` or the function `list`.

A list can be spread in the middle of a call or a list literal with '`...`' and 
the spreading can be stacked.

  - Example: `(+' ... [1 2 3])` = `6`
  - Example: `(+' ... ... [[1 2 3] [4 5 6]])` = `21`

Functions can have quoted args: call `((fn ('a) a) b)` will return the symbol `b`, not its value. 
I'm not sure if I keep this feature in later versions.

Strings can be either double quoted or indentation defined. The following are equal: 

```
| a string
  with newline
"a string`nwith newline"
```

## Function builder / pipe

A function can be created with a function builder. Function builder syntax is a curly parenthesized list.

Function builder uses the implicit argument symbol `_` for the piped value, or if there
are multiple arguments, the symbols are `_1`, `_2` and so on. The symbols are gensymmed
during the build. If any of the implicit arguments are not used on the first call,
a thunk without arguments is generated.

  - Example: `{: print _1 _2}` builds a function `(fn (_1 _2): print _1 _2)` 
    (no gensyms for clarity)
  - Example: `{: str 2}` becomes `(fn (): str 2)`

Consecutive calls in the function builder are piped. The return value from the first call
is passed on to the next call as the argument `_`.

  - Example: 
    ```
    {: type _                           (fn (_#1):
       str _                              (fn (_#2): +' _#2 _#2):
       +' _ _                               (fn (_#3): str _#3):
    }                                         type _#1
                                        )
    ```

Function builders within function builder calls refer to the outer implicit variables by prepending
`_` to the variable name

  - Example: `{: map {: +' _ __} [1 2 3 4]}` becomes `(fn (_#1): map (fn (_#2): +' _#2 _#1) [1 2 3 4])`

## Macros

Macros are a hack currently, as they run at runtime just before the output. I still recommend to use
macros with the intention that they are run at compile time, as I will move them to the compile time in
a later version. There is no backquote/quasiquote syntax for the lists, normal lists are used instead. This
keeps the symbol references pointing to the correct environments.

  - Example:
    ```
    defmac listify (depth contents):
      cond:
        : >=' 0 depth
          . contents
        : not: listp contents
          . contents
        : ==' 0: len contents
          . [list]
        else:
          . [list ...: map {[listify (-' depth 1) _]} contents]
    
    defmac matrix (contents)
      [listify 2 contents]
    
    matrix::
      (+' 1 2) 3 4
      5 6 7
      8 9 10
    
    --> produces the equivalent of [[(+' 1 2) 3 4] [5 6 7] [8 9 10]]
    ```
