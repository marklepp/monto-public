import dataclasses
import traceback
import sys
import os

from monto_core import Environment
import preprocessor_v2 as ppv2
import re
from typing import List, Union, Tuple, Callable
from monto import Monto_parser, Monto_lexer, Monto_session, Monto_value, Monto_type, Clean_Ast, List_type, symbol

def gen_lines(string:str, start: int = 0, skip_n: int = 0):
  while True:
    next_newline = string.find("\n", start)
    if next_newline == -1:
      yield string[start:] 
      break
    yield string[start:next_newline+1]
    start = next_newline + 1

PREPROCESSOR_MODULE_SYMBOL_NAME = "preprocessor"
PREPROCESSOR_OUTPUT_SYMBOL = symbol("output")
SOURCE_INDENTATION_SYMBOL = symbol("source-indentation")
SOURCE_INDENTATION_CONTENT_SYMBOL = symbol("source-indentation-content")
OUTPUT_INDENTATION_SYMBOL = symbol("output-indentation")
OUTPUT_INDENTATION_CONTENT_SYMBOL = symbol("output-indentation-content")

class Monto_preprocessor:
  def __init__(self, file_directory: str, escape_string: str = "\\"):
    self.session = Monto_session(file_directory)
    self.init_monto_session()
    self.extension_handlers = []
    self.escape_string = escape_string
  
  def init_monto_session(self):
    self.preprocessor_env = Environment()
    self.session.register_module(PREPROCESSOR_MODULE_SYMBOL_NAME, self.preprocessor_env)
    self.session.run_str("load-module " + PREPROCESSOR_MODULE_SYMBOL_NAME)
    self.set_vars_for_preprocessor(source_indentation_content="", output_indentation_content="")

  def set_vars_for_preprocessor(self, source_indentation_content, output_indentation_content):
    self.preprocessor_env.set_in_current(SOURCE_INDENTATION_SYMBOL,         Monto_value.from_python(len(source_indentation_content)))
    self.preprocessor_env.set_in_current(SOURCE_INDENTATION_CONTENT_SYMBOL, Monto_value.from_python(source_indentation_content))
    self.preprocessor_env.set_in_current(OUTPUT_INDENTATION_SYMBOL,         Monto_value.from_python(len(output_indentation_content)))
    self.preprocessor_env.set_in_current(OUTPUT_INDENTATION_CONTENT_SYMBOL, Monto_value.from_python(output_indentation_content))

  def preprocess_content(self, source_string: str):
    handlers = []
    handlers.append(self.contentHandler(self.escape_string + "def", self.definition, should_run_ast=True))
    handlers.append(self.contentHandler(self.escape_string + "defmac", self.macro_definition, should_run_ast=True))
    
    # even though these are skipped, we need to specify them to skip inner content
    handlers.append(self.contentHandler(self.escape_string + "(", self.normal_use, should_run_ast=False))
    handlers.append(self.contentHandler(self.escape_string + ":", self.call_block_use, should_run_ast=False))
    handlers.append(self.contentHandler(self.escape_string + "{", self.source_use, should_run_ast=False))
    handlers.append(self.contentHandler(self.escape_string + "[", self.normal_later_use, should_run_ast=False))
    # hoist definitions
    ignore = ppv2.preprocessContent(source_string, handlers)

    # run the whole file with definitions already in context
    handlers = []
    handlers.append(self.contentHandler(self.escape_string + "def", self.definition, should_run_ast=False))
    handlers.append(self.contentHandler(self.escape_string + "defmac", self.macro_definition, should_run_ast=False))

    handlers.append(self.contentHandler(self.escape_string + "(", self.normal_use, should_run_ast=True))
    handlers.append(self.contentHandler(self.escape_string + ":", self.call_block_use, should_run_ast=True))
    handlers.append(self.contentHandler(self.escape_string + "{", self.source_use, should_run_ast=True))
    handlers.append(self.contentHandler(self.escape_string + "[", self.normal_later_use, should_run_ast=False))

    first_cycle_result = ppv2.preprocessContent(source_string, handlers)

    handlers = []
    handlers.append(self.contentHandler(self.escape_string + "[", self.normal_later_use, should_run_ast=True))

    result = ppv2.preprocessContent(first_cycle_result.new_content, handlers)

    return ppv2.PreprocessorResult(new_source=first_cycle_result.new_source, did_modify_source=first_cycle_result.did_modify_source, new_content=result.new_content)

  def contentHandler(self, starter, func: Callable[[Monto_session, str, ppv2.Location, bool], ppv2.Handler_result], should_run_ast: bool = True):
    def handlerFn(full_string: str, string: str, loc: ppv2.Location, output_so_far: bytearray) -> ppv2.Handler_result:
      output_from_monto = []
      try:
        source_indentation = full_string[loc.char-loc.column:loc.char]
        last_newline = output_so_far.rfind(b'\n')
        output_indentation = source_indentation
        if last_newline != 1:
          output_indentation = output_so_far[last_newline+1:].decode("utf-8")

        def monto_current_pass_output(*xs):
          nonlocal output_from_monto
          for item in map(str, xs):
            output_from_monto.append(item)
          return xs[-1] if len(xs) > 0 else None

        self.preprocessor_env.set_in_current(PREPROCESSOR_OUTPUT_SYMBOL, Monto_value(Monto_type.function, monto_current_pass_output))
        self.set_vars_for_preprocessor(source_indentation_content= source_indentation, output_indentation_content=output_indentation)
        handler_result = func(self.session, full_string, string, loc, should_run_ast)

        if handler_result.content is None and len(output_from_monto) == 0:
          return handler_result

        if handler_result.content is not None:
          output_from_monto.append(handler_result.content)
        
        handler_result.content = "".join(output_from_monto)
        return handler_result

      except Exception as ex:
        traceback.print_exc()
        print(ex)

      return ppv2.Handler_result(
        action_type=ppv2.Action_type.failed_to_recognize_input,
        source=string,
        content=None,
        start_location=loc,
        end_location=None,
        whitespace_handling=ppv2.Whitespace_handling.leave_whitespace,
        indentation_handling=ppv2.Indentation_handling.leave_indentation
      )
    return ppv2.Handler(starter, handlerFn)


  def extensionContentHandlerDeco(self, starter):
    def wrapperWrapper( func: Callable[[Monto_session, str, ppv2.Location], ppv2.Handler_result]):
      nonlocal self
      handler = self.contentHandler(starter, func)
      self.extension_handlers.append(handler)
    return wrapperWrapper

  def definition(self, session: Monto_session, full_source:str, source:str, start_loc:ppv2.Location, should_run_ast: bool):
    # keep length from start_loc.column the same
    cleaned_input = "".join([(start_loc.column + len(self.escape_string)) * " ","def", source[3 + len(self.escape_string):]])
    lines: List[str] = []
    for line in gen_lines(cleaned_input):
      if len(lines) == 0:
        lines.append(line)
        continue
      if len(line.strip()) == 0:
        lines.append(line)
        continue
      indentation = "".join(ppv2.NonemptyRegexSearch("^( *)", line).groups())
      if len(indentation) <= start_loc.column:
        if len(indentation) == start_loc.column:
          lines.append(indentation)
        break
      lines.append(line)
    
    monto_source = "".join(lines)
    end_loc = start_loc.addLen(len(monto_source[start_loc.column:]))

    ast = Monto_parser(Monto_lexer(monto_source)).parse_top_level()
    if should_run_ast:
      print(ast)
      session.run_ast(ast)

    return ppv2.Handler_result(
      action_type=ppv2.Action_type.remove,
      source=full_source[start_loc.char:end_loc.char],
      content=None,
      start_location=start_loc,
      end_location=end_loc,
      whitespace_handling=ppv2.Whitespace_handling.compress_whitespace_around,
      indentation_handling=ppv2.Indentation_handling.leave_indentation
    )

  def macro_definition(self, session: Monto_session, full_source:str, source:str, start_loc:ppv2.Location, should_run_ast: bool):
    # keep length from start_loc.column the same
    cleaned_input = "".join([(start_loc.column + len(self.escape_string)) * " ","defmac", source[6 + len(self.escape_string):]])
    lines: List[str] = []
    for line in gen_lines(cleaned_input):
      if len(lines) == 0:
        lines.append(line)
        continue
      if len(line.strip()) == 0:
        lines.append(line)
        continue
      indentation = "".join(ppv2.NonemptyRegexSearch("^( *)", line).groups())
      if len(indentation) <= start_loc.column:
        if len(indentation) == start_loc.column:
          lines.append(indentation)
        break
      lines.append(line)
    
    monto_source = "".join(lines)
    end_loc = start_loc.addLen(len(monto_source[start_loc.column:]))

    ast = Monto_parser(Monto_lexer(monto_source)).parse_top_level()
    if should_run_ast:
      print(ast)
      session.run_ast(ast)

    return ppv2.Handler_result(
      action_type=ppv2.Action_type.remove,
      source=full_source[start_loc.char:end_loc.char],
      content=None,
      start_location=start_loc,
      end_location=end_loc,
      whitespace_handling=ppv2.Whitespace_handling.compress_whitespace_around,
      indentation_handling=ppv2.Indentation_handling.leave_indentation
    )


  def normal_use(self, session: Monto_session, full_source:str, source:str, start_loc:ppv2.Location, should_run_ast: bool):
    parser = Monto_parser(Monto_lexer(source[len(self.escape_string):], last_indentation=start_loc.column+len(self.escape_string)))
    ast = parser.parse_expression()
    end_loc = start_loc.addLen(len(source[:parser.lexer.i+len(self.escape_string)]))

    strvalue = ""
    if should_run_ast:
      value = session.run_ast(ast)
      strvalue = ""
      if (value is not None 
          and not(isinstance(value, Monto_value) 
                  and value.type in [Monto_type.function, Monto_type.runtimemacro])):
        strvalue = str(value)

    return ppv2.Handler_result(
      action_type=ppv2.Action_type.replace_with_content if should_run_ast else ppv2.Action_type.leave_source,
      source=full_source[start_loc.char:end_loc.char],
      content=strvalue,
      start_location=start_loc,
      end_location=end_loc,
      whitespace_handling=ppv2.Whitespace_handling.leave_whitespace,
      indentation_handling=ppv2.Indentation_handling.leave_indentation
    )

  def normal_later_use(self, session: Monto_session, full_source:str, source:str, start_loc:ppv2.Location, should_run_ast: bool):
    parser = Monto_parser(Monto_lexer(source[len(self.escape_string):], last_indentation=start_loc.column+len(self.escape_string)))
    ast = parser.parse_expression()
    end_loc = start_loc.addLen(len(source[:parser.lexer.i+len(self.escape_string)]))
    clean_ast = Clean_Ast.from_Ast(ast)
    clean_ast.type = List_type.call

    strvalue = ""
    if should_run_ast:
      value = session.run_ast(clean_ast)
      strvalue = ""
      if (value is not None 
          and not(isinstance(value, Monto_value) 
                  and value.type in [Monto_type.function, Monto_type.runtimemacro])):
        strvalue = str(value)

    return ppv2.Handler_result(
      action_type=ppv2.Action_type.replace_with_content if should_run_ast else ppv2.Action_type.leave_source,
      source=full_source[start_loc.char:end_loc.char],
      content=strvalue,
      start_location=start_loc,
      end_location=end_loc,
      whitespace_handling=ppv2.Whitespace_handling.leave_whitespace,
      indentation_handling=ppv2.Indentation_handling.leave_indentation
    )

  def source_use(self, session: Monto_session, full_source:str, source:str, start_loc:ppv2.Location, should_run_ast: bool):
    parser = Monto_parser(Monto_lexer(source[len(self.escape_string):], last_indentation=start_loc.column+len(self.escape_string)))
    ast = parser.parse_expression()
    end_loc = start_loc.addLen(len(source[:parser.lexer.i+len(self.escape_string)]))

    strvalue = ""
    if should_run_ast:
      value = session.run_ast(ast)
      strvalue = ""
      if (value is not None 
          and not(isinstance(value, Monto_value) 
                  and value.type in [Monto_type.function, Monto_type.runtimemacro])):
        strvalue = str(value)

    return ppv2.Handler_result(
      action_type=ppv2.Action_type.replace_in_source_file if should_run_ast else ppv2.Action_type.leave_source,
      source=full_source[start_loc.char:end_loc.char],
      content=strvalue,
      start_location=start_loc,
      end_location=end_loc,
      whitespace_handling=ppv2.Whitespace_handling.leave_whitespace,
      indentation_handling=ppv2.Indentation_handling.leave_indentation
    )

  def call_block_use(self, session: Monto_session, full_source:str, source:str, start_loc:ppv2.Location, should_run_ast: bool):
    # keep length from start_loc.column the same
    parser = Monto_parser(Monto_lexer(source[len(self.escape_string):], last_indentation=start_loc.column+len(self.escape_string)))
    ast = parser.parse_expression()
    if ast is not None:
      ast.inside_out()
      ast.content[0] = Monto_value.from_python(symbol("progn"))

    # parse backwards to the closest newline to take as the end location
    last_newline = -1
    lastline_has_content = False
    last_newline = full_source.rfind("\n",0, start_loc.char + len(self.escape_string) + parser.lexer.i)
    if (len(full_source) == start_loc.char + len(self.escape_string) + parser.lexer.i and 
        len(full_source[last_newline:start_loc.char + len(self.escape_string) + parser.lexer.i].strip()) != 0):
      lastline_has_content = True
    one_before = full_source.rfind("\n", 0, last_newline)
    while last_newline != -1 and one_before != -1 and start_loc.char < last_newline and len(full_source[one_before:last_newline].strip()) == 0:
      last_newline = one_before          
      one_before = full_source.rfind("\n", 0, last_newline)
    end_char = 0
    if (last_newline != -1 and last_newline != full_source.rfind("\n",0, start_loc.char + len(self.escape_string))):
      if lastline_has_content:
        end_char = start_loc.char + len(self.escape_string) + parser.lexer.i
      else:
        end_char = last_newline
    else:
      end_char = start_loc.char + len(self.escape_string) + parser.lexer.i

    end_loc = start_loc.linemap.getLocation(end_char)

    strvalue = ""
    if should_run_ast:
      value = session.run_ast(ast)
      strvalue = ""
      if (value is not None 
          and not(isinstance(value, Monto_value) 
                  and value.type in [Monto_type.function, Monto_type.runtimemacro])):
        strvalue = str(value)

    return ppv2.Handler_result(
      action_type=ppv2.Action_type.replace_with_content if should_run_ast else ppv2.Action_type.leave_source,
      source=full_source[start_loc.char:end_loc.char],
      content=strvalue,
      start_location=start_loc,
      end_location=end_loc,
      whitespace_handling=ppv2.Whitespace_handling.leave_whitespace,
      indentation_handling=ppv2.Indentation_handling.leave_indentation
    )

