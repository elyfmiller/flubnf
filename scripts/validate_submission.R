#!/usr/bin/env Rscript
# validate_submission.R: run a FluSight submission CSV through the hub's own
# acceptance code (hubValidations), exactly as the hub's CI would, without
# touching the hub clone's working tree.
#
# Usage:
#   Rscript scripts/validate_submission.R <submission.csv> <hub_clone_path>
#                                         [--window] [--as-hub-name]
#
#   <submission.csv>   a hubverse submission file named
#                      <reference_date>-<model_id>.csv (what the Output tab
#                      offers, or any file following that pattern)
#   <hub_clone_path>   a checkout of cdcepi/FluSight-forecast-hub (the public
#                      clone is enough, FluBNF's sparse one too; no private
#                      engine is needed)
#   --window           also run the submission window check (off by default:
#                      the content checks are what a rehearsal needs, and a
#                      past reference date always fails the window)
#   --as-hub-name      check a <hub id>-modified file (a run with changed
#                      model settings) under its hub name, without the
#                      "-modified". Only the check reads the new name: the
#                      file on disk still has to be renamed before upload
#
# What it does: creates a temporary git worktree of the hub so the clone is
# never dirtied, adds to it the hub's rules (hub-config/, src/validations/)
# from the clone's HEAD where a sparse clone leaves them out, places the file
# at model-output/<model_id>/, copies the model metadata card from this repo's
# model-metadata/ when the hub does not carry it yet (a first submission PR
# carries both files), runs hubValidations::validate_submission, prints one
# unambiguous GREEN or RED line plus every failing check, and exits nonzero
# on RED. The worktree is removed at the end; the clone's branch, index, files
# and sparse patterns stay as they are.

lib_extra <- Sys.getenv("FLUBNF_RLIB", unset = "")
if (nzchar(lib_extra) && dir.exists(lib_extra)) .libPaths(c(lib_extra, .libPaths()))
ok <- suppressWarnings(suppressMessages(require(hubValidations, quietly = TRUE)))
if (!ok) {
  cat("RED: the hubValidations R package is not installed.\n")
  cat("Install it with: install.packages(\"hubValidations\",",
      "repos = c(\"https://hubverse-org.r-universe.dev\",",
      "\"https://cloud.r-project.org\"))\n")
  quit(status = 2)
}

args <- commandArgs(trailingOnly = TRUE)
flags <- args[startsWith(args, "--")]
args <- args[!startsWith(args, "--")]
unknown <- setdiff(flags, c("--window", "--as-hub-name"))
if (length(args) != 2 || length(unknown)) {
  if (length(unknown)) cat("unknown option:", unknown, "\n")
  cat("usage: Rscript validate_submission.R <submission.csv>",
      "<hub_clone_path> [--window] [--as-hub-name]\n")
  quit(status = 2)
}
sub_csv <- normalizePath(args[[1]], mustWork = FALSE)
hub <- normalizePath(args[[2]], mustWork = FALSE)
with_window <- "--window" %in% flags
as_hub_name <- "--as-hub-name" %in% flags

if (!file.exists(sub_csv)) {
  cat("RED: submission file not found:", sub_csv, "\n")
  quit(status = 2)
}

fname <- basename(sub_csv)
stop_unless_named <- function(name) {
  if (!grepl("^\\d{4}-\\d{2}-\\d{2}-.+\\.csv$", name)) {
    cat("RED: file name does not look like <reference_date>-<model_id>.csv:",
        name, "\n")
    quit(status = 2)
  }
}
stop_unless_named(fname)
# the name the file is checked under: its own, or with --as-hub-name its hub
# name (app/core/knobs.py's MODIFIED_SUFFIX taken off)
check_name <- fname
if (as_hub_name) {
  check_name <- sub("-modified\\.csv$", ".csv", fname)
  if (identical(check_name, fname)) {
    cat("NOTE: --as-hub-name changes nothing: the name has no -modified.\n")
  } else {
    stop_unless_named(check_name)
    cat("NOTE: checking", fname, "as", check_name, "\n")
  }
}
model_id <- sub("\\.csv$", "", substring(check_name, 12))

if (!nzchar(Sys.which("git"))) {
  cat("RED: git was not found on this computer's PATH.\n")
  quit(status = 2)
}

# what the hub's checks read, beside the submitted file: a clone's HEAD holds
# them even where its sparse patterns keep them off the disk
RULES <- c("hub-config", "src/validations", "auxiliary-data/locations.csv")
CARD <- paste0("model-metadata/", model_id, ".yml")
git_lines <- function(...) suppressWarnings(
  system2("git", c("-C", shQuote(hub), ...), stdout = TRUE, stderr = FALSE))
# quotePath off: a file name with an accent comes as it is written
held <- git_lines("-c", "core.quotePath=false", "ls-tree", "-r",
                  "--name-only", "HEAD", "--", shQuote(c(RULES, CARD)))
# a folder inside another repository is no clone of its own
inside <- any(nzchar(git_lines("rev-parse", "--show-prefix")))
if (inside || !any(startsWith(held, "hub-config/"))) {
  cat("RED: not a hub clone (its git HEAD holds no hub-config/):", hub, "\n")
  quit(status = 2)
}

