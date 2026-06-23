from enum import Enum, auto
from typing import Union
from re import match
from itertools import takewhile, dropwhile
from functools import reduce
import datetime

from monto_parser import (
  Token
, Token_type
, Ast_string_list
, is_punctuation
, Symbol
, symbol
, Keyword
, keyword
, List_type
, isTimezoneAware
, currentTimezone
)




REST_SYMBOL = symbol("...")
DEFINE_FUNCTION_SYMBOL = symbol("def")
DEFINE_MACRO_SYMBOL = symbol("defmac")
FUNCTION_SYMBOL = symbol("fn")
PLACEHOLDER_SYMBOL_CHAR = "_"

EVAL_SYMBOL = symbol("eval")
SETQ_SYMBOL = symbol("setq")
LETQ_SYMBOL = symbol("letq")
COND_SYMBOL = symbol("cond")
IF_SYMBOL = symbol("if")
WHILE_SYMBOL = symbol("while")
LOAD_MODULE_SYMBOL = symbol("load-module")
QUOTE_SYMBOL = symbol("quote")

class Monto_type(Enum):
  float = auto()
  integer = auto()
  string = auto()
  symbol = auto()
  keyword = auto()
  datetime = auto()
  timedelta = auto()
  function = auto()
  runtimemacro = auto()
  list = auto()

  def as_symbol(self):
    return symbol(self.name)

class Monto_string_iterator:
  def __init__(self, value):
    self.n = 0
    self.value = value
  def __next__(self):
    if self.n < len(self.value):
      result = Monto_value.from_python(self.value[self.n])
      self.n += 1
      return result
    else:
      raise StopIteration

class Monto_value:
  def __init__(self, type, value) -> None:
    self.type = type
    self.value = value

  def __len__(self):
    return self.value.__len__()

  def __str__(self):
    if self.type == Monto_type.datetime:
      return self.value.isoformat(sep="T")
    return self.value.__str__()

  def __repr__(self):
    if self.type == Monto_type.string:
      val = (
        self.value.__str__()
          .replace('"', Token_type.escape_char.value + '"')
          .replace(Token_type.escape_char.value, Token_type.escape_char.value*2)
          .replace("\n", "`n")
          .replace("\t", "`t")
          .replace("\r", "`r")
          .replace("\b", "`b")
      )
      return f'"{val}"'
    if self.type == Monto_type.datetime:
      return self.value.isoformat(sep="T")
    return self.value.__repr__()

  def __eq__(self, other):
    return self.equal(other)
  def __neq__(self, other):
    return not self.equal(other)

  def __lt__(self, other):
    return self.value < other.value
  def __le__(self, other):
    return self.value <= other.value

  def __gt__(self, other):
    return self.value > other.value
  def __ge__(self, other):
    return self.value >= other.value
  
  def __iter__(self):
    if self.type == Monto_type.string:
      return Monto_string_iterator(self.value)
    raise TypeError("iterating", self.type, self.value)
  
  def equal(self, other):
    if not (
        isinstance(other, Monto_value) and
        (self.type == other.type)
      ):
      return False
    if self.type == Monto_type.datetime:
      return self.value.astimezone(datetime.timezone.utc) == other.value.astimezone(datetime.timezone.utc)
    return self.value == other.value
  
  @classmethod
  def from_token(cls, token: Token):
    if token.type == Token_type.float:
      return cls(Monto_type.float, token.value)
    elif token.type == Token_type.integer:
      return cls(Monto_type.integer, token.value)
    elif token.type == Token_type.symbol:
      return cls(Monto_type.symbol, token.value)
    elif token.type == Token_type.keyword:
      return cls(Monto_type.keyword, token.value)
    elif token.type == Token_type.string:
      return cls(Monto_type.string, token.value)
    elif token.type == Token_type.datetime:
      return cls(Monto_type.datetime, token.value)
  
  @classmethod
  def from_python(cls, value):
    if isinstance(value, bool):
      return value
    elif isinstance(value, int):
      return cls(Monto_type.integer, value)
    elif isinstance(value, float):
      return cls(Monto_type.float, value)
    elif isinstance(value, str):
      return cls(Monto_type.string, value)
    elif isinstance(value, Symbol):
      return cls(Monto_type.symbol, value)
    elif isinstance(value, Keyword):
      return cls(Monto_type.keyword, value)
    elif isinstance(value, datetime.timedelta):
      return cls(Monto_type.timedelta, value)
    elif isinstance(value, datetime.datetime):
      if not isTimezoneAware(value):
        value = value.replace(tzinfo=currentTimezone())
      return cls(Monto_type.datetime, value)
    elif value is None:
      return None
    else:
      raise MontoError("Not implemented")





