import os
import glob
import fnmatch
import monto_preprocessor
import traceback
import time
import sys


def get_last_modified_times(filepaths: list[str]):
  mtimes = {}
  for filepath in filepaths:
    try:
      last_modified = os.path.getmtime(filepath)
      mtimes.setdefault(filepath, last_modified)
    except Exception as ex:
      print(ex)
  return mtimes


def existing_files_modified_since(filepaths: list[str], previous_mtimes: dict[str, float]):
  new_mtimes = get_last_modified_times(filepaths)

  modified_since_previous_times = []
  for filepath, modified_time in new_mtimes.items():
    if filepath not in previous_mtimes:
      previous_mtimes[filepath] = modified_time
      modified_since_previous_times.append(filepath)
      continue
    previous_time = previous_mtimes[filepath]
    if previous_time < modified_time:
      previous_mtimes[filepath] = modified_time
      modified_since_previous_times.append(filepath)

  return modified_since_previous_times, new_mtimes


def get_monto_processable_files(directory_absolute_path: str, recursive=False):
  filename_pattern = "*.monto.*" 
  excluded_patterns = ["*~", ".#*", "#*#"] # editor backup patterns
  filepath_glob = ""
  if recursive:
    filepath_glob = os.path.join(directory_absolute_path, "**", filename_pattern)
  else:
    filepath_glob = os.path.join(directory_absolute_path, filename_pattern)

  monto_preprocessable_paths_without_excludes = list(glob.glob(filepath_glob, include_hidden=True, recursive=recursive))

  monto_preprocessable_paths = []
  for filepath in monto_preprocessable_paths_without_excludes:
    filename = os.path.basename(filepath)
    exclude = False
    for excluded_pattern in excluded_patterns:
      if fnmatch.fnmatch(filename, excluded_pattern):
        exclude = True
        break
    if exclude:
      continue
    monto_preprocessable_paths.append(filepath)

  return monto_preprocessable_paths


def watch_monto_directory(directory_absolute_path: str, watch_delay_seconds: float = 1.0, recursive=False):
  if recursive:
    print(f"monto_watcher: Watching *.monto.* files recursively under {directory_absolute_path}")
  else:
    print(f"monto_watcher: Watching *.monto.* files directly under {directory_absolute_path}")

  monto_preprocessable_paths = get_monto_processable_files(directory_absolute_path, recursive=recursive)
  mtimes = get_last_modified_times(monto_preprocessable_paths)
  time.sleep(watch_delay_seconds)

  while True:
    monto_preprocessable_paths = get_monto_processable_files(directory_absolute_path, recursive=recursive)
    to_be_processed, new_mtimes = existing_files_modified_since(monto_preprocessable_paths, mtimes)

    for filepath in to_be_processed:

      if filepath not in mtimes:
        print(f"monto_watcher: New file:     {filepath[len(directory_absolute_path):]}")
      else:
        print(f"monto_watcher: Changed file: {filepath[len(directory_absolute_path):]}")

      try:
        monto_preprocessor.preprocess_file(filepath)
        print(f"monto_watcher: File creation successful")
      except KeyboardInterrupt as e:
        raise e
      except Exception as ex:
        traceback.print_exc()
        print(ex)
        print(f"monto_watcher: File creation failed")
    
    mtimes = new_mtimes
    time.sleep(watch_delay_seconds)


if __name__ == "__main__":
  args = sys.argv[1:]
  if len(args) == 0:
    raise Exception("Missing the directory to watch")

  recursive = False
  if any(map(lambda x: x == "-recurse", args)):
    recursive = True
    args.remove("-recurse")
  if any(map(lambda x: x == "--recurse", args)):
    recursive = True
    args.remove("--recurse")

  watch_directory = os.path.abspath(args[0])
  if not os.path.exists(watch_directory):
    raise Exception(f"The directory does not exist: \"{watch_directory}\"")
  
  watch_monto_directory(watch_directory, 1.0, recursive=recursive)
