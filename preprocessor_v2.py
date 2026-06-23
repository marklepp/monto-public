import dataclasses
from enum import Enum, auto
from typing import List, Union, Tuple, Callable
from itertools import chain
import re
from bisect import bisect_right
import traceback


def remove_first_indentation(content:str):
  lines = content.split("\n")
  for i, line in enumerate(lines):
    no_indent = line.lstrip()
    if len(no_indent) != 0:
      lines[i] = no_indent
      break
  return "\n".join(lines)

def remove_each_indentation(content:str):
  return "\n".join(map(lambda x: x.lstrip(), content.split("\n")))

def add_indentation_to_each_but_first_and_empty_lines(indentation_count:int, content:str):
  lines = content.split("\n")
  return "\n".join(
    chain([lines[0]], 
          map(lambda x: x if len(x.lstrip()) == 0 else (" " * indentation_count) + x, 
              lines[1:]))
  )

def add_indentation_to_each_but_empty_lines(indentation_count:int, content:str):
  lines = content.split("\n")
  return "\n".join(
    map(lambda x: x if len(x.lstrip()) == 0 else (" " * indentation_count) + x, 
        lines)
  )

def indent_each_but_first_line_with_a_prefix(prefix:str, content:str):
  lines = content.split("\n")
  return "\n".join(
    chain([lines[0]], 
          map(lambda x: f"{prefix}{x}", 
              lines[1:]))
  )

def indent_each_but_first_and_empty_lines_with_a_prefix(prefix:str, content:str):
  lines = content.split("\n")
  return "\n".join(
    chain([lines[0]], 
          map(lambda x: x if len(x.lstrip()) == 0 else f"{prefix}{x}", 
              lines[1:]))
  )

class NonemptyRegexSearch:
  def __init__(self, pattern, string):
    self.__regex = re.search(pattern, string)
  def start(self):
    if self.__regex is None:
      return -1
    return self.__regex.start()
  def end(self):
    if self.__regex is None:
      return -1
    return self.__regex.end()
  def groups(self):
    if self.__regex is None:
      return []
    return list(map(lambda x: '' if x is None else x, self.__regex.groups()))

class Action_type(Enum):
  failed_to_recognize_input = auto()
  leave_source = auto()
  remove = auto()
  leave_source_add_content = auto()
  replace_with_content = auto()
  replace_in_source_file = auto()

class Whitespace_handling(Enum):
  leave_whitespace = auto()
  compress_whitespace_around = auto()
  compress_whitespace_before = auto()
  compress_whitespace_after = auto()

class Indentation_handling(Enum):
  leave_indentation = auto()
  remove_indentation_from_first_line = auto()
  remove_indentation_from_each_line = auto()
  add_indentation_based_on_callsite = auto()
  add_indentation_based_on_callsite_and_first_line = auto()
  copy_content_before_first_line_to_every_line = auto()
  copy_content_before_first_line_to_all_but_empty_lines = auto()

class Location:
  def __init__(self, linemap: "LineMap", line: int, column: int, char: int) -> None:
    self.linemap = linemap
    self.line = line
    self.column = column
    self.char = char

  def __str__(self) -> str:
    return "line: " + str(self.line) + ", col: " + str(self.column)
  
  def addLen(self, length: int):
    return self.linemap.getLocation(self.char+length)
  
  
LINE_BEGIN_MARKER = "|"