class Clean_Ast(list):
  def __init__(self, *items, type = List_type.call) -> None:
    super().__init__(*items)
    self.type = type

  def __getitem__(self, key):
    if isinstance(key, slice):
      return Clean_Ast(super().__getitem__(key), type= self.type)
    return super().__getitem__(key)
  
  @classmethod
  def from_Ast(cls, ast_with_punctuation: Ast_string_list):
    if ast_with_punctuation.type == List_type.translated_call:
      clean_ast = cls(type= List_type.call)
    else:
      clean_ast = cls(type= ast_with_punctuation.type)
      if clean_ast.type == List_type.access:
        clean_ast.append(Monto_value.from_token(ast_with_punctuation.starter_token))
    for item in ast_with_punctuation.content:
      if is_punctuation(item):
        continue
      elif isinstance(item, Ast_string_list):
        clean_ast.append(Clean_Ast.from_Ast(item))
      elif isinstance(item, Token):
        clean_ast.append(Monto_value.from_token(item))
      elif isinstance(item, Monto_value):
        clean_ast.append(item)
    return clean_ast
  
  @classmethod
  def from_python_list(cls, lst, **kwargs):
    def switch(item):
      if isinstance(item, Clean_Ast):
        return item
      elif isinstance(item, list):
        return Clean_Ast.from_python_list(item)
      elif isinstance(item, Monto_value):
        return item
      else:
        return Monto_value.from_python(item)
    return Clean_Ast(map(switch, lst), **kwargs)

  
  def __str__(self):
    if self.type == List_type.top_level:
      return '\n'.join(map(lambda x:x.__str__(), self))
    elif self.type == List_type.call:
      if (len(self) == 2 and
          isinstance(self[0], Monto_value) and
          self[0].type == Monto_type.symbol and
          self[0].value == QUOTE_SYMBOL):
        return f"'{str(self[1])}"
      return f"({' '.join(map(lambda x:x.__str__(), self))})"
    elif self.type == List_type.access:
      return f"{str(self[0])+str(self[1])}"
    elif self.type == List_type.literal:
      return f"[{' '.join(map(lambda x:x.__str__(), self))}]"
    elif self.type == List_type.curly:
      return f"{{{' '.join(map(lambda x:x.__str__(), self))}}}"
  
  def __repr__(self):
    if self.type == List_type.top_level:
      return '\n'.join(map(repr, self))
    elif self.type == List_type.call:
      if (len(self) == 2 and
          self[0].type == Monto_type.symbol and
          self[0].value == QUOTE_SYMBOL):
        return f"'{repr(self[1])}"
      return f"({' '.join(map(repr, self))})"
    elif self.type == List_type.access:
      return f"{repr(self[0])+repr(self[1])}"
    elif self.type == List_type.literal:
      return f"[{' '.join(map(repr, self))}]"
    elif self.type == List_type.curly:
      return f"{{{' '.join(map(repr, self))}}}"
  
  def equal(self, other):
    if self == other:
      return True
    if not (
        isinstance(other, Clean_Ast) and
        (self.type == other.type) and
        len(self) == len(other)
      ):
      return False
    for a, b in zip(self, other):
      if not (equal(a, b)):
        return False
    return True


class Environment:
  def __init__(self, parent = None, protected = False) -> None:
    self.parent_env: Environment = parent
    self.table = {}
    self.protected = protected
    self.loaded_envs = []

  def protect(self):
    self.protected = True
    return self

  def get(self, symbol:Symbol):
    if (env := self.find_environment(symbol)) is None:
      return None
    else:
      return env.table.get(symbol)
  
  def find_environment(self, symbol: Symbol):
    if symbol in self.table:
      return self
    for loaded_env in reversed(self.loaded_envs): # last loaded must be checked first
      if symbol in loaded_env.table:
        return loaded_env
    if self.parent_env is None:
      return None
    return self.parent_env.find_environment(symbol)

  def set(self, symbol:Symbol, value):
    if (env := self.find_environment(symbol)) is None:
      if self.protected:
        raise KeyError("Trying to modify a protected environment")
      self.table[symbol] = value
      return value
    else:
      if env.protected:
        raise KeyError("Trying to modify a protected environment")
      env.table[symbol] = value
      return value

  def set_in_current(self, symbol:Symbol, value):
    if self.protected:
      raise KeyError("Trying to modify a protected environment")
    self.table[symbol] = value
    return value



def self_evaluatingp(expr):
  return (
    expr is None or
    isinstance(expr, bool) or # true or false
    (isinstance(expr, Monto_value) and expr.type != Monto_type.symbol)
  )

def quotedp(expr):
  return (
    applicationp(expr) and 
    symbolp(expr[0]) and
    expr[0].value == QUOTE_SYMBOL
  )

def symbolp(expr):
  return (
    isinstance(expr, Monto_value) and 
    expr.type == Monto_type.symbol
  )

def definitionp(expr):
  return (
    applicationp(expr) and
    symbolp(expr[0]) and
    expr[0].value == DEFINE_FUNCTION_SYMBOL
  )

def runtimemacro_definitionp(expr):
  return (
    applicationp(expr) and
    symbolp(expr[0]) and
    expr[0].value == DEFINE_MACRO_SYMBOL
  )

def assignmentp(expr):
  return (
    applicationp(expr) and
    symbolp(expr[0]) and
    expr[0].value == SETQ_SYMBOL
  )

def monto_type(expr):
  if isinstance(expr, Monto_value):
    return Monto_value.from_python(expr.type.as_symbol())
  elif isinstance(expr, Clean_Ast):
    return Monto_value.from_python(expr.type.as_symbol())
  else:
    return Monto_value.from_python(symbol(type(expr).__name__))

def eval_scoped_assignment(ast: Clean_Ast, env: Environment, local=True):
  exprs = ast[1:]
  i = 0
  while i < len(exprs):
    if access_literalp(exprs[i]):
      ret = set_ref(monto_eval(exprs[i][0], env=env),*[*monto_eval(exprs[i][1], env=env),monto_eval(exprs[i+1], env=env)])
    else:
      if local:
        ret = env.set_in_current(exprs[i].value, monto_eval(exprs[i+1], env))
      else:
        ret = env.set(exprs[i].value, monto_eval(exprs[i+1], env))
    i += 2
  return ret

def lambdap(expr):
  return (
    applicationp(expr) and
    symbolp(expr[0]) and
    expr[0].value == FUNCTION_SYMBOL
  )

def conditionalp(expr):
  return (
    applicationp(expr) and
    symbolp(expr[0]) and
    expr[0].value == COND_SYMBOL
  )

def is_real_false(value):
  return isinstance(value, bool) and (not value)

def eval_cond(ast: Clean_Ast, env: Environment):
  clauses = ast[1:]
  for clause in clauses:
    if not is_real_false((ret := monto_eval(clause[0], env))):
      if len(clause) > 1:
        return eval_sequence(clause[1:], env)
      else:
        return ret
    elif (symbolp(clause[0]) and
          clause[0].value == symbol("else")):
      return eval_sequence(clause[1:], env)
  return ret

