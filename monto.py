from typing import Union
import math
from datetime import datetime, timezone, timedelta
from monto_parser import Token_type, Monto_parser, Monto_lexer, Ast_string_list, List_type, currentTimezone
from monto_core import (
  Environment
, symbol
, keyword
, Monto_value
, Monto_type
, Clean_Ast
, apply
, equal
, DEFINE_FUNCTION_SYMBOL
, DEFINE_MACRO_SYMBOL
, FUNCTION_SYMBOL
, REST_SYMBOL
, LOAD_MODULE_SYMBOL
, eval_sequence
, monto_eval
)
import monto_core
import monto_math
import re
import os



def fst (lst):
  return lst[0]

def snd (lst):
  return lst[1]

def rest (lst, from_n = Monto_value.from_python(1)):
  n = from_n.value
  if len(lst) < n:
    newlst = Clean_Ast([], type=lst.type)
    return newlst
  return lst[n:]

def cons_copy (item, lst):
  if isinstance(lst, Clean_Ast):
    newlst = Clean_Ast([item, *lst], type=lst.type)
  elif lst is None:
    newlst = Clean_Ast.from_python_list([item])
  else:
    newlst = Clean_Ast.from_python_list([item, lst])
  return newlst

def push_copy (lst, *items):
  if isinstance(lst, Clean_Ast):
    newlst = Clean_Ast([*lst, *items], type=lst.type)
  elif lst is None:
    newlst = Clean_Ast.from_python_list(items)
  else:
    newlst = Clean_Ast.from_python_list([lst, *items])
  return newlst

def push (lst, *items):
  if isinstance(lst, Clean_Ast):
    lst.extend(items)
    newlst = lst
  elif lst is None:
    newlst = Clean_Ast.from_python_list(items)
  else:
    newlst = Clean_Ast.from_python_list([lst, *items])
  return newlst

def monto_extend(lst: Clean_Ast, *rest):
  for lst2 in rest:
    lst.extend(lst2)
  return lst

def pop (lst):
  return lst.pop()

def remove_nths_copy (lst, *ns):
  ns = sorted(map(lambda x: x.value, ns), reverse=True)
  new_lst = Clean_Ast(lst, type=lst.type)
  for i in ns:
    new_lst.pop(i)
  return new_lst

def monto_slice(lst, start, stop = None, step = Monto_value.from_python(1)):
  if lst is None:
    return lst
  if stop is None:
    stop = Monto_value.from_python(len(lst))
  if isinstance(lst, Monto_value) and lst.type == Monto_type.string:
    return Monto_value.from_python(lst.value[start.value:stop.value:step.value])
  return lst[start.value:stop.value:step.value]

def make_list(*values):
  return Clean_Ast(values)

def reverse(lst):
  return Clean_Ast(reversed(lst))

def join(joiner, ast):
  if ast is None or (len(ast) == 0):
    return ""
  if isinstance(ast[0], Monto_value):
    if ast[0].type == Monto_type.string:
      return Monto_value.from_python(str(joiner).join(map(str, ast)))
    elif ast[0].type == Monto_type.symbol:
      sym = symbol(str(joiner).join(map(str, ast)))
      return Monto_value.from_python(sym)
  #default
  return Monto_value.from_python(str(joiner).join(map(str, ast)))

def split(separator, string, maxsplit = None):
  if string is None:
    return []
  py_maxsplit = -1
  if maxsplit is not None:
    if maxsplit.type != Monto_type.integer:
      raise TypeError("split: max split has to be an integer", separator, string, maxsplit)
    py_maxsplit = maxsplit.value
  if string.type == Monto_type.string:
    return Clean_Ast.from_python_list(str(string).split(str(separator), py_maxsplit))
  elif string.type == Monto_type.symbol:
    syms = list(map(symbol, str(string).split(str(separator), py_maxsplit)))
    return Clean_Ast.from_python_list(syms)
  else:
    raise TypeError("not splittable", separator, string, maxsplit)

def replace(old: Monto_value, new: Monto_value, string: Union[Monto_value, None]):
  if string is None:
    return None
  return Monto_value.from_python(string.value.replace(old.value, new.value))

def regex_replace(old: Monto_value, new: Monto_value, string: Union[Monto_value, None]):
  if string is None:
    return None
  return Monto_value.from_python(re.sub(old.value, new.value, string.value))

def regex_match(pattern: Monto_value, string: Union[Monto_value, None]):
  if string is None:
    return None
  matched = re.match(pattern.value, string.value)
  if matched is None:
    return False
  matches = list(matched.groups())
  return Clean_Ast.from_python_list(matches)

def monto_startswith(begin, string):
  if begin is None or (len(begin) == 0):
    return ""
  if not isinstance(begin, Monto_value) or begin.type != Monto_type.string:
    raise Exception(f"startswith: Not a string {repr(begin)}")
  if not isinstance(string, Monto_value) or string.type != Monto_type.string:
    raise Exception(f"startswith: Not a string {repr(string)}")
  return string.value.startswith(begin.value)


def monto_sort(ast, options = None):
  newlst = Clean_Ast(ast, type=ast.type)
  if options is None:
    newlst.sort()
  else:
    python_options = {}
    if symbol("key") in options:
      python_options["key"] = lambda x: apply(options[symbol("key")], [x])
    if symbol("reverse") in options:
      python_options["reverse"] = options[symbol("reverse")]
    newlst.sort(**python_options)  
  return newlst

def monto_every(func, *asts):
  for item in zip(*map(lambda x: [] if x is None else x, asts)):
    if apply(func, Clean_Ast(item)) is False:
      return False
  return True

def monto_any(func, *asts):
  for item in zip(*map(lambda x: [] if x is None else x, asts)):
    if apply(func, Clean_Ast(item)) is not False:
      return True
  return False

def monto_in(item, ast):
  if (isinstance(item, Monto_value) and item.type == Monto_type.string 
    and isinstance(ast, Monto_value) and item.type == Monto_type.string
  ):
    return item.value in ast.value
  for listitem in ast:
    if equal(item, listitem):
      return True
  return False

