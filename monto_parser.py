from enum import Enum, auto
import string
from typing import Any
from dataclasses import dataclass
import datetime

def isNumbers(string):
  if string is None or string == "":
    return False
  for c in string:
    if c not in "0123456789":
      return False
  return True

def currentTimezone():
  return datetime.datetime.now(datetime.timezone.utc).astimezone().tzinfo

def isTimezoneAware(d: datetime.datetime):
  return d.tzinfo is not None and d.tzinfo.utcoffset(d) is not None

class Symbol:
  symbols = {}
  __gennum = 0
  def __init__(self, name:str):
    self.name = name
  
  def __str__(self):
    return self.name

  def __repr__(self):
    escape_char = Token_type.escape_char.value
    return f"{self.name.replace(escape_char,escape_char*2).replace(' ', escape_char + ' ').replace(':',escape_char+':')}"
  
  def __add__(self, other):
    return symbol(self.name + other.name)
  
  def __le__(self, other):
    return self.name <= other.name
  def __lt__(self, other):
    return self.name < other.name
  def __ge__(self, other):
    return self.name >= other.name
  def __gt__(self, other):
    return self.name > other.name
  
  @classmethod
  def generate(cls, namebase:str):
    cls.__gennum += 1
    return symbol(namebase + "#GEN" + str(cls.__gennum))


def symbol(name:str) -> Symbol:
  return Symbol.symbols.setdefault(name, Symbol(name))


class Keyword:
  keywords = {}
  def __init__(self, name:str):
    self.name = name
  
  def __str__(self):
    return f":{self.name}"

  def __repr__(self):
    escape_char = Token_type.escape_char.value
    return f":{self.name.replace(escape_char,escape_char*2).replace(' ', escape_char + ' ').replace(':',escape_char+':')}"
  
  def __add__(self, other):
    return keyword(self.name + other.name)
  
  def __le__(self, other):
    return self.name <= other.name
  def __lt__(self, other):
    return self.name < other.name
  def __ge__(self, other):
    return self.name >= other.name
  def __gt__(self, other):
    return self.name > other.name


def keyword(name:str) -> Keyword:
  return Keyword.keywords.setdefault(name, Keyword(name))


class List_type(Enum):
  top_level = auto()
  call = auto()
  literal = auto()
  curly = auto()
  call_block = auto()
  translated_call = auto() # for colon-started calls `: b 1` => `(b 1)`
  access = auto() # for indexing

  def as_symbol(self):
    return symbol(self.name)




AST_DESTRUCTURING_SYMBOL_NAME = "<internal symbol, spread>"



class Token_type(str, Enum):
  lparen = "("
  rparen = ")"
  lbracket = "["
  rbracket = "]"
  lcurly = "{"
  rcurly = "}"
  double_quote = "\""
  indentation_str_begin = "|"
  quote = "'"
  dash = "-"
  date_time_separator = "T"
  date_time_utc_timezone = "Z"
  plus = "+"
  minus = "-"
  colon = ":" # must have whitespace after it
  keyword_begin = ":" # must have symbolchars after it
  dot = "."
  space = " "
  newline = "\n"
  escape_char = "`"
  comment_char = ";"
  end_block = auto()
  float = auto()
  integer = auto()
  string = auto()
  symbol = auto()
  datetime = auto()
  keyword = auto()
  line_comment = auto()
  indentation = auto()
  call_list = auto()

  @classmethod
  def is_symbol_char(cls, char):
    #return char in (string.ascii_letters + "!#$%&*/+,-.<=>?@\\^|_`~" + string.digits)
    return char not in ("\n:()[]{}\"; \t\r") # allow quote to be inside a symbol, not in front



class Token:
  def __init__(self, type, content, value, start_i, end_i, line_nr, indentation_level) -> None:
    self.type = type
    self.content = content
    self.value = value
    self.start = start_i
    self.end = end_i
    self.line_nr = line_nr
    self.indentation_level = indentation_level
  
  def __str__(self):
    return f"{self.content}"
  
  def __repr__(self) -> str:
    return f"{self.__str__()}"




