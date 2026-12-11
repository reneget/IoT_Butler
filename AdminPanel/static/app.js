// Auto-submit the ban checkbox so toggling a ban needs one click.
//
// This lives in a static file rather than an inline `onchange=` attribute so the
// Content-Security-Policy can keep `script-src 'self'` without `unsafe-inline`.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("form[data-autosubmit] input[type=checkbox]").forEach((checkbox) => {
    checkbox.addEventListener("change", () => {
      checkbox.form.submit();
    });
  });
});