def monto_find(item, ast):
  for i, listitem in enumerate(ast):
    if equal(item, listitem):
      return Monto_value.from_python(i)
  return False

def monto_padLeft(width, padChar, strToPad):
  filler = str(padChar)
  if len(filler) < 1:
    filler = " "
  return Monto_value.from_python(str(strToPad).rjust(width.value, filler[0]))

def monto_padRight(width, padChar, strToPad):
  filler = str(padChar)
  if len(filler) < 1:
    filler = " "
  return Monto_value.from_python(str(strToPad).ljust(width.value, filler[0]))

def monto_trim(string, chars = None):
  return Monto_value.from_python(
    str(string).strip(str(chars) if chars is not None else None)
  )
def monto_trimLeft(string, chars = None):
  return Monto_value.from_python(
    str(string).lstrip(str(chars) if chars is not None else None)
  )
def monto_trimRight(string, chars = None):
  return Monto_value.from_python(
    str(string).rstrip(str(chars) if chars is not None else None)
  )


def monto_groups(num, ast):
  newlst = Clean_Ast()
  innerlst = Clean_Ast()
  for item in ast:
    if len(innerlst) >= num.value:
      newlst.append(innerlst)
      innerlst = Clean_Ast()
    innerlst.append(item)
  if len(innerlst) > 0:
    newlst.append(innerlst)
  return newlst

def date_to_monto(date: datetime):
  return {
    "year": Monto_value.from_python(date.year),
    "month": Monto_value.from_python(date.month),
    "day": Monto_value.from_python(date.day),
    "weekday": Monto_value.from_python(date.weekday()),
    "hour": Monto_value.from_python(date.hour),
    "minute": Monto_value.from_python(date.minute),
    "second": Monto_value.from_python(date.second),
    "microsecond": Monto_value.from_python(date.microsecond),
    "timestamp": Monto_value.from_python(date.timestamp()),
    "utc-offset": Monto_value.from_python(date.utcoffset())
  }

def seconds_to_monto(seconds):
  microseconds = seconds * 1000000
  minutes = seconds / 60
  hours = seconds / 3600
  days = seconds / 86400
  weeks = seconds / 604800
  years = seconds / 31536000 # 365 days, ignoring leap years
  months = years * 12
  return {
    "years": years,
    "months": months,
    "weeks": weeks,
    "days": days,
    "hours": hours,
    "minutes": minutes,
    "seconds": seconds,
    "microseconds": microseconds,
  }

def timedelta_to_ordered_times(dt: timedelta, *keys):
  seconds = dt.total_seconds()
  result = {}
  timeDurations = seconds_to_monto(seconds)
  sub_order = [
    "years",
    "months",
    "weeks",
    "days",
    "hours",
    "minutes",
    "seconds",
    "microseconds",
  ]
  keysSet = {k for k in keys}
  for k in sub_order:
    if k not in keysSet:
      continue
    used_amount = math.floor(timeDurations[k])
    result[k] = used_amount
    used_seconds = 0
    if k == "years":
      used_seconds = used_amount * 31536000
    elif k == "months":
      used_seconds = used_amount * (31536000 / 12)
    elif k == "weeks":
      used_seconds = used_amount * 604800
    elif k == "days":
      used_seconds = used_amount * 86400
    elif k == "hours":
      used_seconds = used_amount * 3600
    elif k == "minutes":
      used_seconds = used_amount * 60
    elif k == "seconds":
      used_seconds = used_amount
    elif k == "microseconds":
      used_seconds = used_amount / 1000000

    seconds = seconds - used_seconds
    timeDurations = seconds_to_monto(seconds)
  return result
  

def monto_datetime_now(*keys):
  now = datetime.now(tz=currentTimezone())
  item = date_to_monto(now)
  if (len(keys) > 0):
    return Clean_Ast.from_python_list(list(map(lambda x: item[x.value], keys)))
  return now

def monto_get_datetime(dt, *keys):
  if not (isinstance(dt, Monto_value) and dt.type == Monto_type.datetime):
    raise Exception(f"get-datetime: Not a datetime {repr(dt)}")
  item = date_to_monto(dt.value)
  if (len(keys) > 0):
    return Clean_Ast.from_python_list(list(map(lambda x: item[x.value], keys)))
  return dt

def monto_datetime_from_timestamp(tstamp, *keys):
  keys = list(keys)
  if tstamp.type == Monto_type.string:
    tmp = tstamp
    tstamp = keys.pop()
    keys.insert(0, tmp)
  datet = datetime.fromtimestamp(tstamp.value).astimezone()
  if (len(keys) > 0):
    item = date_to_monto(datet)
    return Clean_Ast.from_python_list(list(map(lambda x: item[x.value], keys)))
  return datet

def monto_get_timedelta(dt, *keys):
  if not (isinstance(dt, Monto_value) and dt.type == Monto_type.timedelta):
    raise Exception(f"get-timedelta: Not a timedelta {repr(dt)}")
  dt = dt.value
  keys = [k.value for k in keys]
  times = timedelta_to_ordered_times(dt, *keys)
  result = []
  for k in keys:
    result.append(times[k])
  return Clean_Ast.from_python_list(result)

def monto_format(fmtstring, *content):
  fmtstring = Monto_value.from_python(fmtstring.value.format(*list(map(lambda x: x.value, content))))
  return fmtstring

def monto_run_string(environment, raw_code, top_level_block = True):
  parser = Monto_parser(Monto_lexer(raw_code))
  dirty_ast = parser.parse_top_level(top_level_block)
  clean_ast = Clean_Ast.from_Ast(dirty_ast)

  return eval_sequence(clean_ast, environment)