class LineMap:
  def __init__(self, inputstr = ""):
    self.inputString = ""
    self.lineIndices = []
    self.end_i = 0
    self.appendStr(inputstr)
  
  def appendStr(self, more_input = ""):
    self.inputString += more_input
    lines = more_input.split("\n")
    for i in range(len(lines)-1):
      lines[i] = lines[i] + "\n"
    i = self.end_i
    if len(self.lineIndices) > 0:
      self.end_i = self.lineIndices[-1] + len(lines[0])
      i += len(lines[0])
      lines = lines[1:]
    
    for line in lines:
      self.lineIndices.append(i)
      i += len(line)
    
    self.end_i = i
    return self

  def getLocation(self, indexToStr = 0):
    if (indexToStr < 0) :
      raise TypeError("index must be non-negative")
    
    if indexToStr > self.end_i:
      indexToStr = self.end_i
    
    lineIndex = bisect_right(self.lineIndices, indexToStr) - 1
    line_begin = self.lineIndices[lineIndex]
    line_end = self.end_i if lineIndex + 1 >= len(self.lineIndices) else self.lineIndices[lineIndex + 1]
    column = indexToStr - line_begin
    return Location(self, lineIndex, column, indexToStr)
  
  def getMaxLineIndex(self):
    return len(self.lineIndices)
  
  def getLine(self, lineIndex = None):
    if (lineIndex == None or lineIndex < 0) :
      raise TypeError("index must be non-negative")
    
    start = self.lineIndices[lineIndex]
    end = self.end_i if lineIndex + 1 >= len(self.lineIndices) else self.lineIndices[lineIndex + 1]
    return self.inputString[start:end]
  
  def strLineWithLineNr(self, lineIndex) :
    lineNrLength = len(str(self.getMaxLineIndex()))
    lineNr = str(lineIndex)
    return "".join([lineNr, " " * (lineNrLength - len(lineNr)), LINE_BEGIN_MARKER, " ", self.getLine(lineIndex)])

class Handler_result:
  def __init__(self, 
               action_type: Action_type, 
               source:str, 
               content: Union[str, None], 
               start_location: Location, 
               end_location: Location,
               whitespace_handling: Whitespace_handling = Whitespace_handling.leave_whitespace,
               indentation_handling: Indentation_handling = Indentation_handling.leave_indentation,
               handle_later: Union[Callable[["Handler_result"], "Handler_result"], None] = None) -> None:
    self.action_type = action_type
    self.source = source
    self.content = content
    self.start_location = start_location
    self.end_location = end_location
    self.whitespace_handling = whitespace_handling
    self.indentation_handling = indentation_handling
    self.handle_later = handle_later

class Handler:
  def __init__(self, starter: str, handler: Callable[[str, str, Location, bytearray], Handler_result]):
    self.starter = starter
    self.handle = handler

class WhitespaceDirtyContent:
  def __init__(self, content: str, whitespace_handling_type: Whitespace_handling, indentation_handling: Indentation_handling) -> None:
    self.content = content
    self.whitespace_handling = whitespace_handling_type
    self.indentation_handling = indentation_handling

def plain_text(content: str, start_location: Location, end_location: Location):
  return Handler_result(
    Action_type.leave_source, 
    content[start_location.char:end_location.char], 
    None, 
    start_location,
    end_location,
    whitespace_handling=Whitespace_handling.leave_whitespace,
    indentation_handling=Indentation_handling.leave_indentation,
  )


def getWhitespaceDirtyContent(preprocessor_token: Handler_result):
  whitespace_dirty_content = []
  if preprocessor_token.action_type == Action_type.leave_source:
    whitespace_dirty_content.append(WhitespaceDirtyContent(preprocessor_token.source, preprocessor_token.whitespace_handling, preprocessor_token.indentation_handling))
  elif preprocessor_token.action_type == Action_type.leave_source_add_content:
    whitespace_dirty_content.append(WhitespaceDirtyContent(preprocessor_token.source, preprocessor_token.whitespace_handling, Indentation_handling.leave_indentation))
    whitespace_dirty_content.append(WhitespaceDirtyContent(preprocessor_token.content, preprocessor_token.whitespace_handling, preprocessor_token.indentation_handling))
  elif preprocessor_token.action_type == Action_type.remove:
    whitespace_dirty_content.append(WhitespaceDirtyContent("", preprocessor_token.whitespace_handling, preprocessor_token.indentation_handling))
  elif preprocessor_token.action_type == Action_type.replace_in_source_file:
    whitespace_dirty_content.append(WhitespaceDirtyContent(preprocessor_token.content, preprocessor_token.whitespace_handling, preprocessor_token.indentation_handling))
  elif preprocessor_token.action_type == Action_type.replace_with_content:
    whitespace_dirty_content.append(WhitespaceDirtyContent(preprocessor_token.content, preprocessor_token.whitespace_handling, preprocessor_token.indentation_handling))
  else:
    raise Exception(f"Unhandled preprocessor Action_type: {preprocessor_token.action_type}")
  return whitespace_dirty_content

def printDeprecationWarning(ws_token: WhitespaceDirtyContent, indentation=True):
  if indentation:
    print(f"Warning: {ws_token.indentation_handling} is deprecated and not quaranteed to work correctly. The feature is from an old implementation.")
  else:
    print(f"Warning: {ws_token.whitespace_handling} is deprecated and not quaranteed to work correctly. The feature is from an old implementation.")

