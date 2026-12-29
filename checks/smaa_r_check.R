# The independent recomputation of the decision model with the R package smaa
# (thesis §7.5; analysis/DESIGN.md §5.8). Driven by analysis/r_check.py.
#
#   Rscript --vanilla checks/smaa_r_check.R <inputs folder> <output folder>
#
# Reads inputs/index.csv (one row per meeting: its local priorities, raw
# little-endian float64, R's array order, dim c(N, 3, 15), with SHA-256) and
# the criterion weights from the CSV named in inputs/weights.txt. Per meeting:
# values (smaa.values), ranks (smaa.ranks), rank acceptabilities (smaa.ra) and
# central weights (smaa.cw). Writes ra.csv, cw.csv, values_NN.bin, ranks_NN.bin,
# weights_read.bin (the weights as R read them), session.txt and citation.txt.
#
# smaa ranks each alternative 1 + the number of alternatives with a strictly
# greater value (src/smaa.c, smaa_rank): tied alternatives share the best rank.

suppressPackageStartupMessages(library(smaa))

args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 2)
inputs <- args[1]
out <- args[2]
dir.create(out, recursive = TRUE, showWarnings = FALSE)

index <- read.csv(file.path(inputs, "index.csv"), stringsAsFactors = FALSE)
weights_file <- readLines(file.path(inputs, "weights.txt"))[1]
pref <- as.matrix(read.csv(weights_file, check.names = FALSE))
N <- nrow(pref)
n <- ncol(pref)

con <- file(file.path(out, "weights_read.bin"), "wb")
writeBin(as.vector(pref), con, size = 8, endian = "little")
close(con)

ra_rows <- list()
cw_rows <- list()
for (i in seq_len(nrow(index))) {
  row <- index[i, ]
  alts <- strsplit(row$alternatives, "|", fixed = TRUE)[[1]]
  crits <- strsplit(row$criteria, "|", fixed = TRUE)[[1]]
  stopifnot(row$n == N, identical(crits, colnames(pref)))
  path <- file.path(inputs, row$file)
  raw <- readBin(path, what = "double", n = N * length(alts) * n, size = 8, endian = "little")
  meas <- array(raw, dim = c(N, length(alts), n), dimnames = list(NULL, alts, crits))

  values <- smaa.values(meas, pref)
  ranks <- smaa.ranks(values)
  ra <- smaa.ra(ranks)
  cw <- smaa.cw(ranks, pref)

  stem <- sprintf("%02d", row$index)
  con <- file(file.path(out, paste0("values_", stem, ".bin")), "wb")
  writeBin(as.vector(unclass(values)), con, size = 8, endian = "little")
  close(con)
  con <- file(file.path(out, paste0("ranks_", stem, ".bin")), "wb")
  writeBin(as.integer(as.vector(unclass(ranks))), con, size = 4, endian = "little")
  close(con)

  for (a in seq_along(alts)) {
    ra_rows[[length(ra_rows) + 1]] <- data.frame(
      index = row$index, meeting = row$meeting, alternative = alts[a],
      rank1 = ra[a, 1], rank2 = ra[a, 2], rank3 = ra[a, 3])
    cw_row <- data.frame(index = row$index, meeting = row$meeting, alternative = alts[a],
                         draws = sum(ranks[, a] == 1))
    cw_row[crits] <- as.list(unclass(cw)[a, ])
    cw_rows[[length(cw_rows) + 1]] <- cw_row
  }
}

# 17 significant digits: every double written exactly
options(digits = 17)
write.csv(format(do.call(rbind, ra_rows), digits = 17), file.path(out, "ra.csv"),
          row.names = FALSE, quote = FALSE)
write.csv(format(do.call(rbind, cw_rows), digits = 17), file.path(out, "cw.csv"),
          row.names = FALSE, quote = FALSE)

writeLines(c(R.version.string,
             paste("smaa", as.character(packageVersion("smaa"))),
             paste("platform", R.version$platform),
             paste("meetings", nrow(index)), paste("draws", N),
             capture.output(sessionInfo())),
           file.path(out, "session.txt"))
writeLines(c(format(citation("smaa"), style = "text"), "",
             format(citation("smaa"), style = "bibtex")),
           file.path(out, "citation.txt"))
cat("smaa check:", nrow(index), "meetings,", N, "draws\n")