def eval_if(ast: Clean_Ast, env: Environment):
  condition = ast[1]
  if not is_real_false(monto_eval(condition, env)):
    return monto_eval(ast[2], env)
  elif len(ast) > 3:
    return monto_eval(ast[3], env)
  else:
    return None

def applicationp(expr):
  return (
    isinstance(expr, Clean_Ast) and
    expr.type == List_type.call and
    len(expr) > 0
  )

def apply(func, args, unevaluated_func=None):
  if isinstance(func, Monto_value) and func.type in [Monto_type.function, Monto_type.runtimemacro]:
    if callable(func.value):
      return func.value(*args)
    else:
      return func.value.apply(args)
  raise TypeError(["Not a function",func,unevaluated_func])

def println(*values):
  print(*map(repr, values))
  if len(values) > 0:
    return values[-1]

def princln(*values):
  print(*map(str, values))
  if len(values) > 0:
    return values[-1]

def list_literalp(expr):
  return (
    isinstance(expr, Clean_Ast) and
    expr.type == List_type.literal
  )

def access_literalp(expr):
  return (
    isinstance(expr, Clean_Ast) and
    expr.type == List_type.access
  )

def curly_literalp(expr):
  return (
    isinstance(expr, Clean_Ast) and
    expr.type == List_type.curly
  )

def fn_builder_literalp(expr):
  return (
    isinstance(expr, Clean_Ast) and
    expr.type == List_type.curly and
    len(expr) >= 1 and
    applicationp(expr[0])
  )

def construct_dict(values, env):
  obj = {}
  i = 0
  while i < len(values):
    obj.setdefault(values[i].value, monto_eval(values[i+1], env))
    i += 2
  return obj

def monto_dict(*values):
  obj = {}
  i = 0
  while i < len(values):
    obj.setdefault(values[i].value, values[i+1])
    i += 2
  return obj

def set_ref(item, *keys_and_value):
  if len(keys_and_value) < 2:
    return None
  item = nref(item, *keys_and_value[:-2])
  key = keys_and_value[-2]
  value = keys_and_value[-1]
  item[key.value] = value
  return value

def special_formp(expr, special_forms = {
      COND_SYMBOL,
      FUNCTION_SYMBOL,
      DEFINE_MACRO_SYMBOL,
      IF_SYMBOL,
      WHILE_SYMBOL,
      SETQ_SYMBOL,
      LETQ_SYMBOL,
      LOAD_MODULE_SYMBOL,
      #symbol("progn"),
    }):
  return (
    applicationp(expr) and
    symbolp(expr[0]) and
    expr[0].value in special_forms
  )

def monto_define_function_macro(namesym, args, *exprs):
  return Clean_Ast.from_python_list([
    LETQ_SYMBOL, namesym, [FUNCTION_SYMBOL, args, *exprs]
  ])

def monto_foreach(func, *asts):
  # if the first is not a function, assume the function comes last
  if isinstance(func, Clean_Ast):
    asts = list(asts)
    asts.insert(0, func)
    func = asts.pop()
  ret = None
  for item in zip(*map(lambda x: [] if x is None else x, asts)):
    ret = apply(func, Clean_Ast.from_python_list(item))
  return ret

def foreach_macro(tempvar, list_producing_expr, *exprs):
  if (symbolp(tempvar)):
    return Clean_Ast.from_python_list([
      symbol("foreach-fn"), Clean_Ast.from_python_list([FUNCTION_SYMBOL, [tempvar], *exprs]),
      list_producing_expr
    ])
  return Clean_Ast.from_python_list([
      symbol("foreach-fn"), Clean_Ast.from_python_list([
        FUNCTION_SYMBOL, 
        list(map(lambda x: x[0], tempvar)), 
        list_producing_expr,
        *exprs
      ]),
      *list(map(lambda x: x[1], tempvar))
    ])

def monto_map(func, *asts):
  # if the first is not a function, assume the function comes last
  if isinstance(func, Clean_Ast):
    asts = list(asts)
    asts.insert(0, func)
    func = asts.pop()
  newlst = Clean_Ast()
  for item in zip(*map(lambda x: [] if x is None else x, asts)):
    newlst.append(apply(func, Clean_Ast.from_python_list(item)))
  return newlst

def monto_filter(func, *asts):
  # if the first is not a function, assume the function comes last
  if isinstance(func, Clean_Ast):
    asts = list(asts)
    asts.insert(0, func)
    func = asts.pop()
  newlst = Clean_Ast()
  for item in zip(*map(lambda x: [] if x is None else x, asts)):
    ast = Clean_Ast.from_python_list(item)
    if apply(func, ast):
      if len(ast) == 1:
        newlst.append(ast[0])
      else:
        newlst.append(ast)
  return newlst

def eval_while (conditionexpr, *exprs, env= {}):
  ret = None
  while monto_eval(conditionexpr, env):
    ret = eval_sequence(exprs, env)
  return ret

def eval_list(expr, env={}):
  lst = Clean_Ast()
  spread = []
  for item in expr:
    if isinstance(item, Monto_value) and item.value == REST_SYMBOL:
      spread.append(item)
      continue
    if spread:
      spread.pop()
      new_lst = monto_eval(item, env=env)
      while len(spread) > 0:
        spread.pop()
        new_lst = reduce(lambda ast, item: (ast.extend(item), ast)[1], new_lst, Clean_Ast())
      lst.extend(new_lst)
    else:
      lst.append(monto_eval(item, env=env))
  return lst

class EvalLater:
  def __init__(self, expr, env:Environment):
    self.expr = expr
    self.env = env

def eval_call_list(expr, func, env={}):
  if not(isinstance(func, Monto_value) and func.type in [Monto_type.function, Monto_type.runtimemacro]):
    return eval_list(expr, env=env)

  if callable(func.value):
    return eval_list(expr, env=env)

  lst = Clean_Ast()
  spread = []
  for item in expr:
    if isinstance(item, Monto_value) and item.value == REST_SYMBOL:
      spread.append(item)
      continue
    if spread:
      spread.pop()
      new_lst = monto_eval(item, env=env)
      while len(spread) > 0:
        spread.pop()
        new_lst = reduce(lambda ast, item: (ast.extend(item), ast)[1], new_lst, Clean_Ast())
      lst.extend(new_lst)
    else:
      lst.append(EvalLater(item, env=env))
  return lst