STD_ENV = Environment()
monto_core.load(STD_ENV)
monto_math.load(STD_ENV)
STD_ENV.set(symbol("cons"), Monto_value(Monto_type.function, cons_copy))
STD_ENV.set(symbol("push-copy"), Monto_value(Monto_type.function, push_copy))
STD_ENV.set(symbol("push"), Monto_value(Monto_type.function, push))
STD_ENV.set(symbol("pop"), Monto_value(Monto_type.function, pop))
STD_ENV.set(symbol("extend"), Monto_value(Monto_type.function, monto_extend))
STD_ENV.set(symbol("slice"), Monto_value(Monto_type.function, monto_slice))
STD_ENV.set(symbol("list"), Monto_value(Monto_type.function, make_list))
STD_ENV.set(symbol("reverse"), Monto_value(Monto_type.function, reverse))
STD_ENV.set(symbol("remove-nths-copy"), Monto_value(Monto_type.function, remove_nths_copy))

STD_ENV.set(symbol("find"), Monto_value(Monto_type.function, monto_find))
STD_ENV.set(symbol("in"), Monto_value(Monto_type.function, monto_in))
STD_ENV.set(symbol("join"), Monto_value(Monto_type.function, join))
STD_ENV.set(symbol("split"), Monto_value(Monto_type.function, split))
STD_ENV.set(symbol("sort"), Monto_value(Monto_type.function, monto_sort))
STD_ENV.set(symbol("fst"), Monto_value(Monto_type.function, fst))
STD_ENV.set(symbol("snd"), Monto_value(Monto_type.function, snd))
STD_ENV.set(symbol("rest"), Monto_value(Monto_type.function, rest))

STD_ENV.set(symbol("every"), Monto_value(Monto_type.function, monto_every))
STD_ENV.set(symbol("any"), Monto_value(Monto_type.function, monto_any))
STD_ENV.set(symbol("groups"), Monto_value(Monto_type.function, monto_groups))
STD_ENV.set(symbol("now"), Monto_value(Monto_type.function, monto_datetime_now))
STD_ENV.set(symbol("time-from-timestamp"), Monto_value(Monto_type.function, monto_datetime_from_timestamp))
STD_ENV.set(symbol("get-datetime"), Monto_value(Monto_type.function, monto_get_datetime))
STD_ENV.set(symbol("get-timedelta"), Monto_value(Monto_type.function, monto_get_timedelta))

STD_ENV.set(symbol("replace"), Monto_value(Monto_type.function, replace))
STD_ENV.set(symbol("regex-replace"), Monto_value(Monto_type.function, regex_replace))
STD_ENV.set(symbol("regex-match"), Monto_value(Monto_type.function, regex_match))
STD_ENV.set(symbol("pad-left"), Monto_value(Monto_type.function, monto_padLeft))
STD_ENV.set(symbol("pad-right"), Monto_value(Monto_type.function, monto_padRight))
STD_ENV.set(symbol("trim"), Monto_value(Monto_type.function, monto_trim))
STD_ENV.set(symbol("trim-left"), Monto_value(Monto_type.function, monto_trimLeft))
STD_ENV.set(symbol("trim-right"), Monto_value(Monto_type.function, monto_trimRight))
STD_ENV.set(symbol("format"), Monto_value(Monto_type.function, monto_format))
STD_ENV.set(symbol("starts-with"), Monto_value(Monto_type.function, monto_startswith)) 

STD_ENV.set(symbol("env"), STD_ENV.table)
monto_run_string(STD_ENV, f"""
  defmac switch (item {REST_SYMBOL!r} body)
    [progn
      [(fn (thing): setq item thing) item]
      [cond
        {REST_SYMBOL!r} 
          (map {{( (fn (value {REST_SYMBOL!r} inner-body)
                      (if (equal value 'else)
                        ['else {REST_SYMBOL!r} inner-body]
                        [[equal [(fn () item)] value] {REST_SYMBOL!r} inner-body])
                    ) {REST_SYMBOL!r} _)}} body)
      ]
    ]""")
monto_run_string(STD_ENV, f"""
  defmac case (item {REST_SYMBOL!r} body)
    [progn
      [(fn (thing): setq item thing) item]
      [cond
        {REST_SYMBOL!r} 
          (map {{( (fn (value {REST_SYMBOL!r} inner-body)
                      (if (equal value 'else)
                        ['else {REST_SYMBOL!r} inner-body]
                        [[in [(fn () item)] value] {REST_SYMBOL!r} inner-body])
                    ) {REST_SYMBOL!r} _)}} body)
      ]
    ]""")

STD_ENV.protect()