class Ast_string_list:
  def __init__(self, starter_token = None) -> None:
    self.starter_token = starter_token
    self.ender_token = None
    self.content = []
    self.indentation_level = 0 if starter_token is None else starter_token.indentation_level
    if starter_token is None:
      self.type = List_type.top_level
    elif starter_token.type == Token_type.lparen:
      self.type = List_type.call
    elif starter_token.type == Token_type.lbracket:
      self.type = List_type.literal
    elif starter_token.type == Token_type.lcurly:
      self.type = List_type.curly
    elif starter_token.type == Token_type.colon:
      self.type = List_type.call_block
    elif starter_token.type == Token_type.call_list:
      self.type = List_type.translated_call
    elif (starter_token.type == Token_type.symbol and
          starter_token.content not in [
            SPREAD_SYMBOL_NAME, 
            RANGE_INCLUSIVE_SYMBOL_NAME, 
            RANGE_EXCLUSIVE_SYMBOL_NAME
          ]):
      self.type = List_type.access
  
  def append(self, value):
    self.content.append(value)
    return self

  def inside_out(self):
    new_content = []
    for item in self.content:
      if (isinstance(item,Ast_string_list) and 
            item.type == List_type.translated_call and
            len(item.content) > 0 and
            isinstance(item.content[0], Token) and
            item.content[0].value == symbol(AST_DESTRUCTURING_SYMBOL_NAME)
          ):
        if len(item.content) > 1:
          item.inside_out()
          for new_item in item.content[1:]:
            new_content.append(new_item)
      elif isinstance(item,Ast_string_list):
        item.inside_out()
        new_content.append(item)
      else:
        new_content.append(item)
    self.content = new_content

  
  @property
  def line_nr(self):
    if self.starter_token != None:
      return self.starter_token.line_nr
    elif len(self.content) > 0:
      return self.content[0].line_nr
    else: return 0
  
  def set_end(self, token):
    self.ender_token = token
  
  def __str__(self):
    if self.type == List_type.top_level:
      newline = ""
      return f"{newline.join(map(lambda x: x.__str__(),self.content))}"
    if self.type == List_type.translated_call:
      if isinstance(self.content[0],Token) and \
          self.content[0].value == symbol("quote") and \
          len(remove_punctuation_from_lst(self.content)) == 2:
        return f"'{''.join(map(lambda x: x.__str__(),self.content[1:]))}"
      else:
        starter = "("
        ender = ")"
        punctuation_before = []
        before = 0
        
        while is_punctuation(self.content[before]):
          punctuation_before.append(self.content[before])
          before += 1
        punctuation_after = []

        after = -1
        while is_punctuation(self.content[after]):
          punctuation_after.append(self.content[after])
          after -= 1

        middle = self.content[before:len(self.content) + after + 1]

        return (
          f"{''.join(map(lambda x: x.__str__(), punctuation_before))}" +
          f"{starter}{''.join(map(lambda x: x.__str__(), middle))}{ender}" + 
          f"{''.join(map(lambda x:x.__str__(), reversed(punctuation_after)))}"
        )
    else:
      if (self.type == List_type.call and
          len(self.content) > 0 and
          isinstance(self.content[0],Token) and
          self.content[0].value == symbol("quote") and
          len(self.content) == 2):
        return f"'{self.content[1]}"
      starter = self.starter_token.content if self.starter_token is not None else ""
      ender = self.ender_token.content if self.ender_token is not None else ""
    return f"{starter}{''.join(map(lambda x: x.__str__(),self.content))}{ender}"
  
  def __repr__(self):
    return self.__str__()

SPREAD_SYMBOL_NAME = "..."
RANGE_INCLUSIVE_SYMBOL_NAME = "..="
RANGE_EXCLUSIVE_SYMBOL_NAME = ".."
RANGE_BY_SYMBOL_NAME = "by"
def opens_spread_expression(string: str, i: int):
  return string.startswith(SPREAD_SYMBOL_NAME, i)

def opens_range_expression(string: str, i: int):
  return not string.startswith("...", i) and string.startswith("..", i)

def is_punctuation(expr):
  return (isinstance(expr, Token) and expr.type in [
    Token_type.line_comment,
    Token_type.newline,
    Token_type.indentation
  ])

def remove_punctuation_from_lst( lst = []):
  newlst = []
  for i in lst:
    if is_punctuation(i):
      continue
    newlst.append(i)
  return newlst

class Later_type(Enum):
  Token = auto()
  Expression = auto()

@dataclass
class Later:
  type: Later_type
  value: Any