def collect_placeholder_symbols(expr: Union[Clean_Ast,Monto_value], level=1):
  if symbolp(expr):
    if match(f"^{PLACEHOLDER_SYMBOL_CHAR}{{{str(level)}}}\\d*$", expr.value.name):
      return [symbol(PLACEHOLDER_SYMBOL_CHAR + expr.value.name.lstrip(PLACEHOLDER_SYMBOL_CHAR))]
    return []
  elif isinstance(expr, Clean_Ast):
    if fn_builder_literalp(expr):
      symbols = []
      for item in expr:
        symbols.extend(collect_placeholder_symbols(item, level + 1))
      return symbols
    else:
      symbols = []
      for item in expr:
        symbols.extend(collect_placeholder_symbols(item, level))
      return symbols
  else:
    return []

def count_placeholder_uses(expr: Union[Clean_Ast,Monto_value], level=1):
  if symbolp(expr):
    if match(f"^{PLACEHOLDER_SYMBOL_CHAR}{{{str(level)}}}$", expr.value.name):
      return 1
    return 0
  elif isinstance(expr, Clean_Ast):
    if fn_builder_literalp(expr):
      count = 0
      for item in expr:
        count += count_placeholder_uses(item, level + 1)
      return count
    else:
      count = 0
      for item in expr:
        count += count_placeholder_uses(item, level)
      return count
  else:
    return 0

def replace_placeholder(expr, replacement, level=1):
  if symbolp(expr):
    if match(f"^{PLACEHOLDER_SYMBOL_CHAR}{{{str(level)}}}$", expr.value.name):
      return replacement
    return expr
  elif isinstance(expr, Clean_Ast):
    if fn_builder_literalp(expr):
      return Clean_Ast(map(lambda x: replace_placeholder(x,replacement, level+ 1), expr), type=expr.type)
    else:
      return Clean_Ast(map(lambda x: replace_placeholder(x,replacement, level), expr), type=expr.type)
  else:
    return expr

def replace_placeholders(expr, replacements, level=1):
  if symbolp(expr):
    if match(f"^{PLACEHOLDER_SYMBOL_CHAR}{{{str(level)}}}\\d*$", expr.value.name):
      return replacements[symbol(PLACEHOLDER_SYMBOL_CHAR + expr.value.name.lstrip(PLACEHOLDER_SYMBOL_CHAR))]
    return expr
  elif isinstance(expr, Clean_Ast):
    if fn_builder_literalp(expr):
      return Clean_Ast(map(lambda x: replace_placeholders(x,replacements, level+ 1), expr), type=expr.type)
    else:
      return Clean_Ast(map(lambda x: replace_placeholders(x,replacements, level), expr), type=expr.type)
  else:
    return expr

def expand_inner_fn_builders(expr, level=1):
  if isinstance(expr, Clean_Ast):
    if fn_builder_literalp(expr):
      return fn_builder(expr, level + 1)
    else:
      return Clean_Ast(map(lambda x: expand_inner_fn_builders(x, level), expr), type=expr.type)
  else:
    return expr



# Translation can't be done in the Ast_list -> Clean_Ast -phase,
# because some macros could want to build builders and so we need the
# list to stay curly until evaluation. The option could be added into Clean_Ast,
# but it's only to be used when optimising functions.
def fn_builder(exprs, level=1):
  last = None
  for expr in exprs:
    if last is None:
      placeholder_symbols = list(set(collect_placeholder_symbols(expr)))
      placeholder_symbols.sort(key=lambda x: int("0" + x.name.replace(PLACEHOLDER_SYMBOL_CHAR,"")))
      new_symbols = {sym: Monto_value(Monto_type.symbol, Symbol.generate(sym.name)) for sym in placeholder_symbols}
      placeholder_symbols = [new_symbols[sym] for sym in placeholder_symbols]
      last = replace_placeholders(expr, new_symbols, level)
      continue
    
    count = count_placeholder_uses(expr, level)
    
    # TODO: needs semantic analysis to be optimised like this,
    # otherwise calls like {(setq a _) (if a _ b)} will alter the execution order.
    # That however needs taking every special form into account.
    #if count == 1:
    #  last = replace_placeholder(expr, last, level)
    if count == 0:
      last = Clean_Ast.from_python_list([symbol("progn"), last, expr])
    else:
      placeholder_symbols2 = list(set(collect_placeholder_symbols(expr)))
      placeholder_symbols2.sort(key=lambda x: int("0" + x.name.replace(PLACEHOLDER_SYMBOL_CHAR,"")))
      new_symbols2 = {sym: Monto_value(Monto_type.symbol, Symbol.generate(sym.name)) for sym in placeholder_symbols2}
      placeholder_symbols2 = [new_symbols2[sym] for sym in placeholder_symbols2]
      last = Clean_Ast.from_python_list(
        [[FUNCTION_SYMBOL, Clean_Ast.from_python_list(placeholder_symbols2), replace_placeholders(expr, new_symbols2, level)],
          last]
      )
  return (Clean_Ast.from_python_list(
    [FUNCTION_SYMBOL, Clean_Ast.from_python_list(placeholder_symbols), 
      Clean_Ast(map(lambda x: expand_inner_fn_builders(x, level-1), last),type=last.type)]
  ))


def eval_load_module(modulename, env: Environment):
  load_module_func = env.get(LOAD_MODULE_SYMBOL)
  if load_module_func is None or not (
      isinstance(load_module_func, Monto_value)
      and load_module_func.type == Monto_type.function
  ):
    print(load_module_func)
    raise Exception(f"ERROR: Failed to load module, missing {LOAD_MODULE_SYMBOL}")
  load_module_func.value(modulename, env)