class Monto_session:
  def __init__(self, file_directory: str = os.getcwd(), parent_session: "Monto_session" = None) -> None:
    if not os.path.exists(file_directory):
      raise Exception("Path does not exist: " + str(file_directory))
    if not os.path.isdir(file_directory):
      raise Exception("Path is not a directory: " + str(file_directory))

    self.parent_session = parent_session
    self.top_level_env = Environment(STD_ENV)
    self.top_level_env.set_in_current(symbol("load"), Monto_value(Monto_type.function, self.load_file))
    self.top_level_env.set_in_current(LOAD_MODULE_SYMBOL, Monto_value(Monto_type.function, self.load_module))
    self.top_level_env.set_in_current(symbol("list-dir"), Monto_value(Monto_type.function, self.directory_listing))
    self.top_level_env.set_in_current(symbol("__FILE_DIRECTORY__"), Monto_value.from_python(file_directory))
    self.top_level_env.protect()
    self.top_level_env = Environment(self.top_level_env)

    self.registered_modules = {}
    self.registered_file_modules = {}

  def find_root_session(self):
    sess = self 
    while sess.parent_session is not None:
      sess = sess.parent_session
    return sess
  
  def register_module(self, modulename, module_env: Environment):
    if isinstance(modulename, Monto_value):
      if modulename.type == Monto_type.string:
        modulename = modulename.value
      elif modulename.type == Monto_type.symbol:
        modulename = modulename.value.name
      else:
        raise TypeError()
    elif not (isinstance(modulename, str)):
      raise TypeError()
    
    root_session = self.find_root_session()

    if modulename in root_session.registered_modules:
      raise ValueError(modulename + " already registered")

    root_session.registered_modules[modulename] = module_env
    return None

  def load_module(self, modulename, env_to_load_to: Environment):
    if isinstance(modulename, Monto_value):
      if modulename.type == Monto_type.string:
        modulename = modulename.value
      elif modulename.type == Monto_type.symbol:
        modulename = modulename.value.name
      else:
        raise TypeError()
    elif not (isinstance(modulename, str)):
      raise TypeError()

    module_env = self.find_module(modulename)
    env_to_load_to.loaded_envs.append(module_env)
    return None

  def find_module(self, modulename):
    if modulename not in self.registered_modules:
      if self.parent_session is None:
        raise ValueError("Module " + modulename + " not found")
      return self.parent_session.find_module(modulename)
    
    module_env = self.registered_modules.get(modulename)
    return module_env

  def register_file_module(self, modulename, module_env: Environment):
    if isinstance(modulename, Monto_value):
      if modulename.type == Monto_type.string:
        modulename = modulename.value
      elif modulename.type == Monto_type.symbol:
        modulename = modulename.value.name
      else:
        raise TypeError()
    elif not (isinstance(modulename, str)):
      raise TypeError()
    
    root_session = self.find_root_session()

    if modulename in root_session.registered_file_modules:
      raise ValueError(modulename + " already registered")

    root_session.registered_file_modules[modulename] = module_env
    return None

  def load_file_module(self, modulename, env_to_load_to: Environment):
    if isinstance(modulename, Monto_value):
      if modulename.type == Monto_type.string:
        modulename = modulename.value
      elif modulename.type == Monto_type.symbol:
        modulename = modulename.value.name
      else:
        raise TypeError()
    elif not (isinstance(modulename, str)):
      raise TypeError()

    module_env = self.find_file_module(modulename)
    env_to_load_to.loaded_envs.append(module_env)
    return None

  def find_file_module(self, modulename):
    if modulename not in self.registered_file_modules:
      if self.parent_session is None:
        raise ValueError("Module " + modulename + " not found")
      return self.parent_session.find_module(modulename)

    module_env = self.registered_file_modules.get(modulename)
    return module_env

  def run_str (self, raw_code, top_level_block = True):
    return monto_run_string(self.top_level_env, raw_code, top_level_block)

  def run_ast(self, ast):
    if isinstance(ast, Ast_string_list):
      ast = Clean_Ast.from_Ast(ast)
    if not isinstance(ast, Clean_Ast):
      raise TypeError(["Not an ast:", str(ast)[0:30] + "..."])
    if ast.type == List_type.top_level:
      return eval_sequence(ast, self.top_level_env)
    else:
      return monto_eval(ast, self.top_level_env)
  
  def run(self, input_data, top_level_block = True):
    if isinstance(input_data, str):
      return monto_run_string(self.top_level_env, input_data, top_level_block)
    else:
      return self.run_ast(input_data)
  
  def directory_listing(self, directory_path):
    if isinstance(directory_path, Monto_value):
      if directory_path.type == Monto_type.string:
        directory_path = directory_path.value
      elif directory_path.type == Monto_type.symbol:
        directory_path = directory_path.value.name
      else:
        raise TypeError()
    cwd = os.getcwd()
    loader_file_dir = cwd
    if (directory := self.top_level_env.get(symbol("__FILE_DIRECTORY__"))) is not None:
      loader_file_dir = directory.value

    if not os.path.exists(loader_file_dir):
      raise Exception("Path does not exist: " + str(loader_file_dir))
    if not os.path.isdir(loader_file_dir):
      raise Exception("Path is not a directory: " + str(loader_file_dir))
    
    retval = Clean_Ast.from_python_list([])
    try:
      os.chdir(loader_file_dir)
      absolute_path = os.path.abspath(directory_path)

      if not os.path.exists(absolute_path) or not os.path.isdir(absolute_path):
        raise Exception("Directory does not exist: " + str(absolute_path))

      retval = Clean_Ast.from_python_list(os.listdir(absolute_path))
    except Exception as ex:
      raise ex
    finally:
      os.chdir(cwd)
    return retval


  def load_file(self, file_path):
    if isinstance(file_path, Monto_value):
      if file_path.type == Monto_type.string:
        file_path = file_path.value
      elif file_path.type == Monto_type.symbol:
        file_path = file_path.value.name
      else:
        raise TypeError()

    cwd = os.getcwd()
    loader_file_dir = cwd
    if (directory := self.top_level_env.get(symbol("__FILE_DIRECTORY__"))) is not None:
      loader_file_dir = directory.value

    if not os.path.exists(loader_file_dir):
      raise Exception("Path does not exist: " + str(loader_file_dir))
    if not os.path.isdir(loader_file_dir):
      raise Exception("Path is not a directory: " + str(loader_file_dir))
    
    try:
      os.chdir(loader_file_dir)
      absolute_path = os.path.abspath(file_path)

      if not os.path.exists(absolute_path) or not os.path.isfile(absolute_path):
        raise Exception("File does not exist: " + str(absolute_path))
      
      root_session = self.find_root_session()

      if absolute_path not in root_session.registered_file_modules:
        with open(absolute_path, "r", encoding="utf8") as file:
          content = ''.join(file)
        load_directory = os.path.dirname(absolute_path)
        sess = Monto_session(file_directory=load_directory, parent_session=self)
        root_session.register_file_module(absolute_path, sess.top_level_env)

        returned_value = sess.run_str(content)

      root_session.load_file_module(absolute_path, self.top_level_env)
      return None
    except Exception as ex:
      raise ex
    finally:
      os.chdir(cwd)

  def add_function(self, name, func):
    self.top_level_env.set(symbol(name), Monto_value(Monto_type.function, func))

  def set_env(self, name, value):
    self.top_level_env.set(symbol(name), value)
  
  def repl(self):
    print("Beginning monto repl...")
    try:
      while True:
        try:
          raw_code = input("monto:>")
          value = monto_run_string(self.top_level_env, raw_code)
          self.top_level_env.set(symbol(".9"), self.top_level_env.get(symbol(".8")))
          self.top_level_env.set(symbol(".8"), self.top_level_env.get(symbol(".7")))
          self.top_level_env.set(symbol(".7"), self.top_level_env.get(symbol(".6")))
          self.top_level_env.set(symbol(".6"), self.top_level_env.get(symbol(".5")))
          self.top_level_env.set(symbol(".5"), self.top_level_env.get(symbol(".4")))
          self.top_level_env.set(symbol(".4"), self.top_level_env.get(symbol(".3")))
          self.top_level_env.set(symbol(".3"), self.top_level_env.get(symbol(".2")))
          self.top_level_env.set(symbol(".2"), self.top_level_env.get(symbol(".1")))
          self.top_level_env.set(symbol(".1"), value)
          if equal(value, Monto_value.from_python(symbol("exit"))):
            break
          print(repr(value))
        except Exception as e:
          print(e)
    except Exception as e:
      print(e)
    finally:
      print("Exiting repl...")
    