@dataclasses.dataclass
class ReadFileResult:
  content: str
  content_with_standard_newlines: str

def read_file_to_str(file_absolute_path: str) -> None | ReadFileResult:
  content = None
  content_with_standard_newlines = None
  try:
    with open(file_absolute_path, "r", encoding="utf8") as file:
      content = file.read()
      content_with_standard_newlines = content.replace("\r\n", "\n").replace("\r", "\n")
  except Exception as ex:
    traceback.print_exc()
    print(ex)
  if content is None:
    return None
  return ReadFileResult(content, content_with_standard_newlines)


def preprocess_file(inputfile_absolute_path: str):
  inputfile = inputfile_absolute_path
  montofile, extension = os.path.splitext(inputfile)
  output_path, ignored_monto_path_ext = os.path.splitext(montofile)
  if ignored_monto_path_ext != ".monto":
    output_path = montofile + "_pp" + extension
  else:
    output_path = output_path + extension

  working_directory = os.path.dirname(inputfile)
  os.chdir(working_directory)

  preprocessor = Monto_preprocessor(file_directory=working_directory, escape_string="\\")
  inputResult = read_file_to_str(inputfile)
  if inputResult is None:
    raise Exception(f"Could not read input file \"{inputfile}\"")
  
  result = preprocessor.preprocess_content(inputResult.content_with_standard_newlines)
  
  print("\n\nWriting output")
  with open(output_path, "w", encoding="utf8") as output_file:
    output_file.write(result.new_content)
  
  if result.did_modify_source and result.new_source != "":
    print("Writing new source")
    try:
      with open(inputfile, "w", encoding="utf8") as new_source_file:
        new_source_file.write(result.new_source)
    except Exception as ex:
      print("Error in source replacement, rewriting previous content")
      print(ex)
      with open(inputfile, "w", encoding="utf8") as sourcefile:
        sourcefile.writelines(inputResult.content)



if __name__ == "__main__":
  
  # argv[1] == input file path. 
  # If the name is in the format whatever.monto.ext, output will be put in whatever.ext
  args = sys.argv[1:]
  if len(args) == 0:
    print(f"Missing the source file path! The first argument should be the input file.")
    print(f"  If the path is in the format whatever.monto.ext, output will be put in whatever.ext")
    exit(1)
    
  inputfile = os.path.abspath(args[0])
  preprocess_file(inputfile_absolute_path=inputfile)