class MontoError(Exception):
  def __init__(self, initialException):
    self.initialException = initialException
    self.collectedMessages = []

  def collect(self, message):
    self.collectedMessages.append(message)
    return self
  
  def __repr__(self):
    return "\n".join(map(lambda x: x[:100] + "..." if len(x) >= 100 else x, reversed(self.collectedMessages))) + "\n" + str(self.initialException)
  def __str__(self):
    return "\n".join(map(lambda x: x[:100] + "..." if len(x) >= 100 else x, reversed(self.collectedMessages))) + "\n" + str(self.initialException)


def monto_eval(expr, env: Environment):
  try:
    if self_evaluatingp(expr): return expr
    elif quotedp(expr): return expr[1]
    elif symbolp(expr):
      if expr.value == EVAL_SYMBOL:
        raise SyntaxError(["deprecated eval", repr(expr)])
        # def dynamic_scoped_eval(expr):
        #   nonlocal env
        #   return monto_eval(expr, env)
        # return Monto_value(Monto_type.function, dynamic_scoped_eval)
      else:
        return env.get(expr.value)
    elif access_literalp(expr): 
      return nref(monto_eval(expr[0], env=env), *eval_list(expr[1], env=env))
    elif list_literalp(expr): 
      return eval_list(expr, env=env)
    elif curly_literalp(expr):
      if fn_builder_literalp(expr):
        # must be done here, see comment above fn_builder
        return monto_eval(fn_builder(expr), env)
      else:
        raise SyntaxError("Not implemented")
    elif special_formp(expr):
      if expr[0].value == DEFINE_MACRO_SYMBOL: 
        func: Monto_value = monto_eval(
            Clean_Ast.from_python_list([FUNCTION_SYMBOL, expr[2], *expr[3:]])
          , env=env
        )
        return monto_eval(
            Clean_Ast.from_python_list([
              LETQ_SYMBOL, expr[1], Monto_value(Monto_type.runtimemacro, func.value)
            ])
          , env=env
        )
      elif expr[0].value == SETQ_SYMBOL: return eval_scoped_assignment(expr, env, local= False)
      elif expr[0].value == LETQ_SYMBOL: return eval_scoped_assignment(expr, env, local= True)
      elif expr[0].value == FUNCTION_SYMBOL: 
        if not symbolp(expr[1]):
          return Monto_value(Monto_type.function, Monto_function(expr, env))
        else:
          # If expr is a named fn, create a lone environment for this fn.
          # The name's scope will be then only this function.
          return monto_eval(monto_define_function_macro(*expr[1:]), env= Environment(env))
      elif expr[0].value == COND_SYMBOL: return eval_cond(expr, env)
      elif expr[0].value == IF_SYMBOL: return eval_if(expr, env)
      elif expr[0].value == WHILE_SYMBOL: return eval_while(*expr[1:], env=env)
      elif expr[0].value == LOAD_MODULE_SYMBOL: return eval_load_module(expr[1], env=env)
    elif applicationp(expr):
      func = monto_eval(expr[0], env)
      if isinstance(func, Monto_value) and func.type == Monto_type.function:
        return apply(
          monto_eval(func, env), 
          eval_call_list(expr[1:],func, env),
          #Clean_Ast(map(lambda x: monto_eval(x, env), expr[1:])),
          unevaluated_func=expr[0]
        )
      elif isinstance(func, Monto_value) and func.type == Monto_type.runtimemacro:
        return monto_eval( apply(monto_eval(func, env), expr[1:], unevaluated_func=expr[0]), env)
      elif (isinstance(func, Clean_Ast) 
            or (isinstance(func, Monto_value) and func.type in [Monto_type.integer, Monto_type.float, Monto_type.string, Monto_type.symbol])):
        raise SyntaxError(["deprecated rolling call", repr(func), repr(expr)])
        # fst = func
        # lst = eval_list(expr[1:], env)
        # if len(lst) == 0:
        #   if (isinstance(func, Clean_Ast)):
        #     return Clean_Ast.from_python_list([fst])
        #   return fst
        # if not ((isinstance(lst[0], Monto_value)) and (lst[0].type in [Monto_type.function, Monto_type.runtimemacro])):
        #   # not a call, we only care about the list
        #   return Clean_Ast.from_python_list([fst, *lst])
        # if len(lst) == 1:
        #   return apply(lst[0],Clean_Ast.from_python_list([fst]))
        # for item in lst:
        #   if item.type in [Monto_type.function, Monto_type.runtimemacro]:
        #     func = item
        #   else:
        #     fst = apply(func,Clean_Ast.from_python_list([fst, item]))
        # return fst
      else:
        raise SyntaxError(["Unknown application expression", expr])
    else:
      raise SyntaxError(["Unknown expression", expr])
  except MontoError as ex:
    raise ex.collect(repr(expr))
  except Exception as ex:
    if (isinstance(ex, MontoError)):
      return None
    raise MontoError(ex).collect(repr(expr))

def eval_sequence(exprs, env):
  ret = None
  for expr in exprs:
    ret = monto_eval(expr, env)
  return ret