def dummy_top(*lst):
  return Clean_Ast.from_python_list(lst, type=List_type.top_level)


if __name__ == "__main__":
  tests = [
    ["convert", "in block", "num", ". 3", dummy_top(3)],
    ["convert", "in block", "neg", "-' 3", dummy_top([symbol("-'"), 3])],
    ["convert", "in block", "add", "+' 3 3", dummy_top([symbol("+'"), 3, 3])],
    ["convert", "in block", "dif", "-' 3 3", dummy_top([symbol("-'"), 3, 3])],
    ["convert", "in block", "mul", "*' 3 3", dummy_top([symbol("*'"), 3, 3])],
    ["convert", "normal", "empty list", "()", dummy_top([])],
    ["convert", "in block", "div", "/' 3 3",                    dummy_top([symbol("/'"), 3, 3])],
    ["convert", "in block", "par", "+' 3 (-' 4 3)",              dummy_top([symbol("+'"), 3, [symbol("-'"), 4, 3]])],
    ["convert", "in block", "col same line", "+' 3: -' 4 3",     dummy_top([symbol("+'"), 3, [symbol("-'"), 4, 3]])],
    ["convert", "in block", "col next line", "+' 3:\n  -' 4 3",  dummy_top([symbol("+'"), 3, [symbol("-'"), 4, 3]])],
    ["convert", "in block", "col data on next line 1", "+' 3:\n  -' 4 3\na", dummy_top([symbol("+'"), 3, [symbol("-'"), 4, 3]], [symbol("a")])],
    ["convert", "in block", "col data on next line 5", "+' 3:\n  -' 4 3\n    a",  dummy_top([symbol("+'"), 3, [symbol("-'"), 4, 3,   symbol("a")]])],
    ["convert", "in block", "col data on same line 1", "+' 3: -' 4 3\na",         dummy_top([symbol("+'"), 3, [symbol("-'"), 4, 3]], [symbol("a")])],
    ["convert", "in block", "col data on same line 2", "+' 3: -' 4 3\n. a",       dummy_top([symbol("+'"), 3, [symbol("-'"), 4, 3]], symbol("a")) ],
    ["convert", "in block", "col data on same line 3", "+' 3: -' 4 3\n  a",       dummy_top([symbol("+'"), 3, [symbol("-'"), 4, 3],  symbol("a")]) ],
    ["convert", "in block", "col data on same line 4", "+' 3: -' 4 3\n      a",    dummy_top([symbol("+'"), 3, [symbol("-'"), 4, 3], [symbol("a")]]) ],
    ["convert", "in block", "col data on same line 5", "+' 3: -' 4 3\n      . a",  dummy_top([symbol("+'"), 3, [symbol("-'"), 4, 3],  symbol("a")]) ],
    ["convert", "in block", "col data on same line 6", "+' 3: -' 4 3\n       a",  dummy_top([symbol("+'"), 3, [symbol("-'"), 4, 3,   symbol("a")]]) ],
    ["convert", "in block", "open and close block 1", "+' 1: -' 2 3 . 4 5",         dummy_top([symbol("+'"), 1, [symbol("-'"), 2 ,3], 4, 5])],
    ["convert", "in block", "open and close block 2", "+' 1: -' 2 3 . 4 5\n      /' 1 2", dummy_top([symbol("+'"), 1, [symbol("-'"), 2, 3],  4, 5,    [symbol("/'"), 1, 2]])],
    ["convert", "in block", "open and close block 3", "+' 1: -' 2 3 . 4 5\n   /' 1 2",    dummy_top([symbol("+'"), 1, [symbol("-'"), 2, 3],  4, 5,     symbol("/'"), 1, 2] )],
    ["convert", "in block", "open and close block 4", "+' 1: -' 2 3 . 4 5\n/' 1 2",      dummy_top([symbol("+'"), 1, [symbol("-'"), 2, 3],  4, 5],   [symbol("/'"), 1, 2] )],
    ["convert", "in block", "open and close block 5", "+' 1: -' 2 3 . [4 5]\n/' 1 2",    dummy_top([symbol("+'"), 1, [symbol("-'"), 2, 3], Clean_Ast.from_python_list([4, 5],type=List_type.literal)],  [symbol("/'"), 1, 2] )],
    ["convert", "in block", "open and close block 6", "let (: a 3\n       b 4): ;comment\n  +' a b", dummy_top([symbol("let"), [[symbol("a"), 3], [symbol("b"), 4]], [symbol("+'"), symbol("a"), symbol("b")]])],
    ["convert", "in block", "open and close block 7", "let :\n  : a 3\n   : b 4\n  +' a b",          dummy_top([symbol("let"), [[symbol("a"), 3], [symbol("b"), 4]], [symbol("+'"), symbol("a"), symbol("b")]])],
    ["convert", "in block", "open and close block 8", "let :: a 3\n       b 4:\n  +' a b",           dummy_top([symbol("let"), [[symbol("a"), 3], [symbol("b"), 4]], [symbol("+'"), symbol("a"), symbol("b")]])],
    ["convert", "in block", "block, multiple blocks on same level", "let:\n  : a 3\n    b 4\n  : c d\n  e f",           dummy_top([symbol("let"), [[symbol("a"), 3], [symbol("b"), 4]], [[symbol("c"), symbol("d")]], [symbol("e"), symbol("f")]])],
    ["convert", "in block", "quoted value", ". 'a", dummy_top([symbol("quote"), symbol("a")])],
    ["convert", "in block", "symbol with colon", f". {Token_type.escape_char.value}: a", dummy_top(symbol(":"), symbol("a"))],
    ["convert", "in block", "symbol with colon, backslashes and spaces", 
      f". c{Token_type.escape_char.value}:" +
      ('\\\\' if Token_type.escape_char.value=='\\'else '\\') +
      f"Program{Token_type.escape_char.value} Files" +
      ('\\\\' if Token_type.escape_char.value=='\\'else '\\') + 
      "somefile.txt", 
      dummy_top(symbol("c:\\Program Files\\somefile.txt"))],
    ["eval", "normal",   "num", "3", Monto_value.from_python(3)],
    ["eval", "normal",   "neg", "(-' 3)", Monto_value.from_python(-3)],
    ["eval", "normal",   "add", "(+' 3 3)", Monto_value.from_python(6)],
    ["eval", "normal",   "dif", "(-' 3 3)", Monto_value.from_python(0)],
    ["eval", "normal",   "mul", "(*' 3 3)", Monto_value.from_python(9)],
    ["eval", "normal",   "div", "(/' 3 3)", Monto_value.from_python(1)],
    ["eval", "normal",   "fst", "(fst [1 2 3])", Monto_value.from_python(1)],
    ["eval", "normal",   "len", "(len [1 2 3])", Monto_value.from_python(3)],
    ["eval", "normal",   "snd", "(snd [1 2 3])", Monto_value.from_python(2)],
    ["eval", "normal",   "rest", "(rest [1 2 3])", Clean_Ast.from_python_list([2,3])],
    ["eval", "normal",   "nth", "(nth 0 [1 2 3])", Monto_value.from_python(1)],
    ["eval", "normal",   "nth", "(nth 2 [1 2 3])", Monto_value.from_python(3)],
    ["eval", "normal",   "nth", "(nth 3 [1 2 3])", None],
    ["eval", "normal",   "nref 1 dim", "(nref [1 2 3] 1)", Monto_value.from_python(2)],
    ["eval", "normal",   "nref 2 dim", "(nref [1 [2 3] [4 5]] 1 1)", Monto_value.from_python(3)],
    ["eval", "normal",   "add accessor", "(+' fst [3] [3])", Monto_value.from_python(6)],
    ["eval", "normal",   "dif accessor", "(-' fst [3] [3])", Monto_value.from_python(0)],
    ["eval", "normal",   "mul accessor", "(*' fst [3] [3])", Monto_value.from_python(9)],
    ["eval", "normal",   "div accessor", "(/' fst [3] [3])", Monto_value.from_python(1)],
    ["eval", "normal",   "varargs", f"({DEFINE_FUNCTION_SYMBOL!r} dosmth (a {REST_SYMBOL!r} b c) [a b c]) (dosmth 1 2 3 4 5)", Clean_Ast.from_python_list([1, [2, 3, 4], 5])],
    ["eval", "normal",   "par", "(+' 3 (-' 4 3))", Monto_value.from_python(4)],
    ["eval", "normal",   "col", "(+' 3: -' 4 3)",  Monto_value.from_python(4)],
    ["eval", "normal",   "empty str", "\"\"", Monto_value.from_python("")],
    ["eval", "normal",   "str", "\"ab\"", Monto_value.from_python("ab")],
    ["eval", "normal",   "str with spaces", "\"a b c\"",  Monto_value.from_python("a b c")],
    ["eval", "normal",   "str with number", "\"3\"",      Monto_value.from_python("3")],
    ["eval", "normal",   "str with numbers", "\"3 2 1\"", Monto_value.from_python("3 2 1")],
    ["eval", "normal",   "sym", "'a", Monto_value.from_python(symbol("a"))],
    ["eval", "normal",   "sym start num", "'3a", Monto_value.from_python(symbol("3a"))],
    ["eval", "normal",   "sym end num", "'a3",   Monto_value.from_python(symbol("a3"))],
    ["eval", "normal",   "anonymous function application", f'(({FUNCTION_SYMBOL!r} (x): +\' x x) 3)',   Monto_value.from_python(6)],
    ["eval", "normal",   "named function application", f'(({FUNCTION_SYMBOL!r} double (x): +\' x x) 3)',   Monto_value.from_python(6)],
    ["eval", "normal",   "inline definition and application", f'(({DEFINE_FUNCTION_SYMBOL!r} square (x): *\' x x) 3)',   Monto_value.from_python(9)],
    ["eval", "normal",   "function definition and application", f'({DEFINE_FUNCTION_SYMBOL!r} timesTwo (x): *\' x 2) (timesTwo 5)',   Monto_value.from_python(10)],
    ["eval", "normal",   "closure", f'((({FUNCTION_SYMBOL!r} (x): {FUNCTION_SYMBOL!r} (y): +\' x y) 2) 3)',   Monto_value.from_python(5)],
    ["eval", "normal",   "runtimemacro", f"({DEFINE_MACRO_SYMBOL!r} dosmth (a) ['quote a]) (dosmth (print 1))",  Clean_Ast.from_python_list([symbol("print"), 1])],
    ["eval", "normal",   "literal spreading", 
      f"(setq a [5 6]) [1 {REST_SYMBOL!r} [2 3] 4 a {REST_SYMBOL!r} a a {REST_SYMBOL!r}"
      f" (map ({FUNCTION_SYMBOL!r} (x) (+' 1 x)) a) (map ({FUNCTION_SYMBOL!r} (x) (+' 1 x)) a)]",  
                                              Clean_Ast.from_python_list([1, 2, 3, 4, [5, 6], 5, 6, [5, 6], 6, 7, [6, 7]])],
    ["eval", "normal",   "if true", "(if 't 1 0)", Monto_value.from_python(1)],
    ["eval", "normal",   "if false", "(if (equal 0 1) 1 0)", Monto_value.from_python(0)],
    ["eval", "normal",   "function definition recursion", f'({DEFINE_FUNCTION_SYMBOL!r} fac (n) (if (equal n 0) 1 (*\' n (fac (-\' n 1))))) (fac 5)',   Monto_value.from_python(120)],
    ["eval", "normal",   "inline function recursion", f'(({FUNCTION_SYMBOL!r} fac (n) (if (equal n 0) 1 (*\' n (fac (-\' n 1))))) 5)',   Monto_value.from_python(120)],
    ["eval", "normal",   "progn", '(progn 1 2 5)',   Monto_value.from_python(5)],
    ["eval", "normal",   "scope", '(scope (setq a 2)) a',   Monto_value.from_python(None)],
    ["eval", "normal",   "empty list", '[]',   Clean_Ast()],
    ["eval", "normal",   "list", '[1 2 3]',   Clean_Ast.from_python_list([1,2,3])],
    ["eval", "normal",   "spread rest in an application", 
      '(map +\' ... [[1 2 3] [3 5 7]] [100 100 100] ... [[10 20 30] [40 40 40]])',   
      Clean_Ast.from_python_list([154,167,180])],
    ["eval", "normal",   "double spread rest", 
      '(map +\' ... ... [[[1 2 3] [3 5 7]] [[10 20 30] [40 40 40]]])',   
      Clean_Ast.from_python_list([54,67,80])],
    ["eval", "normal",   "sort", '(sort [3 2 1])', Clean_Ast.from_python_list([1,2,3])],
    #["eval", "normal",   "sort keywords key", f'(sort [[3 2] [2 2] [1 2]] {{key ({FUNCTION_SYMBOL!r} (x): nref x 0)}})', Clean_Ast.from_python_list([[1,2],[2,2],[3,2]])],
    #["eval", "normal",   "sort keywords reverse", '(sort [1 2 3] {reverse true})', Clean_Ast.from_python_list([3,2,1])],
    ["compare", "normal", "list slice preserves type", Clean_Ast.from_python_list([1,2,3], type=List_type.literal)[1:],   Clean_Ast.from_python_list([2,3], type=List_type.literal)],
    ["eval", "normal",   "less than, less", '(<\' 1 2)',  True],
    ["eval", "normal",   "less than, equal", '(<\' 2 2)',  False],
    ["eval", "normal",   "less than, greater", '(<\' 3 2)',  False],
    ["eval", "normal",   "less than or equal, less", '(<=\' 1 2)',  True],
    ["eval", "normal",   "less than or equal, equal", '(<=\' 2 2)',  True],
    ["eval", "normal",   "less than or equal, greater", '(<=\' 3 2)',  False],
    ["eval", "normal",   "greater than, greater", '(>\' 3 2)',  True],
    ["eval", "normal",   "greater than, equal", '(>\' 2 2)',  False],
    ["eval", "normal",   "greater than, less", '(>\' 1 2)',  False],
    ["eval", "normal",   "greater than or equal, greater", '(>=\' 3 2)',  True],
    ["eval", "normal",   "greater than or equal, equal", '(>=\' 2 2)',  True],
    ["eval", "normal",   "greater than or equal, less", '(>=\' 1 2)',  False],
    ["eval", "normal",   "timedelta", "(-' 2021-03-21 2021-03-20)",  Monto_value.from_python(timedelta(days=1,hours=0,minutes=0))],
    ["eval", "normal",   "timedelta", "(get-timedelta: -' 2021-03-21T20:00 2021-03-20T19:23 . \"days\" \"hours\" \"minutes\")",  Clean_Ast.from_python_list([1, 0, 37])],
    ["eval", "normal",   "timedelta", "(+' 2021-03-21: -' 2021-03-21 2021-03-20)",  Monto_value.from_python(datetime(year=2021,month=3,day=22,hour=0,minute=0, tzinfo=currentTimezone()))],
    ["eval", "normal",   "datetime", '2021-03-21',  Monto_value.from_python(datetime(year=2021,month=3,day=21,hour=0,minute=0, tzinfo=currentTimezone()))],
    ["eval", "normal",   "datetime", '2021-03-22',  Monto_value.from_python(datetime(year=2021,month=3,day=22,hour=0,minute=0, tzinfo=currentTimezone()))],
    ["eval", "normal",   "datetime", '2021-03-23T00:00',  Monto_value.from_python(datetime(year=2021,month=3,day=23,hour=0,minute=0, tzinfo=currentTimezone()))],
    ["eval", "normal",   "datetime", '2021-03-24T20:00',  Monto_value.from_python(datetime(year=2021,month=3,day=24,hour=20,minute=0, tzinfo=currentTimezone()))],
    ["eval", "normal",   "datetime", '2021-03-25T20:00Z',  Monto_value.from_python(datetime(year=2021,month=3,day=25,hour=20,minute=0, tzinfo=timezone.utc))],
    ["eval", "normal",   "datetime", '2021-03-26T20:00+03:00',  Monto_value.from_python(datetime(year=2021,month=3,day=26,hour=20,minute=0, tzinfo=timezone(offset=timedelta(hours=3))))],
    ["eval", "normal",   "datetime", '2021-03-26T20:00-03:00',  Monto_value.from_python(datetime(year=2021,month=3,day=26,hour=20,minute=0, tzinfo=timezone(offset=timedelta(hours=-3))))],
    ["eval", "normal",   "type of smth", '(type 1)',  Monto_value.from_python(symbol("integer"))],
    ["eval", "normal",   "type of smth", '(type "")',  Monto_value.from_python(symbol("string"))],
    ["eval", "normal",   "type of smth", '(type 2.0)',  Monto_value.from_python(symbol("float"))],
    ["eval", "normal",   "type of smth", '(type \'a)',  Monto_value.from_python(symbol("symbol"))],
    ["eval", "normal",   "type of smth", f'(type ({FUNCTION_SYMBOL!r} (x) x))',  Monto_value.from_python(symbol("function"))],
    ["eval", "normal",   "type of smth", f'(type ({DEFINE_MACRO_SYMBOL!r} _ (x) x))',  Monto_value.from_python(symbol("runtimemacro"))],
    ["eval", "normal",   "type of smth", '(type \'[])',  Monto_value.from_python(symbol("literal"))],
    ["eval", "normal",   "type of smth", '(type \'())',  Monto_value.from_python(symbol("call"))],
    ["eval", "normal",   "type of smth", '(type \'{})',  Monto_value.from_python(symbol("curly"))],
    ["eval", "normal",   "quoted param will not be evaluated", "((fn ('a) a) e)",  Monto_value.from_python(symbol("e"))],
    ["eval", "normal",   "quoted list param will not be evaluated", "((fn (... 'a b) [a b]) e c b e)",  Clean_Ast.from_python_list([[symbol("e"),symbol("c"),symbol("b")], None])],
    ["eval", "normal",   "keyword", ':test',  Monto_value.from_python(keyword("test"))],
    ["eval", "normal",   "keyword is equal to same keyword", '(equal :test :test)',  Monto_value.from_python(True)],
    ["eval", "normal",   "quoted keyword is equal to same keyword 1", '(equal \':test :test)',  Monto_value.from_python(True)],
    ["eval", "normal",   "quoted keyword is equal to same keyword 2", '(equal \':test \':test)',  Monto_value.from_python(True)],
    ["eval", "normal",   "keyword is not equal to diff keyword", '(equal :test :Test)',  Monto_value.from_python(False)],
    ["eval", "normal",   "keyword is not equal to symbol", '(equal :test \'test)',  Monto_value.from_python(False)],
    ["eval", "normal",   "while & string concatenation", '(progn (setq a "" i 0) (while (<\' i 10): setq a: +\' a: str: setq i: +\' 1 i) a)',  Monto_value.from_python("12345678910")],
    ["eval", "normal",   "foreach & string concatenation", '(progn (setq a "") (foreach b [1 2 3 4 5]: setq a: +\' a: str b) a)',  Monto_value.from_python("12345")],
    ["eval", "normal",   "quoted list of lists with linefeed", '(progn \'::\na "1"\nb "001")', Clean_Ast.from_python_list([[symbol("a"), "1"], [symbol("b"), "001"]])],
    ["eval", "normal",   "indexed access", '(progn (letq a [1 2 3]) a[1])', Monto_value.from_python(2)],
    ["eval", "normal",   "deep indexed access", '(progn (letq a [1 [2 3] 4]) a[1 1])', Monto_value.from_python(3)],
    ["eval", "normal",   "indexed setter", '(progn (letq a [1 2 3] a[1] 4) a)', Clean_Ast.from_python_list([1, 4, 3])],
    ["eval", "normal",   "deep indexed setter", '(progn (letq a [1 [2 3] 4] a[1 1] 5) a)', Clean_Ast.from_python_list([1, [2, 5], 4])],
    ["eval", "normal",   "indentation string beginning on same line", '| a b c\n  e f g', Monto_value.from_python("a b c\ne f g")],
    ["eval", "normal",   "indentation string beginning on other line", '|\n  a b c\n  e f g', Monto_value.from_python("a b c\ne f g")],
    ["eval", "normal",   "indentation string with empty line", '|\n  a b c\n \n  e f g', Monto_value.from_python("a b c\n\ne f g")],
    ["eval", "normal",   "indentation string mid-code", '[1 2 | a b c\n       e f g\n 3 4]', Clean_Ast.from_python_list([1, 2, "a b c\ne f g", 3, 4])],
  ]

  passed = 0
  for test in tests:
    if test[0] == "convert":
      parser = Monto_parser(Monto_lexer(test[3]))
      dirty_ast1 = parser.parse_top_level(top_level_block= test[1] == 'in block')
      
      parser = Monto_parser(Monto_lexer(dirty_ast1.__str__())) # reflow and input again
      dirty_ast2 = parser.parse_top_level(top_level_block= False)

      if isinstance(test[4], Clean_Ast):
        should_be = test[4]
      else: 
        parser = Monto_parser(Monto_lexer(test[4]))
        should_be = Clean_Ast.from_Ast(parser.parse_top_level(top_level_block= False))

      clean_ast1 = Clean_Ast.from_Ast(dirty_ast1)
      clean_ast2 = Clean_Ast.from_Ast(dirty_ast2)
      if not equal(should_be, clean_ast1):
        print(f"Test: {test[2]}",end=" -> ")
        print("FAIL: Not correct:",should_be,"!=", clean_ast1)
      elif not equal(clean_ast1, clean_ast2):
        print(f"Test: {test[2]}",end=" -> ")
        print("FAIL: Not equal after reflow:", clean_ast1, "!=", clean_ast2)
      else:
        passed += 1
    elif test[0] == "eval":
      runner = Monto_session()
      value = runner.run_str(test[3],top_level_block= test[1]=="in block")
      if not equal(test[4], value):
        print(f"Test: {test[2]}",end=" -> ")
        print("FAIL: Not correct:",test[4], "!=", value)
      else:
        passed += 1
    elif test[0] == "compare":
      if not equal(test[3], test[4]):
        print(f"Test: {test[2]}",end=" -> ")
        print("FAIL: Not correct:",test[3], "!=", test[4])
      else:
        passed += 1
      

  print(f"{passed} / {len(tests)} tests passed")

  Monto_session().repl()
