args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 6L) {
  stop(paste(
    "usage: Rscript fit_dcc.R",
    "<isolated-library> <input.csv> <output.csv>",
    "<origin-start> <origin-end> <min-pairs>"
  ))
}

library_root <- normalizePath(args[[1L]], winslash = "/", mustWork = TRUE)
input_path <- normalizePath(args[[2L]], winslash = "/", mustWork = TRUE)
output_path <- normalizePath(args[[3L]], winslash = "/", mustWork = FALSE)
origin_start <- as.Date(args[[4L]], format = "%Y-%m-%d")
origin_end <- as.Date(args[[5L]], format = "%Y-%m-%d")
min_pairs <- as.integer(args[[6L]])

if (is.na(origin_start) || is.na(origin_end) || origin_start > origin_end) {
  stop("invalid origin bounds")
}
if (is.na(min_pairs) || min_pairs < 252L) {
  stop("min-pairs must be at least 252")
}

.libPaths(c(library_root, .libPaths()))
suppressPackageStartupMessages(library(rmgarch))

input <- read.csv(input_path, stringsAsFactors = FALSE, check.names = FALSE)
if (!identical(names(input), c("date", "BTC", "SP500"))) {
  stop("input columns must be exactly date,BTC,SP500")
}
input$date <- as.Date(input$date, format = "%Y-%m-%d")
if (anyNA(input$date) || anyDuplicated(input$date) || is.unsorted(input$date, strictly = TRUE)) {
  stop("input dates must be valid, unique and strictly increasing")
}
if (any(!is.finite(input$BTC)) || any(!is.finite(input$SP500))) {
  stop("input returns must be finite")
}
if (nrow(input) < min_pairs) {
  stop("input has fewer rows than min-pairs")
}

origin_indexes <- which(
  seq_len(nrow(input)) >= min_pairs &
    input$date >= origin_start &
    input$date <= origin_end
)
if (length(origin_indexes) == 0L) {
  stop("no eligible origins in requested bounds")
}

univariate <- rugarch::ugarchspec(
  variance.model = list(model = "sGARCH", garchOrder = c(1L, 1L)),
  mean.model = list(armaOrder = c(0L, 0L), include.mean = TRUE),
  distribution.model = "norm"
)
spec <- rmgarch::dccspec(
  uspec = rugarch::multispec(replicate(2L, univariate)),
  dccOrder = c(1L, 1L),
  distribution = "mvnorm"
)

coefficient_names <- c(
  "[BTC].mu", "[BTC].omega", "[BTC].alpha1", "[BTC].beta1",
  "[SP500].mu", "[SP500].omega", "[SP500].alpha1", "[SP500].beta1",
  "[Joint]dcca1", "[Joint]dccb1"
)

empty_row <- function(index) {
  data.frame(
    date = format(input$date[[index]], "%Y-%m-%d"),
    status = "FIT_ERROR",
    error_class = "",
    n_pairs = index,
    convergence = NA_integer_,
    rho_within_fit_previous = NA_real_,
    rho_vintage = NA_real_,
    btc_mu = NA_real_,
    btc_omega = NA_real_,
    btc_alpha1 = NA_real_,
    btc_beta1 = NA_real_,
    sp500_mu = NA_real_,
    sp500_omega = NA_real_,
    sp500_alpha1 = NA_real_,
    sp500_beta1 = NA_real_,
    dcc_a = NA_real_,
    dcc_b = NA_real_,
    minimum_last_two_eigenvalue = NA_real_,
    stringsAsFactors = FALSE
  )
}