# a 1 2 ... [3 4 5] 6 7
# a( ... 'b)
class Monto_function:
  def __init__(self, ast: Clean_Ast, outer_env: Environment):
    self.has_arg_group = False
    self.outer_env = outer_env
    self.symbol = None
    self.params = Clean_Ast()
    self.default_env = {}
    for param in ast[1]:
      if quotedp(param):
        paramsym = param[1].value
        param[1] = paramsym
        self.params.append(param)
      else:
        paramsym = param.value
        self.params.append(paramsym)
      if paramsym == REST_SYMBOL:
        self.has_arg_group = True
        continue
      self.default_env[paramsym] = None
    self.body = ast[2:]
  
  def set_basic_arg(self, new_env, paramsym, value):
    if isinstance(value, EvalLater):
      if quotedp(paramsym):
        new_env.set(paramsym[1], value.expr)
      else:
        new_env.set(paramsym,monto_eval(value.expr,env=value.env))
    else:
      if quotedp(paramsym):
        new_env.set(paramsym[1], value)
      else:
        new_env.set(paramsym, value)


  def apply(self, args):
    new_env = Environment(self.outer_env)
    new_env.table |= self.default_env
    if not self.has_arg_group:
      for paramsym, value in zip(self.params, args):
        self.set_basic_arg(new_env, paramsym, value)
    else:
      params_before_rest = list(takewhile(lambda x: x != REST_SYMBOL, self.params))
      for paramsym, value in zip(params_before_rest, args):
        self.set_basic_arg(new_env, paramsym, value)
      from_rest = list(dropwhile(lambda x: x != REST_SYMBOL, self.params))[1:]
      lst = Clean_Ast(args[len(params_before_rest):])
      rest_of_args = []
      if len(from_rest) > 1:
        for paramsym in reversed(from_rest[1:]):
          rest_of_args.append(lst.pop())
      if quotedp(from_rest[0]):
        newlst = Clean_Ast()
        for item in lst:
          if isinstance(item, EvalLater):
            newlst.append(item.expr)
          else:
            newlst.append(item)
        new_env.set(from_rest[0][1], newlst)
      else:
        newlst = Clean_Ast()
        for item in lst:
          if isinstance(item, EvalLater):
            newlst.append(monto_eval(item.expr, env=item.env))
          else:
            newlst.append(item)
        new_env.set(from_rest[0], newlst)
      for paramsym, value in zip(from_rest[1:],reversed(rest_of_args)):
        self.set_basic_arg(new_env, paramsym, value)
    return eval_sequence(self.body, new_env)

def equal(a, b):
  if isinstance(a, Clean_Ast) or isinstance(a, Monto_value):
    return a.equal(b)
  elif a is None:
    return a is b
  return a == b


def monto_not(item):
  if is_real_false(item):
    return True
  else:
    return False

def scope(*exprs):
  return Clean_Ast.from_python_list([[FUNCTION_SYMBOL,[],*exprs]])

def monto_and(*exprs):
  if (len(exprs) == 0):
    return True
  if (len(exprs) == 1):
    return exprs[0]
  last = exprs[-1]
  before = exprs[:-1]
  return Clean_Ast.from_python_list([COND_SYMBOL,*[[[symbol("not"), x], False] for x in before], [symbol("else"), last]])

def monto_or(*exprs):
  if (len(exprs) == 0):
    return False
  if (len(exprs) == 1):
    return exprs[0]
  last = exprs[-1]
  before = exprs[:-1]
  return Clean_Ast.from_python_list([COND_SYMBOL,*[[x] for x in before], [symbol("else"), last]])

def letfn(*exprs):
  assignments = exprs[0]
  symbols = [x[0] for x in assignments]
  value_exprs = [x[1] for x in assignments]
  return Clean_Ast.from_python_list([[FUNCTION_SYMBOL,symbols,*exprs[1:]], *value_exprs])

def progn(*exprs):
  return Clean_Ast.from_python_list([COND_SYMBOL,[symbol("else"), *exprs]])


def monto_str(item):
  return Monto_value.from_python(str(item))
def monto_repr(item):
  return Monto_value.from_python(repr(item))

def monto_id(*items):
  return items[-1]

def monto_len(lst):
  if isinstance(lst, Monto_value):
    return Monto_value.from_python(len(lst.value))
  return Monto_value.from_python(len(lst))
  
def is_list(lst):
  return isinstance(lst, Clean_Ast)

def nth (key, keyable):
  if keyable is None:
    return None
  if isinstance(keyable, Clean_Ast):
    if len(keyable) <= key.value:
      return None
    return keyable[key.value]
  #if isinstance(keyable, dict):
  #  return keyable.get(key.value)
  if isinstance(keyable, Monto_value):
    return Monto_value.from_python(keyable.value[key.value])
  return keyable[key.value]


def nref (keyable, *keys):
  for key in keys:
    keyable = nth(key, keyable)
  return keyable



def add(*values):
  if len(values) == 0:
    return Monto_value.from_python(0)
  if len(values) == 1:
    return values[0]
  if values[0].type == Monto_type.function:
    start_i = 1
    accessor = values[0]
  else:
    start_i = 0
    accessor = Monto_value(Monto_type.function, lambda x: x)
  sum = apply(accessor,[values[start_i]]).value
  for value in values[start_i+1:]:
    sum = sum + apply(accessor, [value]).value
  return Monto_value.from_python(sum)


def minus(*values):
  if len(values) == 0:
    return Monto_value.from_python(0)
  if len(values) == 1:
    return Monto_value.from_python(-values[0].value)
  if values[0].type == Monto_type.function:
    start_i = 1
    accessor = values[0]
  else:
    start_i = 0
    accessor = Monto_value(Monto_type.function, lambda x: x)
  sum = apply(accessor,[values[start_i]]).value
  for value in values[start_i+1:]:
    sum = sum - apply(accessor, [value]).value
  return Monto_value.from_python(sum)

def greater_than(*values):
  if len(values) < 2:
    raise SyntaxError([">: Not enough arguments"])
  val = values[0]
  for value in values[1:]:
    if val > value:
      val = value
    else:
      return False
  return True

def greater_than_or_equal(*values):
  if len(values) < 2:
    raise SyntaxError([">=: Not enough arguments"])
  val = values[0]
  for value in values[1:]:
    if val >= value:
      val = value
    else:
      return False
  return True

def less_than_or_equal(*values):
  if len(values) < 2:
    raise SyntaxError(["<=: Not enough arguments"])
  val = values[0]
  for value in values[1:]:
    if val <= value:
      val = value
    else:
      return False
  return True

