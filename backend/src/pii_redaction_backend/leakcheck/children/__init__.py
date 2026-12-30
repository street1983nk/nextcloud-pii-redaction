"""Entry points of the checker that run INSIDE the jail, one child per layer.

A child imports its own tool (inside the function that works with it), the
modules of the checker and nothing else. It writes one head for the server and,
where the layer has text, a second file that only the matching child reads. The
server never opens that second file and never parses a document (T-02-15).
"""