def outputFinalContent(whitespace_dirty_content:List[WhitespaceDirtyContent], final_content:bytearray):
  i = 0
  while i < len(whitespace_dirty_content):
    ws_token = whitespace_dirty_content[i]
    last_newline = final_content.rfind(b'\n')
    if ws_token.whitespace_handling == Whitespace_handling.leave_whitespace:
      if ws_token.indentation_handling == Indentation_handling.leave_indentation:
        final_content.extend(ws_token.content.encode("utf-8"))

      elif ws_token.indentation_handling == Indentation_handling.remove_indentation_from_first_line:
        printDeprecationWarning(ws_token)
        if last_newline == -1:
          final_content.extend(remove_first_indentation(ws_token.content).encode("utf-8"))
        else:
          final_content[last_newline+1:] = remove_first_indentation(
              final_content[last_newline+1:].decode("utf-8") + ws_token.content
            ).encode("utf-8")
      elif ws_token.indentation_handling == Indentation_handling.remove_indentation_from_each_line:
        printDeprecationWarning(ws_token)
        if last_newline == -1:
          final_content.extend(remove_each_indentation(ws_token.content).encode("utf-8"))
        else:
          final_content[last_newline+1:] = remove_each_indentation(
              final_content[last_newline+1:].decode("utf-8") + ws_token.content
            ).encode("utf-8")
          
      elif ws_token.indentation_handling == Indentation_handling.add_indentation_based_on_callsite:
        printDeprecationWarning(ws_token)
        if last_newline == -1:
          final_content.extend(
            add_indentation_to_each_but_first_and_empty_lines(
              len(final_content.decode("utf-8")),
              ws_token.content
            ).encode("utf-8")
          )
        else:
          final_content.extend(
            add_indentation_to_each_but_first_and_empty_lines(
              len(final_content[last_newline+1:].decode("utf-8")),
              ws_token.content
            ).encode("utf-8")
          )
      
      elif ws_token.indentation_handling == Indentation_handling.add_indentation_based_on_callsite_and_first_line:
        printDeprecationWarning(ws_token)
        first_indentation_length = len(ws_token.content)-len(remove_first_indentation(ws_token.content))
        if last_newline == -1:
          final_content.extend(
            add_indentation_to_each_but_first_and_empty_lines(
              len(final_content.decode("utf-8")) + first_indentation_length,
              ws_token.content
            ).encode("utf-8")
          )
        else:
          final_content.extend(
            add_indentation_to_each_but_first_and_empty_lines(
              len(final_content[last_newline+1:].decode("utf-8")) + first_indentation_length,
              ws_token.content
            ).encode("utf-8")
          )
      elif ws_token.indentation_handling == Indentation_handling.copy_content_before_first_line_to_every_line:
        printDeprecationWarning(ws_token)
        if last_newline == -1:
          final_content.extend(
            indent_each_but_first_line_with_a_prefix(
              final_content.decode("utf-8"),
              ws_token.content
            ).encode("utf-8")
          )
        else:
          final_content.extend(
            indent_each_but_first_line_with_a_prefix(
              final_content[last_newline+1:].decode("utf-8"),
              ws_token.content
            ).encode("utf-8")
          )
      elif ws_token.indentation_handling == Indentation_handling.copy_content_before_first_line_to_all_but_empty_lines:
        printDeprecationWarning(ws_token)
        if last_newline == -1:
          final_content.extend(
            indent_each_but_first_and_empty_lines_with_a_prefix(
              final_content.decode("utf-8"),
              ws_token.content
            ).encode("utf-8")
          )
        else:
          final_content.extend(
            indent_each_but_first_and_empty_lines_with_a_prefix(
              final_content[last_newline+1:].decode("utf-8"),
              ws_token.content
            ).encode("utf-8")
          )
      else:
        raise Exception("Indentation handling not correct")

    elif ws_token.whitespace_handling in [Whitespace_handling.compress_whitespace_before, Whitespace_handling.compress_whitespace_around]:
      ending_whitespace_match = NonemptyRegexSearch(b'((?:\r?\n|[^\\S\r\n])*)$', final_content)
      ws_start_i = ending_whitespace_match.start()
      ending_whitespace = b''.join(ending_whitespace_match.groups()).decode("utf-8")

      last_newline_before_ws = final_content.rfind(b'\n')

      if ws_token.indentation_handling == Indentation_handling.leave_indentation:
        ending_whitespace = ''.join(chain(NonemptyRegexSearch("(\r?\n)?[^\\S\r\n]*(\r?\n)?[^\\S\r\n]*$", ending_whitespace).groups(),
                                          NonemptyRegexSearch("([^\\S\r\n]*)$", ending_whitespace).groups()))

        final_content[ws_start_i:] = (ending_whitespace + ws_token.content).encode("utf-8")
      elif ws_token.indentation_handling == Indentation_handling.remove_indentation_from_first_line:
        printDeprecationWarning(ws_token)
        beginning_whitespace_match = NonemptyRegexSearch("^((?:\r?\n|[^\\S\r\n])*)", ws_token.content)
        beginning_whitespace = ''.join(beginning_whitespace_match.groups())
        ws_end_i = beginning_whitespace_match.end()

        whitespace = ending_whitespace + beginning_whitespace

        if whitespace.find("\n") != -1:
          whitespace = "".join(NonemptyRegexSearch("(\r?\n)?[^\\S\r\n]*(\r?\n)[^\\S\r\n]*$", whitespace).groups())
        elif ws_start_i == 0 or len(whitespace) == 0:
          whitespace = ""
        else:
          whitespace = " "

        final_content[ws_start_i:] = (whitespace + ws_token.content[ws_end_i:]).encode("utf-8")

      elif ws_token.indentation_handling == Indentation_handling.remove_indentation_from_each_line:
        printDeprecationWarning(ws_token)
        beginning_whitespace_match = NonemptyRegexSearch("^((?:\r?\n|[^\\S\r\n])*)", ws_token.content)
        beginning_whitespace = ''.join(beginning_whitespace_match.groups())
        ws_end_i = beginning_whitespace_match.end()

        whitespace = ending_whitespace + beginning_whitespace

        if whitespace.find("\n") != -1:
          whitespace = "".join(NonemptyRegexSearch("(\r?\n)?[^\\S\r\n]*(\r?\n)[^\\S\r\n]*$", whitespace).groups())
        elif ws_start_i == 0 or len(whitespace) == 0:
          whitespace = ""
        else:
          whitespace = " "

        final_content[ws_start_i:] = (whitespace + remove_each_indentation(ws_token.content[ws_end_i:])).encode("utf-8")
        
      elif ws_token.indentation_handling == Indentation_handling.add_indentation_based_on_callsite:
        printDeprecationWarning(ws_token)
        ending_whitespace = ''.join(chain(NonemptyRegexSearch("(\r?\n)?[^\\S\r\n]*(\r?\n)?[^\\S\r\n]*$", ending_whitespace).groups(),
                                          NonemptyRegexSearch("([^\\S\r\n]*)$", ending_whitespace).groups()))
        if ending_whitespace.find("\n") != -1:
          column = len(ending_whitespace) - (ending_whitespace.rfind("\n") + 1)
          final_content[ws_start_i:] = (
              ending_whitespace + add_indentation_to_each_but_empty_lines(column, ws_token.content)
            ).encode("utf-8")
        else:
          column = (len(ending_whitespace) + ws_start_i) - (last_newline_before_ws + 1)
          final_content[ws_start_i:] = (
              ending_whitespace + add_indentation_to_each_but_first_and_empty_lines(column, ws_token.content)
            ).encode("utf-8")
        
      elif ws_token.indentation_handling == Indentation_handling.add_indentation_based_on_callsite_and_first_line:
        printDeprecationWarning(ws_token)
        beginning_whitespace_match = NonemptyRegexSearch("^([^\\S\r\n]*)", ws_token.content)
        beginning_whitespace = ''.join(beginning_whitespace_match.groups())
        ws_end_i = beginning_whitespace_match.end()

        ending_whitespace = ''.join(chain(NonemptyRegexSearch("(\r?\n)?[^\\S\r\n]*(\r?\n)?[^\\S\r\n]*$", ending_whitespace).groups(),
                                          NonemptyRegexSearch("([^\\S\r\n]*)$", ending_whitespace).groups()))

        if ending_whitespace.find("\n") != -1:
          column = ws_end_i + len(ending_whitespace) - (ending_whitespace.rfind("\n") + 1)
          final_content[ws_start_i:] = (
              ending_whitespace + add_indentation_to_each_but_first_and_empty_lines(column, ws_token.content)
            ).encode("utf-8")
        else:
          column = (ws_end_i + len(ending_whitespace) + ws_start_i) - (last_newline_before_ws + 1)
          final_content[ws_start_i:] = (
              ending_whitespace + add_indentation_to_each_but_first_and_empty_lines(column, ws_token.content)
            ).encode("utf-8")

      elif ws_token.indentation_handling == Indentation_handling.copy_content_before_first_line_to_every_line:
        printDeprecationWarning(ws_token)
        ending_whitespace = ''.join(chain(NonemptyRegexSearch("(\r?\n)?[^\\S\r\n]*(\r?\n)?[^\\S\r\n]*$", ending_whitespace).groups(),
                                          NonemptyRegexSearch("([^\\S\r\n]*)$", ending_whitespace).groups()))
        if ending_whitespace.find("\n") != -1:
          column = len(ending_whitespace) - (ending_whitespace.rfind("\n") + 1)
          final_content[ws_start_i:] = (
              ending_whitespace + indent_each_but_first_line_with_a_prefix(ending_whitespace[ending_whitespace.rfind("\n") + 1:], ws_token.content)
            ).encode("utf-8")
        else:
          column = (len(ending_whitespace) + ws_start_i) - (last_newline_before_ws + 1)
          final_content[ws_start_i:] = (
              ending_whitespace + 
              indent_each_but_first_line_with_a_prefix(
                final_content[(last_newline_before_ws + 1):ws_start_i].decode("utf-8") + ending_whitespace, 
                ws_token.content
              )
            ).encode("utf-8")

      elif ws_token.indentation_handling == Indentation_handling.copy_content_before_first_line_to_all_but_empty_lines:
        printDeprecationWarning(ws_token)
        ending_whitespace = ''.join(chain(NonemptyRegexSearch("(\r?\n)?[^\\S\r\n]*(\r?\n)?[^\\S\r\n]*$", ending_whitespace).groups(),
                                          NonemptyRegexSearch("([^\\S\r\n]*)$", ending_whitespace).groups()))
        if ending_whitespace.find("\n") != -1:
          column = len(ending_whitespace) - (ending_whitespace.rfind("\n") + 1)
          final_content[ws_start_i:] = (
              ending_whitespace + 
              indent_each_but_first_and_empty_lines_with_a_prefix(
                ending_whitespace[ending_whitespace.rfind("\n") + 1:], 
                ws_token.content
              )
            ).encode("utf-8")
        else:
          column = (len(ending_whitespace) + ws_start_i) - (last_newline_before_ws + 1)
          final_content[ws_start_i:] = (
              ending_whitespace + 
              indent_each_but_first_and_empty_lines_with_a_prefix(
                final_content[(last_newline_before_ws + 1):ws_start_i].decode("utf-8") + ending_whitespace, 
                ws_token.content
              )
            ).encode("utf-8")

      if ws_token.whitespace_handling == Whitespace_handling.compress_whitespace_around:
        if i == (len(whitespace_dirty_content) - 1):
          whitespace_dirty_content.append(
            WhitespaceDirtyContent(
              "", 
              Whitespace_handling.compress_whitespace_before, 
              Indentation_handling.leave_indentation
            )
          )
        if whitespace_dirty_content[i+1].whitespace_handling == Whitespace_handling.leave_whitespace:
          whitespace_dirty_content[i+1].whitespace_handling = Whitespace_handling.compress_whitespace_before
        elif whitespace_dirty_content[i+1].whitespace_handling == Whitespace_handling.compress_whitespace_after:
          whitespace_dirty_content[i+1].whitespace_handling = Whitespace_handling.compress_whitespace_around
        elif whitespace_dirty_content[i+1].whitespace_handling in [
              Whitespace_handling.compress_whitespace_before,
              Whitespace_handling.compress_whitespace_around,
            ]:
          pass

    elif ws_token.whitespace_handling == Whitespace_handling.compress_whitespace_after:
      printDeprecationWarning(ws_token, indentation=False)
      ws_token.whitespace_handling = Whitespace_handling.leave_whitespace
      if i == (len(whitespace_dirty_content) - 1):
        whitespace_dirty_content.append(
          WhitespaceDirtyContent(
            "", 
            Whitespace_handling.compress_whitespace_before, 
            Indentation_handling.leave_indentation
          )
        )
      if whitespace_dirty_content[i+1].whitespace_handling == Whitespace_handling.leave_whitespace:
        whitespace_dirty_content[i+1].whitespace_handling = Whitespace_handling.compress_whitespace_before
      elif whitespace_dirty_content[i+1].whitespace_handling == Whitespace_handling.compress_whitespace_after:
        whitespace_dirty_content[i+1].whitespace_handling = Whitespace_handling.compress_whitespace_around
      elif whitespace_dirty_content[i+1].whitespace_handling in [
            Whitespace_handling.compress_whitespace_before,
            Whitespace_handling.compress_whitespace_around,
          ]:
        pass
      continue

    else:
      raise Exception("Whitespace handling not correct")
    i += 1