def less_than(*values):
  if len(values) < 2:
    raise SyntaxError(["<: Not enough arguments"])
  val = values[0]
  for value in values[1:]:
    if val < value:
      val = value
    else:
      return False
  return True

def multiply(*values):
  if len(values) == 0:
    return 1
  elif len(values) == 1:
    return values[0]
  if values[0].type == Monto_type.function:
    start_i = 1
    accessor = values[0]
  else:
    start_i = 0
    accessor = Monto_value(Monto_type.function, lambda x: x)
  product = apply(accessor, [values[start_i]]).value
  for value in values[start_i+1:]:
    product = product * apply(accessor, [value]).value
  return Monto_value.from_python(product)

def divide(*values):
  if len(values) == 0:
    return 1
  elif len(values) == 1:
    return values[0]
  if values[0].type == Monto_type.function:
    start_i = 1
    accessor = values[0]
  else:
    start_i = 0
    accessor = Monto_value(Monto_type.function, lambda x: x)
  product = apply(accessor, [values[start_i]]).value
  if any(map(lambda x: x.type == Monto_type.float, values)):
    div = lambda x, y: x / y
  else:
    div = lambda x, y: x // y
  for value in values[start_i+1:]:
    product = div(product, apply(accessor, [value]).value)
  return Monto_value.from_python(product)

def modulo(*values):
  if len(values) == 0:
    return 0
  elif len(values) == 1:
    return values[0]
  if values[0].type == Monto_type.function:
    start_i = 1
    accessor = values[0]
  else:
    start_i = 0
    accessor = Monto_value(Monto_type.function, lambda x: x)
  product = apply(accessor, [values[start_i]]).value
  for value in values[start_i+1:]:
    product = (product % apply(accessor, [value]).value)
  return Monto_value.from_python(product)

def expn(*values):
  if len(values) == 2:
    base = values[0]
    exponent = values[1]
  elif len(values) == 3:
    base = apply(values[0], [values[1]])
    exponent = apply(values[0], [values[2]])
  if base.type == Monto_type.integer and exponent.type == Monto_type.integer:
    return Monto_value.from_python(int(pow(base.value, exponent.value)))
  return Monto_value.from_python(pow(base.value, exponent.value))

def monto_lower(value: Monto_value):
  if not(isinstance(value, Monto_value)):
    return value
  if not(value.type == Monto_type.string):
    return value
  return Monto_value.from_python(value.value.lower())

def monto_upper(value: Monto_value):
  if not(isinstance(value, Monto_value)):
    return value
  if not(value.type == Monto_type.string):
    return value
  return Monto_value.from_python(value.value.upper())

def monto_toFixed(fixed:Monto_value, value: Monto_value):
  if not(isinstance(value, Monto_value)):
    return value
  if not(value.type == Monto_type.float):
    return value
  if not(isinstance(fixed, Monto_value) and fixed.type == Monto_type.integer):
    return monto_str(value)
  return Monto_value.from_python(f"{value.value:.{fixed.value}f}")

def rangeAllowingFloat (start, stop, step):
  while start < stop:
    yield start
    start += step

def monto_iota(start_or_stop, stop = None, step = Monto_value.from_python(1)):
  if stop is None:
    return monto_iota(Monto_value.from_python(0), start_or_stop)
  return Clean_Ast.from_python_list(list(rangeAllowingFloat(start_or_stop.value, stop.value,step.value)))

def monto_gensym(namebase: Monto_value):
  if not(isinstance(namebase, Monto_value) or namebase.type not in [Monto_type.string, Monto_type.symbol, Monto_type.integer, Monto_type.float]):
    return Monto_value(Monto_type.symbol, Symbol.generate("DEFAULT"))
  return Monto_value(Monto_type.symbol, Symbol.generate(str(namebase)))

def monto_parse_int(value: Monto_value):
  if not(isinstance(value, Monto_value)):
    raise TypeError("not a string in parse int")
  if value.type == Monto_type.integer:
    return value
  if not(value.type == Monto_type.string):
    raise TypeError("not a string in parse int")
  return Monto_value.from_python(int(value.value))

def monto_parse_float(value: Monto_value):
  if not(isinstance(value, Monto_value)):
    raise TypeError("not a string in parse float")
  if value.type == Monto_type.float:
    return value
  if not(value.type == Monto_type.string):
    raise TypeError("not a string in parse int")
  return Monto_value.from_python(float(value.value))

def fail(sym):
  def failureOnCall(*x, **xx):
    raise Exception("deprecated", sym)
  return failureOnCall

def load_internal_symbols(env):
  env.set(symbol("internal--REST_SYMBOL"), Monto_value(Monto_type.symbol, REST_SYMBOL))
  env.set(symbol("internal--DEFINE_FUNCTION_SYMBOL"), Monto_value(Monto_type.symbol, DEFINE_FUNCTION_SYMBOL))
  env.set(symbol("internal--FUNCTION_SYMBOL"), Monto_value(Monto_type.symbol, FUNCTION_SYMBOL))
  env.set(symbol("internal--DEFINE_MACRO_SYMBOL"), Monto_value(Monto_type.symbol, DEFINE_MACRO_SYMBOL))