class Monto_parser:
  def __init__(self, lexer: "Monto_lexer", later = []) -> None:
    self.lexer = lexer
    self.later = [*later]
  
  def copy(self):
    return Monto_parser(self.lexer.copy(), self.later)

  def parse_top_level(self, top_level_block = True):
    top_level_exprs = Ast_string_list()

    if not top_level_block:
      while (expr := self.parse_expression()) is not None:
        top_level_exprs.append(expr)
      top_level_exprs.inside_out()
      return top_level_exprs
    
    dummy_colon = Token(Token_type.colon,":",":",-1,0,-1,-1)
    self.later.append(Later(Later_type.Token, dummy_colon))
    while(expr := self.parse_expression()) is not None:
      top_level_exprs.append(expr)
    top_level_exprs.inside_out()
    return top_level_exprs
  
  def parse_expression(self, outer_block_indentation= None):
    if len(self.later) > 0:
      item = self.later.pop()
      if item.type == Later_type.Expression:
        return item.value
      else:
        token = item.value
    else:
      token = self.lexer.next()
    if token is None: return None
   # elif token.type == Token_type.line_comment: return self.parse_expression()
   # elif token.type == Token_type.indentation: return self.parse_expression()
   # elif token.type == Token_type.newline: return self.parse_expression()
    elif token.type == Token_type.line_comment: return token
    elif token.type == Token_type.indentation: return token
    elif token.type == Token_type.newline: return token
    elif token.type == Token_type.symbol:
      sym = token
      token = self.lexer.next()
      if (token is None or 
          token.type != Token_type.lbracket or
          sym.content in [
            SPREAD_SYMBOL_NAME, 
            RANGE_INCLUSIVE_SYMBOL_NAME, 
            RANGE_EXCLUSIVE_SYMBOL_NAME
          ]):
        self.later.append(Later(Later_type.Token, token))
        return sym
      astlist = Ast_string_list(sym)
      astlist.type = List_type.access
      indexers = self.parse_list_literal(token)
      astlist.content.append(indexers)
      return astlist
    elif token.type in [Token_type.string, Token_type.float, Token_type.integer, Token_type.keyword, Token_type.datetime]:
      return token
    elif token.type == Token_type.lparen: return self.parse_call_list(token)
    elif token.type == Token_type.lbracket: return self.parse_list_literal(token)
    elif token.type == Token_type.lcurly: return self.parse_curly_list(token)
    elif token.type == Token_type.rparen: return token
    elif token.type == Token_type.rbracket: return token
    elif token.type == Token_type.rcurly: return token
    elif token.type == Token_type.colon: return self.parse_call_block(token, outer_block_indentation=outer_block_indentation)
    elif token.type == Token_type.quote: return self.parse_quote(token)
    elif token.type == Token_type.end_block: return token
    print("Failure to parse expression")
    exit(1)

    
  def parse_call_list(self, starter_token):
    lst = []
    finished = False
    while (expr := self.parse_expression()) is not None:
      lst.append(expr)
      if isinstance(expr, Token) and expr.type == Token_type.rparen:
        finished = True
        break
    if not finished:
      raise SyntaxError("No matching bracket )")
    node = Ast_string_list(starter_token)
    node.ender_token = lst.pop()
    node.content = lst
    node.inside_out()
    return node
  
  def parse_quote(self, starter_token):
    lst = Ast_string_list(Token(Token_type.call_list, "(","(",starter_token.start,None,line_nr=starter_token.line_nr,indentation_level=starter_token.indentation_level))
    lst.append(Token(Token_type.symbol, "quote", symbol("quote"), starter_token.start,None,starter_token.line_nr,indentation_level=starter_token.indentation_level))
    while (expr := self.parse_expression()) is not None and is_punctuation(expr):
      lst.append(expr)
    if expr is not None:
      lst.append(expr)
      return lst
    else:
      return None

  def take_punctuation(self):
    lst = []
    while (expr := self.parse_expression()) is not None and is_punctuation(expr):
      lst.append(expr)
    if expr is None:
      return lst
    else:
      self.later.append(Later(Later_type.Expression, expr))
      return lst

  def parse_list_literal(self, starter_token):
    lst = []
    finished = False
    while (expr := self.parse_expression()) is not None:
      lst.append(expr)
      if isinstance(expr, Token) and expr.type == Token_type.rbracket:
        finished = True
        break
    if not finished:
      raise SyntaxError("No matching bracket ]")
    node = Ast_string_list(starter_token)
    node.ender_token = lst.pop()
    node.content = lst
    node.inside_out()
    return node

  def parse_curly_list(self, starter_token):
    lst = []
    finished = False
    while (expr := self.parse_expression()) is not None:
      lst.append(expr)
      if isinstance(expr, Token) and expr.type == Token_type.rcurly:
        finished = True
        break
    if not finished:
      raise SyntaxError("No matching bracket }")
    node = Ast_string_list(starter_token)
    node.ender_token = lst.pop()
    node.content = lst
    node.inside_out()
    return node

  def parse_call_block(self, colon_token: Token, outer_block_indentation=None):
    punctuation = self.take_punctuation()
    if (first_expression := self.parse_expression()) is None:
      return None
    
    if (isinstance(first_expression, Token) and first_expression.type in [
        Token_type.rparen, 
        Token_type.rbracket, 
        Token_type.rcurly
      ]):
      self.later.append(Later(Later_type.Expression, first_expression))
      while punctuation:
        self.later.append(Later(Later_type.Expression, punctuation.pop()))
      return self.parse_expression()

    elif (
        (outer_block_indentation is not None) and 
        first_expression.indentation_level < outer_block_indentation
      ):
      self.later.append(Later(Later_type.Expression, first_expression))
      self.later.append(Later(Later_type.Token, colon_token))
      self.later.append(Later(Later_type.Token, 
          Token(
            Token_type.end_block,
            "",
            None,
            colon_token.start,
            colon_token.start,
            colon_token.line_nr,
            colon_token.indentation_level))
      )
      while punctuation:
        self.later.append(Later(Later_type.Expression, punctuation.pop()))
      return self.parse_expression(outer_block_indentation=outer_block_indentation)

    elif isinstance(first_expression,Token) and first_expression.type == Token_type.end_block:
      self.later.append(Later(Later_type.Token, colon_token))
      self.later.append(Later(Later_type.Expression, first_expression))
      while punctuation:
        self.later.append(Later(Later_type.Expression, punctuation.pop()))
      return self.parse_expression(outer_block_indentation=outer_block_indentation)
    else:
      ast = Ast_string_list(Token(Token_type.call_list, "(","(",None, None,colon_token.line_nr,colon_token.indentation_level))
      ast.append(Token(Token_type.symbol, AST_DESTRUCTURING_SYMBOL_NAME, symbol(AST_DESTRUCTURING_SYMBOL_NAME), colon_token.start,None,colon_token.line_nr,indentation_level=colon_token.indentation_level))
      content = self.parse_call_block_contents(colon_token, first_expression, punctuation, outer_block_indentation=outer_block_indentation)
      for item in content:
        ast.append(item)
      while len(ast.content) > 1 and not (isinstance(ast.content[-1],Ast_string_list) and ast.content[-1].type == List_type.translated_call):
        self.later.append(Later(Later_type.Expression,ast.content.pop()))
      return ast


  def parse_call_block_contents(self, colon_token, first_expression, punctuation, outer_block_indentation=None):
    def end_list(colon_token, expr_list, overflow_exprs):
      punctuation = []
      while is_punctuation(expr_list[-1]):
        punctuation.append(expr_list.pop())

      final_list = Ast_string_list(Token(Token_type.call_list,"(","(",None,None,expr_list[0].line_nr, colon_token.indentation_level))
      final_list.content = expr_list
      overflow_exprs.append(final_list)

      while punctuation:
        overflow_exprs.append(punctuation.pop())
      return overflow_exprs
      
    overflow_exprs = punctuation
    expr_list = [first_expression]
    while (expr := self.parse_expression(outer_block_indentation=first_expression.indentation_level)) is not None:
      if is_punctuation(expr):
        expr_list.append(expr)
        continue

      if isinstance(expr, Token) and expr.type in [
        Token_type.rparen,
        Token_type.rbracket,
        Token_type.rcurly
      ]:
        self.later.append(Later(Later_type.Expression, expr))
        expr = None
        break
      elif isinstance(expr, Token) and expr.type == Token_type.end_block:
        expr = None
        break
        
      if expr.indentation_level > first_expression.indentation_level:
        if isinstance(expr, Token) and expr.value == symbol("."):
          dot = expr
          overflow_exprs = end_list(colon_token, expr_list, overflow_exprs)
          expr_list = []
          while (((expr := self.parse_expression(outer_block_indentation=first_expression.indentation_level)) is not None) 
                and ((expr.line_nr == dot.line_nr) or is_punctuation(expr))
                and (not (isinstance(expr, Token) and expr.type in [Token_type.rparen,
                                                                    Token_type.rbracket,
                                                                    Token_type.rcurly,
                                                                    Token_type.end_block]))
              ):
            overflow_exprs.append(expr)
          if expr is None:
            break
          else:
            self.later.append(Later(Later_type.Expression, expr))
            continue
        else:
          expr_list.append(expr)

      elif expr.indentation_level == first_expression.indentation_level:
        without_punc = remove_punctuation_from_lst(expr_list)
        if len(without_punc) == 0:
          overflow_exprs.extend(expr_list)
          expr_list = [expr]
        elif isinstance(without_punc[0],Token) and without_punc[0].value == symbol("."):
          del expr_list[expr_list.index(without_punc[0])]
          overflow_exprs.extend(expr_list)
          expr_list = [expr]
        else:
          overflow_exprs = end_list(colon_token, expr_list, overflow_exprs)
          expr_list = [expr]

      elif expr.indentation_level < first_expression.indentation_level:
        self.later.append(Later(Later_type.Expression, expr))
        expr = None
        break

    without_punc = remove_punctuation_from_lst(expr_list)
    if expr is None and len(without_punc) > 0:
      if isinstance(without_punc[0],Token) and without_punc[0].value == symbol("."):
        del expr_list[expr_list.index(without_punc[0])]
        overflow_exprs.extend(expr_list)
      else:
        overflow_exprs = end_list(colon_token, expr_list, overflow_exprs)
        
    return overflow_exprs

