# Deferred items of quick 261218-ol6

## Pre-existing, out of scope: five red tests in backend/tests/test_container_zoo_build.py

Found while running `pytest tests -k "zoo or gate or independence"` after task 4.

- `test_every_class_the_table_gives_to_this_plan_has_a_recipe`
- `test_the_preflight_names_a_class_the_table_added_to_this_plan`
- `test_the_committed_fragment_is_the_one_the_builder_writes`
- `test_the_fragment_carries_every_entry_of_this_plan_without_a_hash`
- `test_the_recipe_describes_every_class_of_this_plan`

The module pins plan **04-10** (stage A, LibreOffice) and reads `ci/zoo/build_ci.py`,
`ci/zoo/recipes/stage_a.md` and `ci/zoo/classes.json`. None of those three files is
touched by this quick (`git diff --name-only 57d2905..HEAD` lists only
`backend/tests/test_zoo_builder_com_paths.py`, `ci/zoo/build_windows.ps1` and
`ci/zoo/recipes/stage_b.md`).

The finding itself: the class table gives `pdf_page_labels` to plan 04-10, the stage A
builder has no recipe for it, and the fragment the builder writes carries
`pdf_rare_glyphs` and `pdf_struct_plain` where the committed one expects
`pdf_page_labels`. That is a stage A / class table question and belongs to whoever owns
04-10, not to the COM path handover of stage B. Not touched here, named here.
