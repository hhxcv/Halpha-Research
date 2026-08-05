args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1L) {
  stop("usage: Rscript qualify_runtime.R <isolated-library>")
}

library_root <- normalizePath(args[[1L]], winslash = "/", mustWork = TRUE)
.libPaths(c(library_root, .libPaths()))

suppressPackageStartupMessages(library(rmgarch))
suppressPackageStartupMessages(library(digest))

set.seed(20260723L)
n <- 1200L
common <- rnorm(n)
idio_btc <- rnorm(n)
idio_spx <- rnorm(n)
regime <- 0.35 + 0.25 * sin(seq_len(n) / 73)
btc <- 0.012 * (regime * common + sqrt(1 - regime^2) * idio_btc)
spx <- 0.006 * (0.55 * common + sqrt(1 - 0.55^2) * idio_spx)
input <- cbind(BTC = btc, SP500 = spx)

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

fit_once <- function() {
  rmgarch::dccfit(
    spec = spec,
    data = input,
    solver = "solnp",
    fit.control = list(eval.se = FALSE),
    solver.control = list(trace = 0L)
  )
}

fit_a <- fit_once()
fit_b <- fit_once()

convergence_a <- fit_a@mfit$convergence
convergence_b <- fit_b@mfit$convergence
if (!identical(as.integer(convergence_a), 0L) ||
    !identical(as.integer(convergence_b), 0L)) {
  stop("DCC fit did not converge twice")
}

coef_a <- coef(fit_a)
coef_b <- coef(fit_b)
cor_a <- rmgarch::rcor(fit_a)
cor_b <- rmgarch::rcor(fit_b)

if (any(!is.finite(coef_a)) || any(!is.finite(cor_a))) {
  stop("non-finite DCC output")
}
if (!identical(dim(cor_a), c(2L, 2L, n))) {
  stop("unexpected correlation cube dimensions")
}
if (max(abs(cor_a - aperm(cor_a, c(2L, 1L, 3L)))) > 1e-12) {
  stop("correlation matrices are not symmetric")
}
if (max(abs(cor_a[1L, 1L, ] - 1)) > 1e-12 ||
    max(abs(cor_a[2L, 2L, ] - 1)) > 1e-12) {
  stop("correlation diagonal is not one")
}
if (max(abs(cor_a)) > 1 + 1e-12) {
  stop("correlation outside [-1, 1]")
}

dcc_a <- unname(coef_a[["[Joint]dcca1"]])
dcc_b <- unname(coef_a[["[Joint]dccb1"]])
if (!is.finite(dcc_a) || !is.finite(dcc_b) ||
    dcc_a < 0 || dcc_b < 0 || dcc_a + dcc_b >= 1) {
  stop("invalid DCC parameter constraints")
}

min_eigenvalue <- min(vapply(
  seq_len(n),
  function(index) min(eigen(cor_a[, , index], symmetric = TRUE, only.values = TRUE)$values),
  numeric(1L)
))
if (min_eigenvalue <= 0) {
  stop("correlation matrix is not positive definite")
}

coef_delta <- max(abs(coef_a - coef_b))
cor_delta <- max(abs(cor_a - cor_b))
if (coef_delta > 1e-12 || cor_delta > 1e-12) {
  stop("same-input replay differs")
}

installed <- installed.packages(lib.loc = library_root)
versions <- sort(setNames(installed[, "Version"], rownames(installed)))

cat("qualification_status\tPASS\n")
cat("r_version\t", R.version.string, "\n", sep = "")
cat("platform\t", R.version$platform, "\n", sep = "")
cat("rmgarch_version\t", as.character(packageVersion("rmgarch")), "\n", sep = "")
cat("rugarch_version\t", as.character(packageVersion("rugarch")), "\n", sep = "")
cat("solver\tsolnp\n")
cat("observations\t", n, "\n", sep = "")
cat("convergence_a\t", convergence_a, "\n", sep = "")
cat("convergence_b\t", convergence_b, "\n", sep = "")
cat("dcc_a\t", format(dcc_a, digits = 17), "\n", sep = "")
cat("dcc_b\t", format(dcc_b, digits = 17), "\n", sep = "")
cat("dcc_sum\t", format(dcc_a + dcc_b, digits = 17), "\n", sep = "")
cat("min_correlation_eigenvalue\t", format(min_eigenvalue, digits = 17), "\n", sep = "")
cat("replay_max_coefficient_delta\t", format(coef_delta, scientific = TRUE), "\n", sep = "")
cat("replay_max_correlation_delta\t", format(cor_delta, scientific = TRUE), "\n", sep = "")
cat("correlation_digest_a\t", digest::digest(cor_a, algo = "sha256", serialize = TRUE), "\n", sep = "")
cat("correlation_digest_b\t", digest::digest(cor_b, algo = "sha256", serialize = TRUE), "\n", sep = "")
cat("isolated_package_count\t", length(versions), "\n", sep = "")
for (package_name in names(versions)) {
  cat("package\t", package_name, "\t", versions[[package_name]], "\n", sep = "")
}
