"""The independent leak checker (phase 5, LEAK-01 to LEAK-03).

The checker decides whether an output still holds what was to be removed. It can
only say so if it does not share the mistakes of the side that made the output.
Rule of this package: nothing here imports from index/, redact/ or detect/, and
nothing imports pymupdf, fitz, pikepdf or lxml. Allowed neighbours inside the
backend are config, logs, sandbox.*, workers.child, resources.hardware and
intake.limits (the last one for the bounds of the raw layer). Plan 05-06 holds
the list as a test over the whole import closure.

What cannot be read is never clean: a layer that saw nothing where it had to see
something is blind, and a part it cannot decode is a finding (model.py).
"""