fit_origin <- function(index) {
  row <- empty_row(index)
  values <- as.matrix(input[seq_len(index), c("BTC", "SP500")])
  colnames(values) <- c("BTC", "SP500")

  fit <- tryCatch(
    rmgarch::dccfit(
      spec = spec,
      data = values,
      solver = "solnp",
      fit.control = list(eval.se = FALSE),
      solver.control = list(trace = 0L)
    ),
    error = function(condition) condition
  )
  if (inherits(fit, "condition")) {
    row$error_class <- class(fit)[[1L]]
    return(row)
  }

  convergence <- as.integer(fit@mfit$convergence)
  row$convergence <- convergence
  if (length(convergence) != 1L || is.na(convergence) || convergence != 0L) {
    row$status <- "NONZERO_CONVERGENCE"
    return(row)
  }

  coefficients <- tryCatch(coef(fit), error = function(condition) condition)
  correlations <- tryCatch(rmgarch::rcor(fit), error = function(condition) condition)
  if (inherits(coefficients, "condition") || inherits(correlations, "condition")) {
    row$error_class <- "output_extraction_error"
    return(row)
  }
  if (!identical(names(coefficients), coefficient_names) ||
      !identical(dim(correlations), c(2L, 2L, index)) ||
      any(!is.finite(coefficients)) || any(!is.finite(correlations))) {
    row$status <- "INVALID_OUTPUT"
    return(row)
  }

  last_two <- correlations[, , c(index - 1L, index), drop = FALSE]
  symmetry_error <- max(abs(last_two - aperm(last_two, c(2L, 1L, 3L))))
  diagonal_error <- max(abs(c(last_two[1L, 1L, ], last_two[2L, 2L, ]) - 1))
  maximum_abs_correlation <- max(abs(last_two))
  minimum_eigenvalue <- min(vapply(
    1:2,
    function(slice) min(eigen(
      last_two[, , slice],
      symmetric = TRUE,
      only.values = TRUE
    )$values),
    numeric(1L)
  ))

  btc_omega <- unname(coefficients[["[BTC].omega"]])
  btc_alpha <- unname(coefficients[["[BTC].alpha1"]])
  btc_beta <- unname(coefficients[["[BTC].beta1"]])
  spx_omega <- unname(coefficients[["[SP500].omega"]])
  spx_alpha <- unname(coefficients[["[SP500].alpha1"]])
  spx_beta <- unname(coefficients[["[SP500].beta1"]])
  dcc_a <- unname(coefficients[["[Joint]dcca1"]])
  dcc_b <- unname(coefficients[["[Joint]dccb1"]])

  constraints_valid <-
    btc_omega > 0 && btc_alpha >= 0 && btc_beta >= 0 && btc_alpha + btc_beta < 1 &&
    spx_omega > 0 && spx_alpha >= 0 && spx_beta >= 0 && spx_alpha + spx_beta < 1 &&
    dcc_a >= 0 && dcc_b >= 0 && dcc_a + dcc_b < 1 &&
    symmetry_error <= 1e-10 && diagonal_error <= 1e-10 &&
    maximum_abs_correlation <= 1 + 1e-10 && minimum_eigenvalue > 0

  row$status <- if (constraints_valid) "PASS" else "INVALID_CONSTRAINTS"
  row$rho_within_fit_previous <- last_two[1L, 2L, 1L]
  row$rho_vintage <- last_two[1L, 2L, 2L]
  row$btc_mu <- unname(coefficients[["[BTC].mu"]])
  row$btc_omega <- btc_omega
  row$btc_alpha1 <- btc_alpha
  row$btc_beta1 <- btc_beta
  row$sp500_mu <- unname(coefficients[["[SP500].mu"]])
  row$sp500_omega <- spx_omega
  row$sp500_alpha1 <- spx_alpha
  row$sp500_beta1 <- spx_beta
  row$dcc_a <- dcc_a
  row$dcc_b <- dcc_b
  row$minimum_last_two_eigenvalue <- minimum_eigenvalue
  row
}

rows <- vector("list", length(origin_indexes))
for (position in seq_along(origin_indexes)) {
  rows[[position]] <- fit_origin(origin_indexes[[position]])
  if (position %% 25L == 0L || position == length(origin_indexes)) {
    cat("completed", position, "of", length(origin_indexes), "origins\n")
    flush.console()
  }
}

output <- do.call(rbind, rows)
write.csv(output, output_path, row.names = FALSE, na = "", quote = TRUE)
cat("wrote", nrow(output), "rows to", output_path, "\n")