class Monto_lexer:
  def __init__(self, instr, last_indentation = 0, i= 0, line_nr = 0) -> None:
    self.string = instr
    self.i = i
    self.indentation_level = last_indentation
    self.line_nr = line_nr
  
  def copy(self):
    return Monto_lexer(self.string, self.indentation_level, self.i, self.line_nr)

  def peek_next(self):
    return self.copy().next()
  
  def peek_next_non_whitespace(self):
    copied = self.copy()
    while (token := copied.next()) is not None and is_punctuation(token): 
      pass
    return token
    
  def next(self):
    if self.i >= len(self.string):
      return None

    val = False
    if val := self.read_indentation():
      self.indentation_level += val.end - val.start
    elif val := self.read_indentation_string(): 
      self.indentation_level = val.end - self.string.rfind("\n", val.start, val.end)
      self.line_nr += self.string[val.start:val.end].count("\n")
    elif val := self.read_string(): pass
    elif val := self.read_float(): pass
    elif val := self.read_integer(): pass
    elif val := self.read_keyword(): pass # read keyword before colon since they share :
    elif val := self.read_colon(): pass
    elif val := self.read_spread_symbol(): pass
    elif val := self.read_range_symbol(): pass
    elif val := self.read_quote(): pass
    elif val := self.read_date(): pass # read before symbol since a symbol can look like a datetime
    elif val := self.read_symbol(): pass
    elif val := self.read_newline(): 
      self.indentation_level = 0
      self.line_nr += 1
    elif val := self.read_comment(): pass
    elif val := self.read_single_char_tokens(): pass
    else:
      print("Invalid string:", self.string[self.i:self.i+30] ,"...")
      exit()

    self.i = val.end

    if val.type not in [Token_type.newline, Token_type.indentation]:
      self.indentation_level += len(val.content)

    return val

  def read_quote(self):
    if self.string[self.i] not in ("'"):
      return False
    char = self.string[self.i]
    return Token(Token_type(char), char, char, self.i, self.i + 1, self.line_nr, self.indentation_level)

  def read_single_char_tokens(self):
    if self.string[self.i] not in ("'()[]{}" + Token_type.escape_char.value):
      return False
    char = self.string[self.i]
    return Token(Token_type(char), char, char, self.i, self.i + 1, self.line_nr, self.indentation_level)
  
  def read_colon(self):
    if self.string[self.i] not in ":":
      return False
    char = self.string[self.i]
    return Token(Token_type(char), char, char, self.i, self.i + 1, self.line_nr, self.indentation_level)
  
  def read_newline(self):
    if self.string[self.i] not in "\n":
      return False
    char = self.string[self.i]
    return Token(Token_type(char), char, char, self.i, self.i + 1, self.line_nr, self.indentation_level)

  def read_comment(self):
    if self.string[self.i] != Token_type.comment_char:
      return False
    start = self.i
    i = self.i + 1
    while i < len(self.string) and (self.string[i] != Token_type.newline):
      i += 1
    return Token(Token_type.line_comment, self.string[start:i], self.string[start:i], start, i, self.line_nr, self.indentation_level)


  def read_indentation(self):
    if self.string[self.i] != Token_type.space:
      return False
    start = self.i
    i = self.i
    while i < len(self.string) and (self.string[i] == Token_type.space):
      i += 1
    return Token(Token_type.indentation, self.string[start:i], self.string[start:i], start, i, self.line_nr, self.indentation_level)

  def read_spread_symbol(self):
    if not opens_spread_expression(self.string, self.i):
      return False
    start = self.i
    return Token(
      Token_type.symbol,
      SPREAD_SYMBOL_NAME,
      symbol(SPREAD_SYMBOL_NAME),
      start,
      start + len(SPREAD_SYMBOL_NAME),
      self.line_nr,
      self.indentation_level
    )

  def read_range_symbol(self):
    if not opens_range_expression(self.string, self.i):
      return False
    start = self.i
    if self.string.startswith("..=", self.i):
      return Token(
        Token_type.symbol,
        RANGE_INCLUSIVE_SYMBOL_NAME,
        symbol(RANGE_INCLUSIVE_SYMBOL_NAME),
        start,
        start + len(RANGE_INCLUSIVE_SYMBOL_NAME),
        self.line_nr,
        self.indentation_level
      )
    elif self.string.startswith("..", self.i):
      return Token(
        Token_type.symbol,
        RANGE_EXCLUSIVE_SYMBOL_NAME,
        symbol(RANGE_EXCLUSIVE_SYMBOL_NAME),
        start,
        start + len(RANGE_EXCLUSIVE_SYMBOL_NAME),
        self.line_nr,
        self.indentation_level
      )
    raise SyntaxError("Range syntax failure, should not be here")
  
  def read_keyword(self):
    start = self.i
    i = self.i
    if not self.string.startswith(Token_type.keyword_begin, i):    
      return False
    # then read underlying symbol
    symbol_start = i + len(Token_type.keyword_begin)
    i = symbol_start
    symbolname = ""
    while i < len(self.string) and (Token_type.is_symbol_char(self.string[i])):
      if (opens_spread_expression(self.string, i)):
        break
      elif (opens_range_expression(self.string, i)):
        break
      elif self.string[i] == Token_type.escape_char: #and self.string[i+1] not in string.whitespace:
        i += 1
      symbolname = symbolname + self.string[i]
      i += 1
    if symbol_start == i:
      return False
    if i < len(self.string) and (self.string[i] in string.whitespace) and (self.string[i-1] == Token_type.escape_char):
      symbolname = symbolname[:-1]
      i -= 1
    
    return Token(Token_type.keyword, self.string[start:i], keyword(symbolname), start, i, self.line_nr, self.indentation_level)


  def read_date(self):
    start = self.i
    i = self.i
    year = 1970
    month = 1
    day = 1
    hour = 0
    minute = 0
    second = 0
    microsecond = 0
    timezone = datetime.timezone.utc
    max_timestamp_length = len("0000-00-00T00:00:00.000000+00:00")

    if not start + 10 <= len(self.string):
      return False
    
    yearstr = self.string[i:i+4]
    if not isNumbers(yearstr) or (self.string[i+4] != Token_type.dash):
      return False
    
    monthstr = self.string[i+5:i+7]
    if not isNumbers(monthstr) or (self.string[i+7] != Token_type.dash):
      return False
    
    daystr = self.string[i+8:i+10]
    if not isNumbers(daystr):
      return False
    i = i + 10

    year = int(yearstr.lstrip("0") or "0")
    month = int(monthstr.lstrip("0") or "0")
    day = int(daystr.lstrip("0") or "0")
    if (year == 0 
        or month == 0 
        or month > 12
        or day == 0
        or day > 31):
      raise SyntaxError(f"Invalid datetime at line {self.line_nr}, col {self.indentation_level}: {self.string[start:start+max_timestamp_length]}[...]")
    
    if not i < len(self.string) or self.string[i] != Token_type.date_time_separator:
      parsedDate = datetime.datetime(
        year= year,
        month= month,
        day= day,
        hour= hour,
        minute= minute,
        second= second,
        microsecond= microsecond,
        tzinfo=currentTimezone()
      )
      return Token(Token_type.datetime, self.string[start:i], parsedDate, start, i, self.line_nr, self.indentation_level)
    
    i += len(Token_type.date_time_separator)

    if not i + 5 <= len(self.string):
      raise SyntaxError(f"Invalid datetime at line {self.line_nr}, col {self.indentation_level}: {self.string[start:start+max_timestamp_length]}[...]")

    hourstr = self.string[i:i+2]
    if not isNumbers(hourstr) or (self.string[i+2] != Token_type.colon):
      raise SyntaxError(f"Invalid datetime at line {self.line_nr}, col {self.indentation_level}: {self.string[start:start+max_timestamp_length]}[...]")

    minutestr = self.string[i+3:i+5]
    if not isNumbers(minutestr):
      raise SyntaxError(f"Invalid datetime at line {self.line_nr}, col {self.indentation_level}: {self.string[start:start+max_timestamp_length]}[...]")
    
    i = i + 5
    hour = int(hourstr.lstrip("0") or "0")
    minute = int(minutestr.lstrip("0") or "0")
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
      raise SyntaxError(f"Invalid datetime at line {self.line_nr}, col {self.indentation_level}: {self.string[start:start+max_timestamp_length]}[...]")
    
    if not i < len(self.string) or self.string[i] not in [Token_type.colon, Token_type.date_time_utc_timezone, Token_type.plus, Token_type.minus]:
      parsedDate = datetime.datetime(
        year= year,
        month= month,
        day= day,
        hour= hour,
        minute= minute,
        second= second,
        microsecond= microsecond,
        tzinfo=currentTimezone()
      )
      return Token(Token_type.datetime, self.string[start:i], parsedDate, start, i, self.line_nr, self.indentation_level)

    if self.string[i] == Token_type.colon:
      if not i+3 <= len(self.string):
        parsedDate = datetime.datetime(
          year= year,
          month= month,
          day= day,
          hour= hour,
          minute= minute,
          second= second,
          microsecond= microsecond,
          tzinfo=currentTimezone()
        )
        return Token(Token_type.datetime, self.string[start:i], parsedDate, start, i, self.line_nr, self.indentation_level)

      i += 1
      secondstr = self.string[i+1:i+3]
      if not isNumbers(secondstr):
        # could be an indentation block
        parsedDate = datetime.datetime(
          year= year,
          month= month,
          day= day,
          hour= hour,
          minute= minute,
          second= second,
          microsecond= microsecond,
          tzinfo=currentTimezone()
        )
        return Token(Token_type.datetime, self.string[start:i], parsedDate, start, i, self.line_nr, self.indentation_level)
      
      i+=3
      second = int(secondstr.lstrip("0") or "0")
      if 0 <= second <= 59:
        raise SyntaxError(f"Invalid datetime at line {self.line_nr}, col {self.indentation_level}: {self.string[start:start+max_timestamp_length]}[...]")

      # TODO: implement microsecond

    if not i < len(self.string):
      parsedDate = datetime.datetime(
        year= year,
        month= month,
        day= day,
        hour= hour,
        minute= minute,
        second= second,
        microsecond= microsecond,
        tzinfo=currentTimezone()
      )
      return Token(Token_type.datetime, self.string[start:i], parsedDate, start, i, self.line_nr, self.indentation_level)

    if self.string[i] == Token_type.date_time_utc_timezone:
      parsedDate = datetime.datetime(
        year= year,
        month= month,
        day= day,
        hour= hour,
        minute= minute,
        second= second,
        microsecond= microsecond,
        tzinfo=datetime.timezone.utc
      )
      return Token(Token_type.datetime, self.string[start:i+1], parsedDate, start, i+1, self.line_nr, self.indentation_level)

    if self.string[i] in [Token_type.minus, Token_type.plus]:
      offsetdirection = 1 if self.string[i] == Token_type.plus else -1
      i += 1
      if not i <= len(self.string):
        raise SyntaxError(f"Invalid datetime at line {self.line_nr}, col {self.indentation_level}: {self.string[start:start+max_timestamp_length]}[...]")
      
      tzhourstr = self.string[i:i+2]
      if not isNumbers(tzhourstr) or (self.string[i+2] != Token_type.colon):
        raise SyntaxError(f"Invalid datetime at line {self.line_nr}, col {self.indentation_level}: {self.string[start:start+max_timestamp_length]}[...]")

      tzminutestr = self.string[i+3:i+5]
      if not isNumbers(tzminutestr):
        raise SyntaxError(f"Invalid datetime at line {self.line_nr}, col {self.indentation_level}: {self.string[start:start+max_timestamp_length]}[...]")

      i = i + 5
      tzhour = int(tzhourstr.lstrip("0") or "0")
      tzminute = int(tzminutestr.lstrip("0") or "0")
      if not (0 <= tzhour <= 23 and 0 <= tzminute <= 59):
        raise SyntaxError(f"Invalid datetime at line {self.line_nr}, col {self.indentation_level}: {self.string[start:start+max_timestamp_length]}[...]")
      timezone = datetime.timezone(offsetdirection * datetime.timedelta(hours=tzhour, minutes=tzminute))

    parsedDate = datetime.datetime(
      year= year,
      month= month,
      day= day,
      hour= hour,
      minute= minute,
      second= second,
      microsecond= microsecond,
      tzinfo=timezone
    )
    return Token(Token_type.datetime, self.string[start:i], parsedDate, start, i, self.line_nr, self.indentation_level)


  def read_symbol(self):
    start = self.i
    i = self.i
    symbolname = ""
    while i < len(self.string) and (Token_type.is_symbol_char(self.string[i])):
      if (opens_spread_expression(self.string, i)):
        break
      elif (opens_range_expression(self.string, i)):
        break
      elif self.string[i] == Token_type.escape_char: #and self.string[i+1] not in string.whitespace:
        i += 1
      symbolname = symbolname + self.string[i]
      i += 1
    if start == i:
      return False
    if i < len(self.string) and (self.string[i] in string.whitespace) and (self.string[i-1] == Token_type.escape_char):
      symbolname = symbolname[:-1]
      i -= 1
    
    return Token(Token_type.symbol, self.string[start:i], symbol(symbolname), start, i, self.line_nr, self.indentation_level)
  

  def read_string(self):
    if self.string[self.i] != Token_type.double_quote:
      return False
    start = self.i
    i = self.i
    parts = []
    i += 1
    while i < len(self.string) and (self.string[i] != Token_type.double_quote):
      if self.string[i] == Token_type.escape_char:
        i += 1
        if i >= len(self.string): parts.append(self.string[i-1])
        elif self.string[i] == "n": parts.append("\n")
        elif self.string[i] == "t": parts.append("\t")
        elif self.string[i] == "r": parts.append("\r")
        elif self.string[i] == "b": parts.append("\b")
        else: parts.append(self.string[i])
      else: parts.append(self.string[i])
      i += 1
    i += 1
    return Token(
      Token_type.string, 
      self.string[start:i], 
      ''.join(parts),
      #self.string[start+1:i-1], 
      start, 
      i, 
      self.line_nr, 
      self.indentation_level)

  def read_indentation_string(self):
    if (not self.string.startswith(Token_type.indentation_str_begin, self.i)
        or not self.string[self.i+len(Token_type.indentation_str_begin)] in " \r\n"):
      return False
    start = self.i
    i = self.i + len(Token_type.indentation_str_begin)
    indentation_level = self.indentation_level + len(Token_type.indentation_str_begin)
    while (i < len(self.string) and self.string[i] in " \r\n"):
      if self.string[i] == " ":
        indentation_level += 1
      else:
        indentation_level = 0
      i += 1
    begin_content = i
    line_begin = "\n" + (indentation_level * " ")

    parts = []
    while True:
      while (i < len(self.string) and (not self.string.startswith("\n", i))):
        if self.string.startswith(Token_type.escape_char, i):
          i += len(Token_type.escape_char)
          if (i >= len(self.string)): parts.append(Token_type.escape_char)
          elif self.string[i] == "n": parts.append("\n")
          elif self.string[i] == "t": parts.append("\t")
          elif self.string[i] == "r": parts.append("\r")
          elif self.string[i] == "b": parts.append("\b")
          else: parts.append(self.string[i])
        else: parts.append(self.string[i])
        i += 1
      if (i >= len(self.string)):
        break
      if (not self.string.startswith(line_begin, i)):
        next_newline = self.string.find("\n", i+1) # skip first \n
        if (next_newline == -1):
          break
        if self.string[i+1:next_newline].strip() != "":
          break
        i = next_newline
      else:
        i += len(line_begin)
      parts.append("\n")
    return Token(
      Token_type.string,
      self.string[start:i],
      "".join(parts),
      start,
      i,
      self.line_nr,
      self.indentation_level
    )
  
  def read_integer(self):
    start = self.i
    i = self.i
    if i+2 < len(self.string) and self.string[i:i+2] == "0x":
      i += 2
      while i < len(self.string) and (self.string[i] in string.digits or self.string[i] in "ABCDEFabcdef"):
        i += 1
      return Token(Token_type.integer, self.string[start:i], int(self.string[start:i], 0), start, i, self.line_nr, self.indentation_level)

    if self.string[i] == "-":
      i += 1
    while i < len(self.string) and (self.string[i] in string.digits):
      i += 1
    if start == i or (self.string[start] == "-" and start == i - 1):
      return False
    if (i < len(self.string) and 
        not opens_spread_expression(self.string, i) and 
        not opens_range_expression(self.string, i) and 
        Token_type.is_symbol_char(self.string[i])):
      return False
    return Token(Token_type.integer, self.string[start:i], int(self.string[start:i]), start, i, self.line_nr, self.indentation_level)

  def read_float(self):
    def read_exponent(self, i):
      if len(self.string) <= i:
        return False
      if self.string[i].lower() != "e":
        return False
      i += 1
      if self.string[i] == "-":
        i += 1
      start_exponent = i
      while i < len(self.string) and (self.string[i] in string.digits):
        i += 1
      if start_exponent == i:
        print("Float missing an exponent:", i)
        exit(1)
      if Token_type.is_symbol_char(self.string[i]):
        return False
      return i

    start = self.i
    i = self.i

    if self.string[i] == "-":
      i += 1
    while i < len(self.string) and (self.string[i] in string.digits):
      i += 1
    if i == start:
      return False
    if new_i := read_exponent(self,i):
      return Token(Token_type.float, self.string[start:new_i], float(self.string[start:new_i]), start, new_i, self.line_nr, self.indentation_level)
    if i >= len(self.string) or self.string[i] != Token_type.dot:
      return False
    i += 1
    start_decimals = i
    while i < len(self.string) and (self.string[i] in string.digits):
      i += 1
    if start_decimals == i:
      return False
    if new_i := read_exponent(self,i):
      return Token(Token_type.float, self.string[start:new_i], float(self.string[start:new_i]), start, new_i, self.line_nr, self.indentation_level)
    return Token(Token_type.float, self.string[start:i], float(self.string[start:i]), start, i, self.line_nr, self.indentation_level)