def load(env: Environment):
  env.set(symbol("load-internal-symbols"), 
    Monto_value(Monto_type.function, lambda: load_internal_symbols(env))
  )
  env.set(DEFINE_FUNCTION_SYMBOL, Monto_value(Monto_type.runtimemacro, monto_define_function_macro))
  env.set(DEFINE_MACRO_SYMBOL, Monto_value(Monto_type.symbol, DEFINE_MACRO_SYMBOL))
  env.set(QUOTE_SYMBOL, Monto_value(Monto_type.symbol, QUOTE_SYMBOL))
  env.set(COND_SYMBOL, Monto_value(Monto_type.symbol, COND_SYMBOL))
  env.set(FUNCTION_SYMBOL, Monto_value(Monto_type.symbol, FUNCTION_SYMBOL))
  env.set(IF_SYMBOL, Monto_value(Monto_type.symbol, IF_SYMBOL))
  env.set(WHILE_SYMBOL, Monto_value(Monto_type.symbol, WHILE_SYMBOL))
  env.set(SETQ_SYMBOL, Monto_value(Monto_type.symbol, SETQ_SYMBOL))
  env.set(LETQ_SYMBOL, Monto_value(Monto_type.symbol, LETQ_SYMBOL))
  env.set(LOAD_MODULE_SYMBOL, Monto_value(Monto_type.symbol, LOAD_MODULE_SYMBOL))
  env.set(REST_SYMBOL, Monto_value(Monto_type.symbol, REST_SYMBOL))
  env.set(symbol("none"), None)
  env.set(symbol("None"), None)
  env.set(symbol("true"), True)
  env.set(symbol("True"), True)
  env.set(symbol("false"), False)
  env.set(symbol("False"), False)
  env.set(symbol("not"), Monto_value(Monto_type.function, monto_not))
  env.set(symbol("and"), Monto_value(Monto_type.runtimemacro, monto_and))
  env.set(symbol("or"), Monto_value(Monto_type.runtimemacro, monto_or))
  #env.set(symbol("dict"), Monto_value(Monto_type.function, monto_dict))
  env.set(symbol("setref"), Monto_value(Monto_type.function, set_ref))
  env.set(symbol("exit"), Monto_value(Monto_type.function, exit))

  env.set(symbol("+"), Monto_value(Monto_type.function, fail(symbol("+"))))
  env.set(symbol("-"), Monto_value(Monto_type.function, fail(symbol("-"))))
  env.set(symbol("*"), Monto_value(Monto_type.function, fail(symbol("*"))))
  env.set(symbol("/"), Monto_value(Monto_type.function, fail(symbol("/"))))
  env.set(symbol("%"), Monto_value(Monto_type.function, fail(symbol("%"))))
  env.set(symbol("^"), Monto_value(Monto_type.function, fail(symbol("^"))))

  env.set(symbol("+'"), Monto_value(Monto_type.function, add))
  env.set(symbol("-'"), Monto_value(Monto_type.function, minus))
  env.set(symbol("*'"), Monto_value(Monto_type.function, multiply))
  env.set(symbol("/'"), Monto_value(Monto_type.function, divide))
  env.set(symbol("%'"), Monto_value(Monto_type.function, modulo))
  env.set(symbol("^'"), Monto_value(Monto_type.function, expn))

  env.set(symbol("mod"), Monto_value(Monto_type.function, modulo))
  env.set(symbol("expn"), Monto_value(Monto_type.function, expn))
  env.set(symbol("id"), Monto_value(Monto_type.function, monto_id))
  env.set(symbol("."), Monto_value(Monto_type.function, monto_id))
  env.set(symbol("equal"), Monto_value(Monto_type.function, equal))

  env.set(symbol("="), Monto_value(Monto_type.function, fail(symbol("="))))
  env.set(symbol("=="), Monto_value(Monto_type.function, fail(symbol("=="))))
  env.set(symbol("<"), Monto_value(Monto_type.function, fail(symbol("<"))))
  env.set(symbol("<="), Monto_value(Monto_type.function, fail(symbol("<="))))
  env.set(symbol(">"), Monto_value(Monto_type.function, fail(symbol(">"))))
  env.set(symbol(">="), Monto_value(Monto_type.function, fail(symbol(">="))))

  env.set(symbol("=='"), Monto_value(Monto_type.function, equal))
  env.set(symbol("<'"), Monto_value(Monto_type.function, less_than))
  env.set(symbol("<='"), Monto_value(Monto_type.function, less_than_or_equal))
  env.set(symbol(">'"), Monto_value(Monto_type.function, greater_than))
  env.set(symbol(">='"), Monto_value(Monto_type.function, greater_than_or_equal))

  env.set(symbol("str"), Monto_value(Monto_type.function, monto_str))
  env.set(symbol("repr"), Monto_value(Monto_type.function, monto_repr))
  env.set(symbol("lower"), Monto_value(Monto_type.function, monto_lower))
  env.set(symbol("upper"), Monto_value(Monto_type.function, monto_upper))
  env.set(symbol("fixed"), Monto_value(Monto_type.function, monto_toFixed))
  env.set(symbol("nth"), Monto_value(Monto_type.function, nth))
  env.set(symbol("nref"), Monto_value(Monto_type.function, nref))
  env.set(symbol("len"), Monto_value(Monto_type.function, monto_len))
  env.set(symbol("print"), Monto_value(Monto_type.function, println))
  env.set(symbol("princ"), Monto_value(Monto_type.function, princln))
  env.set(symbol("type"), Monto_value(Monto_type.function, monto_type))
  env.set(symbol("apply"), Monto_value(Monto_type.function, apply))
  env.set(symbol("iota"), Monto_value(Monto_type.function, monto_iota))
  env.set(symbol("listp"), Monto_value(Monto_type.function, is_list))
  env.set(symbol("scope"), Monto_value(Monto_type.runtimemacro, scope))
  env.set(symbol("let"), Monto_value(Monto_type.runtimemacro, letfn))
  env.set(symbol("progn"), Monto_value(Monto_type.runtimemacro, progn))
  env.set(symbol("foreach-fn"), Monto_value(Monto_type.function, monto_foreach))
  env.set(symbol("map"), Monto_value(Monto_type.function, monto_map))
  env.set(symbol("filter"), Monto_value(Monto_type.function, monto_filter))
  env.set(symbol("foreach"), Monto_value(Monto_type.runtimemacro, foreach_macro))
  env.set(symbol("gensym"), Monto_value(Monto_type.function, monto_gensym))
  env.set(symbol("parse-float"), Monto_value(Monto_type.function, monto_parse_float))
  env.set(symbol("parse-int"), Monto_value(Monto_type.function, monto_parse_int))