# a temporary worktree keeps the hub clone clean no matter what happens
wt <- file.path(tempdir(), paste0("hubwt_", Sys.getpid()))
rc <- system2("git", c("-C", shQuote(hub), "worktree", "add", "--detach",
                       shQuote(wt), "HEAD"), stdout = FALSE, stderr = FALSE)
if (rc != 0 || !dir.exists(wt)) {
  cat("RED: could not create a git worktree of the hub clone.\n")
  quit(status = 2)
}
# on.exit is unreliable at Rscript top level, so the body below runs inside
# a function and the worktree is removed explicitly before every exit
remove_worktree <- function() {
  system2("git", c("-C", shQuote(hub), "worktree", "remove", "--force",
                   shQuote(wt)), stdout = FALSE, stderr = FALSE)
}

# a worktree takes the clone's sparse patterns, so what they leave out (the
# rules, in the clone setup.sh makes) is read from HEAD into the worktree
fill_in <- function() {
  said <- tempfile()
  for (f in held[!file.exists(file.path(wt, held))]) {
    to <- file.path(wt, f)
    dir.create(dirname(to), recursive = TRUE, showWarnings = FALSE)
    rc <- system2("git", c("-C", shQuote(hub), "cat-file", "blob",
                           shQuote(paste0("HEAD:", f))),
                  stdout = to, stderr = said)
    if (rc != 0) {
      cat("RED: could not read", f, "from the hub clone. git says:",
          paste(readLines(said, warn = FALSE), collapse = " "), "\n")
      cat("A clone made without file contents downloads them as they are",
          "read: if git names the remote, check the connection.\n")
      return(FALSE)
    }
  }
  TRUE
}

run_validation <- function() {
if (!fill_in()) return(2L)
dest_dir <- file.path(wt, "model-output", model_id)
dir.create(dest_dir, recursive = TRUE, showWarnings = FALSE)
file.copy(sub_csv, file.path(dest_dir, check_name), overwrite = TRUE)

# the metadata card: the hub requires model-metadata/<model_id>.yml. A first
# submission PR adds it alongside the CSV; mirror that by copying this repo's
# card into the worktree when the hub does not have one yet.
meta_hub <- file.path(wt, "model-metadata", paste0(model_id, ".yml"))
if (!file.exists(meta_hub)) {
  dir.create(dirname(meta_hub), showWarnings = FALSE)
  script_path <- sub("^--file=", "",
                     grep("^--file=", commandArgs(FALSE), value = TRUE))
  candidates <- c(
    if (length(script_path))
      file.path(dirname(normalizePath(script_path)), "..", "model-metadata",
                paste0(model_id, ".yml")),
    file.path(dirname(sub_csv), paste0(model_id, ".yml")))
  found <- candidates[file.exists(candidates)]
  if (length(found)) {
    file.copy(found[[1]], meta_hub)
    cat("NOTE: metadata card was not in the hub yet; using",
        normalizePath(found[[1]]), "as a first submission PR would.\n")
  } else {
    cat("NOTE: no metadata card found for", model_id,
        "so the metadata check will fail.\n")
  }
}

rel <- file.path(model_id, check_name)
v <- tryCatch(
  validate_submission(hub_path = wt, file_path = rel,
                      skip_submit_window_check = !with_window),
  error = function(e) e)
if (inherits(v, "error")) {
  cat("RED: hubValidations itself errored:", conditionMessage(v), "\n")
  return(1L)
}

n_checks <- 0L
bad <- character(0)
for (w in names(v)) {
  for (n in names(v[[w]])) {
    chk <- v[[w]][[n]]
    n_checks <- n_checks + 1L
    cls <- class(chk)[[1]]
    msg <- gsub("\n", " ", cli::ansi_strip(conditionMessage(chk)))
    verdict <- switch(cls,
                      check_success = "pass",
                      check_info = "info",
                      # the hub accepts nothing else, a check that could
                      # not run (check_exec_warn) included
                      "FAIL")
    cat(sprintf("  [%s] %s: %s\n", verdict, n, msg))
    if (verdict == "FAIL") bad <- c(bad, sprintf("%s: %s", n, msg))
  }
}

if (n_checks == 0L) {
  cat("RED: hubValidations returned no checks, so nothing was checked.\n")
  return(1L)
}
renamed <- !identical(check_name, fname)
what <- if (renamed) sprintf("%s, checked as %s,", fname, check_name) else fname
if (length(bad) == 0) {
  cat(sprintf("GREEN: %s passed all %d hubValidations checks.\n",
              what, n_checks))
  if (renamed) cat("Rename the file before uploading it: the hub refuses",
                   "the name it has now.\n")
  return(0L)
} else {
  cat(sprintf("RED: %s failed %d of %d hubValidations checks.\n",
              what, length(bad), n_checks))
  for (b in bad) cat("  FAILING:", b, "\n")
  return(1L)
}
}

status <- tryCatch(run_validation(), error = function(e) {
  cat("RED: unexpected error:", conditionMessage(e), "\n")
  1L
})
remove_worktree()
quit(status = status)