def preprocessContent(source: str, starterTokens: List[Handler]):
  empty_set = set()
  linemap = LineMap(source)
  location = linemap.getLocation(0)
  starts = [(-1, handler) for handler in starterTokens]
  modify_source = False
  used_starts = dict()
  consumed_startpoints = set()
  source_content = []
  final_content = bytearray()
  while location.char < len(source):
    for i, handler in enumerate(starterTokens):
      if (starts[i][0] != -1 
          and starts[i][0] >= location.char 
          and starts[i][0] not in consumed_startpoints
          and starts[i][1].starter not in used_starts.get(starts[i][0], empty_set)):
        continue
      starts[i] = (source.find(handler.starter, location.char), handler)

    
    # get the first, longest starter. allows for using starters like
    # "#" and "##" matching always the longest first
    found_starts = sorted(
      filter(lambda x: x[0] != -1, starts), 
      key=lambda x: (x[0], -len(x[1].starter))
    )

    if len(found_starts) == 0:
      plain_text_token = plain_text(
        source,
        location,
        linemap.getLocation(len(source))
      )
      outputFinalContent(getWhitespaceDirtyContent(plain_text_token), final_content)
      source_content.append(plain_text_token.source)
      break

    # try all until success
    for start_i, handler in found_starts:

      used_starts.setdefault(start_i,set()).add(handler.starter)

      start_location = linemap.getLocation(start_i)

      final_content_start = len(final_content)
      # add text before result
      plain_text_token = plain_text(source, location, start_location)
      whitespace_dirty_content = []
      whitespace_dirty_content.extend(getWhitespaceDirtyContent(plain_text_token))
      source_content.append(plain_text_token.source)
      outputFinalContent(whitespace_dirty_content, final_content)

      result = None
      try:
        result = handler.handle(source, source[start_i:], start_location, output_so_far=final_content)
        consumed_startpoints.add(location.char)
        if result.action_type == Action_type.failed_to_recognize_input:
          raise Exception(f"Failed to recognize input")
      except Exception as ex:
        # remove plain text before result, as we change the location
        if final_content_start <= len(final_content):
          final_content[final_content_start:] = b''
        source_content.pop()
        traceback.print_exc()
        print(f"{start_location}", ex)
        continue

      location = result.end_location
      if result.action_type == Action_type.replace_in_source_file:
        source_content.append(result.content)
        modify_source = True
      else:
        source_content.append(result.source)

      final_content[final_content_start:] = b''
      whitespace_dirty_content.extend(getWhitespaceDirtyContent(result))
      outputFinalContent(whitespace_dirty_content, final_content)
      break
    else: # finally if none were successful
      # add to the end
      consumed_startpoints.add(location.char)
      plain_text_token = plain_text(source, location, linemap.getLocation(len(source)))
      outputFinalContent(getWhitespaceDirtyContent(plain_text_token), final_content)
      source_content.append(plain_text_token.source)
      location = linemap.getLocation(len(source))
    
    if location.char in consumed_startpoints:
      location = linemap.getLocation(location.char+1)

  # final_content done
  final_content_str = final_content.decode("utf-8")
  new_source = ''.join(source_content)

  return PreprocessorResult(final_content_str, modify_source, new_source)

@dataclasses.dataclass
class PreprocessorResult:
  new_content: str
  did_modify_source: bool
  new_source: str

