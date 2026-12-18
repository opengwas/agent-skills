Investigate and report only **Blocking** and **Important** issues. Apply this threshold even if
the brief or a general review checklist asks for every violation or smell.

- **Blocking** means a credible path in a supported workflow can produce a materially
  wrong result, lose data, breach a security or publication boundary, or break required
  functionality. An unmet explicit acceptance criterion or required gate also blocks.
  Rare failures count when the path is real and the consequences are serious.
- **Important** means a plausible problem with meaningful but limited impact, such as
  a recoverable failure on unusual legitimate input or a repeatable performance cost.
  These findings do not block merging.

Start from a real caller, supported input, documented contract or required check.
For each finding give the severity, file and line, trigger, evidence, consequence
and smallest proportionate remedy. A code trace can establish the risk. A synthetic
probe should demonstrate a condition the workflow can actually encounter.

Omit minor and speculative issues, including cosmetic changes, incidental duplication,
unsupported internal misuse, hand-edited artifacts and contrived combinations of faults
unless a supported path or explicit requirement makes the risk material. Spend review
time on the strongest risks. Do not invent new acceptance criteria.

If nothing qualifies, write “No Blocking or Important findings” and briefly state
what you verified. Identify any required check you could not verify.
